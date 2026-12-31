"""Baseline: lighting-normalised image differencing against the golden board.

Uses the same registration and crops as the CNN. Tuned on validation boards only,
to the CNN's own false-reject and review rates on good validation boards.
"""
import json

import cv2
import numpy as np

from .dataset import CACHE
from .pipeline import CELLS, FAIL, MODEL, PASS, UNCERTAIN, Inspector, normalise, pair


SHIFT, EDGE = 2, 5     # Best of 27 variants tried on validation boards (kernel, statistic, shift search)


def differences(c, golden):
    """Per site: the largest 3x3-averaged absolute difference, at the best local shift within 2 cells."""
    a, g = normalise(c).astype(np.float32), normalise(golden).astype(np.float32)[:, EDGE:-EDGE, EDGE:-EDGE]
    best = np.full(len(a), np.inf)
    for dy in range(-SHIFT, SHIFT+1):
        for dx in range(-SHIFT, SHIFT+1):
            d = np.abs(a[:, EDGE+dy:CELLS-EDGE+dy, EDGE+dx:CELLS-EDGE+dx]-g).mean(-1)
            best = np.minimum(best, [cv2.blur(m, (3, 3), borderType=cv2.BORDER_REFLECT_101).max() for m in d])
    return best


class Differencer:
    def __init__(self, golden, tuned=None):
        self.golden = golden
        self.tuned = tuned or json.loads((MODEL/'baseline.json').read_text())

    def score(self, c):
        return float(((differences(c, self.golden)-self.tuned['mean'])/self.tuned['std']).max())

    def __call__(self, c):
        s = self.score(c)
        return FAIL if s >= self.tuned['fail'] else PASS if s < self.tuned['pass'] else UNCERTAIN, s


def tune():
    with np.load(CACHE/'validation.npz') as z:
        data, bad = z['crops'], (z['labels'] > 0).any(1)
    cnn = Inspector()
    raw, risk = [], []
    for c in data:
        c = c/255.
        raw.append(differences(c, cnn.golden))
        risk.append(1-cnn.net.run(None, {'pair': pair(c, cnn.golden)})[0][:, 0].min())
    raw, risk = np.array(raw), np.array(risk)
    mean, std = raw[~bad].mean(0), raw[~bad].std(0)
    score = ((raw-mean)/std).max(1)
    good = np.sort(score[~bad])[::-1]
    rejected = int((risk[~bad] >= cnn.thresholds['fail']).sum())
    held = int((risk[~bad] >= cnn.thresholds['pass']).sum())      # rejected or sent to review
    out = dict(mean=mean.tolist(), std=std.tolist(), fail=float((good[rejected-1]+good[rejected])/2 if rejected else good[0]+1e-6),
               matched=dict(good_boards=int((~bad).sum()), cnn_good_rejected=rejected, cnn_good_review=held-rejected))
    out['pass'] = float((good[held-1]+good[held])/2) if held else out['fail']
    out['matched'].update(baseline_good_rejected=int((score[~bad] >= out['fail']).sum()),
                          baseline_good_review=int(((score[~bad] >= out['pass']) & (score[~bad] < out['fail'])).sum()),
                          baseline_defects_passed=int((score[bad] < out['pass']).sum()), defects=int(bad.sum()))
    (MODEL/'baseline.json').write_text(json.dumps(out, indent=1)+'\n', newline='\n')
    print(out['matched'])


if __name__ == '__main__':
    tune()
