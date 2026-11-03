# Implementation and continuation plan

## Completed foundation

- [x] Version 0.4: preview opt-in, trackpad-only default, separate optional Mac
  Screen Recording step; basic setup completes without screen access.

- [x] Native Kotlin Android app (min API 26), Python Mac/Windows companion.
- [x] TLS certificate comparison, pairing code, expiring session, disconnect.
- [x] Relative pointer, tap, hold-to-drag, two-finger scroll/right-click gesture.
- [x] JPEG screen preview with direct absolute tap/drag and separate trackpad.
- [x] Multiple monitor selection; normalized coordinates include negative origins.
- [x] Text/voice input UI, shortcuts, explicit text clipboard transfers.
- [x] Media/volume, presentations, phone volume-button remote, gyro pointer UI.
- [x] App-switch shortcuts and three allowlisted launchers.
- [x] Confirmed lock/sleep/logout/restart/shutdown actions.
- [x] Dark/light appearance, sensitivity and preview-resolution settings.
- [x] Automated protocol/TLS tests, Android gestures, demo end-to-end walkthrough.
- [x] Debug APK and Mac/Windows source launch scripts.

Checkboxes mean implemented, not proven on all platforms. See TEST_REPORT.

## Immediate verification work

- [x] Restart live companion with current code; actual Mac preview reached emulator.
- [ ] Stream external display 2 while companion is running; confirm image and mapping.
- [ ] Inspect all saved screenshots and small-screen/landscape layouts.
- [ ] Verify real cursor and keyboard in a controlled test window; restore state.
- [ ] Verify Mac media keys, clipboard both directions, gyro on physical phone.
- [ ] Test on Windows 10/11, including DPI scaling and multi-monitor coordinates.
- [ ] Real phone on home Wi-Fi; latency, disconnect, rotation/background recovery.

## Product refinement / feature gaps

User wants broad premium feature coverage. Current version is a first internal
implementation, not an exact clone or exhaustive parity claim. Still missing:

- [x] QR pairing encodes local address, one-time code, and certificate pin; manual entry stays available.
- [ ] App list showing installed/running apps (currently fixed launch shortcuts).
- [ ] Image clipboard (currently text only, explicit transfer rather than auto-sync).
- [ ] Custom wallpaper and panel ordering (currently theme/sensitivity settings).
- [ ] Dedicated browser remote and richer shortcut/numeric keyboard layouts.
- [ ] Connection history, friendly reconnect/session-expired UI, graceful rotation.
- [ ] Efficient video transport if JPEG preview latency/bandwidth is insufficient.
- [ ] Desktop tray UI and packaged Mac/Windows installers (currently Python needed).
- [ ] Broader Android-version testing and target-SDK refresh before public release.

Do not add cloud/WAN/account/billing work. Public release is explicitly later.
Do not reverse-engineer installed Remote Mouse binaries unless separately needed
and authorized; no proprietary code/assets were used.

## Engineering priorities

1. Finish concrete live-preview verification before adding more features.
2. Keep per-platform behavior behind desktop adapter; split MainActivity into
   screen/controller modules before growing it substantially.
3. Improve movement coalescing if command latency is noticeable. Current executor
   drops excess movement above four pending tasks, prioritizing bounded latency.
4. Preserve certificate pinning and held-button reconciliation in every change.
5. Rebuild, copy APK to artifacts, update test report after code changes.
