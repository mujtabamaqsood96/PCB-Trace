# PCB Trace

**A PASS for one circuit board can release a different, defective one. This simulated inspection line reads each board's label, inspects its pixels, and stops when they do not match.**

![The line stops a swapped board, then a trained model finds a removed capacitor](docs/media/break-the-cell.gif)

| Simulated test | Without the new check | With it |
|---|---:|---:|
| Wrong boards released, [R1.8 PLC trials](evidence/trace/outputs.csv) | 40 of 40, trusting order | **0 of 40**, reading labels |
| Defective boards passed by inspection | 373 of 800, image differencing | **8 of 800**, trained model |
| Good boards rejected by inspection | **2 of 800**, image differencing | 4 of 800, trained model |

**[Try the live demo](https://mujtabamaqsood96.github.io/PCB-Trace/)** on a computer or phone. Remove a part, swap two boards or freeze the camera, and the trained model and PLC logic respond live. [Watch the 60-second video](https://mujtabamaqsood96.github.io/PCB-Trace/evidence/inspection/demo/walkthrough.mp4). To run it offline, download [Break the Cell.html](Break%20the%20Cell.html) and double-click it.

Everything here is simulation. The model is weak in light it was not trained on: it wrongly rejected 109 of 400 good boards there and sent 119 more to review. [Full results](evidence/inspection/results.md) · [How it all works, in plain language](docs/EXPLAIN.md)

## How it fits together

```mermaid
flowchart LR
  subgraph Station["Vision station (Python)"]
    IMG["Board image"] --> ID["Read Data Matrix label"]
    IMG --> CNN["Compare 16 parts with a golden board"]
  end
  OIP["Conveyor simulation<br/>(Open Industry Project)"] -- "which body is at the gate" --> IMG
  ID -- "label" --> PLC["PLC program<br/>(CODESYS Structured Text)"]
  CNN -- "1 pass, 2 fail, 3 uncertain" --> PLC
  OIP -- "sensors" --> PLC
  PLC -- "motors and sorter" --> OIP
  PLC --> DB[("SQLite history")] --> UA["Dashboard and OPC UA"]
```

The PLC makes the release decision. It passes a board only when the label, position, batch and verdict all agree. A wrong label stops the line. An unreadable label, an uncertain verdict or no verdict within 500 ms sends the board to review. If camera frames stop for 400 ms, everything stops.

## What was tested

| Test | Result |
|---|---|
| [Held-out boards](evidence/inspection/results.md) | 1,600 in normal light and 800 in hard light, scored once after thresholds were fixed |
| [Connected runs](docs/INSPECTION.md#connected-runs) of CODESYS simulation with OIP | 27 boards in 8 cases. No board passed under the wrong identity. One of four defective boards passed, a solder bridge the model missed |
| [Browser against Python](evidence/inspection/browser.json) | Same verdict on 240 of 240 boards |
| [Browser PLC port against the real PLC program](tests/test_demo.py) | Same decisions on all 70 recorded trials. The port is not the PLC |

Not tested: real boards, a real camera, PLC hardware or a safety function. Two long connected sessions failed on a lost reply, and the cause was not found. Three more stopped at once because the laptop had slowed down. [Details](docs/INSPECTION.md#connected-runs)

## Run it

Use Windows and Python 3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-inspect.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m station.inspection.evaluate
```

The last command redraws and rescores all 2,400 held-out boards and compares every count with the saved results. It takes about two minutes on a 28-thread PC. `python -m station.demo` rebuilds the demo page.

## Read more

- [Inspection method, results and connected runs](docs/INSPECTION.md)
- [PLC message contract and R1.8 traceability](docs/TRACE.md)
- [Roadmap](docs/ROADMAP.md)
- [Earlier releases, from R1.0 to R1.8.1](docs/HISTORY.md)

The demo embeds [three.js](static/vendor/threejs-LICENSE.txt), [zxing-wasm](static/vendor/zxing-wasm-LICENSE.txt) and [Inter](static/vendor/inter-LICENSE.txt) under their own licenses. CODESYS and Open Industry Project are installed separately.
