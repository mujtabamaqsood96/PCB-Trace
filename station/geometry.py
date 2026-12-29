"""Cross-check the archived digital I/O against reconstructed OIP trajectories."""
import csv
import json
import zipfile
from .motion import TRACK, ROOT, rows


def inspect(track=TRACK):
    with zipfile.ZipFile(ROOT/'scene/PCB-Check.oip') as scene:
        parts=json.loads(scene.read('scene.json'))['parts']
    dimensions=parts[1]['params']
    hx,hy,hz=[dimensions[k]/2 for k in ['length','height','width']]
    sensors=[parts[i] for i in [5,4,6,8]]
    def intersects(p,eye):
        # For this axis-aligned scene, the entry beam points down -Z.
        # Gate and exit beams point down -X. OIP puts beams 100 mm above brackets.
        x,y,z=eye['position']
        d=eye['params']['maxRange']
        if abs(p[1]-y-.1)>hy:return False
        if eye['params']['tag']=='EntryEye':
            return abs(p[0]-x)<=hx and z-d-hz<=p[2]<=z+hz
        return abs(p[2]-z)<=hz and x-d-hx<=p[0]<=x+hx

    tracks={}
    with track.open(newline='') as stream:
        for a in csv.DictReader(stream):
            key=(a['case'],int(a['sample']),int(a['step']))
            bodies=tracks.setdefault(key,{})
            body=int(a['body'])
            if body in bodies:raise ValueError('Duplicate carrier in sample')
            bodies[body]=[float(a[axis]) for axis in 'xyz']
    cases={}
    for r in rows():
        case=r['scenario']
        bodies=tracks.pop((case,r['n'],r['step']),{})
        hits=[[k for k,p in bodies.items() if intersects(p,eye)] for eye in sensors]
        mask=sum(bool(ids)<<i for i,ids in enumerate(hits))
        if mask!=(r['hr'][0]&15) or any(len(ids)>1 for ids in hits):
            raise ValueError(('Beam disagreement',case,r['step'],hits))
        cases.setdefault(case,[]).append(dict(n=r['n'],step=r['step'],ms=r['ms'],bodies=bodies,
            hits=hits,mask=mask,passed=r['q'][9]&15,reviewed=r['q'][9]>>4&15,
            alarm=r['q'][4]>>3&31,observed=r['hr'][6],expected=r['q'][5]&255))
    if tracks:raise ValueError('Unmatched observations')
    return cases


def experiment(cases):
    batch=cases['batch']
    def count(samples):
        last=edges=0
        for r in samples:
            now=r['mask']&12
            edges+=(now&~last).bit_count()
            last=now
        return edges
    return dict(beam_checks=4*sum(map(len,cases.values())),
                poses=sum(len(r['bodies']) for group in cases.values() for r in group),
                batch_edges=count(batch),even_edges=count(batch[::2]),odd_edges=count(batch[1::2]),
                plc_exits=batch[-1]['passed']+batch[-1]['reviewed'])


def build():
    cases=inspect()
    print(experiment(cases))
    template=(ROOT/'static/motion.html').read_text('utf8')
    (ROOT/'Carrier Replay.html').write_text(template.replace('__TRACKS__',json.dumps(cases,separators=(',',':'))),'utf8')


if __name__=='__main__':build()

