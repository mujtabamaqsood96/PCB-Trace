"""Seeded board sets. Splits use disjoint board seeds, never shared crops."""
from concurrent.futures import ProcessPoolExecutor
import argparse
import json
import os

import numpy as np

from .pipeline import MODEL, crops, layout, register
from .render import DEFECTS, ROOT, TYPES, Renderer

CACHE = ROOT/'.cache/inspection'
# name: first seed, good boards, defective boards, lighting
SPLITS = dict(
    train=(1_000_000, 0, 5000, 'normal'),       # Several defects per board, crop-level training only
    validation=(2_000_000, 2000, 1000, 'normal'),
    test=(3_000_000, 800, 800, 'normal'),
    hard=(4_000_000, 400, 400, 'hard'),
)


def recipe(split, i):
    """Everything needed to rebuild board i of a split. The scorer alone reads the defect list."""
    start, good, bad, light = SPLITS[split]
    seed = start+i
    if split == 'train':
        rng = np.random.default_rng(seed)
        kinds = [None if rng.random() > .32 else DEFECTS[rng.integers(4)] for _ in range(16)]
        return dict(seed=seed, light=light, serial=41+i % 4, plan=[(k, s) for s, k in enumerate(kinds) if k])
    return dict(seed=seed, light=light, serial=41+i % 4, plan=[] if i < good else [(DEFECTS[(i-good) % 4], None)])


def build(r, item):
    defects = []
    for n, (kind, site) in enumerate(item['plan']):
        if site is not None and site not in ALLOWED[kind]:
            kind = 'shifted'
        defects.append(r.defect(item['seed']+7919*(site or 0), kind, site))
    return r.frame(item['seed'], item['light'], item['serial'], defects), defects


ALLOWED = {}
_render = None


def _start():
    global _render
    _render = Renderer()
    for k in DEFECTS:
        ALLOWED[k] = _render.value(f'Board.allowed("{k}")')


def _crop(job):
    split, indices = job
    plan = layout()
    out = []
    for i in indices:
        frame, defects = build(_render, recipe(split, i))
        m = register(frame, plan['fiducials'])
        if m is None:
            continue
        label = np.zeros(16, np.uint8)
        for d in defects:
            label[d['site']] = TYPES.index(d['type'])
        out.append((i, np.round(crops(frame, m, plan['sites'])*255).astype(np.uint8), label))
    return out


def _stop():
    _render.js.close()


def pool(fn, split, count, chunk=20, workers=None):
    """Map fn over board indices. Workers exit hard because V8 threads block a normal exit."""
    jobs = [(split, range(a, min(a+chunk, count))) for a in range(0, count, chunk)]
    ex = ProcessPoolExecutor(workers or min(20, max(1, (os.cpu_count() or 2)-4)), initializer=_start)
    try:
        for part in ex.map(fn, jobs):
            yield from part
    finally:
        for p in list(ex._processes.values()):
            p.terminate()
        ex.shutdown(wait=False, cancel_futures=True)


def generate(split):
    count = sum(SPLITS[split][1:3])
    rows = list(pool(_crop, split, count))
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez(CACHE/f'{split}.npz', index=[r[0] for r in rows], crops=np.stack([r[1] for r in rows]), labels=np.stack([r[2] for r in rows]))
    print(split, len(rows), 'of', count, 'frames registered')


def golden():
    """Save the layout and the nominal board used as the reference."""
    import cv2
    MODEL.mkdir(exist_ok=True)
    with Renderer() as r:
        data = dict(sites=r.sites, fiducials=r.value('Board.FIDUCIALS'))
        (MODEL/'layout.json').write_text(json.dumps(data, indent=1)+'\n', newline='\n')
        cv2.imwrite(str(MODEL/'golden.png'), r.frame(0, 'flat', nominal=True)[:, :, ::-1])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('splits', nargs='*', default=['train', 'validation'])
    args = parser.parse_args()
    golden()
    for name in args.splits:
        generate(name)
