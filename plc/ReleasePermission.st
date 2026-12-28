FUNCTION_BLOCK FB_ReleasePermission
VAR_INPUT
    Enabled, Occupied, ReadValid, ResultValid, TimedOut, Disputed : BOOL;
    ActuatorReady, LinkHealthy, ResetAccepted : BOOL;
    ExpectedID, ActualID, ResultID, ResultCode, RunID, SourceRun : DINT;
END_VAR
VAR_OUTPUT
    Hold, Release, Review, Fault : BOOL;
END_VAR
VAR
    Consumed, Candidate : BOOL;
END_VAR

(* Release and Review are one-scan requests. A clear beam re-arms the pocket.
   ResetAccepted is the parent controller's acknowledged clearance signal. *)
Hold := FALSE;
Release := FALSE;
Review := FALSE;
IF NOT Occupied THEN Consumed := FALSE; END_IF;
IF ResetAccepted AND NOT Occupied AND NOT Enabled AND ActuatorReady AND LinkHealthy THEN
    Fault := FALSE;
END_IF;
IF Enabled THEN
    IF NOT LinkHealthy OR NOT ActuatorReady OR NOT Occupied OR (ExpectedID <= 0)
       OR (RunID <= 0) OR (ReadValid AND (ActualID <> ExpectedID)) THEN
        Fault := TRUE;
    END_IF;
    IF NOT Fault AND NOT Consumed THEN
        Candidate := ResultValid AND (ResultID = ExpectedID) AND (SourceRun = RunID);
        IF NOT ReadValid OR Disputed THEN
            Review := TRUE;
        ELSIF Candidate THEN
            (* A matching candidate at the deadline has priority over timeout. *)
            Release := ResultCode = 1;
            Review := NOT Release;
        ELSIF TimedOut THEN
            Review := TRUE;
        ELSE
            Hold := TRUE;
        END_IF;
        Consumed := Release OR Review;
    END_IF;
END_IF;
END_FUNCTION_BLOCK
