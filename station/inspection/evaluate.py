"""Score the frozen inspector on the held-out boards.

  python -m station.inspection.evaluate            re-render both sets, score them, compare with evidence
  python -m station.inspection.evaluate --freeze   record hashes before the test set is opened
  python -m station.inspection.evaluate --save     write evidence/inspection (refuses to overwrite)
"""
from collections import Counter
from hashlib import sha256
import argparse
import csv
import json
import os
import platform
import time

import numpy as np

from . import dataset
from .baseline import Differencer
from .dataset import DEFECTS, SPLITS, build, pool, recipe
from .pipeline import FAIL, MODEL, PASS, UNCERTAIN, Inspector, decide, pair
from .render import ROOT, SOURCE, Renderer

OUT = ROOT/'evidence/inspection'
FROZEN = [SOURCE, *(MODEL/n for n in ('defects.onnx', 'thresholds.json', 'baseline.json', 'golden.png', 'layout.json')),
          *(ROOT/'station/inspection'/n for n in ('pipeline.py', 'baseline.py', 'dataset.py'))]
SETS = ('test', 'hard')
FIELDS = 'set index seed truth truth_site usable read serial cnn_code cnn_score cnn_site cnn_kind diff_code diff_score'.split()
_cnn = _diff = None


def digest():
    return {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in FROZEN}


def _score(job):
    global _cnn, _diff
    from station.reader import read
    if _cnn is None:
        _cnn = Inspector()
        _diff = Differencer(_cnn.golden)
    split, indices = job
    rows = []
    for i in indices:
        item = recipe(split, i)
        frame, defects = build(dataset._render, item)
        truth = defects[0] if defects else dict(type='good', site=-1)
        row = dict(set=split, index=i, seed=item['seed'], truth=truth['type'], truth_site=truth['site'], serial=item['serial'],
                   read=read(np.round(frame@np.array([.299, .587, .114])).astype(np.uint8)))
        c = _cnn.crops(frame)
        if c is None:
            row.update(usable=0, cnn_code=0, cnn_score='', cnn_site=-1, cnn_kind='', diff_code=0, diff_score='')
        else:
            a = decide(_cnn.net.run(None, {'pair': pair(c, _cnn.golden)})[0], _cnn.thresholds)
            code, score = _diff(c)
            row.update(usable=1, cnn_code=a.code, cnn_score=f'{a.score:.6f}', cnn_site=a.site, cnn_kind=a.kind, diff_code=code, diff_score=f'{score:.4f}')
        rows.append({k: row[k] for k in FIELDS})
    return rows


def summarise(rows):
    out = {}
    for split in SETS:
        group = [r for r in rows if r['set'] == split]
        block = {}
        for method in ('cnn', 'diff'):
            code = lambda r: int(r[method+'_code'])
            good, bad = [r for r in group if r['truth'] == 'good'], [r for r in group if r['truth'] != 'good']
            kinds = {}
            for k in DEFECTS:
                c = Counter(code(r) for r in bad if r['truth'] == k)
                kinds[k] = dict(boards=sum(c.values()), failed=c[FAIL], review=c[UNCERTAIN]+c[0], passed=c[PASS])
            g = Counter(code(r) for r in good)
            block[method] = dict(good=dict(boards=len(good), passed=g[PASS], review=g[UNCERTAIN]+g[0], rejected=g[FAIL]), defects=kinds,
                                 defective=dict(boards=len(bad), failed=sum(v['failed'] for v in kinds.values()),
                                                review=sum(v['review'] for v in kinds.values()), passed=sum(v['passed'] for v in kinds.values())))
        hits = [r for r in group if r['truth'] != 'good' and int(r['cnn_code']) == FAIL]
        block['cnn_right_site'] = sum(int(r['cnn_site']) == int(r['truth_site']) for r in hits)
        block['cnn_right_type'] = sum(r['cnn_kind'] == r['truth'] for r in hits)
        block['cnn_failed_defects'] = len(hits)
        block['unusable_images'] = sum(int(r['usable']) == 0 for r in group)
        block['label'] = dict(boards=len(group), correct=sum(int(r['read']) == int(r['serial']) for r in group),
                              no_read=sum(int(r['read']) == 0 for r in group), wrong=sum(int(r['read']) not in (0, int(r['serial'])) for r in group))
        out[split] = block
    return out


