"""Headless frontend tests for the exported artifact only."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json
root=Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True)
    page=browser.new_page(viewport={'width':1280,'height':720},offline=True)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto((root/'PCB Replay.html').as_uri())
    page.wait_for_function("document.querySelector('#clock').innerText.length>0",timeout=4000)
    page.evaluate('document.fonts.ready')
    assert page.locator('#motion use').first.bounding_box()['width']>100
    page.screenshot(path=root/'evidence/replay.png')
    def content(i):return page.locator('#'+i).inner_text()
    assert content('clock')=='3.00 s' and content('gate')=='041' and content('msg')=='042 PASS'
    assert page.locator('#track').bounding_box()['y']+page.locator('#track').bounding_box()['height']<720
    page.keyboard.press('ArrowRight')
    assert content('clock')=='3.05 s' and '450' in content('wait')
    page.keyboard.press('ArrowLeft')
    page.keyboard.press('Space')
    page.wait_for_function("document.querySelector('#pass').innerText=='1'")
    page.keyboard.press('Space')
    assert content('pass')==content('review')=='1' and content('esc')=='0'
    page.keyboard.press('2')
    assert '042' in content('reason')
    page.keyboard.press('1')
    page.locator('#evidence').click()
    assert content('clock')=='3.30 s'
    page.locator('[data-p="A"]').click()
    assert content('esc')=='1'
    page.select_option('#case','good')
    page.locator('[data-p="B"]').click()
    page.keyboard.press('ArrowRight')
    assert 'REVIEW' in content('why')
    page.select_option('#case','false')
    page.locator('[data-p="C"]').click()
    page.locator('#seek').press('End')
    assert content('esc')=='1'
    page.select_option('#family','F1')
    assert '2.4555' in content('pair')
    with page.expect_download() as d:page.click('#save')
    trace=json.loads(d.value.path().read_text())
    assert trace['policy']=='C' and len(trace['events'])>5
    page.locator('#restart').click()
    assert content('clock')<'1.00 s'
    assert not errors,errors
    assert page.evaluate('document.body.scrollWidth<=1280')
    browser.close()
    print('T19 and T29 passed: offline Edge 1280 x 720, incident, step, seek, pause, select, policies, replay, totals and JSON.')

