"""Release 1.9 inspection checks. Boards, camera and defects are simulated."""
import csv
import json
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip('onnxruntime')
pytest.importorskip('py_mini_racer')
from station.inspection import evaluate
from station.inspection.dataset import DEFECTS, SPLITS, recipe
from station.inspection.pipeline import FAIL, PASS, TYPES, UNCERTAIN, Inspector, Result, decide, layout, register
from station.inspection.render import Renderer
from station.reader import read

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'evidence/inspection'


@pytest.fixture(scope='module')
def renderer():
    with Renderer() as r:
        yield r


@pytest.fixture(scope='module')
def inspector():
    return Inspector()


def gray(frame):
    return np.round(frame@np.array([.299, .587, .114])).astype(np.uint8)


def test_renderer_is_seeded(renderer):
    a, b, c = renderer.frame(1), renderer.frame(1), renderer.frame(2)
    assert np.array_equal(a, b) and not np.array_equal(a, c)
    assert len(renderer.sites) == 16 and {s['kind'] for s in renderer.sites} == {'qfp', 'soic', 'res', 'cer', 'ele', 'dio', 'led', 'xtal'}
    assert layout() == dict(sites=renderer.sites, fiducials=renderer.value('Board.FIDUCIALS'))


def test_defect_rules(renderer):
    kind = [s['kind'] for s in renderer.sites]
    for seed in range(40):
        assert kind[renderer.defect(seed, 'bridge')['site']] in ('qfp', 'soic')
        assert kind[renderer.defect(seed, 'reversed')['site']] in ('qfp', 'soic', 'ele', 'dio', 'led')
        d = renderer.defect(seed, 'shifted')
        assert np.hypot(d['dx'], d['dy']) >= 2.99 or abs(d['da']) >= .13
    with pytest.raises(Exception, match='Not polarised'):
        renderer.frame(1, defects=[dict(type='reversed', site=3)])
    with pytest.raises(Exception, match='No pins'):
        renderer.frame(1, defects=[dict(type='bridge', site=3, gap=0)])


def test_defect_changes_only_its_site(renderer):
    a = renderer.frame(5, 'flat').astype(int)
    b = renderer.frame(5, 'flat', defects=[dict(type='missing', site=3)]).astype(int)
    ys, xs = np.nonzero(np.abs(a-b).sum(-1))
    s = renderer.sites[3]
    assert len(ys) and np.abs(xs-30-s['x']).max() < 26 and np.abs(ys-30-s['y']).max() < 20


def test_labels_are_read_from_the_board_image(renderer):
    assert [read(gray(renderer.frame(5_300_000+i, serial=41+i))) for i in range(4)] == [41, 42, 43, 44]
    assert read(gray(renderer.frame(5_300_000, mask=True))) == 0


def test_splits_do_not_share_seeds():
    spans = sorted((s, s+g+b) for s, g, b, _ in SPLITS.values())
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:]))
    assert SPLITS['test'][1] >= 500 and SPLITS['test'][2] >= 500
    assert all(len(recipe('test', i)['plan']) == (i >= SPLITS['test'][1]) for i in range(0, 1600, 7))


def test_code_mapping():
    t = {'pass': .4, 'fail': .8}
    p = np.tile([1., 0, 0, 0, 0], (16, 1))
    assert decide(p, t).code == PASS == 1
    p[3] = [.1, 0, .9, 0, 0]
    r = decide(p, t)
    assert (r.code, r.site, r.kind) == (FAIL, 3, 'shifted') and FAIL == 2
    p[3] = [.4, .6, 0, 0, 0]
    assert decide(p, t).code == UNCERTAIN == 3


def test_no_usable_image_gives_no_code(renderer, inspector):
    for frame in (np.zeros((360, 480, 3), np.uint8), np.full((360, 480, 3), 255, np.uint8),
                  np.roll(renderer.frame(1), 40, 1)):
        assert register(frame, layout()['fiducials']) is None
        assert inspector(frame) == Result(None)


def test_each_defect_type_on_development_boards(renderer, inspector):
    for k, kind in enumerate(DEFECTS):
        d = renderer.defect(5_400_010+k, kind)
        r = inspector(renderer.frame(5_400_010+k, defects=[d]))
        assert (r.code, r.site, r.kind) == (FAIL, d['site'], kind)


def test_evidence_matches_the_frozen_files_and_rows():
    assert evaluate.digest() == json.loads((OUT/'frozen.json').read_text())['sha256']
    with (OUT/'boards.csv').open(newline='') as f:
        rows = list(csv.DictReader(f))
    saved = json.loads((OUT/'summary.json').read_text())
    assert evaluate.summarise(rows) == saved['sets']
    for name in evaluate.SETS:
        group = [r for r in rows if r['set'] == name]
        assert [int(r['seed']) for r in group] == list(range(SPLITS[name][0], SPLITS[name][0]+len(group)))
        assert all((r['truth'] == 'good') == (not recipe(name, int(r['index']))['plan']) for r in group)
    assert (OUT/'results.md').read_text() == evaluate.report(saved['sets'], saved['timing'])


def test_a_sample_of_the_test_set_reproduces():
    with (OUT/'boards.csv').open(newline='') as f:
        rows = [r for r in csv.DictReader(f) if int(r['index']) % 100 == 3]
    from station.inspection import dataset
    dataset._start()
    try:
        for split in evaluate.SETS:
            want = [r for r in rows if r['set'] == split]
            got = evaluate._score((split, [int(r['index']) for r in want]))
            for a, b in zip(want, got):
                assert (int(a['cnn_code']), int(a['diff_code']), int(a['read'])) == (b['cnn_code'], b['diff_code'], b['read'])
                assert not a['cnn_score'] or abs(float(a['cnn_score'])-float(b['cnn_score'])) < 1e-3
    finally:
        dataset._stop()
