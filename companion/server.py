"""Run with python -m companion.server. TLS protects commands and screen frames."""
import argparse
import datetime
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import shutil
import socket
import ssl
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
import urllib.parse
import qrcode

from companion.core import Pairing, validate_command, pairing_uri
from companion.desktop import Desktop
from companion.trust_store import TrustStore
from companion.discovery import Publisher


class RemoteServer(ThreadingHTTPServer):
    """Bound worker count; TLS handshakes happen in workers, never accept()."""
    daemon_threads = True

    def __init__(self, address, handler, context=None, diagnostics_path=None):
        self.connection_log = None
        if diagnostics_path:
            self.connection_log = RotatingFileHandler(diagnostics_path, maxBytes=65536, backupCount=1)
            self.connection_log.setFormatter(logging.Formatter('%(asctime)s %(message)s'))
        self.slots = threading.BoundedSemaphore(32)
        super().__init__(address, handler)
        if context:
            self.socket = context.wrap_socket(self.socket, server_side=True, do_handshake_on_connect=False)

    def connection_event(self, event, address, detail=''):
        if self.connection_log:
            # Only transport metadata. Never pass HTTP paths, bodies or headers here.
            record = logging.LogRecord('connection', logging.INFO, '', 0,
                                       '%s peer=%s %s', (event, address[0], detail), None)
            self.connection_log.handle(record)

    def server_close(self):
        super().server_close()
        if self.connection_log:
            self.connection_log.close()

    def process_request(self, request, address):
        self.connection_event('tcp_accepted', address)
        if not self.slots.acquire(blocking=False):
            self.connection_event('capacity_rejected', address)
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def certificate(directory):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    directory.mkdir(parents=True, exist_ok=True)
    cert_path, key_path = directory / 'cert.pem', directory / 'key.pem'
    if not cert_path.exists() or not key_path.exists():
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Computer Remote')])
        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - datetime.timedelta(minutes=5))
                .not_valid_after(now + datetime.timedelta(days=3650))
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                .sign(key, hashes.SHA256()))
        key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                              serialization.NoEncryption()))
        os.chmod(key_path, 0o600)
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
    fingerprint = cert.fingerprint(hashes.SHA256()).hex().upper()
    return cert_path, key_path, fingerprint


def migrate_state(state, legacy):
    """Carry the certificate, key and remembered phones over from a Sofa Remote-era directory once.

    Keeping the certificate keeps the fingerprint every remembered phone has pinned.
    """
    state, legacy = Path(state), Path(legacy)
    if legacy == state or (state / 'cert.pem').exists() or not (legacy / 'cert.pem').exists():
        return False
    state.mkdir(parents=True, exist_ok=True)
    for name in ('cert.pem', 'key.pem', 'trusted_devices.json'):
        if (legacy / name).exists() and not (state / name).exists():
            shutil.copy2(legacy / name, state / name)
    return True


def browser_origin_allowed(origin,host,tls):
    if origin is None:return True  # Native clients use pinned TLS, no Origin.
    if not tls:return False
    parsed=urlparse(origin)
    return parsed.scheme=='https' and parsed.netloc.lower()==host.lower() and not parsed.path and not parsed.query and not parsed.fragment


