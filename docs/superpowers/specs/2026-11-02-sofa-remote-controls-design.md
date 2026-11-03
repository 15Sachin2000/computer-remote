# Sofa Remote 0.6 controls and responsiveness

The user controls a Mac/Windows computer connected to a TV from an Android phone
on the same Wi-Fi. They request smoother 60fps operation, stronger media controls
including ±10 seconds for any player, computer/browser Back, brightness in Tools,
and a substantial UI/UX improvement informed by current remote apps.

## Proposed behavior

- Input: accumulate motion and fine scroll pixels until the next display frame,
  with a 60Hz target and no stale FIFO backlog. Flush motion before buttons/keys.
  Use native small pixel scroll events on Mac and high-resolution wheel deltas on
  Windows. Preserve cancellation, button release, direct preview drag and optional
  screen permissions. Add adjustable scroll sensitivity.
- Preview: opt-in as before. Add Fast 60fps target, Balanced 30fps and Sharp modes.
  Request one frame at a time and schedule relative to request duration, not a
  coarse independent timer. Show measured FPS and latency. No promise of sustained
  60fps from the current JPEG transport; native encoded video would be a separate
  larger transport change if measurement proves that necessary.
- Media: central large Play/Pause, ±10-second controls to its sides, separate
  previous/next track, compact volume, fullscreen and computer Back. Automatic
  foreground player detection where possible, manual YouTube/Netflix/VLC/Generic
  override. Known profiles use documented shortcuts; generic seek duration is
  player-dependent. Do not claim exact seeking works in every app, steal focus,
  install extensions or request broad new permissions silently.
- Navigation: compact top bar with computer name/connection status and Disconnect;
  four stable bottom destinations. Back control sends browser navigation on the
  computer (Cmd+[ on Mac, Alt+Left on Windows). Android Back leaves a secondary
  tab for Remote, and requests confirmation before disconnecting from Remote.
- Tools: Brightness down/up for supported computer displays; show unsupported
  feedback for HDMI TVs/displays that reject it. Display/preview performance and
  pointer/scroll sliders grouped separately. Presentation controls move here.
  Keep power actions distinct and confirmed.
- Visual direction (builder's choice): retain Sofa Remote's recognizable navy and
  seafoam, reduce oversized promotional text, use readable sentence-case labels,
  large 48dp+ targets and subtle touch feedback. Clear hierarchy rather than many
  identical oversized cards. Controls stay usable portrait/landscape and with IME.
  Palette: ink #101925, surface #1C2939, raised #26394B, text #F1F5F9,
  secondary #A5B7C9, action #70E1C4. Android system sans typography 12/14/18/24sp.

## Constraints and verification

Both APK and companion update together; preserve local Mac signing certificate.
Never grant OS permissions automatically. Record source references and mapping
limits. Test pixel-scroll totals, frame pacing and ordering, media profiles/back,
brightness failures and protocol validation. Run build/lint, Android instruments,
TLS emulator walkthrough, packaged signature/health and visual review of key screens.
Real physical Wi-Fi FPS and app compatibility must remain explicit limitations
unless actually measured. Windows remains source-packaged and untested on this Mac.

## Reference sources

- Remote Mouse media panel: https://blog.remotemouse.net/control-youtube-netflix-more-with-media-remote/
- YouTube shortcuts: https://support.google.com/youtube/answer/7631406
- Netflix shortcuts: https://help.netflix.com/en/node/24855
- Apple pixel scroll API: https://developer.apple.com/documentation/coregraphics/cgeventcreatescrollwheelevent
- VideoLAN default hotkeys: https://videolan.videolan.me/vlc-3.0/libvlc-module_8c.html

## Builder review decisions

- Brightness means the computer's supported built-in display, not the selected
  preview display or HDMI TV. Detect capability and show unsupported feedback.
  No fake dimming overlay or claim of universal TV backlight control.
- Auto media means foreground player; require the player to have focus. Guard
  editable fields where the platform exposes them. Unknown players use explicit
  Generic mode with player-dependent behavior, not an exact-10s claim.
- Pending frame input must capture the session; clear on pause/disconnect. Test
  release barriers and disconnect before a scheduled callback.
- Saturated queues must still accept release/button-up via a safety path rather
  than rejecting them behind motion. Preserve normal ordering when not saturated.
- Brightness operations have bounded timeouts and run outside the input lock.
- The phone's displayed FPS counts accepted/presented frames over elapsed time;
  capture/RTT alone does not establish display frame rate.
