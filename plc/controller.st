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

(* INSPECTION FIXTURE *)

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

