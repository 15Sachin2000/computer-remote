"""Desktop integration. Only this module sends operating-system input."""
import io
import platform
import subprocess
import threading
import time

from PIL import Image, ImageDraw
from companion.core import absolute_position
from companion.app_catalog import AppCatalog
from companion.native_controls import PixelScroll, PointerMover, change_brightness
from companion.media_control import foreground, resolve_profile, media_shortcut


class Desktop:
    def __init__(self, demo=False):
        self.demo = demo
        self.system = platform.system()
        self.lock = threading.RLock()
        self.held = set()
        self.last_input = time.monotonic()
        self.last_command = 'Waiting for your phone'
        self.clipboard = ''
        self.events = 0
        self.permission_help = None
        self.pixel_scroll = PixelScroll(self.system)
        self.pointer = PointerMover(lambda: self.mouse.position, self.place_pointer, self.bounds)
        self.app_catalog = AppCatalog(self.system,demo)
        # Display geometry is enumerated at most every few seconds, never per pointer event.
        # The snapshot is an immutable tuple swapped atomically; readers never take a lock.
        self.display_refresh = threading.Lock()
        self.display_cache = None
        self.display_checked = 0.0
        self.display_generation = 0
        # One capture context shared by the frame workers, closed whenever a session ends.
        self.capture_lock = threading.Lock()
        self.capture_context = None
        self.capture_generation = None
        if not demo:
            if self.system not in {'Darwin', 'Windows'}:
                raise RuntimeError('This companion currently supports macOS and Windows.')
            if self.system == 'Windows':
                import ctypes
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            from pynput import mouse, keyboard
            self.mouse = mouse.Controller()
            self.keyboard = keyboard.Controller()
            self.Button, self.Key = mouse.Button, keyboard.Key

    def input_allowed(self):
        if self.demo or self.system != 'Darwin':
            return True
        import HIServices
        return bool(HIServices.AXIsProcessTrusted())

    def screen_allowed(self):
        if self.demo or self.system != 'Darwin':
            return True
        import Quartz
        return bool(Quartz.CGPreflightScreenCaptureAccess())

    def permissions(self):
        return {'input': self.input_allowed(), 'screen': self.screen_allowed()}

    def displays(self, refresh=False):
        if self.demo:
            return [{'id': 1, 'left': 0, 'top': 0, 'width': 1440, 'height': 900, 'name': 'Demo display'}]
        if refresh or self.display_cache is None or time.monotonic() - self.display_checked > 5:
            # Enumeration can take a whole display frame; only one thread does it and
            # pointer movement keeps reading the previous snapshot meanwhile.
            with self.display_refresh:
                if refresh or self.display_cache is None or time.monotonic() - self.display_checked > 5:
                    import mss
                    with mss.mss() as capture:
                        monitors = tuple(dict(m, id=i, name=f'Display {i}') for i, m in enumerate(capture.monitors[1:], 1))
                    if monitors != self.display_cache:
                        self.display_generation += 1
                    self.display_cache, self.display_checked = monitors, time.monotonic()
        return [dict(m) for m in self.display_cache]

    def monitor(self, display):
        monitors = self.displays()
        if not 1 <= display <= len(monitors):
            raise ValueError('Display is no longer available')
        return monitors[display - 1]

    def bounds(self):
        # Only the cached snapshot: the pointer path never enumerates or waits for displays.
        monitors = self.display_cache
        if not monitors:
            return None
        return (min(m['left'] for m in monitors), min(m['top'] for m in monitors),
                max(m['left'] + m['width'] for m in monitors), max(m['top'] + m['height'] for m in monitors))

    def place_pointer(self, x, y):
        self.mouse.position = (x, y)

    def grab(self, region):
        # Rebuilt when displays change; never left behind by an exiting worker thread.
        import mss
        with self.capture_lock:
            if self.capture_context is None or self.capture_generation != self.display_generation:
                if self.capture_context is not None:
                    self.capture_context.close()
                self.capture_context, self.capture_generation = mss.mss(), self.display_generation
            return self.capture_context.grab(region)

    def close_capture(self):
        with self.capture_lock:
            context, self.capture_context = self.capture_context, None
        if context is not None:
            context.close()

    def frame(self, display=1, width=1280, quality=65):
        monitor = self.monitor(display)
        if self.demo:
            image = Image.new('RGB', (1440, 900), '#111c2c')
            draw = ImageDraw.Draw(image)
            draw.rounded_rectangle((75, 100, 1365, 800), 32, fill='#21324a')
            draw.text((130, 155), 'COMPUTER REMOTE  /  DEMO DISPLAY', fill='#70eed0', font_size=40)
            draw.text((130, 255), 'Pairing and touch test surface', fill='white', font_size=44)
            draw.text((130, 355), 'This is a generated test image, not your desktop.', fill='#b0c4dd', font_size=26)
            draw.text((130, 470), f'Commands received: {self.events}', fill='white', font_size=32)
            draw.text((130, 540), self.last_command[:65], fill='#70eed0', font_size=28)
            draw.text((130, 680), time.strftime('%H:%M:%S'), fill='#b0c4dd', font_size=32)
        else:
            if not self.screen_allowed():
                raise RuntimeError('Screen preview needs permission. On your Mac, open Computer Remote → Help → Grant Access, then enable Screen Recording and reopen the app.')
            shot = self.grab({k: monitor[k] for k in ('left', 'top', 'width', 'height')})
            image = Image.frombytes('RGB', shot.size, shot.bgra, 'raw', 'BGRX')
        image.thumbnail((width, width * 2), Image.Resampling.BILINEAR)
        output = io.BytesIO()
        image.save(output, format='JPEG', quality=quality)
        return output.getvalue()

    def release(self):
        with self.lock:
            if not self.demo:
                for button in list(self.held):
                    self.mouse.release(getattr(self.Button, button))
            self.held.clear()
        self.close_capture()

    def watchdog(self):
        with self.lock:
            if self.held and time.monotonic() - self.last_input > 3:
                self.release()

    def chord(self, *keys):
        pressed = []
        try:
            for key in keys:
                value = getattr(self.Key, key, key)
                self.keyboard.press(value)
                pressed.append(value)
        finally:
            for key in reversed(pressed):
                self.keyboard.release(key)

    def list_apps(self, refresh=False):
        return self.app_catalog.list_apps(refresh)

    def command(self, cmd):
        if cmd['type']=='launch_app':
            if not self.input_allowed():
                raise RuntimeError('Enable Accessibility before launching apps remotely.')
            result=self.app_catalog.launch(cmd['id'])
            with self.lock:
                self.events+=1;self.last_command=str(cmd)
            return result
        kind = cmd['type']
        if kind in {'heartbeat', 'permission_help'}:
            with self.lock:
                self.last_input = time.monotonic()
                if kind == 'heartbeat':
                    if not self.held.issubset(set(cmd.get('buttons', []))):
                        self.release()
                elif self.permission_help:
                    self.permission_help(cmd.get('feature', 'input'))
            # Screen preflight can take an entire display frame. Status polling
            # must never hold the lock used to dispatch native pointer events.
            return {'permissions': self.permissions()}
        # Platform brightness can block for seconds; it must not stop pointer,
        # heartbeat or release requests from another connection.
        if cmd['type'] == 'brightness':
            if not self.input_allowed():
                raise RuntimeError('Enable Accessibility before controlling computer brightness.')
            with self.lock:
                self.events += 1
                self.last_command = str(cmd)
            return {'message': 'Demo brightness changed'} if self.demo else change_brightness(self.system, cmd['direction'])
        with self.lock:
            self.last_input = time.monotonic()
            kind = cmd['type']
            self.events += 1
            self.last_command = str({k: v for k, v in cmd.items() if k != 'text'})
            if kind == 'release':
                self.release()
                return {}
            if self.demo:
                if kind == 'button':
                    if cmd['state'] == 'down':
                        self.held.add(cmd['button'])
                    elif cmd['state'] == 'up':
                        self.held.discard(cmd['button'])
                if kind == 'clipboard_set':
                    self.clipboard = cmd['text']
                return {'text': self.clipboard} if kind == 'clipboard_get' else {}
            if kind not in {'clipboard_get', 'clipboard_set'} and not self.input_allowed():
                raise RuntimeError('Mouse and keyboard need permission. On your Mac, open Computer Remote → Help → Grant Access, then enable Accessibility for this copy of Computer Remote.')
            if kind == 'move':
                self.pointer.move(cmd['dx'], cmd['dy'])
            elif kind == 'absolute':
                self.mouse.position = absolute_position(self.monitor(cmd.get('display', 1)), cmd['x'], cmd['y'])
                self.pointer.reset()
            elif kind == 'button':
                button = getattr(self.Button, cmd['button'])
                if cmd['state'] == 'down':
                    self.mouse.press(button)
                    self.held.add(cmd['button'])
                elif cmd['state'] == 'up':
                    self.mouse.release(button)
                    self.held.discard(cmd['button'])
                else:
                    self.mouse.click(button)
            elif kind == 'scroll_pixels':
                self.pixel_scroll.send(cmd['dx'], cmd['dy'])
            elif kind == 'scroll':
                self.mouse.scroll(round(cmd['dx']), round(cmd['dy']))
            elif kind == 'text_edit':
                for _ in range(cmd['left']):
                    self.chord('left')
                for _ in range(cmd['delete']):
                    self.chord('backspace')
                # A phone newline is an actual Enter key on the computer.
                lines = cmd['text'].split('\n')
                for index, line in enumerate(lines):
                    if index:
                        self.chord('enter')
                    if line:
                        self.keyboard.type(line)
                for _ in range(cmd['right']):
                    self.chord('right')
            elif kind == 'text':
                self.keyboard.type(cmd['text'])
            elif kind.startswith('clipboard_'):
                import pyperclip
                if kind == 'clipboard_get':
                    return {'text': pyperclip.paste()[:4096]}
                pyperclip.copy(cmd['text'])
            elif kind == 'key':
                mod = 'cmd' if self.system == 'Darwin' else 'ctrl'
                shortcuts = {'new_line': ('shift', 'enter'), 'copy': (mod, 'c'), 'paste': (mod, 'v'), 'cut': (mod, 'x'),
                             'undo': (mod, 'z'), 'select_all': (mod, 'a'),
                             'switch_app': ('cmd' if self.system == 'Darwin' else 'alt', 'tab'),
                             'show_desktop': ('cmd', 'f3') if self.system == 'Darwin' else ('cmd', 'd'),
                             'close_window': ('cmd', 'w') if self.system == 'Darwin' else ('alt', 'f4'),
                             'browser_back': ('cmd', '[') if self.system == 'Darwin' else ('alt', 'left'),
                             'browser_forward': ('cmd', ']') if self.system == 'Darwin' else ('alt', 'right'),
                             'zoom_in': (mod, '+'), 'zoom_out': (mod, '-')}
                self.chord(*shortcuts.get(cmd['key'], (cmd['key'],)))
            elif kind == 'media':
                action = cmd['action']
                state = foreground(self.system) if action in {'seek_forward', 'seek_backward', 'fullscreen', 'play_pause'} else {'app': 'System media', 'editable': False}
                profile = cmd.get('profile', 'auto')
                if action in {'seek_forward', 'seek_backward', 'fullscreen'} or (action == 'play_pause' and (profile != 'auto' or resolve_profile(state) != 'generic') and not state.get('editable')):
                    keys, message = media_shortcut(self.system, action, profile, state)
                    self.chord(*keys)
                    return {'message': message, 'player': state['app']}
                names = {'play_pause': 'media_play_pause', 'next': 'media_next', 'previous': 'media_previous',
                         'volume_up': 'media_volume_up', 'volume_down': 'media_volume_down', 'mute': 'media_volume_mute'}
                key = getattr(self.Key, names[action], None)
                if key is None:
                    raise RuntimeError('This media key is not supported by the operating system.')
                self.keyboard.press(key)
                self.keyboard.release(key)
            elif kind == 'launch':
                commands = ({'browser': ['open', '-a', 'Safari'], 'files': ['open', '-a', 'Finder'],
                             'calculator': ['open', '-a', 'Calculator']} if self.system == 'Darwin' else
                            {'browser': ['explorer.exe', 'https://www.google.com'], 'files': ['explorer.exe'],
                             'calculator': ['calc.exe']})
                subprocess.Popen(commands[cmd['app']])
            elif kind == 'power':
                action = cmd['action']
                if self.system == 'Darwin':
                    scripts = {'sleep': 'tell application "System Events" to sleep',
                               'restart': 'tell application "System Events" to restart',
                               'shutdown': 'tell application "System Events" to shut down',
                               'logoff': 'tell application "System Events" to log out'}
                    if action == 'lock':
                        self.chord('ctrl', 'cmd', 'q')
                    else:
                        subprocess.run(['osascript', '-e', scripts[action]], check=True, timeout=15)
                else:
                    import ctypes
                    if action == 'lock':
                        ctypes.windll.user32.LockWorkStation()
                    elif action == 'sleep':
                        ctypes.windll.powrprof.SetSuspendState(False, False, False)
                    else:
                        args = {'restart': ['/r', '/t', '10'], 'shutdown': ['/s', '/t', '10'], 'logoff': ['/l']}
                        subprocess.Popen(['shutdown.exe', *args[action]])
            return {}
