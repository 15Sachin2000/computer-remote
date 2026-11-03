# Computer Remote app library

Open **Apps**, search by name and tap an entry to launch it on the computer.
Refresh after installing or removing apps. Once open, use Remote/Keyboard/Media
to control that application's interface. This is not document or app-data sync.

Mac discovery includes /Applications, ~/Applications, /System/Applications and
system utility apps, including nested Utilities and menu-bar apps. It stops at app
bundles rather than listing internal helpers. Background-only agents are omitted.
Windows discovery uses the current user's installed Start apps (Get-StartApps).
Portable executables or Mac apps outside these locations may not appear.

Discovery and launch require the existing paired HTTPS session. The phone receives
names and opaque IDs; launch accepts only IDs already discovered by the companion.
It does not accept command strings, executable paths or arbitrary arguments.
Launching uses the operating system and does not bypass its prompts or approvals.

Discovery runs outside the pointer lock and snapshot lock. Launch never rescans,
even after the catalog's refresh interval expires. Slow refresh therefore cannot
stall the ordered pointer/release sender. A new app list is swapped in atomically.

Brand migration preserves dev.sofaremote package/bundle identities, certificate,
QR scheme and old settings/TLS directory names. Visible labels and bundle/executable
names are Computer Remote; keeping the internal names avoids losing approvals or
existing data. Mac installation: ~/Applications/Computer Remote.app.

Windows uses [Microsoft's installed-app discovery](https://learn.microsoft.com/en-us/powershell/module/startlayout/get-startapps).
