"""Serve local read-only history or build a portable offline review."""
import argparse
import base64
import csv
import json
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from .history import DB, ROOT, restore, snapshot
from .reader import OUT


def asset(path):
    return base64.b64encode(path.read_bytes()).decode('ascii')


def render(path=DB,live=False):
    def rows(file):
        with (OUT/file).open() as f:return list(csv.DictReader(f))
    cases=[dict(**x,plc=y) for x,y in zip(rows('inputs.csv'),rows('outputs.csv'))]
    payload=dict(history=snapshot(path),live=live,cases=cases,
                 labels={p.name:asset(p) for p in sorted((OUT/'labels').glob('*.png'))})
    template=(ROOT/'static/station.html').read_text('utf8')
    return template.replace('__FONT__',asset(ROOT/'static/vendor/inter.woff2')).replace(
        '__DATA__',json.dumps(payload,separators=(',',':')).replace('<',r'\u003c'))


app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)

@app.get('/',response_class=HTMLResponse)
def index():return render(DB,live=True)

@app.get('/history')
def data():return snapshot(DB)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--serve',action='store_true')
    args=parser.parse_args()
    restore()
    if args.serve:
        import uvicorn
        uvicorn.run(app,host='127.0.0.1',port=8178,access_log=False)
    else:
        (ROOT/'PCB Trace.html').write_text(render(),'utf8')