def make_handler(auth, desktop):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'
        disable_nagle_algorithm = True  # Send small input responses immediately.

        def setup(self):
            super().setup()
            self.connection.settimeout(5)
            if isinstance(self.connection, ssl.SSLSocket):
                try:
                    self.connection.do_handshake()
                except (ssl.SSLError, OSError) as exc:
                    self.server.connection_event('tls_failed', self.client_address,
                                                 getattr(exc, 'reason', None) or type(exc).__name__)
                    raise
                self.server.connection_event('tls_ready', self.client_address, self.connection.version())

        def log_message(self, *args):
            pass  # Never log pairing codes, bearer tokens, or typed text.

        def respond(self, code, data, content_type='application/json'):
            body = json.dumps(data).encode() if content_type == 'application/json' else data
            self.send_response(code)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' blob:; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def token(self):
            return self.headers.get('Authorization', '').removeprefix('Bearer ')

        def request(self):
            try:
                # No browser CORS surface; only native clients are supported.
                if not browser_origin_allowed(self.headers.get('Origin'),self.headers.get('Host',''),isinstance(self.connection,ssl.SSLSocket)):
                    raise PermissionError('Only the companion web page on this computer can make browser requests.')
                parsed = urlparse(self.path)
                path = parsed.path
                if self.command=='GET' and path in {'/web','/web/','/web/app.js','/web/app.css','/web/manifest.json'}:
                    name='index.html' if path in {'/web','/web/'} else path.rsplit('/',1)[1]
                    types={'index.html':'text/html; charset=utf-8','app.js':'text/javascript; charset=utf-8','app.css':'text/css; charset=utf-8','manifest.json':'application/manifest+json'}
                    return self.respond(200,(Path(__file__).parent/'web'/name).read_bytes(),types[name])
                if self.command == 'GET' and path == '/input':
                    from companion.input_stream import serve_input
                    return serve_input(self, auth, desktop)
                if self.command == 'GET' and path == '/health':
                    return self.respond(200, {'name': 'Computer Remote', 'version': 1})
                body = {}
                if self.command == 'POST':
                    size = int(self.headers.get('Content-Length', '0'))
                    if not 0 < size <= 32768:
                        self.close_connection = True
                        return self.respond(413, {'error': 'Request body too large or empty'})
                    body = json.loads(self.rfile.read(size))
                    if not isinstance(body, dict):
                        raise ValueError('Expected JSON object')
                if self.command == 'POST' and path == '/pair':
                    token = auth.pair(body.get('code'), body.get('device', 'Android'))
                    desktop.release()
                    result={'token':token}
                    if body.get('remember') is True:result['remember']=auth.remember(token,body.get('device','Phone'))
                    return self.respond(200, result)
                if self.command=='POST' and path=='/resume':
                    token=auth.resume(body.get('id'),body.get('secret'))
                    desktop.release()
                    return self.respond(200,{'token':token})
                if self.command=='POST' and path=='/trusted/forget':
                    if auth.forget_device(body.get('id'),body.get('secret')):desktop.release()
                    return self.respond(200,{})
                if not auth.authorized(self.token()):
                    raise PermissionError('Pair with the desktop companion first.')
                if self.command == 'GET' and path == '/info':
                    return self.respond(200, {'name': socket.gethostname(), 'platform': desktop.system,
                                              'demo': desktop.demo, 'displays': desktop.displays(refresh=True),
                                              'permissions': desktop.permissions()})
                if self.command == 'GET' and path == '/status':
                    desktop.displays()  # Refresh geometry away from the input stream.
                    return self.respond(200, {'permissions': desktop.permissions()})
                if self.command == 'GET' and path == '/apps':
                    return self.respond(200, {'apps': desktop.list_apps(parse_qs(parsed.query).get('refresh', ['0'])[0]=='1')})
                if self.command == 'GET' and path == '/frame':
                    query = parse_qs(parsed.query)
                    display = int(query.get('display', ['1'])[0])
                    width = min(1920, max(320, int(query.get('width', ['1280'])[0])))
                    quality = min(85, max(30, int(query.get('quality', ['65'])[0])))
                    return self.respond(200, desktop.frame(display, width, quality), 'image/jpeg')
                if self.command == 'POST' and path == '/command':
                    return self.respond(200, desktop.command(validate_command(body)))
                if self.command == 'POST' and path == '/disconnect':
                    desktop.release()
                    auth.revoke(self.token())
                    return self.respond(200, {})
                self.respond(404, {'error': 'Unknown endpoint'})
            except PermissionError as exc:
                self.respond(403, {'error': str(exc)})
            except (ValueError, TypeError, KeyError) as exc:
                self.respond(400, {'error': str(exc)})
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                self.close_connection = True
            except RuntimeError as exc:
                # Deliberate user guidance, such as which Mac permission to grant.
                self.respond(503, {'error': str(exc)[:500]})
            except Exception:
                self.respond(503, {'error': 'The computer could not complete that request. Check the companion window.'})

        do_GET = request
        do_POST = request
    return Handler


def main():
    parser = argparse.ArgumentParser(description='Computer Remote desktop companion')
    parser.add_argument('--host', default='0.0.0.0')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--demo', action='store_true', help='Generated preview; never sends host input')
    parser.add_argument('--state-dir', type=Path, default=Path('.computerremote'))
    args = parser.parse_args()
    if args.state_dir.name == '.computerremote':
        migrate_state(args.state_dir, args.state_dir.with_name('.sofaremote'))
    cert, key, fingerprint = certificate(args.state_dir)
    auth, desktop = Pairing(trust=TrustStore(args.state_dir/'trusted_devices.json')), Desktop(args.demo)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key)
    server = RemoteServer((args.host, args.port), make_handler(auth, desktop), context)
    addresses = set(socket.gethostbyname_ex(socket.gethostname())[2])
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(('192.0.2.1', 9))
            addresses.add(probe.getsockname()[0])
    except OSError:
        pass
    print('\nCOMPUTER REMOTE' + (' — DEMO MODE (no host input)' if args.demo else ' — LIVE DESKTOP'), flush=True)
    for address in sorted(addresses):
        print(f'Address: {address}:{args.port}', flush=True)
    print(f'Pairing code (valid 10 minutes): {auth.code}\nCertificate SHA-256:\n{fingerprint}', flush=True)
    print('Scan a QR code from your phone, or enter the address and code manually.\n', flush=True)
    lan_addresses = sorted(a for a in addresses if not a.startswith(('127.', '169.254.')))
    if not lan_addresses:
        lan_addresses = ['127.0.0.1']
    for address in lan_addresses:
        payload = pairing_uri(address, args.port, auth.code, fingerprint)
        matrix = qrcode.QRCode(box_size=1, border=2)
        matrix.add_data(payload)
        matrix.make(fit=True)
        print(f'Connect using the network {address} — scan this QR from Computer Remote:\n')
        for row in matrix.get_matrix():
            print(''.join('██' if cell else '  ' for cell in row))
        print('', flush=True)
    print('Ctrl+C stops sharing and revokes active sessions. Remembered trust persists until revoked.\n', flush=True)
    discovery=Publisher(fingerprint,args.port,lambda: sorted(addresses))
    stop = threading.Event()
    def watch():
        while not stop.wait(0.5):
            desktop.watchdog()
    threading.Thread(target=watch, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        discovery.close()
        desktop.release()
        server.server_close()


if __name__ == '__main__':
    main()
