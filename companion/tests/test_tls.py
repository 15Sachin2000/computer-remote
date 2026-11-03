import http.client
import socket
import ssl
import tempfile
import threading
import unittest
from pathlib import Path
from companion.core import Pairing
from companion.desktop import Desktop
from companion.server import RemoteServer, certificate, make_handler


class TlsTests(unittest.TestCase):
    def test_input_connection_disables_nagle_buffering(self):
        base = make_handler(Pairing(), Desktop(demo=True))
        observed = []
        class Handler(base):
            def setup(self):
                super().setup()
                observed.append(self.connection.getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY))
        server = RemoteServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            client = http.client.HTTPConnection(*server.server_address, timeout=2)
            client.request('GET', '/health'); client.getresponse().read(); client.close()
            self.assertEqual(len(observed), 1)
            self.assertNotEqual(observed[0], 0, 'Interactive responses must not wait for Nagle/delayed ACK')
        finally:
            server.shutdown(); server.server_close(); thread.join()

    def test_stalled_handshake_does_not_block_another_client(self):
        with tempfile.TemporaryDirectory() as directory:
            cert, key, _ = certificate(Path(directory))
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(cert, key)
            server = RemoteServer(('127.0.0.1', 0), make_handler(Pairing(), Desktop(demo=True)), context)
            # Expected error when closing the deliberately unfinished handshake.
            server.handle_error = lambda *args: None
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            stalled = socket.create_connection(server.server_address)
            try:
                trusted = ssl.create_default_context(cafile=str(cert))
                trusted.check_hostname = False  # Test fixture's fixed self-signed name.
                connection = http.client.HTTPSConnection('127.0.0.1', server.server_port, context=trusted, timeout=2)
                connection.request('GET', '/health')
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                self.assertIn(b'Computer Remote', response.read())
                connection.close()
            finally:
                stalled.close(); server.shutdown(); server.server_close(); thread.join()
