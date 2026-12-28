PROGRAM PLC_PRG
VAR
    GateEye : BOOL;
    EntryEye : BOOL;
    PassEye : BOOL;
    ReviewEye : BOOL;
    ReadyBeam : BOOL;
    StartKey : BOOL;
    Jam : BOOL;
    AckKey : BOOL;
    ConfirmKey : BOOL;
    ResetKey : BOOL;
    StopKey : BOOL;
    CmdStart : BOOL;
    CmdAck : BOOL;
    CmdConfirm : BOOL;
    CmdReset : BOOL;
    CmdJam : BOOL;
    CmdStop : BOOL;
    Convey : BOOL;
    ReviewLamp : BOOL;
    SortRun : BOOL;
    Feed : BOOL;
    FaultLamp : BOOL;
    AckLamp : BOOL;
    CheckLamp : BOOL;
    SortSpeed : REAL;
    State, Alarm, Entries, Pocket, GateID, LastResult, LastVerdict, SelectedID, Reason, WaitMs, Decisions, Passed, Reviewed, Epoch, Denials, Removed : DINT;
    EntryRise,GateRise,OldEntry,OldGate,StartNow,AckNow,ConfirmNow,ResetNow : BOOL;
    LastStart,LastAck,LastConfirm,LastReset,WaitingForExit,SawExit,ToReview : BOOL;
    Have42,Have44,Acked,Checked,ResetDenied : BOOL;
    MatchCode,MessageID,Verdict,PendingID : DINT;
    Ahead,Late,HoldLimit,StrokeLimit,ClearLimit,Tail,Travel : Standard.TON;
    Telemetry1 : WORD;
    Telemetry4 : WORD;
    Telemetry5 : WORD;
    Telemetry6 : WORD;
    Telemetry7 : WORD;
    Telemetry8 : WORD;
    Telemetry9 : WORD;
    SimBlock, SimClear, SimLinkOff, SimEmpty, LockedClear : BOOL;
    SimIn, SimGate, SimExit, SimTravel : Standard.TON;
    SimBlockLabel, SimLinkLabel : STRING(36);
    UIStart, UIAck, UIConfirm, UIReset, UIStop : BOOL;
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
(* Training only. Local software inputs. No Modbus device. *)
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

(* Rising edges only. A held control cannot silently restart the cell. *)
StartNow := (StartKey OR (CmdStart OR UIStart)) AND NOT LastStart;
AckNow := (AckKey OR (CmdAck OR UIAck)) AND NOT LastAck;
ConfirmNow := (ConfirmKey OR (CmdConfirm OR UIConfirm)) AND NOT LastConfirm;
ResetNow := (ResetKey OR (CmdReset OR UIReset)) AND NOT LastReset;
LastStart := StartKey OR (CmdStart OR UIStart);
LastAck := AckKey OR (CmdAck OR UIAck);
LastConfirm := ConfirmKey OR (CmdConfirm OR UIConfirm);
LastReset := ResetKey OR (CmdReset OR UIReset);
EntryRise := EntryEye AND NOT OldEntry;
GateRise := GateEye AND NOT OldGate;
OldEntry := EntryEye;
OldGate := GateEye;
Convey := FALSE;
Feed := FALSE;
SortRun := FALSE;
SortSpeed := 0.0;
ResetDenied := FALSE;

IF (State >= 1) AND (State <= 3) THEN
    IF NOT ReadyBeam THEN Alarm := 22;
    ELSIF StopKey OR (CmdStop OR UIStop) THEN Alarm := 24;
    ELSIF (PassEye AND ReviewEye) OR ((PassEye OR ReviewEye) AND (State <> 3)) THEN Alarm := 21;
    END_IF;
    IF Alarm <> 0 THEN State := 5; END_IF;
END_IF;
IF State = 5 THEN
    IF AckNow THEN Acked := TRUE; END_IF;
    IF ConfirmNow AND Acked AND ReadyBeam AND NOT (GateEye OR EntryEye OR ReviewEye OR PassEye OR Jam OR CmdJam OR StopKey OR (CmdStop OR UIStop)) THEN
        (* Operator attests all remaining physical carriers removed to review. *)
        Checked := TRUE;
        Removed := Entries - Passed - Reviewed;
    END_IF;
    IF NOT ReadyBeam OR GateEye OR EntryEye OR PassEye OR ReviewEye OR Jam OR CmdJam OR StopKey OR (CmdStop OR UIStop) THEN Checked := FALSE; END_IF;
    IF ResetNow THEN
        IF Acked AND Checked THEN
            Alarm := 0;
            State := 0;
            Acked := FALSE;
            Checked := FALSE;
        ELSE
            ResetDenied := TRUE;
            Denials := Denials+1;
        END_IF;
    END_IF;
ELSIF ((State=0) OR (State=6)) AND StartNow AND ReadyBeam AND NOT (Jam OR CmdJam OR StopKey OR (CmdStop OR UIStop) OR EntryEye OR GateEye OR PassEye OR ReviewEye) THEN
    State := 1;
    Epoch := Epoch+1;
    Entries := 0;
    Pocket := 0;
    Passed := 0;
    Reviewed := 0;
    Decisions := 0;
    WaitingForExit := FALSE;
    SawExit := FALSE;
    SelectedID := 0;
    GateID := 0;
    Reason := 0;
    ToReview := FALSE;
    WaitMs := 0;
    LastResult := 0;
    LastVerdict := 0;
    Have42 := FALSE;
    Have44 := FALSE;
    MatchCode := 0;
    PendingID := 0;
