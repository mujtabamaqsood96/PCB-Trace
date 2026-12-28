"""Validate sampled conveyor I/O and three independent PLC counters."""
import csv
import json
import statistics
import sys
from pathlib import Path

def check(path):
    with path.open(newline="") as f:
        samples = [(float(t), *map(int, v)) for t,*v in list(csv.reader(f))[1:]]
    if len(samples)<2 or any(samples[0][1:]) or samples[-1][1:] != (4,0,10,10,10,0):
        raise ValueError("Missing idle baseline or terminal state")
    events = {k:[] for k in ('feed','gate','stop','release','gate_clear','exit','exit_clear')}
    ready=None
    for a,b in zip(samples,samples[1:]):
        t,s,c,n,r,e,fault=b
        if s&4 and ready is None:
            ready=t
        if (t<=a[0] or fault or c not in (0,1,3) or s not in (0,4,5,6)
                or (ready is not None and not s&4) or (not s and c)):
            raise ValueError(f"Invalid sample {b}")
        if not (0<=e<=r<=n<=10) or any(b[i]-a[i] not in (0,1) for i in (3,4,5)):
            raise ValueError(f"Counter mismatch {b}")
        if c&2 and not a[2]&2: events['feed'].append(t)
        if s&1 and not a[1]&1: events['gate'].append(t)
        if not s&1 and a[1]&1: events['gate_clear'].append(t)
        if s&2 and not a[1]&2: events['exit'].append(t)
        if not s&2 and a[1]&2: events['exit_clear'].append(t)
        if not c&1 and a[2]&1: events['stop'].append(t)
        if c&1 and not a[2]&1 and not c&2: events['release'].append(t)
    if len(events['stop'])!=11:
        raise ValueError("Expected 10 gate stops and one final stop")
    final=events['stop'].pop()
    if any(len(v)!=10 for v in events.values()):
        raise ValueError({k:len(v) for k,v in events.items()})
    cycles=[]
    for i in range(10):
        d={k:v[i] for k,v in events.items()}
        # FC03 and FC04 are separate requests and can straddle a scan.
        if not (d['feed']<d['gate']<d['release']<=d['gate_clear']<d['exit']<d['exit_clear']
                and abs(d['stop']-d['gate'])<0.20 and d['stop']<d['release']
                and (i==9 or abs(events['feed'][i+1]-d['exit_clear'])<0.20)):
            raise ValueError(f"Unexpected event order {d}")
        cycles.append(dict(carrier=i+1,**d,hold_ms=round(1000*(d['release']-d['stop']),1)))
    if abs(final-cycles[-1]['exit_clear'])>0.20 or samples[-1][0]-final<0.95:
        raise ValueError("End-of-run stop not verified")
    holds=[r['hold_ms'] for r in cycles]
    result=dict(trace=path.name,samples=len(samples),cycles=cycles,
                duration_from_ready_s=round(final-ready,4),median_observed_hold_ms=statistics.median(holds),
                final_stop_s=final,final_state=samples[-1][1:])
    path.with_suffix('.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    check(Path(sys.argv[1]))
