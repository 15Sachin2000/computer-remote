"""Validated wire protocol and short-lived pairing, independent of desktop APIs."""
import math
import secrets
import threading
import time
import urllib.parse
from companion.trust_store import TrustStore

KEYS = {'enter', 'new_line', 'backspace', 'tab', 'esc', 'space', 'up', 'down', 'left',
        'right', 'page_up', 'page_down', 'home', 'end', 'delete', 'f5',
        'copy', 'paste', 'cut', 'undo', 'select_all', 'switch_app',
        'show_desktop', 'close_window', 'zoom_in', 'zoom_out', 'browser_back', 'browser_forward'}
MEDIA = {'play_pause', 'next', 'previous', 'volume_up', 'volume_down', 'mute', 'seek_forward', 'seek_backward', 'fullscreen'}


class Pairing:
    def __init__(self, code=None, clock=time.monotonic, trust=None):
        self.code = code or f'{secrets.randbelow(1000000):06d}'
        self.clock = clock
        self.open_until = clock() + 600
        self.failures = 0
        self.locked_until = 0
        self.sessions = {}
        self.session_devices = {}
        self.trust = trust if trust is not None else TrustStore()
        self.lock = threading.RLock()

    def pair(self, code, device):
        with self.lock:
            now = self.clock()
            if now >= self.open_until:
                raise PermissionError('Pairing expired. Restart the companion to pair.')
            if now < self.locked_until:
                raise PermissionError('Too many attempts. Wait one minute.')
            if not isinstance(code, str) or not secrets.compare_digest(code, self.code):
                self.failures += 1
                if self.failures >= 5:
                    self.locked_until = now + 60
                    self.failures = 0
                raise PermissionError('Incorrect pairing code.')
            self.failures = 0
            token = secrets.token_urlsafe(32)
            self.sessions = {token: now + 43200}
            self.session_devices = {}
            return token

    def authorized(self, token):
        with self.lock:
            return bool(token) and self.sessions.get(token, 0) > self.clock()

    def revoke(self, token):
        with self.lock:
            self.sessions.pop(token, None)
            self.session_devices.pop(token, None)

    def remember(self, token, name):
        with self.lock:
            if not self.authorized(token):raise PermissionError('Pair again before remembering this computer.')
            saved=self.trust.create(name)
            self.session_devices[token]=saved['id']
            return saved

    def resume(self, identity, secret):
        with self.lock:
            if self.clock()<self.locked_until:raise PermissionError('Too many attempts. Wait one minute.')
            if not self.trust.authorized(identity,secret):
                self.failures+=1
                if self.failures>=5:self.locked_until=self.clock()+60;self.failures=0
                raise PermissionError('This phone is no longer trusted. Pair with the computer again.')
            self.failures=0
            token=secrets.token_urlsafe(32)
            self.sessions={token:self.clock()+43200};self.session_devices={token:identity}
            return token

    def revoke_device(self, identity):
        with self.lock:
            self.trust.revoke(identity)
            tokens=[token for token,device in self.session_devices.items() if device==identity]
            for token in tokens:self.revoke(token)
            return bool(tokens)

    def forget_device(self, identity, secret):
        with self.lock:
            if not self.trust.authorized(identity,secret):raise PermissionError('Device credential is invalid.')
            return self.revoke_device(identity)


def number(command, key, low, high):
    value = command.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f'Invalid {key}')


def validate_command(command):
    if not isinstance(command, dict):
        raise ValueError('Expected an object')
    kind = command.get('type')
    if kind == 'move':
        number(command, 'dx', -2000, 2000)
        number(command, 'dy', -2000, 2000)
    elif kind == 'absolute':
        number(command, 'x', 0, 1)
        number(command, 'y', 0, 1)
        display = command.get('display', 1)
        if type(display) is not int or not 1 <= display <= 32:
            raise ValueError('Invalid display')
    elif kind == 'button':
        if command.get('button') not in {'left', 'right', 'middle'} or command.get('state') not in {'down', 'up', 'click'}:
            raise ValueError('Invalid mouse button')
    elif kind == 'scroll_pixels':
        number(command, 'dx', -2000, 2000)
        number(command, 'dy', -2000, 2000)
    elif kind == 'brightness':
        if command.get('direction') not in {'up', 'down'}:
            raise ValueError('Unsupported brightness direction')
    elif kind == 'scroll':
        number(command, 'dx', -100, 100)
        number(command, 'dy', -100, 100)
    elif kind in {'text', 'clipboard_set'}:
        if not isinstance(command.get('text'), str) or len(command['text']) > 4096:
            raise ValueError('Text must be at most 4096 characters')
    elif kind == 'text_edit':
        for name in ('left', 'delete', 'right'):
            if type(command.get(name)) is not int or not 0 <= command[name] <= 4096:
                raise ValueError('Invalid live typing edit')
        if not isinstance(command.get('text'), str) or len(command['text']) > 4096:
            raise ValueError('Text must be at most 4096 characters')
    elif kind == 'key':
        if command.get('key') not in KEYS:
            raise ValueError('Unsupported key')
    elif kind == 'media':
        if command.get('action') not in MEDIA:
            raise ValueError('Unsupported media action')
        if command.get('profile', 'auto') not in {'auto', 'youtube', 'netflix', 'vlc', 'generic'}:
            raise ValueError('Unsupported player profile')
    elif kind == 'power':
        if command.get('action') not in {'sleep', 'restart', 'shutdown', 'logoff', 'lock'} or command.get('confirmed') is not True:
            raise ValueError('Power action requires confirmation')
    elif kind == 'launch_app':
        identity=command.get('id')
        if not isinstance(identity,str) or len(identity)!=32 or any(c not in '0123456789abcdef' for c in identity):
            raise ValueError('Invalid app ID')
    elif kind == 'launch':
        if command.get('app') not in {'browser', 'files', 'calculator'}:
            raise ValueError('Unsupported application')
    elif kind == 'heartbeat':
        if 'status' in command and type(command['status']) is not bool:
            raise ValueError('Invalid heartbeat status option')
        buttons = command.get('buttons', [])
        if not isinstance(buttons, list) or len(buttons) > 3 or any(b not in ('left', 'right', 'middle') for b in buttons):
            raise ValueError('Invalid held buttons')
    elif kind == 'permission_help':
        if command.get('feature', 'input') not in {'input', 'screen'}:
            raise ValueError('Unsupported permission feature')
    elif kind not in {'release', 'clipboard_get'}:
        raise ValueError('Unknown command')
    return command


def absolute_position(monitor, x, y):
    return (monitor['left'] + round(x * (monitor['width'] - 1)),
            monitor['top'] + round(y * (monitor['height'] - 1)))


def pairing_uri(host, port, code, fingerprint):
    if not isinstance(code, str) or not code.isdigit() or len(code) != 6:
        raise ValueError('Pairing code must contain six digits')
    if not isinstance(fingerprint, str) or len(fingerprint) != 64 or any(c not in '0123456789abcdefABCDEF' for c in fingerprint):
        raise ValueError('Invalid certificate fingerprint')
    if not isinstance(host, str) or not host or any(c in host for c in '/?#@') or not 1 <= int(port) <= 65535:
        raise ValueError('Invalid address')
    query = urllib.parse.urlencode({'host': f'{host}:{int(port)}', 'code': code, 'fingerprint': fingerprint.upper()})
    return f'computerremote://pair?{query}'
