# Computer Remote

Control your Mac or Windows computer from your phone while relaxing on the couch. Connect the computer to a TV with HDMI, keep the phone on the same Wi-Fi, and use Computer Remote as a trackpad, keyboard, media remote and optional screen viewer.

**Current source version: 0.9.2 — preview development build.** Published downloads may lag behind the source; check the release notes before installing. The project includes a native Android app, a browser remote for Android/iPhone/iPad, and a Python desktop companion. It does not require a cloud account or an internet relay.

## What it does

- **Remote:** separate trackpad, tap to click, hold to drag, two-finger scrolling, pinch zoom through the focused app’s zoom shortcuts, left/right click and computer Back.
- **Screen preview:** optional live JPEG screen images, display selection, touch/drag control and quality settings. Fast mode targets 60 fps; actual performance depends on the computer and Wi-Fi.
- **Keyboard:** live typing, manual Send, editing/navigation shortcuts, text clipboard and a New line button that sends Shift+Enter. The focused computer application determines shortcut behavior.
- **Media:** play/pause, previous/next, volume/mute, fullscreen and player-specific seek shortcuts. YouTube, Netflix and VLC profiles are available; exact ten-second seeking is not universal.
- **Apps:** search and launch applications discovered on the computer.
- **Tools:** pointer/scroll sensitivity, supported built-in display brightness, desktop/app navigation, presentation controls and confirmed power actions.
- **Remembered devices:** pair once, then tap Connect. Forget on the phone/browser or revoke from the desktop. Reconnection is deliberately user initiated.

## Screenshots

These are captures from the implemented browser UI, not design mockups. The Media, Keyboard and Tools screenshots were rendered from the packaged 0.9 web assets at a phone viewport during layout verification. They demonstrate the UI, not a physical iPhone test. The Apps image is from the automated demo-server test and uses a sample application catalog.

| Media and volume | Keyboard |
| --- | --- |
| ![Media controls with computer volume buttons](docs/screenshots/media.png) | ![Keyboard shortcuts and clipboard controls](docs/screenshots/keyboard.png) |

| Tools and sensitivity | Apps — demo fixture |
| --- | --- |
| ![Tools including pointer and scroll sliders](docs/screenshots/tools.png) | ![Searchable demo app catalog](docs/screenshots/apps-demo.png) |

## How it works

The desktop companion runs an HTTPS server on port **8765**. The native app or browser pairs with a short-lived code and sends authenticated commands. The companion translates those commands into operating-system mouse, keyboard and media actions. Preview requests return JPEG frames separately from input commands. Current clients use an ordered WebSocket input stream on the same encrypted port, with HTTP compatibility for older companions. Permission polling runs separately from input.

Mac input sessions declare active user work to avoid App Nap throttling while connected. Current clients use fast HTTP fallback heartbeats without screen-permission probing. Slow command logs and browser ACK timing counters support investigation of intermittent stalls. The reported physical-phone freeze has not yet been reproduced locally; see [0.9.2 changes and retest instructions](docs/input-stalls-and-pinch.md).

See [performance measurements and test scope](docs/performance-improvements.md) for the browser before/after results and reproduction commands.

Native Android verifies the desktop certificate using the SHA-256 fingerprint from pairing. The browser uses its own certificate trust decision; an internal self-signed certificate produces a first-use warning. Pairing codes expire after ten minutes, sessions after twelve hours, and restarting the companion ends sessions. One controlling session is supported at a time.

Remembered-device secrets are stored encrypted with Android Keystore on Android; the browser uses its origin's local storage. The desktop stores hashed device secrets. Discovery advertises connection information, not credentials. Keep the service on a trusted local network; do not expose port 8765 to the public internet.

## Platform status

| Platform | Status |
| --- | --- |
| macOS Apple Silicon companion | Packaged; 0.9.2 launch/HTTPS/assets checks pass on a real Mac; local signing, no notarization |
| macOS Intel companion | Public preview package available; CI startup/HTTPS/assets checks passed for the published build; physical Intel testing outstanding |
| Android native | Built; emulator tests and physical Android testing completed |
| Android browser | Physically tested with Chrome; Android 17 needs Chrome Nearby devices/local-network permission |
| iPhone/iPad browser | Mobile WebKit tests pass; physical iPhone/iPad testing remains outstanding |
| Native iOS | No native project or IPA exists |
| Windows x64 companion | Public portable ZIP available; CI startup/HTTPS/assets checks passed for the published build; physical input/preview testing outstanding |

Browser and native controls share the five-tab organization, but platform capabilities differ. Physical phone volume buttons control the computer in the native Android app; browsers generally reserve them for the phone. Use the browser's on-screen Volume buttons. Voice input, air mouse and clipboard integration also depend on platform/browser support.

## Downloads and hosted website

