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
trap 'security delete-keychain "$keychain" >/dev/null 2>&1 || true; rm -rf "$signing_dir"' EXIT

printf '%s' "$MAC_SIGNING_P12" | base64 -D > "$signing_dir/identity.p12"
security create-keychain -p "$keychain_password" "$keychain"
security unlock-keychain -p "$keychain_password" "$keychain"
security import "$signing_dir/identity.p12" -k "$keychain" -P "$MAC_SIGNING_PASSWORD" -T /usr/bin/codesign
security set-key-partition-list -S apple-tool:,apple: -s -k "$keychain_password" "$keychain" >/dev/null
requirement="identifier \"dev.computerremote.desktop\" and certificate leaf = H\"$MAC_SIGNING_FINGERPRINT\""
codesign --force --sign "$MAC_SIGNING_FINGERPRINT" --keychain "$keychain" --requirements "=designated => $requirement" "$1"
codesign --verify --deep --strict "$1"
codesign --verify -R "=$requirement" "$1"
