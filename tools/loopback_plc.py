# encoding: utf-8
"""CODESYS ScriptEngine. Local FC04/FC16 adapter for the IDE simulator only."""
from scriptengine import *
from System import Array, Byte
from System.Net import IPAddress
from System.Net.Sockets import TcpListener, SelectMode
from System.Diagnostics import Stopwatch
import os, time, traceback
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
folder=os.path.join(root,'plc','hmi')
cache=os.path.join(root,'.cache')
f=open(os.path.join(cache,'server-test.log'),'w')
clock=Stopwatch.StartNew()
def now():return int(clock.ElapsedMilliseconds)
def say(*args):
    f.write(str(now())+' '+' '.join(str(i) for i in args)+'\n')
    f.flush()

def packet(stream,n):
    buf=Array.CreateInstance(Byte,n)
    pos=0
    while pos<n:
        length=stream.Read(buf,pos,n-pos)
        if not length:raise IOError('Short frame')
        pos+=length
    return list(buf)
def word(n):return [n>>8,n&255]
def reply(stream,header,pdu):
    out=Array[Byte](header[:4]+word(len(pdu)+1)+[1]+pdu)
    stream.Write(out,0,len(out))

def main():
    p=projects.open(os.path.join(folder,'PCB-HMI-Commissioning.project'))
    dev=p.find('Device',True)[0]
    dev.set_simulation_mode(True)
    if not dev.get_simulation_mode():raise RuntimeError('Simulation required')
    a=p.active_application
    prg=[v for v in a.get_children(False) if v.get_name()=='PLC_PRG'][0]
    dec,body=open(os.path.join(folder,'Commissioning.st')).read().split('END_VAR')
    # The simulator's mapped inputs are read-only in ST. Gate the raw bit locally.
    dec=dec.replace('ReadyBeam AT %IX0.4','RawReady AT %IX0.4')
    # Add a test-only input watchdog and a one-read snapshot. No edits saved to disk.
    dec+="""
    Refresh, ReadyBeam : BOOL;
    Missing : Standard.TON;
    TripMs, Image : WORD;
    Snapshot : STRING(120);
END_VAR"""
    before="""
Missing(IN:=NOT Refresh,PT:=T#750ms);
Refresh:=FALSE;
IF Missing.Q AND ReadyBeam THEN TripMs:=TIME_TO_WORD(Missing.ET); END_IF;
ReadyBeam:=RawReady AND NOT Missing.Q;
"""
    after="""
Image:=SHL(BYTE_TO_WORD(TestStrokes),8);
Image.0:=Convey; Image.1:=ReviewLamp; Image.2:=SortRun; Image.3:=Feed;
Image.4:=FaultLamp; Image.5:=AckLamp; Image.6:=CheckLamp; Image.7:=TestRepeat;
Snapshot:=WORD_TO_STRING(Image);
"""
    for field in ['Telemetry1','0','0','Telemetry4','Telemetry5','Telemetry6','Telemetry7','Telemetry8','Telemetry9','TripMs','DINT_TO_WORD(LogSeq)','16#4853']:
        after+="Snapshot:=Standard.CONCAT(Standard.CONCAT(Snapshot,','),WORD_TO_STRING("+field+"));\n"
    prg.textual_declaration.replace(dec)
    prg.textual_implementation.replace(before+body.split('END_PROGRAM')[0]+after)
    a.build()
    for cat in system.get_message_categories():
        for m in system.get_messages(cat):say(m)
    if not dev.get_simulation_mode():raise RuntimeError('Simulation required')
    oa=online.create_online_application(a)
    def read(k):return oa.read_value('PLC_PRG.'+k)
    def snap():
        return [int(x) for x in read('Snapshot').strip("'").split(',')]
    def write(bits,key):
        for i,k in enumerate(['GateEye','EntryEye','PassEye','ReviewEye','RawReady']):
            oa.set_prepared_value('PLC_PRG.'+k,str(bool(bits&(1<<i))).upper())
        for i,k in enumerate(['UIStart','UIAck','UIConfirm','UIReset']):
            if key&(1<<i):oa.set_prepared_value('PLC_PRG.'+k,'TRUE')
        oa.set_prepared_value('PLC_PRG.Refresh','TRUE')
        oa.write_prepared_values()
    oa.login(OnlineChangeOption.Try,False)
    server=TcpListener(IPAddress.Loopback,15022)
    client=None
    try:
        oa.start()
        system.delay(400)
        say('IDE simulation',dev.get_simulation_mode(),read('Snapshot'))
        if snap()[1]!=21571:raise RuntimeError('Wrong application')
        server.Start()
        say('LISTENING',server.LocalEndpoint)
        begin=now()
        last=None
        while now()-begin<240000:
            if os.path.isfile(os.path.join(cache,'finish-loopback')):break
            if os.path.isfile(os.path.join(cache,'stop-test')):
                say('Before stop',read('ModeText'),read('Convey'))
                say('Stop requested')
                oa.stop()
                say('Stopped',oa.application_state)
                break
            if client is None:
                if not server.Pending():
                    if last is not None and now()-last>650:
                        q=snap()
                        if q[4]&255==181:
                            say('Alarm 22 observed after last write (ms)',now()-last,'image',q[0],'timer',q[10])
                            last=None
                    system.delay(8)
                    continue
                client=server.AcceptTcpClient()
                client.NoDelay=True
                client.ReceiveTimeout=1000
                stream=client.GetStream()
                say('Connected')
            if not client.Client.Poll(0,SelectMode.SelectRead):
                system.delay(4)
                continue
            if client.Available==0:
                client.Close()
                client=None
                say('Disconnected')
                continue
            h=packet(stream,7)
            if h[2:5]!=[0,0,0] or h[5] not in (6,11) or h[6]!=1:raise ValueError('Unexpected request')
            data=packet(stream,h[5]-1)
            if data==[4,0,0,0,13]:
                q=snap()
                reply(stream,h,[4,26]+sum([word(i) for i in q],[]))
            elif data[:6]==[16,0,0,0,2,4] and data[6]==data[8]==0 and data[7]<32 and data[9] in (0,1,2,4,8):
                write(data[7],data[9])
                last=now()
                reply(stream,h,data[:5])
                if data[9]:say('HMI input',data[9],'sensors',data[7])
            else:reply(stream,h,[data[0]|128,3])
    finally:
        if client is not None:client.Close()
        server.Stop()
        try:oa.stop()
        except:pass
        oa.logout()
        p.close()
        say('closed')
try:main()
except:
    say(traceback.format_exc())
    raise
finally:f.close()
