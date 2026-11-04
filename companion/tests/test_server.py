"""HTTP integration against the real router and a side-effect-free desktop."""
import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from companion.core import Pairing
from companion.desktop import Desktop
from companion.server import make_handler


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.desktop = Desktop(demo=True)
        self.auth = Pairing(code='314159')
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(self.auth, self.desktop))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.token = ''

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, path, body=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        actual_headers = {'Authorization': f'Bearer {self.token}'}
        actual_headers.update(headers or {})
        connection.request('POST' if body is not None else 'GET', path,
                           json.dumps(body) if body is not None else None, actual_headers)
        response = connection.getresponse()
        data = response.read()
        status = response.status
        connection.close()
        return status, data

    def pair(self):
        status, data = self.request('/pair', {'code': '314159', 'device': 'test'})
        self.assertEqual(status, 200)
        self.token = json.loads(data)['token']

    def test_unpaired_clients_cannot_read_frames_or_send_input(self):
        self.assertEqual(self.request('/frame')[0], 403)
        self.assertEqual(self.request('/command', {'type': 'move', 'dx': 1, 'dy': 1})[0], 403)
        self.assertEqual(self.desktop.events, 0)

    def test_fast_http_heartbeat_never_probes_screen_permissions(self):
        self.pair()
        self.desktop.held.add('left')
        self.desktop.permissions = lambda: (_ for _ in ()).throw(RuntimeError('slow screen probe'))
        status, body = self.request('/command', {'type': 'heartbeat', 'buttons': [], 'status': False})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {})
        self.assertEqual(self.desktop.held, set())

    def test_permission_state_is_reported_on_connect_and_heartbeat(self):
        self.desktop.permissions = lambda: {'input': False, 'screen': True}
        self.pair()
        info = json.loads(self.request('/info')[1])
        self.assertEqual(info['permissions'], {'input': False, 'screen': True})
        beat = json.loads(self.request('/command', {'type': 'heartbeat', 'buttons': []})[1])
        self.assertEqual(beat['permissions'], {'input': False, 'screen': True})

    def test_permission_help_can_be_opened_without_input_permission(self):
        opened = []
        self.desktop.permission_help = lambda feature: opened.append(feature)
        self.desktop.permissions = lambda: {'input': False, 'screen': False}
        self.pair()
        status, _ = self.request('/command', {'type': 'permission_help'})
        self.assertEqual(status, 200)
        self.assertEqual(opened, ['input'])
        status, _ = self.request('/command', {'type': 'permission_help', 'feature': 'screen'})
        self.assertEqual(status, 200)
        self.assertEqual(opened, ['input', 'screen'])
        self.assertEqual(self.request('/command', {'type': 'permission_help', 'feature': 'anything'})[0], 400)

    def test_input_permission_denial_returns_setup_guidance_before_sending_input(self):
        self.desktop.demo = False
        self.desktop.input_allowed = lambda: False
        # No native input controller exists on this test desktop. The permission
        # gate must reject the request before it can reach the operating system.
        self.desktop.permissions = lambda: {'input': False, 'screen': False}
        self.pair()
        status, data = self.request('/command', {'type': 'move', 'dx': 12, 'dy': 0})
        self.assertEqual(status, 503)
        self.assertIn('Help → Grant Access', json.loads(data)['error'])

    def test_unexpected_failures_do_not_leak_internal_details(self):
        def broken(cmd): raise OSError('/Users/private/secret/path')
        self.desktop.command=broken
        self.pair()
        status,data=self.request('/command',{'type':'release'})
        self.assertEqual(status,503)
        self.assertNotIn(b'/Users/private',data)
        self.assertIn('companion',json.loads(data)['error'])

    def test_remembered_resume_and_forget_routes(self):
        status,data=self.request('/pair',{'code':'314159','device':'Test phone','remember':True})
        self.assertEqual(status,200)
        paired=json.loads(data);saved=paired['remember'];self.token=paired['token']
        self.request('/disconnect',{})
        self.auth.open_until=0
        status,data=self.request('/resume',saved);self.assertEqual(status,200)
        self.token=json.loads(data)['token']
        self.assertEqual(self.request('/info')[0],200)
        self.assertEqual(self.request('/trusted/forget',saved)[0],200)
        self.assertEqual(self.request('/info')[0],403)
        self.assertEqual(self.request('/resume',saved)[0],403)

    def test_web_assets_do_not_require_control_access(self):
        status,data=self.request('/web/')
        self.assertEqual(status,200);self.assertIn(b'Computer Remote',data)
        self.assertEqual(self.request('/web/../trusted_devices.json')[0],403)

    def test_app_library_requires_pairing_and_launches_only_discovered_ids(self):
        self.assertEqual(self.request('/apps')[0],403)
        self.pair()
        status,data=self.request('/apps')
        self.assertEqual(status,200)
        apps=json.loads(data)['apps']
        self.assertTrue(any(a['name']=='Calculator' for a in apps))
        self.assertEqual(self.request('/command',{'type':'launch_app','id':apps[0]['id']})[0],200)
        self.assertEqual(self.request('/command',{'type':'launch_app','id':'0'*32})[0],400)

    def test_pair_capture_clipboard_and_disconnect(self):
        self.pair()
        status, data = self.request('/info')
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(data)['demo'])
        status, frame = self.request('/frame?width=800')
        self.assertEqual(status, 200)
        self.assertEqual(frame[:2], b'\xff\xd8')
        import io
        from PIL import Image
        self.assertEqual(Image.open(io.BytesIO(frame)).size, (800, 500))
        self.request('/command', {'type': 'clipboard_set', 'text': 'Hello नमस्ते 👋'})
        status, data = self.request('/command', {'type': 'clipboard_get'})
        self.assertEqual(json.loads(data)['text'], 'Hello नमस्ते 👋')
        self.assertEqual(self.request('/disconnect', {})[0], 200)
        self.assertEqual(self.request('/frame')[0], 403)

    def test_invalid_input_and_browser_requests_rejected(self):
        self.pair()
        before = self.desktop.events
        self.assertEqual(self.request('/command', {'type': 'shell', 'text': 'open something'})[0], 400)
        self.assertEqual(self.desktop.events, before)
        self.assertEqual(self.request('/info', headers={'Origin': 'https://example.com'})[0], 403)
        self.assertEqual(self.request('/frame?display=99')[0], 400)
        self.assertEqual(self.request('/command', {'type': 'text', 'text': 'x' * 40000})[0], 413)

    def test_new_pairing_revokes_previous_controller(self):
        self.pair()
        old = self.token
        self.pair()
        self.assertNotEqual(self.token, old)
        self.assertFalse(self.auth.authorized(old))

    def test_heartbeat_releases_button_when_up_command_was_lost(self):
        self.pair()
        self.request('/command', {'type': 'button', 'button': 'left', 'state': 'down'})
        self.assertIn('left', self.desktop.held)
        self.request('/command', {'type': 'heartbeat', 'buttons': ['left']})
        self.assertIn('left', self.desktop.held)
        self.request('/command', {'type': 'heartbeat', 'buttons': []})
        self.assertFalse(self.desktop.held)


if __name__ == '__main__':
    unittest.main()
