"""Inspect one camera frame: register, crop 16 sites, compare each with a golden board.

Only pixels come in. No board seed, defect list or expected ID is accepted here.
Message codes: 1 pass, 2 fail, 3 uncertain. None means there is no usable image,
so no message is sent and the PLC's existing 500 ms timeout sends the board to review.
"""
from dataclasses import dataclass, field
from functools import cached_property
import json
from pathlib import Path

import numpy as np

MODEL = Path(__file__).resolve().parent/'model'
CELLS = 48
TYPES = ('ok', 'missing', 'shifted', 'reversed', 'bridge')
PASS, FAIL, UNCERTAIN = 1, 2, 3
REACH = 13                      # Fiducial search range in pixels
_o = np.arange(-10, 11)
_dy, _dx = np.meshgrid(_o, _o, indexing='ij')
_r = np.hypot(_dx, _dy)
DISC = np.stack([_dy[_r <= 4.5], _dx[_r <= 4.5]])
RING = np.stack([_dy[(_r >= 8.5) & (_r <= 10)], _dx[(_r >= 8.5) & (_r <= 10)]])


def layout():
    return json.loads((MODEL/'layout.json').read_text())


def extent(site):
    return {'qfp': 97, 'soic': max(site['w'], 62)}.get(site['kind'], max(site['w'], site['h']))+10


def register(frame, fiducials, origin=30):
    """Return the 2x3 map from board to camera pixels, or None if it cannot be trusted."""
    gray = frame.astype(np.float64)@np.array([.3, .59, .11])/255
    steps = np.arange(-REACH, REACH+1)
    found = []
    for fx, fy in fiducials:
        cx, cy = fx+origin, fy+origin
        ys, xs = (cy+steps)[:, None, None], (cx+steps)[None, :, None]
        disc = gray[ys+DISC[0], xs+DISC[1]].mean(-1)
        score = disc-gray[ys+RING[0], xs+RING[1]].mean(-1)
        j, i = np.unravel_index(int(score.argmax()), score.shape)
        if not (0 < i < len(steps)-1 and 0 < j < len(steps)-1):
            return None
        peak = score[j, i]
        if peak < .06 or peak < .25*disc[j, i]:
            return None
        def vertex(a, b, c):
            return .5*(a-c)/(a-2*b+c) if a-2*b+c < 0 else 0.
        found.append((cx+steps[i]+vertex(score[j, i-1], peak, score[j, i+1]),
                      cy+steps[j]+vertex(score[j-1, i], peak, score[j+1, i])))
    board = np.array([[*f, 1.] for f in fiducials])
    m = np.linalg.solve(board, np.array(found)).T
    scale = np.sqrt(abs(np.linalg.det(m[:, :2])))
    if abs(scale-1) > .03 or abs(m[1, 0]) > .045 or abs(m[0, 1]) > .045:
        return None
    return m


def crops(frame, m, sites):
    """Bilinear 2x2-supersampled site crops, float RGB in 0..1: [site, 48, 48, 3]."""
    img = frame.astype(np.float64)/255
    h, w = img.shape[:2]
    t = (np.arange(2*CELLS)+.5)/(2*CELLS)-.5
    out = np.empty((len(sites), CELLS, CELLS, 3))
    for k, s in enumerate(sites):
        side = extent(s)
        bx, by = s['x']+t[None, :]*side, s['y']+t[:, None]*side
        u = np.clip(m[0, 0]*bx+m[0, 1]*by+m[0, 2], 0, w-1.001)
        v = np.clip(m[1, 0]*bx+m[1, 1]*by+m[1, 2], 0, h-1.001)
        x, y = np.floor(u).astype(int), np.floor(v).astype(int)
        fx, fy = (u-x)[..., None], (v-y)[..., None]
        big = (img[y, x]*(1-fx)+img[y, x+1]*fx)*(1-fy)+(img[y+1, x]*(1-fx)+img[y+1, x+1]*fx)*fy
        out[k] = big.reshape(CELLS, 2, CELLS, 2, 3).mean((1, 3))
    return out


def normalise(c):
    """Remove local brightness and contrast. One mean and one deviation per crop."""
    mean = c.mean((1, 2, 3), keepdims=True)
    return (c-mean)/(c.std((1, 2, 3), keepdims=True)+.02)


def pair(test, golden):
    return np.concatenate([normalise(test), normalise(golden)], -1).transpose(0, 3, 1, 2).astype(np.float32)


@dataclass
class Result:
    code: int | None            # None: no usable image
    score: float = 1.           # Highest site defect probability
    site: int = -1
    kind: str = ''
    probabilities: list = field(default_factory=list)


class Inspector:
    def __init__(self, folder=MODEL, thresholds=None):
        import cv2
        import onnxruntime as ort
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = 1
        self.net = ort.InferenceSession(str(folder/'defects.onnx'), opt, providers=['CPUExecutionProvider'])
        self.layout = json.loads((folder/'layout.json').read_text())
        self.thresholds = thresholds or json.loads((folder/'thresholds.json').read_text())
        self.golden_frame = cv2.imread(str(folder/'golden.png'))[:, :, ::-1]

    @cached_property
    def golden(self):
        return self.crops(self.golden_frame)

    def crops(self, frame):
        m = register(frame, self.layout['fiducials'])
        return None if m is None else crops(frame, m, self.layout['sites'])

    def probabilities(self, frame):
        c = self.crops(frame)
        return None if c is None else self.net.run(None, {'pair': pair(c, self.golden)})[0]

    def __call__(self, frame):
        p = self.probabilities(frame)
        if p is None:
            return Result(None)
        return decide(p, self.thresholds)


def decide(p, thresholds):
    risk = 1-p[:, 0]
    k = int(risk.argmax())
    score = float(risk[k])
    code = FAIL if score >= thresholds['fail'] else PASS if score < thresholds['pass'] else UNCERTAIN
    return Result(code, score, k, TYPES[1+int(p[k, 1:].argmax())], p.tolist())
