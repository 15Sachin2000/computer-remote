"""Mobile WebKit browser flow against demo desktop; never sends real host input."""
import argparse,json,ssl,sys,tempfile,threading,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright
from companion.core import Pairing
from companion.trust_store import TrustStore
from companion.desktop import Desktop
from companion.server import RemoteServer,certificate,make_handler
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--browser',choices=['webkit','chromium'],default='webkit')
args=parser.parse_args()
class Demo(Desktop):
 def __init__(self):super().__init__(demo=True);self.history=[]
 def command(self,cmd,**kwargs):
  result=super().command(cmd,**kwargs);self.history.append(dict(cmd));return result

def start(context,path,port=0):
 auth=Pairing(code='314159',trust=TrustStore(path));desktop=Demo()
 server=RemoteServer(('127.0.0.1',port),make_handler(auth,desktop),context)
 threading.Thread(target=server.serve_forever,daemon=True).start()
 return auth,desktop,server

def wait(predicate,message):
 end=time.monotonic()+5
 while time.monotonic()<end:
  if predicate():return
  time.sleep(.05)
 raise AssertionError(message)

with tempfile.TemporaryDirectory(prefix='computer-web-smoke-') as directory:
 cert,key,_=certificate(Path(directory));tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key)
 path=Path(directory)/'trust.json';auth,desktop,server=start(tls,path)
 with sync_playwright() as p:
  browser=p.chromium.launch(channel='chrome',headless=True) if args.browser=='chromium' else p.webkit.launch(headless=True)
  context=browser.new_context(ignore_https_errors=True,viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
  page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
  url=f'https://127.0.0.1:{server.server_port}/web/'
  try:
   page.goto(url);page.locator('#code').fill('314159');page.get_by_role('button',name='Pair with computer').click()
   page.locator('#controls').wait_for(state='visible')
   assert page.evaluate('inputReady'), 'Persistent input stream did not authenticate'
   page.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'))")
   page.wait_for_timeout(5500)
   assert page.evaluate('Boolean(token)&&inputReady'), 'Background idle ended the controlling session'
   page.evaluate("delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))")
   page.locator('#pointer-settings').click()
   page.locator('#pointer-speed').fill('2')
   assert page.locator('#pointer-speed-value').inner_text()=='2.0×'
   page.locator('[data-tab="remote"]').click()
   box=page.locator('#pad').bounding_box();x=box['x']+80;y=box['y']+90
   page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+60,y+20,steps=8);page.mouse.up()
   wait(lambda:sum(c.get('dx',0) for c in desktop.history if c['type']=='move')>=119.9,'Pointer speed did not scale movement')
   assert abs(sum(c.get('dx',0) for c in desktop.history if c['type']=='move')-120)<.1
   page.get_by_role('button',name='Enable preview',exact=True).click()
   wait(lambda:(page.locator('#preview').get_attribute('src') or '').startswith('blob:'),'Preview image did not arrive')
   page.wait_for_timeout(150)
   box=page.locator('#preview').bounding_box();x=box['x']+box['width']/2;y=box['y']+box['height']/2
   page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+20,y,steps=4);page.mouse.up()
   wait(lambda:any(c.get('state')=='up' for c in desktop.history),'Preview did not release')
   page.locator('[data-tab="keyboard"]').click();page.locator('#typing').fill('Hello browser')
   wait(lambda:any(c.get('type')=='text_edit' and c.get('text')=='Hello browser' for c in desktop.history),'Live typing failed')
   page.locator('#typing').press('Backspace')
   wait(lambda:any(c.get('type')=='text_edit' and c.get('delete')==1 for c in desktop.history),'Backspace failed')
   page.get_by_role('button',name='New line (Shift+Enter)',exact=True).click()
   wait(lambda:any(c.get('key')=='new_line' for c in desktop.history),'New line did not send Shift+Enter command')
   assert page.locator('#typing').input_value()=='', 'New line must reset the local editing baseline'
   page.locator('[data-tab="media"]').click();page.locator('[data-media="seek_forward"]').click()
   wait(lambda:any(c.get('action')=='seek_forward' for c in desktop.history),'Seek failed')
   page.locator('[data-media="volume_down"]').click()
   wait(lambda:any(c.get('action')=='volume_down' for c in desktop.history),'Volume dispatch failed')
   page.locator('#profile').select_option('generic')
   assert page.locator('[data-media="seek_forward"]').inner_text()=='Seek ↷'
   page.locator('[data-tab="apps"]').click();page.locator('#app-search').fill('calc')
   page.locator('#app-list').get_by_role('button',name='Calculator').click()
   wait(lambda:any(c['type']=='launch_app' for c in desktop.history),'Apps launch failed')
   page.screenshot(path=str(ROOT/'artifacts/web-apps.png'),full_page=True)
   # Safari bfcache-style events must restore the Connect page, never auto resume.
   page.goto("about:blank");page.go_back()
   page.locator('#pairing').wait_for(state='visible');page.locator('#reconnect').wait_for(state='visible')
   wait(lambda:not auth.sessions,'Pagehide did not revoke session')
   page.locator('#reconnect').click();page.locator('#controls').wait_for(state='visible')
   page.locator('#disconnect').click();page.locator('#pairing').wait_for(state='visible')
   state=context.storage_state();port=server.server_port;context.close();server.shutdown();server.server_close()
   # Reconstruct companion auth/store from disk; browser keeps its encrypted-transport credential.
   auth,desktop,server=start(tls,path,port);auth.open_until=0
   context=browser.new_context(ignore_https_errors=True,viewport={'width':390,'height':844},is_mobile=True,has_touch=True,storage_state=state)
   page=context.new_page();page.on('pageerror',lambda error:errors.append(str(error)))
   page.goto(url);page.locator('#reconnect').wait_for(state='visible')
   assert not auth.sessions,'Browser connected automatically'
   assert page.locator('#pointer-speed').input_value()=='2', 'Pointer speed was not remembered'
   page.locator('#reconnect').click();page.locator('#controls').wait_for(state='visible')
   identity=auth.trust.list_devices()[0]['id'];auth.revoke_device(identity);desktop.release()
   page.locator('#pairing').wait_for(state='visible')
   page.locator('#reconnect').click()
   page.locator('#status').filter(has_text='no longer trusted').wait_for()
   assert page.locator('#controls').is_hidden()
   assert not errors,errors
   print(f'PASS: {args.browser} mobile pairing, trackpad, preview drag, live typing/backspace, media and Apps',flush=True)
   print('PASS: browser Back restoration, explicit Connect, companion restart persistence and revocation',flush=True)
  finally:
   context.close();browser.close();server.shutdown();server.server_close()
