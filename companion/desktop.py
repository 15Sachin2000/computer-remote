"""Desktop integration. Only this module sends operating-system input."""
import io
import platform
import queue
import subprocess
import threading
import time

from PIL import Image, ImageDraw
from companion.core import absolute_position
from companion.app_catalog import AppCatalog
from companion.native_controls import PixelScroll, PointerMover, change_brightness
from companion.media_control import foreground, resolve_profile, media_shortcut


class CaptureWorker:
    """One thread creates, uses and closes the screen-capture context.

    Windows GDI device contexts belong to the thread that made them, and some
    mss releases keep them in thread-local storage, so HTTP workers never touch
    the context directly. The thread exits and frees the context after a short
    idle, so an ended preview session leaves nothing behind. Pointer and release
    paths never wait on it.
    """
    def __init__(self, factory=None, idle=2.0, timeout=10.0):
        self.factory, self.idle, self.timeout = factory, idle, timeout
        self.lock = threading.Lock()
        self.requests = queue.Queue()
        self.thread = None

    def grab(self, region, generation):
        reply = queue.Queue(1)
        with self.lock:
            if self.thread is None:
                self.thread = threading.Thread(target=self.run, name='screen-capture', daemon=True)
                self.thread.start()
            self.requests.put((region, generation, reply))
        try:
            ok, value = reply.get(timeout=self.timeout)
        except queue.Empty:
            raise RuntimeError('Screen capture is not responding. Disable and re-enable preview.') from None
        if ok:
            return value
        raise value

    def run(self):
        context, current = None, None
        try:
            while True:
                try:
                    region, generation, reply = self.requests.get(timeout=self.idle)
                except queue.Empty:
                    with self.lock:
                        if not self.requests.empty():
                            continue
                        self.thread = None  # Any later request starts a fresh owner thread.
                        return
                try:
                    if context is None or current != generation:
                        if context is not None:
                            context.close()
                            context = None
                        context, current = self.make(), generation
                    reply.put((True, context.grab(region)))
                except Exception as exc:
                    reply.put((False, exc))
        finally:
            if context is not None:
                context.close()
            with self.lock:
                if self.thread is threading.current_thread():
                    self.thread = None

    def make(self):
        if self.factory:
            return self.factory()
        import mss
        return mss.mss()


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
        self.capture = CaptureWorker()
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

    def require_input(self):
        if not self.input_allowed():
            raise RuntimeError('Mouse and keyboard need permission. On your Mac, open Computer Remote → Help → Grant Access, then enable Accessibility for this copy of Computer Remote.')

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

    def monitor(self, display, cached=False):
        monitors = self.display_cache if cached and self.display_cache else self.displays()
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
            shot = self.capture.grab({k: monitor[k] for k in ('left', 'top', 'width', 'height')}, self.display_generation)
            image = Image.frombytes('RGB', shot.size, shot.bgra, 'raw', 'BGRX')
        # Fast preview favors lower resize cost; sharp modes retain their filter.
        image.thumbnail((width, width * 2), Image.Resampling.BILINEAR,
                        reducing_gap=1.0 if width <= 800 and quality <= 50 else 2.0)
        output = io.BytesIO()
        image.save(output, format='JPEG', quality=quality)
        return output.getvalue()

    def release(self):
        with self.lock:
            if not self.demo:
                for button in list(self.held):
                    self.mouse.release(getattr(self.Button, button))
            self.held.clear()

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

    def command(self, cmd, fast_heartbeat=False):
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
            return {} if kind == 'heartbeat' and (fast_heartbeat or cmd.get('status') is False) else {'permissions': self.permissions()}
        # Platform brightness can block for seconds; it must not stop pointer,
        # heartbeat or release requests from another connection.
        if cmd['type'] == 'brightness':
            if not self.input_allowed():
                raise RuntimeError('Enable Accessibility before controlling computer brightness.')
            with self.lock:
                self.events += 1
                self.last_command = str(cmd)
            return {'message': 'Demo brightness changed'} if self.demo else change_brightness(self.system, cmd['direction'])
        # Resolve potentially blocking platform metadata before taking the input lock.
        # Permission is checked again under the lock immediately before dispatch.
        monitor = None
        state = None
        if not self.demo and kind in {'absolute', 'media'}:
            self.require_input()
            if kind == 'absolute':
                monitor = self.monitor(cmd.get('display', 1), cached=True)
            elif cmd['action'] in {'seek_forward', 'seek_backward', 'fullscreen', 'play_pause'}:
                state = foreground(self.system)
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
            if kind not in {'clipboard_get', 'clipboard_set'}:
                self.require_input()
            if kind == 'move':
                self.pointer.move(cmd['dx'], cmd['dy'])
            elif kind == 'absolute':
                self.mouse.position = absolute_position(monitor, cmd['x'], cmd['y'])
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
                state = state or {'app': 'System media', 'editable': False}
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
