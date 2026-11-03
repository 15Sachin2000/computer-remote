"""Verify the desktop window, pairing QR and HTTPS server without sending input."""
import http.client
import ssl
import sys
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication
from companion.gui import Window

app = QApplication([])
app.setOrganizationName('ComputerRemoteTest')
app.setApplicationName('Computer Remote Verification')
QSettings().setValue('permission_setup_shown', True)
window = Window()
try:
    window.show(); app.processEvents()
    assert window.server, window.session_label.text()
    assert not window.qr.pixmap().isNull(), 'QR image not rendered'
    old = window.auth.code
    window.refresh_pairing()
    assert window.auth.open_until > window.auth.clock(), 'New pairing window not opened'
    connection = http.client.HTTPSConnection('127.0.0.1', 8765, context=ssl._create_unverified_context(), timeout=3)
    connection.request('GET', '/health')
    response = connection.getresponse()
    assert response.status == 200 and b'Computer Remote' in response.read()
    connection.close()
    window.grab().save(str(Path(__file__).resolve().parents[1] / 'artifacts/desktop-window.png'))
    permissions = window.desktop.permissions
    window.desktop.permissions = lambda: {'input': False, 'screen': False}
    window.desktop.command({'type': 'permission_help'})
    app.processEvents()
    assert window.setup_dialog and window.setup_dialog.isVisible(), 'Grant Access did not open'
    assert 'Approval needed' in window.setup_dialog.input_status.text()
    assert not window.setup_dialog.screen_toggle.isChecked(), 'Screen Recording was requested by default'
    assert window.setup_dialog.screen_button.isHidden(), 'Optional screen permission step is visible by default'
    window.setup_dialog.check_again()
    assert window.setup_dialog.isVisible(), 'Recheck should explain denied access without silently closing'
    assert 'still denies' in window.setup_dialog.feedback.text()
    # Confirm repair is scoped to this app and is never performed on Cancel.
    dialog = window.setup_dialog
    bundle = dialog.bundle
    dialog.bundle = Path('/Applications/Computer Remote.app')
    original_request = window.request_input
    requested = []
    window.request_input = lambda: requested.append('input')
    from PySide6.QtWidgets import QMessageBox
    with patch('companion.permission_setup.QMessageBox.question', return_value=QMessageBox.Cancel), patch('companion.permission_setup.subprocess.run') as reset:
        dialog.repair_approval()
        reset.assert_not_called()
    with patch('companion.permission_setup.QMessageBox.question', return_value=QMessageBox.Yes), patch('companion.permission_setup.subprocess.run', return_value=SimpleNamespace(returncode=0)) as reset:
        dialog.repair_approval()
        assert reset.call_args.args[0] == ['/usr/bin/tccutil', 'reset', 'Accessibility', 'dev.computerremote.desktop']
        assert requested == ['input']
    dialog.bundle = bundle
    window.request_input = original_request
    window.setup_dialog.check_done()
    assert not window.setup_dialog.isVisible(), 'Done trapped the user when access was denied'
    window.open_grant_access()
    window.setup_dialog.grab().save(str(Path(__file__).resolve().parents[1] / 'artifacts/grant-access.png'))
    window.desktop.permissions = lambda: {'input': True, 'screen': False}
    window.setup_dialog.check_done()
    assert not window.setup_dialog.isVisible(), 'Mouse-only setup required Screen Recording'
    window.open_grant_access('screen')
    assert window.setup_dialog.screen_toggle.isChecked()
    window.setup_dialog.check_again()
    assert window.setup_dialog.isVisible(), 'Opted-in preview ignored missing screen permission'
    assert 'Optional screen preview still needs' in window.setup_dialog.feedback.text()
    window.desktop.permissions = lambda: {'input': True, 'screen': True}
    window.setup_dialog.check_done()
    assert not window.setup_dialog.isVisible(), 'Granted preview setup did not close'
    window.desktop.permissions = lambda: {'input': True, 'screen': False}
    window.setup_dialog.screen_toggle.setChecked(False)
    window.show_initial_setup()
    assert not window.setup_dialog.isVisible(), 'Startup reopened setup despite input permission already being granted'
    window.desktop.permissions = permissions
    # Inspect the new modal UIs through their real Qt event loop.
    from PySide6.QtWidgets import QLabel,QListWidget,QPushButton
    errors=[]
    def inspect_web():
        dialog=app.activeModalWidget()
        try:
            assert dialog and dialog.windowTitle()=='Web remote / iPhone'
            assert any('/web/' in label.text() for label in dialog.findChildren(QLabel))
            dialog.grab().save(str(Path(__file__).resolve().parents[1]/'artifacts/web-connection-dialog.png'))
        except BaseException as error:errors.append(error)
        finally:
            if dialog:dialog.accept()
    QTimer.singleShot(60,inspect_web);window.show_web_remote()
    assert not errors,errors
    name='UI verification phone'
    saved=window.auth.remember(window.auth.pair(window.auth.code,name),name)
    def inspect_trust():
        dialog=app.activeModalWidget()
        try:
            listing=dialog.findChild(QListWidget)
            index=next(i for i in range(listing.count()) if listing.item(i).text()==name)
            listing.setCurrentRow(index)
            next(button for button in dialog.findChildren(QPushButton) if button.text()=='Revoke selected phone').click()
            assert not window.auth.trust.authorized(saved['id'],saved['secret'])
        except BaseException as error:errors.append(error)
        finally:
            if dialog:dialog.accept()
    QTimer.singleShot(60,inspect_trust);window.show_trusted_devices()
    assert not errors,errors
    print('PASS: desktop window, QR image, pairing refresh, HTTPS health and shutdown')
finally:
    window.close(); app.processEvents()
