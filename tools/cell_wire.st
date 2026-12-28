PROGRAM PLC_PRG
VAR_INPUT
    Motor, Spawn, Turn, ReverseMove : BOOL;
END_VAR
VAR
    Convey, Feed, SortRun, EntryEye, GateEye, ReviewEye, PassEye, ReadyBeam : BOOL;
    SortSpeed : REAL;
    PassDone, ReviewDone : DINT;
END_VAR
Convey := Motor;
Feed := Spawn;
SortRun := Turn;
SortSpeed := 0.0;
IF Turn THEN
    IF ReverseMove THEN SortSpeed := -1.85; ELSE SortSpeed := 1.85; END_IF;
END_IF;
END_PROGRAM
