# encoding: utf-8
"""Run inside the CODESYS 3.5.22.60 scripting engine. Local IDE simulation only."""
from scriptengine import *
import os,sys,traceback
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
f=open(os.path.join(root,'docs','compatibility','ControlWin','cosim.log'),'w')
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
        previous=0
        signals={'GateEye':False,'ExitEye':False,'ReadyBeam':False}
        step=0
        word=0
        start=time.time()
        trips=0
        trace=[]
        for iteration in range(400):
            for bit,k in enumerate(['Motor','Feed']):
                if (word^previous)&(1<<bit):
                    history.extend(['--input',str(step+1)+':'+k+'='+str(bool(word&(1<<bit))).lower()])
            previous=word
            step+=11
            state=world(step)
            tags=state['watch']
            assert tags['RunBelt']==bool(word&1) and tags['FeedBox']==bool(word&2)
            changed=False
            for k in sorted(signals):
                if signals[k]!=tags[k]:
                    changed=True
                    put(k,tags[k])
                    signals[k]=tags[k]
                    if k=='ExitEye' and not tags[k]: trips+=1
            if changed:system.delay(55)
            word=int(oa.read_value('%QW0').split('#')[-1])
            row=dict(step=step,t=round(time.time()-start,3),world=state['finalWorld'],tags=tags,cmd=word,exits=trips)
            if changed or word!=previous:say(step,row['t'],tags,'->',word,trips)
            trace.append(row)
            if trips==10 and word==0:break
            if time.time()-start>115 or (len(trace)>22 and not any(r['cmd'] for r in trace[-20:])):break
        results={k:get(k) for k in ['Stops','Releases','Exits','Blocked','RunBelt','FeedBox']}
        say('CODESYS',results)
        ok=(trips==10 and results==dict(Stops='10',Releases='10',Exits='10',Blocked='FALSE',RunBelt='FALSE',FeedBox='FALSE'))
        with open(os.path.join(folder,'cosim.json' if ok else 'cosim-attempt.json'),'w') as stream:
            json.dump(dict(mode='OIP headless and CODESYS IDE simulation via scripted I/O',ok=ok,results=results,trace=trace),stream,indent=2)
        assert ok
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
