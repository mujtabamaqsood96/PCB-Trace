"""Compare the complete SP22 scan buffer with the frozen reference, including pin echo."""
import csv, json, sys
from pathlib import Path
if __package__:
    from .permission_vectors import FLAGS, NUM, CHANNELS, OUT, ROOT, generate
else:
    from permission_vectors import FLAGS, NUM, CHANNELS, OUT, ROOT, generate

def check(condition,description):
    if not condition: raise AssertionError(description)

def observed(path):
    with path.open(newline='') as f:
        return [{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]

def compare(rows):
    reference=generate()
    with (OUT/'vectors.csv').open(newline='') as f:
        frozen=[{k:v if k=='case' else int(v) for k,v in row.items()} for row in csv.DictReader(f)]
    check(reference==frozen,'Archived reference differs from Python')
    check([r['scan'] for r in rows]==list(range(len(rows))),'Incomplete scan sequence')
    check([r['phase'] for r in rows[:len(frozen)]]==[0]*len(frozen),'Vector count')
    comparisons=[]
    def capture(row,case,ms,pins,expected):
        i=row['scan']
        mask=sum(pins[k]<<j for j,k in enumerate(FLAGS))
        check(mask==row['mask'] and all(pins[k]==row[k] for k in NUM),('Input mismatch',i))
        actual=row['signals']
        check(actual in (0,1,2,4,8),('Non-exclusive outputs',i))
        item=dict(scan=i,case=case,ms=ms,**{k:pins[k] for k in FLAGS+NUM})
        for j,k in enumerate(CHANNELS):
            item['reference_'+k]=(expected>>j)&1
            item['plc_'+k]=(actual>>j)&1
        item['match']=int(expected==actual)
        comparisons.append(item)
    for ref,row in zip(frozen,rows):
        capture(row,ref['case'],ref['ms'],ref,ref['expected'])
    timers=[]
    for phase,title in enumerate(('timeout','coincident_pass','one_scan_late','ready_drop_at_deadline'),1):
        trace=[r for r in rows if r['phase']==phase]
        check(len(trace)>=6 and [r['sample'] for r in trace]==list(range(len(trace))),title)
        check(trace[0]['clock_ms']==trace[0]['ton_ms']==0,title)
        first=next(j for j,r in enumerate(trace) if r['ton_ms']==500)
        check(first>=2 and first+4==len(trace),title)
        check(all(a['ton_ms']<=b['ton_ms']<=500 and a['clock_ms']<=b['clock_ms']
                  for a,b in zip(trace,trace[1:])),title)
        check(trace[first-1]['clock_ms']<500<=trace[first]['clock_ms'],title)
        for j,r in enumerate(trace):
            due=j>=first
            valid=(phase in (2,4) and due) or (phase==3 and j>first)
            ready=not (phase==4 and j==first)
            pins=dict(zip(FLAGS+NUM,[int(j>0),int(j>0),1,int(valid),int(due),0,int(ready),1,int(j==0),
                                     41,41,41,1,7,7]))
            if j==0:want=0
            elif not due:want=1
            elif phase==4:want=8
            elif j>first:want=0
            else:want=2 if phase==2 else 4
            capture(r,'TON_'+title,r['clock_ms'],pins,want)
        timers.append(dict(case=title,scans=len(trace),last_before_ms=trace[first-1]['clock_ms'],
                           first_due_ms=trace[first]['clock_ms'],output=trace[first]['signals']))
    check([t['scan'] for t in comparisons]==list(range(len(rows))),'Unaccounted scans or phases')
    return comparisons,dict(sequences=len(set(r['case'] for r in frozen)),vector_scans=len(frozen),
                            timer_scans=len(rows)-len(frozen),checks=len(rows)*4,
                            mismatches=sum(1-r['match'] for r in comparisons),timers=timers)

def report(path,dest):
    records,summary=compare(observed(path))
    with (dest/'comparison.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)
    (dest/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))
    check(not summary['mismatches'],'Output discrepancy. Inspect comparison.csv')

if __name__=='__main__':
    directory=ROOT/'.cache' if sys.argv[1:]==['--new'] else OUT
    report(directory/'observed.csv',directory)

