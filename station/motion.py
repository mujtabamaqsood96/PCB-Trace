"""Reconstruct positions from the archived commands using OIP headless.

Only the previous actuator word and the next step number drive physics.
The sensor words, counts, and image readings are held back for validation.
"""
import csv
import json
import os
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

from .history import ROOT, ARCHIVE

TRACK = ROOT/'evidence/trace/motion.csv'
WATCH = 'GateEye EntryEye PassEye ReviewEye ReadyBeam PassDone ReviewDone'.split()
FIELDS = 'case sample step body x y z'.split()


def rows():
    for line in ARCHIVE.read_text().splitlines():
        row=json.loads(line)
        if 'q' in row:
            yield row


def reconstruct():
    exe=Path(os.environ['LOCALAPPDATA'])/'Programs/open-industry-project/oip-headless.exe'
    base=[exe,'--project',ROOT/'scene/PCB-Check.oip','--program',ROOT/'tools/cell_wire.st']
    for name in WATCH:
        base+=['--watch',name]
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'state.json'
        for r in rows():
            if not r['n']:
                step=word=previous=0
                history=[]
            if r['step']>step:
                for bit,tag in enumerate(('Motor','ReverseMove','Turn','Spawn')):
                    if (word^previous)&(1<<bit):
                        value=str(bool(word&(1<<bit))).lower()
                        history+=['--input',f'{step+1}:{tag}={value}']
                step,previous=r['step'],word
                cmd=base+history+['--steps',str(step),'--state',path]
                result=json.loads(subprocess.check_output(cmd,timeout=10))
                state=json.loads(path.read_text())
            tags=result['watch']
            mask=sum(int(tags[name])<<i for i,name in enumerate(WATCH[:5]))
            if mask!=r['hr'][0] or [tags[k] for k in WATCH[-2:]]!=r['bins']:
                raise ValueError(('Sensor or bin mismatch',r['scenario'],step))
            xyz=state['poses']
            n=len(xyz)//7
            # In this OIP build the leading motion entries carry packed uint32
            # body keys. Treat this as a build-specific observation.
            ids=[struct.unpack('<I',struct.pack('<f',v))[0] for v in state['motion'][:n]]
            if len(xyz)!=7*n or len(set(ids))!=n or not all(1<=k<=4 for k in ids):
                raise ValueError(('Check OIP state format',step,ids))
            for i,body in enumerate(ids):
                yield [r['scenario'],r['n'],step,body,*[round(v,5) for v in xyz[i*7:i*7+3]]]
            word=r['q'][0]&15


def save(path):
    data=list(reconstruct())
    with path.open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(FIELDS)
        w.writerows(data)
    return len(data)


if __name__=='__main__':
    path=ROOT/'.cache/motion.csv'
    path.parent.mkdir(exist_ok=True)
    print('Replayed',save(path),'carrier observations into',path)

