# Input and preview latency improvements

Branch: `perf/input-preview-latency`, based on merged PR #1.

The browser preview now subtracts fetch time from its 60/30 Hz target interval instead of sleeping an additional 16/33 ms after each frame. An 18 ms request therefore schedules the next request immediately; previously it waited another 16 ms. This removes a scheduling limit, but does not promise displayed 60 FPS. Failures retry after 500 ms to avoid a hot error loop.

Desktop absolute-position geometry lookup and media foreground detection now run outside the input dispatch lock. Accessibility is checked again before input is sent. Regression tests hold each lookup pending and confirm a concurrent relative movement can finish before the lookup is released. Previously both tests failed.

Validation: 52 companion unit tests; deterministic Node preview pacing checks covering fast, slow and failed requests; Chromium and WebKit browser smoke tests. One repeated WebKit smoke run failed its preview release check; a subsequent retry passed. Physical-device FPS/latency and Windows runtime have not been measured for this batch.

Remaining work: separate slow status queries from the ordered input queue without weakening held-button safety; persistent ordered input transport; capture/encode/render profiling. A client's own absolute command still waits for its geometry lookup, although concurrent pointer commands no longer wait on the input lock.
