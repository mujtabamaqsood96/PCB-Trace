PROGRAM PLC_PRG
VAR_INPUT
  Motor, Feed : BOOL;
END_VAR
VAR
  RunBelt, FeedBox, GateEye, ExitEye, ReadyBeam : BOOL;
END_VAR
RunBelt := Motor;
FeedBox := Feed;
END_PROGRAM
