## 0.9 UI audit — 2026-11-03
Installed Mac0.9.0 build13; APK artifacts/ComputerRemote-0.9-internal.apk (versionCode11). Physical phone offline, not installed there. Audit report docs/UI_PARITY_AUDIT.md. Browser and Android pointer settings now Tools with Remote shortcut; browser shared keyboard/media/navigation/power/appearance/preview controls expanded. Physical volume keys are native-only; browser on-screen volume is labelled. Mac volume_down physically tested and restored. Browser clipboard fallback visible text. Existing pairing identities unchanged.
Verification:41 Python tests; Android build/lint and22 instrumented tests; Chromium/WebKit controls+remembered lifecycle smoke; packaged assets render without horizontal overflow at390x844 and844x390 across Tools/Keyboard/Media. Mac signature and archive CRC verified. Two concurrent build invocations initially collided; final completed bundle and archive verified after builders exited. No claim all platform features or physical iOS tested. Plan lists audit intentions; report lists actual scope.

## 0.8.2 controls update — 2026-11-03

Installed Mac app and physical Android phone updated. Browser has persistent 0.5–6x pointer/scroll sliders; default pointer increased from 1.5 to 3 CSS-pixel gain. Native Tools sliders expanded to 6x. New line button sends Shift+Enter in both clients; Enter unchanged. Desktop new_line mapping tested on Darwin and Windows mocks (Windows runtime still unverified).

Android RemoteApi now uses a stable hostname verifier and returns fully consumed responses to the HTTPS pool instead of disconnecting each call. Partial/failed reads still disconnect; SHA256 pin enforcement unchanged. Regression test failed on old code and passes now. Same 80-command demo fixture on physical phone: median23.500ms/p9535.085ms before; median10.349ms/p9516.463ms after. TLS connections86 before vs4 after (including probes, both tests). Browser health RTT before change median14.1ms/p9550.9ms; browser latency itself has not been claimed solved or steady60fps.

Verification: 41 Python tests, 22 Android instrumented tests, build/lint success, two additional opt-in physical transport tests. Chromium and WebKit smoke include exact scaled pointer displacement, persisted slider, newline command and existing controls/auth lifecycle. Phone browser receives new controls from packaged Mac. Artifacts ComputerRemote-0.8.2-internal.apk and ComputerRemote-Mac-AppleSilicon-0.8.2.zip. Windows source implementation updated but no new Windows package built.

Web error root cause: Android17 Chrome UID ACCESS_LOCAL_NETWORK appop ignore. User allowed Nearby devices, then Chrome restart changed retry error into expected selfsigned certificate interstitial. User approved and confirmed web working. No TLS downgrade or OS trust modification. Wireless ADB paired, current phone endpoint192.168.1.6:40685 via /tmp/computer-remote-adb/platform-tools/adb37.0.1. Do not include pairing credentials in handoff. No additional missing features specified yet; ask user list when appropriate.

## 0.8.1 browser QR fix

Android Chrome screenshot reported DNS_PROBE_FINISHED_NXDOMAIN for the .local web QR. Desktop now encodes the selected IP directly; optional hostname remains visible. No Android APK change. Regression: `QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/web_qr_smoke.py` (failed before fix, passes after). Mac version 0.8.1/build 11 preserves local signer.

# START HERE — Computer Remote handoff

## Current checkpoint — Computer Remote0.8, 2026-11-02

User selected remembered computers with TAP CONNECT, never automatic reconnect.
User also selected browser use on the same Wi-Fi, not internet remote control.
- Android code9/version0.8.0-internal; Mac0.8.0/build10. Outputs ComputerRemote-0.8-*
  in artifacts. Installed ~/Applications/Computer Remote.app retains the same
  local designated requirement and legacy Qt AppData/TLS/certificate identity.
- Pairing remember:true issues random per-phone credentials; desktop TrustStore
  stores SHA256 hashes atomically (0600 on POSIX), Android AES-GCM/Keystore storage.
  Resume mints fresh12h session independent of QR expiry and companion restart.
  Disconnect retains trust; phone Forget and desktop Help→Remembered phones→Revoke
  remove it and active session. One controller at a time. No auto-login on launch.
