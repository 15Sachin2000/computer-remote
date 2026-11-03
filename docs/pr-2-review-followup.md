# PR #2 review follow-up

All ten review items were checked against the stream implementation.

| Item | Resolution |
|---|---|
| 1. Five-second idle disconnect | Authenticated streams clear the HTTP socket timeout. The unauthenticated upgrade/authentication phase retains the timeout. Real-socket and browser-hidden tests wait beyond five seconds before sending input again. |
| 2. Lost permission/player guidance | Stream errors now match HTTP's deliberate `RuntimeError` guidance, truncated to 500 characters. Unexpected failures still hide internal details. Tests cover Accessibility denial, guidance and private-path redaction. |
| 3. Slow command triggers disconnect | Both clients use a 30-second **no progress** watchdog while commands are outstanding, reset by acknowledgements. Android transport pings use 20 seconds rather than two, allowing the server's known 15-second actions to finish. Full windows backpressure the ordered sender so motion can coalesce instead of disconnecting. Operations that make no progress for 30 seconds still end the stream deliberately. |
| 4. Legacy `/status` missing | Android remembers a 404 and polls `/info` instead. A TLS test verifies permission changes from denied to allowed on an older companion. |
| 5. ACK stall discovered on next tap | Android has an independent scheduled watchdog. A test sends one command with no ACK and verifies failure without another send. Browser timers likewise run independently of another input event. |
| 6. Protocol exception becomes HTTP 503 | wsproto `ProtocolError` is contained inside the stream, including handshake processing. Cleanup failures cannot write HTTP onto the upgraded connection. Tests cover a malformed frame and an injected protocol exception. |
| 7. Android stream publication race | Stream reference is volatile; generation and replacement are synchronized. A close during handshake prevents stale publication. A race test exercises this case. |
| 8. Manual test fixture | Android stream tests now create their own pinned TLS MockWebServer on emulator loopback. The normal instrumentation command needs no external process. |
| 9. Inconsistent duplicate permission message | Permission checks share one helper/message. The pre-lookup check and immediate pre-dispatch check are retained intentionally: the first prevents unauthorized platform queries, the second protects against revocation during a slow lookup. |
| 10. Buffered first frame skipped | The stream reads through the HTTP parser's buffered `rfile.read1()` instead of raw `recv()`. An upgrade plus first masked authentication frame sent in one packet is covered. |

Node checks simulate timing without real waits: idle streams, slow operations beyond five seconds, watchdog progress reset, missing ACKs and background tabs. Android TLS tests cover authentication, legacy permission refresh, missing ACKs, slow commands, lifecycle races and full-window backpressure. Companion tests use mock desktop input only.

The earlier preview performance numbers remain scoped to completed local browser requests. The larger gain comes from frame pacing; the resize optimization is smaller. These fixes do not establish physical-phone latency or displayed FPS.

## Verification

- 62 companion unit/integration tests passed.
- 29 Android instrumentation tests passed through the standard Gradle command on the emulator with no companion fixture running, including all six self-contained stream tests. Android assemble and lint passed too.
- Chromium and WebKit smoke flows passed with a hidden-tab idle period of 5.5 seconds.
- Node pacing, preview-coordinate and input-watchdog/backpressure checks passed.
- Initial Android runs exposed short TLS/race-fixture waits under emulator load, before any slow command was sent. Test startup synchronization now allows ten seconds while production retains its three-second compatibility fallback. The standard Gradle assemble/lint/connected test command then passed all 29 tests with no external fixture.

The normal Gradle instrumentation configuration now restricts discovery to the app package so dependency test classes are not scanned.
