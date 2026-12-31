"""Compare Python and browser inference on the same recipes: python -m station.inspection.agreement --channel msedge"""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import csv
import json

import numpy as np

from .dataset import DEFECTS
from .render import ROOT, Renderer

OUT = ROOT/'evidence/inspection'
SHARDS = 4


def recipes():
    """240 boards from seeds used nowhere else: 160 in normal light and 80 in hard light, half of them defective."""
    out = []
    for i in range(240):
        hard, bad = i >= 160, i % 2
        out.append(dict(seed=7_000_000+i, serial=41+i//2 % 4, light='hard' if hard else 'normal', mask=False, kind=DEFECTS[i//2 % 4] if bad else ''))
    return out


def python(items):
    from ..reader import read
    from .pipeline import Inspector
    look, out = Inspector(), []
    with Renderer() as r:
        for x in items:
            x = dict(x, defects=[r.defect(x['seed'], x['kind'])] if x['kind'] else [])
            f = r.frame(x['seed'], x['light'], x['serial'], x['defects'], x['mask'])
            h = 2166136261
            for v in f.ravel().tolist():
                h = ((h ^ v)*16777619) & 0xffffffff
            res = look(f)
            p = [] if res.code is None else np.asarray(res.probabilities).tolist()
            out.append((x, dict(code=res.code, site=res.site, kind=res.kind, p=p, hash=h, label=read(np.round(f@np.array([.299, .587, .114])).astype(np.uint8)))))
    return out


def browser(job):
    from playwright.sync_api import sync_playwright
    items, channel = job
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel=channel)
        page = b.new_page()
        page.goto((ROOT/'Break the Cell.html').as_uri()+'#wait')
        page.wait_for_function('demo.idle', timeout=60000)
        out = [page.evaluate('x => demo.inspect(x)', dict(x, check=True)) for x in items]
        version = b.version
        b.close()
    return out, version


def main(channel, save):
    items = recipes()
    parts = [items[i::SHARDS] for i in range(SHARDS)]
    with ProcessPoolExecutor(SHARDS) as pool:
        left = list(pool.map(python, parts))
    with ThreadPoolExecutor(SHARDS) as pool:
        right = list(pool.map(browser, [([x for x, _ in part], channel) for part in left]))
    rows, worst = [], 0.
    for a, (b, version) in zip(left, right):
        for (x, p), q in zip(a, b):
            gap = float(np.abs(np.array(p['p'])-np.array(q['probabilities'])).max()) if p['p'] and q['probabilities'] else 0.
            worst = max(worst, gap)
            rows.append(dict(seed=x['seed'], light=x['light'], truth=x['kind'] or 'good', python_code=p['code'] or '', browser_code=q['code'] or '',
                             same_image=int(p['hash'] == q['hash']), python_label=p['label'], browser_label=q['label'],
                             same_site=int(p['site'] == q['site']), max_probability_gap=f'{gap:.2e}', browser_ms=round(q['ms'], 1)))
    rows.sort(key=lambda r: r['seed'])
    total = dict(boards=len(rows), browser=(channel or 'chromium')+' '+version, same_code=sum(r['python_code'] == r['browser_code'] for r in rows),
                 same_image=sum(r['same_image'] for r in rows), same_label=sum(r['python_label'] == r['browser_label'] for r in rows),
                 same_site=sum(r['same_site'] for r in rows), max_probability_gap=worst, codes={str(c): sum(r['python_code'] == c for r in rows) for c in (1, 2, 3, '')},
                 browser_model_ms_median=float(np.median([r['browser_ms'] for r in rows])))
    print(json.dumps(total, indent=1))
    if save:
        with (OUT/'browser.csv').open('w', newline='') as f:
            w = csv.DictWriter(f, rows[0])
            w.writeheader()
            w.writerows(rows)
        (OUT/'browser.json').write_text(json.dumps(total, indent=1)+'\n', newline='\n')
    if total['same_code'] != len(rows):
        raise SystemExit('Python and browser disagree')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--channel')
    parser.add_argument('--save', action='store_true')
    args = parser.parse_args()
    main(args.channel, args.save)
