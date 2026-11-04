"""Tell macOS that an authenticated remote session is user-initiated work."""
from contextlib import contextmanager
import platform


@contextmanager
def input_activity(enabled=True):
    process = token = None
    if enabled and platform.system() == 'Darwin':
        from Foundation import NSProcessInfo, NSActivityUserInitiatedAllowingIdleSystemSleep
        process = NSProcessInfo.processInfo()
        # Prevent App Nap throttling while the companion window is covered.
        # Do not prevent display/system sleep or change global energy settings.
        token = process.beginActivityWithOptions_reason_(
            NSActivityUserInitiatedAllowingIdleSystemSleep, 'Responding to remote mouse and keyboard')
    try:
        yield
    finally:
        if token is not None:
            process.endActivity_(token)
