# Performance improvements and measurements

Branch: `perf/input-preview-latency`. Baseline: merged PR #1 (`fa9d638`, source identical to `107ea32`).

## Results

| Metric | Baseline | Improved | Change |
|---|---:|---:|---:|
| Browser completed preview requests/sec | 25.99 | 55.78 | +114.6% |
| Ordered 60-command browser burst, ms | 52.40 | 11.50 | 78.1% less time |

These measurements were taken at `ce1eea0`, before the [PR review follow-up fixes](pr-2-review-followup.md). They are medians across three runs per revision. Each run measured five command bursts and five seconds of preview after warmup. Chromium ran locally at a 390×844 mobile viewport against the real TLS server and real Mac screen capture at 800 px/quality 50. Mouse output was mocked, so no real cursor movements occurred. No screen images were stored. These are completed request rates and burst completion times, not measured physical-phone touch latency or compositor-presented FPS. Individual improved preview runs ranged from 54.98 to 58.59 requests/sec.

The earlier sequential server-only frame benchmark was noisy (roughly 17–23 ms) and did not demonstrate a dependable large capture throughput gain. The browser gain comes mainly from removing its extra post-download delay. In an isolated resize experiment, changing the fast-mode reduction setting lowered median resize time from 6.24 to 3.63 ms; fast-mode images may be slightly softer. Balanced and Sharp modes retain their previous filtering.

## Changes

- Browser preview scheduling accounts for elapsed request time; failures back off for 500 ms.
- Browser and Android use ordered WebSocket input on the same TLS port. Authentication is sent inside the encrypted stream, never in a URL. Android retains certificate pinning. Initial stream setup can fall back to HTTP for older companions. An established failed stream is never replayed through HTTP.
- Bounded outstanding-command windows, acknowledgements, session revocation checks and disconnect cleanup prevent indefinite input backlogs. Drag/button order is retained.
- Permission polling and periodic display refresh run on a separate HTTP connection. Ordered stream heartbeats reconcile buttons without screen-permission probes.
- Geometry lookup and foreground-player detection occur outside the pointer dispatch lock. Preview absolute movement uses cached display geometry.
- Fast preview uses cheaper image reduction before final resizing.
- Browser preview touch mapping uses stable display geometry while image resources are replaced. This fixes a reproduced zero-image-dimensions case behind intermittent WebKit drag failures.

## Validation and reproduction

**Review follow-up validation:** 62 companion tests and 29 self-contained Android emulator tests passed, together with Node regression checks and Chromium/WebKit smoke flows. See [review follow-up](pr-2-review-followup.md) for issue-by-issue resolutions and the initial Android retry. The original performance-measurement run passed 56 companion and 24 Android tests.

Companion unit/integration tests include stream authentication, revocation, invalid messages, pipelined drag ordering, nonblocking metadata lookups and fast heartbeat behavior. Node regression checks cover pacing, retry backoff and coordinates while the image dimensions are temporarily zero. Chromium and WebKit smoke tests assert that the input stream authenticated, then exercise pairing, controls, preview drag, reconnect and revocation. Android has a pinned-stream emulator integration check plus build/lint checks.

Commands:

```sh
.venv/bin/python -m unittest discover -s companion/tests -q
node scripts/test_web_frame_pacing.cjs
node scripts/test_preview_coordinates.cjs
node scripts/test_input_watchdog.cjs
.venv/bin/python scripts/web_remote_smoke.py --browser chromium
.venv/bin/python scripts/web_remote_smoke.py --browser webkit
.venv/bin/python scripts/benchmark_browser_preview.py "$PWD" improved
```

Android stream instrumentation tests now start their own pinned TLS MockWebServer inside the emulator. Run the standard `connectedDebugAndroidTest` command with an emulator connected; no manually started companion fixture is needed. The optional `scripts/input_stream_fixture.py` remains available for manual debugging only.

Physical Android/iPhone Wi-Fi latency and Windows runtime remain unmeasured. Browser validation used desktop Chromium/WebKit with mobile viewport emulation. The APK and companion must both be rebuilt to use the native stream improvements. A steady 60 FPS on every computer/network is not guaranteed. Screen capture still needs its existing optional macOS permission.
