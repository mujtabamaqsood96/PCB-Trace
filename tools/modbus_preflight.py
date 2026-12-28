"""Local Modbus bench. This is an independent diagnostic, never a CODESYS result.

Use --self-test for a loopback check. Without it, start the external OIP
scene after the listener is ready. No connections to physical controllers.
"""
import argparse
import json
import time
from pathlib import Path
from threading import Event, Lock
from pyModbusTCP.client import ModbusClient
from pyModbusTCP.server import DataBank, ModbusServer

class Inputs(DataBank):
    def __init__(self):
        super().__init__(h_regs_size=1, i_regs_size=1)
        self.received = Event()
        self.last_write = 0
        self.writes = 0
        self.lock = Lock()

    def set_holding_registers(self, address, word_list, srv_info=None):
        result = super().set_holding_registers(address,word_list,srv_info)
        if result and srv_info is not None:
            with self.lock:
                self.last_write=time.monotonic()
                self.writes+=1
                self.received.set()
        return result

def check(port, internal):
    bank=Inputs()
    server=ModbusServer(host='127.0.0.1',port=port,no_block=True,data_bank=bank)
    client=None
    trace=[]
    def log(event):
        trace.append(dict(t=round(time.monotonic()-origin,4),event=event))
    mode='python-self-test' if internal else 'external-client-to-python'
    report={'mode':mode,'port':port,'events':trace,'ok':False}
    server.start()
    print('Listening on loopback',port,flush=True)
    origin=time.monotonic()
    previous=0
    stops=releases=exits=0
    release_at=None
    feed_until=0
    last_exit=0
    try:
        if internal:
            client=ModbusClient(host='127.0.0.1',port=port,timeout=1)
            assert client.write_multiple_registers(0,[0])
        if not bank.received.wait(timeout=540):
            raise TimeoutError('No holding-register writes received')
        origin=time.monotonic()
        feed_until=origin+0.45
        last_exit=origin
        log('connected')
        while exits<10:
            now=time.monotonic()
            if now-last_exit>12:
                raise TimeoutError('No exit for 12 seconds')
            if internal:
                elapsed=now-last_exit
                value=1 if 0.15<=elapsed<0.8 else 2 if 0.9<=elapsed<1.05 else 0
                assert client.write_multiple_registers(0,[value])
            if now-bank.last_write>1:
                raise TimeoutError('Client stopped writing')
            value=bank.get_holding_registers(0,1)[0] & 3
            if value&1 and not previous&1:
                assert stops==exits, 'Unexpected gate arrival'
                stops+=1
                release_at=now+0.5
                log('gate covered / stop requested')
            if release_at and now>=release_at:
                assert value&1,'Gate cleared while held'
                release_at=None
                releases+=1
                log('release requested')
            if previous&2 and not value&2:
                assert releases==exits+1, 'Unexpected exit'
                exits+=1
                feed_until=now+0.45
                last_exit=now
                log('exit cleared')
            output=int(release_at is None and exits<10)
            if now<feed_until and stops==exits and exits<10:
                output|=2
            bank.set_input_registers(0,[output])
            if internal:
                assert client.read_input_registers(0,1)==[output]
            previous=value
            time.sleep(0.01)
        report['ok']=stops==releases==exits==10
        time.sleep(0.2)
    except Exception as error:
        report['error']=str(error)
        raise
    finally:
        bank.set_input_registers(0,[0])
        if client: client.close()
        server.stop()
        report.update(stops=stops,releases=releases,exits=exits,writes=bank.writes)
        out=Path(__file__).resolve().parents[1]/'docs'/'compatibility'/(mode+'.json')
        out.write_text(json.dumps(report,indent=2),encoding='utf8')
        print({k:v for k,v in report.items() if k!='events'})

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test',action='store_true')
    parser.add_argument('--port',type=int)
    args=parser.parse_args()
    check(args.port or (15020 if args.self_test else 502),args.self_test)
