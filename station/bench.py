"""Local OIP headless commissioning. The PLC alone controls routing."""
from datetime import datetime
from contextlib import closing
import argparse
import json
import subprocess
import time
import cv2

from pyModbusTCP.client import ModbusClient
from tools.loopback_tests import Plant
from .history import append, connect, ROOT
from .reader import read, OUT


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(native=False, cases=('swap','freeze','batch')):
    if not __debug__:
        raise RuntimeError("Assertions required for the OIP driver")
    if native:
        subprocess.run(['powershell.exe','-NoProfile','-Command',
            "$t=Get-NetTCPConnection -LocalPort 502 -State Listen -ErrorAction Stop; "
            "if (($t|Measure-Object).Count -ne 1 -or (Get-Process -Id $t.OwningProcess).Name -ne 'CODESYSControlService' "
            "-or (Get-NetTCPConnection -LocalPort 502 -State Established -ErrorAction SilentlyContinue)){exit 1}"],check=True)
    name=datetime.now().strftime('%Y%m%d-%H%M%S')
    plc=ModbusClient(host='127.0.0.1',port=502 if native else 15028,unit_id=1,timeout=3,auto_open=False)
    def image():
        q=plc.read_input_registers(0,10)
        require(q and q[1]==21578,('Wrong test PLC or no response',q))
        return q
    require(plc.open(),'Start the local Trace simulator')
    q=image()
    require(q[4]&7 in (0,5,6) and not q[0]&15,'Controller is busy')
    if native:
        require(plc.read_holding_registers(0,10)==[0]*10,'Input words in use')
    frame=q[2]
    hr=[0]*10
    def post(page=0):
        hr[1]=(hr[1]&255)|(page<<8)
        require(plc.write_multiple_registers(0,hr),'Write failed')
        time.sleep(.045 if native else .028)
        for _ in range(6):
            val=image()
            if val[3]>>8==page and (val[2]==frame or not hr[0]&16):
                return val
            time.sleep(.015)
        raise RuntimeError(('No acknowledgement',val,hr))

    path=ROOT/'.cache'/(name+'-cell.jsonl')
    print(path,flush=True)
    with closing(plc),closing(connect()) as db,path.open('x') as out:
        info=post(1)
        job=info[5]
        def save(**fields):
            rec=dict(meta,**fields)
            out.write(json.dumps(rec,separators=(',',':'))+'\n')
            out.flush()
            append(db,rec)
        def advance(word=0,steps=1,cmd=0,packet=None):
            nonlocal frame,hr
            sensors=plant.advance(word,steps)
            frame=frame%65535+1
            hr=[sensors,cmd,frame]+(packet or [0]*6)+[job]
            return post()
        def recover():
            nonlocal plant
            plant=Plant()
            for key in [0,2,0,4,0,8,0]:
                x=advance(cmd=key)
            require(x[4]&255==0 and not x[0]&15,('Reset failed',x))
        if q[4]&7==5:
            recover()
        for case in cases:
            # Fixed input tray. A swap moves the second image ahead of the first.
            order=[2,1,3,4] if case=='swap' else [1,2,3,4]
            images=iter([cv2.imread(str(OUT/'labels'/f'tray-{i}.png'),0) for i in order])
            results=iter([(41,1 if case=='swap' else 2),(42,1),(43,1),(44,1)])
            plant=Plant()
            job=job%65535+1
            meta=dict(run=name+'-'+case,job=job,scenario=case,engine='Control Win' if native else 'CODESYS IDE')
            start=time.monotonic()
            n=0
            def sample(q):
                nonlocal n
                save(n=n,ms=round(1000*(time.monotonic()-start)),step=plant.step,
                     hr=hr[:],q=q,bins=[int(plant.tags[k]) for k in ('PassDone','ReviewDone')])
                n+=1
            q=advance(steps=5)
            require(plant.empty and plant.sensors==16, 'Scene must start empty')
            baseline=post(1)[9]
            q=advance(cmd=1)
            sample(q)
            require(q[4]&7==1,('Start failed',q))
            first=post(2+baseline%16)
            require(first[6]==2 and first[9]==(baseline+1)%65536,'Missing start marker')
            events=[[baseline,*first[5:9]]]
            baseline=(baseline+1)%65536
            turning=0
            for _ in range(140):
                word=q[0]&15
                turning=turning+1 if word&4 else 0
                stride=17 if not turning else (31 if turning==1 else (16 if turning==2 else 24))
                message=None
                if q[4]&7==2:
                    gate=q[5]&255
                    pocket=gate-40
                    observed=read(next(images))
                    result,code=next(results)
                    message=[pocket,job,pocket+(code<<8),observed,result,job]
                q=advance(word,stride,packet=message)
                sample(q)
                if message or q[4]&7 in (5,6): print(case,plant.step,q,flush=True)
                if case=='freeze' and plant.step>=90:
                    require(word&1 and plant.speed>0,'Freeze must occur in motion')
                    # Keep reading. No fresh physics step is produced.
                    for _ in range(40):
                        time.sleep(.025)
                        q=image()
                        sample(q)
                        if q[4]&7==5:break
                    require(q[4]&255==181 and not q[0]&15,('Stale detection',q))
                    plant.advance(0,60)
                    require(abs(plant.speed)<.001 and abs(plant.sortspeed)<.001,'Plant moving')
                    break
                if q[4]&7==5:
                    require(case=='swap' and q[4]&255==165 and q[5]==41+256*42
                            and not q[0]&15 and not q[9]&255,('Unexpected fault',q,hr))
                    break
                if q[4]&7==6:
                    q=advance(steps=10)
                    sample(q)
                    require(case=='batch' and q[9]&255==19 and q[0]>>8==68 and plant.empty
                            and plant.tags['ReviewDone']==1 and plant.tags['PassDone']==3,('Exit audit',q,plant.tags))
                    break
            else:raise TimeoutError(case)
            info=post(1)
            total=info[9]
            count=(total-baseline)%65536
            require(0<count<=16 and info[5]==job,('Ring overrun or lost job',info,count))
            for i in range(baseline,baseline+count):
                page=post(2+i%16)
                require(page[9]==total,'Event buffer changed during read')
                events.append([i%65536,*page[5:9]])
            save(events=events,summary=info,stopped=not (abs(plant.speed)>.001 or abs(plant.sortspeed)>.001))
            print(case,events,flush=True)
            if q[4]&7==5:recover()
        require(plc.write_multiple_registers(0,[0]*10),'Final clear failed')
    return path


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--local-control-win',action='store_true')
    run(parser.parse_args().local_control_win)

