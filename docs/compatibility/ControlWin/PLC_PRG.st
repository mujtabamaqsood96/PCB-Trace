PROGRAM PLC_PRG
VAR
    ReadyBeam AT %IX0.2 : BOOL;
    Started : BOOL;
    GateEye AT %IX0.0 : BOOL;
    ExitEye AT %IX0.1 : BOOL;
    RunBelt AT %QX0.0 : BOOL;
    FeedBox AT %QX0.1 : BOOL;
    GateCount AT %QW1 : WORD;
    ReleaseCount AT %QW2 : WORD;
    ExitCount AT %QW3 : WORD;
    FaultFlag AT %QW4 : WORD;
    PreviousEye, PreviousExit, Holding, Blocked : BOOL;
    HoldTimer, FeedTimer, TravelTimer : Standard.TON;
    Stops, Releases, Exits : DINT;
END_VAR

(* The extra NC beam is clear on an empty patch before the source.
   It is a start permissive, not a safety signal. A zeroed fieldbus
   input word after a connection loss inhibits a fresh release. *)
IF ReadyBeam THEN
    Started := TRUE;
ELSIF Started THEN
    Blocked := TRUE;
END_IF;
GateCount := DINT_TO_WORD(Stops);
ReleaseCount := DINT_TO_WORD(Releases);
ExitCount := DINT_TO_WORD(Exits);
FaultFlag := BOOL_TO_WORD(Blocked);
IF NOT ReadyBeam OR Blocked THEN
    FeedBox := FALSE;
    RunBelt := FALSE;
    RETURN;
END_IF;
(* Each case is admitted once. A fresh application reset starts the test. *)
IF GateEye AND NOT PreviousEye THEN
    Holding := TRUE;
    Stops := Stops + 1;
END_IF;
HoldTimer(IN := Holding, PT := T#500ms);
IF HoldTimer.Q AND Holding THEN
    Holding := FALSE;
    Releases := Releases + 1;
END_IF;
IF NOT ExitEye AND PreviousExit THEN
    Exits := Exits + 1;
END_IF;
(* Gate can remain covered during release. Wait for the trailing edge. *)
TravelTimer(IN := (Exits < 10) AND NOT ExitEye, PT := T#8s);
IF TravelTimer.Q OR (Exits > Releases) OR (Stops > 10) THEN
    Blocked := TRUE;
END_IF;
FeedTimer(IN := (Stops = Exits) AND (Exits < 10) AND NOT Blocked, PT := T#450ms);
FeedBox := (Stops = Exits) AND (Exits < 10) AND NOT FeedTimer.Q AND NOT Blocked;
RunBelt := (Exits < 10) AND NOT Holding AND NOT Blocked;
PreviousEye := GateEye;
PreviousExit := ExitEye;
END_PROGRAM
