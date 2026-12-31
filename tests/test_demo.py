"""Demo logic without a browser: PLC port, line behaviour and the built file."""
import csv
import json
from pathlib import Path

import pytest

pytest.importorskip('py_mini_racer')
from py_mini_racer import MiniRacer
from station import demo

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def js():
    c = MiniRacer()
    for name in ('plc.js', 'line.js'):
        c.eval((ROOT/'static/cell'/name).read_text(encoding='utf8'))
    yield lambda code: json.loads(c.eval(f'JSON.stringify({code})'))
    c.close()


def rows(name):
    with (ROOT/'evidence/trace'/name).open(newline='') as f:
        return list(csv.DictReader(f))


def test_plc_port_matches_all_70_recorded_trials(js):
    inputs = [dict(observed=int(r['observed']), code=int(r['code'])) for r in rows('inputs.csv')]
    actual, expected = js(f'Plc.vectors({json.dumps(inputs)})'), rows('outputs.csv')
    assert len(actual) == len(expected) == 70
    fields = demo.FIELDS+['trial', 'observed', 'gate', 'strokes']
    assert [[r[k] for k in fields] for r in actual] == [[int(r[k]) for k in fields] for r in expected]


GOOD = [dict(observed=41+k, code=1) for k in range(4)]


def replay(js, order=(0, 1, 2, 3), rule='label', **change):
    results = [dict(r) for r in GOOD]
    for k, v in change.items():
        results[int(k[1])].update(v)
    tray = [dict(key=k, serial=41+k) for k in order]
    r = js(f'Line.replay({json.dumps(tray)},{json.dumps(results)},"{rule}")')
    return [r['routes'][str(k)] for k in order], r['alarm']


def test_line_routes(js):
    assert replay(js) == (['pass']*4, 0)
    assert replay(js, _2=dict(code=2)) == (['pass', 'pass', 'review', 'pass'], 0)
    assert replay(js, _1=dict(code=3)) == (['pass', 'review', 'pass', 'pass'], 0)
    assert replay(js, _1=dict(code=None)) == (['pass', 'review', 'pass', 'pass'], 0)
    assert replay(js, _0=dict(observed=0)) == (['review', 'pass', 'pass', 'pass'], 0)
    assert replay(js, _1=dict(observed=41)) == (['pass', 'held', 'held', 'held'], 20)


def test_wrong_board_escapes_only_when_order_is_trusted(js):
    swapped = (1, 0, 2, 3)
    assert replay(js, swapped, 'order', _1=dict(code=2)) == (['pass', 'review', 'pass', 'pass'], 0)
    assert replay(js, swapped, 'label', _1=dict(code=2)) == (['held']*4, 20)


FAULT = '''(() => {
  const log = [], c = new Line.Cell([0,1,2,3].map(slot => ({slot})), (b, p) => c.deliver(p, {observed: 40+p, code: 1}), e => log.push(e.mark));
  const run = (n, stop) => { for (let i = 0; i < n && !(stop && stop()); i++) c.scan(); }, p = c.plc, out = {};
  run(3); c.press('Start'); run(1500, () => p.State === AT); c.FAULT = true; run(100);
  out.alarm = p.Alarm; out.moving = p.Convey || p.SortRun; out.age = p.FaultAge;
  c.press('Reset'); run(5); out.early = p.State;
  c.press('Ack'); run(5); c.remove(); c.press('Confirm'); run(5); out.blocked = p.Checked;
  c.FAULT = false; run(3); c.press('Confirm'); run(5); out.clear = p.Checked;
  c.press('Reset'); run(5); out.reset = p.State; run(100); out.waits = p.State;
  c.load(c.tray); c.press('Start'); run(2000, () => p.State > 4); out.again = [p.State, p.Passed, p.Reviewed]; out.denied = log.includes(25); return out;
})()'''


@pytest.mark.parametrize('fault,at,alarm', [('frozen', 1, 22), ('frozen', 2, 22), ('jam', 2, 21), ('jam', 3, 21)])
def test_faults_stop_and_need_the_full_recovery(js, fault, at, alarm):
    r = js(FAULT.replace('FAULT', fault).replace('AT)', f'{at})'))
    assert r.pop('age') == (400 if fault == 'frozen' else 0)
    assert r == dict(alarm=alarm, moving=False, early=5, blocked=False, clear=True, reset=0, waits=0, again=[6, 4, 0], denied=True)


def test_built_page_is_current_and_offline():
    page = demo.build()
    assert demo.OUT.read_text(encoding='utf8') == page
    assert 'src="http' not in page and 'href="http' not in page and '@import' not in page
    assert 'not the PLC itself' in page
