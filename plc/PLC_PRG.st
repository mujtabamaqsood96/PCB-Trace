PROGRAM PLC_PRG
VAR
    GateEye AT %IX0.0 : BOOL;
    EntryEye AT %IX0.1 : BOOL;
    PassEye AT %IX0.2 : BOOL;
    ReviewEye AT %IX0.3 : BOOL;
    ReadyBeam AT %IX0.4 : BOOL;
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
    SortSpeed AT %QD1 : REAL;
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
END_VAR
(* Rising edges only. A held control cannot silently restart the cell. *)
StartNow := (StartKey OR CmdStart) AND NOT LastStart;
AckNow := (AckKey OR CmdAck) AND NOT LastAck;
ConfirmNow := (ConfirmKey OR CmdConfirm) AND NOT LastConfirm;
ResetNow := (ResetKey OR CmdReset) AND NOT LastReset;
LastStart := StartKey OR CmdStart;
LastAck := AckKey OR CmdAck;
LastConfirm := ConfirmKey OR CmdConfirm;
LastReset := ResetKey OR CmdReset;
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
    ELSIF StopKey OR CmdStop THEN Alarm := 24;
    ELSIF (PassEye AND ReviewEye) OR ((PassEye OR ReviewEye) AND (State <> 3)) THEN Alarm := 21;
    END_IF;
    IF Alarm <> 0 THEN State := 5; END_IF;
END_IF;
IF State = 5 THEN
    IF AckNow THEN Acked := TRUE; END_IF;
    IF ConfirmNow AND Acked AND ReadyBeam AND NOT (GateEye OR EntryEye OR ReviewEye OR PassEye OR Jam OR CmdJam OR StopKey OR CmdStop) THEN
        (* Operator attests all remaining physical carriers removed to review. *)
        Checked := TRUE;
        Removed := Entries - Passed - Reviewed;
    END_IF;
    IF NOT ReadyBeam OR GateEye OR EntryEye OR PassEye OR ReviewEye OR Jam OR CmdJam OR StopKey OR CmdStop THEN Checked := FALSE; END_IF;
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
ELSIF ((State=0) OR (State=6)) AND StartNow AND ReadyBeam AND NOT (Jam OR CmdJam OR StopKey OR CmdStop OR EntryEye OR GateEye OR PassEye OR ReviewEye) THEN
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
END_PROGRAM
