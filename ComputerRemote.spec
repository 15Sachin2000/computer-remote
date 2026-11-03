# Build on each target OS: .venv/bin/pyinstaller --noconfirm ComputerRemote.spec
import sys
from PyInstaller.utils.hooks import collect_submodules

a = Analysis(['desktop_entry.py'], pathex=['.'], datas=[('companion/web','companion/web')],
    hiddenimports=collect_submodules('pynput') + collect_submodules('mss') + collect_submodules('zeroconf'),
    excludes=['PySide6.QtWebEngineCore', 'PySide6.QtWebEngineWidgets', 'PySide6.QtQml', 'PySide6.QtQuick'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='Computer Remote', console=False)
collection = COLLECT(exe, a.binaries, a.datas, name='Computer Remote')
if sys.platform == 'darwin':
    app = BUNDLE(collection, name='Computer Remote.app', bundle_identifier='dev.computerremote.desktop',
        info_plist={'CFBundleDisplayName': 'Computer Remote', 'CFBundleName': 'Computer Remote',
            'CFBundleShortVersionString': '0.9.2', 'CFBundleVersion': '15',
            'NSHighResolutionCapable': True,
            'NSLocalNetworkUsageDescription': 'Connect your phone to control this computer over your local Wi-Fi.',
            'NSScreenCaptureUsageDescription': 'Show your computer screen in Computer Remote on your phone.',
            'NSAppleEventsUsageDescription': 'Run the power and application actions you select on your phone.'})
