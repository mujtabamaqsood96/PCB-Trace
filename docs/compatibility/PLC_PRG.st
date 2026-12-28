PROGRAM PLC_PRG
VAR
    (* Isolated virtual commissioning fixture only.
       Map the first holding register to GateEye and ExitEye via the
       device's two input bits. Map RunBelt and FeedBox to the first
       two output bits of the first input register. Verify the bases. *)
    GateEye, ExitEye, RunBelt, FeedBox : BOOL;
    PreviousEye, PreviousExit, Holding, Blocked : BOOL;
    HoldTimer, FeedTimer, TravelTimer : TON;
    Stops, Releases, Exits : DINT;
END_VAR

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