- mDNS publisher advertises public TLS identity/port and stable .local hostname;
  GUI updates address/QR as LAN IP changes. Android retries discovery retaining
  original certificate pin even if saved IP now has another certificate. Address
  editing remains fallback. No discovery record can replace the TLS pin.
- Browser: /web/ static UI, same HTTPS Origin only; native no-Origin clients remain
  allowed. No wildcard CORS, no plaintext fallback, no external scripts. CSP blocks
  framing/eval. Browser localStorage remembers its credential; it is NOT Android
  Keystore storage. First browser use requires its own self-signed certificate trust
  decision. Browser trusts its TLS/certificate approval; native enforces pin itself.
- Web UI: trackpad/tap/hold-drag/two-finger scroll, preview direct drag/optional JPEG,
  live typing, media, Apps, Back, basic brightness/presentation/power. Pagehide/
  pageshow and connection-generation guards preserve explicit Connect and releases.
  Revoked/expired session returns to pairing. No native iOS project/IPA was built.
- GUI Web remote/iPhone dialog shows browser QR/link, direct-IP fallback and code;
  camera/browser QR differs from native pairing QR. Desktop body is scrollable.
-40 companion tests,21 Android instrumented checks; assembly/lint success
  (0 errors/22 warnings). Full emulator flow passed startup persistence, explicit
  Connect with expired code, revoke and Forget, plus prior complete controls.
- Mobile WebKit fixture passed control/typing/Apps, real browser Back restoration,
  no auto-connect, companion/store restart, credential resume and revocation.
- mDNS discovery test passed. Packaged mobile WebKit passed actual Mac pairing,
  remembered Connect and Forget using stable .local hostname. Its temporary
  credential was removed. Packaged assets served200 under strict CSP. Mac actual
  screen capture and8px pointer move/restore passed; permissions remained allowed.
- Security/lifecycle reviewer verified fixes and found no remaining blocker.
- Windows source includes matching changes but NOT built/runtime tested on Windows.
  iPhone/iPad support is WEB only; physical Safari/iOS hardware NOT tested. Mobile
  WebKit is engine testing. Linux host unsupported. See docs/REMEMBER_AND_WEB.md.

Older checkpoints below are historical.


## Current checkpoint — Computer Remote 0.7, 2026-11-02

Final 0.7 delivery verification:
- Full native/protocol suite:33 passed. Android instrumented suite:20 passed.
  Final assemble/lint after a navigation-label spacing adjustment passed with
  0 errors /19 warnings. No functional code changed after those instrumented checks.
- Final full emulator flow passed: pin/pairing, optional permission recovery,
  preview/direct drag/trackpad, retained session on rotation, live/manual keyboard,
  media seek/Back, Apps discovery/search/launch, brightness, cancelled power action
  and disconnect. Screenshot Apps panel reviewed; nav labels then made single-line
  with smaller padding so Keyboard no longer wraps awkwardly on five-tab navigation.
- Installed ~/Applications/Computer Remote.app0.7.0: strict/deep signature, health200
  name Computer Remote, same certificate-pinned designated requirement. Legacy named
  generated app replaced. Existing input/screen permissions remained Allowed.
- Actual installed Mac app captured800x517 JPEG, moved pointer8px and restored it.
  Authenticated /apps returned126 apps. Its discovered Calculator ID launched the
  actual Calculator app; only the new test instance was terminated and absence was
  confirmed. Test session disconnected. No permission reset or private identity change.
- APK label Computer Remote, versionCode8, versionName0.7.0-internal verified by aapt.
  All three new ComputerRemote0.7 archives passed CRC checks and exclude signing/
  .computerremote runtime state. Mac ZIP and Windows source ZIP are in artifacts/.
- Native AppCatalog review verified launch uses snapshot only and slow discovery
  never holds snapshot/input lock. No remaining reviewer blocker.
- Physical-phone Wi-Fi/TV perceived latency and Windows runtime remain unmeasured.
  Preview remains a60fps target; final demo status was about31fps, not guaranteed60.


User requested native trackpad debugging, renamed app to Computer Remote and
added access/launch of computer apps. All three changes are in this build.
- Public outputs: ComputerRemote-0.7-internal.apk; ComputerRemote-Mac-AppleSilicon-0.7.zip;
  ComputerRemote-Windows-source-0.7.zip. Android code8/version0.7.0-internal;
  Mac0.7.0 build9, installed ~/Applications/Computer Remote.app.
