# Browser connection diagnosis — 2026-11-02

Status: physical Android ERR_TOO_MANY_RETRIES is not reproduced or fixed yet.
Installed desktop remains 0.8.1; do not label another release as fixed without evidence.

- Prior DNS_PROBE_FINISHED_NXDOMAIN: web QR used .local; 0.8.1 changed it to selected IPv4.
- New phone screenshot reaches direct https://192.168.1.156:8765/web/ but displays ERR_TOO_MANY_RETRIES. Screenshot alone does not identify the transport failure.
- Android emulator Chrome 113: actual installed endpoint shows certificate interstitial, then pairing page after approval. No blanket certificate suppression in this test.
- Desktop Chrome 156: actual endpoint shows certificate interstitial, then pairing page and five reloads succeeded after approval.
- Expanded scripts/web_remote_smoke.py with --browser chromium|webkit. Both passed pairing, pointer, preview, text/backspace, media/apps, explicit remembered Connect, companion restart and revocation against isolated demo server. These functional tests suppress self-signed certificate errors in their disposable test browser contexts; they do not prove certificate onboarding or physical LAN connectivity.
- iOS 18.6 simulator booted, but Safari openurl timed out and UI tool reported noWindowsAvailable. Native iOS Safari end-to-end test is NOT complete. Mobile WebKit test passes.
- Awaiting user: same direct URL in Chrome Incognito and phone Chrome version. Do not reset credentials/certificates, weaken TLS, change ports, or claim an unverified certificate/connection hypothesis is the cause.

Evidence: artifacts/web-chromium-smoke.log, artifacts/web-webkit-smoke.log, artifacts/chrome-web-real.png.

## Physical-phone finding (23:49 IST)
Wireless ADB paired successfully using official Platform Tools 37.0.1. Phone runs Android 17, Chrome 156.0.8078.79. Read-only `cmd appops get com.android.chrome ACCESS_LOCAL_NETWORK` reports UID mode `ignore`, with recent rejected access. Native app from the same phone has successful TLS1.3 connections in the companion log. No global proxy configured. User asked to grant Chrome Nearby devices/local-network permission in Android Settings; awaiting verification before claiming resolved. Do not alter appops via shell or disable TLS. Android reference: https://developer.android.com/privacy-and-security/local-network-permission

## Confirmed transport recovery (23:54 IST)
After user allowed Nearby devices, Chrome appops now reports ACCESS_LOCAL_NETWORK allow (UID ignore removed). Restarted Chrome and opened same URL on physical phone. Server logs now show phone TCP connections and TLS certificate-unknown alerts. Physical phone screenshot shows NET::ERR_CERT_AUTHORITY_INVALID, replacing ERR_TOO_MANY_RETRIES. User must approve own-companion certificate interstitial; browser pairing/control verification remains pending. Screenshot: artifacts/phone-browser-permission-check.png. Do not claim full web connection verified yet.
