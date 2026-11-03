"""Regressions for native pointer latency; never posts real desktop input."""
import time
import unittest
from unittest.mock import Mock,patch
from companion.desktop import Desktop

class PointerLatencyTests(unittest.TestCase):
    def test_move_checks_input_without_probing_screen_permission(self):
        d=Desktop(demo=True);d.demo=False;d.system='Darwin';d.mouse=Mock();d.mouse.position=(10,10)
        with patch('HIServices.AXIsProcessTrusted',return_value=True) as ax, patch('Quartz.CGPreflightScreenCaptureAccess',side_effect=AssertionError('Screen probe on pointer path')):
            d.command({'type':'move','dx':1.25,'dy':-.5})
        ax.assert_called_once();self.assertEqual(d.mouse.position,(11.25,9.5))

    def test_permission_revocation_still_blocks_pointer_immediately(self):
        d=Desktop(demo=True);d.demo=False;d.system='Darwin';d.mouse=Mock()
        with patch('HIServices.AXIsProcessTrusted',return_value=False),patch('Quartz.CGPreflightScreenCaptureAccess',return_value=True):
            with self.assertRaisesRegex(RuntimeError,'Accessibility'):d.command({'type':'move','dx':1,'dy':1})
        d.mouse.position=(10,10)
        self.assertEqual(d.mouse.position,(10,10))

    def test_fractional_trackpad_motion_is_conserved_without_rereading_cursor(self):
        from companion.native_controls import PointerMover
        reads=[];writes=[];now=[0.]
        def read(): reads.append(1);return (10,10)
        mover=PointerMover(read,lambda x,y:writes.append((x,y)),clock=lambda:now[0])
        for _ in range(5): mover.move(.4,.4);now[0]+=.016
        self.assertEqual(len(reads),1,'Cursor was re-read while the finger was still moving')
        self.assertAlmostEqual(writes[-1][0],12);self.assertAlmostEqual(writes[-1][1],12)
        now[0]+=1
        mover.move(1,0)
        self.assertEqual(len(reads),2,'Cursor must resync after the finger rests')

    def test_tracked_pointer_stays_inside_known_displays(self):
        from companion.native_controls import PointerMover
        writes=[]
        mover=PointerMover(lambda:(5,5),lambda x,y:writes.append((x,y)),bounds=lambda:(0,0,100,50))
        mover.move(-20,500)
        self.assertEqual(writes[-1],(0,49))

    def test_preview_drag_does_not_enumerate_displays_per_event(self):
        d=Desktop(demo=True);d.demo=False;d.system='Darwin';d.mouse=Mock()
        monitors=[{'left':0,'top':0,'width':200,'height':100},{'left':0,'top':0,'width':200,'height':100}]
        with patch('mss.mss') as factory, patch('HIServices.AXIsProcessTrusted',return_value=True):
            factory.return_value.__enter__.return_value.monitors=monitors
            for i in range(20): d.command({'type':'absolute','x':i/20,'y':.5,'display':1})
        self.assertEqual(factory.call_count,1,'Displays were enumerated on the pointer path')
        self.assertEqual(d.mouse.position,(189,50))
        self.assertEqual(d.bounds(),(0,0,200,100))

    def test_slow_display_refresh_does_not_stall_trackpad_motion(self):
        import threading
        d=Desktop(demo=True);d.demo=False;d.system='Darwin';d.mouse=Mock();d.mouse.position=(0,0)
        monitors=[{'left':0,'top':0,'width':200,'height':100},{'left':0,'top':0,'width':200,'height':100}]
        entered=threading.Event();finish=threading.Event()
        class Slow:
            def __enter__(self): entered.set();finish.wait(2);return self
            def __exit__(self,*args): pass
        Slow.monitors=monitors
        with patch('mss.mss',return_value=Slow()),patch('HIServices.AXIsProcessTrusted',return_value=True):
            thread=threading.Thread(target=lambda:d.displays(refresh=True));thread.start()
            try:
                self.assertTrue(entered.wait(1))
                started=time.monotonic();d.command({'type':'move','dx':3,'dy':4});elapsed=time.monotonic()-started
                self.assertLess(elapsed,.1,'Display enumeration stalled pointer movement')
                self.assertEqual(d.mouse.position,(3,4))
            finally:finish.set();thread.join()
        self.assertEqual(d.bounds(),(0,0,200,100))

    def test_capture_context_is_shared_and_closed_when_session_ends(self):
        d=Desktop(demo=True);d.demo=False;d.system='Darwin';d.mouse=Mock()
        shot=Mock();shot.size=(2,2);shot.bgra=bytes(16)
        with patch('mss.mss') as factory,patch('Quartz.CGPreflightScreenCaptureAccess',return_value=True):
            factory.return_value.__enter__.return_value.monitors=[{'left':0,'top':0,'width':2,'height':2}]*2
            factory.return_value.grab.return_value=shot
            for _ in range(3): d.frame(1,2,50)
            self.assertEqual(factory.call_count,2,'Expected one enumeration plus one shared capture context')
            d.release()
            factory.return_value.close.assert_called_once()
            d.frame(1,2,50)
            self.assertEqual(factory.call_count,3,'Capture context must be rebuilt after release')

    def test_slow_screen_status_does_not_hold_pointer_lock(self):
        import threading
        d=Desktop(demo=True);d.demo=False;d.system='Darwin';d.mouse=Mock()
        entered=threading.Event();finish=threading.Event()
        def screen(): entered.set();finish.wait(2);return True
        with patch('HIServices.AXIsProcessTrusted',return_value=True),patch('Quartz.CGPreflightScreenCaptureAccess',side_effect=screen):
            thread=threading.Thread(target=lambda:d.command({'type':'heartbeat','buttons':[]}));thread.start()
            try:
                self.assertTrue(entered.wait(1))
                acquired=d.lock.acquire(timeout=.1)
                if acquired:d.lock.release()
                self.assertTrue(acquired,'Slow screen status blocked pointer input')
            finally:finish.set();thread.join()
