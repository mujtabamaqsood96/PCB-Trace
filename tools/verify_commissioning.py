# encoding: utf-8
"""Run the external HMI program only in IDE simulation, with local test inputs."""
from scriptengine import *
import os, time, traceback
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
log=open(os.path.join(root,'evidence','commissioning','ide-simulation.log'),'w')
def say(*args):
    log.write(' '.join(str(x) for x in args)+'\n')
    log.flush()
def test():
    p=projects.open(os.path.join(root,'plc','hmi','PCB-HMI-Commissioning.project'))
    dev=p.find('Device',True)[0]
    dev.set_simulation_mode(True)
    if not dev.get_simulation_mode():raise RuntimeError('Simulation required')
    say('IDE simulation only. No Modbus client.')
    oa=online.create_online_application(p.active_application)
    def read(k):return oa.read_value('PLC_PRG.'+k).split('#')[-1].upper()
    def put(**kwargs):
        for k,b in kwargs.items():oa.set_prepared_value('PLC_PRG.'+k,str(b).upper())
        oa.write_prepared_values()
        system.delay(75)
    def check(note,**kwargs):
        actual={k:read(k) for k in kwargs}
        say(note,actual)
        for k in kwargs:assert actual[k]==str(kwargs[k]).upper(),k
    def wait(k,value):
        start=time.time()
        while read(k)!=str(value).upper():
            if time.time()-start>2:raise RuntimeError('Timed out '+k+' '+read(k))
            system.delay(10)
    oa.login(OnlineChangeOption.Try,False)
    try:
        oa.start()
        system.delay(300)
        put(ReadyBeam=True)
        check('Idle',ReadyBeam=True,State=0,LockStart=False)
        put(UIStart=True)
        put(EntryEye=True)
        put(EntryEye=False)
        put(GateEye=True)
        # The gate stays occupied when the release request is replayed after 60 ms.
        wait('State',5)
        check('Repeated request under held presence',State=5,Alarm=21,GateEye=True,StrokeCount=1,RepeatCount=1,Decisions=1,Passed=0,Reviewed=0)
        put(UIAck=True)
        put(GateEye=False)
        put(UIConfirm=True)
        put(UIReset=True)
        put(UIStart=True)
        put(EntryEye=True)
        put(EntryEye=False)
        put(GateEye=True)
        # Sampling several IDE fields in sequence can outlast the 300 ms hold.
        wait('State',3)
        put(ReadyBeam=False)
        check('Ready lost during routing',Alarm=22,State=5,GateID=41,Entries=1,Convey=False,SortRun=False,Decisions=1)
        put(ReadyBeam=True)
        check('Ready restored with occupied gate',GateEye=True,LockStart=True,Alarm=22,State=5,SortRun=False,Decisions=1)
        put(UIAck=True)
        put(UIConfirm=True)
        put(UIReset=True)
        put(UIStart=True)
        check('Occupied reset denied',Acked=True,Checked=False,Denials=1,State=5,Decisions=1,Convey=False,SortRun=False)
        put(GateEye=False)
        put(UIConfirm=True)
        check('Clearance',Checked=True,Removed=1)
        put(UIReset=True)
        check('Stationary reset',Alarm=0,State=0,Convey=False,SortRun=False)
        put(UIStart=True)
        check('Separate start',Epoch=3,State=1,Convey=True)
        put(UIStop=True)
        check('HMI stop',Alarm=24,State=5,Convey=False,SortRun=False)
        say('PASS')
    finally:
        oa.stop()
        oa.logout()
        p.close()
try:test()
except:
    say(traceback.format_exc())
    raise
finally:log.close()
