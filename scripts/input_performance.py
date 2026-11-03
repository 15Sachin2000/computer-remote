"""Measure Android command RTT against a local demo companion, never host input.
Requires assembled debug + instrumentation APKs and a running emulator.
"""
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import threading
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from companion.core import Pairing
from companion.desktop import Desktop
from companion.server import RemoteServer, certificate, make_handler

root = Path(__file__).resolve().parents[1]
adb = Path(os.environ.get('ANDROID_HOME', Path.home() / 'Library/Android/sdk')) / 'platform-tools/adb'
def run(*args):
    return subprocess.run([str(adb), '-s', 'emulator-5554', *args], capture_output=True, text=True, check=True).stdout

with tempfile.TemporaryDirectory(prefix='computer-remote-perf-') as directory:
    cert, key, _ = certificate(Path(directory))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.load_cert_chain(cert, key)
    server = RemoteServer(('127.0.0.1', 18766), make_handler(Pairing(code='314159'), Desktop(demo=True)), context)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        for apk in ('debug/app-debug.apk', 'androidTest/debug/app-debug-androidTest.apk'):
            print(run('install', '-r', str(root / 'android/app/build/outputs/apk' / apk)).strip())
        run('logcat', '-c')
        result = run('shell', 'am', 'instrument', '-w', '-e', 'class', 'dev.computerremote.PerformanceTests', '-e', 'performanceAddress', '10.0.2.2:18766', 'dev.computerremote.test/android.test.InstrumentationTestRunner')
        print(result)
        if 'OK (1 test)' not in result:
            raise RuntimeError('Performance instrumentation failed')
        print(run('logcat', '-d', '-s', 'ComputerRemotePerformance:I', '*:S'))
    finally:
        server.shutdown(); server.server_close()
