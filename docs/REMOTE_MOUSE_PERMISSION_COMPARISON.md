# Remote Mouse / Computer Remote permission investigation

Date: 2026-11-02. Read-only inspection; no app patching, permission toggling,
injection, or resets performed during this comparison.

## Installed app inspected

The previously installed `/Applications/Remote Mouse 2.app` is no longer present.
The running app is `/Applications/Remote Mouse.app`, version 3.517, bundle identifier
`com.remotemouse.remotemouseserver`. The earlier Remote Mouse 2 copy used the same
identifier. Conclusions below concern the currently installed 3.517 app.

## Direct evidence

Commands used: PlistBuddy, codesign, nm, strings, otool, plutil, and a read-only
capture of the relevant System Settings window.

- Native executable imports `_AXIsProcessTrustedWithOptions`, the macOS API for
  checking/requesting Accessibility trust. It also imports `_CGEventPost`,
  `_CGEventCreateMouseEvent`, and `_CGEventCreateKeyboardEvent`.
- Native app contains AccessibilityPermissionView and
  AccessibilityPermissionViewModel names, plus a Privacy_Accessibility settings URL.
- Bundled Base.lproj localization has keys `permission.accessibility.title`,
  `permission.accessibility.instruction`, and `permission.accessibility.enabled`.
  The instruction tells the user to open Accessibility and enable Remote Mouse.
- Current System Settings lists Remote Mouse under Device Control and Data Access.
  Its toggle was OFF at capture time. Computer Remote was also OFF after the previously
  documented app-specific reset. No claim is made that Remote Mouse can control
  this Mac while its toggle is off; its input was not tested in this state.
- Remote Mouse is Apple signed, team QNU8X25WW9, with a certificate/team/bundle-based
  designated requirement. Computer Remote's current internal build is ad-hoc signed,
  with a designated requirement based on its current binary cdhash.
- Earlier tccd logs explicitly rejected Computer Remote's saved requirement for the
  previous build against the current hash. This explains the repeated-consent
  failure in our packaging; it does not establish that permissions are unnecessary.

These are static binary/resource findings and OS UI observations, not a runtime
trace of Remote Mouse's permission function or a decompilation of its implementation.

## Feature distinction

Accessibility is needed for Computer Remote's mouse/keyboard input, matching Remote
Mouse's documented requirement. Screen Recording is needed for Computer Remote's
additional live desktop preview. Computer Remote's input path checks input permission
independently of screen permission: a denied preview must not block allowed input.
Automation may be requested for AppleScript power actions; it is not required by
Computer Remote's direct mouse/keyboard API path. No Full Disk Access is requested.

## REA

Reviewed the user-linked official repository and installation documentation:
https://github.com/morluto/rea
https://raw.githubusercontent.com/morluto/rea/main/docs/installation.md

REA can orchestrate native analysis through Hopper, Ghidra, IDA or Kuna. Those
engines were not found in the inspected environment. No REA MCP/client registration
or engine installation was performed. macOS's native read-only tools supplied the
permission and signing evidence above; no claim is made that REA ran this analysis.

## Primary references

- https://www.remotemouse.net/faq — macOS mouse/keyboard question explicitly requires
  Accessibility/Automation and directs users to Help → Grant Access.
- https://blog.remotemouse.net/granting-access-on-macos-mojave/ — documents requesting
  Accessibility after connecting and Automation when needed.
- https://developer.apple.com/library/archive/technotes/tn2206/_index.html — designated
  requirements identify apps and recognize updates. Signing alone does not grant
  privacy permission. Future Computer Remote builds need a consistent signing identity, rather
  than repeated ad-hoc hashes, to address update-related consent failures.

## Next action

Keep the installed Computer Remote binary unchanged during consent verification. After user
approval, test that installed process through `scripts/verify_installed_mac.py`.
Before distributing frequent updates, implement a consistent signing workflow with
an appropriate signing identity. Do not weaken the designated requirement or remove
OS permission checks to make the status appear allowed.
