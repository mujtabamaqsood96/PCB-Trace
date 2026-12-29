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
f=open(os.path.join(cache,'server18.log'),'w')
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
    p=projects.open(os.path.join(folder,'PCB-HMI-Trace.project'))
    dev=p.find('Device',True)[0]
    dev.set_simulation_mode(True)
    if not dev.get_simulation_mode():raise RuntimeError('Simulation required')
    a=p.active_application
    prg=[v for v in a.get_children(False) if v.get_name()=='PLC_PRG'][0]
    dec,body=open(os.path.join(folder,'Trace.st')).read().split('END_VAR')
    def clean(s):return ''.join(s.split())
    if clean(dec+'END_VAR'+body.split('END_PROGRAM')[0])!=clean(prg.textual_declaration.text+prg.textual_implementation.text):
        raise RuntimeError('PLC_PRG mismatch')
    say('PLC_PRG matches source')
    dec+="""    Image : WORD;
    Snapshot : STRING(120);
END_VAR"""
    after="""
Image:=SHL(BYTE_TO_WORD(TestStrokes),8);
Image.0:=Convey; Image.1:=ReviewLamp; Image.2:=SortRun; Image.3:=Feed;
Image.4:=FaultLamp; Image.5:=AckLamp; Image.6:=CheckLamp; Image.7:=TestRepeat;
Snapshot:=WORD_TO_STRING(Image);
"""
    for field in ['Telemetry1','AckFrame','PageAck','Telemetry4','Telemetry5','Telemetry6','Telemetry7','Telemetry8','Telemetry9']:
        after+="Snapshot:=Standard.CONCAT(Standard.CONCAT(Snapshot,','),WORD_TO_STRING("+field+"));\n"
    prg.textual_declaration.replace(dec)
    prg.textual_implementation.replace(body.split('END_PROGRAM')[0]+after)
    p.save_as(os.path.join(cache,'Trace-Sim-'+str(int(time.time()))+'.project'))
    a.build()
    for cat in system.get_message_categories():
        for m in system.get_messages(cat):say(m)
    if not dev.get_simulation_mode():raise RuntimeError('Simulation required')
    oa=online.create_online_application(a)
    def read(k):return oa.read_value('PLC_PRG.'+k)
    def snap():
        return [int(x) for x in read('Snapshot').strip("'").split(',')]
    previous={}
    def prepare(k,v):
        if previous.get(k)!=v:
            oa.set_prepared_value('PLC_PRG.'+k,str(v).upper())
            previous[k]=v
    def write(words):
        bits,key=words[:2]
        for i,k in enumerate(['GateEye','EntryEye','PassEye','ReviewEye','RawReady']):
            prepare(k,bool(bits&(1<<i)))
        for i,k in enumerate(['CmdStart','CmdAck','CmdConfirm','CmdReset','CmdJam','CmdStop']):
            prepare(k,bool(key&(1<<i)))
        values=words[2:5]+[words[5]&255,words[5]>>8]+words[6:]+[key>>8]
        for k,v in zip('FrameID MsgNo MsgJob MsgPocket MsgCode MsgRead MsgResult MsgSource JobTag PageNo'.split(),values):
            prepare(k,v)
        oa.write_prepared_values()
    oa.login(OnlineChangeOption.Try,False)
    server=TcpListener(IPAddress.Loopback,15028)
    client=None
    try:
        oa.start()
        system.delay(400)
        say('IDE simulation',dev.get_simulation_mode(),read('Snapshot'))
        if snap()[1]!=21578:raise RuntimeError('Wrong application')
        server.Start()
        say('LISTENING',server.LocalEndpoint)
        begin=now()
        while now()-begin<720000:
            if os.path.isfile(os.path.join(cache,'finish-trace')):break
            if client is None:
                if not server.Pending():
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
            if h[2:5]!=[0,0,0] or h[5] not in (6,27) or h[6]!=1:raise ValueError('Unexpected request')
            data=packet(stream,h[5]-1)
            if data==[4,0,0,0,10]:
                q=snap()
                reply(stream,h,[4,20]+sum([word(i) for i in q],[]))
            elif data[:6]==[16,0,0,0,10,20] and data[6]==0 and data[7]<32 and data[8]<=17 and data[9] in (0,1,2,4,8,16,32):
                write([data[i]*256+data[i+1] for i in range(6,26,2)])
                reply(stream,h,data[:5])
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
