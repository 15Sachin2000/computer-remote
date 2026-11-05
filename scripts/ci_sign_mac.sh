#!/usr/bin/env bash
set -euo pipefail

: "${MAC_SIGNING_P12:?Set the base64-encoded Mac signing identity}"
: "${MAC_SIGNING_PASSWORD:?Set the PKCS#12 password}"
if [[ ! ${MAC_SIGNING_FINGERPRINT:-} =~ ^[A-Fa-f0-9]{40}$ ]]; then
  echo 'Set MAC_SIGNING_FINGERPRINT to the existing SHA-1 certificate fingerprint.' >&2
  exit 1
fi
umask 077
signing_dir=$(mktemp -d)
keychain="$signing_dir/preview.keychain-db"
keychain_password=$(openssl rand -hex 32)
existing_keychains=()
while IFS= read -r line; do
  path=${line#*\"}
  path=${path%\"}
  if [[ -n "$path" ]]; then
    existing_keychains+=("$path")
  fi
done < <(security list-keychains -d user)
trap 'security delete-keychain "$keychain" >/dev/null 2>&1 || true; rm -rf "$signing_dir"' EXIT

printf '%s' "$MAC_SIGNING_P12" | base64 -D > "$signing_dir/identity.p12"
security create-keychain -p "$keychain_password" "$keychain"
security set-keychain-settings -lut 1800 "$keychain"
security unlock-keychain -p "$keychain_password" "$keychain"
security import "$signing_dir/identity.p12" -k "$keychain" -P "$MAC_SIGNING_PASSWORD" -T /usr/bin/codesign
# Some runner security APIs resolve the imported identity via the user search
# list even when codesign is given an explicit keychain. Deleting this temporary
# keychain on exit also removes its search-list entry.
security list-keychains -d user -s "$keychain" ${existing_keychains[@]+"${existing_keychains[@]}"}
security set-key-partition-list -S apple-tool:,apple: -s -k "$keychain_password" "$keychain" >/dev/null

identities=$(security find-identity -p codesigning "$keychain")
if ! grep -qiF "$MAC_SIGNING_FINGERPRINT" <<< "$identities"; then
  echo 'The imported Mac identity does not match MAC_SIGNING_FINGERPRINT.' >&2
  exit 1
fi
echo 'Imported Mac signing identity matches the configured fingerprint.'
requirement="identifier \"dev.computerremote.desktop\" and certificate leaf = H\"$MAC_SIGNING_FINGERPRINT\""
codesign --force --sign "$MAC_SIGNING_FINGERPRINT" --keychain "$keychain" --requirements "=designated => $requirement" "$1"
codesign --verify --deep --strict "$1"
codesign --verify -R "=$requirement" "$1"
