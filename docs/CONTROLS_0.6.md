# Computer Remote 0.6

## Input and preview

Touch motion is accumulated until the next Android display frame (60Hz on a 60Hz
phone). This input rate is independent of screen preview. Fractional scroll pixels
are conserved and posted as continuous pixel events on Mac; Windows uses small
high-resolution wheel deltas. Pointer and scroll speed are independent in Tools.

Preview remains opt-in. Fast targets 60fps at 800px JPEG/quality50; Balanced targets
30fps at 1280px/quality65; Sharp targets 30fps at 1600px/quality65. Only one frame
request is in flight. The counter counts distinct images drawn by ControlSurface,
not requests sent or frames decoded. Report actual FPS/latency, not guaranteed 60.
A native encoded-video transport would be future work for reliably high frame
rates on more networks/devices.

## Media

The foreground player must have focus. Auto recognizes YouTube/Netflix in window
labels and VLC by its app/title; use the player selector when detection fails.
- YouTube: J/L seek ±10 seconds; K play/pause; F fullscreen.
- Netflix: Left/Right seek ±10 seconds; Space play/pause; F fullscreen.
- VLC: Alt+Left/Right on Windows, Cmd+Alt+Left/Right on Mac for default short jumps;
  users who changed VLC hotkeys/jump lengths will get those custom values.
- Generic: Left/Right seek; duration depends on the player. Auto rejects seeking
  for an unrecognized player rather than claiming exact 10-second support.
- Global volume, next/previous track and fallback play/pause use operating-system
  media keys. There is no universal exact-seek shortcut for every application.

Editable-focus checks reject shortcut seeking when a text field is detected;
platform/browser accessibility exposure varies. Always focus the player first.
No browser extension, private media API or new Automation permission was added.

## Back, brightness and layout

Computer Back sends Cmd+[ on Mac and Alt+Left on Windows. It navigates the focused
browser/application's history when that app supports the shortcut. Android Back
returns a secondary tab to Remote; from Remote it confirms before disconnecting.

Tools brightness affects supported built-in computer displays. On Mac it uses the
system brightness keys; on Windows it uses bounded CIM brightness calls. HDMI TV
brightness is not universally controllable by a computer, and these buttons do not
claim to change an external TV backlight. There is no fake dimming overlay.
Requests are single-flight, session checked and do not block the pointer lock.

The four bottom destinations remain stable. Media has a dedicated central transport
panel; presentation and power are grouped in Tools. Landscape places preview and
trackpad side by side; rotating retains pairing. Pausing cancels long-press timers
before releasing input. Saturated queues retain a safety-release path.

## Sources

- [Remote Mouse media panel](https://blog.remotemouse.net/control-youtube-netflix-more-with-media-remote/)
- [YouTube keyboard shortcuts](https://support.google.com/youtube/answer/7631406)
- [Netflix keyboard shortcuts](https://help.netflix.com/en/node/24855)
- [VideoLAN default hotkeys](https://videolan.videolan.me/vlc-3.0/libvlc-module_8c.html)
- [Apple pixel scroll API](https://developer.apple.com/documentation/coregraphics/cgeventcreatescrollwheelevent)
- [Android display frame callbacks](https://developer.android.com/reference/android/view/Choreographer.FrameCallback)
- [Windows wheel delta API](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-mouse_event)
