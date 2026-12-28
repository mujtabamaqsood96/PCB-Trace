from cell import simulate,incident
from pathlib import Path
import json, csv, base64
root=Path(__file__).resolve().parent
data={s:{p:simulate(incident(s),p) for p in 'ABC'} for s in ('swap','good','false')}
table=list(csv.DictReader((root/'evidence/evaluation/summary.csv').open()))
data['summary']=[r for r in table if r['spacing']=='0']
data['paired']=json.loads((root/'evidence/evaluation/differences.json').read_text())
font=base64.b64encode((root/'static/vendor/inter.woff2').read_bytes()).decode()
license=(root/'static/vendor/inter-LICENSE.txt').read_text(encoding='utf8')
page=(root/'static/replay.html').read_text(encoding='utf8')
(root/'PCB Replay.html').write_text(page.replace('__DATA__',json.dumps(data)).replace('__FONT__',font).replace('__LICENSE__',license),encoding='utf8')

