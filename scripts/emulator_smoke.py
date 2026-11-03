"""Drive the installed app through ADB and verify real HTTPS requests end to end.

Default: own demo server (no host input). --live uses an already running companion.
Screenshots are kept in artifacts/. No codes/tokens are written to test reports.
"""
import argparse
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
from http.server import ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from companion.core import Pairing
from companion.desktop import Desktop
from companion.server import certificate, make_handler, RemoteServer

parser = argparse.ArgumentParser()
parser.add_argument('--serial', default='emulator-5554')
parser.add_argument('--live', action='store_true')
parser.add_argument('--denied', action='store_true', help='Test permission guidance without host input')
parser.add_argument('--code')
parser.add_argument('--port', type=int, default=18765)
args = parser.parse_args()
adb_path = Path(os.environ.get('ANDROID_HOME', Path.home() / 'Library/Android/sdk')) / 'platform-tools/adb'


def adb(*parts, binary=False):
    result = subprocess.run([str(adb_path), '-s', args.serial, *parts], check=True, capture_output=True, timeout=25)
    return result.stdout if binary else result.stdout.decode()


def tree():
    result = adb('shell', 'uiautomator', 'dump', '/sdcard/computer-remote-window.xml')
    if 'dumped to' not in result:
        raise ET.ParseError('UI hierarchy was not refreshed')
    return ET.fromstring(adb('shell', 'cat', '/sdcard/computer-remote-window.xml'))


def wait_node(predicate, timeout=20):
    deadline = time.monotonic() + timeout
    doc = ET.Element('empty')
    while time.monotonic() < deadline:
        try:
            doc = tree()
        except (subprocess.CalledProcessError, ET.ParseError):
            time.sleep(0.5)
            continue
        for node in doc.iter('node'):
            if predicate(node.attrib):
                return node.attrib
        time.sleep(0.4)
    raise AssertionError('Expected UI element not found: ' + ET.tostring(doc, encoding='unicode')[:5000])


def node_text(text):
    return wait_node(lambda a: a.get('text', '').casefold() == text.casefold())


def bounds(node):
    return [int(n) for n in re.findall(r'\d+', node['bounds'])]


