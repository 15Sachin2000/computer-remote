# Computer Remote UI audit — 0.9

Shared layout: Remote, Keyboard, Media, Apps, Tools. Pointer/scroll sliders live in Tools in both clients, with a Remote shortcut. Existing browser speed preferences preserved. Matching keyboard key groups and New line label. Media includes labelled Volume controls, player profiles and generic Seek labels. Browser gains desktop navigation/app launch, clipboard text transfer (manual copy fallback), power actions with confirmation, preview quality/large view and light appearance.

Volume finding: user meant phone hardware buttons. Android native can intercept them; browsers do not reliably expose those keys to websites. Browser now explains this beside its volume buttons. Desktop media volume_down was physically tested on Mac, output7→0 and restored7. No claim that browser hardware keys are fixed. HDMI devices may manage volume independently.

Other fixes: browser command timeout8s, stale response guard, preview blob cleanup on disconnect, release on display switch, media profile persistence, Apps cached read vs explicit rescan.

Browser limitations remain explicit: phone volume buttons, gyro/air mouse and native speech/OS clipboard integration differ by browser. Voice input uses the phone keyboard microphone. Browser clipboard falls back to visible text when copying is restricted. No native iOS application exists. Windows runtime and physical iPhone still unverified. This audit does not establish universal device/player support or steady60fps.

Verification: see artifacts/parity-python.log, parity-android.log, parity-chromium-final.log, parity-webkit-final.log and parity-mac-build.log. Final handoff must state actual completed checks, not planned checks.
