# Computer Remote 0.8: remembered computers and web access

## Android: pair once, then tap Connect

Install the 0.8 APK and update the companion. Pair once with its native QR/code.
The phone then lists the remembered computer. Opening the app does NOT connect
by itself: press Connect. A fresh session is created without another QR or code,
even after the companion restarts or its ten-minute pairing window expires.
Disconnect ends the active session and retains trust.

Credentials are encrypted with the app's Android Keystore AES-GCM key; the desktop
persists only hashes in its private trusted_devices.json. Existing certificate pins
remain mandatory. Trust remains until forgotten/revoked; sessions last up to 12 hours.

Forget removes trust from the phone and tries to revoke it on the computer. If the
computer is offline, use Help → Remembered phones → Revoke selected phone there.
Revoke also ends that phone's active session. One client controls a companion at a
time; connecting another client ends the previous client's session.

When a saved address fails, Android tries local service discovery and verifies the
original certificate pin before sending credentials. A spoofed discovery record
cannot replace that pin. Guest networks/routers can block discovery; use the saved
computer's Address button to update its address without re-pairing.

## Browser / iPhone / iPad

1. Open Computer Remote on the computer and press Web remote / iPhone.
2. Use your phone's Camera/browser to open its web QR/link on the SAME Wi-Fi.
   The native app's pairing scanner is for the separate native QR.
3. The desktop uses a self-signed HTTPS certificate. The browser may show a
   certificate warning on first use; only approve your own computer/certificate.
   If unsure, stop and verify the URL and certificate. This build does not bypass
   browser certificate checks, install trust profiles or expose a public website.
4. Enter the displayed six-digit pairing code. Leave Remember checked only on a
   browser you control. Subsequent visits show Connect; they do not auto-connect.
5. For a Home Screen shortcut on iPhone: Safari → Share → Add to Home Screen
   (Open as Web App where available). A standalone web app may use a separate
   browser storage context and need its own initial pairing.

Desktop 0.8.1 uses the selected local IP in the web QR by default: some phone
browsers cannot resolve .local even when the computer publishes it successfully.
Scan again after an IP change. The stable .local URL remains an optional alternative;
changing origins/IP addresses creates a different browser storage context. The
browser stores its random credential in that origin's local storage. Clearing
browser data requires pairing again. Native Android Keystore encryption is a
separate protection; browser local storage is not claimed to be Keystore storage.
Browser identity relies on the browser's certificate trust decision; native Android
also enforces its stored certificate fingerprint itself.

The web remote provides trackpad/tap/hold-drag/two-finger scroll, direct preview
dragging, optional JPEG preview, live keyboard, media profiles, Back, Apps and basic
brightness/presentation/power controls. No internet relay or outside-Wi-Fi access
was added. Preview is a lightweight JPEG feed, not guaranteed 60 fps/video/audio.
Browser/OS limitations can affect protected video and mobile touch behavior.

## Platform status

| Role | Status |
|---|---|
| Android native client | APK built, instrumented/emulator tests passed |
| macOS companion | Apple Silicon app built/tested; local internal signing |
| Windows companion | Matching source/adapters updated; executable/runtime NOT tested on Windows |
| iPhone/iPad | Web remote; mobile WebKit tested, physical iPhone/iPad NOT tested |
| Native iOS client | Not implemented; no IPA/Xcode client project exists |
| Other modern browsers | Standards-based web client; compatibility not exhaustively tested |
| Linux desktop companion | Not supported |

The APK is Android-only. macOS/Windows use their companion. An iOS native app would
need a separate client/build/signing workflow; it is not obtained by converting APK.

Sources: [Apple Home Screen web apps](https://support.apple.com/guide/iphone/iphea86e5236/ios),
[Apple personal-device development](https://developer.apple.com/help/account/basics/about-your-developer-account),
[Android network discovery](https://developer.android.com/develop/connectivity/wifi/use-nsd),
[python-zeroconf API](https://python-zeroconf.readthedocs.io/en/latest/api.html).

### Android 17 browser setup
If Chrome shows ERR_TOO_MANY_RETRIES before the page loads, check Android Settings → Apps → Chrome → Permissions → Nearby devices / Local network. Chrome needs local-network access; restart Chrome after granting it. This is separate from the companion’s self-signed HTTPS approval. Verified on the user's physical Android17/Chrome156 device.

### Pointer and keyboard controls (0.8.2)
Browser Remote has saved pointer and scroll speed sliders (0.5–6x). Native Android has these in Tools. New line sends Shift+Enter; Enter remains Enter. The focused application decides whether the shortcut inserts a newline.
