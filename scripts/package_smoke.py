"""Launch a packaged companion and check local TLS/assets; never send host input."""
import argparse
import http.client
import os
from pathlib import Path
import ssl
import sys
import subprocess
import time

parser=argparse.ArgumentParser()
parser.add_argument('executable',type=Path)
args=parser.parse_args()
artifacts = Path('artifacts')
artifacts.mkdir(exist_ok=True)
environment = dict(os.environ, QT_QPA_PLATFORM='offscreen')
startup_timeout = 120
with (artifacts / 'package-launch.log').open('wb') as log:
    process=subprocess.Popen([str(args.executable.resolve())],env=environment,stdout=log,stderr=log)
    try:
        began = time.monotonic()
        deadline = began + startup_timeout
        last_probe = 'no response'
        context = ssl._create_unverified_context()
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f'Packaged app exited: {process.returncode}. See package-launch.log')
            connection = http.client.HTTPSConnection('127.0.0.1', 8765, context=context, timeout=2)
            try:
                connection.request('GET', '/health')
                response = connection.getresponse()
                payload = response.read()
                if response.status == 200 and b'Computer Remote' in payload:
                    print(f'Local HTTPS health ready after {time.monotonic() - began:.1f}s', flush=True)
                    break
                last_probe = f'HTTP {response.status} with unexpected health response'
            except (OSError, http.client.HTTPException) as exc:
                last_probe = f'{type(exc).__name__}: {exc}'
            finally:
                connection.close()
            time.sleep(.25)
        else:
            if sys.platform == 'darwin' and process.poll() is None:
                try:
                    subprocess.run(['/usr/bin/sample', str(process.pid), '1', '1', '-file',
                                    str(artifacts / 'package-startup-sample.log')],
                                   stdout=log, stderr=log, timeout=8, check=False)
                except (OSError, subprocess.TimeoutExpired):
                    pass
            raise RuntimeError(
                f'Packaged app did not start its local TLS server within {startup_timeout}s. '
                f'Last health probe: {last_probe}. See the package logs.'
            )
        connection=http.client.HTTPSConnection('127.0.0.1',8765,context=context,timeout=3)
        connection.request('GET','/web/');response=connection.getresponse();body=response.read()
        assert response.status==200 and b'Computer Remote' in body,'Packaged web assets missing'
        connection.close()
        print('PASS: packaged application launches, serves HTTPS health and includes browser assets; no host input sent')
    finally:
        process.terminate()
        try:process.wait(timeout=8)
        except subprocess.TimeoutExpired:process.kill();process.wait()
