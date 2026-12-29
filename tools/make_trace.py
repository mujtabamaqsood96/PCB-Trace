"""Generate a separate traceable cell and its SP22 build script from the frozen HMI."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
out=root/'plc/hmi'
src=(out/'Integrated.st').read_text('ascii')
def swap(old,new):
    global src
    assert src.count(old)==1,old
    src=src.replace(old,new)
swap('SortSpeed AT %QD1','SortSpeed')
swap('GateID + 256*SelectedID','GateID + 256*WORD_TO_DINT(Observed)')
swap('ReadyBeam AT %IX0.4','RawReady AT %IX0.4')
swap('END_VAR',"""    FrameID AT %IW2 : WORD;
    MsgNo AT %IW3 : WORD;
    MsgJob AT %IW4 : WORD;
    MsgPocket AT %IB10 : BYTE;
    PageNo AT %IB3 : BYTE;
    PageAck AT %QW3 : WORD;
    PageSlot : WORD;
    MsgRead AT %IW6 : WORD;
    MsgResult AT %IW7 : WORD;
    MsgCode AT %IB11 : BYTE;
    MsgSource AT %IW8 : WORD;
    JobTag AT %IW9 : WORD;
    AckMsg : WORD;
    AckFrame AT %QW2 : WORD;
    Observed : WORD;
    StaleMs : WORD;
    EventCount : WORD;
    JobEcho : WORD;
    Discards : WORD;
    ScanClock : WORD;
    FaultAge : WORD;
    Cause : WORD;
    History : ARRAY[0..63] OF WORD;
    FreshTimer : Standard.TON;
    Fresh, ReadyBeam, HasRead, Conflict, NewPocket, Rejected : BOOL;
    LastMsg, LastFrame, Job, Mark, Slot : WORD;
    LastStep, LastTotal : DINT;
    ReadLabel : STRING(30);
END_VAR

(* FrameID is owned by the physics producer. Reads and repeated frames never refresh it. *)
Fresh := RawReady AND (FrameID<>0) AND ((FrameID>LastFrame) OR
    ((LastFrame>65000) AND (FrameID<500)));
