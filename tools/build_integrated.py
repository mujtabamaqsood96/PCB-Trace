# encoding: utf-8
"""CODESYS ScriptEngine. Create a separate project, keeping R1.3 intact."""
from scriptengine import *
import os, traceback
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
folder=os.path.join(root,'plc','hmi')
cache=os.path.join(root,'.cache')
if not os.path.isdir(cache):os.makedirs(cache)
target=os.path.join(folder,'PCB-HMI-Integrated.project')
if os.path.exists(target):raise IOError('Rebuild in a copy without the previous Integrated binary')
f=open(os.path.join(cache,'integrated-build.log'),'w')
def log(*args):
    f.write(' '.join(str(x) for x in args)+'\n')
    f.flush()
def build():
    p=projects.open(os.path.join(folder,'PCB-HMI-Commissioning.project'))
    a=p.active_application
    assert not p.find('Device',True)[0].get_simulation_mode()
    fb=a.create_pou('FB_ReleasePermission',PouType.FunctionBlock)
    src=open(os.path.join(root,'plc','ReleasePermission.st')).read()
    decl,body=src.rsplit('END_VAR',1)
    fb.textual_declaration.replace(decl+'END_VAR')
    fb.textual_implementation.replace(body.split('END_FUNCTION_BLOCK')[0])
    prg=p.find('PLC_PRG',True)[0]
    src=open(os.path.join(folder,'Commissioning.st')).read()
    def replace(old,new):
        if src.count(old)!=1:raise ValueError(old)
        return src.replace(old,new)
    src=replace('END_VAR','    Permit : FB_ReleasePermission;\n    CandidateID, CandidateRun : DINT;\nEND_VAR')
    src=replace('IF MessageID=GateID THEN MatchCode := Verdict; END_IF;', '''IF MessageID=GateID THEN
        MatchCode := Verdict; CandidateID := MessageID; CandidateRun := Epoch;
    END_IF;''')
    src=replace('IF ((GateID=42) AND Have42) OR ((GateID=44) AND Have44) THEN MatchCode := 1; END_IF;',
                '''IF ((GateID=42) AND Have42) OR ((GateID=44) AND Have44) THEN
        MatchCode := 1; CandidateID := GateID; CandidateRun := Epoch;
    END_IF;''')
    src=replace('RequestNow := FALSE;', '''(* Synthetic ID from ordered fixture. There is no independent barcode reader. *)
Permit(Enabled:=State=2, Occupied:=GateEye, ReadValid:=GateID>0,
       ExpectedID:=Pocket+40, ActualID:=GateID, ResultValid:=MatchCode<>0,
       ResultID:=CandidateID, ResultCode:=MatchCode, RunID:=Epoch, SourceRun:=CandidateRun,
       TimedOut:=HoldLimit.Q, Disputed:=FALSE, ActuatorReady:=NOT (Jam OR CmdJam),
       LinkHealthy:=ReadyBeam, ResetAccepted:=(State=0) AND ResetNow);
RequestNow := FALSE;''')
    src=replace('''IF NOT GateEye THEN Alarm := 20; State := 5;
    ELSIF (MatchCode<>0) OR HoldLimit.Q THEN RequestNow := TRUE;''',
                '''IF Permit.Fault THEN
        IF Jam OR CmdJam THEN Alarm:=21; ELSE Alarm:=20; END_IF;
        State:=5;
    ELSIF Permit.Release OR Permit.Review THEN RequestNow := TRUE;''')
    src=replace('ToReview := MatchCode=2;', 'ToReview := Permit.Review;')
    src=replace('DINT_TO_WORD(21571)','DINT_TO_WORD(21572)')
    dec,impl=src.split('END_VAR')
    prg.textual_declaration.replace(dec+'END_VAR')
    prg.textual_implementation.replace(impl.split('END_PROGRAM')[0])
    with open(os.path.join(folder,'Integrated.st'),'w') as out:out.write(src)
    p.save_as(os.path.join(cache,'candidate.project'))
    a.build()
    for cat in system.get_message_categories():
        for m in system.get_messages(cat):log(m)
    a.create_boot_application(os.path.join(cache,'integrated.app'),False,False)
    for cat in system.get_message_categories():
        for m in system.get_messages(cat):log(m)
    p.save_as(target)
    p.close()
    log('Complete')
try:build()
except:
    log(traceback.format_exc())
    raise
finally:f.close()