- 0.9.1 settled every internal identifier on Computer Remote: package and bundle
  `dev.computerremote`, QR scheme `computerremote://`, Qt/TLS state under
  ComputerRemote/Computer Remote. The desktop copies its certificate and remembered
  phones from the Sofa-era directory on first launch; macOS asks for Accessibility
  and Screen Recording once more for the new bundle identity, and Android is a fresh install.
- Root latency: macOS CGPreflightScreenCaptureAccess took ~14ms and was invoked on
  every pointer command inside input lock. Desktop input now calls only uncached
  AXIsProcessTrusted (~0.001ms), while full status polling runs outside input lock.
  FrameInput now immediately sends the leading movement, coalescing later samples.
- Controlled local TLS/mock-pointer benchmark: 15.248ms median before vs0.212ms
  after; p95 19.939 vs0.302ms. Not a physical Wi-Fi/end-to-end latency measurement.
- /apps authenticated GET, launch_app with discovered opaque32hex ID; no arbitrary
  paths/commands. AppCatalog snapshots apps; launch never scans. Slow refresh runs
  outside snapshot and input locks. Phone has searchable Apps tab and Refresh.
- Standard Mac app roots/Utilities/menu-bar apps and Windows Start apps included;
  portable/unregistered apps outside those locations may not appear.
- 33 companion tests and20 Android tests passed; build/lint success. Reviews found
  no remaining blockers after fixing slow-rescan launch regression.
- See docs/TRACKPAD_LATENCY_0.7.md and docs/APPS.md; final verification below.

Prior sections are historical and may use older names or results.


## Current checkpoint — 0.6, 2026-11-02

Final 0.6 verification:
- Final assembleDebug/lintDebug/connectedDebugAndroidTest: success, 18 tests,
  0 lint errors / 18 warnings. Companion suite: 25 passed.
- Full emulator_smoke.py --denied passed on the final APK: optional-preview consent
  recovery, pairing/pin, preview, trackpad/direct drag, portrait/landscape session
  retention, live/manual typing, seek controls, browser Back, brightness commands,
  media/power cancellation and disconnect. One timing-sensitive check now waits
  up to 5 seconds for the actual asynchronous permission-help callback, rather
  than assuming completion after 0.5 seconds.
- Final rendered status correctly shows Display 1, not Android Display.toString().
  Screenshot review covered Media, Keyboard, Tools and landscape Remote. Fast
  generated-demo preview was about 34–39 drawn fps; 60 remains a target, not achieved
  sustained preview. This does not measure physical Wi-Fi or native cursor rate.
- Installed ~/Applications/Computer Remote.app is 0.6.0, same signing requirement as
  prior local signer; strict/deep codesign and HTTPS health200 passed. Actual
  installed app reported input/screen allowed, captured 800x517 live JPEG, moved
  the pointer 8 pixels and restored it. Test session disconnected afterward.
- Real media seek/brightness effects across players/displays and Windows runtime
  remain unverified; they are not established by demo commands/mock tests.
- Final artifacts: ComputerRemote-0.6-internal.apk, ComputerRemote-Mac-AppleSilicon-0.6.zip,
  ComputerRemote-Windows-source-0.6.zip. ZIP CRC checks passed and no LocalSigning or
  .computerremote state directory is included. Both client and companion updates needed.


User approved docs/superpowers/specs/2026-11-02-sofa-remote-controls-design.md.
Plan and execution ledger are under docs/superpowers/plans/2026-11-02-controls*.
Current APK code6/name0.6.0-internal; Mac 0.6.0 build7. Both must update together.
See docs/CONTROLS_0.6.md for profiles, pixel scroll, preview and brightness limits.
- FrameInput vsync-accumulates motion, flushes barriers, clears on pause/disconnect.
- CommandQueue saturation drops stale queued work and allows safety release.
- Native scroll conserves fractions; Quartz continuous pixel / Windows small wheel.
- Completion-paced preview modes 60/30 targets, drawn-frame FPS + RTT display.
- MediaPanel adds ±10s known profiles + explicit Generic fallback, fullscreen,
  volume/track controls; Back sends computer history shortcut. Presentation in Tools.
