import unittest
from companion.core import Pairing, validate_command, absolute_position, pairing_uri


class ProtocolTests(unittest.TestCase):
    def test_pairing_rejects_wrong_code_and_expires_session(self):
        now = [100.0]
        auth = Pairing(code='123456', clock=lambda: now[0])
        with self.assertRaises(PermissionError):
            auth.pair('000000', 'phone')
        token = auth.pair('123456', 'phone')
        self.assertTrue(auth.authorized(token))
        self.assertFalse(auth.authorized('made-up'))
        now[0] += 43201
        self.assertFalse(auth.authorized(token))

    def test_brute_force_locks_pairing_temporarily(self):
        now = [100.0]
        auth = Pairing(code='123456', clock=lambda: now[0])
        for _ in range(5):
            with self.assertRaises(PermissionError):
                auth.pair('bad', 'phone')
        with self.assertRaises(PermissionError):
            auth.pair('123456', 'phone')
        now[0] += 61
        self.assertTrue(auth.authorized(auth.pair('123456', 'phone')))

    def test_pairing_window_closes(self):
        now = [0.0]
        auth = Pairing(code='123456', clock=lambda: now[0])
        now[0] = 601
        with self.assertRaises(PermissionError):
            auth.pair('123456', 'phone')

    def test_invalid_commands_never_reach_desktop(self):
        for command in [{'type': 'shell', 'text': 'whoami'},
                        {'type': 'move', 'dx': float('nan'), 'dy': 0},
                        {'type': 'absolute', 'x': 1.2, 'y': 0},
                        {'type': 'button', 'button': 'left', 'state': 'oops'},
                        {'type': 'key', 'key': 'arbitrary'},
                        {'type': 'power', 'action': 'shutdown'},
                        {'type': 'heartbeat', 'buttons': ['arbitrary']},
                        {'type': 'text', 'text': 'a' * 4097}]:
            with self.subTest(command=command), self.assertRaises(ValueError):
                validate_command(command)

    def test_valid_controls(self):
        for cmd in [{'type': 'move', 'dx': -14, 'dy': 30},
                    {'type': 'button', 'button': 'left', 'state': 'down'},
                    {'type': 'media', 'action': 'play_pause'},
                    {'type': 'power', 'action': 'sleep', 'confirmed': True},
                    {'type': 'absolute', 'x': 0.5, 'y': 0.5, 'display': 1}]:
            self.assertEqual(validate_command(cmd), cmd)

    def test_coordinates_handle_negative_monitor_origin_and_edges(self):
        monitor = {'left': -1920, 'top': 100, 'width': 1920, 'height': 1080}
        self.assertEqual(absolute_position(monitor, 0, 0), (-1920, 100))
        self.assertEqual(absolute_position(monitor, 1, 1), (-1, 1179))

    def test_pairing_qr_encodes_network_address_code_and_certificate_pin(self):
        uri = pairing_uri('192.168.1.12', 8765, '314159', 'a1' * 32)
        self.assertEqual(uri, 'computerremote://pair?host=192.168.1.12%3A8765&code=314159&fingerprint=' + 'A1' * 32)
        for host, port, code, pin in [('bad/host', 8765, '314159', 'a1' * 32),
                                     ('192.168.1.12', 0, '314159', 'a1' * 32),
                                     ('192.168.1.12', 8765, 'bad', 'a1' * 32),
                                     ('192.168.1.12', 8765, '314159', 'bad')]:
            with self.subTest(host=host, port=port, code=code, pin=pin), self.assertRaises(ValueError):
                pairing_uri(host, port, code, pin)


if __name__ == '__main__':
    unittest.main()
