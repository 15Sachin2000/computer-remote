"""User-approved macOS permission setup; never changes the privacy database."""
import subprocess
import platform
import sys
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QCheckBox, QMessageBox


def app_bundle():
    for path in Path(sys.executable).parents:
        if path.suffix == '.app':
            return path
    return None


class PermissionSetup(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle('Grant Access — Computer Remote')
        self.resize(640, 760)
        self.setMinimumWidth(600)
        layout = QVBoxLayout(self); layout.setSpacing(14)
        def text(value):
            label = QLabel(value); label.setWordWrap(True)
            label.setMinimumHeight(max(24, label.heightForWidth(560)))
            layout.addWidget(label)
            return label
        text('Set up your Mac once').setStyleSheet('font-size:24px;font-weight:600')
        self.bundle = app_bundle()
        text('Running copy: ' + (str(self.bundle) if self.bundle else 'Python source launcher'))
        text('Keep Computer Remote in Applications before granting access. In each settings page, enable this copy of Computer Remote. If it is missing, use + to add it. An older copy with the same name may need to be removed and this copy added again.')
        self.input_status = text('')
        button = QPushButton('1. Allow mouse and keyboard (Accessibility)')
        button.clicked.connect(window.request_input); layout.addWidget(button)
        self.screen_toggle = QCheckBox('Use live screen preview (optional)')
        self.screen_toggle.setChecked(window.preview_requested)
        layout.addWidget(self.screen_toggle)
        self.screen_status = text('')
        self.screen_button = QPushButton('Allow screen preview (Screen Recording)')
        self.screen_button.clicked.connect(window.request_screen); layout.addWidget(self.screen_button)
        self.screen_toggle.toggled.connect(self.set_preview)
        self.set_preview(self.screen_toggle.isChecked())
        text('For mouse and keyboard only, approve Accessibility. Some macOS versions call it “Device Control & Data Access”. Only enable Screen Recording if you want live preview. After approving preview access, quit and reopen if macOS asks.')
        button = QPushButton('Show this app in Finder')
        button.clicked.connect(self.reveal); layout.addWidget(button)
        button = QPushButton('3. Quit Computer Remote so I can reopen it')
        button.clicked.connect(window.close); layout.addWidget(button)
        self.feedback = text('')
        self.feedback.setVisible(False)
        self.repair_button = QPushButton('Repair an old Computer Remote approval…')
        self.repair_button.setVisible(False)
        self.repair_button.clicked.connect(self.repair_approval)
        layout.addWidget(self.repair_button)
        button = QPushButton('Check permissions again')
        button.clicked.connect(self.check_again); layout.addWidget(button)
        button = QPushButton('Done — return to QR code')
        button.clicked.connect(self.check_done); layout.addWidget(button)
        self.timer = QTimer(self); self.timer.timeout.connect(self.refresh); self.timer.start(1000)
        self.refresh()

    def reveal(self):
        if self.bundle:
            subprocess.Popen(['open', '-R', str(self.bundle)])

    def set_preview(self, enabled):
        self.window.preview_requested = enabled
        self.screen_status.setVisible(enabled)
        self.screen_button.setVisible(enabled)

    def refresh(self):
        if not self.window.desktop:
            return
        state = self.window.desktop.permissions()
        self.input_status.setText('Mouse & keyboard: ' + ('Allowed' if state['input'] else 'Approval needed'))
        self.screen_status.setText('Screen preview: ' + ('Allowed' if state['screen'] else 'Approval needed'))

    def check_again(self):
        self.refresh(); self.window.update_status()
        if self.window.desktop:
            state = self.window.desktop.permissions()
            if not state['input']:
                message = 'macOS still denies mouse and keyboard access for this running copy. If the switch is already on, it may belong to an older build. Approve the current app, then quit and reopen it.'
            elif self.screen_toggle.isChecked() and not state['screen']:
                message = 'Mouse and keyboard are ready. Optional screen preview still needs Screen Recording approval; reopen the app after granting it if macOS asks.'
            else:
                message = 'Ready. Your chosen features have access. Press Done to return to the QR code.'
        else:
            message = 'The desktop service did not start. Close another copy of Computer Remote, then reopen this one.'
        self.feedback.setText(message)
        self.feedback.setMinimumHeight(max(24, self.feedback.heightForWidth(560)))
        self.feedback.setVisible(True)
        needs_access = bool(self.window.desktop) and (not state['input'] or (self.screen_toggle.isChecked() and not state['screen']))
        self.repair_button.setVisible(needs_access and self.bundle is not None)

    def repair_approval(self):
        if platform.system() != 'Darwin' or self.bundle is None or not self.window.desktop:
            return
        state = self.window.desktop.permissions()
        service = 'Accessibility' if not state['input'] else 'ScreenCapture' if self.screen_toggle.isChecked() and not state['screen'] else None
        if service is None:
            self.check_again(); return
        choice = QMessageBox.question(self, 'Replace an outdated approval?',
            f'This clears only Computer Remote’s saved {service} decision. You will need to approve the current app again in macOS settings. Other apps are unaffected.',
            QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
        if choice != QMessageBox.Yes:
            return
        result = subprocess.run(['/usr/bin/tccutil', 'reset', service, 'dev.computerremote.desktop'], capture_output=True, text=True)
        self.feedback.setVisible(True)
        if result.returncode:
            self.feedback.setText('macOS could not clear the old approval. Use System Settings to remove the old Computer Remote entry, then add this running copy.')
            return
        self.feedback.setText('Old approval cleared. Approve this copy in the settings page that opens, then quit and reopen if requested.')
        if service == 'Accessibility':
            self.window.request_input()
        else:
            self.window.request_screen()

    def check_done(self):
        # Dismissing setup is always allowed. The server still enforces actual OS
        # permissions, and the main window continues to show the real status.
        self.window.update_status()
        self.accept()
