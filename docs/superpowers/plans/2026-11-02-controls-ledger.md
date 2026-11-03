# Execution ledger
- Approved design by user, 2026-11-02. Inline execution; no Git repository.
- Desktop tests failed before new commands/helpers; passed after implementation.
- FrameInput missing-class test failed before implementation. Queue saturation
  reproduced RejectedExecutionException for release before safety-path fix.
- MediaPanel test failed before UI implementation. Full check now running.
- Ruling: brightness controls built-in computer display only, with explicit TV
  limitation. No unsupported DDC/CEC promise or cosmetic dimming overlay.
- Ruling: use automatic foreground mapping + manual player override. Exact seek
  not universal; unknown Auto rejects seeking, Generic warns. No private media API.
- Ruling: 60fps preview remains a measured target with JPEG. Do not claim 60fps
  achievement based on request interval or demo capture-only benchmarks.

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
- Installed ~/Applications/Sofa Remote.app is 0.6.0, same signing requirement as
  prior local signer; strict/deep codesign and HTTPS health200 passed. Actual
  installed app reported input/screen allowed, captured 800x517 live JPEG, moved
  the pointer 8 pixels and restored it. Test session disconnected afterward.
- Real media seek/brightness effects across players/displays and Windows runtime
  remain unverified; they are not established by demo commands/mock tests.
- Final artifacts: SofaRemote-0.6-internal.apk, SofaRemote-Mac-AppleSilicon-0.6.zip,
  SofaRemote-Windows-source-0.6.zip. ZIP CRC checks passed and no LocalSigning or
  .sofaremote state directory is included. Both client and companion updates needed.

Review complete: four findings addressed and rechecked; no remaining blockers.
