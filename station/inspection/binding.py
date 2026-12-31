"""Tie a camera image to the simulated carrier that is physically at the gate.

The manifest is keyed by OIP body ID and filled when a body first appears. At the gate
exactly one body must be inside the camera's view. Its image supplies both the label and
the verdict. Neither the board's true serial nor its defects are available here.
"""
import struct
from time import perf_counter

import cv2
import numpy as np

HALF = .22, .155                         # Carrier half length (x) and half width (z), metres
VIEW = (3.32, 4.14), (-.35, .35)         # Camera field of view over the gate, metres


def bodies(state):
    """OIP state -> {body ID: (x, y, z)}. The ID packing was observed on OIP 2026.12.13."""
    xyz = state['poses']
    n = len(xyz)//7
    ids = [struct.unpack('<I', struct.pack('<f', v))[0] for v in state['motion'][:n]]
    if len(xyz) != 7*n or len(set(ids)) != n or not all(1 <= k <= 64 for k in ids):
        raise ValueError(('Check OIP state format', ids))
    return {k: tuple(xyz[7*i:7*i+3]) for i, k in enumerate(ids)}


def in_view(position):
    x, _, z = position
    return VIEW[0][0] < x+HALF[0] and x-HALF[0] < VIEW[0][1] and VIEW[1][0] < z+HALF[1] and z-HALF[1] < VIEW[1][1]


class Station:
    """One batch. images: file paths in the order boards are loaded onto the spawner."""

    def __init__(self, images, inspector, reader):
        self.waiting, self.inspector, self.reader = list(images), inspector, reader
        self.manifest, self.pocket, self.captures = {}, 0, []

    def track(self, present):
        for body in sorted(present):
            if body not in self.manifest:
                if not self.waiting:
                    raise ValueError(f'Body {body} has no board image')
                self.manifest[body] = self.waiting.pop(0)

    def inspect(self, pocket, present):
        """Return (label, code) once per pocket, or None when no message may be sent."""
        if pocket == self.pocket:
            return None
        self.pocket = pocket
        zone = sorted(k for k, p in present.items() if in_view(p))
        record = dict(pocket=pocket, zone=zone, body=None, image=None, label=None, code=None)
        self.captures.append(record)
        if len(zone) != 1:
            record['why'] = 'no body in view' if not zone else 'more than one body in view'
            return None
        record.update(body=zone[0], image=self.manifest[zone[0]].name)
        start = perf_counter()
        frame = cv2.imread(str(self.manifest[zone[0]]))[:, :, ::-1]
        record['label'] = self.reader(np.round(frame@np.array([.299, .587, .114])).astype(np.uint8))
        result = self.inspector(frame)
        record.update(code=result.code, score=round(result.score, 5), site=result.site, kind=result.kind,
                      ms=round(1000*(perf_counter()-start), 1))
        if result.code is None:
            record['why'] = 'no usable image'
            return None
        return record['label'], result.code
