"""Check the static download portal in desktop/mobile Chromium and WebKit."""
import argparse
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser()
parser.add_argument('--url',default='http://127.0.0.1:4318')
args=parser.parse_args()
with sync_playwright() as p:
    for name in ('chromium','webkit'):
        browser=p.chromium.launch(channel='chrome',headless=True) if name=='chromium' else p.webkit.launch(headless=True)
        try:
            for width,height in ((1440,1000),(390,844),(320,740)):
                page=browser.new_page(viewport={'width':width,'height':height})
                try:
                    page.goto(args.url)
                    assert page.title().startswith('Computer Remote')
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(name,width,'overflow')
                    assert page.locator('h1').count()==1
                    assert page.locator('a[download]').count()==4,'Expected Android, Windows and both Mac architectures'
                    page.locator('a.primary[href="#downloads"]').click()
                    page.locator('summary').first.click()
                    page.wait_for_function("document.querySelector('details').open")
                    response=page.request.get(args.url.rstrip('/')+'/downloads/checksums.txt')
                    assert response.status==200 and 'ComputerRemote-Windows-x64' in response.text()
                    print(f'PASS: {name} {width}px downloads, FAQ, checksums and layout',flush=True)
                finally:page.close()
        finally:browser.close()
