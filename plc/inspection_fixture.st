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
