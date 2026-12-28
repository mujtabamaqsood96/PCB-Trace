"""Independent requirements and policy C fixtures. The PLC never receives expected outputs."""
from pathlib import Path
import csv, sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cell import board,simulate
OUT=ROOT/'evidence/advanced'
FLAGS='Enabled Occupied ReadValid ResultValid TimedOut Disputed ActuatorReady LinkHealthy ResetAccepted'.split()
NUM='ExpectedID ActualID ResultID ResultCode RunID SourceRun'.split()
CHANNELS='Hold Release Review Fault'.split()
LABEL={'-':0,'H':1,'P':2,'R':4,'F':8}
DEFAULT=dict(zip(FLAGS+NUM,[1,1,1,1,0,0,1,1,0,41,41,41,1,7,7]))
CLEAR=dict(Enabled=0,Occupied=0,ResultValid=0,ResetAccepted=1)

def generate():
    rows=[]
    def tick(case,ms,expect,**pins):
        rows.append(dict(scan=len(rows),case=case,ms=ms,**{**DEFAULT,**pins},expected=LABEL[expect]))
    def begin(case):
        tick(case,-1,'-',**CLEAR)
    # Project the reference model onto gate scans, including attempts after commitment.
    for code in ('PASS','FAIL'):
        for delay in (10,60,61,65,69,70,71,72):
            case='model_'+code.lower()+'_'+str(delay)
            begin(case)
            events=simulate([board(41,delay=delay,verdict=code)])
            gate=next(e['t'] for e in events if e['event']=='gate')
            decision=next(e for e in events if e['event']=='decision')
            for i in range(13):
                now=gate+i
                want='H' if now<decision['t'] else '-' if now>decision['t'] else decision['route'][0]
                valid=now>=delay
                tick(case,50*i,want,ResultValid=int(valid),ResultID=41 if valid else 0,
                     ResultCode=(1 if code=='PASS' else 2) if valid else 0,TimedOut=int(i>=10))
    for case,pins,want in [
        ('wrong_reader',dict(ActualID=42),'F'),('unreadable',dict(ReadValid=0,ActualID=0),'R'),
        ('invalid_token',dict(ExpectedID=0,ActualID=0,ResultID=0),'F'),
        ('dispute_pass',dict(Disputed=1),'R'),('dispute_fail',dict(Disputed=1,ResultCode=2),'R'),
        ('unknown_verdict',dict(ResultCode=3),'R'),('gate_lost',dict(Occupied=0),'F'),
        ('invalid_run',dict(RunID=0,SourceRun=0),'F'),('not_armed',dict(Enabled=0),'-'),
        ('dispute_at_limit',dict(TimedOut=1,Disputed=1),'R')]:
        begin(case)
        tick(case,0,want,**pins)
        tick(case,20,'F' if want=='F' else '-',**({} if want!='-' else pins))
    for case,pins in [('old_epoch',dict(SourceRun=6)),('wrong_result',dict(ResultID=42)),
                      ('missing',dict(ResultValid=0))]:
        begin(case)
        for ms,out in [(0,'H'),(499,'H'),(500,'R')]:
            tick(case,ms,out,TimedOut=int(ms>=500),**pins)
        tick(case,501,'-',TimedOut=1)
        begin(case+'_corrected')
        tick(case+'_corrected',0,'H',**pins)
        tick(case+'_corrected',500,'P',TimedOut=1)
        tick(case+'_corrected',501,'-',TimedOut=1)
    for ms in (499,500,501):
        case='pass_at_'+str(ms)
        begin(case)
        tick(case,0,'H',ResultValid=0)
        if ms>500:tick(case,500,'R',ResultValid=0,TimedOut=1)
        tick(case,ms,'P' if ms<=500 else '-',TimedOut=int(ms>=500))
        tick(case,ms+1,'-',TimedOut=1)
    for pin in ('ActuatorReady','LinkHealthy'):
        for when,first in [('hold','H'),('committed','P')]:
            case=pin+'_'+when
            begin(case)
            tick(case,0,first,ResultValid=int(first=='P'))
            tick(case,20,'F',**{pin:0})
            tick(case,40,'F')
            tick(case,60,'F',ResetAccepted=1)
            tick(case,80,'F',**{**CLEAR,pin:0})
            tick(case,100,'F',Enabled=0,Occupied=0)
            tick(case,120,'-',**CLEAR)
            tick(case,140,'-',Enabled=0)
            tick(case,160,'H',RunID=8,SourceRun=7)
            tick(case,180,'P',RunID=8,SourceRun=8)
            tick(case,200,'-',RunID=8,SourceRun=8)
    begin('two_pockets')
    tick('two_pockets',0,'P')
    tick('two_pockets',20,'-',ResultCode=2)
    tick('two_pockets',40,'-',Enabled=0,Occupied=0)
    tick('two_pockets',60,'H',ExpectedID=42,ActualID=42)
    tick('two_pockets',80,'R',ExpectedID=42,ActualID=42,ResultID=42,ResultCode=2)
    return rows

def save():
    rows=generate()
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'vectors.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    print(len(rows),'ticks',len(set(r['case'] for r in rows)),'sequences')
if __name__=='__main__':save()