- Brightness built-in-display only; bounded outside pointer lock, single-flight,
  queued work checked against active session. No TV backlight/DDC/CEC guarantee.
- cancelGesture prevents delayed long press after pause. Configuration changes
  rebuild compact/landscape UI while retaining API/session. Both surfaces use saved
  scroll sensitivity. Review caught these and verified fixes with no blockers.
- 18 Android instruments and 25 companion tests passed; build/lint success.
- Mac build script retains SAME local signing certificate as 0.4.1/0.5.
- Native Mac pixel + brightness event construction verified with event posting
  mocked; actual display brightness/media player behavior not verified by mock tests.
- Emulator walkthrough and final installed app verification: consult latest report.

Prior checkpoints below are historical.

## Current checkpoint — Mac 0.4.1, 2026-11-02

User reported Done/recheck apparently broken despite an enabled Settings switch.
macOS tccd logs confirmed the existing Accessibility requirement matched the old
ad-hoc cdhash, not the running new build. An enabled switch was not proof that
the current process had permission.

- Done always dismisses setup; permission enforcement remains in the server.
- Separate Check permissions again gives visible denied/ready feedback.
- Startup callback rechecks input access before opening setup.
- Repair old approval is shown after failed checks for packaged apps, requires
  explicit confirmation, and runs tccutil reset for ONLY dev.computerremote.desktop
  and the missing service. It never grants access; Cancel does nothing.
- Mac build command is now `.venv/bin/python scripts/build_mac.py`. It signs
  with a preserved local certificate and pins its fingerprint in the designated
  requirement. Private material: ~/Library/Application Support/ComputerRemote/LocalSigning/.
  Never delete, regenerate casually, archive or publish that directory. No user
  keychain identities were reused and no system trust or privacy approvals changed.
- Same designated requirement verified before/after rebuilding changed code.
  Self-signed internal certificate; NOT Developer ID signed or notarized. A fresh
  user consent is required when moving from the old ad-hoc identity.
- Installed current signed copy: ~/Applications/Computer Remote.app. Archive:
  artifacts/ComputerRemote-Mac-AppleSilicon-0.4.1.zip. Android 0.4 unchanged/compatible.
- Verification: 16 Python tests passed; expanded source GUI smoke passed (Done,
  feedback, optional preview, allowed startup, repair Cancel and scoped reset
  mocked); installed signature strict/deep verification passed; HTTPS health 200.
- Real input permission/control needs user approval of the final installed signer.
  Do not claim cursor or live preview works until verified. Avoid running old
  artifacts/dist copies. Future builds must use build_mac.py.

The entries below are historical and may contain obsolete signing/build guidance.


## Previous requested change — version 0.4

Screen Recording is now optional. Every new phone pairing starts with trackpad
only; there are no frame requests until explicit preview opt-in. Permission banner
only mentions screen access if preview was chosen. Enable preview with missing
screen permission shows consent explanation and Cancel; confirmation opens the
desktop's optional screen step using permission_help feature=screen. Basic control
and initial Mac setup only require input permission.

Desktop initial wizard only opens for missing input access. Screen step is hidden
behind an unchecked optional-preview checkbox; Done succeeds when input is granted
and screen is denied. Explicit screen setup checks the checkbox. No native screen
permission request occurs until the user presses that permission button.

Artifacts: ComputerRemote-0.4-internal.apk and ComputerRemote-Mac-AppleSilicon-0.4.zip.
Current installed Mac copy was NOT replaced during this change, to avoid invalidating
its consent while testing. Internal ad-hoc signing caveat still applies to updates.
Recommendations are in docs/ONBOARDING_IMPROVEMENTS.md; they are proposed, not built.

## Latest fix — 2026-11-02, version 0.3

User reported screenshot with Screen Recording error and Accessibility toast;
pairing succeeded but both OS permissions were denied. Also reported landscape
scanner. Reference: Remote Mouse's official FAQ uses Help → Grant Access wizard.

Changes:
- Dedicated QR capture activity declares `fullUser`, removing library's landscape
  default; ScanOptions disables orientation locking. Actual emulator checks passed
  portrait 1080×2220 and landscape 2220×1080; original emulator settings restored.
