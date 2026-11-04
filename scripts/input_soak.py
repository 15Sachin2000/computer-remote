"""Exercise mobile browser input without preview, with slow status polling.
No host input. Reports local ACK timings, not physical-phone Wi-Fi latency.
"""
import argparse, json, ssl, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright
from companion.core import Pairing
from companion.desktop import Desktop
from companion.server import RemoteServer,certificate,make_handler
from companion.trust_store import TrustStore
parser=argparse.ArgumentParser()
parser.add_argument('--browser',choices=['chromium','webkit'],default='chromium')
parser.add_argument('--seconds',type=int,default=90)
args=parser.parse_args()
class Demo(Desktop):
    def __init__(self):super().__init__(demo=True);self.moves=0;self.scrolls=0
    def command(self,cmd,**kw):
        if cmd['type']=='move':self.moves+=1
        if cmd['type']=='scroll_pixels':self.scrolls+=1
        return super().command(cmd,**kw)
    def permissions(self):
        time.sleep(.3)  # Deliberately slow platform status; must not queue behind input.
        return {'input':True,'screen':True}
with tempfile.TemporaryDirectory() as directory:
    cert,key,_=certificate(Path(directory));tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key)
    desktop=Demo();auth=Pairing(code='314159',trust=TrustStore(Path(directory)/'trust.json'))
    server=RemoteServer(('127.0.0.1',0),make_handler(auth,desktop),tls)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(channel='chrome',headless=True) if args.browser=='chromium' else p.webkit.launch(headless=True)
            page=browser.new_page(ignore_https_errors=True,viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'https://127.0.0.1:{server.server_port}/web/')
            page.locator('#code').fill('314159');page.get_by_role('button',name='Pair with computer').click()
            page.locator('#controls').wait_for(state='visible')
            assert page.evaluate('inputReady && !previewOn')
            page.evaluate('''window.soak=setInterval(()=>{
                send({type:'move',dx:1,dy:0});send({type:'scroll_pixels',dx:0,dy:1});
            },16)''')
            for elapsed in range(0,args.seconds,15):
                page.wait_for_timeout(min(15,args.seconds-elapsed)*1000)
                assert page.evaluate('Boolean(token)&&inputReady'),'Session ended during soak'
                print(args.browser, min(elapsed+15,args.seconds),'s',page.evaluate('JSON.stringify(inputTiming)'),flush=True)
            page.evaluate('clearInterval(window.soak);flush()');page.wait_for_timeout(500)
            stats=page.evaluate('({...inputTiming,pending:inputWaiting.size})')
            assert stats['pending']==0 and not errors,(stats,errors)
            assert desktop.moves>args.seconds*20 and desktop.scrolls>args.seconds*20
            assert stats['maxAckMs']<1000,stats
            print('PASS',args.browser,json.dumps(stats), 'moves',desktop.moves,'scrolls',desktop.scrolls,flush=True)
            browser.close()
    finally:server.shutdown();server.server_close()
