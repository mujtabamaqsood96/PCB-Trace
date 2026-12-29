"""Offline R1.8 regression checks. Use the trace extra for image decoding."""
from pathlib import Path
from contextlib import closing
import json
import pytest
from station.history import ARCHIVE,append,connect,restore,snapshot

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/trace'


def test_readings_and_cell():
    pytest.importorskip('zxingcpp')
    from station.audit import audit,cell
    assert {**audit(),**cell()}==json.loads((OUT/'summary.json').read_text())


def test_reject_unconfirmed_exit(tmp_path):
    pytest.importorskip('zxingcpp')
    from station.audit import cell
    rows=[json.loads(line) for line in ARCHIVE.read_text().splitlines()]
    for row in rows:
        if 'hr' in row:row['hr'][0]&=~8
    modified=tmp_path/'bad.jsonl'
    modified.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    with pytest.raises(AssertionError):cell(modified)


def test_history(tmp_path):
    path=tmp_path/'sample.db'
    restore(path)
    first=snapshot(path)
    restore(path)
    assert first==snapshot(path)
    assert len(first['runs'])==3 and len(first['events'])==22
    assert len(first['boards'])==5
    prod=[r for r in first['boards'] if r['run'].endswith('-batch')]
    assert [r['confirmed'] for r in prod]==['Review','Pass','Pass','Pass']
    assert all(r['gate_ms']<r['command_ms']<r['exit_ms'] and r['command']==r['confirmed'] for r in prod)
    swap=next(r for r in first['boards'] if r['run'].endswith('-swap'))
    assert (swap['observed'],swap['command'],swap['confirmed'])==(42,None,None)
    with closing(connect(path)) as db:
        row=json.loads(ARCHIVE.read_text().splitlines()[0])
        row['q'][0]^=4
        with pytest.raises(ValueError,match='Conflicting sample'):append(db,row)
    assert snapshot(path)==first


def test_pending_stroke_is_not_a_count(tmp_path):
    path=tmp_path/'partial.db'
    with closing(connect(path)) as db:
        for line in ARCHIVE.read_text().splitlines():
            row=json.loads(line)
            if row['scenario']=='batch':
                append(db,row)
                if row['q'][0]&4:break
    b=snapshot(path)['boards'][0]
    assert b['command']=='Review' and b['confirmed'] is None and b['exit_ms'] is None


def test_build_and_mirror():
    log=(ROOT/'plc/hmi/Trace.log').read_text()
    assert 'Build complete -- 0 errors, 0 warnings' in log
    assert log.rstrip().endswith('Done')
    assert (OUT/'simulation.log').read_text().count('Source matched')==2
    v=json.loads((OUT/'opc.json').read_text())
    assert v['write_test']=='BadNotWritable' and v['passed']==3 and v['reviewed']==1
    assert json.loads((OUT/'services.json').read_text())==dict(opc_pass_notifications=[0,3],browser_board_rows=4,http_post_status=405)

