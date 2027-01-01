"""Package only the source, proof and reproducible test projects."""
from pathlib import Path
import zipfile, re
from urllib.parse import unquote
root=Path(__file__).resolve().parents[1]
patterns=['plc/hmi/*.st','plc/hmi/*.project','plc/hmi/*.log','docs/HMI.md','*.py','README.md','requirements.txt','ACCEPTANCE_TESTS.csv','PROJECT_SPEC.md',
          'PCB Replay.html','static/replay.html','static/vendor/inter*','tests/*.py',
          'scene/*','plc/*.st','plc/PCB-Inspector.project','evidence/**/*','docs/COMMISSIONING.md',
          'docs/compatibility/README.md','tools/*.py','tools/cell_wire.st','docs/FAULT_TESTS.md','docs/ADVANCED.md']
patterns+=['station/*.py','static/station.html','PCB Trace.html','requirements-trace.txt','docs/TRACE.md','docs/labels.html','.gitignore','.gitattributes']
patterns+=['static/motion.html','Carrier Replay.html','.github/workflows/evidence.yml','docs/ROADMAP.md']
patterns+=['station/inspection/**/*','static/cell/*','static/vendor/*','tools/run_connected.ps1','Break the Cell.html','requirements-*.txt','docs/*.md','docs/media/*']
skip={'static/vendor/three.js','static/vendor/three-LICENSE.txt','docs/NEXT_EXPERIMENT.md'}  # Local working files
files={p.resolve() for pat in patterns for p in root.glob(pat) if p.is_file() and '__pycache__' not in p.parts and p.relative_to(root).as_posix() not in skip}
for p in list(files):
    if p.suffix=='.md':
        for link in re.findall(r'\]\((.*?)\)',p.read_text('utf8')):
            if link.startswith(('http','#')):continue
            q=(p.parent/unquote(link.split('#')[0])).resolve()
            assert q.is_relative_to(root) and q.exists(),q
            files.update([q] if q.is_file() else [f for f in q.rglob('*') if f.is_file()])
with zipfile.ZipFile(root/'PCB-Inspection-R1.9.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
    for f in sorted(files):z.write(f,f.relative_to(root))
print(len(files),'files. All internal documentation links exist.')

