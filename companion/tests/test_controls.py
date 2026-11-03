import threading
import unittest
from unittest.mock import patch
from companion.core import validate_command
from companion.desktop import Desktop


class ControlsTests(unittest.TestCase):
    def test_new_commands_validate_bounds_and_profiles(self):
        for cmd in ({'type':'scroll_pixels','dx':.1,'dy':-2.5},
                    {'type':'media','action':'seek_forward','profile':'youtube'},
                    {'type':'brightness','direction':'up'}, {'type':'key','key':'browser_back'}):
            self.assertEqual(validate_command(cmd), cmd)
        for cmd in ({'type':'scroll_pixels','dx':0,'dy':float('nan')},
                    {'type':'scroll_pixels','dx':2001,'dy':0},
                    {'type':'media','action':'seek_forward','profile':'shell'},
                    {'type':'brightness','direction':'anything'}):
            with self.assertRaises(ValueError): validate_command(cmd)

    def test_fractional_scroll_is_conserved(self):
        from companion.native_controls import PixelScroll
        events=[]; scroll=PixelScroll('Darwin', lambda x,y:events.append((x,y)))
        for _ in range(10): scroll.send(.25, .25)
        self.assertEqual(sum(x for x,y in events),2)
        self.assertEqual(sum(y for x,y in events),2)
        scroll.send(-.5,-.5)
        self.assertAlmostEqual(scroll.remainder[0],0)
        self.assertAlmostEqual(scroll.remainder[1],0)

    def test_media_profiles_and_editable_focus(self):
        from companion.media_control import media_shortcut
        self.assertEqual(media_shortcut('Darwin','seek_forward','auto',{'title':'Movie - YouTube','app':'Safari','editable':False})[0],('l',))
        self.assertEqual(media_shortcut('Windows','seek_backward','auto',{'title':'Netflix','app':'Edge','editable':False})[0],('left',))
        self.assertEqual(media_shortcut('Darwin','seek_forward','vlc',{'editable':False})[0],('cmd','alt','right'))
        with self.assertRaises(RuntimeError): media_shortcut('Darwin','seek_forward','auto',{'title':'Unknown','editable':False})
        with self.assertRaises(RuntimeError): media_shortcut('Darwin','seek_forward','youtube',{'editable':True})
        self.assertIn('player',media_shortcut('Windows','seek_forward','generic',{'editable':False})[1].lower())

    def test_brightness_does_not_hold_pointer_lock(self):
        d=Desktop(demo=True);d.demo=False;d.input_allowed=lambda:True
        entered=threading.Event();finish=threading.Event()
        def brightness(*args):
            entered.set();finish.wait(2);return {'message':'done'}
        with patch('companion.desktop.change_brightness', side_effect=brightness):
            t=threading.Thread(target=lambda:d.command({'type':'brightness','direction':'up'}));t.start()
            try:
                self.assertTrue(entered.wait(1))
                self.assertTrue(d.lock.acquire(timeout=.2),'Brightness blocked pointer lock')
                d.lock.release()
            finally: finish.set();t.join()

    def test_windows_brightness_is_bounded_by_timeout(self):
        import subprocess
        from companion.native_controls import change_brightness
        with patch('companion.native_controls.subprocess.run', side_effect=subprocess.TimeoutExpired('powershell',4)) as call:
            with self.assertRaisesRegex(RuntimeError,'timed out'):
                change_brightness('Windows','up')
            self.assertEqual(call.call_args.kwargs['timeout'],4)

    def test_browser_back_uses_platform_navigation_chord(self):
        for system, expected in [('Darwin',['cmd','[']),('Windows',['alt','left'])]:
            d=Desktop(demo=True);d.demo=False;d.system=system
            d.input_allowed=lambda:True
            pressed=[]
            class Keyboard:
                def press(self,key): pressed.append(key)
                def release(self,key): pass
            d.keyboard=Keyboard();d.Key=type('Key',(),{'cmd':'cmd','alt':'alt','left':'left'})
            d.command({'type':'key','key':'browser_back'})
            self.assertEqual(pressed,expected)
