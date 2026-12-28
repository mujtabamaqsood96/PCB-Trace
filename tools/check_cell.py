"""Repeatable OIP mechanical acceptance tests. Uses OIP's embedded ST interpreter."""
from pathlib import Path
import os, subprocess, json, csv, tempfile
ROOT=Path(__file__).resolve().parents[1]
engine=Path(os.environ['LOCALAPPDATA'])/'Programs/open-industry-project/oip-headless.exe'
project=ROOT/'scene/PCB-Check.oip'
dest=ROOT/'evidence/oip'
dest.mkdir(parents=True,exist_ok=True)
tags='Epoch Entries EntryEye GateEye PassEye ReviewEye State GateID LastResult LastVerdict SelectedID WaitMs Decisions SortSpeed Convey Feed Passed Reviewed PassDone ReviewDone Alarm Acked Checked Denials Removed'.split()
def replay(name,steps,keys=(),guard=False):
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        state=Path(tmp)/'state.json'
        for end in steps:
            args=[engine,'--project',project.with_name('PCB-Guarded.oip') if guard else project,'--steps',str(end),'--state',state]
            if guard:args+=['--watch','Spawned']
            for t,k in keys:
                if t<=end:args+=['--use',f'{t}:pt_{k}']
            for k in tags:args+=['--watch',k]
            out=json.loads(subprocess.check_output(args))
            world=json.loads(state.read_text())
            row=dict(step=end,empty=not world['poses'],**out['watch'])
            rows.append(row)
        with (dest/(name+'.csv')).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    return rows
def check():
    a=replay('two-incidents',[1,80,160,235,250,270,290,320,405,425,515,590,675,710,730,790,850,875,950,1500])
    assert [(x['GateID'],x['SelectedID'],x['WaitMs'],x['SortSpeed']>0) for x in [a[5],a[8],a[13],a[16]]]==[(41,41,300,False),(42,42,0,True),(43,43,300,True),(44,44,0,True)]
    x=a[-1]
    assert x['State']==6 and x['empty'] and x['Passed']==x['PassDone']==3 and x['Reviewed']==x['ReviewDone']==1
    jam=replay('jam',[100,240,270,310,360,390,450,650],[(90,13),(260,11),(350,14),(370,16),(400,11)])
    x=jam[-1]
    assert x['Alarm']==21 and x['Acked'] and x['GateEye'] and x['Denials']==1 and x['Epoch']==1
    assert all(y['Decisions']==1 and y['SortSpeed']==0 and y['PassDone']==y['ReviewDone']==0 for y in jam[2:])
    r=replay('stop-recovery',[920,980,1030,1100,1160,2200],[(880,12),(945,14),(1000,15),(1060,16),(1140,11)])
    assert r[0]['empty'] and r[0]['Alarm']==24 and r[1]['Acked'] and r[2]['Checked']
    assert r[3]['State']==0 and not r[3]['Convey'] and not r[3]['Feed'] and r[3]['SortSpeed']==0
    assert r[4]['Epoch']==2 and r[5]['State']==6 and r[5]['PassDone']==6 and r[5]['ReviewDone']==2
    # Deliberately violate the manual check. An item can be invisible before the entry eye.
    blind=replay('invalid-clearance',[70,155,1620],[(5,12),(80,14),(110,15),(145,16),(195,11)])
    assert not blind[0]['empty'] and not blind[0]['EntryEye'] and blind[0]['Entries']==0
    print('Routing, blocked stroke, reset denial and empty-line restart passed.')
    print('Invalid clearance demonstration, confirmed exits vs collected:',blind[-1]['Passed']+blind[-1]['Reviewed'],blind[-1]['PassDone']+blind[-1]['ReviewDone'])
    x=replay('protected-clearance',[70,155,1620],[(5,12),(80,14),(110,15),(145,16),(195,11)],True)[-1]
    assert x['State']==5 and x['Denials']==1 and x['Epoch']==1 and x['Spawned']==1
    x=replay('protected-restart',[1100,2200],[(880,12),(945,14),(1000,15),(1060,16),(1140,11)],True)[-1]
    assert x['State']==6 and x['Spawned']==8 and x['PassDone']==6 and x['ReviewDone']==2
    print('Offline inventory interlock blocked false clearance and allowed a verified empty restart.')
if __name__=='__main__':check()

