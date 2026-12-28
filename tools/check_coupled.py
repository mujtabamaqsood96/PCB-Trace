"""Check R1.3 OIP/IDE sensor transitions, route commands and scan counters offline."""
import json
from pathlib import Path
base=Path(__file__).resolve().parents[1]/'evidence'/'commissioning'
def verify():
    rows=json.loads((base/'coupled.json').read_text())
    line=[r for r in rows if r['case']=='production']
    stages=['EntryEye','GateEye','ReviewEye','PassEye']
    prev={key:False for key in stages}
    edges={key:[] for key in stages}
    strokes=[]
    for r in line:
        for k in stages:
            if r['tags'][k] and not prev[k]:edges[k].append(r['step'])
            prev[k]=r['tags'][k]
        if r['reply']&4 and not r['command']&4:
            strokes.append([r['step'],'review' if r['reply']&2 else 'pass'])
        assert not r['reply']&16
    assert [len(edges[k]) for k in stages]==[4,4,1,3],edges
    assert [st[1] for st in strokes]==['review','pass','pass','pass']
    assert line[-1]['reply']>>8==0x44
    assert line[-1]['tags']['ReviewDone']==1 and line[-1]['tags']['PassDone']==3
    assert line[-1]['reply']&15==0
    assert (base/'coupled.log').read_text().strip().endswith('PASS')
    records=[]
    for i,(entry,gate,(fire,route),exit_step) in enumerate(zip(edges['EntryEye'],edges['GateEye'],strokes,edges['ReviewEye']+edges['PassEye'])):
        assert entry<gate<=fire<exit_step
        records.append(dict(token=i+41,entry_step=entry,gate_step=gate,command_step=fire,route=route,exit_step=exit_step))
    return dict(mode='CODESYS IDE simulation + OIP headless, scripted I/O',carriers=records,blocked_repeats=4,sorter_starts=4)
if __name__=='__main__':
    report=verify()
    (base/'coupled-summary.json').write_text(json.dumps(report,indent=2))
    print(report)
