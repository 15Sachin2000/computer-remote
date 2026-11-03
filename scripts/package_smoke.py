"""Launch a packaged companion and check local TLS/assets; never send host input."""
import argparse
import http.client
import os
from pathlib import Path
import ssl
import subprocess
import time

parser=argparse.ArgumentParser()
parser.add_argument('executable',type=Path)
args=parser.parse_args()
Path('artifacts').mkdir(exist_ok=True)
environment=dict(os.environ,QT_QPA_PLATFORM='offscreen')
with open('artifacts/package-launch.log','wb') as log:
    process=subprocess.Popen([str(args.executable.resolve())],env=environment,stdout=log,stderr=log)
    try:
        deadline=time.monotonic()+45
        while True:
            if process.poll() is not None:
                raise RuntimeError(f'Packaged app exited: {process.returncode}. See package-launch.log')
            try:
                connection=http.client.HTTPSConnection('127.0.0.1',8765,context=ssl._create_unverified_context(),timeout=2)
                connection.request('GET','/health');response=connection.getresponse();payload=response.read()
                connection.close()
                if response.status==200 and b'Computer Remote' in payload:break
            except OSError:
                pass
            if time.monotonic()>deadline:raise RuntimeError('Packaged app did not start its local TLS server')
            time.sleep(.25)
        connection=http.client.HTTPSConnection('127.0.0.1',8765,context=ssl._create_unverified_context(),timeout=3)
        connection.request('GET','/web/');response=connection.getresponse();body=response.read()
        assert response.status==200 and b'Computer Remote' in body,'Packaged web assets missing'
        connection.close()
        print('PASS: packaged application launches, serves HTTPS health and includes browser assets; no host input sent')
    finally:
        process.terminate()
        try:process.wait(timeout=8)
        except subprocess.TimeoutExpired:process.kill();process.wait()
