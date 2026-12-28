# encoding: utf-8
"""Run inside the CODESYS 3.5.22.60 scripting engine. Local IDE simulation only."""
from scriptengine import *
import os,sys,traceback
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
f=open(os.path.join(root,'docs','compatibility','ControlWin','codesys-drop.log'),'w')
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
    import time,json
    from System.Diagnostics import Process, ProcessStartInfo
    folder=os.path.join(root,'docs','compatibility','ControlWin')
    exe=os.path.join(os.environ['LOCALAPPDATA'],'Programs','open-industry-project','oip-headless.exe')
    history=[]
    def world(step):
        args=['--project','"'+os.path.join(folder,'ControlWin-logic.oip')+'"','--program','"'+os.path.join(folder,'wire.st')+'"','--steps',str(step),'--watch','GateEye','--watch','ExitEye','--watch','ReadyBeam','--watch','RunBelt','--watch','FeedBox']+history
        info=ProcessStartInfo(exe,' '.join(args))
        info.UseShellExecute=False
        info.CreateNoWindow=True
        info.RedirectStandardOutput=True
        info.RedirectStandardError=True
        proc=Process.Start(info)
        out=proc.StandardOutput.ReadToEnd()
        err=proc.StandardError.ReadToEnd()
        proc.WaitForExit()
        if proc.ExitCode: raise Exception(err)
        return json.loads(out)
    def put(k,b):
        oa.set_prepared_value('PLC_PRG.'+k,'TRUE' if b else 'FALSE')
        oa.write_prepared_values()
    def get(k):return oa.read_value('PLC_PRG.'+k).split('#')[-1]
    oa.login(OnlineChangeOption.Try,False)
    try:
        oa.start()
        system.delay(150)
        def observe(label,expected):
            system.delay(180)
            actual=[get(k) for k in ['RunBelt','FeedBox','Blocked','Stops','Releases','Exits']]
            say(label,actual)
            assert actual==expected
        tags=world(11)['watch']
        assert tags['ReadyBeam'] and not tags['GateEye']
        put('ReadyBeam',True)
        system.delay(70)
        assert oa.read_value('%QW0').split('#')[-1]=='3'
        history.extend(['--input','12:Motor=true','--input','12:Feed=true','--input','37:Feed=false'])
        moving=world(57)
        say('OIP step 57',moving['products'],moving['watch'])
        assert moving['products']==1 and moving['watch']['RunBelt'] and not moving['watch']['GateEye']
        assert get('RunBelt')=='TRUE'
        put('ReadyBeam',False)
        observe('Ready removed during travel',['FALSE','FALSE','TRUE','0','0','0'])
        history.extend(['--input','58:Motor=false'])
        stopped=world(80)
        say('OIP step 80',stopped['products'],stopped['watch'])
        assert not stopped['watch']['RunBelt'] and not stopped['watch']['FeedBox']
        put('ReadyBeam',True)
        observe('Ready restored',['FALSE','FALSE','TRUE','0','0','0'])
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
