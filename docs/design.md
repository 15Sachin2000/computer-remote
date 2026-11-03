# Computer Remote — internal build

Android phone controls a Mac or Windows computer connected to a TV over HDMI.
Same LAN only; no cloud account or subscription. Kotlin native Android app,
Python desktop companion. Android 8+ (API 26); intended desktop targets macOS
12+ and Windows 10/11. Those are targets, not a claim of device certification.

## Implementation decisions

HTTPS with a locally generated certificate. The phone displays its SHA-256
fingerprint for comparison with the companion before sending a pairing code.
Pairing opens for ten minutes; five failures cause a one-minute lockout.
Tokens are in memory, expire after twelve hours, and are revoked at server exit.
One controlling phone at a time. No shell command endpoint.

Screen capture is requested on demand as JPEG snapshots, up to ~8 frames/sec,
with selectable monitor and reduced resolution. No audio/video codec streaming
in this first internal version. Preview coordinates map to the selected monitor,
including negative origins and Retina scaling. Preview supports touch drag;
relative trackpad supports tap, long-press drag, and two-finger scrolling.

Controls: text, keyboard shortcuts, media/volume, presentation, app switching,
allowlisted app launch, explicit text clipboard transfers, gyro pointer, phone
volume buttons, and confirmed sleep/restart/shutdown. Native speech input uses
the phone's installed speech provider. Appearance and pointer speed are adjustable.

## Verification

Protocol/auth tests run without desktop side effects. Emulator exercises pairing,
screens, gestures, and error handling. An explicitly labeled demo companion can
exercise input without touching the host. Live capture is verified separately;
macOS permissions and physical phone/Windows behavior must be recorded honestly.

## Delivery

Debug APK for internal sideloading, runnable Python companion with Mac/Windows
launch scripts, source, test results, and setup documentation. Store signing,
native installers, automatic updates, WAN access, and audio streaming are outside
this internal iteration. No claim of exact parity with undocumented Remote Mouse
features; remaining gaps are listed in README.
