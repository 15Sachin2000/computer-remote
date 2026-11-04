import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from companion.input_activity import input_activity

class InputActivityTests(unittest.TestCase):
    def test_mac_activity_is_balanced_even_after_failure(self):
        process=Mock();token=object();process.beginActivityWithOptions_reason_.return_value=token
        with patch('platform.system',return_value='Darwin'), patch.dict('sys.modules', {'Foundation': SimpleNamespace(NSProcessInfo=SimpleNamespace(processInfo=lambda:process), NSActivityUserInitiatedAllowingIdleSystemSleep=1)}):
            with self.assertRaises(RuntimeError):
                with input_activity():
                    process.beginActivityWithOptions_reason_.assert_called_once()
                    raise RuntimeError('socket closed')
        process.endActivity_.assert_called_once_with(token)

    def test_demo_and_windows_never_request_mac_activity(self):
        process=Mock()
        with patch.dict('sys.modules', {'Foundation': SimpleNamespace(NSProcessInfo=process)}):
            with input_activity(enabled=False):pass
            with patch('platform.system',return_value='Windows'):
                with input_activity():pass
            process.assert_not_called()
