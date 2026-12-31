"""OIP headless I/O adapter. Default to the local IDE simulation on port 15022."""
import csv, json, os, subprocess, time, struct, sys, tempfile
from datetime import datetime
from pathlib import Path
from pyModbusTCP.client import ModbusClient
root=Path(__file__).resolve().parents[1]
dest=root/'evidence/commissioning'
exe=Path(os.environ['LOCALAPPDATA'])/'Programs/open-industry-project/oip-headless.exe'
watch='GateEye EntryEye PassEye ReviewEye ReadyBeam PassDone ReviewDone Convey Feed SortRun SortSpeed'.split()
class Plant:
    def __init__(self,scene=None):
        self.scene=scene or root/'scene/PCB-Check.oip'
        self.step=self.prev=0
        self.history=[]
    def advance(self,q,n):
        word=q&15
        for i,name in enumerate(['Motor','ReverseMove','Turn','Spawn']):
            if (word^self.prev)&(1<<i):
                self.history+=['--input',f'{self.step+1}:{name}='+str(bool(word&(1<<i))).lower()]
        self.prev=word
        self.step+=n
        args=[exe,'--project',self.scene,'--program',root/'tools/cell_wire.st','--steps',str(self.step)]
        for k in watch:args+=['--watch',k]
        with tempfile.TemporaryDirectory() as td:
            state=Path(td)/'physical.json'
            tags=json.loads(subprocess.check_output(args+self.history+['--state',state],timeout=6))['watch']
            plant=json.loads(state.read_text())
        self.speed=plant['parts'][0][6]['speed']
        self.sortspeed=plant['parts'][2][6]['speed']
        self.empty=not plant['poses']
        self.state=plant
        assert tags['Convey']==bool(word&1) and tags['SortRun']==bool(word&4)
        self.tags=tags
        self.sensors=sum(int(tags[x])<<i for i,x in enumerate(watch[:5]))
        return self.sensors
def connect(native=False):
    c=ModbusClient(host='127.0.0.1',port=502 if native else 15022,timeout=0.55,unit_id=1,auto_open=False)
    if not c.open():raise RuntimeError('No local simulator')
    snapshot(c,native)
    return c
def snapshot(c,native):
    q=c.read_input_registers(0,10 if native else 13)
    if not q or q[1]!=21571 or (not native and q[12]!=0x4853):
        raise RuntimeError(('Wrong PLC test signature',q,c.last_error_as_txt,c.last_except_as_txt))
    if native:
        want=(-1.85 if q[0]&2 else 1.85) if q[0]&4 else 0
        assert abs(struct.unpack('<f',struct.pack('<HH',*q[2:4]))[0]-want)<.001
        q.append('')
    return q
