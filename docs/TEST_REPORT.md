# Test report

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


## 0.6 controls and UI — 2026-11-02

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


- 25 companion tests passed: new command bounds/profiles, fractional conservation,
  exact profile mappings/editable rejection, browser Back, brightness timeout and
  input lock independence, plus existing protocol/auth/TLS/keyboard tests.
- 18 Android instrumented tests passed: frame accumulator/barriers/clear, queue
  saturation safety release, fine scroll, delayed-press cancellation, media button
  dispatch and existing gestures, QR, typing tests.
- Android debug assembly/lint passed. Warning count is recorded in final log;
  warnings include old target/deprecated APIs and untranslated dynamic strings.
- Independent review identified four issues (pause timer, rotation, preview scroll
  setting, stale brightness jobs); fixes were independently verified with no
  remaining blocking finding.
- Native Mac continuous scroll and brightness events were constructed successfully
  with CGEventPost mocked; no desktop input/brightness changed by that check.
- Mac 0.6 designated requirement equals previous local certificate requirement.
- 60fps is a preview target; actual drawing FPS is reported. No universal 60fps,
  any-player exact seek, TV brightness or Windows runtime verification claim.


## Mac 0.4.1 permission dialog fix — 2026-11-02

- 16 companion unit/integration tests passed.
- Desktop GUI smoke passed: Done dismisses denied setup, Check again displays
  feedback, allowed input prevents startup wizard, optional screen setup remains
  independent, repair Cancel does nothing, confirmed repair targets only this
  bundle/service (native reset mocked; no privacy reset during verification).
- Final installed app: codesign --verify --deep --strict passed; HTTPS health 200.
- Rebuilt app retained the same certificate-pinned designated requirement despite
  changed executable content. Signing is local/self-signed, not Apple notarization.
- Actual Mac cursor/preview remains pending final signer approval; Android was
  unchanged in this fix, so preceding Android results apply to APK 0.4.

Historical reports follow.


## Version 0.4 — optional preview

16 companion tests and 7 Android instrumented tests passed. Android assemble and
lint passed (0 errors, 13 warnings). Source desktop UI smoke verified initial
preview opt-out, hidden screen step, completion with input=true/screen=false, and
explicit opt-in requiring screen approval. No OS privacy settings were modified.

The emulator optional-preview walkthrough confirmed: no initial screen requests,
input control while screen permission remains false, Cancel keeps preview off,
opt-in opens the screen-specific setup, and frames start after simulated screen
approval. Test uses demo input and simulated permissions; this does not establish
that an unapproved real Mac can be controlled.

Full final walkthrough completed, including relative/absolute drag release,
keyboard/media, cancelled power action, and token revocation on disconnect.
Evidence: `artifacts/permissions-denied-smoke.json` with mode permissions-recovery.
The input helper now waits for focused text to be fully entered before closing
the emulator keyboard, and the drag assertion waits for the asynchronous network
release rather than assuming delivery within a fixed half second.
Mac 0.4 bundle signature verified; distributable archive built. Windows source
archive refreshed; no Windows executable/runtime test performed.

## Latest regression verification — 2026-11-02, v0.3

- Companion suite: 16 tests passed, including permission reporting, Help command
  without existing input access, and denied input rejected before OS dispatch.
- Android: 7 instrumented tests passed, build/lint passed (0 errors, 13 warnings).
- Actual scanner emulator test passed portrait 1080×2220 and landscape 2220×1080;
  device rotation settings restored. Screenshots: `scanner-portrait.png`,
  `scanner-landscape.png`.
- `scripts/emulator_smoke.py --denied` passed: denied-state guidance, no input or
  screen requests while blocked, desktop help requested, then simulated approval
  automatically restored frames, drag/trackpad, keyboard/media, and disconnect.
- Updated desktop smoke opened the Grant Access checklist through the command
  callback, verified blocked/allowed labels and closing after simulated grants.
  `artifacts/grant-access.png` is a source-test screenshot with simulated states.
- Packaged Mac signature verification passed; installed app's health returned 200.
- User's ACTUAL Mac input/preview after approval remains unverified; approval is
  required for the current named copy. No privacy settings were bypassed or reset.

## Passed

- Python: `python -m unittest discover -s companion/tests -v`: **13 tests passed**.
  Includes auth expiry/lockout, invalid commands, monitor edge mapping, HTTP
  authorization, clipboard, revocation, lost-button-up recovery, stalled TLS client.
