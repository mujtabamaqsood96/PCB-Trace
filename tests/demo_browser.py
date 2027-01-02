"""Drive the built demo in a real browser, offline, and save screenshots.

python -m tests.demo_browser [--channel msedge] [--software] [--save]

--software draws the 3D view on the CPU, as on a PC without a GPU.
"""
import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'evidence/inspection/demo'
# The browser's own speed notice about reading back a software-drawn canvas. The page does not cause it.
DRIVER = 'GL Driver Message (OpenGL, Performance'
SOFTWARE = ['--disable-gpu', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']
# The demo damages boards at random, and the model misses a few of them. This test checks the page, so it
# repeats the same damage every time. station.inspection.evaluate measures how often the model is right.
SEED = 1
REPEATABLE = f'''(() => {{ let a = {SEED}; Math.random = () => {{
  a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }}; }})()'''
SIZES = dict(desktop=(1440, 900, False), phone=(390, 844, True))


def check(browser, name, folder):
    w, h, mobile = SIZES[name]
    context = browser.new_context(viewport=dict(width=w, height=h), offline=True, is_mobile=mobile, has_touch=mobile, device_scale_factor=2 if mobile else 1)
    page = context.new_page()
    page.add_init_script(REPEATABLE)
    problems = []
    page.on('console', lambda m: problems.append(m.text) if m.type in ('error', 'warning') and DRIVER not in m.text else None)
    page.on('pageerror', lambda e: problems.append(str(e)))
    page.on('request', lambda r: problems.append(r.url) if r.url.startswith('http') else None)
    page.goto((ROOT/'Break the Cell.html').as_uri())
    page.wait_for_function('demo.idle', timeout=60000)
    soft = page.evaluate('demo.soft')
    page.evaluate('demo.speed = 3')

    def shot(label):
        if folder:
            page.wait_for_timeout(250)
            page.screenshot(path=folder/f'{name}-{label}.png')

    def wait(js, seconds=40):
        page.wait_for_function(js, timeout=1000*seconds)

    def state():
        return page.evaluate('({s:demo.cell.plc.State,a:demo.cell.plc.Alarm,p:demo.cell.plc.Passed,r:demo.cell.plc.Reviewed})')

    def key(k):
        page.locator(f'[data-key={k}]').click()

    def recover():
        key('Reset')
        wait('demo.cell.plc.Denials > 0')
        assert state()['s'] == 5
        key('Ack')
        wait('demo.cell.plc.Acked')
        key('Confirm')
        wait('demo.cell.plc.Checked')
        key('Reset')
        wait('demo.cell.plc.State === 0')
        page.wait_for_timeout(300)
        assert state()['s'] == 0, 'Reset must not start the line'

    # First batch starts by itself. 043 has a part missing.
    wait('demo.cell.plc.Pocket === 3 && demo.cell.plc.State === 3')
    shot('defect')
    wait('demo.cell.plc.State === 6')
    assert state() == dict(s=6, a=0, p=3, r=1)

    # Every damage type runs the model on the changed image.
    page.locator('[data-try=clean]').click()
    wait('demo.idle')
    page.locator('#tabs button').nth(0).click()
    for site, action, kind in (('R1', 'missing', 'missing'), ('U2', 'reversed', 'reversed'), ('C4', 'shifted', 'shifted')):
        page.locator(f'#marks g[aria-label^="{site},"]').click()
        page.locator(f'[data-do={action}]').click()
        wait('demo.idle')
        view = page.evaluate('({code:demo.boards[0].view.code,site:Board.SITES[demo.boards[0].view.site].ref,kind:demo.boards[0].view.kind})')
        assert view == dict(code=2, site=site, kind=kind), view
        page.locator('[data-do=ok]').click()
        wait('demo.idle')
        assert page.evaluate('demo.boards[0].view.code') == 1
    page.locator('#marks g[aria-label^="R1,"]').click()
    assert page.locator('[data-do=reversed]').is_disabled() and page.locator('[data-do=bridge]').is_disabled()
    found = 0
    page.locator('#marks g[aria-label^="U1,"]').click()
    for _ in range(3):  # Bridges vary in size, and the model misses some.
        page.locator('[data-do=bridge]').click()
        wait('demo.idle')
        found += page.evaluate('demo.boards[0].view.code') != 1
    print(name, 'random U1 bridges not passed:', found, 'of 3')
    page.locator('#camera').scroll_into_view_if_needed()
    shot('bridge')
    page.locator('[data-do=ok]').click()

    # Wrong board: escapes under order, stops under label check.
    page.locator('[data-try=escape]').click()
    wait('demo.idle && demo.cell.plc.State === 5')
    assert state()['a'] == 20
    page.locator('#line').scroll_into_view_if_needed()
    shot('swap')
    assert 'defective board shipped' in page.locator('#sumA').inner_text() and 'alarm 20' in page.locator('#sumB').inner_text()
    page.locator('#compare').scroll_into_view_if_needed()
    shot('rules')
    recover()
    assert page.evaluate('demo.order.join()') == '0,1,2,3'

    # The same swap on the live line under the old rule.
    page.evaluate("demo.boards[1].defects.length === 1 || (() => { throw Error('042 lost its defect') })()")
    page.locator('[data-fault=swap]').click()
    page.locator('[data-rule=order]').click()
    key('Start')
    wait('demo.cell.plc.State === 1')
    wait('demo.cell.plc.State === 6')
    assert page.evaluate('demo.escaped()') == [1, 1] and 'defective board escaped' in page.locator('#say').inner_text()
    shot('order')
    page.locator('[data-rule=label]').click()

    # Frozen camera.
    page.locator('[data-try=freeze]').click()
    wait('demo.cell.plc.State === 5')
    assert state()['a'] == 22
    page.locator('#line').scroll_into_view_if_needed()
    shot('freeze')
    key('Start')
    page.wait_for_timeout(200)
    assert state()['s'] == 5
    page.locator('[data-fault=freeze]').click()
    recover()

    # Jam while running, then masked label and dimmed light.
    key('Start')
    wait('demo.cell.plc.State === 1')
    page.locator('[data-fault=jam]').click()
    wait('demo.cell.plc.State === 5')
    assert state()['a'] == 21
    page.locator('[data-fault=jam]').click()
    recover()
    page.locator('#tabs button').nth(1).click()
    page.locator('[data-fault=mask]').click()
    wait('demo.idle')
    assert page.locator('#tabs small').nth(1).inner_text() == 'No label'
    key('Start')
    wait('demo.cell.plc.State === 1')
    wait('demo.cell.plc.State === 6')
    assert state() == dict(s=6, a=0, p=3, r=1)
    page.locator('[data-fault=dim]').click()
    wait('demo.idle')
    print(name, 'dimmed codes', page.evaluate('demo.boards.map(b => b.view.code)'))
    key('Start')
    wait('demo.cell.plc.State === 1')
    wait('demo.cell.plc.State === 6')
    assert state()['p'] == 0 and state()['r'] == 4
    page.locator('#camera').scroll_into_view_if_needed()
    shot('dim')

    page.locator('#check').click()
    assert page.locator('#checked').inner_text().startswith('70 of 70')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not problems, problems
    print(name, 'passed, no page errors or warnings, no network requests,', 'software' if soft else 'GPU', '3D')
    context.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--channel')
    parser.add_argument('--size', choices=SIZES, action='append')
    parser.add_argument('--save', action='store_true')
    parser.add_argument('--software', action='store_true')
    args = parser.parse_args()
    if args.save:
        OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel, args=SOFTWARE if args.software else ['--ignore-gpu-blocklist'])
        for name in args.size or SIZES:
            check(browser, name, OUT if args.save else None)
        browser.close()