The [download website](https://computer-remote.vercel.app/) provides setup guidance and links to [public preview releases](https://github.com/15Sachin2000/computer-remote-downloads/releases). The source repository remains private. Public downloads include Android, Apple Silicon Mac, Intel Mac and Windows x64 packages; release notes identify their version and validation scope.

Vercel hosts the static portal in `website/`. Feature branches/PRs get preview deployments; `main` is the configured production branch. The phone browser controller is bundled with and served by the installed desktop companion. Updating the portal alone does not update that controller or installed apps. After one-time setup, successful CI on `main` builds and publishes Android and all three desktop packages from the same commit. Release CI also exercises the pinned Vercel CLI against a local HTTP server and tests publisher failure gates without deployment credentials. The workflow verifies a staged site with matching links and checksums before moving the production domain. Android downloads directly from the site. Automated public APKs use a dedicated Computer Remote signing key. Switching from the original debug-signed preview requires one uninstall, which clears local app data and remembered computers. See [release setup and deployment instructions](website/README.md).

## Run the desktop companion from source

Use Python **3.11** and a desktop session on macOS or Windows.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r companion/requirements-desktop.txt
.venv/bin/python -m companion.gui
```

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r companion/requirements-desktop.txt
.venv\Scripts\python.exe -m companion.gui
```

The repository also includes `Start-Mac.command` and `Start-Windows.bat` launchers. On first use they install dependencies. For the command-line companion, install `companion/requirements.txt` and run `python -m companion.server` instead.

On Mac, approve **Accessibility** for mouse/keyboard control. **Screen Recording is optional**, needed only for preview. Open Help → Grant Access for the checklist. Source execution may require approving the terminal; a packaged build uses its own app identity. macOS requires the user to grant these permissions.

On Windows, allow the companion on private networks if the firewall asks. Protected/system-elevated windows and protected video may restrict control/capture. Brightness controls do not promise HDMI TV backlight control.

## Connect a phone

1. Start the desktop companion and keep both devices on the same Wi-Fi.
2. **Native Android:** install your APK, open Computer Remote and scan the main desktop QR using the app scanner.
3. **Browser:** open **Web remote / iPhone…** on the desktop and scan that separate QR using the phone camera. Confirm your own computer's address and make the browser certificate trust decision, then enter the pairing code.
4. If Chrome on Android 17 reports `ERR_TOO_MANY_RETRIES`, allow Chrome **Nearby devices / Local network** in Android Settings → Apps → Chrome → Permissions, restart Chrome and retry.
5. Saved computers reconnect with an explicit Connect button. If the computer IP changes, scan the current QR again. Guest Wi-Fi/client isolation can prevent local connectivity.

Safari users can add the web remote to the Home Screen. This is a browser app, not a native iOS installation. A standalone browser context may need its own initial pairing.

## Upgrading from a Sofa Remote-era build

Version 0.9.1 settles every identifier on Computer Remote: Android package `dev.computerremote`, Mac bundle `dev.computerremote.desktop`, QR scheme `computerremote://` and state directories named ComputerRemote. On first launch the desktop copies its certificate, key and remembered phones from the previous directory, so phones keep their pins. macOS asks once more for Accessibility (and Screen Recording, if used) because the bundle identity changed. Install the new Android APK alongside or instead of the old one; it reads the current QR and the legacy `sofaremote://` QR.

## Build Android APK

Install JDK 17 and Android SDK 35, or open `android/` in Android Studio and let it configure the toolchain. Set `ANDROID_HOME` or an untracked `android/local.properties` SDK path.

```sh
cd android
./gradlew :app:assembleDebug
```

Windows: `gradlew.bat :app:assembleDebug` from the `android` directory.

Output: `android/app/build/outputs/apk/debug/app-debug.apk`. Transfer/install that APK for internal testing. It is debug signed, not a store release. Generated APKs are excluded from Git.

## Package desktop apps

Mac: install PyInstaller in the virtual environment, then run:

```sh
.venv/bin/python -m pip install pyinstaller
.venv/bin/python scripts/build_mac.py
```

This creates `dist/Computer Remote.app` and an archive under `artifacts/`. The build preserves a local signing identity outside the repository to avoid changing macOS permission identity on every update. Preserve that private identity on your own machine. It is **not Apple Developer ID signing or notarization**.

Windows: run `Build-Windows.bat` on Windows. Keep the generated application directory together. Packaging is OS-specific. The desktop packaging GitHub Actions workflow builds Windows x64 and Intel Mac packages on their respective runners and checks startup, HTTPS and bundled web assets. Full interaction testing on physical Windows/Intel hardware remains outstanding.

## Verification

0.9.2 checkpoint: **67 Python tests**, **32 Android instrumented tests**, Android build/lint, and Chromium/WebKit smoke tests covering pairing, pointer movement, preview drag, typing, media commands, app launch, explicit remembered reconnect and revocation. Layout checks covered portrait and landscape phone widths. These checks do not establish universal device or player support.

```sh
.venv/bin/python -m unittest discover -s companion/tests
cd android
./gradlew :app:lintDebug :app:connectedDebugAndroidTest
```

Browser smoke tests require optional development-only Playwright and its browser engines. See `scripts/web_remote_smoke.py`. `scripts/emulator_smoke.py` uses an isolated demo server and clears app data on its selected emulator; read its options before running it on another device.

On one physical Android/Wi-Fi test, connection reuse reduced command RTT median from **23.5 ms to 10.3 ms**, p95 from **35.1 ms to 16.5 ms**. This is command round-trip timing against a safe fixture, not measured end-to-end cursor latency or a 60-fps guarantee.

## Project map

- `android/` — Kotlin Android client, layouts and instrumented tests.
- `companion/` — desktop input/capture, TLS server, pairing, device trust and Qt UI.
- `companion/web/` — browser HTML/CSS/JavaScript, served by the companion.
- `scripts/` — builds, signing and verification helpers.
- `docs/` — setup, audit findings, technical notes and development handoff.

Start with [UI audit](docs/UI_PARITY_AUDIT.md), [remembered devices and browser setup](docs/REMEMBER_AND_WEB.md), [apps support](docs/APPS.md), or [developer handoff](docs/HANDOFF.md). Older reports describe historical versions; current verified limits are stated above.

## Privacy and repository contents

The source repository is private; the download portal and preview binaries are public. Generated binaries, virtual environments, runtime TLS keys, device trust files, connection logs, signing keys and local SDK paths are excluded from Git. Each machine creates its own local runtime state. The app uses open-source libraries; no proprietary Remote Mouse source code or assets are included. No public-release license has been selected.
