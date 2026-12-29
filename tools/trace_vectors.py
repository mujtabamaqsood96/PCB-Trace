# encoding: utf-8
"""SP22 ScriptEngine. Exercise the complete Trace program, changing only I/O and test instrumentation."""
from scriptengine import *
import os, csv, time, traceback, re
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cache=os.path.join(root,'.cache')
folder=os.path.join(root,'plc','hmi')
log=open(os.path.join(cache,'vectors.log'),'w')
def note(*args):
    log.write(' '.join(str(x) for x in args)+'\n')
    log.flush()
def check(p,name,src):
    block=p.find(name,True)[0]
    if ''.join((block.textual_declaration.text+block.textual_implementation.text).split())!=''.join(src.split()):
        raise RuntimeError('Source mismatch '+name)
    note('Source matched',name)
    return block
def run():
    with open(os.path.join(root,'evidence','trace','inputs.csv'),'rb') as f:
        inputs=list(csv.DictReader(f))
    if len(inputs)!=60:raise ValueError('Expected 60 inputs')
    p=projects.open(os.path.join(folder,'PCB-HMI-Trace.project'))
    dev=p.find('Device',True)[0]
    dev.set_simulation_mode(True)
    if not dev.get_simulation_mode():raise RuntimeError('Simulation only')
    p.find('Ethernet',True)[0].remove()
    check(p,'FB_ReleasePermission',open(os.path.join(root,'plc','ReleasePermission.st')).read().split('END_FUNCTION_BLOCK')[0])
    src=open(os.path.join(folder,'Trace.st')).read().split('END_PROGRAM')[0]
    prg=check(p,'PLC_PRG',src)
    dec,body=src.split('END_VAR')
    dec=re.sub(r' AT %[IQ][XWB]\d+(?:\.\d+)?','',dec)+"""
    Ordered : FB_ReleasePermission;
    Trial, Stage : DINT;
    Finished : BOOL;
    Records : ARRAY[0..70] OF STRING(110);
    Rec : STRING(110);
END_VAR"""
    stimuli="""
IF NOT Finished THEN
RawReady:=TRUE;
CmdStart:=Stage=1; EntryEye:=Stage=2; GateEye:=(Stage>=3) AND (Stage<100);
CmdStop:=Stage=100; CmdAck:=Stage=101; CmdConfirm:=Stage=102; CmdReset:=Stage=103;
IF (Stage<4) OR (Trial<>60) OR (Stage>=100) THEN FrameID:=FrameID+1; END_IF;
JobTag:=DINT_TO_WORD(Trial+1);
MsgNo:=0; MsgJob:=JobTag; MsgSource:=JobTag; MsgPocket:=1; MsgResult:=41;
MsgRead:=41; MsgCode:=1;
IF (Stage>=4) AND (Stage<100) THEN
    MsgNo:=1;
    CASE Trial OF
"""
    for i,row in enumerate(inputs):
        stimuli+=str(i)+': MsgRead:='+str(int(row['observed']))+'; MsgCode:='+str(int(row['code']))+';\n'
    stimuli+="""
    60: MsgNo:=0;
    61: MsgSource:=JobTag-1;
    62: MsgPocket:=2;
    63: MsgResult:=42;
    64: MsgCode:=3;
    65: MsgCode:=2;
    66: IF Stage=4 THEN MsgJob:=JobTag-1; ELSE MsgNo:=2; END_IF;
    67: IF Stage=4 THEN MsgJob:=JobTag-1; END_IF;
    68: GateEye:=FALSE;
    69: CmdJam:=TRUE;
    END_CASE;
END_IF;
"""
    cols='trial state alarm gate observed reason strokes pass_cmd review_cmd discarded age_ms wait_ms event scan ack order_release'.split()
    record="""
(* Paired comparison in the 60 image trials. The separate block assumes order.
   It does not control the plant or supply any inputs to the tested controller. *)
Ordered(Enabled:=(Trial<60) AND (Stage=4), Occupied:=GateEye, ReadValid:=TRUE,
    ExpectedID:=41, ActualID:=41, ResultValid:=TRUE, ResultID:=41,
    ResultCode:=BYTE_TO_DINT(MsgCode), RunID:=1, SourceRun:=1, TimedOut:=FALSE,
    Disputed:=FALSE, ActuatorReady:=TRUE, LinkHealthy:=TRUE, ResetAccepted:=FALSE);
IF (Stage>=4) AND (Stage<100) AND ((State=3) OR (State=5)) THEN
    Rec:=DINT_TO_STRING(Trial);
"""
    for expr in ['State','Alarm','GateID','WORD_TO_DINT(Observed)','Reason','StrokeCount','BOOL_TO_DINT(SortRun AND NOT ToReview)','BOOL_TO_DINT(SortRun AND ToReview)','WORD_TO_DINT(Discards)','WORD_TO_DINT(FaultAge)','WaitMs','WORD_TO_DINT(Mark)','WORD_TO_DINT(ScanClock)','WORD_TO_DINT(AckMsg)']:
        record+="    Rec:=Standard.CONCAT(Standard.CONCAT(Rec,','),DINT_TO_STRING("+expr+"));\n"
    record+="""
    Rec:=Standard.CONCAT(Standard.CONCAT(Rec,','),DINT_TO_STRING(BOOL_TO_DINT(Ordered.Release)));
    Records[Trial]:=Rec;
    Stage:=100;
ELSIF Stage=104 THEN
    Trial:=Trial+1; Stage:=0;
    Finished:=Trial>=70;
ELSE
    Stage:=Stage+1;
END_IF;
END_IF;
"""
    prg.textual_declaration.replace(dec)
    prg.textual_implementation.replace(stimuli+body+record)
    p.save_as(os.path.join(cache,'Vector-'+str(int(time.time()))+'.project'))
    a=p.active_application
    a.build()
    for cat in system.get_message_categories():
        for m in system.get_messages(cat):note(m)
    if not dev.get_simulation_mode():raise RuntimeError('Simulation only')
    oa=online.create_online_application(a)
    def get(k):return oa.read_value('PLC_PRG.'+k).split('#')[-1].strip("'")
    oa.login(OnlineChangeOption.Try,False)
    try:
        oa.start()
        start=time.time()
        while get('Finished').upper()!='TRUE':
            if time.time()-start>55:raise RuntimeError(('timeout',get('Trial'),get('Stage'),get('State')))
            system.delay(500)
        with open(os.path.join(cache,'trace-plc.csv'),'w') as f:
            f.write(','.join(cols)+'\n')
            for i in range(70):
                row=get('Records['+str(i)+']')
                if int(row.split(',')[0])!=i:raise ValueError(row)
                f.write(row+'\n')
        note('Complete',get('Trial'),'cases')
    finally:
        oa.stop()
        oa.logout()
        p.close()
try:run()
except:
    note(traceback.format_exc())
    raise
finally:log.close()
