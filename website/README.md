# Computer Remote download and setup portal

Production website: [computer-remote.vercel.app](https://computer-remote.vercel.app/).

Static HTML/CSS hosted on Vercel. The site distributes preview binaries and explains setup. It does not host the desktop service, relay commands or connect directly to private LAN addresses. Phone control remains on the same Wi-Fi through the companion's QR codes.

## Deploy using your Vercel account

From the repository root:

```sh
npx vercel@latest login
npx vercel@latest deploy website --prod
```

During project setup, use `computer-remote` (or another available name) and your personal Vercel account. The checked-in `website/vercel.json` selects the static `public` output directory. No environment variables, build command, database or API server are required.

For GitHub automatic deployments:

1. Open https://vercel.com/new and import the private `15Sachin2000/computer-remote` repository. Grant the Vercel GitHub app access to that repository if it is not listed.
2. Use **Root Directory: `website`**, **Framework Preset: Other**, no build command, and **Output Directory: `public`**.
3. Use `main` as the production branch. Feature branches and pull requests receive separate preview deployments.
4. Deploy. Check the production URL while signed out; the user has authorized the website and these binaries to be public.
5. Verify https://computer-remote.vercel.app/ loads at `/`, then check the published download assets against `/downloads/checksums.txt`. If `/` returns 404 but `/website/public/index.html` loads, correct Root Directory to `website` and create a new production deployment from `main`.

The source repository can stay private. The deployed page, screenshot assets and download files are public.

## If this was deployed temporarily

Vercel CLI can deploy without login with:

```sh
npx vercel@latest deploy website --temporary --yes
```

The CLI prints a public URL, a private claim URL, and the expiry time. Open the **claim URL** and sign in to your Vercel account before expiry to retain the project. Do not put that link in this repo or on the website. After claiming, log in to the CLI and link this directory to the claimed project before further deployments; alternatively connect the GitHub repository from its Vercel dashboard settings. Confirm the root is `website` and static output is `public`.

Reference: https://vercel.com/docs/deployments/deploy-without-logging-in

## Downloads

Public installers are GitHub Release assets in the separate public `15Sachin2000/computer-remote-downloads` repository. Website buttons link directly to those assets, so no token or GitHub login is needed. Application source stays private. ZIP/APK files are excluded from this source repository and the Vercel deployment. A small checksums.txt is mirrored on the site. Never put pairing credentials, runtime state, private signing keys or signing certificates in either public downloads or this website.

- Mac: Apple Silicon and Intel packages, locally signed with the established dedicated identity. No Apple Developer ID/notarization is supplied.
- Android: debug-signed preview APK from the merged performance fixes.
- Windows: portable x64 ZIP, built and checked on Windows. Extract and run the .exe.
- iOS: local browser controller only; no IPA.

Build workflow: `.github/workflows/desktop-packages.yml` uses Windows x64 and Intel macOS runners. It verifies packaged app startup, local TLS health and browser assets without sending desktop input. The Intel app is re-signed locally after download; private signing keys never enter CI.

Source revision and SHA-256 hashes are listed in `public/downloads/checksums.txt`. These are public test builds, not store releases. The Mac local signing identity is preserved by the existing build script and its private key stays outside the repository.

The screenshots were already in `docs/screenshots` and show the controller with test content, not a live user's desktop.

## Local preview

```sh
python3 -m http.server 4318 --directory website/public
```

Open http://localhost:4318. The website itself has no JavaScript, external fonts or analytics. Its Vercel headers restrict scripts, frames and outbound API connections.

Check mobile/desktop layouts with `.venv/bin/python scripts/portal_smoke.py` after starting the local server. The check requires the existing Playwright browser tooling.

Initial Windows/Intel build verification: https://github.com/15Sachin2000/computer-remote/actions/runs/41639395613
