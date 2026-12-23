"""Optional actual Chromium smoke test. Requires installed playwright + Chromium."""
import os,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parent
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
    for w,h in [(1280,920),(390,844)]:
        page=browser.new_page(viewport={'width':w,'height':h},accept_downloads=True)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto((ROOT/'jury.html').as_uri());page.locator('#cases button').last.wait_for()
        assert page.locator('#cases button').count()==8
        page.get_by_role('option',name='Modified evidence',exact=False).click()
        assert 'BLOCKED EVIDENCE' in page.locator('#result').inner_text()
        assert 'NOT_INVOKED' in page.locator('#models').inner_text()
        page.get_by_role('option',name='Current reserve shortfall',exact=False).click()
        assert 'HUMAN REVIEW' in page.locator('#result').inner_text()
        with page.expect_download() as dl:page.locator('#export').click()
        assert dl.value.suggested_filename=='MIDAS-current.json'
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        assert not errors,errors
        page.get_by_role('option',name='Captured Testnet treasury',exact=False).click()
        page.screenshot(path='/tmp/midas-jury-'+str(w)+'.png',full_page=True)
        print(f'PASS {w}x{h}: case switching, evidence blocking, download, no horizontal overflow or page error')
        page.close()
    browser.close()
