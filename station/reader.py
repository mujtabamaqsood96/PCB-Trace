"""Known-truth label fixtures, kept separate from the machine reader."""
from pathlib import Path
from time import perf_counter_ns
import csv
import re

import cv2
import numpy as np
import zxingcpp as zx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence/trace"
FMT = zx.BarcodeFormat.DataMatrix


def read(image):
    symbols = zx.read_barcodes(image, formats=FMT)
    if len(symbols) != 1:
        return 0
    token = re.fullmatch(r"PCB-(04[1-4])", symbols[0].text)
    return int(token[1]) if token else 0


def fixture(board, sample=0, dim=False, masked=False):
    symbol = zx.create_barcode(f"PCB-{board:03}", FMT)
    img = np.asarray(zx.write_barcode_to_image(symbol, scale=9))
    pad = (240 - img.shape[0]) // 2
    img = np.pad(img, pad, constant_values=255).copy()
    if masked:
        img[65:175, 87:153] = 242
    transform = cv2.getRotationMatrix2D((120, 120), sample * 9 - 36, 1 - .03 * sample)
    img = cv2.warpAffine(img, transform, (240, 240), borderValue=255)
    if dim:
        img = cv2.GaussianBlur(img, (5, 5), 1.1)
        img = cv2.convertScaleAbs(img, alpha=.43, beta=15)
    return img


def generate(folder=OUT):
    directory = folder / 'labels'
    directory.mkdir(exist_ok=True, parents=True)
    for position,board in enumerate([41,42,43,44],1):
        if not cv2.imwrite(str(directory / f'tray-{position}.png'),
                           fixture(board,position,dim=position%2==0)):
            raise OSError('Cannot create tray image')
    rows = []
    for case in ['ordered', 'swapped', 'masked']:
        for dim in (False, True):
            for i in range(10):
                actual = 41 if case == 'ordered' else 42
                image = fixture(actual, i, dim, case == 'masked')
                name = f'{len(rows)+1:03}.png'
                if not cv2.imwrite(str(directory / name), image):
                    raise OSError(name)
                start = perf_counter_ns()
                observed = read(image)
                elapsed = (perf_counter_ns() - start) // 1000
                rows.append(dict(index=len(rows), case=case, label=name, dim=int(dim),
                                 expected=41, actual=actual, observed=observed,
                                 code=1, decode_us=elapsed))
    with (folder / 'inputs.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows


if __name__ == '__main__':
    from collections import Counter
    print(Counter((r['case'],r['observed']) for r in generate()))

