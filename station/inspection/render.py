"""Run the shared JavaScript renderer (static/cell/board.js) inside an embedded V8.

The browser demo loads the same file, so training and demo images share one source.
"""
import json
from pathlib import Path

import numpy as np
from py_mini_racer import MiniRacer

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'static/cell/board.js'
SHAPE = (360, 480, 3)
TYPES = ('ok', 'missing', 'shifted', 'reversed', 'bridge')
DEFECTS = TYPES[1:]


class Renderer:
    """Use as a context manager. An open V8 context keeps the interpreter alive."""

    def __init__(self):
        self.js = MiniRacer()
        self.js.eval(SOURCE.read_text('utf8'))
        self.sites = self.value('Board.SITES')

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.js.close()

    def value(self, expression):
        return json.loads(self.js.eval(f'JSON.stringify({expression})'))

    def frame(self, seed, light='normal', serial=41, defects=(), mask=False, nominal=False):
        opt = dict(light=light, serial=serial, defects=list(defects), mask=mask, nominal=nominal)
        view = self.js.eval(f'Board.frame({int(seed)},{json.dumps(opt)}).buffer')
        return np.frombuffer(bytes(view), np.uint8).reshape(SHAPE)

    def defect(self, seed, kind, site=None):
        return self.value(f'Board.defect({int(seed)},{json.dumps(kind)}{"" if site is None else ","+str(int(site))})')
