PROGRAM PLC_PRG
VAR
    GateEye AT %IX0.0 : BOOL;
    EntryEye AT %IX0.1 : BOOL;
    PassEye AT %IX0.2 : BOOL;
    ReviewEye AT %IX0.3 : BOOL;
    RawReady AT %IX0.4 : BOOL;
    StartKey AT %IX0.5 : BOOL;
    Jam AT %IX0.6 : BOOL;
    AckKey AT %IX0.7 : BOOL;
    ConfirmKey AT %IX1.0 : BOOL;
    ResetKey AT %IX1.1 : BOOL;
    StopKey AT %IX1.2 : BOOL;
    CmdStart AT %IX2.0 : BOOL;
    CmdAck AT %IX2.1 : BOOL;
    CmdConfirm AT %IX2.2 : BOOL;
    CmdReset AT %IX2.3 : BOOL;
    CmdJam AT %IX2.4 : BOOL;
    CmdStop AT %IX2.5 : BOOL;
    Convey AT %QX0.0 : BOOL;
    ReviewLamp AT %QX0.1 : BOOL;
    SortRun AT %QX0.2 : BOOL;
    Feed AT %QX0.3 : BOOL;
    FaultLamp AT %QX0.4 : BOOL;
    AckLamp AT %QX0.5 : BOOL;
    CheckLamp AT %QX0.6 : BOOL;
    SortSpeed : REAL;
    State, Alarm, Entries, Pocket, GateID, LastResult, LastVerdict, SelectedID, Reason, WaitMs, Decisions, Passed, Reviewed, Epoch, Denials, Removed : DINT;
    EntryRise,GateRise,OldEntry,OldGate,StartNow,AckNow,ConfirmNow,ResetNow : BOOL;
    LastStart,LastAck,LastConfirm,LastReset,WaitingForExit,SawExit,ToReview : BOOL;
    Have42,Have44,Acked,Checked,ResetDenied : BOOL;
    MatchCode,MessageID,Verdict,PendingID : DINT;
    Ahead,Late,HoldLimit,StrokeLimit,ClearLimit,Tail,Travel : Standard.TON;
    Telemetry1 AT %QW1 : WORD;
    Telemetry4 AT %QW4 : WORD;
    Telemetry5 AT %QW5 : WORD;
    Telemetry6 AT %QW6 : WORD;
    Telemetry7 AT %QW7 : WORD;
    Telemetry8 AT %QW8 : WORD;
    Telemetry9 AT %QW9 : WORD;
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
    RepeatCount, StrokeCount, RequestToken, LastStrokeToken, LastStrokeEpoch : DINT;
    RepeatDone, RequestNow, WasSortRun : BOOL;
    RepeatTimer : Standard.TON;
    TestRepeat AT %QX0.7 : BOOL;
    TestStrokes AT %QB1 : BYTE;
    Permit : FB_ReleasePermission;
    CandidateID, CandidateRun : DINT;
    FrameID AT %IW2 : WORD;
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
    PendingStart, Fresh, ReadyBeam, HasRead, Conflict, NewPocket, Rejected : BOOL;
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


(* Rising edges only. A held control cannot silently restart the cell. *)
IF UIStart AND ReadyBeam AND ((State=0) OR (State=6)) THEN PendingStart:=TRUE; END_IF;
IF NOT ReadyBeam OR UIStop OR CmdStop OR StopKey OR (State=5) THEN PendingStart:=FALSE; END_IF;
StartNow := ((StartKey OR CmdStart) AND NOT LastStart) OR (PendingStart AND Fresh);
IF Fresh THEN PendingStart:=FALSE; END_IF;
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
    IF NOT ReadyBeam OR (JobTag<>Job) THEN Alarm := 22; FaultAge:=StaleMs;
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
ELSIF ((State=0) OR (State=6)) AND StartNow AND ReadyBeam AND Fresh AND (JobTag<>0) AND (JobTag<>Job) AND NOT (Jam OR CmdJam OR StopKey OR (CmdStop OR UIStop) OR EntryEye OR GateEye OR PassEye OR ReviewEye) THEN
    State := 1;
    Epoch := Epoch+1;
    Job:=JobTag; JobEcho:=Job;
    AckMsg:=0; LastMsg:=0; Discards:=0;
    Observed:=0; HasRead:=FALSE; Conflict:=FALSE; FaultAge:=0;
    Entries := 0;
    Pocket := 0;
    Passed := 0;
    Reviewed := 0;
    Decisions := 0;
    RepeatCount := 0;
    StrokeCount := 0;
    RepeatDone := FALSE;
    LastStrokeToken := 0;
    LastStrokeEpoch := Epoch;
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
            RepeatDone := FALSE;
            GateID := 40+Pocket;
            Observed:=0; HasRead:=FALSE; Conflict:=FALSE; NewPocket:=TRUE;
            CandidateID:=0; CandidateRun:=0;
            State := 2;
            Reason := 3;
            SelectedID := 0;
            MatchCode := 0;
            WaitMs := 0;
            ToReview := FALSE;
        END_IF;
    END_IF;
