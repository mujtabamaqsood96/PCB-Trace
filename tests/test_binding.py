"""Binding of board images to OIP bodies, and the recorded connected runs."""
import json
from pathlib import Path
import struct
import subprocess
import sys

import pytest

pytest.importorskip('onnxruntime')
from station.inspection.binding import Station, bodies, in_view
from station.inspection.cell_audit import audit
from station.inspection.pipeline import Inspector, Result
from station.inspection.scenarios import CASES, OUT
from station.reader import read

ROOT = Path(__file__).resolve().parents[1]
GATE, BEHIND, CLOSE = (3.73, 1., 0.), (3.03, 1., 0.), (3.2, 1., 0.)


@pytest.fixture(scope='module')
def inspector():
    return Inspector()


def station(case, inspector):
    return Station([OUT/n for n in json.loads((OUT/'trays.json').read_text())[case]], inspector, read)


def run(case, inspector):
    s, replies = station(case, inspector), []
    for pocket in range(1, 5):
        s.track({pocket: GATE})
        replies.append(s.inspect(pocket, {pocket: GATE}))
    return s, replies


def test_oip_body_keys():
    key = struct.unpack('<f', struct.pack('<I', 3))[0]
    assert bodies(dict(poses=[1., 2., 3., 0, 0, 0, 1], motion=[key, 0, 0])) == {3: (1., 2., 3.)}
    with pytest.raises(ValueError, match='OIP state format'):
        bodies(dict(poses=[1., 2., 3., 0, 0, 0, 1], motion=[.5]))


def test_view_holds_one_normally_spaced_carrier():
    assert in_view(GATE) and in_view(CLOSE) and not in_view(BEHIND) and not in_view((3.73, 1., .67))


@pytest.mark.parametrize('case,expected', [
    ('batch', [(41, 1), (42, 1), (43, 1), (44, 1)]),
    ('swap', [(42, 1), (41, 1), (43, 1), (44, 1)]),
    ('duplicate', [(41, 1), (41, 1), (43, 1), (44, 1)]),
    ('masked', [(41, 1), (0, 1), (43, 1), (44, 1)]),
    ('uncertain', [(41, 1), (42, 1), (43, 3), (44, 1)]),
    ('dark', [(41, 1), (42, 1), (43, 1), None]),
    # The fourth board has a solder bridge that the model misses. Kept on purpose.
    ('defects', [(41, 2), (42, 2), (43, 2), (44, 1)]),
])
def test_identity_and_verdict_from_one_image(case, expected, inspector):
    s, replies = run(case, inspector)
    assert replies == expected
    assert [c['body'] for c in s.captures] == [1, 2, 3, 4]


def test_two_bodies_send_nothing(inspector):
    s = station('crowded', inspector)
    s.track({1: GATE, 2: CLOSE})
    assert s.inspect(1, {1: GATE, 2: CLOSE}) is None
    assert s.captures[0]['zone'] == [1, 2] and s.captures[0]['image'] is None
    # Clearing the view later does not create a late answer for the same pocket.
    assert s.inspect(1, {1: GATE}) is None and len(s.captures) == 1


def test_manifest_follows_the_body_not_the_pocket():
    s = Station([Path('a'), Path('b')], lambda f: Result(None), lambda g: 0)
    s.track({1: BEHIND})
    s.track({1: GATE, 2: BEHIND})
    assert {k: v.name for k, v in s.manifest.items()} == {1: 'a', 2: 'b'}
    with pytest.raises(ValueError, match='no board image'):
        s.track({3: BEHIND})


def test_recorded_runs():
    r = audit()
    assert set(r['alarms']) == set(CASES)
    assert {k for k, v in r['alarms'].items() if v} == {'swap', 'duplicate'} and r['alarms']['swap'] == r['alarms']['duplicate'] == 20
    routes = {c: [b['route'] for b in r['boards'] if b['case'] == c] for c in CASES}
    assert routes['batch'] == ['pass']*4 and routes['swap'] == ['stopped'] and routes['duplicate'] == ['pass', 'stopped']
    reasons = {c: [b['reason'] for b in r['boards'] if b['case'] == c and b['route'] == 'review'] for c in CASES}
    assert reasons['masked'] == [12] and reasons['defects'] == [2, 2, 2] and reasons['uncertain'] == [11]
    assert reasons['dark'] == [10] and reasons['crowded'] == [10, 10]
    assert all(b['hold_ms'] == 500 for b in r['boards'] if b['reason'] == 10)
    assert r['totals']['wrong_identity_passed'] == 0
    assert [b['image'] for b in r['boards'] if b['defect'] and b['route'] == 'pass'] == ['board-10.png']


def test_audit_rejects_an_altered_label(tmp_path):
    rows = [json.loads(x) for x in (OUT/'cell.jsonl').read_text().splitlines()]
    row = next(r for r in rows if r['scenario'] == 'inspect-swap' and 'hr' in r and r['hr'][3])
    row['hr'][6] = 41
    path = tmp_path/'bad.jsonl'
    path.write_text('\n'.join(map(json.dumps, rows)))
    with pytest.raises(AssertionError):
        audit(path)


def test_scenario_images_come_from_the_renderer():
    pytest.importorskip('py_mini_racer')
    import cv2
    from station.inspection.render import Renderer
    truth = json.loads((OUT/'truth.json').read_text())
    with Renderer() as r:
        for name in ('board-01.png', 'board-06.png', 'board-10.png', 'board-11.png'):
            t = truth[name]
            assert (r.frame(t['seed'], t['light'], t['serial'], t['defects'], t['masked']) == cv2.imread(str(OUT/name))[:, :, ::-1]).all()


def test_default_bench_does_not_load_the_model():
    code = "import sys, station.bench; assert not any(m.startswith(('station.inspection','onnxruntime','torch','py_mini_racer')) for m in sys.modules)"
    subprocess.run([sys.executable, '-c', code], cwd=ROOT, check=True)


def test_default_bench_still_gives_the_r18_results():
    """The regression run recorded with the changed bench ends like the R1.8 archive."""
    def ends(path):
        rows = [json.loads(x) for x in path.read_text().splitlines()]
        out = {}
        for r in rows:
            if 'events' in r:
                out[r['scenario']] = [e[2] for e in r['events']]
            else:
                out[r['scenario']+'-end'] = (r['q'][4] & 255, r['q'][9] & 255, r['q'][0] >> 8, r['bins'])
        return out
    assert ends(OUT/'raw/default-bench-regression.jsonl') == ends(ROOT/'evidence/trace/cell.jsonl')
