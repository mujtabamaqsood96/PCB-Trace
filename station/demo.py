"""Build the offline demo: python -m station.demo writes "Break the Cell.html"."""
import base64
import csv
import json

from .inspection.render import ROOT, Renderer
from .inspection.web import model

SRC, VENDOR = ROOT/'static/cell', ROOT/'static/vendor'
OUT = ROOT/'Break the Cell.html'
FIELDS = 'state alarm reason pass_cmd review_cmd discarded'.split()


def results():
    sets = json.loads((ROOT/'evidence/inspection/summary.json').read_text())['sets']
    def pick(name, method):
        s = sets[name][method]
        good, bad, bridge = s['good'], s['defective'], s['defects']['bridge']
        return [(bad['passed'], bad['boards']), (good['rejected'], good['boards']), (good['review'], good['boards']), (bridge['failed'], bridge['boards'])]
    def bar(kind, v):
        return f'<p class="{kind}"><span style="--v:{v[0]/v[1]:.4f}"><i></i></span>{v[0]:,} of {v[1]:,}</p>'
    head = ['Defective boards passed', 'Good boards rejected', 'Good boards sent to review', 'Solder bridges failed (more is better)']
    out = '<p id="key"><span>Trained model</span><span>Image differencing</span></p><div id="bars">'
    for name, title in (('test', 'Normal light'), ('hard', 'Hard light, never used in training')):
        rows = zip(head, pick(name, 'cnn'), pick(name, 'diff'))
        out += f'<div><h3>{title}</h3>'+''.join(f'<h4>{h}</h4>{bar("cnn", x)}{bar("diff", y)}' for h, x, y in rows)+'</div>'
    return (out+'</div><p class="note">Both methods were tuned to reject the same number of good boards on a separate validation set. '
            'The model handles unfamiliar light poorly: it rejects or reviews more than half of the good boards.</p>')


def trials():
    def rows(name):
        with (ROOT/'evidence/trace'/name).open(newline='') as f:
            return list(csv.DictReader(f))
    return dict(inputs=[[int(r['observed']), int(r['code'])] for r in rows('inputs.csv')], fields=FIELDS,
                rows=[[int(r[k]) for k in FIELDS] for r in rows('outputs.csv')])


def build():
    def text(p):
        return p.read_text(encoding='utf8')
    data = dict(model=model(), trials=trials(), seeds=[7_100_001, 7_100_002, 7_100_003, 7_100_004], dim=.07)
    parts = {
        '/*STYLE*/': text(SRC/'page.css').replace('__FONT__', base64.b64encode((VENDOR/'inter.woff2').read_bytes()).decode()),
        '/*DATA*/': json.dumps(data, separators=(',', ':')).replace('</', '<\\/'),
        '/*WASM*/': base64.b64encode((VENDOR/'zxing_reader.wasm').read_bytes()).decode(),
        '/*LIB*/': '\n'.join(text(SRC/n) for n in ('board.js', 'vision.js', 'plc.js', 'line.js')),
        '/*ZXING*/': text(VENDOR/'zxing-reader.js'), '/*WORKER*/': text(SRC/'worker.js'),
        '/*THREE*/': text(VENDOR/'three.min.js')+'\n'+text(SRC/'scene.js'), '/*APP*/': text(SRC/'app.js'), '<!--RESULTS-->': results(),
        '<!--LICENSES-->': '<!--\n'+'\n\n'.join(text(VENDOR/n).replace('--', '- -') for n in ('threejs-LICENSE.txt', 'zxing-wasm-LICENSE.txt', 'inter-LICENSE.txt'))+'\n-->'}
    page = text(SRC/'page.html')
    for key, value in parts.items():
        if page.count(key) != 1 or (key.startswith('/*') and '</script' in value.lower()):
            raise ValueError('Check demo part '+key)
        head, tail = page.split(key)
        page = head+value+tail
    return page


if __name__ == '__main__':
    OUT.write_text(build(), encoding='utf8', newline='\n')
    print(OUT, f'{OUT.stat().st_size/1e6:.1f} MB')