- Companion reports input/screen permission state in authenticated info and heartbeat.
- Android shows compact missing-permissions banner and Fix permissions on Mac;
  suppresses denied input/preview requests. Heartbeat restores controls after grants.
- Authenticated permission_help command opens Qt Grant Access checklist through a
  queued signal; never changes OS approvals. Wizard shows exact running bundle path,
  separate grant steps, Finder reveal, quit/reopen, and refreshed permission status.
- Removed consecutive automatic OS prompts in favor of guided setup on missing access.
- Installed current Mac copy at `/Users/sachin.kanyal/Applications/Computer Remote.app`.
  Old `dist` process stopped. New copy is running, HTTPS health returned 200.
  Never altered the TCC database or granted permissions on user's behalf.

Artifacts: `artifacts/ComputerRemote-0.3-internal.apk` and
`artifacts/ComputerRemote-Mac-AppleSilicon-0.3.zip`. Both updates are needed.
Verification: 16 companion tests, 7 instrumented Android tests, build/lint
(0 errors/13 warnings), real scanner orientation checks, full simulated-denied →
granted emulator walkthrough, source desktop wizard smoke, packaged signature and
health. Only placeholder copy changed after the seven Android tests; final build/lint passed.

IMPORTANT: Actual user's Mac control still needs verification AFTER they approve
the current app. An async question asked them to approve the named copy in
Accessibility and Screen Recording, quit/reopen and report status; no answer yet.
Do not claim live cursor/keyboard now works. App remains ad-hoc signed; a changed
build can require renewed consent. No Developer ID signing/notarization performed.

Older checkpoints follow; prioritize this section for current artifacts/state.

## Latest checkpoint — 2026-11-02

Desktop GUI and Mac app packaging are implemented. `companion/gui.py` displays
the QR, network selection, pairing status, fresh-code button, and live permission
status. It requests missing macOS permissions once on first launch and provides
buttons to open the relevant settings. macOS still requires user approval.

- Mac Apple Silicon app: `dist/Computer Remote.app` (102 MB); archive at
  `artifacts/ComputerRemote-Mac-AppleSilicon.zip`. Ad-hoc signature verified. Not
  notarized or built for Intel. Source UI smoke test passed: QR rendering,
  refresh, HTTPS health, shutdown. Packaged app previously returned health 200.
- Android: `artifacts/ComputerRemote-0.2-internal.apk` (QR scanner, collapsed manual
  fallback, desktop-app permission guidance). Build passed; lint 0 errors/12
  warnings. QR parser/gesture instrumentation: 6 passed in preceding QR change.
  Physical-camera decode-to-pairing still not verified.
- `artifacts/ComputerRemote-Windows-source.zip`: runnable UI source plus start/build
  scripts. Python 3.11+ required. Windows executable not yet built or tested.
- Source launchers now start GUI. CLI remains `python -m companion.server`.
- Latest companion suite: 13 passed. Desktop smoke rechecked 2026-11-02.
- Desktop dependencies: `companion/requirements-desktop.txt` (PySide6-Essentials
  6.8.3 for macOS 12 compatibility, PyInstaller).
- Build Mac: `.venv/bin/python -m PyInstaller --noconfirm ComputerRemote.spec`.
- Build Windows on Windows using `Build-Windows.bat`; no cross-build from Mac.

Historical checkpoint below is retained for remaining verification tasks; its
artifact names, process IDs and usage reading may be stale.

Updated: 2026-10-30, approximately 18:27 IST. User already switched to Luna High
and asked to continue. Do not restart requirements gathering.

## User intent and authorization

Build an original Remote Mouse-like Android app with premium-style features
included, controlling both Mac and Windows on the same Wi-Fi. User connects the
computer to a TV with HDMI and controls it from the couch. Additional requirement:
live computer-screen preview on the phone with direct tap/drag, PLUS a separate
relative trackpad. Broad compatibility; personal/internal use first, public release
later. Kotlin Android + Python companion were explicitly agreed. User authorized
building and self-testing in an emulator. User enabled macOS Screen Recording and
Accessibility during this session. No cloud, subscriptions, store release now.

