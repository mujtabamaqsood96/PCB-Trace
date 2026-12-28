from cell import board,incident,simulate,score

def rows(events,name):
    return [e for e in events if e['event']==name]
def routes(events):
    return [e['route'] for e in rows(events,'exit')]
def test_T01():
    for p in 'ABC':
        stream=simulate([board(i+1,i*20,8,['PASS','FAIL'][i%2]) for i in range(10)],p)
        assert routes(stream)==['PASS','REVIEW']*5 and not score(stream,set())['wrong']
def test_T02():
    e=simulate(incident('swap'),'A')
    assert routes(e)==['PASS','REVIEW'] and score(e,{41})['escaped']==1
    assert [d['selected'] for d in rows(e,'decision')]==[42,41]
def test_T03():
    e=simulate(incident('swap'))
    assert routes(e)==['REVIEW','PASS'] and rows(e,'decision')[0]['wait']==300
    assert score(e,{41})['wrong']==0
def test_T04():
    assert routes(simulate(incident('good'),'B'))==['REVIEW','PASS']
    e=simulate(incident('good'))
    assert routes(e)==['PASS','PASS'] and rows(e,'decision')[0]['wait']==300
def test_T05():
    for t,expected in [(69,'PASS'),(70,'PASS'),(71,'REVIEW')]:
        e=simulate([board(1,0,t)])
        assert routes(e)==[expected] and bool(rows(e,'late'))==(t==71)
def test_T06():
    assert routes(simulate([board(1,delay=None)]+[board(i,20*i) for i in range(2,5)]))==['REVIEW']+['PASS']*3
def test_T07():
    b=board(41)
    b['messages']+=[[12,41,41,'PASS'],[15,100,41,'PASS']]
    e=simulate([b])
    assert rows(e,'duplicate_number') and rows(e,'duplicate_content') and len(rows(e,'decision'))==1
def test_T08():
    for v,w in [('PASS','FAIL'),('FAIL','PASS')]:
        b=board(41,verdict=v)
        b['messages'].append([13,42,41,w])
        e=simulate([b])
        assert routes(e)==['REVIEW'] and rows(e,'conflict')
def test_T09():
    b=board(1)
    b['messages'].append([70,2,1,'FAIL'])
    e=simulate([b])
    assert routes(e)==['PASS'] and rows(e,'alert')[0]['id']==1
def test_T10():
    b=board(1,delay=None)
    b['messages']=[[5,2,200,'PASS'],[7,1,1,'PASS','old']]
    e=simulate([b])
    assert routes(e)==['REVIEW'] and rows(e,'stale') and rows(e,'unknown')
def test_T11():
    e=simulate([board(1,reader=None),board(2,20,10,'FAIL')])
    assert routes(e)==['REVIEW']*2 and rows(e,'decision')[0]['selected'] is None
def test_T12():
    for plan,f in [([board(1),board(1,20)],'entry'),([board(1,reader=2),board(2,20)],'sequence')]:
        e=simulate(plan,actions={70:['reset']})
        assert rows(e,'fault')[0]['reason']==f and rows(e,'reset_denied') and not routes(e)
def test_T13():
    e=simulate([board(1)],jam={1})
    assert rows(e,'fault')[0]['t']==75 and not routes(e) and len(rows(e,'decision'))==1
def test_T14():
    e=simulate([board(1),board(2,20)],jam={1},actions={76:['ack','reset'],77:['clear','reconcile','reset'],100:['start']})
    assert len(rows(e,'reset_denied'))==1 and rows(e,'ready')[0]['t']==77 and len(rows(e,'manual'))==1
    assert routes(e)==['PASS'] and rows(e,'gate')[1]['t']==100
def test_T15():
    e=simulate([board(i,i*10) for i in range(1,13)])
    assert any(b['t']>b['requested'] for b in rows(e,'admit'))
    for k in ['gate','admit','exit']:
        r=rows(e,k)
        assert [b['id'] for b in r]==list(range(1,13))
        assert all(y['t']-x['t']>=20 for x,y in zip(r,r[1:]))
def test_T16():
    assert simulate(incident('swap'))==simulate(incident('swap'))
def test_T17():
    e=simulate(incident('good'))
    assert score(e,{41})['escaped']!=score(e,set())['escaped'] and e==simulate(incident('good'))
def test_T18():
    assert score(simulate(incident('false')),{41})['escaped']==1
def test_T20():
    assert score(simulate(incident('good')),set())['rate'] is None
    assert score(simulate(incident('good'),until=62),set())['unresolved']==[41,42]
def test_exit_feedback_and_link():
    for attrs in [dict(feedback='REVIEW'),dict(echo=2)]:
        e=simulate([board(1,**attrs)])
        assert not routes(e) and rows(e,'fault')[0]['reason']=='feedback'
    e=simulate([board(1)],actions={61:['disconnect'],66:['restore','reset']})
    assert rows(e,'fault') and rows(e,'reset_denied') and not routes(e)

