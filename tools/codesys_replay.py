# encoding: utf-8
"""Run inside the CODESYS 3.5.22.60 scripting engine. Local IDE simulation only."""
from scriptengine import *
import os,sys,traceback
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
f=open(os.path.join(root,'docs','compatibility','ControlWin','codesys-replay.log'),'w')
def say(*a):
    f.write(' '.join(str(v) for v in a)+chr(10))
    f.flush()
def run():
    p=projects.open(os.path.join(root,'docs','compatibility','ControlWin','DT-Conveyor.project'))
    dev=p.find('Device',True)[0]
    app=p.active_application
    dev.set_simulation_mode(True)
    if not dev.get_simulation_mode(): raise RuntimeError("IDE simulation required")
    say('Simulation enabled', dev.get_simulation_mode())
    oa=online.create_online_application(app)
    import json, time
    events=json.load(open(os.path.join(root,'docs','compatibility','external-client-to-python.json')))['events']
    gates=[e['t'] for e in events if e['event'].startswith('gate covered')]
    exits=[e['t'] for e in events if e['event']=='exit cleared']
    assert len(gates)==len(exits)==10
    oa.login(OnlineChangeOption.Try,False)
    def get(k): return oa.read_value('PLC_PRG.'+k).split('#')[-1]
    def put(k,b):
        oa.set_prepared_value('PLC_PRG.'+k,'TRUE' if b else 'FALSE')
        oa.write_prepared_values()
    def wait(t):
        while time.time()-start<t:
            system.delay(10)
    def check(label,values):
        keys=['RunBelt','FeedBox','Stops','Releases','Exits','Blocked']
        if label in ['hold','release','exit']: keys=keys[:1]
        if label in ['start']: keys=keys[:2]
        obs=[get(k) for k in keys]
        say(round(time.time()-start,3),label,zip(keys,obs))
        assert [str(x).upper() for x in values[:len(keys)]]==obs
    try:
        oa.start()
        system.delay(250)
        start=time.time()
        say('warm up',[get(k) for k in ['RunBelt','FeedBox','Stops','Releases','Exits','Blocked']])
        check('waiting',[False,False,0,0,0,False])
        start=time.time()
        put('ReadyBeam',True)
        system.delay(100)
        check('start',[True,True,0,0,0,False])
        for i in range(10):
            wait(gates[i])
            put('GateEye',True)
            system.delay(70)
            check('hold',[False,False,i+1,i,i,False])
            system.delay(630)
            check('release',[True,False,i+1,i+1,i,False])
            put('GateEye',False)
            wait(exits[i]-.35)
            put('ExitEye',True)
            wait(exits[i])
            put('ExitEye',False)
            system.delay(100)
            check('exit',[i<9,i<9,i+1,i+1,i+1,False])
        system.delay(600)
        check('finished',[False,False,10,10,10,False])
        put('ReadyBeam',False)
        system.delay(100)
        put('ReadyBeam',True)
        system.delay(100)
        check('loss latched',[False,False,10,10,10,True])
    finally:
        oa.stop()
        oa.logout()
        p.close()
try:
    run()
    say('DONE')
except:
    say(traceback.format_exc())
    raise
finally:
    f.close()