def tap(node):
    x1, y1, x2, y2 = bounds(node)
    adb('shell', 'input', 'tap', str((x1+x2)//2), str((y1+y2)//2))


def click(text):
    tap(node_text(text))


def screenshot(name):
    (ROOT / 'artifacts' / f'{name}.png').write_bytes(adb('exec-out', 'screencap', '-p', binary=True))


def enter(node, text):
    tap(node)
    time.sleep(0.4)  # Let the emulator finish focusing/binding the IME.
    adb('shell', 'input', 'text', text.replace(' ', '%s'))
    wait_node(lambda a: a.get('class') == 'android.widget.EditText' and a.get('text') == text)
    adb('shell', 'input', 'keyevent', '4')


server = None
desktop = None
try:
    cert, key, fingerprint = certificate(ROOT / '.computerremote')
    if not args.live:
        auth, desktop = Pairing(), Desktop(demo=True)
        help_opened, frame_requests = [], []
        if args.denied:
            desktop.permissions = lambda: {'input': False, 'screen': False}
            desktop.permission_help = lambda feature: help_opened.append(feature)
            def no_capture(*args, **kwargs):
                frame_requests.append(True)
                raise RuntimeError('Screen permission denied')
            desktop.frame = no_capture
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        server = RemoteServer(('127.0.0.1', args.port), make_handler(auth, desktop), ctx)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        code = auth.code
    else:
        assert args.code, '--code is required with --live'
        code = args.code
    adb('shell', 'pm', 'clear', 'dev.computerremote')
    adb('shell', 'am', 'start', '-n', 'dev.computerremote/.MainActivity')
    node_text('Enter address and code manually')
    screenshot('pairing')
    click('Enter address and code manually')
    fields = [n.attrib for n in tree().iter('node') if n.get('class') == 'android.widget.EditText']
    enter(fields[0], f'10.0.2.2:{args.port}')
    fields = [n.attrib for n in tree().iter('node') if n.get('class') == 'android.widget.EditText']
    enter(fields[1], code)
    click('Connect to computer')
    message = wait_node(lambda a: fingerprint[:8] in a.get('text', ''))
    assert ' '.join(fingerprint[i:i+8] for i in range(0, 64, 8)) in message['text']
    # Auto-approve ONLY the exact fingerprint from our local certificate.
    click('Matches — pair')
    if args.denied:
        node_text('Fix permissions on Mac')
        screenshot('permissions-denied')
        before = desktop.events
        click('Left click')
        click('Right click')
        assert desktop.events == before, 'Blocked input was sent to the desktop'
        assert not frame_requests, 'Phone requested frames despite missing permission'
        click('Fix permissions on Mac')
        time.sleep(0.5)
        assert help_opened, 'Desktop setup window was not requested'
        desktop.permissions = lambda: {'input': True, 'screen': False}
        time.sleep(1.5)
        node_text('Enable screen preview (optional)')
        before = desktop.events
        click('Left click')
        time.sleep(.3)
        assert desktop.events > before, 'Mouse-only control blocked by missing screen permission'
        assert not frame_requests, 'Default trackpad-only mode captured screen'
        click('Enable screen preview (optional)')
        click('Keep trackpad only')
        assert not frame_requests, 'Cancelling preview enabled capture'
        click('Enable screen preview (optional)')
        click('Set up preview')
        deadline=time.monotonic()+5
        while (not help_opened or help_opened[-1]!='screen') and time.monotonic()<deadline:
            time.sleep(.05)
        assert help_opened[-1] == 'screen', 'Preview request opened wrong permission step'
        from companion.desktop import Desktop as RealDesktop
        desktop.frame = RealDesktop.frame.__get__(desktop)
        desktop.permissions = lambda: {'input': True, 'screen': True}
        print('PASS: input-only setup worked without screen access; optional preview cancellation and opt-in setup verified', flush=True)
    else:
        click('Enable screen preview (optional)')
    wait_node(lambda a: 'fps · Display' in a.get('text', ''), timeout=30)
    screenshot('live-preview' if args.live else 'demo-preview')
    print('PASS: certificate verification, pairing and decoded screen frames', flush=True)
    if desktop is not None:
        before = desktop.events
        track = wait_node(lambda a: a.get('content-desc', '').startswith('Trackpad.'))
        x1, y1, x2, y2 = bounds(track)
        adb('shell', 'input', 'swipe', str(x1+80), str((y1+y2)//2), str(x2-80), str((y1+y2)//2+30), '400')
        time.sleep(0.5)
        assert desktop.events > before, 'Trackpad did not send commands'
        preview = wait_node(lambda a: a.get('content-desc', '').startswith('Live screen preview.'))
        x1, y1, x2, y2 = bounds(preview)
        before = desktop.events
        adb('shell', 'input', 'swipe', str((x1+x2)//2), str((y1+y2)//2), str((x1+x2)//2+80), str((y1+y2)//2), '500')
        deadline = time.monotonic() + 5
        while "'state': 'up'" not in desktop.last_command and time.monotonic() < deadline:
            time.sleep(0.05)
        assert desktop.events > before, 'Preview did not send commands'
        assert "'state': 'up'" in desktop.last_command, f'Preview drag did not release: {desktop.last_command}'
        print('PASS: relative trackpad and absolute preview drag delivered over TLS', flush=True)
        fps = wait_node(lambda a:'fps · Display' in a.get('text',''))['text']
        print('Observed demo preview:',fps,flush=True)
        old_auto=adb('shell','settings','get','system','accelerometer_rotation').strip()
        old_rotation=adb('shell','settings','get','system','user_rotation').strip()
        try:
            adb('shell','settings','put','system','accelerometer_rotation','0')
            adb('shell','settings','put','system','user_rotation','1')
            time.sleep(1)
            p=wait_node(lambda a:a.get('content-desc','').startswith('Live screen preview.'))
            t=wait_node(lambda a:a.get('content-desc','').startswith('Trackpad.'))
            assert bounds(p)[0]<bounds(t)[0] and bounds(p)[3]-bounds(p)[1]>=100, 'Landscape surfaces are squeezed or stacked'
            assert auth.sessions,'Rotation revoked the paired session'
            screenshot('remote-landscape')
        finally:
            for key,value in [('accelerometer_rotation',old_auto),('user_rotation',old_rotation)]:
                if value=='null':adb('shell','settings','delete','system',key)
                else:adb('shell','settings','put','system',key,value)
        time.sleep(.5)
        wait_node(lambda a:'fps · Display' in a.get('text',''))
        print('PASS: portrait/landscape kept session and usable side-by-side surfaces',flush=True)
        click('Keyboard')
        field = wait_node(lambda a: a.get('class') == 'android.widget.EditText')
        enter(field, 'Hello from Computer Remote')
        time.sleep(0.5)
        assert "'type': 'text_edit'" in desktop.last_command, 'Typing required Send instead of streaming edits'
        before = desktop.events
        click('Clear phone text')
        time.sleep(0.3)
        assert desktop.events == before, 'Clearing local typing buffer edited the computer'
        click('Live typing')
        field = wait_node(lambda a: a.get('class') == 'android.widget.EditText')
        enter(field, 'Manual text still works')
        before = desktop.events
        time.sleep(.3)
        assert desktop.events == before, 'Manual mode sent text early'
        click('Send text')
        time.sleep(0.5)
        assert "'type': 'text'" in desktop.last_command
        screenshot('keyboard')
        click('Media')
        play = wait_node(lambda a: a.get('content-desc') == 'Play / pause')
        tap(play)
        time.sleep(0.5)
        assert "'action': 'play_pause'" in desktop.last_command
        rewind=wait_node(lambda a:a.get('content-desc')=='Rewind 10 seconds');tap(rewind)
        time.sleep(.3);assert "'action': 'seek_backward'" in desktop.last_command
        forward=wait_node(lambda a:a.get('content-desc')=='Forward 10 seconds');tap(forward)
        time.sleep(.3);assert "'action': 'seek_forward'" in desktop.last_command
        back=wait_node(lambda a:a.get('content-desc')=='Computer/browser Back');tap(back)
        time.sleep(.3);assert "'key': 'browser_back'" in desktop.last_command
        screenshot('media')
        click('Apps')
        search=wait_node(lambda a:a.get('content-desc')=='Search computer apps')
        enter(search,'calc')
        app=wait_node(lambda a:a.get('content-desc')=='Open Calculator')
        tap(app);time.sleep(.3)
        assert "'type': 'launch_app'" in desktop.last_command,'App launch did not reach companion'
        screenshot('apps')
        print('PASS: installed app list, search and launch delivered over TLS',flush=True)
        click('Tools')
        click('Brightness +');time.sleep(.3)
        assert "'type': 'brightness'" in desktop.last_command
        screenshot('tools-brightness')
        # Settings are intentionally scrollable, keeping large touch targets.
        for _ in range(5):
            doc=tree()
            if any(n.get('text')=='Restart' and n.get('bounds')!='[0,0][0,0]' for n in doc.iter('node')):break
            adb('shell','input','swipe','540','1700','540','650','300')
        screenshot('tools')
        click('Restart')
        before = desktop.events
        click('Cancel')
        time.sleep(0.3)
        assert desktop.events == before, 'Cancelled power action was sent'
        print('PASS: keyboard, media and power cancellation', flush=True)
        click('Remote')
        wait_node(lambda a: 'fps · Display' in a.get('text', ''))
        click('Disconnect')
        node_text('Enter address and code manually')
        assert not auth.sessions, 'Disconnect did not revoke token'
        print('PASS: disconnect revoked session', flush=True)
        node_text('Remembered computers')
        adb('shell','am','force-stop','dev.computerremote')
        adb('shell','am','start','-n','dev.computerremote/.MainActivity')
        node_text('Remembered computers')
        assert not auth.sessions,'Opening app reconnected without tapping Connect'
        auth.open_until=0
        click('Connect')
        node_text('Enable screen preview (optional)')
        assert auth.sessions,'Remembered Connect did not resume expired-code session'
        identity=auth.trust.list_devices()[0]['id']
        auth.revoke_device(identity);desktop.release()
        node_text('Remembered computers')
        assert not auth.sessions,'Revoke retained active session'
        click('Connect')
        wait_node(lambda a:'no longer trusted' in a.get('text',''))
        click('Forget');click('Forget')
        deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            if not any(n.get('text')=='Remembered computers' for n in tree().iter('node')):break
            time.sleep(.2)
        else:raise AssertionError('Forget did not remove saved computer')
        print('PASS: remembered computer survived app restart; explicit Connect resumed without QR/code; revoke and Forget worked',flush=True)
    report = 'live-smoke.json' if args.live else 'permissions-denied-smoke.json' if args.denied else 'demo-smoke.json'
    (ROOT / 'artifacts' / report).write_text(json.dumps({
        'passed': True, 'mode': 'live-capture-only' if args.live else 'permissions-recovery' if args.denied else 'demo-end-to-end',
        'time': time.strftime('%Y-%m-%d %H:%M:%S'), 'serial': args.serial,
        'host_input_tested': False,
    }, indent=2))
finally:
    if server:
        server.shutdown(); server.server_close()
