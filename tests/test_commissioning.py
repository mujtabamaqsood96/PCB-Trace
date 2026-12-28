import pytest
from tools.verify_faults import desktop, load, recovery, verify

def test_commissioning_records():
    assert len(verify()['desktop']['routes']) == 4

def test_reject_extra_stroke():
    rows = load('20261229-025124-desktop.csv')
    next(r for r in rows if r['epoch']==4 and r['blocked']==1)['strokes']=2
    with pytest.raises(AssertionError):
        desktop(rows)

def test_reject_restart_at_occupied_gate():
    rows = load('20261229-024833-control-win.csv')
    next(r for r in rows if r['event']=='inhibited-start')['output'] |= 1
    with pytest.raises(AssertionError):
        recovery(rows)

