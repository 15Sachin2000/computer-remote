import unittest
from companion.core import validate_command
from companion.desktop import Desktop


class KeyboardRecorder:
    def __init__(self):
        self.events = []
    def press(self, key): self.events.append(('press', key))
    def release(self, key): self.events.append(('release', key))
    def type(self, text): self.events.append(('text', text))


class LiveTypingTests(unittest.TestCase):
    def test_live_edit_corrects_text_and_restores_end_position(self):
        desktop = Desktop(demo=True)
        desktop.demo = False
        desktop.input_allowed = lambda: True
        desktop.keyboard = KeyboardRecorder()
        desktop.Key = type('Key', (), dict(left='left', right='right', backspace='backspace', enter='enter'))
        command = {'type': 'text_edit', 'left': 2, 'delete': 1, 'text': 'o\nk', 'right': 2}
        desktop.command(validate_command(command))
        self.assertEqual(desktop.keyboard.events, [
            ('press', 'left'), ('release', 'left'), ('press', 'left'), ('release', 'left'),
            ('press', 'backspace'), ('release', 'backspace'), ('text', 'o'),
            ('press', 'enter'), ('release', 'enter'), ('text', 'k'),
            ('press', 'right'), ('release', 'right'), ('press', 'right'), ('release', 'right')])

    def test_live_edit_rejects_unbounded_or_invalid_counts(self):
        for change in ({'left': -1}, {'right': 4097}, {'delete': True}, {'delete': .5}, {'text': 'a' * 4097}):
            command = {'type': 'text_edit', 'left': 0, 'delete': 0, 'text': '', 'right': 0, **change}
            with self.assertRaises(ValueError): validate_command(command)
