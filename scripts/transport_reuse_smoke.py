"""Instrumented Android transport checks against an isolated demo server."""
import argparse,ssl,subprocess,sys,tempfile,threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from companion.server import RemoteServer,make_handler,certificate
from companion.core import Pairing
from companion.desktop import Desktop
parser=argparse.ArgumentParser();parser.add_argument('--serial',default='emulator-5554');parser.add_argument('--address',default='10.0.2.2:18766');parser.add_argument('--skip-install-app',action='store_true');args=parser.parse_args()
adb='/tmp/computer-remote-adb/platform-tools/adb'
with tempfile.TemporaryDirectory() as d:
 c,k,_=certificate(Path(d));tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(c,k)
 base=make_handler(Pairing(code='314159'),Desktop(demo=True))
 class Handler(base):
  def setup(self):
   super().setup()
   with self.server.count_lock:
    self.server.count+=1;self.connection_id=self.server.count
  def do_GET(self):
   if self.path=='/health':return self.respond(200,{'connection_id':self.connection_id})
   return super().do_GET()
 server=RemoteServer(('0.0.0.0',18766),Handler,tls);server.count=0;server.count_lock=threading.Lock()
 threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  for apk in ['android/app/build/outputs/apk/debug/app-debug.apk','android/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk']:
   if args.skip_install_app and '/androidTest/' not in apk:continue
   subprocess.run([adb,'-s',args.serial,'install','-r',apk],check=True,stdout=subprocess.DEVNULL)
  r=subprocess.run([adb,'-s',args.serial,'shell','am','instrument','-w','-e','class','dev.computerremote.PerformanceTests','-e','performanceAddress',args.address,'dev.computerremote.test/android.test.InstrumentationTestRunner'],capture_output=True,text=True)
  print(r.stdout);print('TLS connections (includes probes):',server.count)
  if 'FAILURES' in r.stdout or 'OK (2 tests)' not in r.stdout:sys.exit(1)
 finally:server.shutdown();server.server_close()
