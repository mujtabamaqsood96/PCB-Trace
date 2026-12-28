# encoding: utf-8
"""CODESYS ScriptEngine runs the HMI PLC program against OIP's headless physics.
The sensor bridge does not run any routing logic. IDE simulation mode only."""
from scriptengine import *
import os, sys, json, time, traceback
from System.Diagnostics import Process,ProcessStartInfo
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
results=os.path.join(root,'evidence','commissioning')
if not os.path.isdir(results):os.makedirs(results)
exe=os.path.join(os.environ['LOCALAPPDATA'],'Programs','open-industry-project','oip-headless.exe')
f=open(os.path.join(results,'coupled.log'),'w')
def say(*args):
    f.write(' '.join(str(x) for x in args)+'\n')
    f.flush()
sensors=['GateEye','EntryEye','PassEye','ReviewEye','ReadyBeam']
watch=sensors+['PassDone','ReviewDone','Convey','Feed','SortRun','SortSpeed']
class Plant(object):
    def __init__(self):
        self.step=0
        self.prev=0
        self.history=[]
    def advance(self,word,n):
        word=word&15
        for i,name in enumerate(['Motor','ReverseMove','Turn','Spawn']):
            if (word^self.prev)&(1<<i):
                self.history+=['--input',str(self.step+1)+':'+name+'='+str(bool(word&(1<<i))).lower()]
        self.prev=word
        self.step+=n
        args=['--project','"'+os.path.join(root,'scene','PCB-Check.oip')+'"','--program','"'+os.path.join(root,'tools','cell_wire.st')+'"','--steps',str(self.step)]
        for k in watch:args.extend(['--watch',k])
        info=ProcessStartInfo(exe,' '.join(args+self.history))
        info.UseShellExecute=False
        info.CreateNoWindow=True
        info.RedirectStandardOutput=True
        info.RedirectStandardError=True
        p=Process.Start(info)
        out=p.StandardOutput.ReadToEnd()
        err=p.StandardError.ReadToEnd()
        p.WaitForExit()
        if p.ExitCode:raise RuntimeError(err)
        tags=json.loads(out)['watch']
        assert bool(word&1)==tags['Convey'] and bool(word&8)==tags['Feed'] and bool(word&4)==tags['SortRun']
        if word&4:assert abs(tags['SortSpeed']-(-1.85 if word&2 else 1.85))<0.01
        return tags
def main():
    p=projects.open(os.path.join(root,'plc','hmi','PCB-HMI-Commissioning.project'))
    device=p.find('Device',True)[0]
    device.set_simulation_mode(True)
    if not device.get_simulation_mode():raise RuntimeError('Simulation only')
    oa=online.create_online_application(p.active_application)
    def get(k):
        return oa.read_value(k if k.startswith('%') else 'PLC_PRG.'+k).split('#')[-1].upper()
    def put(**fields):
        for k,v in fields.items():oa.set_prepared_value('PLC_PRG.'+k,str(v).upper())
        oa.write_prepared_values()
        system.delay(30)
    def check(label,**expect):
        measured={k:get(k) for k in expect}
        say(label,measured)
        for k in expect:assert measured[k]==str(expect[k]).upper(),k
    oa.login(OnlineChangeOption.Try,False)
    trace=[]
    try:
        oa.start()
        system.delay(200)
        for case in ('occupied','production'):
            plant=Plant()
            last=plant.advance(0,5)
            assert last['ReadyBeam'] and not any(last[k] for k in sensors[:4])
            put(**{k:last[k] for k in sensors})
            put(UIStart=True)
            begin=time.time()
            word=int(get('%QW0'))
            assert word&1
            turning=0
            for i in range(260):
                # Cover the infeed beam and the narrower exit beams on different
                # sampling grids. The PLC's real timers are never rescaled.
                turning=turning+1 if word&4 else 0
                stride=17 if not turning else (31 if turning==1 else (16 if turning==2 else 24))
                tags=plant.advance(word,stride)
                changes={k:tags[k] for k in sensors if tags[k]!=last[k]}
                if changes:put(**changes)
                if case=='occupied' and tags['GateEye']:put(ReadyBeam=False)
                new=int(get('%QW0'))
                elapsed=round(time.time()-begin,3)
                trace.append(dict(case=case,step=plant.step,wall=elapsed,tags=tags,command=word,reply=new))
                if changes or word!=new:say(case,plant.step,elapsed,changes,word,'->',new)
                if case=='occupied' and tags['GateEye']:
                    # Halt the test link before the 300 ms verdict. No scene reset or new pocket.
                    assert not new&15
                    system.delay(800)
                    stalled=plant.advance(0,60)
                    assert stalled['GateEye'] and not stalled['PassEye'] and not stalled['ReviewEye']
                    check('Loss at occupied gate',State=5,Alarm=22,SortRun=False,Convey=False)
                    put(**{k:stalled[k] for k in sensors})
                    put(UIAck=True)
                    put(UIConfirm=True)
                    put(UIReset=True)
                    put(UIStart=True)
                    check('Ready restored with same physical pocket',GateEye=True,Alarm=22,LockStart=True,State=5,Denials=1,Entries=2,Passed=0,Reviewed=0)
                    empty=Plant().advance(0,5)
                    assert not any(empty[k] for k in sensors[:4])
                    put(**{k:empty[k] for k in sensors})
                    put(UIConfirm=True)
                    put(UIReset=True)
                    check('Recovered after removal',State=0,Removed=2,Convey=False,SortRun=False)
                    break
                if new&16:raise RuntimeError('Alarm '+get('Alarm'))
                if tags['PassDone']+tags['ReviewDone']==4 and not new&15:
                    check('Completed batch',Entries=4,Pocket=4,Passed=3,Reviewed=1,Decisions=4,StrokeCount=4,RepeatCount=4,State=6)
                    assert tags['PassDone']==3 and tags['ReviewDone']==1
                    say('OIP collection',tags)
                    break
                last=tags
                word=new
            else:raise RuntimeError('Timeout')
        say('PASS')
    finally:
        with open(os.path.join(results,'coupled.json'),'w') as out:json.dump(trace,out,indent=2)
        oa.stop()
        oa.logout()
        p.close()
try:main()
except:
    say(traceback.format_exc())
    raise
finally:f.close()
