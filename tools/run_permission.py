# encoding: utf-8
"""SP22 ScriptEngine. Instrument the integrated project's actual function block in IDE simulation."""
from scriptengine import *
import os, time, csv, traceback
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dest=os.path.join(root,'evidence','advanced')
cache=os.path.join(root,'.cache')
if not os.path.isdir(cache):os.makedirs(cache)
f=open(os.path.join(cache,'permission.log'),'w')
def log(*args):
    f.write(' '.join(str(x) for x in args)+'\n')
    f.flush()
flags='Enabled Occupied ReadValid ResultValid TimedOut Disputed ActuatorReady LinkHealthy ResetAccepted'.split()
fields='ExpectedID ActualID ResultID ResultCode RunID SourceRun'.split()
def generate(rows):
    # Only physical inputs, IDs and scan index are compiled into the stimulus.
    dec="""PROGRAM PLC_PRG
VAR
    DUT : FB_ReleasePermission;
    LimitTimer, WallTimer : Standard.TON;
    Mask, Signals : WORD;
    IndexNo, PhaseNo, SampleNo, ExtraScans, Elapsed, WallMs : DINT;
    ExpectedID, ActualID, ResultID, ResultCode, RunID, SourceRun : DINT;
    Records : ARRAY[0..799] OF STRING(110);
    RecordText : STRING(110);
    Finished : BOOL;
END_VAR"""
    lines=['IF NOT Finished THEN','IF IndexNo < '+str(len(rows))+' THEN','CASE IndexNo OF']
    for i,row in enumerate(rows):
        bits=sum(int(row[k])<<j for j,k in enumerate(flags))
        lines.append(str(i)+': Mask:='+str(bits)+'; '+' '.join(k+':='+str(int(row[k]))+';' for k in fields))
    lines+=['END_CASE;',"""ELSE
    (* Four independent, real-time TON runs. Sample zero clears and rearms the block. *)
    IF PhaseNo=0 THEN PhaseNo:=1; END_IF;
    LimitTimer(IN:=SampleNo>0, PT:=T#500ms);
    WallTimer(IN:=SampleNo>0, PT:=T#1h);
    Elapsed:=TIME_TO_DINT(LimitTimer.ET);
    WallMs:=TIME_TO_DINT(WallTimer.ET);
    ExpectedID:=41; ActualID:=41; ResultID:=41; ResultCode:=1; RunID:=7; SourceRun:=7;
    Mask:=0;
    Mask.0:=SampleNo>0; Mask.1:=SampleNo>0; Mask.2:=TRUE;
    Mask.4:=LimitTimer.Q; Mask.6:=TRUE; Mask.7:=TRUE; Mask.8:=SampleNo=0;
    CASE PhaseNo OF
        1: Mask.3:=FALSE;
        2: Mask.3:=LimitTimer.Q;
        3: Mask.3:=ExtraScans>0;
        4: Mask.3:=LimitTimer.Q; Mask.6:=NOT (LimitTimer.Q AND (ExtraScans=0));
    END_CASE;
END_IF;
DUT("""+', '.join(k+':=Mask.'+str(i) for i,k in enumerate(flags))+', '+', '.join(k+':='+k for k in fields)+""");
Signals:=0;
Signals.0:=DUT.Hold; Signals.1:=DUT.Release;
Signals.2:=DUT.Review; Signals.3:=DUT.Fault;
RecordText:=DINT_TO_STRING(IndexNo);"""]
    for expr in ['PhaseNo','SampleNo','WORD_TO_DINT(Mask)']+fields+['WORD_TO_DINT(Signals)','Elapsed','WallMs']:
        lines.append("RecordText:=Standard.CONCAT(Standard.CONCAT(RecordText,','),DINT_TO_STRING("+expr+"));")
    lines+=["""Records[IndexNo]:=RecordText;
IndexNo:=IndexNo+1;
IF PhaseNo>0 THEN
    SampleNo:=SampleNo+1;
    IF LimitTimer.Q THEN ExtraScans:=ExtraScans+1; END_IF;
    IF ExtraScans=4 THEN
        PhaseNo:=PhaseNo+1; SampleNo:=0; ExtraScans:=0;
    END_IF;
END_IF;
Finished:=(PhaseNo>4) OR (IndexNo>=800);
END_IF;"""]
    return dec,'\n'.join(lines)
def run():
    with open(os.path.join(dest,'vectors.csv'),'rb') as inp: rows=list(csv.DictReader(inp))
    if not 0<len(rows)<550:raise ValueError('Unsupported number of scans')
    p=projects.open(os.path.join(root,'plc','hmi','PCB-HMI-Integrated.project'))
    dev=p.find('Device',True)[0]
    p.find('Ethernet',True)[0].remove()
    dev.set_simulation_mode(True)
    if not dev.get_simulation_mode():raise RuntimeError('IDE simulation required')
    a=p.active_application
    fb=p.find('FB_ReleasePermission',True)[0]
    def clean(s):return ''.join(s.split())
    text=open(os.path.join(root,'plc','ReleasePermission.st')).read().split('END_FUNCTION_BLOCK')[0]
    if clean(fb.textual_declaration.text+fb.textual_implementation.text)!=clean(text):
        raise RuntimeError('The compiled block differs from the published ST')
    log('FB_ReleasePermission source matches integrated project')
    prg=p.find('PLC_PRG',True)[0]
    dec,body=generate(rows)
    prg.textual_declaration.replace(dec)
    prg.textual_implementation.replace(body)
    p.save_as(os.path.join(cache,'Permission-Simulation-'+str(int(time.time()))+'.project'))
    log('IDE simulation',dev.get_simulation_mode(),'task',p.find('MainTask',True)[0].interval)
    a.build()
    for cat in system.get_message_categories():
        for m in system.get_messages(cat):log(m)
    if not dev.get_simulation_mode():raise RuntimeError('Simulation required')
    oa=online.create_online_application(a)
    def read(k):return oa.read_value('PLC_PRG.'+k).split('#')[-1].strip("'")
    oa.login(OnlineChangeOption.Try,False)
    try:
        oa.start()
        t=time.time()
        while read('Finished').upper()!='TRUE':
            if time.time()-t>65:raise RuntimeError('Test timeout')
            system.delay(500)
        n=int(read('IndexNo'))
        log('Captured',n,'rows in',round(time.time()-t,3),'s')
        if n>=800:raise RuntimeError('Buffer exhausted')
        with open(os.path.join(cache,'observed.csv'),'w') as out:
            out.write('scan,phase,sample,mask,ExpectedID,ActualID,ResultID,ResultCode,RunID,SourceRun,signals,ton_ms,clock_ms\n')
            for i in range(n):
                rec=read('Records['+str(i)+']')
                if i%100==0:log('Sample',rec)
                if int(rec.split(',')[0])!=i:raise RuntimeError('Sample index mismatch')
                out.write(rec+'\n')
        log('Acquisition complete')
    finally:
        oa.stop()
        oa.logout()
        p.close()
try:run()
except:
    log(traceback.format_exc())
    raise
finally:f.close()
