"""Local real-capture request rate. Never sends host input or stores screen images."""
import sys,time,ssl,tempfile,threading,json,statistics
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,sys.argv[1])
from companion.desktop import Desktop
from companion.server import RemoteServer,certificate,make_handler
from companion.core import Pairing
from playwright.sync_api import sync_playwright
with tempfile.TemporaryDirectory() as folder:
 cert,key,_=certificate(Path(folder));tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key)
 desktop=Desktop();desktop.mouse=Mock();desktop.mouse.position=(100,100)
 server=RemoteServer(('127.0.0.1',0),make_handler(Pairing(code='314159'),desktop),tls)
 threading.Thread(target=server.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(channel='chrome',headless=True)
  context=browser.new_context(ignore_https_errors=True,viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
  page=context.new_page();frames=[]
  page.on('requestfinished',lambda request:frames.append(time.monotonic()) if '/frame?' in request.url else None)
  page.goto(f'https://127.0.0.1:{server.server_port}/web/');page.locator('#code').fill('314159');page.get_by_role('button',name='Pair with computer').click();page.locator('#controls').wait_for(state='visible')
  batches=[]
  for _ in range(5):
   batches.append(page.evaluate("""async()=>{
    const start=performance.now();
    for(let i=0;i<30;i++){enqueue({type:'move',dx:1,dy:1});enqueue({type:'release'});}
    while(sending||queue.length||(typeof inputWaiting!=='undefined'&&inputWaiting.size))await new Promise(r=>setTimeout(r,1));
    return performance.now()-start;
   }"""))
  page.get_by_role('button',name='Enable preview',exact=True).click();page.wait_for_timeout(1000)
  frames.clear();start=time.monotonic();page.wait_for_timeout(5000);elapsed=time.monotonic()-start
  print(json.dumps({'revision':sys.argv[2],'ordered_60_command_batch_median_ms':round(statistics.median(batches),2),'completed_frames':len(frames),'seconds':round(elapsed,3),'completed_request_fps':round(len(frames)/elapsed,2)}),flush=True)
  context.close();browser.close()
 server.shutdown();server.server_close()
