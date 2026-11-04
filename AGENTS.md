# Project maintenance requirements

- For every product or behavior change, update README.md in the same PR so its features, source version, setup instructions, platform status and validation claims remain accurate. For documentation-only changes, update README.md when the documented product status or instructions change; do not invent product changes.
- Keep the GitHub repository description aligned with the product's current scope. Update it when a change makes the existing description inaccurate; avoid changing it for unrelated fixes.
- Keep PR titles and descriptions aligned with the final implementation, including test evidence and material limitations.
- Distinguish source version, locally built packages and publicly published releases. A merge or Vercel deployment does not automatically publish application binaries.
- Vercel hosts the static website in website/. The browser controller is served by the installed desktop companion from companion/web/.
- Never claim a physical-device bug is resolved solely from local/emulator tests. State what was reproduced, measured and left unverified.
- Never commit signing keys, TLS private keys, pairing credentials, device trust state, local SDK paths, generated binaries or deployment tokens.
