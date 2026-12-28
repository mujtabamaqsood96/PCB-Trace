"""Assemble the same control body for OIP and CODESYS."""
from pathlib import Path
d=Path(__file__).resolve().parents[1]/'plc'
inputs='GateEye EntryEye PassEye ReviewEye ReadyBeam StartKey Jam AckKey ConfirmKey ResetKey StopKey'.split()
commands='CmdStart CmdAck CmdConfirm CmdReset CmdJam CmdStop'.split()
telemetry='State Alarm Entries Pocket GateID LastResult LastVerdict SelectedID Reason WaitMs Decisions Passed Reviewed Epoch Denials Removed'.split()
body=(d/'controller.st').read_text().replace('(* INSPECTION FIXTURE *)',(d/'inspection_fixture.st').read_text())
for live in [True,False]:
    dec=['PROGRAM PLC_PRG','VAR']
    tail=[]
    def add(tag,addr,typ='BOOL'):
        dec.append('    '+tag+(' AT %'+addr if live else '')+' : '+typ+';')
    for i,k in enumerate(inputs):add(k,'IX%d.%d'%(i//8,i%8))
    for i,k in enumerate(commands):add(k,'IX2.'+str(i))
    for i,k in enumerate(['Convey','ReviewLamp','SortRun','Feed','FaultLamp','AckLamp','CheckLamp']):add(k,'QX0.'+str(i))
    add('SortSpeed','QD1','REAL')
    dec.append('    '+', '.join(telemetry)+' : DINT;')
    dec.append("""    EntryRise,GateRise,OldEntry,OldGate,StartNow,AckNow,ConfirmNow,ResetNow : BOOL;
    LastStart,LastAck,LastConfirm,LastReset,WaitingForExit,SawExit,ToReview : BOOL;
    Have42,Have44,Acked,Checked,ResetDenied : BOOL;
    MatchCode,MessageID,Verdict,PendingID : DINT;
    Ahead,Late,HoldLimit,StrokeLimit,ClearLimit,Tail,Travel : TON;""".replace(': TON;',': Standard.TON;' if live else ': TON;'))
    tail+=['ReviewLamp := ToReview AND (State=3);','FaultLamp := State=5;','AckLamp := Acked;','CheckLamp := Checked;']
    if live:
        words={1:'21570',4:'State + 8*Alarm + 256*(Epoch MOD 16) + 4096*(Denials MOD 16)',
               5:'GateID + 256*SelectedID',6:'LastResult + 256*LastVerdict',
               7:'Entries + 8*Pocket + 64*Decisions + 512*Reason',8:'WaitMs',
               9:'Passed + 16*Reviewed + 256*Removed'}
        for n,expr in words.items():
            add('Telemetry'+str(n),'QW'+str(n),'WORD')
            tail.append('Telemetry%d := DINT_TO_WORD(%s);'%(n,expr))
    else:
        dec.append('    PassDone,ReviewDone : DINT;')
        body=body.replace('StartKey OR CmdStart','StartKey OR CmdStart OR (Epoch=0)')
    path=d/('PLC_PRG.st' if live else 'offline.st')
    path.write_text('\n'.join(dec+['END_VAR',body]+tail+['END_PROGRAM','']),encoding='ascii')

