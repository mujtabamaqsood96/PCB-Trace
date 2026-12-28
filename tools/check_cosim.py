"""Check both directions at every sample and export one row per carrier."""
from pathlib import Path
import json
import csv
import sys

bench = Path(__file__).resolve().parents[1]/'docs'/'compatibility'/'ControlWin'
def verify(path):
    run = json.loads(path.read_text(encoding='utf8'))
    assert run['ok']
    assert run['results'] == dict(Stops='10', Releases='10', Exits='10',
                                  RunBelt='FALSE', FeedBox='FALSE', Blocked='FALSE')
    last = dict(cmd=0, tags=dict(GateEye=False,ExitEye=False), step=0, t=0)
    events = []
    def mark(s):
        events.append((s, round(r['t'],3)))
    for r in run['trace']:
        tags = r['tags']
        assert r['step']==last['step']+11 and r['t']>last['t']
        assert tags['ReadyBeam'] and r['cmd'] in (0,1,3)
        assert int(tags['RunBelt'])+2*int(tags['FeedBox']) == last['cmd']
        feed=r['cmd']==3 and last['cmd']!=3
        if tags['GateEye'] and not last['tags']['GateEye']:
            mark('gate')
        if last['cmd']&1 and not r['cmd']&1 and r['exits']<10:
            mark('stop')
        if not last['cmd'] and r['cmd']==1:
            mark('release')
        if not tags['GateEye'] and last['tags']['GateEye']:
            mark('gate_clear')
        if tags['ExitEye'] and not last['tags']['ExitEye']:
            mark('exit_seen')
        if not tags['ExitEye'] and last['tags']['ExitEye']:
            mark('exit_clear')
        if last['cmd']&1 and not r['cmd']&1 and r['exits']==10:
            mark('end')
        if feed:
            mark('feed')
        last=r
    assert events.pop()[0]=='end'
    order=['feed','gate','stop','release','gate_clear','exit_seen','exit_clear']
    assert [e for e,t in events]==order*10, events
    with path.with_suffix('.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow(['carrier']+[e+'_wall_s' for e in order])
        for i in range(10):
            out.writerow([i+1]+[t for e,t in events[i*7:i*7+7]])
    print(path.name,'PASS',len(run['trace']),'samples, 10 verified cycles,',last['t'],'wall s')

if __name__=='__main__':
    for name in sys.argv[1:] or ['cosim.json']:
        verify(bench/name)
