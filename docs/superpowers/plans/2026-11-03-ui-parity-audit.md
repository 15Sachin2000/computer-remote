# UI parity audit and fixes

Authorized scope: audit Android and browser controls, make shared UI consistent, repair discovered defects. Preserve pairing, certificate pins and established permissions. No native iOS claim.

1. Inventory controls, compare layout/labels and trace volume. Volume media commands work on Mac (7→0, restored7); reported issue is phone hardware keys, unsupported reliably in browsers. Clearly label this limitation.
2. Align Remote navigation and Tools pointer settings; add same keyboard shortcuts, clipboard transfer with explicit browser fallback, appearance, preview quality/large view, launch/navigation/presentation/power actions. Keep dangerous power confirmations.
3. Correct browser lifecycle hazards: stale async replies, unbounded fetch wait, preview URL cleanup/timer duplication, display-change drag release, generic seek labels, media profile persistence, app refresh vs cached reads.
4. Tests: expand existing Chromium/WebKit real-router smoke for volume dispatch, controls and persistence, gesture cancellation; Python and Android suites, responsive screenshots at phone portrait/landscape. Native volume physical runtime tested and restored. Windows command paths are source/tests only.
5. Build0.9, preserve signing identity, install Mac and Android where connected; document platform-specific capabilities and unresolved environment limitations.
