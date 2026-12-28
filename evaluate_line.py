"""Two stages. Freeze all paired inputs before running any reserved workload."""
from cell import simulate,board,score
from pathlib import Path
from statistics import median
from datetime import datetime,timezone
import random,json,csv,gzip,hashlib,uuid,sys,math
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'evidence'/'evaluation'
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def dump(path,obj):
    path.write_text(json.dumps(obj,sort_keys=True,separators=(',',':')),encoding='utf8')
def generate(seed,family,spacing):
    rng=random.Random(f'PCB-R1/{seed}/{family}/{spacing}')
    ids=list(range(1,101))
    if family==1:
        pairs=[x+i for i,x in enumerate(sorted(rng.sample(range(1,91),10)))]
        rng.shuffle(pairs)
        bad=set(pairs[:5]+[i+1 for i in pairs[5:]])
        targets=set(pairs)
    else:
        bad=set(rng.sample(ids,10))
        targets=set(rng.sample(sorted(bad),5)+rng.sample(sorted(set(ids)-bad),5)) if family else set()
    plan=[]
    for b in ids:
        delay=rng.randint(5,15)
        if b in targets:
            if family==1:delay=rng.randint(62,69)
            if family==2:delay=rng.randint(71,84)
            if family==3:delay=None
        item=board(b,(b-1)*spacing,delay,'FAIL' if b in bad else 'PASS')
        if family==4 and b in targets:item['messages'].append([delay+2,b+100,b,item['messages'][0][-1]])
        plan.append(item)
    assert len(bad)==10 and len(targets)==(10 if family else 0)
    return plan,dict(bad=sorted(bad),targets=sorted(targets))
def freeze():
    OUT.mkdir(parents=True,exist_ok=False)
    plans,truth={},{}
    for family in range(5):
        for spacing in (20,30):
            for seed in range(101,111):
                name=f'F{family}-{spacing*50}-{seed}'
                plans[name],truth[name]=generate(seed,family,spacing)
    dump(OUT/'plans.json',plans)
    dump(OUT/'truth.json',truth)
    dump(OUT/'manifest.json',dict(version='R1',tick_ms=50,hold_ms=500,code=sha(ROOT/'cell.py'),
        generator=sha(Path(__file__)),plans=sha(OUT/'plans.json'),truth=sha(OUT/'truth.json')))
def table(name,rows):
    with (OUT/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def span(seq):
    return [round(x,4) for x in (median(seq),min(seq),max(seq))]
def evaluate():
    manifest=json.loads((OUT/'manifest.json').read_text())
    assert sha(ROOT/'cell.py')==manifest['code']
    for name in ('plans','truth'):assert sha(OUT/(name+'.json'))==manifest[name]
    plans=json.loads((OUT/'plans.json').read_text())
    truth=json.loads((OUT/'truth.json').read_text())
    runs,boards,pairs=[],[],[]
    with gzip.open(OUT/'events.jsonl.gz','xt',encoding='utf8') as log:
        for name,plan in plans.items():
            family,spacing,seed=name.split('-')
            bad=set(truth[name]['bad'])
            paired={}
            for p in 'ABC':
                run=str(uuid.uuid5(uuid.NAMESPACE_URL,manifest['plans']+'/'+name+'/'+p))
                now=datetime.now(timezone.utc).isoformat()
                events=simulate(plan,p,session=run)
                by={k:{} for k in ['admit','gate','decision','exit']}
                evidence={}
                for n,e in enumerate(events):
                    log.write(json.dumps(dict(run=run,seq=n,**e),separators=(',',':'))+'\n')
                    if e['event'] in by:by[e['event']][e['id']]=e
                    if 'number' in e and e['event']!='decision':evidence[e['number']]=n
                s=score(events,bad)
                complete=not s['unresolved'] and s['admitted']==len(plan)
                elapsed=50*(max((x['t'] for x in by['exit'].values()),default=0)-by['admit'][1]['t'])
                useful=60000*(s['passed']-s['escaped'])/elapsed if complete else None
                delayed=0
                for b,item in enumerate(plan,1):
                    a,g,d,x=[by[k].get(b,{}) for k in by]
                    late=bool(a and g and (not item['messages'] or a['t']+item['messages'][0][0]>g['t']))
                    delayed+=late
                    boards.append(dict(run=run,fixture=name,policy=p,serial=b,defect=int(b in bad),late_or_missing=int(late),
                        requested=item['at'],admit=a.get('t'),gate=g.get('t'),decision=d.get('t'),token=d.get('token'),
                        selected=d.get('selected'),evidence_seq=evidence.get(d.get('number')),reason=d.get('reason'),
                        wait_ms=d.get('wait'),exit_tick=x.get('t'),route=x.get('route','UNRESOLVED')))
                r=dict(run=run,fixture=name,family=family,spacing_ms=int(spacing),seed=int(seed),policy=p,
                    utc=now,mode='reference',status='complete' if complete else 'interrupted',offered=len(plan),
                    **s,late_or_missing=delayed,elapsed_ms=elapsed,useful_per_min=useful)
                runs.append(r)
                paired[p]=r
            b,c=paired['B'],paired['C']
            if b['useful_per_min'] is not None and c['useful_per_min'] is not None:
                pairs.append(dict(fixture=name,family=family,spacing=int(spacing),delta_useful=c['useful_per_min']-b['useful_per_min'],
                                  delta_reviews=c['unnecessary']-b['unnecessary']))
    table('runs.csv',runs)
    table('boards.csv',boards)
    table('paired.csv',pairs)
    groups=[]
    for fam in ['ALL']+['F'+str(i) for i in range(5)]:
        for gap in ([0] if fam=='ALL' else [0,1000,1500]):
            for p in 'ABC':
                def match(r):
                    return r['policy']==p and (fam=='ALL' or r['family']==fam) and (not gap or r['spacing_ms']==gap)
                rs=list(filter(match,runs))
                keys={r['run'] for r in rs}
                waits=sorted(x['wait_ms'] for x in boards if x['run'] in keys and x['wait_ms']!=None)
                summary={k:sum(r[k] for r in rs) for k in 'admitted defects passed review escaped unnecessary wrong used late_or_missing'.split()}
                groups.append(dict(family=fam,spacing=gap,policy=p,**summary,incomplete=sum(r['status']!='complete' for r in rs),
                    median_wait=median(waits),p95_wait=waits[math.ceil(len(waits)*.95)-1],max_wait=max(waits),
                    median_useful=round(median(r['useful_per_min'] for r in rs if r['status']=='complete'),4)))
    table('summary.csv',groups)
    delta={family:{k:span([r[k] for r in pairs if family=='ALL' or r['family']==family]) for k in ['delta_reviews','delta_useful']} for family in sorted({'ALL'}|{r['family'] for r in pairs})}
    dump(OUT/'differences.json',delta)
    assert len(runs)==300 and len(pairs)==100 and len(boards)==30000
    assert all(r['admitted']==r['passed']+r['review']==100 for r in runs)
    print(groups[:3],delta)
if __name__=='__main__':
    {'freeze':freeze,'run':evaluate}[sys.argv[1]]()

