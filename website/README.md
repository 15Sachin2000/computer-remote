# Computer Remote download and setup portal

Production website: [computer-remote.vercel.app](https://computer-remote.vercel.app/).

Static HTML/CSS hosted on Vercel. The site distributes preview binaries and explains setup. It does not host the desktop service, relay commands or connect directly to private LAN addresses. Phone control remains on the same Wi-Fi through the companion's QR codes.

## Deploy the site

Use **Root Directory `website`**, **Framework Preset Other**, an empty build command and **Output Directory `public`**. Git-connected PRs get separate previews. The release workflow creates the matching root directory in its temporary staging area for Vercel CLI validation. If the homepage returns 404 but `/website/public/index.html` loads, correct the root directory and deploy again.

## Enable automatic preview releases

After both CI checks pass on `main`, the release builds Android, Apple Silicon Mac, Intel Mac and Windows x64 from the same commit. It generates a new release tag, download links and checksums. The APK is a static attachment on the website at a versioned URL. Desktop archives stay on GitHub Releases because together they exceed the Vercel Hobby CLI upload limit.

**Matched preview release** can run manually to build and stage artifacts. PRs that change release tooling run this build-only workflow. Inspect its `preview-portal` artifact to see the generated site. These dry runs use a runner-generated Android debug key and do not apply the Mac release identity.

Publishing is off until configured. Add the following in the private source repository under **Settings → Secrets and variables → Actions**.

| Type | Name | Value |
| --- | --- | --- |
| Secret | `DOWNLOADS_RELEASE_TOKEN` | Fine-grained token with Contents write scoped to `15Sachin2000/computer-remote-downloads` |
| Secret | `VERCEL_TOKEN` | Access token for the Vercel account/team that owns the production project |
| Variable | `VERCEL_ORG_ID` | Owning account/team ID from the linked project's `.vercel/project.json` |
| Variable | `VERCEL_PROJECT_ID` | Project ID from that file or Vercel project settings |
| Secret | `ANDROID_SIGNING_KEYSTORE` | Base64 of the dedicated Computer Remote Android PKCS#12 keystore with alias `computer-remote` |
| Secret | `ANDROID_SIGNING_PASSWORD` | Password for that keystore and key |
| Variable | `ANDROID_SIGNING_SHA256` | SHA-256 fingerprint of the dedicated signing certificate, 64 hex digits without separators |
| Secret | `MAC_SIGNING_P12` | Base64 of the password-protected PKCS#12 export of the existing Computer Remote local signing identity |
| Secret | `MAC_SIGNING_PASSWORD` | Password used for that PKCS#12 export |
| Variable | `MAC_SIGNING_FINGERPRINT` | Existing Mac certificate SHA-1 fingerprint, 40 hex characters without separators |

Export only the dedicated Computer Remote identity from the Mac local signing keychain and preserve the original signing files. Set binary secrets with `base64 < /path/to/file | gh secret set SECRET_NAME`. Use the secret form or interactive input for passwords and tokens. The workflow verifies the APK and Mac fingerprints before publishing. To check the Mac signing setup without publishing a release, run **Desktop preview packages** with **Use the configured Mac signing identity without publishing** enabled. Keep a secure backup of the dedicated Android keystore and its password so future releases can install over this APK.

Set the Vercel project's **Ignored Build Step** to a custom command so Git deployments skip `main` while previews continue:

```sh
if [ "$VERCEL_GIT_COMMIT_REF" = main ]; then exit 0; else exit 1; fi
```

Set the repository variable `RELEASE_AUTOMATION_ENABLED` to `true` and run **Actions → CI → Run workflow → main**. Future pushes to `main` publish after CI passes. The job verifies the staged homepage, checksums, APK bytes and attachment headers, then confirms the desktop assets are reachable before moving the domain. A build or staging failure keeps the previous site live. If promotion fails after release publication, the GitHub release can still be available.

The first release with the dedicated Android key requires a one-time uninstall of the original debug-signed APK. This clears local app data, including remembered computers. Install the new APK and pair again. For subsequent releases, test installing over the previous dedicated-key build. Check the desktop packages on target hardware. CI checks startup and local HTTPS. To pause publishing, clear `RELEASE_AUTOMATION_ENABLED`. The last promoted site stays live. Restore Vercel Git production builds only if you want to serve the checked-in portal and its fallback release links.

## Downloads

Public installers are GitHub Release assets in the separate public `15Sachin2000/computer-remote-downloads` repository. After automated promotion, the live portal links to the desktop assets and serves the APK directly. Git previews and the checked-in fallback portal link to the initial public release. No GitHub login is needed for the assets. Application source stays private. ZIP/APK files are excluded from Git. Automated Vercel deployments include the portal and the APK. A small checksums.txt is mirrored on the site. Never put pairing credentials, runtime state, private signing keys or signing certificates in either public downloads or this website.

- Mac: Apple Silicon and Intel packages, locally signed with the established dedicated identity. No Apple Developer ID/notarization is supplied.
- Android: preview APK. The original release uses a debug key. Automated public releases use the dedicated Computer Remote key.
- Windows: portable x64 ZIP, built and checked on Windows. Extract and run the .exe.
- iOS: local browser controller only; no IPA.

Build workflow: `.github/workflows/desktop-packages.yml` uses Windows x64 and Intel macOS runners. It gives packages up to two minutes to start and verifies local TLS health and browser assets without sending desktop input. On a startup timeout, the runner records the last health probe and attempts to capture a Mac process sample in the package logs. The Intel app is re-signed locally after download; private signing keys never enter CI.

Source revision and SHA-256 hashes are listed in `public/downloads/checksums.txt`. These are public test builds, not store releases. The Mac local signing identity is preserved by the existing build script and its private key stays outside the repository.

The screenshots were already in `docs/screenshots` and show the controller with test content, not a live user's desktop.

## Local preview

```sh
python3 -m http.server 4318 --directory website/public
```

Open http://localhost:4318. The website itself has no JavaScript, external fonts or analytics. Its Vercel headers restrict scripts, frames and outbound API connections.

Check mobile/desktop layouts with `.venv/bin/python scripts/portal_smoke.py` after starting the local server. The check requires the existing Playwright browser tooling.

Initial Windows/Intel build verification: https://github.com/15Sachin2000/computer-remote/actions/runs/41639395613

### Release verification regression tests

CI runs `python3 scripts/test_release_cli.py` with Vercel CLI 65.11.0 installed, plus `python3 scripts/test_publish_preview.py`. The first uses the actual CLI and a loopback server to check binary downloads, attachment headers and HTTP failures. The second runs the publisher with service doubles through release creation, digest checks and promotion, and verifies that stale commits or failed checks stop publication. Neither test uses cloud secrets or proves cloud deployment success.

The staged fetch helper runs from `deployment/` in a subshell and reads `VERCEL_TOKEN` from the environment. Do not add `--cwd` or `--token` to `vercel curl`: CLI 65.11.0 forwards those options to system curl, causing verification to fail after a successful upload. Production is only updated after staged verification and public release asset checks pass.
