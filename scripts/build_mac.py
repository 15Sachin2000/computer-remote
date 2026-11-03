"""Build internal Mac app with the same local signing identity on every build."""
import subprocess
import sys
from pathlib import Path
from local_mac_signing import sign

root = Path(__file__).resolve().parents[1]
subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', 'ComputerRemote.spec'], cwd=root, check=True)
app = root / 'dist/Computer Remote.app'
sign(app)  # Fail the build rather than distributing a fallback ad-hoc identity.
archive = root / 'artifacts/ComputerRemote-Mac-AppleSilicon-0.9.zip'
subprocess.run(['ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', str(app), str(archive)], check=True)
print('Ready:', archive)
