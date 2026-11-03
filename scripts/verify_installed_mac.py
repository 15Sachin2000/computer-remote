"""Test the installed companion over TLS: consent status, live frame, reversible pointer.

Pass the code currently displayed by the desktop window. Replaces the current
phone session; scan the desktop QR again afterward. Does not click, type or run
power actions. Does not modify the installed app or its permission identity.
"""
import argparse
import http.client
import io
import json
import ssl
import time
from pathlib import Path
import Quartz
from PIL import Image

parser = argparse.ArgumentParser()
parser.add_argument('--code', required=True)
args = parser.parse_args()
certificate = Path.home() / 'Library/Application Support/ComputerRemote/Computer Remote/cert.pem'
context = ssl.create_default_context(cafile=str(certificate))
context.check_hostname = False  # Trust this exact local companion certificate.
headers = {'Content-Type': 'application/json'}

def request(path, body=None):
    connection = http.client.HTTPSConnection('127.0.0.1', 8765, context=context, timeout=5)
    try:
        connection.request('POST' if body is not None else 'GET', path,
                           json.dumps(body) if body is not None else None, headers)
        response = connection.getresponse(); data = response.read()
        if response.status != 200:
            raise RuntimeError(data.decode())
        return data
    finally:
        connection.close()

def command(body):
    return json.loads(request('/command', body))

def position():
    p = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
    return float(p.x), float(p.y)

headers['Authorization'] = 'Bearer ' + json.loads(request('/pair', {'code': args.code, 'device': 'Installed app verification'}))['token']
try:
    info = json.loads(request('/info'))
    print('Installed app permissions:', info['permissions'], flush=True)
    if not all(info['permissions'].values()):
        raise SystemExit('Permission approval is still needed for this installed copy. No input attempted.')
    image = Image.open(io.BytesIO(request('/frame?display=1&width=800')))
    assert image.format == 'JPEG' and image.width > 0
    print('PASS: installed app captured a live JPEG:', image.size, flush=True)
    start = position()
    monitor = next(m for m in info['displays'] if m['left'] <= start[0] < m['left'] + m['width'] and m['top'] <= start[1] < m['top'] + m['height'])
    dx = 8 if start[0] < monitor['left'] + monitor['width'] - 16 else -8
    try:
        command({'type': 'move', 'dx': dx, 'dy': 0})
        time.sleep(0.2)
        after = position()
        moved = abs(after[0] - start[0] - dx) <= 1 and abs(after[1] - start[1]) <= 1
    finally:
        command({'type': 'absolute', 'display': monitor['id'],
                 'x': (start[0] - monitor['left']) / (monitor['width'] - 1),
                 'y': (start[1] - monitor['top']) / (monitor['height'] - 1)})
        time.sleep(0.2)
    restored = position()
    assert moved, f'Cursor did not move as expected (or local mouse was moving): {start} → {after}'
    assert abs(restored[0] - start[0]) <= 1 and abs(restored[1] - start[1]) <= 1, f'Pointer restore mismatch: {start} → {restored}'
    print('PASS: installed app moved the pointer 8 pixels and restored its position', flush=True)
finally:
    request('/disconnect', {})
