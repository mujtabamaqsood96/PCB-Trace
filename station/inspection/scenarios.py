"""Board images and trays for the connected test.

prepare() writes neutral image names and trays.json for the bench, and truth.json for the scorer.
The bench never opens truth.json.
"""
import json
import zipfile

import cv2

from .dataset import DEFECTS
from .render import ROOT, Renderer

OUT = ROOT/'evidence/inspection/cell'
CASES = ('batch', 'swap', 'duplicate', 'masked', 'defects', 'uncertain', 'dark', 'crowded')


def prepare(out=OUT):
    from .pipeline import Inspector
    out.mkdir(parents=True)
    truth, trays, inspector = {}, {}, Inspector()
    with Renderer() as r:
        def add(seed, serial, defects=(), light='normal', mask=False, frame=None):
            name = f'board-{len(truth)+1:02}.png'
            frame = r.frame(seed, light, serial, defects, mask) if frame is None else frame
            if not cv2.imwrite(str(out/name), frame[:, :, ::-1]):
                raise OSError(name)
            truth[name] = dict(serial=serial, seed=seed, light=light, masked=mask, defects=list(defects))
            return name
        good = [add(6_000_001+i, 41+i) for i in range(4)]
        double = add(6_000_005, 41)
        masked = add(6_000_002, 42, mask=True)
        bad = [add(6_000_010+i, 41+i, [r.defect(6_000_010+i, k)]) for i, k in enumerate(DEFECTS)]
        # Picked because the model is unsure about it: the first hard-lit good board scored code 3.
        seed = next(s for s in range(6_100_000, 6_100_400) if inspector(r.frame(s, 'hard', 43)).code == 3)
        unsure = add(seed, 43, light='hard')
        dark = add(6_000_004, 44, light='lamp off', frame=(r.frame(6_000_004, serial=44)*.02).astype('uint8'))
    trays.update(batch=good, swap=[good[1], good[0], good[2], good[3]], duplicate=[good[0], double, good[2], good[3]],
                 masked=[good[0], masked, good[2], good[3]], defects=bad, uncertain=[good[0], good[1], unsure, good[3]],
                 dark=[good[0], good[1], good[2], dark], crowded=good)
    (out/'trays.json').write_text(json.dumps(trays, indent=1)+'\n', newline='\n')
    (out/'truth.json').write_text(json.dumps(truth, indent=1)+'\n', newline='\n')


def crowded_scene():
    """Copy of the cell with the spawner 0.13 m further along, so carriers follow more closely."""
    path = ROOT/'.cache/PCB-Crowded.oip'
    with zipfile.ZipFile(ROOT/'scene/PCB-Check.oip') as a, zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as b:
        for name in a.namelist():
            data = a.read(name)
            if name == 'scene.json':
                scene = json.loads(data)
                scene['parts'][1]['position'][0] += .13
                data = json.dumps(scene).encode()
            b.writestr(name, data)
    return path


if __name__ == '__main__':
    prepare()
    print('Wrote', OUT)
