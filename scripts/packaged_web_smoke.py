"""Verify packaged browser assets/remembered login without mouse/typing input.
Only the temporary browser's own trust is removed at the end.
"""
import argparse,socket,sys
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from playwright.sync_api import sync_playwright
parser=argparse.ArgumentParser();parser.add_argument('--code',required=True);args=parser.parse_args()
cert=Path.home()/'Library/Application Support/ComputerRemote/Computer Remote/cert.pem'
pin=x509.load_pem_x509_certificate(cert.read_bytes()).fingerprint(hashes.SHA256()).hex().upper()
host='computer-'+pin[:12].lower()+'.local'
try:socket.gethostbyname(host)
except OSError:host='127.0.0.1'
with sync_playwright() as p:
 browser=p.webkit.launch(headless=True)
 context=browser.new_context(ignore_https_errors=True,viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
 page=context.new_page()
 try:
  page.goto(f'https://{host}:8765/web/')
  page.locator('#code').fill(args.code);page.get_by_role('button',name='Pair with computer').click()
  page.locator('#controls').wait_for(state='visible')
  page.screenshot(path=str(Path(__file__).resolve().parents[1]/'artifacts/web-packaged.png'),full_page=True)
  page.locator('#disconnect').click();page.locator('#pairing').wait_for(state='visible')
  page.reload();page.locator('#reconnect').wait_for(state='visible')
  assert page.locator('#controls').is_hidden()
  page.locator('#reconnect').click();page.locator('#controls').wait_for(state='visible')
  page.locator('#disconnect').click();page.locator('#pairing').wait_for(state='visible')
  page.once('dialog',lambda dialog:dialog.accept());page.locator('#forget').click()
  page.locator('#remembered').wait_for(state='hidden')
  print('PASS: packaged web assets, mobile WebKit pairing, explicit remembered Connect and Forget')
  print('Address mode:', 'stable .local hostname' if host!='127.0.0.1' else 'direct fallback')
 finally:context.close();browser.close()
