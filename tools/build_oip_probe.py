"""Build an offline ten-carrier smoke test with MIT-licensed OIP catalog parts."""
import json
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
folder = root / 'docs' / 'compatibility'
src = zipfile.ZipFile(root / '.cache' / 'CartonTransfer.oip')
parts = [p for p in json.loads(src.read('scene.json'))['parts']
         if p['id'] in ['pt_1', 'pt_2', 'pt_3', 'pt_7']]
for item in parts:
    item.pop('parent', None)
belt, feeder, eye, counter = parts
belt['params'].update(runTag='RunBelt', accelTime=0.1, decelTime=0.1)
feeder['params'].update(runTag='FeedBox', countTag='Supplied')
eye['params']['tag'] = 'GateEye'
eye['position'][0] = 1.55
counter['position'] = [2.85,0.8,0]
counter['params']['countTag'] = 'Exits'
program = '''PROGRAM Main
VAR
  GateEye, FeedBox, RunBelt, Holding, PreviousEye : BOOL;
  HoldTimer : TON;
  Supplied, Exits, Stops, Releases, Clears : DINT;
END_VAR
FeedBox := (Supplied = Exits) AND (Supplied < 10);
IF GateEye AND NOT PreviousEye THEN
  Holding := TRUE;
  Stops := Stops + 1;
END_IF;
HoldTimer(IN := Holding, PT := T#500ms);
IF HoldTimer.Q THEN
  Holding := FALSE;
  Releases := Releases + 1;
END_IF;
IF NOT GateEye AND PreviousEye THEN
  Clears := Clears + 1;
END_IF;
RunBelt := NOT Holding AND (Exits < 10);
PreviousEye := GateEye;
END_PROGRAM
'''
checks = [{'eventually':True,'within':60,'tag':key,'equals':i}
          for key in ['Stops','Releases','Clears','Exits'] for i in range(1,11)]
checks.extend({'at':61,'tag':key,'equals':10} for key in
              ['Supplied','Stops','Releases','Clears','Exits'])
checks.extend({'at':61,'tag':key,'equals':False} for key in
              ['GateEye','Holding','RunBelt'])
test = {'name':'Ten sensor holds and restarts','duration':62,'checks':checks}
proj = {'version':9,'name':'Project DT - Offline conveyor check',
        'packages':[p for p in json.loads(src.read('project.json'))['packages']
                    if p!='parts/oip.push-button'],
        'scene':'scene.json','stScanMs':20,'program':['plc/program.st'],
        'tests':['tests/hold.test.json']}
with zipfile.ZipFile(folder/'Conveyor-offline.oip','w',zipfile.ZIP_DEFLATED) as out:
    for path in src.namelist():
        if any(path.startswith(p+'/') for p in proj['packages']):
            out.writestr(path,src.read(path))
    for path, value in [('project.json',proj),('scene.json',{'version':4,'parts':parts}),
                        ('tests/hold.test.json',test)]:
        out.writestr(path,json.dumps(value,indent=2))
    out.writestr('plc/program.st',program)
    out.write(folder/'OIP-LICENSE.txt','LICENSE.txt')
(folder/'Offline-controller.st').write_text(program,encoding='utf8')

# Dedicated Modbus client scene, with no internal program or automatic release.
import copy
exit_eye = copy.deepcopy(eye)
exit_eye.update(id='pt_8',name='Exit beam')
exit_eye['position'][0]=2.38
exit_eye['params']['tag']='%IX0.1'
parts.append(exit_eye)
eye['params']['tag']='%IX0.0'
belt['params']['runTag']='%QX0.0'
feeder['params'].update(runTag='%QX0.1',countTag='')
counter['params']['countTag']=''
plc={'name':'Main','runsOn':'plc','protocol':'poll','connect':True}
proj['name']='Project DT - External Modbus test'
for k in ('program','tests','stScanMs'):
    proj.pop(k)
with zipfile.ZipFile(folder/'Conveyor-external.oip','w',zipfile.ZIP_DEFLATED) as out:
    for path in src.namelist():
        if any(path.startswith(p+'/') for p in proj['packages']):
            out.writestr(path,src.read(path))
    out.writestr('project.json',json.dumps(proj,indent=2))
    out.writestr('scene.json',json.dumps({'version':4,'parts':parts,'plcs':[plc]},indent=2))
    out.write(folder/'OIP-LICENSE.txt','LICENSE.txt')

# Run the identical, unmapped PLC_PRG logic with two virtual beams first.
eye['params']['tag']='GateEye'
exit_eye['params']['tag']='ExitEye'
feeder['params']['runTag']='FeedBox'
belt['params']['runTag']='RunBelt'
proj.update(name='Project DT - Two beam logic check',stScanMs=20,
            program=['plc/PLC_PRG.st'],tests=['tests/logic.test.json'])
test['checks']=[c for c in checks if c['tag'] not in ['Supplied','Clears']]
test['checks'].extend([{'at':61,'tag':t,'equals':False}
                       for t in ['ExitEye','Blocked','FeedBox']])
with zipfile.ZipFile(folder/'Controller-check.oip','w',zipfile.ZIP_DEFLATED) as out:
    for path in src.namelist():
        if any(path.startswith(p+'/') for p in proj['packages']):
            out.writestr(path,src.read(path))
    out.writestr('project.json',json.dumps(proj,indent=2))
    out.writestr('scene.json',json.dumps({'version':4,'parts':parts},indent=2))
    out.writestr('tests/logic.test.json',json.dumps(test,indent=2))
    out.write(folder/'PLC_PRG.st','plc/PLC_PRG.st')
    out.write(folder/'OIP-LICENSE.txt','LICENSE.txt')