def timing(count=60):
    """Sequential, one CPU thread, image already in memory. Rendering and label reading are excluded."""
    cnn = Inspector()
    diff = Differencer(cnn.golden)
    with Renderer() as r:
        frames = [r.frame(5_100_000+i) for i in range(count)]
    a, b, c = [], [], []
    for f in frames:
        t0 = time.perf_counter(); crop = cnn.crops(f)
        t1 = time.perf_counter(); decide(cnn.net.run(None, {'pair': pair(crop, cnn.golden)})[0], cnn.thresholds)
        t2 = time.perf_counter(); diff(crop)
        t3 = time.perf_counter()
        a.append(t1-t0); b.append(t2-t1); c.append(t3-t2)
    ms = lambda v: dict(median=round(1e3*float(np.median(v)), 2), p95=round(1e3*float(np.percentile(v, 95)), 2))
    return dict(boards=count, cpu=platform.processor(), threads=1, register_and_crop_ms=ms(a), cnn_ms=ms(b), differencing_ms=ms(c),
                cnn_total_ms=ms(np.add(a, b)), differencing_total_ms=ms(np.add(a, c)))


def table(s, name, title):
    pct = lambda n, d: f'{n:,} / {d:,} ({100*n/d:.1f}%)'
    a, b = s[name]['cnn'], s[name]['diff']
    line = [f'### {title}', '', '| Measure | CNN | Image differencing |', '|---|---:|---:|']
    for k in DEFECTS:
        line.append(f'| {k.capitalize()}: failed | '+' | '.join(pct(m['defects'][k]['failed'], m['defects'][k]['boards']) for m in (a, b))+' |')
        line.append(f'| {k.capitalize()}: failed or sent to review | '+' | '.join(pct(m['defects'][k]['failed']+m['defects'][k]['review'], m['defects'][k]['boards']) for m in (a, b))+' |')
    line.append('| **Defective boards passed** | '+' | '.join('**'+pct(m['defective']['passed'], m['defective']['boards'])+'**' for m in (a, b))+' |')
    line.append('| Good boards rejected (code 2) | '+' | '.join(pct(m['good']['rejected'], m['good']['boards']) for m in (a, b))+' |')
    line.append('| Good boards sent to review (code 3 or no image) | '+' | '.join(pct(m['good']['review'], m['good']['boards']) for m in (a, b))+' |')
    line.append('| All boards sent to review | '+' | '.join(pct(m['good']['review']+m['defective']['review'], m['good']['boards']+m['defective']['boards']) for m in (a, b))+' |')
    return '\n'.join(line)+'\n'


def report(s, t):
    return ('# Inspection results\n\nSimulated boards and a simulated camera. Generated by `python -m station.inspection.evaluate --save`.\n\n'
            +table(s, 'test', 'Test set, normal lighting')+'\n'+table(s, 'hard', 'Hard lighting, never used in training or tuning')
            +f"\nInference on one CPU thread, median per board: CNN {t['cnn_total_ms']['median']} ms, differencing {t['differencing_total_ms']['median']} ms. Both include registration and cropping ({t['register_and_crop_ms']['median']} ms).\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--freeze', action='store_true')
    parser.add_argument('--save', action='store_true')
    args = parser.parse_args()
    if args.freeze:
        with (OUT/'frozen.json').open('x', newline='\n') as f:
            json.dump(dict(note='Recorded before the test and hard sets were scored', sha256=digest()), f, indent=1)
        return print('Frozen')
    frozen = json.loads((OUT/'frozen.json').read_text())['sha256']
    changed = [k for k, v in digest().items() if frozen.get(k) != v]
    if changed:
        raise SystemExit(f'Changed since the freeze: {changed}')
    rows = [r for name in SETS for r in pool(_score, name, sum(SPLITS[name][1:3]))]
    s = summarise(rows)
    print(table(s, 'test', 'Test set')+'\n'+table(s, 'hard', 'Hard lighting'))
    print({k: {n: s[k][n] for n in ('cnn_right_site', 'cnn_right_type', 'cnn_failed_defects', 'unusable_images', 'label')} for k in SETS})
    if args.save:
        t = timing()
        with (OUT/'boards.csv').open('x', newline='') as f:
            w = csv.DictWriter(f, FIELDS, lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
        with (OUT/'summary.json').open('x', newline='\n') as f:
            json.dump(dict(simulation=True, sets=s, timing=t), f, indent=1)
        with (OUT/'results.md').open('x', newline='\n') as f:
            f.write(report(s, t))
        return print('Saved', OUT)
    saved = json.loads((OUT/'summary.json').read_text())
    if s != saved['sets']:
        raise SystemExit('Counts differ from evidence/inspection/summary.json')
    print('Reproduced: every count matches evidence/inspection/summary.json')


if __name__ == '__main__':
    main()
