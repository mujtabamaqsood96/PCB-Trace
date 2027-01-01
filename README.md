# PCB Trace

[![Tests](https://github.com/mujtabamaqsood96/PCB-Trace/actions/workflows/evidence.yml/badge.svg)](https://github.com/mujtabamaqsood96/PCB-Trace/actions/workflows/evidence.yml)

**A simulated factory line that stops the wrong circuit board, or a faulty one, from being shipped.**

On a real line, a test result and the board it belongs to travel separately. If two boards swap places, a PASS meant for one can release the other. Here a camera reads each board's label and inspects its parts at the gate, and a PLC program decides whether it leaves.

### [▶ Try the live demo](https://mujtabamaqsood96.github.io/PCB-Trace/)

Works on a computer or phone. Remove a part, swap two boards or freeze the camera, and see what the line does. Or [watch the 60-second video](https://mujtabamaqsood96.github.io/PCB-Trace/evidence/inspection/demo/walkthrough.mp4).

![The line stops when two boards are swapped, then the model finds a missing capacitor](docs/media/break-the-cell.gif)

## Results

| | Before | After |
|---|---:|---:|
| [Wrong boards released](evidence/trace/outputs.csv) | 40 of 40, trusting board order | **0 of 40**, reading the label |
| [Faulty boards missed](evidence/inspection/results.md) | 373 of 800, comparing images | **8 of 800**, trained model |
| [Good boards rejected](evidence/inspection/results.md) | **2 of 800**, comparing images | 4 of 800, trained model |

Everything here is simulated: the boards, the camera and the conveyor. Lighting the model has not seen is its main weakness. There it rejected 109 of 400 good boards. [All results](evidence/inspection/results.md)

## What I built

- **PLC program** in CODESYS Structured Text. It controls the conveyor and sorter, handles alarms and only restarts after an operator clears the fault.
- **Inspection model** in PyTorch, exported to ONNX. It finds missing, shifted and reversed parts and solder bridges in about 27 ms per board on one CPU thread.
- **Vision station** in Python. It reads Data Matrix labels and talks to the PLC over Modbus TCP.
- **Line history** in SQLite, with a dashboard and an OPC UA server.
- **Browser demo** in JavaScript and three.js. The trained model runs in the page.
- **Automated tests.** GitHub Actions runs 70 tests, checks the saved records, tries the demo in a browser and repeats the inspection results on every change.

## How it fits together

```mermaid
flowchart LR
  subgraph Station["Vision station (Python)"]
    IMG["Board image"] --> ID["Read the label"]
    IMG --> CNN["Inspect 16 parts"]
  end
  OIP["3D conveyor<br/>(Open Industry Project)"] -- "which board is at the gate" --> IMG
  ID -- "board ID" --> PLC["PLC program<br/>(CODESYS)"]
  CNN -- "pass, fail or unsure" --> PLC
  OIP -- "sensors" --> PLC
  PLC -- "motors and sorter" --> OIP
  PLC --> DB[("SQLite history")] --> UA["Dashboard and OPC UA"]
```

| At the gate | What the PLC does |
|---|---|
| Right label, inspection passed | Releases the board |
| Inspection failed or unsure, or the label is unreadable | Sends it to review |
| No result within 500 ms | Sends it to review |
| Wrong label | Stops the line |
| No new camera frame for 400 ms | Stops the line |

## What was tested

| Test | Result |
|---|---|
| [Inspection on unseen boards](evidence/inspection/results.md) | 1,600 boards in normal light and 800 in difficult light |
| [PLC and 3D conveyor running together](docs/INSPECTION.md#connected-runs) | 27 boards in 8 situations. None left under the wrong ID. One of four faulty boards got through: a solder bridge the model missed |
| [Browser demo against Python](evidence/inspection/browser.json) | Same result on 240 of 240 boards |
| [JavaScript PLC logic in the demo against the PLC program](tests/test_demo.py) | Same decision in all 70 recorded trials |

**Known problem:** two long runs failed when a Modbus reply went missing, and I have not found the cause. Shorter runs worked. [Details](docs/INSPECTION.md#connected-runs)

**Not tested:** real boards, a real camera or PLC hardware. This is not a safety system.

## Run it

To use the demo offline, download [Break the Cell.html](Break%20the%20Cell.html) and open it. To repeat the results, use Windows and Python 3.12:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-inspect.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m station.inspection.evaluate
```

The last command takes a few minutes. It redraws and inspects all 2,400 test boards, then checks every count against the saved results.

## Read more

- [How it works, in plain language](docs/EXPLAIN.md)
- [Inspection: method, data and limits](docs/INSPECTION.md)
- [What I would do next](docs/ROADMAP.md)
- [Release history and earlier experiments](docs/HISTORY.md)
- [All documents](docs/README.md)

The demo includes [three.js](static/vendor/threejs-LICENSE.txt), [zxing-wasm](static/vendor/zxing-wasm-LICENSE.txt) and [Inter](static/vendor/inter-LICENSE.txt) under their own licences. CODESYS and Open Industry Project are installed separately.
