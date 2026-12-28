"""Generate a local HMI integration and a separate input simulator from the verified PLC text."""
from pathlib import Path
import re
folder=Path(__file__).resolve().parents[1]/'plc'
out=folder/'hmi'
out.mkdir(exist_ok=True)
base=(folder/'PLC_PRG.st').read_text(encoding='ascii')
declarations,body=base.split('END_VAR')
body=body.split('END_PROGRAM')[0]
for key in ['Start','Ack','Confirm','Reset','Stop']:
    body=re.sub(r'\bCmd'+key+r'\b','(Cmd'+key+' OR UI'+key+')',body)

variables="""    UIStart, UIAck, UIConfirm, UIReset, UIStop : BOOL;
    LockStart, LockStop, LockAck, LockCheck, LockReset, Blocked, Running : BOOL;
    ModeText, LinkText, GateText, ResultText, RouteText, BeltText, FeedText, SortText : STRING(40);
    AlarmText, NextStep, EventOne, EventTwo, EventThree, NewEvent : STRING(110);
    InText, GateBeamText, GoodText, RejectText, ResultCode : STRING(20);
    StateColor, LinkColor, AlarmColor, RouteColor, Beam1, Beam2, Beam3, Beam4 : DWORD;
    PrevState, PrevAlarm, PrevBatch, PrevDecisions, PrevExit, LogSeq : DINT;
    PrevCheck, PrevAck : BOOL;
    BatchTimer : Standard.TON;
    ElapsedSec, CompletedCount, PendingCount : DINT;
    LastID : DINT;
    LastRoute : STRING(30);
END_VAR
"""
sim_decl="""    SimBlock, SimClear, SimLinkOff, SimEmpty, LockedClear : BOOL;
    SimIn, SimGate, SimExit, SimTravel : Standard.TON;
    SimBlockLabel, SimLinkLabel : STRING(36);
"""
model="""(* Training only. Local software inputs. No Modbus device. *)
ReadyBeam := NOT SimLinkOff;
IF State=5 AND SimClear AND Acked AND ReadyBeam THEN
    SimBlock := FALSE;
    SimEmpty := TRUE;
END_IF;
IF State<>5 THEN SimEmpty := FALSE; END_IF;
Jam := SimBlock;
SimIn(IN := (State=1) AND Feed AND NOT SimEmpty, PT := T#550ms);
EntryEye := SimIn.Q;
SimGate(IN := (State=1) AND (Entries>Pocket), PT := T#2500ms);
SimTravel(IN := (State=3) AND SortRun, PT := T#240ms);
GateEye := (SimGate.Q OR (State=2) OR ((State=3) AND NOT SimTravel.Q) OR ((State=5) AND GateEye)) AND NOT SimEmpty;
SimExit(IN := (State=3) AND SortRun, PT := T#420ms);
PassEye := SimExit.Q AND NOT ToReview AND NOT SawExit;
ReviewEye := SimExit.Q AND ToReview AND NOT SawExit;
IF SimBlock THEN SimBlockLabel:='UNBLOCK SORTER'; ELSE SimBlockLabel:='BLOCK SORTER'; END_IF;
IF SimLinkOff THEN SimLinkLabel:='RESTORE READY'; ELSE SimLinkLabel:='DROP READY'; END_IF;
LockedClear := NOT ((State=5) AND Acked AND ReadyBeam AND NOT SimEmpty);
SimClear := FALSE;
"""
monitor="""(* Status and actions are sampled by the engineering visualization. *)
Running := (State>=1) AND (State<=3);
Blocked := GateEye OR EntryEye OR ReviewEye OR PassEye OR Jam OR CmdJam OR StopKey OR CmdStop OR NOT ReadyBeam;
LockStart := Blocked OR NOT ((State=0) OR (State=6));
LockStop := NOT Running;
LockAck := (State<>5) OR Acked;
LockCheck := (State<>5) OR NOT Acked OR Checked OR Blocked;
(* An unresolved reset goes through the controller so it can be explicitly rejected and logged. *)
LockReset := State<>5;
StateColor := DWORD#16#FF106E62;
ModeText := 'READY';
CASE State OF
    1: ModeText := 'ADVANCING';
    2: ModeText := 'WAITING'; StateColor := DWORD#16#FF975004;
    3: ModeText := 'ROUTING';
    5: ModeText := 'FAULT'; StateColor := DWORD#16#FFB13632;
    6: ModeText := 'COMPLETE';
END_CASE;
IF ReadyBeam THEN
    LinkText := 'READY INPUT ON'; LinkColor := DWORD#16#FF106E62;
ELSE
    LinkText := 'READY INPUT OFF'; LinkColor := DWORD#16#FF994420;
END_IF;
IF GateID=0 THEN GateText:='---'; ELSE GateText:=Standard.CONCAT('0',DINT_TO_STRING(GateID)); END_IF;
IF LastVerdict=1 THEN ResultCode:=' PASS'; ELSE ResultCode:=' FAIL'; END_IF;
IF LastResult=0 THEN ResultText:='---'; ELSE ResultText:=Standard.CONCAT(Standard.CONCAT('0',DINT_TO_STRING(LastResult)),ResultCode); END_IF;
RouteColor:=DWORD#16#FF344E61;
RouteText:='IDLE';
IF State=2 THEN RouteText:='HOLD'; RouteColor:=DWORD#16#FF975004;
ELSIF State=3 THEN
    IF ToReview THEN RouteText:='REVIEW'; RouteColor:=DWORD#16#FF975004; ELSE RouteText:='PASS'; RouteColor:=DWORD#16#FF106E62; END_IF;
ELSIF State=5 THEN RouteText:='INHIBITED'; RouteColor:=DWORD#16#FFB13632;
END_IF;
IF Convey THEN BeltText:='INFEED   ON'; ELSE BeltText:='INFEED   OFF'; END_IF;
IF Feed THEN FeedText:='FEED   ON'; ELSE FeedText:='FEED   OFF'; END_IF;
IF SortRun THEN SortText:='SORTER   ON'; ELSE SortText:='SORTER   OFF'; END_IF;
Beam1:=SEL(EntryEye,DWORD#16#FF374E60,DWORD#16#FF0C8271);
Beam2:=SEL(GateEye,DWORD#16#FF374E60,DWORD#16#FF0C8271);
Beam3:=SEL(PassEye,DWORD#16#FF374E60,DWORD#16#FF0C8271);
Beam4:=SEL(ReviewEye,DWORD#16#FF374E60,DWORD#16#FFA25A12);
InText:=SEL(EntryEye,'ENTRY   0','ENTRY   1');
GateBeamText:=SEL(GateEye,'GATE   0','GATE   1');
GoodText:=SEL(PassEye,'PASS   0','PASS   1');
RejectText:=SEL(ReviewEye,'REVIEW   0','REVIEW   1');
CompletedCount:=Passed+Reviewed;
PendingCount:=Entries-CompletedCount;
IF Checked OR (State=0) THEN PendingCount:=0; END_IF;
BatchTimer(IN:=Running,PT:=T#24h);
IF Running THEN ElapsedSec:=TIME_TO_DINT(BatchTimer.ET)/1000; END_IF;
AlarmColor:=DWORD#16#FF106E62;
AlarmText:='NO ACTIVE ALARM';
NextStep:='Inspect the line before starting a new batch.';
IF NOT ReadyBeam THEN NextStep:='Waiting for the ready input. Check the simulation connection.'; END_IF;
IF Running THEN NextStep:='Batch running. Exit beams confirm each route.'; END_IF;
IF State=5 THEN
    AlarmColor:=DWORD#16#FFB13632;
    CASE Alarm OF
        20: AlarmText:='20   SEQUENCE FAULT';
        21: AlarmText:='21   MOTION / EXIT';
        22: AlarmText:='22   READY LOST';
        24: AlarmText:='24   STOP REQUEST';
    ELSE AlarmText:='FAULT';
    END_CASE;
    IF NOT Acked THEN NextStep:='Acknowledge the fault. Motion remains inhibited.';
    ELSIF NOT ReadyBeam THEN NextStep:='Restore the ready input. Check the entire line before reset.';
    ELSIF Blocked THEN NextStep:='Clear the fault and remove all carriers to manual review.';
    ELSIF NOT Checked THEN NextStep:='Inspect both belts. Confirm empty only after accounting for all carriers.';
    ELSE NextStep:='Clearance confirmed. Reset to READY. Start is a separate action.';
    END_IF;
END_IF;
NewEvent:='';
IF Epoch<>PrevBatch THEN NewEvent:='Batch started'; LastRoute:='---'; LastID:=0; END_IF;
IF Decisions<>PrevDecisions AND Decisions>0 THEN NewEvent:=Standard.CONCAT(Standard.CONCAT('Route  ', GateText),Standard.CONCAT('  ',RouteText)); END_IF;
IF CompletedCount>PrevExit THEN
    LastID:=GateID;
    IF ToReview THEN LastRoute:='REVIEW'; ELSE LastRoute:='PASS'; END_IF;
    NewEvent:=Standard.CONCAT(Standard.CONCAT('Exit  ', GateText),Standard.CONCAT('  ',LastRoute));
END_IF;
IF State=6 AND PrevState<>6 THEN NewEvent:='Batch complete'; END_IF;
IF Alarm<>0 AND Alarm<>PrevAlarm THEN NewEvent:=AlarmText; END_IF;
IF Acked AND NOT PrevAck THEN NewEvent:='Fault acknowledged'; END_IF;
IF Checked AND NOT PrevCheck THEN NewEvent:=Standard.CONCAT('Manual review count  ',DINT_TO_STRING(Removed)); END_IF;
IF State=0 AND PrevState=5 THEN NewEvent:='Reset accepted. Line stopped.'; END_IF;
IF ResetDenied THEN NewEvent:='RESET DENIED - unresolved fault'; END_IF;
IF NewEvent<>'' THEN
    LogSeq:=LogSeq+1;
    EventThree:=EventTwo;
    EventTwo:=EventOne;
    EventOne:=Standard.CONCAT(Standard.CONCAT(DINT_TO_STRING(LogSeq),'   '),NewEvent);
END_IF;
PrevAlarm:=Alarm; PrevState:=State; PrevBatch:=Epoch; PrevCheck:=Checked; PrevAck:=Acked;
PrevDecisions:=Decisions; PrevExit:=CompletedCount;
UIStart:=FALSE; UIAck:=FALSE; UIStop:=FALSE; UIConfirm:=FALSE; UIReset:=FALSE;
END_PROGRAM
"""
for training in (True,False):
    prefix=declarations
    if training:
        prefix=re.sub(r' AT %\w+\.?\d*','',prefix)+sim_decl
    content=prefix+variables+(model if training else '')+body+monitor
    (out/('Training.st' if training else 'External.st')).write_text(content,encoding='ascii')


