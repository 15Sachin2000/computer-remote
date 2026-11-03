"""Native fine scroll, smooth pointer motion and explicit computer-display brightness, no new grants."""
import math
import subprocess
import time


class PointerMover:
    """Integrate phone motion into one tracked position.

    Reading the cursor back after every posted event races the operating system
    (posted moves land asynchronously) and truncates fractional deltas, which shows
    up as stutter at slow trackpad speeds. The tracked position is re-read from the
    OS only after the finger has rested, so physical mouse use still wins.
    """
    def __init__(self, read, write, bounds=None, clock=time.monotonic, resync_after=0.25):
        self.read, self.write, self.bounds, self.clock = read, write, bounds, clock
        self.resync_after = resync_after
        self.position = None
        self.last = 0.0

    def move(self, dx, dy):
        now = self.clock()
        if self.position is None or now - self.last > self.resync_after:
            x, y = self.read()
            self.position = (float(x), float(y))
        x, y = self.position[0] + dx, self.position[1] + dy
        limits = self.bounds() if self.bounds else None
        if limits:
            left, top, right, bottom = limits
            x, y = min(max(x, left), right - 1), min(max(y, top), bottom - 1)
        self.position, self.last = (x, y), now
        self.write(x, y)

    def reset(self):
        self.position = None


class PixelScroll:
    def __init__(self, system, emit=None):
        self.system = system
        self.remainder = [0.0, 0.0]
        self.emit = emit or self._emit

    def send(self, dx, dy):
        # Windows wheel delta 120 maps to a conventional ~40 pixel step.
        scale = 3 if self.system == 'Windows' else 1
        values = []
        for axis, delta in enumerate((dx, dy)):
            self.remainder[axis] += delta * scale
            whole = math.trunc(self.remainder[axis])
            self.remainder[axis] -= whole
            values.append(whole)
        if any(values):
            self.emit(*values)

    def _emit(self, dx, dy):
        if self.system == 'Darwin':
            import Quartz
            event = Quartz.CGEventCreateScrollWheelEvent(None, Quartz.kCGScrollEventUnitPixel, 2, dy, dx)
            Quartz.CGEventSetIntegerValueField(event, Quartz.kCGScrollWheelEventIsContinuous, 1)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
        else:
            import ctypes
            if dy:
                ctypes.windll.user32.mouse_event(0x0800, 0, 0, ctypes.c_uint32(dy).value, 0)
            if dx:
                ctypes.windll.user32.mouse_event(0x1000, 0, 0, ctypes.c_uint32(dx).value, 0)


def change_brightness(system, direction):
    if system == 'Darwin':
        import Quartz
        from AppKit import NSEvent
        error, displays, count = Quartz.CGGetActiveDisplayList(32, None, None)
        if error or not any(Quartz.CGDisplayIsBuiltin(d) for d in displays[:count]):
            raise RuntimeError('No supported built-in display. Use your monitor or TV brightness controls.')
        code = 2 if direction == 'up' else 3  # NX_KEYTYPE_BRIGHTNESS_UP/DOWN
        for state in (0xA, 0xB):
            event = NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
                14, (0, 0), 0, 0, 0, None, 8, (code << 16) | (state << 8), -1)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event.CGEvent())
        return {'message': 'Computer brightness key sent. HDMI TV brightness uses its own controls.'}
    # CIM supports laptop/internal panels, not arbitrary HDMI TVs. Values are fixed
    # and validated; no arbitrary shell command is accepted from the phone.
    delta = 10 if direction == 'up' else -10
    script = ("$ErrorActionPreference='Stop';"
              "$b=Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness | Where-Object Active | Select-Object -First 1;"
              "if(!$b){throw 'No supported built-in display'};"
              f"$v=[byte][Math]::Min(100,[Math]::Max(5,[int]$b.CurrentBrightness+({delta})));"
              "$m=Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightnessMethods | Where-Object {$_.InstanceName -eq $b.InstanceName};"
              "$r=Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{Timeout=[uint32]0;Brightness=$v};"
              "if($r.ReturnValue -ne 0){throw 'Display rejected brightness'};Write-Output $v")
    try:
        result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script],
                                capture_output=True, text=True, timeout=4)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError('Brightness request timed out. Use the computer or TV controls.') from exc
    if result.returncode:
        raise RuntimeError('This display does not support brightness control. Use its own buttons or TV remote.')
    return {'message': f'Computer brightness: {result.stdout.strip()}%'}
