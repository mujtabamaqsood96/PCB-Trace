"""Build the external PCB carrier cell and a headless twin of its mechanical layout."""
from pathlib import Path
import math, json, zipfile, copy
ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'scene'
DIR.mkdir(exist_ok=True)
source=ROOT/'docs/compatibility/ControlWin/ControlWin-live.oip'
pi=math.pi
io={'GateEye':'%IX0.0','EntryEye':'%IX0.1','PassEye':'%IX0.2','ReviewEye':'%IX0.3','ReadyBeam':'%IX0.4',
    'Convey':'%QX0.0','Feed':'%QX0.3','SortSpeed':'%QD1','SortRun':'%QX0.2',
    'StartKey':'%IX0.5','Jam':'%IX0.6','AckKey':'%IX0.7',
    'ConfirmKey':'%IX1.0','ResetKey':'%IX1.1','StopKey':'%IX1.2'}
def build(external,guard=False):
    with zipfile.ZipFile(source) as src:
        project=json.loads(src.read('project.json'))
        buttons=zipfile.ZipFile(ROOT/'scene'/'controls.zip')
        project['packages'].append('parts/oip.push-button')
        scene=json.loads(src.read('scene.json'))
        base={p['packageId'].split('.')[-1]:p for p in scene['parts']}
        base['push-button']=json.loads(buttons.read('button.json'))
        parts=scene['parts']=[]
        def add(kind,name,pos,angle=0,**kw):
            p=copy.deepcopy(base[kind])
            p.update(id='pt_'+str(len(parts)+1),name=name,position=pos,rotationY=angle)
            p['params'].update(kw)
            for k,v in p['params'].items():
                if external and isinstance(v,str) and v in io:p['params'][k]=io[v]
            parts.append(p)
        add('belt-conveyor','01  Inspection infeed',[0,1.02,0],segments=[[3.4,0]],width=.64,
            speed=.90,runTag='Convey',standHeight=1.02,beltColor='#455565')
        add('box-spawner','PCB carriers',[.35,1.52,0],runTag='Feed',length=.44,width=.31,
            height=.14,mass=.6,boxColor='#158069',boxesPerMinute=50,countTag='Spawned' if guard else '')
        add('belt-conveyor','02  Bidirectional sorter',[3.97,.80,-1.6],-pi/2,
            segments=[[3.2,0]],width=1.12,speed=1.35,runTag='SortRun',speedTag='SortSpeed',
            leftGuard=False,rightGuard=False,beltColor='#64727e')
        def eye(name,x,y,z,angle,tag,nc=False,dist=.80):
            add('diffuse-sensor',name,[x,y,z],angle,tag=tag,normallyClosed=nc,maxRange=dist)
        eye('Link permissive (NC)',.025,1,.37,pi,'ReadyBeam',True)
        eye('Entry ID trigger',.72,1,.37,pi,'EntryEye')
        eye('Gate presence',4.54,.78,0,-pi/2,'GateEye',dist=1.10)
        for sign,label in [(1,'Pass'),(-1,'Review')]:
            eye(label+' confirmation',4.54,.78,.67*sign,-pi/2,label+'Eye',dist=1.10)
            add('despawner',label.upper()+' collection',[3.97,.8,sign*1.47],pi/2,
                width=1.12,length=.24,countTag='' if external else label+'Done')
        for i,(face,tag,color) in enumerate([
            ('START','StartKey','#0a9e69'),('STOP','StopKey','#ae2929'),('JAM','Jam','#ee8442'),
            ('ACK','AckKey','#d0a32e'),('CHECK','ConfirmKey','#3673b8'),('RESET','ResetKey','#36a5c2')]):
            add('push-button',face,[.46+i*.40,.87,.43],tag=tag,text=face,buttonColor=color,
                momentary=tag!='Jam')
        name='PCB-Line' if external else 'PCB-Check'
        if guard:name='PCB-Guarded'
        project['name']='PCB inspection | '+('Control Win' if external else 'Offline verification')
        if not external:
            scene.pop('plcs',None)
            project.update(stScanMs=20,program=['plc/PLC_PRG.st'])
        with zipfile.ZipFile(DIR/(name+'.oip'),'w',zipfile.ZIP_DEFLATED) as out:
            for f in buttons.namelist():
                if f.startswith('parts/'):out.writestr(f,buttons.read(f))
            for f in src.namelist():
                if f not in ('project.json','scene.json'):out.writestr(f,src.read(f))
            out.writestr('scene.json',json.dumps(scene,indent=2))
            out.writestr('project.json',json.dumps(project,indent=2))
            if not external:
                program=(ROOT/'plc'/'offline.st').read_text()
                if guard:
                    program=program.replace('PassDone,ReviewDone','Spawned,PassDone,ReviewDone')
                    program=program.replace('IF ConfirmNow AND','IF (Spawned = PassDone + ReviewDone) AND ConfirmNow AND')
                out.writestr('plc/PLC_PRG.st',program)
if __name__=='__main__':
    build(False)
    build(False,True)
    build(True)


