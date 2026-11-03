import unittest
from unittest.mock import Mock
from companion.core import validate_command
from companion.desktop import Desktop

class NewLineTests(unittest.TestCase):
    def test_new_line_uses_shift_enter_on_mac_and_windows(self):
        for system in ('Darwin', 'Windows'):
            with self.subTest(system=system):
                desktop=Desktop(demo=True)
                desktop.demo=False;desktop.system=system
                desktop.input_allowed=lambda: True
                desktop.chord=Mock()
                desktop.command(validate_command({'type':'key','key':'new_line'}))
                desktop.chord.assert_called_once_with('shift','enter')
