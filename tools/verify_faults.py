"""Validate archived commissioning traces offline. No PLC connections or writes."""
from pathlib import Path
import csv
import json

BASE = Path(__file__).resolve().parents[1] / "evidence/commissioning"

def load(name):
    with (BASE / name).open(newline="") as f:
        return [{k: v if k == "event" or not v else float(v) if "." in v else int(v)
                 for k, v in row.items()} for row in csv.DictReader(f)]

def edges(rows, key, mask):
    return [r for i, r in enumerate(rows) if r[key] & mask and
            (i == 0 or not rows[i-1][key] & mask)]

def desktop(rows,epoch=4,initial=6):
    assert rows[0]['state'] == initial
    rows = [r for r in rows if r['epoch'] == epoch]
    assert all(r['alarm'] == r['buttons'] == 0 and r['sensors'] & 16 for r in rows)
    admissions, gates = [edges(rows,'sensors',mask) for mask in (2,1)]
    releases = edges(rows,'output',4)
    exits = edges(rows,'sensors',12)
    assert len(admissions) == len(gates) == len(releases) == len(exits) == 4
    proof = []
    for i, (a,g,r,e) in enumerate(zip(admissions,gates,releases,exits),1):
        assert a['ms'] < g['ms'] <= r['ms'] < e['ms']
        assert r['gate'] == r['selected'] == i+40
        assert r['speed'] == (-1.85 if i == 1 else 1.85)
        assert e['sensors'] & 12 == (8 if i == 1 else 4)
        assert e['gate'] == i+40
        if i < 4: assert e['ms'] < gates[i]['ms']
        duplicate = next(t for t in rows if t['blocked'] == i)
        assert r['ms'] <= duplicate['ms'] < e['ms'] and duplicate['sensors'] & 1
        assert duplicate['decisions'] == duplicate['strokes'] == i
        assert duplicate['repeat'] == 1
        proof.append(dict(token=i+40, direction='review' if i==1 else 'pass',
                          entry_ms=a['ms'], gate_ms=g['ms'], command_ms=r['ms'],
                          plc_hold_ms=r['wait'], duplicate_ms=duplicate['ms'], exit_ms=e['ms']))
    done = next(r for r in rows if r['state']==6)
    assert done['blocked'] == done['strokes'] == done['decisions'] == 4
    assert (done['passed'],done['reviewed'],done['output']) == (3,1,0)
    return dict(routes=proof, batch_ms=done['ms']-rows[0]['ms'])

def recovery(rows):
    def event(label,n=0):
        return [r for r in rows if r['event']==label][n]
    trip = event('before-restoring-inputs')
    motion = event('disconnect-moving')
    assert motion['belt_mps']>0 and motion['output']&1
    assert trip['alarm']==22 and not trip['output']&15
    assert event('plant-stationary')['belt_mps'] == event('plant-stationary')['sorter_mps'] == 0
    gate = event('gate')
    assert gate['gate']==41 and gate['sensors']&1
    restored = event('restored',1)
    refused = event('denied-reset')
    denied = event('inhibited-start')
    assert refused['denials'] == restored['denials']+1 and not refused['output']&64
    occupied = rows[rows.index(event('before-restoring-inputs',1)):rows.index(event('empty',1))]
    assert restored in occupied and denied in occupied
    assert all(t['sensors']==17 and t['gate']==41 and t['alarm']==22 and
               t['epoch']==gate['epoch'] and t['state']==5 and not t['output']&15
               and t['passed']==t['reviewed']==0 for t in occupied)
    confirmed, reset, restart = event('accounted',1), event('stationary',1), event('batch')
    assert confirmed['output']&64 and confirmed['removed']==gate['entries']==2
    assert reset['state']==reset['alarm']==reset['output']==0
    assert denied['ms'] < confirmed['ms'] < reset['ms'] < restart['ms']
    assert restart['epoch']==reset['epoch']+1 and restart['buttons']==1
    done = event('complete')
    assert done['state']==6 and done['passed']==done['collected_pass']==3
    assert done['reviewed']==done['collected_review']==1
    assert done['strokes']==done['blocked']==4
    return dict(moving_sample_gap_ms=trip['ms']-motion['ms'],
                held_gate=gate['gate'], decisions_before_restore=occupied[0]['decisions'],
                denied_resets=refused['denials']-restored['denials'],
                removals=confirmed['removed'], next_batch_exits=done['passed']+done['reviewed'])

def verify():
    live = desktop(load('20261229-025124-desktop.csv'))
    reconnect = recovery(load('20261229-024833-control-win.csv'))
    recovery(load('20261229-024435-network.csv'))
    stop = load('20261229-025400-desktop.csv')[-1]
    assert stop['entries']==2 and stop['output']&1 and stop['state']==1
    loss = (BASE/'desktop-stop.log').read_text().splitlines()[-1]
    assert loss.startswith('Response lost ')
    gap = int(loss.split()[2])-stop['ms']
    assert gap>0
    return dict(desktop=live, control_win_headless=reconnect, last_response_to_observer_timeout_ms=gap)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without -O')
    print(json.dumps(verify(),indent=2))

