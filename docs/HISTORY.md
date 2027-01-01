# Release history

Every release runs in simulation. Before R1.9, inspection results were made-up test inputs, so those releases test what the PLC does with a result and not whether the result is right.

| Release | What it added | What was measured |
|---|---|---|
| **R1.9** | Inspection from board images and the [live demo](https://mujtabamaqsood96.github.io/PCB-Trace/) | 8 of 800 faulty boards missed, against 373 of 800 for image differencing. [Results](../evidence/inspection/results.md) |
| **R1.8.1** | Replay of every board position in a recorded run | 332 of 332 sensor readings matched the geometry. [Positions](../evidence/trace/motion.csv) |
| **R1.8** | Label reading, line history and OPC UA | Trusting board order released 40 of 40 wrong boards. Reading the label released none. [Trials](../evidence/trace/outputs.csv) |
| **R1.4** | Release logic in its own PLC block | 1,864 of 1,864 outputs matched the expected values. [Report](ADVANCED.md) |
| **R1.3** | Operator screen and fault tests | A batch of four boards in 15.5 s, with duplicate requests blocked. [Report](FAULT_TESTS.md) |
| **R1** | Python model, 3D conveyor and first PLC program | Three release rules compared over 30,000 simulated boards. [Summary](../evidence/evaluation/summary.csv) |

## R1.8.1 · Can a dashboard miss a board?

Yes. A dashboard that checks the exit sensor too rarely can miss a board going past. In the recorded run, four boards left the line.

| Samples the dashboard sees | Exits it counts | Exits the PLC counts |
|---|---:|---:|
| All 59 | 4 | 4 |
| Every second one, starting with the first | 1 | 4 |
| Every second one, starting with the second | 3 | 4 |

The fix is to read the PLC's running total instead of counting sensor pulses. Open [Carrier Replay.html](https://mujtabamaqsood96.github.io/PCB-Trace/Carrier%20Replay.html) to step through it.

[![Replay of one board at the review exit and another on the conveyor](../evidence/trace/motion.png)](https://mujtabamaqsood96.github.io/PCB-Trace/Carrier%20Replay.html)

## R1.8 · Read the label at the gate

Sixty labels were shown to the PLC program: 20 correct, 20 from a swapped board and 20 covered up. Every result said PASS.

| At the gate | Trusting board order | Reading the label |
|---|---|---|
| Correct board | 20 released | 20 released |
| Swapped board | 20 released by mistake | 20 stopped the line |
| Swapped board, label covered | 20 released by mistake | 20 sent to review |

Ten more trials covered old messages, repeated messages, conflicting results, a missing board, a jam and a frozen camera. When the sensor data froze, the client saw the line stop after 406 ms. [Method](TRACE.md) · [48-second video](https://mujtabamaqsood96.github.io/PCB-Trace/evidence/trace/walkthrough.mp4) · [Dashboard](https://mujtabamaqsood96.github.io/PCB-Trace/PCB%20Trace.html)

![Dashboard showing board 041, its label, the command sent and the confirmed review exit](../evidence/trace/station.png)

## R1.3 and R1.4 · Operator screen and fault tests

The program ran on CODESYS Control Win, a PLC that runs on a PC, connected to the 3D conveyor over Modbus TCP.

- Stopping the PLC while boards were moving left them still on the belt.
- Losing the connection with a board at the gate raised an alarm. It stayed on after reconnecting, until an operator cleared it.
- A reset never restarts the line. The operator has to press Start separately.
- **Limit:** a release command can go out just before a lost connection is noticed. [Timing details](FAULT_TESTS.md)

[Operator screen guide](HMI.md) · [Acceptance tests](../ACCEPTANCE_TESTS.csv) · [Video of the line running](https://mujtabamaqsood96.github.io/PCB-Trace/evidence/live/PCB-ControlWin.mp4)

## R1 · Is it worth waiting for a late result?

Results can arrive late or out of order. I compared three rules on the same 100 workloads of 100 boards each: 9,000 good and 1,000 faulty.

| Rule | Faulty boards passed | Good boards sent to review | 95% of boards waited at most |
|---|---:|---:|---:|
| Use the oldest result | 624 of 1,000 | 805 of 9,000 | 0 ms |
| Use only a matching result, no waiting | 0 of 1,000 | 300 of 9,000 | 0 ms |
| Wait up to 500 ms for a matching result | 0 of 1,000 | 200 of 9,000 | 300 ms |

Waiting saved a third of the unnecessary reviews. All of that came from workloads where results arrived out of order, and the typical change in throughput was zero. The workloads were made difficult on purpose, and this test assumes that every inspection result is correct. [Inputs](../evidence/evaluation/plans.json) · [Every run](../evidence/evaluation/runs.csv) · [Every board](../evidence/evaluation/boards.csv)

Open [PCB Replay.html](https://mujtabamaqsood96.github.io/PCB-Trace/PCB%20Replay.html) to replay one swap under each rule.

**A fault worth knowing about.** A board between two sensors is invisible to both. If an operator confirms the line is empty at that moment, the count goes wrong: in one test [five boards left and only four were counted](../evidence/oip/invalid-clearance.csv). A version that also compares the number of boards fed in with the number out [refused the reset](../evidence/oip/protected-clearance.csv). The main PLC program still relies on the operator to check.

## Repeat the earlier tests

Use Windows and Python 3.12 from the project folder.

```powershell
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements-trace.txt
& $python -m pytest -q
& $python tests\replay_smoke.py
& $python tools\check_cell.py
```

`replay_smoke.py` needs Edge and overwrites `evidence/replay.png`, so run it in a copy. `check_cell.py` needs Open Industry Project 2026.12.13. The [R1.4](ADVANCED.md), [R1.3](FAULT_TESTS.md) and [R1](COMMISSIONING.md) notes cover the runs that need CODESYS. [How each release was checked](../evidence/verification.md)
