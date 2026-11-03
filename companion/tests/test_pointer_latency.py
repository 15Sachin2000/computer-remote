"""Regressions for native pointer latency; never posts real desktop input."""
import unittest
from unittest.mock import Mock,patch
from companion.desktop import Desktop

class PointerLatencyTests(unittest.TestCase):
    def test_move_checks_input_without_probing_screen_permission(self):
        d=Desktop(demo=True);d.demo=False;d.system='Darwin';d.mouse=Mock()
        with patch('HIServices.AXIsProcessTrusted',return_value=True) as ax, patch('Quartz.CGPreflightScreenCaptureAccess',side_effect=AssertionError('Screen probe on pointer path')):
            d.command({'type':'move','dx':1.25,'dy':-.5})
        ax.assert_called_once();d.mouse.move.assert_called_once_with(1.25,-.5)

    def test_permission_revocation_still_blocks_pointer_immediately(self):
        d=Desktop(demo=True);d.demo=False;d.system='Darwin';d.mouse=Mock()
        with patch('HIServices.AXIsProcessTrusted',return_value=False),patch('Quartz.CGPreflightScreenCaptureAccess',return_value=True):
            with self.assertRaisesRegex(RuntimeError,'Accessibility'):d.command({'type':'move','dx':1,'dy':1})
        d.mouse.move.assert_not_called()

    def test_slow_screen_status_does_not_hold_pointer_lock(self):
        import threading
        d=Desktop(demo=True);d.demo=False;d.system='Darwin';d.mouse=Mock()
        entered=threading.Event();finish=threading.Event()
        def screen(): entered.set();finish.wait(2);return True
        with patch('HIServices.AXIsProcessTrusted',return_value=True),patch('Quartz.CGPreflightScreenCaptureAccess',side_effect=screen):
            thread=threading.Thread(target=lambda:d.command({'type':'heartbeat','buttons':[]}));thread.start()
            try:
                self.assertTrue(entered.wait(1))
                acquired=d.lock.acquire(timeout=.1)
                if acquired:d.lock.release()
                self.assertTrue(acquired,'Slow screen status blocked pointer input')
            finally:finish.set();thread.join()
