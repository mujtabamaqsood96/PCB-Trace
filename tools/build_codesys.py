# encoding: utf-8
from scriptengine import *
import os,sys,traceback
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if not os.path.isdir(os.path.join(root,'.cache')): os.makedirs(os.path.join(root,'.cache'))
f=open(os.path.join(root,'.cache','build.log'),'w')
def say(*a):
    f.write(' '.join(str(v) for v in a)+chr(10))
    f.flush()
def run():

    temp=os.path.join(root,'.cache','build_pcb.project')
    if os.path.exists(os.path.join(root,'plc','PCB-Inspector-rebuilt.project')): raise IOError('Move prior rebuild first')
    p=projects.create(temp,True)
    p.add('Device',4096,'0000 0004','3.5.22.60')
    dev=p.find('Device',True)[0]
    app=p.active_application
    dev.add('Ethernet',110,'0000 0002','4.2.0.0')
    eth=p.find('Ethernet',True)[0]
    eth.add('ModbusServer',115,'0000 0002','4.6.0.0')
    mb=p.find('ModbusServer',True)[0]
    lm=app.get_library_manager()
    say('libraries',[str(x) for x in lm.get_libraries()])
    if not any(str(x)=="#Standard" for x in lm.get_libraries()):
        lm.add_library('Standard, 3.5.22.0 (System)')
    for d,opts in [(eth,{0:'[127, 0, 0, 1]',1:'[255, 0, 0, 0]',10:"'Loopback Pseudo-Interface 1'",12:'"Loopback Pseudo-Interface 1"'}),(mb,{8:'FALSE',3:'2',4:'10',0:'750'})]:
        for c in d.connectors:
            for param in c.host_parameters:
                if param.id in opts:
                    param.value=opts[param.id]
                    say(param.name,param.value)
    prg=app.create_pou("PLC_PRG",PouType.Program)
    source=open(os.path.join(root,'plc','PLC_PRG.st')).read()
    dec,code=source.split('END_VAR')
    say('added',[str(x) for x in lm.get_libraries()])
    prg.textual_declaration.replace(dec+'END_VAR')
    prg.textual_implementation.replace(code.split('END_PROGRAM')[0])
    tc=app.create_task_configuration()
    task=tc.create_task('MainTask')
    task.pous.add('PLC_PRG')
    say('task', task.interval,task.kind_of_task)
    task.interval='t#20ms'
    directory=os.path.join(root,'plc')
    try:
        dev.set_gateway_and_device_name('Gateway-1',os.environ['COMPUTERNAME'])
        say('local gateway set')
    except:
        say('Select local gateway manually')
    p.save_as(os.path.join(directory,'PCB-Inspector-rebuilt.project'))
    say('saved')
    app.build()
    for cat in system.get_message_categories():
        for m in system.get_messages(cat):
            say(m)
    say('built')
    app.create_boot_application(os.path.join(root,'.cache','PCB-Codegen.app'),False,False)
    for cat in system.get_message_categories():
        for m in system.get_messages(cat):
            say(m)
    say('complete')
    p.close()
try:
    run()
    say('DONE')
except:
    say(traceback.format_exc())
finally:
    f.close()

