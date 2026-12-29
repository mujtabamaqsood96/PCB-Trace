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
files={p.resolve() for pat in patterns for p in root.glob(pat) if p.is_file()}
for p in list(files):
    if p.suffix=='.md':
        for link in re.findall(r'\]\((.*?)\)',p.read_text('utf8')):
            if link.startswith(('http','#')):continue
            q=(p.parent/unquote(link)).resolve()
            assert q.is_relative_to(root) and q.is_file(),q
            files.add(q)
with zipfile.ZipFile(root/'PCB-Inspection-R1.8.1.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
    for f in sorted(files):z.write(f,f.relative_to(root))
print(len(files),'files. All internal documentation links exist.')

