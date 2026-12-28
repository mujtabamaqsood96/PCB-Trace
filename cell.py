"""Indexed reference line. Time is expressed in 50 ms ticks. No truth labels here."""
from collections import deque
import heapq

def board(serial,at=0,delay=10,verdict='PASS',**options):
    return dict(id=serial,at=at,messages=[] if delay is None else
                [[delay,serial,serial,verdict]],**options)

def incident(case):
    return [board(41,0,66 if case!='false' else 11,'FAIL' if case=='swap' else 'PASS'),
            board(42,20,9)]

def simulate(plan,policy='C',*,jam=(),actions=None,until=None,session='reference'):
    assert policy in 'ABC' and len(policy)==1 and 1<=len(plan)<=1000
    events=[]
    def log(kind,b=None,**data):
        events.append(dict(t=t,event=kind,id=b,**data))
    pending=deque(plan)
    zones=[None]*3
    active=deque()
    admitted=set()
    closed=set()
    seen=set()
    results={}
    queue=deque()
    disputed=set()
    mail=[]
    gate=None
    token=0
    fault=None
    ack=checked=False
    running=healthy=True
    blocked=set(jam)
    actions=actions or {}
    def trip(reason):
        nonlocal fault,running,ack,checked
        fault=reason
        running=ack=checked=False
        log('fault',gate['id'] if gate else None,reason=reason)
    def finish(manual=False):
        nonlocal gate
        b=gate['id']
        assert b==active.popleft()
        log('manual' if manual else 'exit',b,token=token,route='REVIEW' if manual else gate['route'])
        closed.add(b)
        gate=None
    def receive(num,b,v,origin):
        info=dict(number=num,verdict=v,source=origin)
        if origin!=session: return log('stale',b,**info)
        if num in seen:return log('duplicate_number',b,**info)
        seen.add(num)
        if b not in admitted:return log('unknown',b,**info)
        prior=results.get(b)
        committed=b in closed or (gate and gate['id']==b and 'fire' in gate)
        if prior and prior[0]!=v:
            log('alert' if committed else 'conflict',b,**info)
            if not committed:disputed.add(b)
        elif prior:
            log('duplicate_content',b,**info)
        elif committed:log('late',b,**info)
        else:log('result',b,**info)
        if not prior:results[b]=(v,num,t)
        if policy=='A':queue.append((b,v,num,t))
    end=plan[-1]['at']+600 if until is None else until
    for t in range(end+1):
        for action in actions.get(t,[]):
            log('operator',action=action)
            if action=='disconnect':
                healthy=False
                trip('link')
            elif action=='restore':healthy=True
            elif action=='clear':blocked.clear()
            elif action=='ack' and fault:ack=True
            elif action=='reconcile' and fault and ack and healthy and not blocked:
                if gate:finish(True)
                if fault=='entry':
                    log('entry_rejected',pending.popleft()['id'])
                checked=True
                log('checked')
            elif action=='reset':
                if fault and ack and checked and healthy and not blocked and not gate:
                    fault=None
                    log('ready')
                else:log('reset_denied')
            elif action=='start' and not fault and healthy:
                running=True
                log('start')
        if running and gate and 'fire' in gate:
            age=t-gate['fire']
            if age>=5 and gate['id'] not in blocked:
                if gate['feedback']!=gate['route'] or gate['echo']!=token:trip('feedback')
                else:finish()
            elif age>=15:trip('stroke')
        if running:
            for index in (2,1,0):
                pos=zones[index]
                if not pos or t-pos[1]<20:continue
                item=pos[0]
                b=item['id']
                if index==2:
                    if gate:continue
                    token+=1
                    reader=item.get('reader',b)
                    gate=dict(id=b,reader=reader,since=t,extra=item)
                    zones[index]=None
                    log('gate',b,token=token,reader=reader)
                    if reader and reader!=active[0]:
                        trip('sequence')
                        break
                elif not zones[index+1]:
                    zones[index]=None
                    zones[index+1]=(item,t)
                    log('zone',b,zone=index+2)
            if running and pending and pending[0]['at']<=t and not zones[0]:
                item=pending[0]
                b=item['id']
                if not b or b<1 or b in admitted:trip('entry')
                else:
                    zones[0]=(pending.popleft(),t)
                    active.append(b)
                    admitted.add(b)
                    log('admit',b,requested=item['at'])
                    for m in item['messages']:
                        heapq.heappush(mail,(t+m[0],m[1],len(mail),m[2],m[3],m[4] if len(m)>4 else session))
        while mail and mail[0][0]==t:
            _,n,_,b,v,origin=heapq.heappop(mail)
            receive(n,b,v,origin)
        if running and gate and 'fire' not in gate:
            b=gate['id']
            wait=t-gate['since']
            msg=None
            if not gate['reader']:reason='unreadable'
            elif policy!='A' and b in disputed:reason='disputed'
            elif policy=='A' and queue:
                msg=queue.popleft()
                reason='fifo'
            elif policy!='A' and b in results:
                msg=(b,*results[b])
                reason='matched'
            elif policy=='B':reason='unavailable'
            elif wait>=10:reason='timeout'
            else:continue
            selected,v,n,when=msg or (None,None,None,None)
            route='PASS' if v=='PASS' else 'REVIEW'
            gate.update(fire=t,route=route,feedback=gate['extra'].get('feedback',route),
                        echo=gate['extra'].get('echo',token))
            log('decision',b,token=token,route=route,reason=reason,selected=selected,
                number=n,received=when,wait=50*wait)
        if not pending and not active and not mail and t>=max(actions,default=0):break
    return events

def score(events,bad):
    admitted={e['id'] for e in events if e['event']=='admit'}
    exits={e['id']:e['route'] for e in events if e['event'] in ('exit','manual')}
    passes={b for b,v in exits.items() if v=='PASS'}
    used=[e for e in events if e['event']=='decision' and e['selected'] is not None]
    defects=len(admitted & bad)
    escaped=len(passes & bad)
    return dict(admitted=len(admitted),defects=defects,passed=len(passes),review=len(exits)-len(passes),
        escaped=escaped,rate=escaped/defects if defects else None,
        unnecessary=len(exits.keys()-passes-bad),used=len(used),
        wrong=sum(e['selected']!=e['id'] for e in used),unresolved=sorted(admitted-exits.keys()))