## Current outcome

Working first internal build, NOT finished feature parity or release-ready.

- APK: `artifacts/ComputerRemote-0.1-internal.apk` (881 KB, debug signed).
- SHA-256: `42d6842814631a75a1937dfa5ee3e8ba2169ae3e555b9e1d6faec6ae9e26c086`.
- Android build succeeds; lint **0 errors, 11 warnings**.
- **12 Python tests pass**; **5 Android instrumented gesture tests pass**.
- Full emulator demo walkthrough **passes**: exact certificate comparison,
  pairing, JPEG decode/display, trackpad commands, preview drag/release, keyboard,
  media commands, power-dialog cancellation, disconnect/token revocation.
- `artifacts/demo-smoke.json` and screenshots record that walkthrough.
- Real Mac screen capture separately succeeded: 117,836-byte JPEG at requested
  1280 width. Two displays detected: 1728×1117 at (0,0), 1920×1080 at (-82,-1080).
- **Real Mac preview through Android passed.** Fresh companion, certificate-pinned
  pairing, and a real Mac JPEG appeared in emulator at ~60 ms reported latency.
  Evidence: `artifacts/live-preview.png` (private desktop content; keep local).
- Screen Recording and Accessibility APIs both returned true. Real mouse/keyboard/
  media actions remain unverified: cursor position probes were inconclusive while
  the pointer appeared to be moving. Do not claim host input works until isolated.
- Windows and physical Android phone have not been tested.

## Repository map

- `companion/core.py`: validation, auth, coordinate mapping.
- `companion/server.py`: HTTPS routes, local certificate, bounded TLS workers.
- `companion/desktop.py`: mss/Pillow capture, pynput input, pyperclip, OS actions.
- `android/.../RemoteApi.kt`: pinned TLS, handshake-only identity probe.
- `android/.../ControlSurface.kt`: preview and trackpad gesture engine.
- `android/.../MainActivity.kt`: connection, screens, requests, lifecycle, sensors.
- `android/.../Ui.kt`: shared native layout/style helpers.
- `scripts/emulator_smoke.py`: ADB-driven walkthrough, creates own demo server.
- `Start-Mac.command`, `Start-Windows.bat`: terminal companion launchers.
- `docs/design.md`, `docs/PLAN.md`, `docs/TEST_REPORT.md`, root `README.md`.

No git repository/commits existed; do not assume previous SHAs or a remote.

## Important fixes already made

7. Current follow-up adds desktop-generated `computerremote://pair` QR codes and a
   native Android QR scanner. Scan is primary; manual entry is collapsible. QR
   includes address, short-lived code, and certificate pin; scanned pin is checked
   against the TLS certificate before pairing. Follow-up to validate scanner
   decoding against the terminal QR and regenerate/distribute the APK is in flight.

1. TLS handshake moved off the accept thread, timeout 5 seconds, max 32 workers.
   Regression: stalled TCP client cannot block a healthy TLS client.
2. Heartbeats carry desired held mouse buttons. Desktop reconciles them, so a
   dropped button-up doesn't leave dragging stuck. Disconnect/pause release too;
   three-second desktop watchdog releases on lost connection.
3. Two-finger scroll marks gesture moved, preventing accidental right-click when
   only second finger moves. Instrumented regression passed.
4. Detached touch views tolerate null parent (regression passed).
5. Status text is throttled to once per 3 seconds; changing it on every preview
   frame flooded accessibility events and made UIAutomator return stale XML.
   Smoke test now rejects dumps that did not refresh.
6. macOS Accessibility API is `HIServices.AXIsProcessTrusted()`, NOT Quartz.

Reviewer `/root/review` found items 1–3; all were fixed and tested. Do not repeat
the entire review or spawn more agents just to preserve process ceremony.

## Environment and exact commands

Workspace: `/Users/sachin.kanyal/Desktop/mobile-pc-control`.
Python: `.venv/bin/python` (Homebrew Python 3.11). Installed dependencies already
present; `companion/requirements-macos-tested.txt` records resolved versions.
SDK: `/Users/sachin.kanyal/Library/Android/sdk`.
JDK: `/Library/Java/JavaVirtualMachines/temurin-17.jdk/Contents/Home`.
Emulator: `emulator-5554`, AVD `Pixel_3a_API_34_extension_level_7_arm64-v8a`.

