"""Exercise the scanner in portrait and landscape on a test emulator."""
import io
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ADB = Path.home() / 'Library/Android/sdk/platform-tools/adb'
def adb(*args):
    return subprocess.check_output([str(ADB), '-s', 'emulator-5554', *args], timeout=20)

old_auto = adb('shell', 'settings', 'get', 'system', 'accelerometer_rotation').decode().strip()
old_rotation = adb('shell', 'settings', 'get', 'system', 'user_rotation').decode().strip()
try:
    adb('shell', 'settings', 'put', 'system', 'accelerometer_rotation', '0')
    adb('shell', 'settings', 'put', 'system', 'user_rotation', '0')
    adb('shell', 'pm', 'grant', 'dev.computerremote', 'android.permission.CAMERA')
    adb('shell', 'am', 'force-stop', 'dev.computerremote')
    adb('shell', 'am', 'start', '-n', 'dev.computerremote/.MainActivity')
    time.sleep(1)
    adb('shell', 'uiautomator', 'dump', '/sdcard/scanner.xml')
    tree = ET.fromstring(adb('shell', 'cat', '/sdcard/scanner.xml'))
    node = next(n for n in tree.iter('node') if 'Scan computer QR code' in n.get('text', ''))
    x1, y1, x2, y2 = map(int, re.findall(r'\d+', node.get('bounds')))
    adb('shell', 'input', 'tap', str((x1+x2)//2), str((y1+y2)//2))
    for rotation, name, portrait in [('0', 'portrait', True), ('1', 'landscape', False)]:
        adb('shell', 'settings', 'put', 'system', 'user_rotation', rotation)
        for attempt in range(15):
            time.sleep(0.4)
            raw = adb('exec-out', 'screencap', '-p')
            width, height = Image.open(io.BytesIO(raw)).size
            if (width < height) == portrait:
                break
        else:
            raise AssertionError(f'Scanner did not follow {name} orientation')
        activity = adb('shell', 'dumpsys', 'activity', 'activities').decode()
        resumed = next(line for line in activity.splitlines() if 'topResumedActivity=' in line)
        assert 'QrCaptureActivity' in resumed, resumed
        (ROOT / f'artifacts/scanner-{name}.png').write_bytes(raw)
        print(f'PASS: scanner {name}: {width} × {height}', flush=True)
finally:
    adb('shell', 'input', 'keyevent', '4')
    for key, value in [('accelerometer_rotation', old_auto), ('user_rotation', old_rotation)]:
        if value == 'null':
            adb('shell', 'settings', 'delete', 'system', key)
        else:
            adb('shell', 'settings', 'put', 'system', key, value)
