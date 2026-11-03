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

    def test_one_owner_thread_creates_uses_and_closes_the_capture_context(self):
        import threading
        from companion.desktop import CaptureWorker
        owners=[];contexts=[]
        class Context:
            def __init__(self): owners.append(threading.current_thread());self.closed=False;contexts.append(self)
            def grab(self,region): owners.append(threading.current_thread());return region
            def close(self): owners.append(threading.current_thread());self.closed=True
        worker=CaptureWorker(factory=Context,idle=.05)
        callers=[]
        def frame(): callers.append(threading.current_thread());return worker.grab({'left':0},1)
        results=[]
        threads=[threading.Thread(target=lambda:results.append(frame())) for _ in range(3)]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(results,[{'left':0}]*3)
        self.assertEqual(len(contexts),1,'HTTP workers must share one context, not create their own')
        self.assertEqual(len(set(owners)),1,'Only the owner thread may touch the context')
        self.assertFalse(set(owners)&set(callers))
        time.sleep(.3)
        self.assertTrue(contexts[0].closed,'Idle capture context must be closed')
        self.assertIsNone(worker.thread)
        worker.grab({'left':1},2)
        self.assertEqual(len(contexts),2,'A later preview starts a fresh context')
        self.assertEqual(len(set(owners)),2)

    def test_capture_errors_reach_the_caller_and_display_changes_rebuild_context(self):
        from companion.desktop import CaptureWorker
        made=[]
        class Context:
            def __init__(self): made.append(self);self.closed=False
            def grab(self,region):
                if region=='bad': raise OSError('capture failed')
                return region
            def close(self): self.closed=True
        worker=CaptureWorker(factory=Context,idle=1)
        worker.grab('ok',1)
        with self.assertRaisesRegex(OSError,'capture failed'): worker.grab('bad',1)
        worker.grab('ok',2)
        self.assertEqual(len(made),2);self.assertTrue(made[0].closed);self.assertFalse(made[1].closed)

    def test_release_never_waits_for_a_slow_screen_capture(self):
        import threading
        from companion.desktop import CaptureWorker
        started=threading.Event();finish=threading.Event()
        class Context:
            def grab(self,region): started.set();finish.wait(2);return Mock(size=(2,2),bgra=bytes(16))
            def close(self): pass
        d=Desktop(demo=True);d.demo=False;d.system='Darwin';d.mouse=Mock();d.mouse.position=(0,0)
        d.capture=CaptureWorker(factory=Context,idle=.05)
        d.display_cache=({'left':0,'top':0,'width':2,'height':2,'id':1,'name':'Display 1'},);d.display_checked=time.monotonic()
        with patch('Quartz.CGPreflightScreenCaptureAccess',return_value=True),patch('HIServices.AXIsProcessTrusted',return_value=True):
            thread=threading.Thread(target=lambda:d.frame(1,2,50));thread.start()
            try:
                self.assertTrue(started.wait(1))
                began=time.monotonic()
                d.command({'type':'release'});d.watchdog();d.command({'type':'move','dx':1,'dy':1})
                self.assertLess(time.monotonic()-began,.1,'Release or pointer input waited for screen capture')
            finally: finish.set();thread.join()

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

    def test_slow_absolute_geometry_lookup_does_not_block_relative_input(self):
        self._assert_slow_lookup_does_not_block_input('absolute')

    def test_slow_media_detection_does_not_block_relative_input(self):
        self._assert_slow_lookup_does_not_block_input('media')

    def _assert_slow_lookup_does_not_block_input(self, kind):
        import threading
        d=Desktop(demo=True);d.demo=False;d.system='Darwin';d.mouse=Mock();d.mouse.position=(0,0)
        d.chord=Mock();d.input_allowed=lambda:True
        entered=threading.Event();finish=threading.Event();moved=threading.Event();errors=[]
        def lookup(*args, **kwargs):
            entered.set();finish.wait(2)
            return {'left':0,'top':0,'width':200,'height':100} if kind=='absolute' else {'app':'YouTube','editable':False}
        def run(command):
            try:d.command(command)
            except Exception as exc:errors.append(exc)
        command={'type':'absolute','x':.5,'y':.5,'display':1} if kind=='absolute' else {'type':'media','action':'play_pause','profile':'auto'}
        target=patch.object(d,'monitor',side_effect=lookup) if kind=='absolute' else patch('companion.desktop.foreground',side_effect=lookup)
        with target:
            slow=threading.Thread(target=lambda:run(command));slow.start()
            self.assertTrue(entered.wait(1))
            def move():run({'type':'move','dx':1,'dy':1});moved.set()
            fast=threading.Thread(target=move);fast.start()
            try:self.assertTrue(moved.wait(.1),'Slow lookup blocked pointer dispatch')
            finally:finish.set();slow.join();fast.join()
        self.assertEqual(errors,[])
