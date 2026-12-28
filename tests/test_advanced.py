"""Offline acceptance audit. No vendor software or PLC access is required."""
import csv
from hashlib import sha256
import json
import pytest
from tools.compare_permission import OUT, ROOT, observed, compare
from tools.verify_faults import load, desktop


def test_clean_checkout():
    record = json.loads((OUT/'checkout.json').read_text())
    for name, digest in record['sha256'].items():
        assert sha256((ROOT/name).read_bytes()).hexdigest() == digest, name
    rows = load(record['trace'])
    assert len(rows) == record['samples']
    assert rows[0]['epoch'] == 0 and rows[0]['sensors'] == 16
    assert all(r['ms'] < s['ms'] for r,s in zip(rows,rows[1:]))
    assert all(r['denials'] == r['alarm'] == r['removed'] == 0 for r in rows)
    proof = desktop(rows,epoch=1,initial=0)
    assert proof['routes'] == record['routes']
    assert proof['batch_ms'] == record['batch_ms']
    assert rows[-1]['state'] == 6 and rows[-1]['output'] == 0


def test_every_permission_output():
    records, summary = compare(observed(OUT/'observed.csv'))
    assert summary['mismatches'] == 0
    assert summary == json.loads((OUT/'summary.json').read_text())
    with (OUT/'comparison.csv').open(newline='') as data:
        assert list(csv.DictReader(data)) == [{k:str(v) for k,v in r.items()} for r in records]
    assert all(r['plc_Release'] == 0 for r in records if
               not r['LinkHealthy'] or not r['ActuatorReady'] or r['Disputed']
               or r['RunID'] != r['SourceRun'] or r['ActualID'] != r['ExpectedID'])


def test_detect_corrupt_input():
    rows = observed(OUT/'observed.csv')
    rows[1]['ResultID'] += 1
    with pytest.raises(AssertionError, match="Input mismatch"):
        compare(rows)


def test_detect_late_pass():
    rows = observed(OUT/'observed.csv')
    late = next(r for r in rows if r['phase']==3 and r['mask'] & 8)
    late['signals'] = 2
    records, summary = compare(rows)
    assert summary['mismatches']==1 and not records[late['scan']]['match']


def test_controller_recovery_evidence():
    data = (OUT/'controller.log').read_text().splitlines()
    assert data[-1]=='PASS'
    for label in ['Ready restored with occupied gate','Occupied reset denied',
                  'Actuator unavailable at gate','Restore alone cannot clear',
                  'Accepted reset clears interlock','New batch']:
        assert any(line.startswith(label) for line in data)

