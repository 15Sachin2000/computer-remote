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
