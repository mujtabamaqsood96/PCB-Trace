"""Build the R1.3 local commissioning fixture from the unmodified external HMI."""
from pathlib import Path
import re
base=Path(__file__).resolve().parents[1]
out=base/'plc'/'hmi'
src=(out/'External.st').read_text(encoding='ascii')
def replace(a,b):
    global src
    assert src.count(a)==1,a
    src=src.replace(a,b)
replace('END_VAR',"""    RepeatCount, StrokeCount, RequestToken, LastStrokeToken, LastStrokeEpoch : DINT;
    RepeatDone, RequestNow, WasSortRun : BOOL;
    RepeatTimer : Standard.TON;
    TestRepeat AT %QX0.7 : BOOL;
    TestStrokes AT %QB1 : BYTE;
END_VAR""")
replace('    Decisions := 0;', '''    Decisions := 0;
    RepeatCount := 0;
    StrokeCount := 0;
    RepeatDone := FALSE;
    LastStrokeToken := 0;
    LastStrokeEpoch := Epoch;''')
replace('            Pocket := Pocket+1;', '''            Pocket := Pocket+1;
            RepeatDone := FALSE;''')
start=src.index('IF State=2 THEN\n    WaitMs')
end=src.index('IF State=3 THEN',start)
src=src[:start]+"""(* Both the normal decision and the duplicate fixture use the same acceptance path.
   The fixture can only replay an already selected request for the occupied pocket. *)
RequestNow := FALSE;
RequestToken := Pocket;
IF State=2 THEN
    WaitMs := TIME_TO_DINT(HoldLimit.ET);
    IF NOT GateEye THEN Alarm := 20; State := 5;
    ELSIF (MatchCode<>0) OR HoldLimit.Q THEN RequestNow := TRUE;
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
"""+src[end:]
replace('ReviewLamp := ToReview',"""(* Count true command edges every PLC scan, including edges the recorder could miss. *)
IF SortRun AND NOT WasSortRun THEN StrokeCount := StrokeCount+1; END_IF;
WasSortRun := SortRun;
TestRepeat := RepeatDone;
TestStrokes := DINT_TO_BYTE((StrokeCount MOD 16) + 16*(RepeatCount MOD 16));
ReviewLamp := ToReview""")
replace('Telemetry1 := DINT_TO_WORD(21570);','Telemetry1 := DINT_TO_WORD(21571);')
(out/'Commissioning.st').write_text(src,encoding='ascii')
builder=(base/'tools/build_hmi.py').read_text(encoding='ascii')
builder=builder.replace("mode='Training' if training else 'External'","mode='Commissioning'").replace('make(True)\nmake(False)','make(False)')
builder=builder.replace("box(20,628,1060,44,'LOCAL SIMULATION ONLY     /     Ready input is a permissive. Check the OIP connection before operation.',navy,white,15)","""box(20,628,432,44,'TEST MODE    /    REPEATED REQUESTS',navy,white,15)
            bind(452,628,315,44,'RepeatCount',navy,'82DDCC',16,'Duplicates blocked    %d')
            bind(767,628,313,44,'StrokeCount',navy,white,16,'Sorter starts    %d')""")
(base/'.cache').mkdir(exist_ok=True)
(base/'.cache/build_commissioning.py').write_text(builder,encoding='ascii')