END_IF;

(* Expected order and the camera identity are independent.
   The reader sends a completed inspection message on a later sensor frame.
   Code 3 means contradictory results, code 0 means no candidate. *)
HoldLimit(IN:=State=2,PT:=T#500ms);
IF Fresh AND (MsgNo<>0) AND (MsgNo>LastMsg) THEN
    LastMsg:=MsgNo;
    AckMsg:=MsgNo;
    IF (State=2) AND NOT NewPocket AND (MsgJob=Job) AND (MsgPocket=DINT_TO_WORD(Pocket)) AND (MsgSource=Job)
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
RequestNow := FALSE;
RequestToken := Pocket;
IF State=2 THEN
    WaitMs := TIME_TO_DINT(HoldLimit.ET);
    IF Permit.Fault OR NOT GateEye THEN
        IF Jam OR CmdJam THEN Alarm:=21; ELSE Alarm:=20; END_IF;
        State:=5;
    ELSIF Permit.Release OR Permit.Review THEN RequestNow := TRUE;
    END_IF;
END_IF;
RepeatTimer(IN := (State=3) AND GateEye AND NOT RepeatDone, PT := T#60ms);
IF RepeatTimer.Q AND (SelectedID=GateID) AND (GateID<>0) THEN
    RequestNow := TRUE;
    RepeatDone := TRUE;
END_IF;
IF RequestNow AND ReadyBeam AND GateEye AND (Alarm=0) THEN
    IF (RequestToken=LastStrokeToken) AND (Epoch=LastStrokeEpoch) THEN
        RepeatCount := RepeatCount+1;
    ELSIF (State=2) AND (RequestToken>0) AND (RequestToken=Decisions+1) THEN
        LastStrokeToken := RequestToken;
        LastStrokeEpoch := Epoch;
        IF NOT HasRead OR (Observed=0) OR Conflict OR (MatchCode=0) THEN
            ToReview := TRUE;
            IF Conflict THEN Reason:=11;
            ELSIF HasRead AND (Observed=0) THEN Reason:=12;
            ELSE Reason:=10; END_IF;
        ELSE
            SelectedID := GateID;
            ToReview := Permit.Review;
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


(* Count true command edges every PLC scan, including edges the recorder could miss. *)
IF SortRun AND NOT WasSortRun THEN StrokeCount := StrokeCount+1; END_IF;
WasSortRun := SortRun;
TestRepeat := RepeatDone;
TestStrokes := DINT_TO_BYTE((StrokeCount MOD 16) + 16*(RepeatCount MOD 16));
ReviewLamp := ToReview AND (State=3);
FaultLamp := State=5;
AckLamp := Acked;
CheckLamp := Checked;
Telemetry1 := DINT_TO_WORD(21578);
Telemetry4 := DINT_TO_WORD(State + 8*Alarm + 256*(Epoch MOD 16) + 4096*(Denials MOD 16));
Telemetry5 := DINT_TO_WORD(GateID + 256*WORD_TO_DINT(Observed));
Telemetry6 := DINT_TO_WORD(LastResult + 256*LastVerdict);
Telemetry7 := DINT_TO_WORD(Entries + 8*Pocket + 64*Decisions + 512*Reason);
Telemetry8 := DINT_TO_WORD(WaitMs);
Telemetry9 := DINT_TO_WORD(Passed + 16*Reviewed + 256*Removed);
(* Capture transitions inside the PLC. One rolling buffer per controller. *)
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
(* Status and actions are sampled by the engineering visualization. *)
Running := (State>=1) AND (State<=3);
Blocked := GateEye OR EntryEye OR ReviewEye OR PassEye OR Jam OR CmdJam OR StopKey OR CmdStop OR NOT ReadyBeam;
LockStart := (JobTag=0) OR (JobTag=Job) OR Blocked OR NOT ((State=0) OR (State=6));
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
CASE LastVerdict OF 1: ResultCode:=' PASS'; 2: ResultCode:=' FAIL'; 3: ResultCode:=' DISPUTE'; ELSE ResultCode:=' NONE'; END_CASE;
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
        20: AlarmText:='20   ID / SEQUENCE';
        21: AlarmText:='21   MOTION / EXIT';
        22: AlarmText:='22   INPUT STALE';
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
