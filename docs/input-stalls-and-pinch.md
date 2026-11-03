# Input stalls and trackpad pinch — 0.9.2

Reported on the downloaded Mac companion using the browser, with screen preview hidden. The exact physical-phone stall has not been reproduced locally; do not describe this release as a verified cure for that device.

## Findings and changes

- The Mac companion did not declare its authenticated remote session as user-initiated work. It now holds an `NSProcessInfo` activity for the lifetime of the authenticated input socket, ending it on close/failure. Revoked/expired idle sockets are closed by an authorization watcher within about one second. This prevents App Nap throttling when its window is covered without preventing idle system/display sleep. This is a plausible contributor, not a measured cause of the reported freeze. Windows/demo sessions do not request a Mac activity.
- HTTP fallback heartbeats synchronously queried screen permissions inside the client's ordered command queue. Current browser and Android clients now request a fast heartbeat (`status: false`); permission refresh still uses `/status` separately. Older clients retain the original heartbeat response. A regression test makes permission probing fail and verifies the fast heartbeat still reconciles held buttons and succeeds.
- Browser ACK counters (`inputTiming` in the browser console) retain count, maximum elapsed milliseconds and count above 250 ms, without input content. The companion logs successful stream commands taking over 100 ms as `slow_input`, with only the validated command kind and elapsed time, in its existing rotating `connections.log`. These distinguish delayed native execution from delayed ACKs on the connection; they do not measure physical cursor presentation time.
- Browser and Android trackpads distinguish two-finger scrolling from pinch. Pinch emits bounded zoom-in/out keyboard shortcuts to the focused computer app. It is not a synthesized native macOS magnification event, and apps without keyboard zoom may ignore it. Two-finger tap remains right click. Browser touch positions are sampled together per animation frame to avoid mistaking sequential horizontal movement events for pinch.

## Verification

- 67 Python tests pass, including activity cleanup and HTTP fallback compatibility.
- 32 Android instrumentation tests pass on the API 34 emulator, including actual ControlSurface pinch dispatch; APK assembly and lint pass.
- Chromium and WebKit mobile browser smoke flows pass (pairing, pointer, preview drag, typing, media, apps, reconnect/revocation).
- JavaScript gesture, ACK-watchdog/backpressure and preview pacing regressions pass.
- 90-second local soak per browser, preview disabled, alternating pointer/scroll input every 16 ms and deliberately delayed permission status (300 ms):

| Browser | ACKs | Maximum ACK time | ACKs over 250 ms | Pending at finish |
| --- | ---: | ---: | ---: | ---: |
| Chromium | 11,349 | 16.3 ms | 0 | 0 |
| WebKit | 9,097 | 21 ms | 0 | 0 |

These are local demo-server timings with no OS input; they are not a physical Android/iPhone Wi-Fi benchmark or a before/after performance claim. The two soak runs also overlapped a local build. The gesture batching change was subsequently checked with its dedicated regression test and fresh browser smoke runs.

The macOS activity API was also exercised directly on this Mac. The rebuilt signed Apple Silicon app is launch/HTTPS/assets smoke-tested. Full physical-phone testing, Windows interaction and Intel Mac interaction remain unverified for this change.

## Retest

Quit the old companion, replace it with the 0.9.2 build, reopen it, and reload the phone's browser page so it loads the bundled controller. Keep preview off, cover/minimize the companion window, then use mouse and scroll for several minutes. Confirm pinch zoom in a browser document. For native Android, install the 0.9.2 APK as well.

If a freeze recurs, record the approximate time and inspect the companion's `connections.log` plus browser `inputTiming`. No keyboard text, clipboard text or session credentials are logged by these timing additions.

Public Vercel/GitHub release downloads are not automatically replaced by local builds.
