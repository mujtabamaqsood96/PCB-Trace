# encoding: utf-8
"""CODESYS SP22 ScriptEngine. Build engineering visualization only, no WebVisu or TargetVisu."""
from scriptengine import *
import os,sys,traceback
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dest=os.path.join(root,'plc','hmi')
cache=os.path.join(root,'.cache')
if not os.path.isdir(cache):os.makedirs(cache)
def make(training):
    mode='Training' if training else 'External'
    path=os.path.join(dest,'PCB-HMI-'+mode+'.project')
    if os.path.isfile(path):raise IOError('Move the previous build first: '+path)
    f=open(os.path.join(dest,mode+'.log'),'w')
    def say(*args):
        f.write(' '.join(str(i) for i in args)+'\n')
        f.flush()
    try:
        p=projects.open(os.path.join(root,'plc','PCB-Inspector.project'))
        a=p.active_application
        dev=p.find('Device',True)[0]
        if training:
            p.find('Ethernet',True)[0].remove()
            dev.set_simulation_mode(True)
            assert dev.get_simulation_mode()
        prg=[v for v in a.get_children(False) if v.get_name()=='PLC_PRG'][0]
        source=open(os.path.join(dest,mode+'.st')).read()
        dec,body=source.split('END_VAR')
        prg.textual_declaration.replace(dec+'END_VAR')
        prg.textual_implementation.replace(body.split('END_PROGRAM')[0])
        v=a.create_visualobject('Cell_HMI')
        for k in ('WebVisu','TargetVisu'):
            for x in a.find(k,True):x.remove()
        say(mode,[x.get_name() for x in a.get_children(True)])
        v.begin_modify()
        listing=v.visual_element_list
        navy='132939'
        pale='EAF0F2'
        ink='19384A'
        grey='526B79'
        white='FFFFFF'
        teal='106E62'
        red='AC3835'
        amber='98530D'
        def color(c):
            if c.startswith('@'):return 'PLC_PRG.'+c[1:]
            return 'DWORD#16#FF'+c
        def box(x,y,w,h,text='',bg=white,fg=ink,size=15,tag='',action='',lock=''):
            r=listing.add_element(VisualElementType.Rectangle)
            put=r.set_property
            for k,val in [('X',x),('Y',y),('Width',w),('Height',h)]:put('Position.'+k,val)
            for part in ('Fill','Frame'):
                put('Color variables.Normal state.'+part+' color',color(bg))
            if text:
                put('Texts.Text',text)
                put('Font variables.Size',str(size))
                put('Font variables.Color',color(fg))
            if tag:put('Text variables.Text variable','PLC_PRG.'+tag)
            if lock:put('State variables.Deactivate inputs','PLC_PRG.'+lock)
            if action:
                act=v.input_action_factory.create_execute_st_code(action)
                r.add_input_action(act,InputActionEventType.OnMouseClick)
            return r
        def bind(x,y,w,h,tag,bg=white,fg=ink,size=16,fmt='%s'):
            return box(x,y,w,h,fmt,bg,fg,size,tag)
        def button(x,y,w,label,tag,lock,fill):
            box(x,y,w,48,label,fill,white,16,'','PLC_PRG.'+tag+' := TRUE;',lock)
        box(0,0,1100,690,'',pale)
        box(0,0,1100,70,'',navy)
        box(12,10,314,48,'PCB  /  INSPECTION CELL',navy,white,21)
        box(332,14,294,40,'TRAINING   /   SIMULATED I/O' if training else 'CONTROL WIN   /   MODBUS TCP',navy,'82DDCC',15)
        bind(640,12,202,44,'LinkText','@LinkColor',white,15)
        bind(854,12,226,44,'ModeText','@StateColor',white,19)
        for i,(title,tag,fmt) in enumerate([('BATCH','Epoch','%d'),('ADMITTED','Entries','%d'),('PASS EXIT','Passed','%d'),('REVIEW EXIT','Reviewed','%d'),('PENDING','PendingCount','%d'),('BATCH TIME','ElapsedSec','%d s')]):
            x=20+178*i
            box(x,86,168,33,title,white,grey,14)
            bind(x,119,168,50,tag,white,[ink,ink,teal,amber,ink,ink][i],28,fmt)
        box(20,184,1060,32,'CARRIER TRACE     /     SYNTHETIC IDs  -  INFERRED FROM ORDER     /     FIXTURE VERDICTS',navy,'CDF0E7',14)
        for i,(title,tag,fmt) in enumerate([('GATE TOKEN','GateText','%s'),('LAST RESULT','ResultText','%s'),('MATCHED ID','SelectedID','%03d'),('GATE WAIT','WaitMs','%d ms'),('ROUTE COMMAND','RouteText','%s'),('LAST EXIT','LastRoute','%s')]):
            x=20+178*i
            box(x,216,168,32,title,white,grey,14)
            bind(x,248,168,47,tag,white,'@RouteColor' if i==4 else ink,21,fmt)
        for i,tag in enumerate(['InText','GateBeamText','GoodText','RejectText']):
            bind(20+i*143,308,136,39,tag,'@Beam'+str(i+1),white,14)
        for i,tag in enumerate(['FeedText','BeltText','SortText']):
            bind(592+i*165,308,158,39,tag,white,ink,14)
        bind(20,361,301,50,'AlarmText','@AlarmColor',white,17)
        bind(321,361,759,50,'NextStep',white,ink,15)
        for x,w,l,k,lock,c in [(20,165,'START','UIStart','LockStart',teal),(195,160,'STOP','UIStop','LockStop',red),(365,211,'ACKNOWLEDGE','UIAck','LockAck',ink),(586,262,'CONFIRM EMPTY','UIConfirm','LockCheck',ink),(858,222,'RESET','UIReset','LockReset',amber)]:
            button(x,425,w,l,k,lock,c)
        box(20,488,556,30,'EVENT HISTORY    /    NEWEST FIRST',navy,white,14)
        for i,tag in enumerate(['EventOne','EventTwo','EventThree']):
            bind(20,518+32*i,556,32,tag,white if i!=1 else 'F5F8F9',ink,16)
        box(586,488,494,30,'RECOVERY    /    OPERATOR CHECK',navy,white,14)
        bind(586,518,247,38,'Denials',white,amber,16,'Resets denied   %d')
        bind(833,518,247,38,'Removed',white,ink,16,'Last removal   %d')
        box(586,556,494,29,'Check both belts, including gaps between sensors.',white,ink,15)
        box(586,585,494,29,'Reset leaves the line stopped. Start separately.',white,ink,15)
        if training:
            box(20,628,216,44,'TRAINING INPUTS',pale,grey,14)
            for x,w,tag,expr in [(239,264,'SimBlockLabel','SimBlock'),(511,246,'SimLinkLabel','SimLinkOff')]:
                box(x,628,w,44,'%s','435F73',white,15,tag,'PLC_PRG.'+expr+' := NOT PLC_PRG.'+expr+';')
            box(765,628,315,44,'REMOVE TRAINING CARRIERS',ink,white,15,'','PLC_PRG.SimClear := TRUE;','LockedClear')
        else:
            box(20,628,1060,44,'LOCAL SIMULATION ONLY     /     Ready input is a permissive. Check the OIP connection before operation.',navy,white,15)
        v.end_modify()
        p.save_as(path)
        say('Saved',mode)
        a.build()
        for cat in system.get_message_categories():
            for m in system.get_messages(cat):say(m)
        a.create_boot_application(os.path.join(cache,'Cell-'+mode+'.app'),False,False)
        for cat in system.get_message_categories():
            for m in system.get_messages(cat):say(m)
        p.save()
        p.close()
        say('Done')
    except:
        say(traceback.format_exc())
        raise
    finally:f.close()
make(True)
make(False)

