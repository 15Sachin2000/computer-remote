import unittest
from pathlib import Path
from companion.server import browser_origin_allowed

class WebRemoteTests(unittest.TestCase):
    def test_only_same_https_origin_is_allowed(self):
        self.assertTrue(browser_origin_allowed(None,'192.168.1.2:8765',True))
        self.assertTrue(browser_origin_allowed('https://192.168.1.2:8765','192.168.1.2:8765',True))
        for origin in ('https://attacker.example','http://192.168.1.2:8765','null','https://192.168.1.2:8765/evil'):
            self.assertFalse(browser_origin_allowed(origin,'192.168.1.2:8765',True))
        self.assertFalse(browser_origin_allowed('https://192.168.1.2:8765','192.168.1.2:8765',False))
