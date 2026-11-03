# Easier setup and connection

## Implemented in 0.4

- Mouse/keyboard is the default phone mode after every pairing.
- No screen-frame requests or Screen Recording setup by default.
- The Mac's initial permission checklist can complete with only Accessibility.
- Preview is an explicit optional action. If access is missing, the phone explains
  why, offers Cancel, and opens only the Mac's preview setup step after confirmation.
- QR pairing avoids typing IP addresses. Permission status refreshes automatically.
- Required OS consent remains the user's decision.

## Recommended next work (not implemented yet)

1. **Consistent signing and installer.** Preserve a stable app identity across
   releases, install to a consistent location, stop an older copy before starting
   the update. Reduces update-related permission failures and port conflicts.
2. **Remember trusted devices and reconnect.** Pair once and return to the same
   verified computer with one tap. Store durable device credentials securely,
   support revocation, and keep certificate checks. Do not save the temporary
   six-digit code as a long-term credential.
3. **Nearby computer discovery.** Show names of computers on the same network;
   retain QR fallback when Wi-Fi discovery is blocked. Avoid manual IP entry.
4. **Optional launch at login plus menu bar/system tray.** User opts in once,
   then the companion is ready without finding a terminal or app each time.
   Keep a visible sharing indicator and a Stop sharing control.
5. **Pairing-screen QR refresh.** Refresh an expired QR while the pairing screen
   is explicitly open. Do not silently keep background pairing available forever.
6. **Automatic connection recovery.** Reconnect trusted peers after a short Wi-Fi
   interruption and show a useful status. Recover selected display when possible.

## OS-controlled steps

Apps can open permission settings, request consent, detect grants and reconnect
afterward. Apps cannot approve macOS Accessibility or Screen Recording, dismiss
security authentication, or approve a firewall rule on the user's behalf.
Preview remains optional even if the user never grants Screen Recording.
