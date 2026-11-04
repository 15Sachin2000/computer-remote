"""Real WebSocket frames against the HTTP router; no operating-system input."""
import json
from collections import deque
import socket
import threading
import unittest
from http.server import ThreadingHTTPServer
from wsproto import WSConnection, ConnectionType
from wsproto.events import Request, TextMessage
from companion.core import Pairing
from companion.desktop import Desktop
from companion.server import make_handler

class InputStreamTests(unittest.TestCase):
    def setUp(self):
        self.received=deque()
        self.auth=Pairing(code='314159');self.desktop=Desktop(demo=True)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(self.auth,self.desktop))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.socket=socket.create_connection(self.server.server_address);self.socket.settimeout(2)
        self.wire=WSConnection(ConnectionType.CLIENT)
        self.socket.sendall(self.wire.send(Request(host='localhost',target='/input')))
        self.wire.receive_data(self.socket.recv(8192));list(self.wire.events())
    def tearDown(self):
        self.socket.close();self.server.shutdown();self.server.server_close();self.thread.join()
    def send(self,value):self.socket.sendall(self.wire.send(TextMessage(data=json.dumps(value))))
    def read(self):
        while True:
            if self.received:return self.received.popleft()
            data=self.socket.recv(8192)
            if not data:return None
            self.wire.receive_data(data)
            for event in self.wire.events():
                if isinstance(event,TextMessage):self.received.append(json.loads(event.data))
    def test_authenticated_commands_and_fast_heartbeat(self):
        token=self.auth.pair('314159','test');self.send({'token':token});self.assertTrue(self.read()['ready'])
        self.desktop.permissions=lambda:(_ for _ in ()).throw(AssertionError('Permission probe on input stream'))
        self.send({'id':1,'command':{'type':'heartbeat','buttons':[]}})
        self.assertEqual(self.read(),{'id':1,'result':{}})
        self.send({'id':2,'command':{'type':'move','dx':1,'dy':2}})
        self.assertEqual(self.read()['id'],2);self.assertEqual(self.desktop.events,1)
        self.auth.revoke(token)
        self.send({'id':3,'command':{'type':'move','dx':1,'dy':2}})
        self.assertEqual(self.read()['status'],403);self.assertEqual(self.desktop.events,1)
    def test_invalid_command_does_not_end_ordered_stream(self):
        self.send({'token':self.auth.pair('314159','test')});self.read()
        self.send({'id':1,'command':{'type':'arbitrary'}});self.assertEqual(self.read()['status'],400)
        self.send({'id':2,'command':{'type':'release'}});self.assertEqual(self.read()['id'],2)
    def test_unauthenticated_socket_cannot_send_input(self):
        self.send({'token':'invalid'});self.assertIsNone(self.read());self.assertEqual(self.desktop.events,0)

    def test_pipelined_drag_preserves_command_order(self):
        self.send({'token':self.auth.pair('314159','test')});self.read()
        commands=[{'type':'button','button':'left','state':'down'},
                  {'type':'move','dx':2,'dy':3},
                  {'type':'button','button':'left','state':'up'}, {'type':'release'}]
        for index,command in enumerate(commands):self.send({'id':index,'command':command})
        self.assertEqual([self.read()['id'] for _ in commands],list(range(4)))
        self.assertEqual(self.desktop.held,set())
        self.assertEqual(self.desktop.events,4)

    def test_authenticated_socket_survives_http_idle_timeout(self):
        import time
        self.send({'token':self.auth.pair('314159','test')});self.read()
        time.sleep(5.2)
        self.send({'id':1,'command':{'type':'release'}})
        self.assertEqual(self.read()['id'],1)

    def test_runtime_guidance_is_preserved_and_unexpected_details_are_hidden(self):
        from unittest.mock import patch
        self.send({'token':self.auth.pair('314159','test')});self.read()
        for error,expected in [(RuntimeError('Open Help → Grant Access'), 'Open Help → Grant Access'),
                               (OSError('/private/secret'), 'Command failed. Check the companion window.')]:
            with patch.object(self.desktop,'command',side_effect=error):
                self.send({'id':1,'command':{'type':'move','dx':1,'dy':1}})
                self.assertEqual(self.read()['error'],expected)

    def test_protocol_failure_does_not_write_http_inside_websocket(self):
        self.send({'token':self.auth.pair('314159','test')});self.read()
        # A client frame must be masked. This malformed unmasked frame causes
        # wsproto to close the WebSocket, never send an HTTP 503 response.
        self.socket.sendall(b'\x81\x02{}')
        data=self.socket.recv(8192)
        self.assertNotIn(b'HTTP/',data)
        self.assertEqual(self.desktop.events,0)

    def test_upgrade_preserves_first_frame_buffered_with_headers(self):
        self.socket.close()
        self.socket=socket.create_connection(self.server.server_address);self.socket.settimeout(2)
        self.wire=WSConnection(ConnectionType.CLIENT)
        token=self.auth.pair('314159','test')
        upgrade=self.wire.send(Request(host='localhost',target='/input'))
        # Exercise an eager client that sends its first frame with the headers.
        # Build that first frame independently because the client Sans-I/O
        # implementation correctly waits for acceptance before send().
        payload=json.dumps({'token':token}).encode();mask=b'abcd'
        frame=bytes([0x81,0x80|len(payload)])+mask+bytes(v^mask[i%4] for i,v in enumerate(payload))
        self.socket.sendall(upgrade+frame)
        self.assertTrue(self.read()['ready'])

    def test_protocol_exception_is_contained_after_upgrade(self):
        import io
        from unittest.mock import Mock,patch
        from wsproto.utilities import ProtocolError
        from companion.input_stream import serve_input
        wire=Mock()
        wire.events.return_value=iter([Request(host='localhost',target='/input')])
        wire.receive_data.side_effect=[None,ProtocolError('malformed frame')]
        wire.send.return_value=b'upgrade'
        handler=Mock(headers={},rfile=io.BufferedReader(io.BytesIO(b'bad frame')))
        with patch('companion.input_stream.WSConnection',return_value=wire):
            serve_input(handler,self.auth,self.desktop)
        self.assertTrue(handler.close_connection)
        self.assertEqual(handler.connection.sendall.call_count,1)

    def test_accessibility_denial_keeps_setup_guidance(self):
        self.send({'token':self.auth.pair('314159','test')});self.read()
        self.desktop.demo=False;self.desktop.input_allowed=lambda:False
        self.send({'id':1,'command':{'type':'absolute','display':1,'x':.5,'y':.5}})
        result=self.read()
        self.assertEqual(result['status'],503)
        self.assertIn('Help → Grant Access',result['error'])

    def test_session_activity_ends_when_socket_closes(self):
        import time
        from unittest.mock import MagicMock, patch
        activity = MagicMock()
        with patch('companion.input_stream.input_activity', return_value=activity) as factory:
            factory.assert_not_called()  # Upgrade alone is not an authenticated session.
            self.send({'token': self.auth.pair('314159', 'test')}); self.read()
            factory.assert_called_once_with(enabled=False)  # Demo must not change energy policy.
            activity.__enter__.assert_called_once()
            self.socket.shutdown(socket.SHUT_RDWR); self.socket.close()
            end = time.monotonic() + 1
            while not activity.__exit__.called and time.monotonic() < end:
                time.sleep(.01)
            activity.__exit__.assert_called_once()

    def test_revoked_idle_session_closes_without_another_command(self):
        token = self.auth.pair('314159', 'test')
        self.send({'token': token}); self.read()
        self.auth.revoke(token)
        self.socket.settimeout(3)
        self.assertIsNone(self.read())