Run Python suite from workspace:

```sh
.venv/bin/python -m unittest discover -s companion/tests -v
```

Run Android build/tests from `android/` (installed Gradle avoids another download):

```sh
JAVA_HOME=/Library/Java/JavaVirtualMachines/temurin-17.jdk/Contents/Home \
ANDROID_HOME=/Users/sachin.kanyal/Library/Android/sdk \
/Users/sachin.kanyal/.gradle/wrapper/dists/gradle-8.11.1-all/2qik7nd48slq1ooc2496ixf4i/gradle-8.11.1/bin/gradle \
--no-daemon :app:assembleDebug :app:lintDebug :app:connectedDebugAndroidTest
```

Gradle's connected tests uninstall the app afterward; reinstall before UI smoke:

```sh
/Users/sachin.kanyal/Library/Android/sdk/platform-tools/adb -s emulator-5554 install -r android/app/build/outputs/apk/debug/app-debug.apk
.venv/bin/python scripts/emulator_smoke.py
```

Local socket binding, SDK/Gradle cache writes, ADB/emulator, screen APIs, and
dependency network access needed `require_escalated` in this environment. Use
normal approval tool parameters if required; don't bypass sandbox restrictions.
Many prefixes were already approved. Use `login:false` to avoid unrelated RVM warnings.

## Running processes at handoff

- Emulator tool session `29780`: keep open for continuation.
- Old demo companion PID 68546 (port 8765) and old live companion PID 71248
  (port 8766) were stopped during continuation.
- Current live companion PID 79202, loopback port 8767, was stopped after test.
  Pairing codes are expired and must never be reused.
- Smoke session 58248 finished successfully; port 8767 server stopped.
- Emulator process remains running; after live capture ended, display selector was
  changed to Display 2 (1920×1080). The companion was already stopped, so a live
  frame from that display did NOT arrive. Final foreground screen shows connection
  error and empty preview; restore with a newly paired companion.
- `.computerremote/` contains local TLS private key; never commit/share it.
- No background build/test remains running from the final verification.

## Next steps (do in order)

1. Live Mac preview check is complete. Don't repeat it without a code change/new
   issue. `artifacts/live-preview.png` is a private desktop screenshot.
2. Verify streaming external display 2. Selector interaction passed, but the
   previous screenshot was taken after its companion had stopped. It is detected
   at (-82,-1080), 1920×1080.
3. Coordinate a quiet moment with user before actual cursor verification; previous
   tests read different coordinates while the user appeared to be using the Mac.
   Check native event dispatch and restore position; never test shutdown/restart.
4. Inspect saved demo screenshots for layout (only pairing/remote were visually
   inspected so far); fix substantive defects and rerun only affected checks.
5. Improve remaining feature gaps per PLAN, then update APK and README honestly.

## Usage/model preference

User requested economical model switching and switched to GPT-6 Luna High.
Last meter showed 98% consumed on five-hour window and 15% on weekly. Read
`mcp__codex_app__get_usage_limits` only at milestones. Limits are account-wide;
switching model doesn't reset them. Recommend Luna High for focused follow-up,
6.1 Sol default for hard debugging. User asked to continue after switching. No
goal object was created.

### IMPORTANT live permission diagnosis, after v0.3 delivery

User twice reported Allowed, but installed API+window still showed false/false.
System tccd logs confirm stale code requirement (old cdhash 5ec599… vs current
ed9a781…). This is not a network fault. Settings toggle was visibly enabled.
Used supported app-specific `tccutil reset Accessibility dev.computerremote.desktop`
and `tccutil reset ScreenCapture dev.computerremote.desktop` after stopping app;
both resets succeeded. Reopened the SAME build. Awaiting user approval response.
Do not rebuild now. Latest actual .app: ~/Applications/Computer Remote.app.
`scripts/verify_installed_mac.py --code CURRENT_CODE` authenticates with current
GUI code (obtain via app window screenshot), reports permissions, captures JPEG,
then tests an 8-pixel move+restore via the installed server. It does not click or
type. It replaces/revokes phone session; user should rescan afterward.
