# Computer Remote 0.7 — trackpad debugging

The measured bottleneck was a macOS screen-capture permission check on every
native mouse command, inside the pointer lock. AXIsProcessTrusted took about
0.001ms, while CGPreflightScreenCaptureAccess took about 14ms (p95 16–17ms).
The demo desktop bypassed both, so earlier demo-only command timings missed it.

Desktop now uses an uncached, input-only Accessibility check on every native
input command. Screen permission remains checked before capture. Heartbeat and
permission-help status polling reads capture permission outside the pointer lock.
No approval is bypassed; revocation still blocks the very next input command.

Android now sends the leading touch sample immediately, rather than waiting for
vsync. Following samples are combined at display frames. Buttons flush pending
motion before dispatch; clear/pause/disconnect cancel deferred delivery. Tests
exercise the actual Choreographer callback as well as explicit barriers.

Controlled local TLS comparison with a mocked native mouse:

| Permission path | Median | p95 |
|---|---:|---:|
| Previous full permission probe | 15.248ms | 19.939ms |
| Input-only probe | 0.212ms | 0.302ms |

This isolates local processing/transport. It does not measure physical phone Wi-Fi,
TV processing delay, native event delivery time or end-to-end touch-to-photon time.
The native dispatch path with mocked mouse dropped from ~14ms to ~0.007ms median.

Reproduce: `.venv/bin/python scripts/pointer_performance.py` on this Mac. It never
posts mouse input. Regressions are in companion/tests/test_pointer_latency.py and
androidTest FrameInputTests.kt. Keep both client and companion current.