def run(label,native=False):
    t0=time.monotonic()
    archive=dest/(datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+label+'.csv')
    print(archive,flush=True)
    if native:
        # The local OIP desktop must be stopped. This harness owns the two input words.
        subprocess.run(['powershell.exe','-NoProfile','-Command',
            "$t=Get-NetTCPConnection -LocalPort 502 -State Listen -ErrorAction Stop; "
            "if (($t|Measure-Object).Count -ne 1 -or (Get-Process -Id $t.OwningProcess).Name -ne 'CODESYSControlService' "
            "-or (Get-NetTCPConnection -LocalPort 502 -State Established -ErrorAction SilentlyContinue)){exit 1}"],check=True)
    plc=connect(native)
    if native:
        assert plc.read_holding_registers(0,2)==[0,0] and snapshot(plc,True)[4]&255 in (0,6)
    with archive.open('x',newline='') as file:
        log=csv.writer(file)
        log.writerow('ms event step sensors buttons output belt_mps sorter_mps state alarm epoch denials gate selected entries pockets decisions wait passed reviewed removed blocked strokes repeat timeout_ms collected_pass collected_review'.split())
        def emit(event,q,key=0):
            row=[round(1000*(time.monotonic()-t0)),event,plant.step,plant.sensors,key,q[0]&127,plant.speed,plant.sortspeed,q[4]&7,(q[4]>>3)&31,(q[4]>>8)&15,q[4]>>12,q[5]&255,q[5]>>8,q[7]&7,(q[7]>>3)&7,(q[7]>>6)&7,q[8],q[9]&15,(q[9]>>4)&15,q[9]>>8,q[0]>>12,(q[0]>>8)&15,(q[0]>>7)&1,q[10],int(plant.tags['PassDone']),int(plant.tags['ReviewDone'])]
            log.writerow(row)
            file.flush()
            if event!='sample':print(*row,flush=True)
        def exchange(event='sample',key=0):
            if not plc.write_multiple_registers(0,[plant.sensors,key]):raise RuntimeError('Failed to send sensors')
            time.sleep(.10 if native else .032)
            q=snapshot(plc,native)
            emit(event,q,key)
            return q
        def pulse(event,k):
            exchange(event,k)
            return exchange(event+'-up')
        def recover():
            nonlocal plant
            plant=Plant()
            assert plant.advance(0,5)==16 and plant.empty
            exchange('empty')
            pulse('acknowledge',2)
            assert pulse('accounted',4)[0]&64
            q=pulse('reset',8)
            assert q[4]&255==0 and q[0]&15==0
            time.sleep(.2)
            q=exchange('stationary')
            assert not q[0]&15 and not q[4]&255
        def loss(occupied):
            nonlocal plc
            start=time.monotonic()
            plc.close()
            if occupied:
                assert plant.advance(0,60)&1
            time.sleep(max(0,1.1-(time.monotonic()-start)))
            plc=connect(native)
            q=snapshot(plc,native)
            emit('before-restoring-inputs',q)
            assert (q[4]&255)==(5+8*22) and not q[0]&15
            if not occupied:
                plant.advance(q[0],60)
                assert abs(plant.speed)<.001 and abs(plant.sortspeed)<.001
                emit('plant-stationary',q)
            q=exchange('restored')
            assert q[4]&255==181 and not q[0]&15
            if occupied:
                assert plant.sensors&1
                pulse('ack',2)
                pulse('invalid-clearance',4)
                old=q[4]>>12
                q=pulse('denied-reset',8)
                assert q[4]>>12!=old and not q[0]&64
                q=pulse('inhibited-start',1)
                assert q[4]&255==181 and not q[0]&15
            recover()
        plant=Plant()
        assert plant.advance(0,5)==16 and plant.empty
        q=exchange('ready')
        if q[4]&7==5:recover()
        assert exchange('preflight')[4]&255 in (0,6)
        for case in ['client-loss','occupied','batch']+([] if native else ['controller-stop']):
            plant=Plant()
            plant.advance(0,5)
            q=pulse(case,1)
            assert q[4]&7==1
            turning=0
            for _ in range(110):
                word=q[0]&15
                turning=turning+1 if word&4 else 0
                stride=17 if not turning else (31 if turning==1 else (16 if turning==2 else 24))
                sensors=plant.advance(word,stride)
                q=exchange('gate' if sensors&1 else 'sample')
                if q[4]&7==5:
                    emit('unexpected-fault',q)
                    raise RuntimeError('Fault '+str(q[4]>>3&31))
                if case=='client-loss' and plant.step>=90:
                    assert plant.speed>0 and q[0]&1
                    emit('disconnect-moving',q)
                    loss(False)
                    break
                if case=='occupied' and sensors&1:
                    assert q[4]&7==2 and not q[0]&15
                    loss(True)
                    break
                if case=='controller-stop' and plant.step>=90:
                    assert plant.speed>0 and q[0]&1
                    emit('before-controller-stop',q)
                    t=time.monotonic()
                    (root/'.cache/stop-test').write_text('Stop this simulated application')
                    while time.monotonic()-t<4:
                        if not plc.read_input_registers(0,13):break
                        time.sleep(.02)
                    else:raise RuntimeError('Controller still responding')
                    latency=time.monotonic()-t
                    plc.close()
                    # Explicit headless adapter fault rule, not native desktop behavior.
                    plant.advance(0,60)
                    emit('adapter-zero-on-loss',[0]*13)
                    print('Loss observed in %.3f s; speed after 60 physics steps'%latency,plant.speed)
                    assert abs(plant.speed)<.001 and abs(plant.sortspeed)<.001
                    break
                if case=='batch' and q[4]&7==6:
                    plant.advance(0,10)
                    q=exchange('complete')
                    assert q[0]>>8==0x44 and q[9]&255==19 and not q[0]&15
                    assert plant.tags['ReviewDone']==1 and plant.tags['PassDone']==3 and plant.empty
                    break
            else:raise TimeoutError(case)
        if native:
            assert plc.write_multiple_registers(0,[0,0])
            plc.close()
        print('PASS',flush=True)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if sys.argv[1:]==['--local-control-win']:
        run('control-win',True)
    elif not sys.argv[1:]:run('network')
    else:raise SystemExit('Unexpected argument')

