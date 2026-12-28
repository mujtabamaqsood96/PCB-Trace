"""Local PCB-Inspector test only. The second holding register is the operator panel."""
from pyModbusTCP.client import ModbusClient
from pathlib import Path
import time, csv, struct, sys
from datetime import datetime

def run(mode):
    if not __debug__:raise RuntimeError('Enable validation by running Python without -O')
    if mode not in ['read','run','jam','recover','start','stop','watch']:
        raise ValueError('Unrecognized commissioning mode')
    out=Path(__file__).resolve().parents[1]/'evidence/live'
    out.mkdir(exist_ok=True,parents=True)
    client=ModbusClient(host='127.0.0.1',port=502,timeout=1,unit_id=1)
    filename=out/(datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+mode+'.csv')
    started=time.monotonic()
    prev=None
    with filename.open('x',newline='') as f:
        log=csv.writer(f)
        log.writerow('ms sensors keys outputs speed state alarm epoch denials gate selected result verdict entries pockets decisions reason wait pass review removed'.split())
        def sample():
            nonlocal prev
            q=client.read_input_registers(0,10)
            if not q or q[1]!=21570: raise RuntimeError(('Missing PCB-Inspector signature',q))
            i,j=client.read_holding_registers(0,2)
            speed=round(struct.unpack('<f',struct.pack('<HH',*q[2:4]))[0],3)
            row=[i,j,q[0],speed,q[4]&7,(q[4]>>3)&31,(q[4]>>8)&15,q[4]>>12,q[5]&255,q[5]>>8,q[6]&255,q[6]>>8,q[7]&7,(q[7]>>3)&7,(q[7]>>6)&7,q[7]>>9,q[8],q[9]&15,(q[9]>>4)&15,q[9]>>8]
            ms=round(1000*(time.monotonic()-started))
            log.writerow([ms]+row)
            if prev!=row[:16]+row[17:]:
                print(ms,*row,flush=True)
                prev=row[:16]+row[17:]
                f.flush()
            return row
        held=0
        def key(n):
            nonlocal held
            if not client.is_open:raise RuntimeError('Session closed')
            if not client.write_single_register(1,n): raise RuntimeError(client.last_error_as_txt)
            held=n
            time.sleep(.085)
            return sample()
        def pulse(n,base=0):
            key(n|base)
            return key(base)
        a=sample()
        if mode=='read':return
        if mode=='watch':
            for _ in range(360):time.sleep(.02);sample()
            return
        if a[1]!=0:raise RuntimeError('Operator register busy')
        try:
            if mode=='recover':
                assert a[0]==16 and a[4]==5
                a=pulse(2)
                assert a[2]&32
                a=pulse(4)
                assert a[2]&64
                a=pulse(8)
                time.sleep(.65)
                a=sample()
                assert a[4:6]==[0,0] and not (a[2]&15)
                return
            if mode=='stop':
                pulse(32)
                return
            assert a[0]==16 and a[4] in [0,6] and not a[5]
            a=pulse(1)
            assert a[4]==1
            if mode=='start':return
            jam=False
            while time.monotonic()-started<38:
                time.sleep(.015)
                a=sample()
                if mode=='jam' and a[4]==2 and not jam:
                    jam=True
                    key(16)
                    pulse(1,16)
                if a[4]==5:
                    if not jam:raise RuntimeError(('Unexpected alarm',a))
                    assert a[5]==21 and a[14]==1 and a[17:19]==[0,0]
                    denied=a[7]
                    pulse(2,16)
                    pulse(8,16)
                    a=pulse(1,16)
                    assert a[7]!=denied and a[4]==5 and a[2]&32 and not (a[2]&15) and a[14]==1
                    return
                if a[4]==6:
                    assert a[12:15]==[4]*3 and a[17:19]==[3,1] and mode=='run'
                    return
            raise TimeoutError()
        finally:
            if client.is_open and held:client.write_single_register(1,0)
            client.close()
if __name__=='__main__':
    run(sys.argv[1] if len(sys.argv)>1 else 'read')
