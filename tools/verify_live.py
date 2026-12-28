"""Check observed Modbus transitions and reconcile both pairs to the reference model."""
from pathlib import Path
import csv,sys,json,statistics
from itertools import groupby
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cell import simulate, incident

def verify(path):
    with path.open(encoding='utf-8-sig') as f:
        log=[{k:float(v) if k=='speed' else int(v) for k,v in row.items()} for row in csv.DictReader(f)]
    assert log and log[-1]['state']==6 and not log[-1]['outputs']&15
    first=next(i for i,x in enumerate(log) if x['state']==1)
    rows=log[first:]
    assert all(r['alarm']==0 and r['sensors']&16 for r in rows)
    assert len({r['epoch'] for r in rows})==1
    def changes(key):
        return [value for value,g in groupby(r[key] for r in rows)]
    def rises(key,mask):
        return [r for a,r in zip(log[first-1:],rows) if r[key]&mask and not a[key]&mask]
    assert changes('result')==[0,42,41,44,43]
    assert changes('gate')==[0,41,42,43,44]
    for name in ('entries','pockets','decisions'):assert changes(name)==list(range(5))
    assert changes('pass')==[0,1,2,3] and changes('review')==[0,1]
    gates=rises('sensors',1)
    commands=rises('outputs',4)
    exits=sorted(rises('sensors',4)+rises('sensors',8),key=lambda r:r['ms'])
    entries=rises('sensors',2)
    assert len(gates)==len(commands)==len(exits)==len(entries)==4
    expected=[d for case in ('swap','good') for d in simulate(incident(case),'C') if d['event']=='decision']
    records=[]
    for n,(g,c,x,d) in enumerate(zip(gates,commands,exits,expected),1):
        b=40+n
        route='REVIEW' if c['outputs']&2 else 'PASS'
        assert c['selected']==c['gate']==b and c['decisions']==n
        assert route==d['route'] and abs(c['wait']-d['wait'])<=40
        assert c['speed']==(-1.85 if route=='REVIEW' else 1.85)
        assert x['sensors']&12==(8 if route=='REVIEW' else 4)
        assert entries[n-1]['ms']<g['ms'] and c['ms']<x['ms']
        confirmed=next(r for r in rows if r['pass']+r['review']==n)
        assert confirmed['decisions']==n
        records.append(dict(id=b,entry_ms=entries[n-1]['ms'],gate_ms=g['ms'],command_ms=c['ms'],
                        measured_hold_ms=c['ms']-g['ms'],plc_hold_ms=c['wait'],reference_ms=d['wait'],
                        speed=c['speed'],route=route,exit_ms=x['ms'],count_ms=confirmed['ms']))
    gaps=[b['ms']-a['ms'] for a,b in zip(rows,rows[1:])]
    report=dict(file=path.name,samples=len(log),duration_ms=rows[-1]['ms']-rows[0]['ms'],
        median_gap_ms=statistics.median(gaps),max_gap_ms=max(gaps),results=changes('result')[1:],carriers=records)
    path.with_suffix('.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report))
if __name__=='__main__':
    for arg in sys.argv[1:]:verify(Path(arg))