IF Fresh THEN LastFrame:=FrameID; END_IF;
AckFrame:=LastFrame;
FreshTimer(IN:=NOT Fresh,PT:=T#400ms);
ReadyBeam:=RawReady AND (LastFrame<>0) AND NOT FreshTimer.Q;
StaleMs:=TIME_TO_WORD(FreshTimer.ET);
ScanClock:=ScanClock+1;
NewPocket:=FALSE;
Rejected:=FALSE;
Mark:=0;
""")
swap('IF NOT ReadyBeam THEN Alarm := 22;', 'IF NOT ReadyBeam OR (JobTag<>Job) THEN Alarm := 22; FaultAge:=StaleMs;')
swap('AND StartNow AND ReadyBeam AND NOT','AND StartNow AND ReadyBeam AND Fresh AND (JobTag<>0) AND (JobTag<>Job) AND NOT')
swap('    Epoch := Epoch+1;', '''    Epoch := Epoch+1;
    Job:=JobTag; JobEcho:=Job;
    AckMsg:=0; LastMsg:=0; Discards:=0;
    Observed:=0; HasRead:=FALSE; Conflict:=FALSE; FaultAge:=0;''')
swap('            GateID := 40+Pocket;', '''            GateID := 40+Pocket;
            Observed:=0; HasRead:=FALSE; Conflict:=FALSE; NewPocket:=TRUE;
            CandidateID:=0; CandidateRun:=0;''')
start=src.index('(* Test stimulus only.')
end=src.index('RequestNow := FALSE;',start)
src=src[:start]+"""(* Expected order and the camera identity are independent.
   The reader sends a completed inspection message on a later sensor frame.
   Code 3 means contradictory results, code 0 means no candidate. *)
HoldLimit(IN:=State=2,PT:=T#500ms);
IF Fresh AND (State=2) AND NOT NewPocket AND (MsgNo<>0) AND (MsgNo>LastMsg) THEN
    LastMsg:=MsgNo;
    AckMsg:=MsgNo;
    IF (MsgJob=Job) AND (MsgPocket=DINT_TO_WORD(Pocket)) AND (MsgSource=Job)
       AND (MsgResult=DINT_TO_WORD(GateID)) AND (MsgCode<=3) THEN
        Observed:=MsgRead; HasRead:=TRUE;
        CandidateID:=WORD_TO_DINT(MsgResult);
        CandidateRun:=WORD_TO_DINT(MsgSource);
        Conflict:=MsgCode=3;
        MatchCode:=BYTE_TO_DINT(MsgCode);
        LastResult:=CandidateID; LastVerdict:=MatchCode;
    ELSE
        Discards:=Discards+1;
        Rejected:=TRUE;
    END_IF;
END_IF;
Permit(Enabled:=(State=2) AND (HasRead OR HoldLimit.Q), Occupied:=GateEye,
    ReadValid:=HasRead AND (Observed>0), ExpectedID:=GateID, ActualID:=WORD_TO_DINT(Observed),
    ResultValid:=(MatchCode=1) OR (MatchCode=2), ResultID:=CandidateID, ResultCode:=MatchCode,
    RunID:=WORD_TO_DINT(Job), SourceRun:=CandidateRun, TimedOut:=HoldLimit.Q, Disputed:=Conflict,
    ActuatorReady:=NOT (Jam OR CmdJam), LinkHealthy:=ReadyBeam,
    ResetAccepted:=(State=0) AND ResetNow);
"""+src[end:]
swap('IF Permit.Fault THEN','IF Permit.Fault OR NOT GateEye THEN')
swap('IF MatchCode=0 THEN','IF NOT HasRead OR (Observed=0) OR Conflict OR (MatchCode=0) THEN')
swap('            Reason := 10;',"""            IF Conflict THEN Reason:=11;
            ELSIF HasRead AND (Observed=0) THEN Reason:=12;
            ELSE Reason:=10; END_IF;""")
swap('DINT_TO_WORD(21572)','DINT_TO_WORD(21578)')
swap('(* Status and actions',"""(* Capture transitions inside the PLC. One rolling buffer per controller. *)
Cause:=DINT_TO_WORD(Reason);
IF State<>LastStep THEN Mark:=DINT_TO_WORD(State+1); END_IF;
IF NewPocket THEN Mark:=10; END_IF;
IF Rejected THEN Mark:=11; END_IF;
IF RequestNow AND (State=3) AND (LastStep=2) THEN
    IF ToReview THEN Mark:=13; ELSE Mark:=12; END_IF;
END_IF;
IF (Passed+Reviewed)>LastTotal THEN Mark:=14; END_IF;
IF (State=5) AND (LastStep<>5) THEN Mark:=DINT_TO_WORD(Alarm); END_IF;
IF ResetDenied THEN Mark:=25; END_IF;
IF Mark<>0 THEN
    Slot:=(EventCount MOD 16)*4;
    History[Slot]:=ScanClock;
    History[Slot+1]:=Mark;
    History[Slot+2]:=DINT_TO_WORD(GateID);
    History[Slot+3]:=Observed;
    EventCount:=EventCount+1;
END_IF;
LastStep:=State; LastTotal:=Passed+Reviewed;
(* Page zero is the running image. Pages 2..17 read the ring without advancing the frame. *)
PageAck:=SHL(BYTE_TO_WORD(PageNo),8) OR (AckMsg AND 255);
IF PageNo=1 THEN
    Telemetry5:=JobEcho; Telemetry6:=Discards; Telemetry7:=AckMsg;
    Telemetry8:=FaultAge; Telemetry9:=EventCount;
ELSIF (PageNo>=2) AND (PageNo<=17) THEN
    PageSlot:=(BYTE_TO_WORD(PageNo)-2)*4;
    Telemetry5:=History[PageSlot]; Telemetry6:=History[PageSlot+1];
    Telemetry7:=History[PageSlot+2]; Telemetry8:=History[PageSlot+3];
    Telemetry9:=EventCount;
END_IF;
ReadLabel:=Standard.CONCAT('Reader ID   ',WORD_TO_STRING(Observed));
(* Status and actions""")
swap("IF LastVerdict=1 THEN ResultCode:=' PASS'; ELSE ResultCode:=' FAIL'; END_IF;",
     "CASE LastVerdict OF 1: ResultCode:=' PASS'; 2: ResultCode:=' FAIL'; 3: ResultCode:=' DISPUTE'; ELSE ResultCode:=' NONE'; END_CASE;")
swap("20: AlarmText:='20   SEQUENCE FAULT';","20: AlarmText:='20   ID / SEQUENCE';")
swap("22: AlarmText:='22   READY LOST';","22: AlarmText:='22   INPUT STALE';")
swap('IF Fresh AND (State=2) AND NOT NewPocket AND (MsgNo<>0) AND (MsgNo>LastMsg) THEN',
     'IF Fresh AND (MsgNo<>0) AND (MsgNo>LastMsg) THEN')
swap('IF (MsgJob=Job)', 'IF (State=2) AND NOT NewPocket AND (MsgJob=Job)')
# Operator Start is edge-triggered. Keep the request until a fresh frame arrives.
swap('StartNow := (StartKey OR (CmdStart OR UIStart)) AND NOT LastStart;',
     '''IF UIStart AND ReadyBeam AND ((State=0) OR (State=6)) THEN PendingStart:=TRUE; END_IF;
IF NOT ReadyBeam OR UIStop OR CmdStop OR StopKey OR (State=5) THEN PendingStart:=FALSE; END_IF;
StartNow := ((StartKey OR CmdStart) AND NOT LastStart) OR (PendingStart AND Fresh);
IF Fresh THEN PendingStart:=FALSE; END_IF;''')
swap('Fresh, ReadyBeam, HasRead','PendingStart, Fresh, ReadyBeam, HasRead')
swap('LockStart := Blocked OR','LockStart := (JobTag=0) OR (JobTag=Job) OR Blocked OR')
(out/'Trace.st').write_text(src,'ascii')
s=(root/'tools/build_hmi.py').read_text('ascii')
s=s.replace("mode='Training' if training else 'External'","mode='Trace'").replace('make(True)\nmake(False)','make(False)')
s=s.replace("        prg=[",'''        mb=p.find('ModbusServer',True)[0]
        for c in mb.connectors:
            for param in c.host_parameters:
                if param.id==3:param.value='10'
                if param.id in (3,4,1000,2000):say('Map',param.name,param.value if param.id<10 else param.type_string)
        fb=a.create_pou('FB_ReleasePermission',PouType.FunctionBlock)
        block=open(os.path.join(root,'plc','ReleasePermission.st')).read()
        decl,body=block.rsplit('END_VAR',1)
        fb.textual_declaration.replace(decl+'END_VAR')
        fb.textual_implementation.replace(body.split('END_FUNCTION_BLOCK')[0])
        prg=[''')
s=s.replace('SYNTHETIC IDs  -  INFERRED FROM ORDER','GATE EXPECTATION  +  INDEPENDENT READER')
s=s.replace("box(20,628,1060,44,'LOCAL SIMULATION ONLY     /     Ready input is a permissive. Check the OIP connection before operation.',navy,white,15)", """bind(20,628,260,44,'ReadLabel',navy,'82DDCC',16)
            bind(280,628,270,44,'StaleMs',navy,white,16,'Frame age %d ms')
            bind(550,628,265,44,'Discards',navy,white,16,'Discarded %d')
            bind(815,628,265,44,'EventCount',navy,white,16,'PLC events %d')""")
(root/'.cache').mkdir(exist_ok=True)
(root/'.cache/build_trace.py').write_text(s,encoding='ascii')

