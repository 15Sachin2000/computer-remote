#!/usr/bin/env bash
set -euo pipefail

: "${SOURCE_TOKEN:?GitHub source token is required}"
: "${RELEASE_TOKEN:?Set DOWNLOADS_RELEASE_TOKEN}"
: "${VERCEL_TOKEN:?Set VERCEL_TOKEN}"
: "${VERCEL_ORG_ID:?Set VERCEL_ORG_ID}"
: "${VERCEL_PROJECT_ID:?Set VERCEL_PROJECT_ID}"
: "${RELEASE_TAG:?Release tag is required}"

downloads_repo=15Sachin2000/computer-remote-downloads
production=https://computer-remote.vercel.app
apk=ComputerRemote-Android-preview.apk
apk_path="/downloads/$RELEASE_TAG/$apk"
output=deployment/.vercel/output/static

assert_current_main() {
  local head
  head=$(GH_TOKEN="$SOURCE_TOKEN" gh api "repos/$GITHUB_REPOSITORY/commits/main" --jq .sha)
  if [[ "$head" != "$GITHUB_SHA" ]]; then
    echo 'A newer main commit exists. Run the release from the current head.' >&2
    exit 1
  fi
}
assert_current_main

cp "$output/downloads/checksums.txt" packages/
files=(packages/ComputerRemote-*-preview.zip "packages/$apk" packages/checksums.txt)
# The linked project uses Root Directory "website". The CLI validates this
# directory even when it uploads only the prebuilt .vercel/output files.
mkdir -p deployment/website
jq -n --arg orgId "$VERCEL_ORG_ID" --arg projectId "$VERCEL_PROJECT_ID" \
  '{orgId:$orgId,projectId:$projectId}' > deployment/.vercel/project.json

vc() {
  vercel "$@" --cwd deployment --token "$VERCEL_TOKEN"
}

# Check a staged deployment before moving the public domain.
url=$(vc deploy --prebuilt --prod --skip-domain --yes)
if [[ ! "$url" =~ ^https://[a-zA-Z0-9.-]+\.vercel\.app/?$ ]]; then
  echo 'Vercel did not return a deployment URL.' >&2
  exit 1
fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
staged_fetch() {
  # CLI 65.11.0 forwards --cwd and --token to system curl. Use the
  # inherited VERCEL_TOKEN and a subshell cwd; output paths must be absolute.
  (cd deployment && vercel curl "$1" --deployment "$url" \
    -- --fail --silent --show-error --max-time 60 "${@:2}")
}
staged_fetch / --output "$tmp/index.html"
cmp "$output/index.html" "$tmp/index.html"
staged_fetch "$apk_path" --output "$tmp/app.apk" --dump-header "$tmp/headers"
cmp "packages/$apk" "$tmp/app.apk"
grep -qi '^content-type: application/vnd.android.package-archive' "$tmp/headers"
grep -qi '^content-disposition: attachment' "$tmp/headers"
staged_fetch /downloads/checksums.txt --output "$tmp/checksums.txt"
cmp packages/checksums.txt "$tmp/checksums.txt"

assert_current_main
release() {
  GH_TOKEN="$RELEASE_TOKEN" gh release "$@" --repo "$downloads_repo"
}
if ! release view "$RELEASE_TAG" --json isDraft >/dev/null 2>&1; then
  release create "$RELEASE_TAG" "${files[@]}" --target main --draft --prerelease \
    --title "Computer Remote preview ${GITHUB_SHA:0:12}" \
    --notes "Source revision: $GITHUB_SHA. See checksums.txt for integrity and validation details. Android users upgrading from the original debug-signed preview must uninstall it once before installing this APK. Uninstalling clears local app data."
fi

# A retry may reuse the release only if every asset is already identical.
release view "$RELEASE_TAG" --json isDraft,assets > "$tmp/release.json"
for file in "${files[@]}"; do
  expected="sha256:$(sha256sum "$file" | cut -d ' ' -f 1)"
  jq -e --arg name "${file##*/}" --arg digest "$expected" \
    '.assets | any(.name == $name and .digest == $digest)' "$tmp/release.json" >/dev/null
done
if jq -e .isDraft "$tmp/release.json" >/dev/null; then
  release edit "$RELEASE_TAG" --draft=false
fi
for file in packages/ComputerRemote-*-preview.zip; do
  curl --fail --silent --show-error --location --head --retry 3 --max-time 30 \
    "https://github.com/$downloads_repo/releases/download/$RELEASE_TAG/${file##*/}" >/dev/null
done

assert_current_main
vc promote "$url" --yes
curl --fail --silent --show-error --retry 3 --max-time 60 "$production$apk_path" --output "$tmp/live.apk"
cmp "packages/$apk" "$tmp/live.apk"
curl --fail --silent --show-error --retry 3 --max-time 30 "$production/" --output "$tmp/live.html"
cmp "$output/index.html" "$tmp/live.html"
printf 'Published %s and verified the direct Android download on %s\n' "$RELEASE_TAG" "$production"
