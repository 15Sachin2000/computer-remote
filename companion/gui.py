"""Desktop window and OS permission requests. Launch with python -m companion.gui."""
import io
import os
import platform
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
from pathlib import Path

import qrcode
from PySide6.QtCore import QTimer, Qt, QStandardPaths, QSettings, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
    QLabel, QPushButton, QComboBox, QHBoxLayout, QMessageBox, QScrollArea, QFrame)
from companion.core import Pairing, pairing_uri
from companion.desktop import Desktop
from companion.server import RemoteServer, certificate, make_handler
from companion.trust_store import TrustStore
from companion.discovery import Publisher
from companion.permission_setup import PermissionSetup


def addresses():
    result = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(('192.0.2.1', 9))
            result.append(probe.getsockname()[0])
    except OSError:
        pass
    try:
        result.extend(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    return list(dict.fromkeys(a for a in result if not a.startswith(('127.', '169.254.')))) or ['127.0.0.1']


class Window(QMainWindow):
    permission_help_requested = Signal(str)
    def __init__(self):
        super().__init__()
        self.server = None
        self.discovery = None
        self.desktop = None
        self.setup_dialog = None
        self.preview_requested = False
        self.last_address_check=0.0
        self.permission_help_requested.connect(self.open_grant_access)
        self.stop = threading.Event()
        self.setWindowTitle('Computer Remote')
        help_menu = self.menuBar().addMenu('Help')
        help_menu.addAction('Grant Access…', self.open_grant_access)
        help_menu.addAction('Remembered phones…', self.show_trusted_devices)
        self.resize(560, 820)
        body = QWidget(); layout = QVBoxLayout(body)
        layout.setContentsMargins(28, 24, 28, 24); layout.setSpacing(12)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.NoFrame);scroll.setWidget(body)
        self.setCentralWidget(scroll)
        layout.addWidget(QLabel('COMPUTER REMOTE', objectName='brand'))
        layout.addWidget(QLabel('Your computer. Within reach.', objectName='heading'))
        instructions = QLabel('Open Computer Remote on your phone and tap Scan computer QR code.\nKeep both devices on the same Wi-Fi.')
        instructions.setWordWrap(True); layout.addWidget(instructions)
        self.network = QComboBox(); self.network.addItems(addresses())
        self.network.currentTextChanged.connect(self.render_qr); layout.addWidget(self.network)
        self.qr = QLabel(); self.qr.setAlignment(Qt.AlignCenter); layout.addWidget(self.qr)
        self.pair_label = QLabel(); self.pair_label.setAlignment(Qt.AlignCenter); layout.addWidget(self.pair_label)
        self.session_label = QLabel(); self.session_label.setWordWrap(True); layout.addWidget(self.session_label)
        web=QPushButton('Web remote / iPhone…');web.clicked.connect(self.show_web_remote);layout.addWidget(web)
        self.renew = QPushButton('Create new pairing code'); self.renew.clicked.connect(self.refresh_pairing)
        layout.addWidget(self.renew)
        self.permission_label = QLabel(); self.permission_label.setWordWrap(True); layout.addWidget(self.permission_label)
        row = QHBoxLayout()
        for title, action in [('Enable mouse and keyboard', self.request_input), ('Optional: screen preview', lambda: self.open_grant_access('screen'))]:
            button = QPushButton(title); button.clicked.connect(action); row.addWidget(button)
        layout.addLayout(row)
        note = QLabel('Mouse and keyboard need Accessibility access on Mac. Screen Recording is optional and only needed for live preview. Windows may ask to allow this app on private networks.')
        note.setWordWrap(True); layout.addWidget(note)
        close = QPushButton('Stop sharing and quit'); close.clicked.connect(self.close); layout.addWidget(close)
        self.setStyleSheet('''QWidget {background:#101925;color:#edf4fa;font-size:14px;}
            QLabel#brand {color:#70e1c4;font-size:13px;} QLabel#heading {font-size:25px;font-weight:600;}
            QPushButton,QComboBox {background:#213249;padding:12px;border:1px solid #34465c;border-radius:8px;}
            QPushButton:hover {background:#2c4660;} QLabel {padding:2px;}''')
        try:
            state = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
            migrate_state(state)
            cert, key, self.fingerprint = certificate(state)
            self.auth = Pairing(trust=TrustStore(state/'trusted_devices.json')); self.desktop = Desktop()
            self.desktop.permission_help = self.permission_help_requested.emit
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(cert, key)
            self.server = RemoteServer(('0.0.0.0', 8765), make_handler(self.auth, self.desktop), context, diagnostics_path=state/'connections.log')
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
            threading.Thread(target=self.watch, daemon=True).start()
            self.discovery=Publisher(self.fingerprint,8765,addresses)
            self.render_qr()
        except Exception as exc:
            self.qr.setText('Sharing could not start.')
            self.session_label.setText(str(exc) + '\nClose other copies of the companion and reopen this app.')
            self.renew.setEnabled(False)
        self.timer = QTimer(self); self.timer.timeout.connect(self.update_status); self.timer.start(1500)
        self.update_status()
        if platform.system() == 'Darwin' and self.desktop and not self.desktop.permissions()['input']:
            QTimer.singleShot(750, self.show_initial_setup)

    def show_initial_setup(self):
        # Recheck at display time: permission may have been approved during launch.
        if self.desktop and not self.desktop.permissions()['input']:
            self.open_grant_access()

    def request_missing_permissions(self):
        self.open_grant_access()

    def open_grant_access(self, feature='input'):
        if platform.system() != 'Darwin':
            if feature == 'screen':
                self.request_screen()
            else:
                self.request_input()
            return
        if self.setup_dialog is None:
            self.setup_dialog = PermissionSetup(self)
        if feature == 'screen':
            self.setup_dialog.screen_toggle.setChecked(True)
        self.setup_dialog.refresh()
        self.setup_dialog.show(); self.setup_dialog.raise_(); self.setup_dialog.activateWindow()

    def watch(self):
        while not self.stop.wait(0.5):
            self.desktop.watchdog()

    def render_qr(self):
        if not self.server:
            return
        uri = pairing_uri(self.network.currentText(), 8765, self.auth.code, self.fingerprint)
        image = qrcode.make(uri, border=4).convert('RGB')
        data = io.BytesIO(); image.save(data, 'PNG')
        pixmap = QPixmap(); pixmap.loadFromData(data.getvalue())
        self.qr.setPixmap(pixmap.scaled(280, 280, Qt.KeepAspectRatio, Qt.FastTransformation))
        self.pair_label.setText(f'Manual fallback: {self.network.currentText()}:8765  •  {self.auth.code}')
        self.qr.setToolTip('Pairing QR contains your computer address, temporary code, and certificate fingerprint.')

    def refresh_pairing(self):
        # Replace code atomically without replacing the auth object captured by the server.
        import secrets
        with self.auth.lock:
            self.auth.code = f'{secrets.randbelow(1000000):06d}'
            self.auth.open_until = self.auth.clock() + 600
        self.render_qr(); self.update_status()

    def update_status(self):
        if self.server and time.monotonic()-self.last_address_check>15:
            self.last_address_check=time.monotonic()
            available=addresses()
            if [self.network.itemText(i) for i in range(self.network.count())]!=available:
                selected=self.network.currentText();blocked=self.network.blockSignals(True)
                self.network.clear();self.network.addItems(available)
                if selected in available:self.network.setCurrentText(selected)
                self.network.blockSignals(blocked);self.render_qr()
        if self.server:
            with self.auth.lock:
                paired = any(expiry > self.auth.clock() for expiry in self.auth.sessions.values())
                expired = self.auth.clock() >= self.auth.open_until
            self.session_label.setText('Phone connected · encrypted local connection' if paired else
                'Pairing code expired. Remembered phones can still Connect; create a new code for a new phone.' if expired else 'Ready to pair · QR code expires after 10 minutes')
        if platform.system() == 'Darwin':
            state = self.desktop.permissions() if self.desktop else {'input': False, 'screen': False}
            self.permission_label.setText('PERMISSIONS\nMouse & keyboard: ' + ('Allowed' if state['input'] else 'Approval needed') +
                '\nScreen preview: ' + ('Allowed' if state['screen'] else 'Optional — off' if not self.preview_requested else 'Approval needed for preview'))
        else:
            self.permission_label.setText('Windows: allow the firewall prompt for private networks. Elevated windows may block remote input.')

    def request_input(self):
        if platform.system() == 'Darwin':
            import HIServices
            HIServices.AXIsProcessTrustedWithOptions({HIServices.kAXTrustedCheckOptionPrompt: True})
            subprocess.Popen(['open', 'x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility'])
        else:
            QMessageBox.information(self, 'Mouse and keyboard', 'Windows usually permits input without an extra grant. Run the companion at the same privilege level as the app you control.')

    def request_screen(self):
        if platform.system() == 'Darwin':
            import Quartz
            Quartz.CGRequestScreenCaptureAccess()
            subprocess.Popen(['open', 'x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture'])
        else:
            QMessageBox.information(self, 'Screen preview', 'Screen preview is available while this app runs. Protected content may appear blank.')

    def show_web_remote(self):
        from PySide6.QtWidgets import QDialog
        if self.auth.clock()>=self.auth.open_until:self.refresh_pairing()
        dialog=QDialog(self);dialog.setWindowTitle('Web remote / iPhone');dialog.resize(500,620)
        layout=QVBoxLayout(dialog)
        direct=f'https://{self.network.currentText()}:8765/web/'
        stable=f'https://{self.discovery.hostname.rstrip(".")}:8765/web/' if self.discovery and not self.discovery.error else direct
        message=QLabel('Scan this QR with your phone’s Camera to open Safari or another browser on the same Wi-Fi. A self-signed HTTPS certificate may need one-time approval in the browser. Confirm you are opening your own computer’s address.')
        message.setWordWrap(True);layout.addWidget(message)
        # A successful mDNS publisher does not mean a phone browser can resolve .local.
        image=qrcode.make(direct).convert('RGB');data=io.BytesIO();image.save(data,'PNG')
        pixmap=QPixmap();pixmap.loadFromData(data.getvalue())
        qr=QLabel();qr.setPixmap(pixmap.scaled(320,320,Qt.KeepAspectRatio,Qt.FastTransformation));qr.setAlignment(Qt.AlignCenter);layout.addWidget(qr)
        label=QLabel(f'{direct}\n\nScan again if your computer’s Wi-Fi address changes.\nOptional hostname (only on networks that support it):\n{stable}\n\nPairing code: {self.auth.code}')
        label.setWordWrap(True);label.setTextInteractionFlags(Qt.TextSelectableByMouse);layout.addWidget(label)
        close=QPushButton('Done');close.clicked.connect(dialog.accept);layout.addWidget(close)
        dialog.exec()

    def show_trusted_devices(self):
        from PySide6.QtWidgets import QDialog,QListWidget
        dialog=QDialog(self);dialog.setWindowTitle('Remembered phones');dialog.resize(480,340)
        layout=QVBoxLayout(dialog);layout.addWidget(QLabel('Revoke a phone to require pairing again.'))
        devices=QListWidget();layout.addWidget(devices)
        rows=[]
        def refresh():
            rows[:]=self.auth.trust.list_devices() if self.server else []
            devices.clear();devices.addItems([r['name'] for r in rows])
        def revoke():
            index=devices.currentRow()
            if index<0:return
            if self.auth.revoke_device(rows[index]['id']):self.desktop.release()
            refresh();self.update_status()
        button=QPushButton('Revoke selected phone');button.clicked.connect(revoke);layout.addWidget(button)
        done=QPushButton('Done');done.clicked.connect(dialog.accept);layout.addWidget(done)
        refresh();dialog.exec()

    def closeEvent(self, event):
        self.stop.set()
        if self.discovery:self.discovery.close()
        if self.server:
            self.server.shutdown(); self.server.server_close()
        if self.desktop:
            self.desktop.release()
        event.accept()


def migrate_state(state):
    """Carry the certificate and remembered phones over from the Sofa Remote-era directory once."""
    if (state / 'cert.pem').exists():
        return
    legacy = Path(str(state).replace('ComputerRemote', 'SofaRemote').replace('Computer Remote', 'Sofa Remote'))
    if legacy == state or not (legacy / 'cert.pem').exists():
        return
    state.mkdir(parents=True, exist_ok=True)
    for name in ('cert.pem', 'key.pem', 'trusted_devices.json'):
        if (legacy / name).exists() and not (state / name).exists():
            shutil.copy2(legacy / name, state / name)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('Computer Remote')
    app.setApplicationDisplayName('Computer Remote')
    app.setOrganizationName('ComputerRemote')
    window = Window(); window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
