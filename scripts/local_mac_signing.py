"""Stable LOCAL signing for internal Mac builds. Not Developer ID / notarization.

Uses a dedicated app-specific keychain and pins the signing certificate in the
designated requirement. Does not change system trust or privacy approvals.
Private material stays outside the repository. Keep this identity for future builds.
"""
import argparse
import fcntl
import os
from pathlib import Path
import secrets
import shlex
import shutil
import subprocess
import sys
import tempfile

STATE = Path.home() / 'Library/Application Support/ComputerRemote/LocalSigning'
LEGACY_STATE = Path.home() / 'Library/Application Support/SofaRemote/LocalSigning'


def run(*args):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True)
    if result.returncode:
        # Never include argv: keychain commands carry a temporary password.
        raise RuntimeError(f'{Path(str(args[0])).name} failed: {result.stderr[-1500:]}')
    return result.stdout


def identity():
    if sys.platform != 'darwin':
        raise RuntimeError('Local Mac signing requires macOS.')
    if not STATE.exists() and LEGACY_STATE.exists():
        # Keep the established signing identity; only its folder name changes.
        STATE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        shutil.move(str(LEGACY_STATE), str(STATE))
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(STATE, 0o700)
    keychain = STATE / 'ComputerRemote-Signing.keychain-db'
    legacy_keychain = STATE / 'SofaRemote-Signing.keychain-db'
    password_file = STATE / 'keychain-password'
    certificate = STATE / 'signer.pem'
    with (STATE / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if legacy_keychain.exists() and not keychain.exists():
            legacy_keychain.rename(keychain)
        if not keychain.exists():
            if certificate.exists() or password_file.exists():
                raise RuntimeError('Incomplete local identity. Preserve LocalSigning and inspect it before retrying; do not silently replace a signing identity.')
            password = secrets.token_urlsafe(40)
            descriptor = os.open(password_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, 'w') as stream:
                stream.write(password)
            search_list = shlex.split(run('/usr/bin/security', 'list-keychains', '-d', 'user'))
            try:
                run('/usr/bin/security', 'create-keychain', '-p', password, keychain)
            finally:
                # Creating a dedicated keychain can add it to the search list.
                # Restore the original list; signing specifies this keychain explicitly.
                run('/usr/bin/security', 'list-keychains', '-d', 'user', '-s', *search_list)
            with tempfile.TemporaryDirectory(prefix='computer-remote-signing-') as temporary:
                private_key = Path(temporary) / 'private.pem'
                archive = Path(temporary) / 'identity.p12'
                run('openssl', 'req', '-new', '-x509', '-newkey', 'rsa:2048', '-noenc',
                    '-keyout', private_key, '-out', certificate, '-days', '3650',
                    '-subj', '/CN=Computer Remote Local Development/',
                    '-addext', 'extendedKeyUsage=codeSigning',
                    '-addext', 'keyUsage=critical,digitalSignature',
                    '-addext', 'basicConstraints=critical,CA:FALSE')
                run('openssl', 'pkcs12', '-export', '-legacy', '-inkey', private_key,
                    '-in', certificate, '-out', archive, '-passout', f'file:{password_file}')
                run('/usr/bin/security', 'unlock-keychain', '-p', password, keychain)
                run('/usr/bin/security', 'import', archive, '-k', keychain, '-P', password,
                    '-T', '/usr/bin/codesign')
                run('/usr/bin/security', 'set-key-partition-list', '-S', 'apple-tool:,apple:',
                    '-s', '-k', password, keychain)
        if not certificate.exists() or not password_file.exists():
            raise RuntimeError('Signing keychain exists but its certificate/password is missing. Restore the original signing files rather than creating a new identity.')
        fingerprint = run('openssl', 'x509', '-in', certificate, '-noout', '-fingerprint', '-sha1')
        fingerprint = fingerprint.strip().split('=')[-1].replace(':', '')
        return keychain, password_file.read_text().strip(), fingerprint


def sign(app):
    app = Path(app).resolve()
    if not (app / 'Contents/Info.plist').is_file():
        raise RuntimeError('Expected a Mac .app bundle.')
    keychain, password, fingerprint = identity()
    requirement = f'designated => identifier "dev.computerremote.desktop" and certificate leaf = H"{fingerprint}"'
    try:
        run('/usr/bin/security', 'unlock-keychain', '-p', password, keychain)
        run('/usr/bin/codesign', '--force', '--sign', fingerprint, '--keychain', keychain,
            '--requirements', '=' + requirement, app)
        run('/usr/bin/codesign', '--verify', '--deep', '--strict', app)
        run('/usr/bin/codesign', '--verify', '-R', '=' + requirement.removeprefix('designated => '), app)
    finally:
        run('/usr/bin/security', 'lock-keychain', keychain)
    print('Local certificate signature verified. macOS privacy consent remains user-controlled.')
    return requirement


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=Path)
    args = parser.parse_args()
    sign(args.app)
