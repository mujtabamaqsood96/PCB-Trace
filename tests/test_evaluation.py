"""Recompute policy totals from recorded events, independently of score()."""
from pathlib import Path
import csv, gzip, hashlib, json, itertools
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/evaluation'
def test_T21_evidence():
    manifest=json.loads((OUT/'manifest.json').read_text())
    for k,path in [('code',ROOT/'cell.py'),('plans',OUT/'plans.json'),('truth',OUT/'truth.json'),('generator',ROOT/'evaluate_line.py')]:
        assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest[k]
    truth=json.loads((OUT/'truth.json').read_text())
    with (OUT/'runs.csv').open() as f:runs={r['run']:r for r in csv.DictReader(f)}
    assert len(runs)==300 and len(set(r['fixture'] for r in runs.values()))==100
    seen=set()
    with gzip.open(OUT/'events.jsonl.gz','rt') as f:
        for key,ev in itertools.groupby(map(json.loads,f),key=lambda e:e['run']):
            r=runs[key]
            pair=(r['fixture'],r['policy'])
            assert pair not in seen
            seen.add(pair)
            bad=set(truth[r['fixture']]['bad'])
            counts=Counter()
            log={}
            decisions={}
            admitted=[]
            confirmed=[]
            for i,e in enumerate(ev):
                assert i==e['seq']
                b=e['id']
                if e['event']=='admit':admitted.append(b)
                elif e['event']=='decision':
                    assert b not in decisions
                    decisions[b]=e
                    if e['selected'] is not None:
                        msg=log[e['number']]
                        assert (msg['t'],msg['id'])==(e['received'],e['selected'])
                        assert (msg['verdict']=='PASS')==(e['route']=='PASS')
                        counts['wrong']+=int(b!=e['selected'])
                        counts['used']+=1
                elif e['event']=='exit':
                    assert e['route']==decisions[b]['route'] and e['t']==decisions[b]['t']+5
                    confirmed.append(b)
                    if e['route']=='PASS':
                        counts['passed']+=1
                        counts['escaped']+=int(b in bad)
                    else:
                        counts['review']+=1
                        counts['unnecessary']+=int(b not in bad)
                elif 'number' in e:log[e['number']]=e
            assert admitted==confirmed==list(range(1,101)) and len(bad)==10
            assert all(int(r[k])==counts[k] for k in 'passed review escaped unnecessary wrong used'.split())
    assert len(seen)==300

