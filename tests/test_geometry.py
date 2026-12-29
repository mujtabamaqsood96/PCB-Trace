import csv
import json
import pytest

from station.geometry import inspect, experiment, TRACK, ROOT


def test_replay_evidence():
    cases=inspect()
    assert experiment(cases)==dict(beam_checks=332,poses=117,batch_edges=4,even_edges=1,odd_edges=3,plc_exits=4)
    gates=[r['hits'][0] for r in cases['batch'] if r['observed']]
    assert gates==[[1],[2],[3],[4]]
    exits=[r['hits'][2] or r['hits'][3] for r in cases['batch'] if r['mask']&12]
    assert exits==gates
    assert cases['swap'][-1]['hits'][0]==[1] and cases['swap'][-1]['observed']==42
    assert cases['freeze'][-1]['bodies']==cases['freeze'][-2]['bodies']
    html=(ROOT/'static/motion.html').read_text('utf8').replace('__TRACKS__',json.dumps(cases,separators=(',',':')))
    assert html==(ROOT/'Carrier Replay.html').read_text('utf8')


def test_missing_exit_pose_fails(tmp_path):
    path=tmp_path/'bad.csv'
    with TRACK.open(newline='') as f:
        data=list(csv.reader(f))
    with path.open('w',newline='') as f:
        csv.writer(f).writerows(r for r in data if r[:2]!=['batch','16'])
    with pytest.raises(ValueError,match='Beam disagreement'):
        inspect(path)

