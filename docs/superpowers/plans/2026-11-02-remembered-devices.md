# Remembered computers — tap Connect

User chose remembered computers with explicit Connect; no automatic connection.
Keep Android/Mac/Windows source protocol compatible; no iOS client exists yet.

- Persist random per-phone trust credentials after verified QR/code pairing.
- Desktop stores credential hashes only, atomically in its private state directory.
- Android encrypts credentials using Android Keystore AES-GCM. Never save QR codes
  as credentials, disable backups as before, and retain certificate pin verification.
- Resume returns a fresh 12-hour session, including after companion restart and
  code expiry. Disconnect ends session but retains trust; Forget/Revoke remove it.
- Phone lists remembered computers with Connect/Forget and address editing.
  Desktop Help offers remembered phones and Revoke. No automatic control on open.
- Tests: restart persistence, invalid secret, revocation, session expiry, wrong
  certificate and encrypted phone storage. Preserve native pointer fast path.
- Resolve changed LAN addresses through same-Wi-Fi discovery if available; fall
  back to saved address/address editing without weakening the certificate pin.