END_IF;

IF State = 1 THEN
    IF EntryRise THEN
        Entries := Entries+1;
        IF Entries>4 OR Entries>Pocket+2 THEN Alarm := 20; State := 5; END_IF;
    END_IF;
    IF GateRise AND (State=1) THEN
        IF Entries <= Pocket THEN Alarm := 20; State := 5;
        ELSE
            Pocket := Pocket+1;
            GateID := 40+Pocket;
            State := 2;
            Reason := 3;
            SelectedID := 0;
            MatchCode := 0;
            WaitMs := 0;
            ToReview := FALSE;
        END_IF;
    END_IF;
END_IF;

(* Test stimulus only. IDs are synthetic, position and exit feedback are measured.
   Message 42 precedes 41. Message 44 precedes 43. No quality label is read. *)
IF EntryRise AND (State=1) AND ((Entries=2) OR (Entries=4)) THEN PendingID := Entries+40; END_IF;
Ahead(IN := (PendingID<>0) AND (State>=1) AND (State<=3), PT := T#450ms);
Late(IN := (State=2) AND ((GateID=41) OR (GateID=43)), PT := T#300ms);
MessageID := 0;
Verdict := 0;
IF Ahead.Q THEN
    MessageID := PendingID;
    Verdict := 1;
    PendingID := 0;
ELSIF Late.Q THEN
    MessageID := GateID;
    IF GateID=41 THEN Verdict := 2; ELSE Verdict := 1; END_IF;
END_IF;
IF MessageID<>0 THEN
    LastResult := MessageID;
    LastVerdict := Verdict;
    IF MessageID=42 THEN Have42 := TRUE; END_IF;
    IF MessageID=44 THEN Have44 := TRUE; END_IF;
END_IF;
IF State=2 THEN
    IF MessageID=GateID THEN MatchCode := Verdict; END_IF;
    IF ((GateID=42) AND Have42) OR ((GateID=44) AND Have44) THEN MatchCode := 1; END_IF;
END_IF;


(* Match-and-wait controller. Gate ID is the ordered carrier token plus 40. *)
HoldLimit(IN := State=2, PT := T#500ms);
IF State=2 THEN
    WaitMs := TIME_TO_DINT(HoldLimit.ET);
    IF NOT GateEye THEN Alarm := 20; State := 5;
    ELSIF (MatchCode<>0) OR HoldLimit.Q THEN
        IF MatchCode=0 THEN
            ToReview := TRUE;
            Reason := 10;
        ELSE
            SelectedID := GateID;
            ToReview := MatchCode=2;
            Reason := MatchCode;
        END_IF;
        Decisions := Decisions+1;
        State := 3;
        SawExit := FALSE;
        WaitingForExit := TRUE;
    END_IF;
END_IF;
IF State=3 THEN
    IF (ToReview AND PassEye) OR (NOT ToReview AND ReviewEye) THEN
        Alarm := 21; State := 5;
    ELSIF WaitingForExit AND ((ToReview AND ReviewEye) OR (NOT ToReview AND PassEye)) THEN
        WaitingForExit := FALSE;
        SawExit := TRUE;
        IF ToReview THEN Reviewed := Reviewed+1; ELSE Passed := Passed+1; END_IF;
    END_IF;
END_IF;
StrokeLimit(IN := (State=3) AND WaitingForExit, PT := T#750ms);
ClearLimit(IN := (State=3) AND SawExit, PT := T#1400ms);
Tail(IN := (State=3) AND SawExit AND NOT PassEye AND NOT ReviewEye, PT := T#550ms);
IF StrokeLimit.Q OR ClearLimit.Q THEN
    Alarm := 21; State := 5;
ELSIF Tail.Q THEN
    IF GateEye THEN Alarm := 20; State := 5;
    ELSIF Pocket=4 THEN State := 6;
    ELSE State := 1;
    END_IF;
END_IF;
Travel(IN := State=1, PT := T#7s);
IF Travel.Q THEN Alarm := 21; State := 5; END_IF;
IF State=1 THEN
    Convey := TRUE;
    Feed := ((Entries<2) OR ((Pocket>=2) AND (Entries<4))) AND NOT EntryEye;
ELSIF State=3 THEN
    SortRun := NOT (Jam OR CmdJam);
    IF SortRun THEN
        IF ToReview THEN SortSpeed := -1.85; ELSE SortSpeed := 1.85; END_IF;
    END_IF;
END_IF;


ReviewLamp := ToReview AND (State=3);
FaultLamp := State=5;
AckLamp := Acked;
CheckLamp := Checked;
Telemetry1 := DINT_TO_WORD(21570);
Telemetry4 := DINT_TO_WORD(State + 8*Alarm + 256*(Epoch MOD 16) + 4096*(Denials MOD 16));
Telemetry5 := DINT_TO_WORD(GateID + 256*SelectedID);
Telemetry6 := DINT_TO_WORD(LastResult + 256*LastVerdict);
Telemetry7 := DINT_TO_WORD(Entries + 8*Pocket + 64*Decisions + 512*Reason);
Telemetry8 := DINT_TO_WORD(WaitMs);
Telemetry9 := DINT_TO_WORD(Passed + 16*Reviewed + 256*Removed);
(* Status and actions are sampled by the engineering visualization. *)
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