- Android: Gradle assembleDebug and connectedDebugAndroidTest: **6 tests passed**
  on Pixel 3a Android 14 ARM64 emulator. Covers address validation, trackpad taps,
  relative scaling, preview letterboxing/display ID/cancel release, two-finger
  scrolling without accidental right click.
- Android lint: **0 errors, 11 warnings**. Warnings include English inline text,
  old target SDK, custom trust manager, and code-only custom-view constructor.
  Custom TLS trust uses exact user-verified SHA-256 pin for all authenticated
  traffic; initial probe only performs handshake and sends no credentials.
- `scripts/emulator_smoke.py`: **passed full demo walkthrough**. Pairing, certificate
  comparison, preview frames, relative/absolute gestures, keyboard/media requests,
  cancelled power action sends nothing, disconnect revokes session.
- Mac capture: actual JPEG frame captured successfully; both displays enumerated.
- Full live Mac-to-Android preview passed with pinned TLS pairing. The actual Mac
  desktop appeared in the emulator; app reported ~60 ms frame latency. Evidence:
  `artifacts/live-preview.png` (contains private desktop content; keep local).
- Mac permission APIs: Screen Recording and Accessibility eventually both true.
- Pairing QR schema tests pass in Android instrumentation and Python; QR
  generation created a 49×49 matrix.
- Scanner activity opened in the Android emulator and camera permission prompt
  appeared. The external QR scanner view rendered against the emulator camera.
  Scanner has not yet decoded a physical QR into a real pairing session.

## Not yet verified / inconclusive

- Display 2 selection UI changed successfully to 1920×1080. Its stream did not
  arrive: the companion had already stopped, and the screenshot showed the expected
  disconnect error. Both monitors enumerate in the companion; live display 2 frame
  remains unverified.
- Actual cursor movement: two direct tests did not show expected position/restore.
  Likely concurrent local mouse activity; cause is NOT established. No pass claim.
  pynput and Quartz read APIs agreed when compared separately.
- Real keyboard/media/app launch/power actions have not been exercised. Power
  cancellation only was tested; avoid disruptive power tests on user's computer.
- Windows behavior, physical phone, gyroscope, voice provider, clipboard OS
  integration, network loss, rotated/small screens need testing.

## Evidence

- `artifacts/demo-smoke.json`
- `artifacts/pairing.png`, `demo-preview.png`, `keyboard.png`, `media.png`, `tools.png`
- `android/app/build/reports/androidTests/connected/debug/index.html`
- `android/app/build/reports/lint-results-debug.html`

Older `after-pairing.png`/`smoke-debug.png` are debugging captures, not current
success evidence. Do not confuse generated demo image with real desktop capture.

## Regressions fixed

Detached view null-parent crash; spurious right-click after two-finger scroll;
accept-thread blocking TLS handshake; stuck drag after lost release; rapidly
changing status text causing stale UIAutomator dumps. Relevant tests passed.

## Desktop window verification — 2026-11-02

`QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/desktop_smoke.py` passed:
window creation, QR pixmap, pairing-window refresh, HTTPS health and clean shutdown.
The screenshot is `artifacts/desktop-window.png`. macOS bundle built successfully
and `codesign --verify --deep --strict` passed. It is an Apple Silicon, ad-hoc
signed internal app, not a notarized release. Windows source is packaged but no
Windows executable or Windows runtime behavior has been verified.

## Live Mac verification blocker — 2026-11-02

The installed app still reported input=false/screen=false despite enabled switches.
Read-only tccd logs established the cause: `Failed to match existing code requirement`
for `dev.computerremote.desktop` / Accessibility, comparing the old build cdhash
`5ec599d9ec35b892a5f9bf6e47f15381a7264f0e` with current
`ed9a781782ea92757755dee191e54bc53ebcfda5`. The Settings UI showed Computer Remote enabled,
so the on-switch alone was not proof that the current binary was approved.

Stopped the app, used Apple's supported `tccutil reset Accessibility
 dev.computerremote.desktop` and `tccutil reset ScreenCapture dev.computerremote.desktop`
to clear ONLY this app's stale decisions, then reopened the unchanged build.
Both commands reported successful resets. No approval was granted automatically.
User was asked for fresh approval after this scoped reset. Actual control test is
still pending that response. Do not rebuild or replace the app before verification.
