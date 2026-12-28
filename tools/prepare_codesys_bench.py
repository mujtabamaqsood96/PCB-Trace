"""Prepare the isolated OIP scenes and matching ST for the Control Win bench."""
from pathlib import Path
import json, zipfile, copy

base = Path(__file__).resolve().parents[1] / 'docs' / 'compatibility'
out = base / 'ControlWin'
out.mkdir(exist_ok=True)
logic = (base / 'PLC_PRG.st').read_text(encoding='utf8')
logic = logic[:logic.index('    (*')] + '''    ReadyBeam, Started : BOOL;
''' + logic[logic.index('    GateEye,'):]
logic = logic.replace('(* Each case', '''(* The extra NC beam is clear on an empty patch before the source.
   It is a start permissive, not a safety signal. A zeroed fieldbus
   input word after a connection loss inhibits a fresh release. *)
IF ReadyBeam THEN
    Started := TRUE;
ELSIF Started THEN
    Blocked := TRUE;
END_IF;
IF NOT ReadyBeam OR Blocked THEN
    FeedBox := FALSE;
    RunBelt := FALSE;
    RETURN;
END_IF;
(* Each case''')
mapped = logic.replace('ReadyBeam, Started : BOOL;', 'ReadyBeam AT %IX0.2 : BOOL;\n    Started : BOOL;')
mapped = mapped.replace('GateEye, ExitEye, RunBelt, FeedBox : BOOL;', '''GateEye AT %IX0.0 : BOOL;
    ExitEye AT %IX0.1 : BOOL;
    RunBelt AT %QX0.0 : BOOL;
    FeedBox AT %QX0.1 : BOOL;
    GateCount AT %QW1 : WORD;
    ReleaseCount AT %QW2 : WORD;
    ExitCount AT %QW3 : WORD;
    FaultFlag AT %QW4 : WORD;''')
mapped = mapped.replace(': TON;',': Standard.TON;').replace('IF NOT ReadyBeam OR Blocked THEN','''GateCount := DINT_TO_WORD(Stops);
ReleaseCount := DINT_TO_WORD(Releases);
ExitCount := DINT_TO_WORD(Exits);
FaultFlag := BOOL_TO_WORD(Blocked);
IF NOT ReadyBeam OR Blocked THEN''')
(out/'PLC_PRG.st').write_text(mapped,encoding='ascii')
for live in (False,True):
    source = 'Conveyor-external.oip' if live else 'Controller-check.oip'
    target = 'ControlWin-live.oip' if live else 'ControlWin-logic.oip'
    with zipfile.ZipFile(base/source) as src, zipfile.ZipFile(out/target,'w',zipfile.ZIP_DEFLATED) as dst:
        s=json.loads(src.read('scene.json'))
        beam=copy.deepcopy(next(i for i in s['parts'] if i['id']=='pt_3'))
        beam.update(id='pt_9', name='Bench ready (NC)')
        beam['position'][0]=0.06
        beam['params'].update(normallyClosed=True,tag='%IX0.2' if live else 'ReadyBeam')
        s['parts'].append(beam)
        p=json.loads(src.read('project.json'))
        p['name']='DT - Control Win '+('Modbus live' if live else 'internal logic check')
        for name in src.namelist():
            value=src.read(name)
            if name=='project.json': value=json.dumps(p,indent=2)
            if name=='scene.json': value=json.dumps(s,indent=2)
            if name=='plc/PLC_PRG.st': value=logic
            dst.writestr(name,value)
