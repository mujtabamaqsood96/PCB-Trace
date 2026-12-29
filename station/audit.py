"""Evaluate recorded codes and PLC decisions using independent test expectations."""
from pathlib import Path
from collections import Counter
import csv
import json
import statistics
import cv2

from .reader import OUT, read


def audit(folder=OUT):
    with (folder/'inputs.csv').open() as f:inputs=list(csv.DictReader(f))
    with (folder/'outputs.csv').open() as f:outputs=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
    assert len(inputs)==60 and len(outputs)==70
    assert [r['trial'] for r in outputs]==list(range(70))
    assert Counter(r['case'] for r in inputs)==dict(ordered=20,swapped=20,masked=20)
    counts=Counter()
    for i,x in enumerate(inputs):
        assert int(x['index'])==i and int(x['expected'])==41 and int(x['code'])==1
        actual=int(x['actual'])
        assert actual==(41 if i<20 else 42)
        observed=read(cv2.imread(str(folder/'labels'/x['label']),0))
        y=outputs[i]
        assert observed==int(x['observed'])==y['observed']==(actual if i<40 else 0)
        assert (y['pass_cmd'],y['review_cmd'],y['alarm'])==(
            (1,0,0) if i<20 else (0,0,20) if i<40 else (0,1,0))
        assert y['strokes']==y['pass_cmd']+y['review_cmd'] and y['gate']==41
        assert y['event']==(12 if i<20 else 20 if i<40 else 13)
        if i>=40:assert y['reason']==12
        assert y['order_release']==1
        if actual!=41:
            counts['order_only_wrong']+=y['order_release']
            counts['reader_wrong']+=y['pass_cmd']
    for y in outputs[60:]:
        assert y['pass_cmd']+y['review_cmd']==y['strokes']<=1
    assert outputs[60]['age_ms']==400 and outputs[60]['alarm']==22 and outputs[60]['strokes']==0
    for i in (61,62,63,67):
        y=outputs[i]
        assert y['discarded']==1 and y['review_cmd'] and y['wait_ms']==500 and y['reason']==10
    assert outputs[64]['reason']==11 and outputs[64]['review_cmd']
    assert outputs[65]['reason']==2 and outputs[65]['review_cmd']
    assert outputs[66]['pass_cmd'] and outputs[66]['discarded']==1 and outputs[66]['ack']==2
    for i,alarm in [(68,20),(69,21)]:
        assert outputs[i]['alarm']==alarm and outputs[i]['strokes']==0
    assert [read(cv2.imread(str(folder/'labels'/f'tray-{i}.png'),0)) for i in range(1,5)]==[41,42,43,44]
    latencies=sorted(int(r['decode_us']) for r in inputs)
    return dict(cases=len(outputs),images=len(inputs),decode_median_us=statistics.median(latencies),
                decode_p95_us=latencies[56],**counts)


def cell(path=OUT/'cell.jsonl'):
    records=[json.loads(line) for line in path.read_text().splitlines()]
    assert {r['scenario'] for r in records}=={'swap','freeze','batch'}
    for scenario in ['swap','freeze','batch']:
        group=[r for r in records if r['scenario']==scenario]
        rows,tail=group[:-1],group[-1]
        assert all(r['run']==tail['run'] and r['job']==tail['job'] for r in rows)
        assert all(r['n']==i and r['q'][1]==21578 and r['hr'][2]==r['q'][2] for i,r in enumerate(rows))
        assert all(a['ms']<b['ms'] for a,b in zip(rows,rows[1:]))
        marks=[e[2] for e in tail['events']]
        assert all((a[0]+1)%65536==b[0] for a,b in zip(tail['events'],tail['events'][1:]))
        assert (tail['events'][-1][0]+1)%65536==tail['summary'][9]
        assert tail['summary'][5]==tail['job'] and tail['summary'][6]==0
        q=rows[-1]['q']
        assert not q[0]&15 and tail['stopped']
        if scenario=='swap':
            assert marks==[2,10,20] and q[4]&255==165 and q[5]==41+256*42
            assert rows[-1]['hr'][5:8]==[257,42,41]
            assert all(r['q'][0]>>8==0 and r['bins']==[0,0] for r in rows)
        elif scenario=='freeze':
            assert marks==[2,22] and q[4]&255==181 and tail['summary'][8]==400
            same=[r for r in rows if r['q'][2]==q[2]]
            assert len(same)>=2 and same[0]['q'][0]&1 and len({r['step'] for r in same})==1
            assert all(r['hr']==same[0]['hr'] and r['hr'][0]&16 for r in same)
            trip=same[-1]['ms']-same[0]['ms']
        else:
            assert marks==[2,10,13,14]+[2,10,12,14]*3+[7]
            assert q[4]&255==6 and q[9]&255==19 and q[0]>>8==68 and rows[-1]['bins']==[3,1]
            packets=[r for r in rows if r['hr'][3]]
            assert len(packets)==4
            for i,r in enumerate(packets,1):
                board=i+40
                assert r['hr'][3:]==[i,tail['job'],i+256*(2 if i==1 else 1),board,board,tail['job'],tail['job']]
                assert r['q'][3]==i and r['q'][5]==257*board
                assert r['q'][0]&6==(6 if i==1 else 4)
                exits=[a for a in rows if a['q'][5]&255==board and a['hr'][0]&12]
                assert exits and exits[0]['ms']>r['ms'] and all(a['hr'][0]&12==(8 if i==1 else 4) for a in exits)
            duration=rows[-1]['ms']-rows[0]['ms']
    return dict(poll_delta_ms=trip,batch_ms=duration,samples=len(records)-3)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(json.dumps({**audit(),**cell()},indent=2))

