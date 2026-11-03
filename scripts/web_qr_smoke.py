"""The browser QR must work without mDNS on the phone."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication, QMainWindow, QComboBox, QDialog
from companion.gui import Window
app = QApplication([])
window = QMainWindow()
window.network = QComboBox()
window.network.addItem('192.168.1.156')
window.auth = SimpleNamespace(clock=lambda: 0, open_until=10, code='123456')
window.discovery = SimpleNamespace(hostname='computer-test.local.', error=None)
import qrcode
original = qrcode.make
with patch('companion.gui.qrcode.make', wraps=original) as make, patch.object(QDialog, 'exec', return_value=0):
    Window.show_web_remote(window)
    assert make.call_args.args[0] == 'https://192.168.1.156:8765/web/', make.call_args
print('PASS: browser QR uses selected IP even when desktop mDNS publication succeeds')
