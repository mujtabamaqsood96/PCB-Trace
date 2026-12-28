"""Read-only recorder for the local commissioning project. Do not run during a client-loss test."""
from datetime import datetime
from pathlib import Path
import csv,sys,time,struct
from pyModbusTCP.client import ModbusClient
dest=Path(__file__).resolve().parents[1]/'evidence/commissioning'
def record(seconds,integrated=False):
    path=dest/(datetime.now().strftime('%Y%m%d-%H%M%S')+'-desktop.csv')
    print(path,flush=True)
    c=ModbusClient(host='127.0.0.1',port=502,timeout=.65,auto_open=False)
    if not c.open():raise RuntimeError('No local PLC')
    t=time.monotonic()
    with path.open('x',newline='') as f:
        log=csv.writer(f)
        log.writerow('ms sensors buttons output speed state alarm epoch denials gate selected entries pockets decisions wait passed reviewed removed blocked strokes repeat'.split())
        prev=None
        while time.monotonic()-t<seconds:
            q=c.read_input_registers(0,10)
            h=c.read_holding_registers(0,2) if q else None
            ms=round(1000*(time.monotonic()-t))
            if not h:
                print('Response lost',ms,c.last_error_as_txt,flush=True)
                break
            if q[1]!=(21572 if integrated else 21571):raise RuntimeError('Wrong simulator signature')
            speed=round(struct.unpack('<f',struct.pack('<HH',*q[2:4]))[0],3)
            row=h+[q[0]&127,speed,q[4]&7,(q[4]>>3)&31,(q[4]>>8)&15,q[4]>>12,q[5]&255,q[5]>>8,q[7]&7,(q[7]>>3)&7,(q[7]>>6)&7,q[8],q[9]&15,(q[9]>>4)&15,q[9]>>8,q[0]>>12,(q[0]>>8)&15,(q[0]>>7)&1]
            log.writerow([ms]+row)
            if prev!=row[:13]+row[14:]:
                prev=row[:13]+row[14:]
                print(ms,*row,flush=True)
                f.flush()
            time.sleep(.012)
    c.close()
if __name__=='__main__':
    if sys.argv[2:] not in ([],['--integrated']):raise SystemExit('Expected seconds [--integrated]')
    record(float(sys.argv[1]) if len(sys.argv)>1 else 60,'--integrated' in sys.argv)
