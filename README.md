# PCB Trace · Virtual commissioning of an inspection cell

[![Evidence audit](https://github.com/mujtabamaqsood96/PCB-Trace/actions/workflows/evidence.yml/badge.svg)](https://github.com/mujtabamaqsood96/PCB-Trace/actions/workflows/evidence.yml) [Latest release](https://github.com/mujtabamaqsood96/PCB-Trace/releases/latest) · [Engineering roadmap](docs/ROADMAP.md)

**A PASS for board 041 arrives while board 042 is at the gate. What stops the wrong board from leaving?**

[48-second video](https://github.com/mujtabamaqsood96/PCB-Trace/releases/download/v1.8.1/walkthrough.mp4) · [Download carrier replay](https://github.com/mujtabamaqsood96/PCB-Trace/releases/download/v1.8.1/Carrier-Replay.html) · [Download dashboard](https://github.com/mujtabamaqsood96/PCB-Trace/releases/download/v1.8.1/PCB-Trace.html) · [Reproduce R1.8](docs/TRACE.md) · [Controller source](plc/hmi/Trace.st)

The CODESYS controller checks the label, job, pocket and inspection result before it moves the sorter. An ID mismatch stops the cell. An unreadable label sends the carrier to review. A frozen sensor stream stops motion even when an observer keeps polling.

### Can a dashboard miss an exit?

Open **Carrier-Replay.html** in a browser. Select **Every recorded sample**, then the even and odd sampling options. The observer sees four, one or three exit pulses. The PLC still counts four. Jump to a missed pulse to see the carrier at the beam.

[![Replay of body C1 at the review exit and C2 on the conveyor](evidence/trace/motion.png)](https://github.com/mujtabamaqsood96/PCB-Trace/releases/download/v1.8.1/Carrier-Replay.html)

R1.8.1 adds an offline replay of the R1.8 commands. OIP reproduced [117 carrier positions](evidence/trace/motion.csv) across 83 samples. A geometry check agreed with all 332 recorded beam bits. The observer experiment resamples that archive. It does not change the PLC task or measure a real factory network. [Method and limitations](docs/ROADMAP.md)

### Verification results

| R1.8 experiment | Recorded outcome |
|---|---|
| [60 generated Data Matrix presentations](evidence/trace/inputs.csv) | The order-only block issued 40 wrong-board releases. The reader-based logic issued zero. All 20 visible swaps stopped and all 20 masked labels went to review. |
| [10 additional controller challenges](evidence/trace/outputs.csv) | Covered stale results, replay, a disputed verdict, a missing carrier, a jam and a frozen input stream. |
| [CODESYS IDE simulation + OIP headless](evidence/trace/cell.jsonl) | Four strokes, three pass exits and one review. Both OIP bin counts agreed. The client observed the frozen-input stop after 406 ms. |
| [SQLite history and local services](evidence/trace/services.json) | A browser followed a new run and an OPC UA subscription received updated counts. A [write attempt](evidence/trace/opc.json) was rejected. |

The challenge set deliberately contains 40 wrong boards. These are simulated release requests. Inspection verdicts are fixtures. The image reader decodes identities and does not classify PCB defects.

![PCB Trace dashboard with board 041, its Data Matrix label, command and confirmed review exit](evidence/trace/station.png)

### Earlier integration and routing experiments

**Would you release board 041 on a PASS for 042?** A simulated inspection station finishes two jobs out of order. This project replays that mistake, tests two alternatives, and follows each decision through to its exit sensor.

**R1.4 · All 32 acceptance cases passed across the recorded revisions.** [Verification report](docs/ADVANCED.md) · [Integrated HMI](plc/hmi/PCB-HMI-Integrated.project) · [Desktop scene](scene/PCB-Line.oip) · [Live trace](evidence/commissioning/20261229-031411-desktop.csv)

The clean checkout ran the four-carrier batch on Control Win and Open Industry Project in 15.672 seconds. The same release interlock passed 1,864 comparisons across 466 CODESYS simulation scans. The [scan table](evidence/advanced/comparison.csv) pairs each PLC output with its expected value. The [acceptance log](ACCEPTANCE_TESTS.csv) identifies the revision and evidence for every case.

**R1.3 · Live HMI and fault tests** · [Commissioning report](docs/FAULT_TESTS.md) · [CODESYS HMI project](plc/hmi/PCB-HMI-Commissioning.project) · [OIP desktop scene](scene/PCB-Line.oip)

A batch started from Cell_HMI on Control Win routed four carriers to the correct exits in 15.531 s. The PLC blocked four duplicate requests. Stopping the PLC during travel left two carriers stationary in OIP. A separate Control Win test with OIP headless verified that reconnecting at an occupied gate leaves the fault latched. [See the timing limitation](docs/FAULT_TESTS.md) before interpreting the results.

[Open the native HMI guide](docs/HMI.md) · [Watch the HMI recovery batch](evidence/hmi/recovery-batch.mp4)

[Watch the live CODESYS sorter](evidence/live/PCB-ControlWin.mp4) · [Read the live test report](evidence/live/README.md) · [Open the standalone replay](PCB%20Replay.html) · [Watch the 47-second walkthrough](evidence/PCB-incident.mp4) · [Compare the results](evidence/evaluation/summary.csv) · [See test status](ACCEPTANCE_TESTS.csv)

![Replay paused with 041 under the reader and 042's result in hand](evidence/replay.png)

### A two-minute demonstration

1. Open **PCB Replay.html** in a browser. The clock begins at 3.00 s, before the first decision. Select **A** and press Play. The first PASS releases the wrong board.
2. Select **C** and replay. At 3.30 s the matching FAIL arrives. The line sends 041 to review and releases 042. Select either board and use **Jump to result** to inspect the evidence.
3. Choose **Late good board**. Compare B and C. Immediate review protects identity but costs a good board when a valid PASS arrives 300 ms late.
4. Choose **False PASS**. Even C releases a defective board if the inspection verdict itself is wrong. The quality labels are available only to the scorer.
5. Use the arrow keys to move 50 ms, keys 1 and 2 to select boards, or the slider to seek. Export trace saves the complete selected scenario as JSON. The video slows some steps and holds frames for readability. Use the displayed clock for simulated timing.

### Results from the Python reference model

The benchmark uses 100 identical workload sets for each policy, with 100 boards per set. Each policy sees 9,000 good boards and 1,000 defective boards. All 30,000 simulated board executions have a recorded exit. An independent [audit](tests/test_evaluation.py) checks message provenance, exit timing, order and totals against the compressed log.

| Policy | Defects passed | Good boards reviewed | Wrong result used | 95th percentile wait |
|---|---:|---:|---:|---:|
| A · Oldest result | 624 / 1,000 | 805 / 9,000 | 4,644 / 9,795 | 0 ms |
| B · Match immediately | 0 / 1,000 | 300 / 9,000 | 0 / 9,400 | 0 ms |
| C · Match within 500 ms | 0 / 1,000 | 200 / 9,000 | 0 / 9,600 | 300 ms |

Waiting reduced good-board reviews by one third relative to B. All 100 saved reviews came from the 20 reordered workloads. The median paired throughput change across all workloads was **0 good boards/min** (range −0.2427 to +2.9340). For reordered workloads alone the median gain was 2.4555. A late or missing final message can slow the drain. Normal delivery produced identical outcomes across all policies.

These are deliberately elevated synthetic stresses. Each workload has ten defects and one of five message patterns, two arrival spacings and one of ten reserved seeds (101–110). A is a deliberately weak FIFO baseline. The benchmark assumes truthful verdicts and reliable serials. The wrong-verdict counterexample is tested separately. No performance on real production equipment is implied.

[Workload manifest](evidence/evaluation/manifest.json) · [Inputs](evidence/evaluation/plans.json) · [Scoring key](evidence/evaluation/truth.json) · [Run records](evidence/evaluation/runs.csv) · [Board histories](evidence/evaluation/boards.csv) · [Events](evidence/evaluation/events.jsonl.gz) · [Paired differences](evidence/evaluation/paired.csv)

### Original 3D tests through R1.4

Open Industry Project (OIP) simulates an infeed, a reversing sorter, presence sensors, two independent exit beams and collection counters. Flat cartons represent PCB carriers. The PCB artwork in the replay is schematic. There is no camera, barcode reader or real PCB inspection. The [fixture](plc/inspection_fixture.st) generates result IDs in order 042, 041, 044, 043. The PLC infers gate identity from the ordered pocket count. The [controller](plc/controller.st) implements a four-carrier demonstration of C. The Python model covers the broader message and identity tests.

| Test layer | Observed result |
|---|---|
| [OIP embedded ST](scene/PCB-Check.oip) | [Four decisions](evidence/oip/two-incidents.csv) in order REVIEW, PASS, PASS, PASS. The two late results each took 300 ms at the gate. Both collection counters agreed with the three pass and one review sensor counts. |
| [Blocked sorter](evidence/oip/jam.csv) | One decision, fault 21, zero exits. Acknowledge and repeated Start did not move the line. An invalid reset incremented the denial count. |
| [Empty-line recovery](evidence/oip/stop-recovery.csv) | Deliberate stop after the last carrier cleared. Acknowledge, check and reset left the line stationary. Separate Start completed a second batch. |
| [Original Modbus bench](docs/compatibility/README.md) | CODESYS Control Win and OIP desktop ran two direct ten-cycle conveyor tests. [Watch the direct bench](docs/compatibility/ControlWin/T22-direct-modbus.mp4). |
| [External PCB project](plc/PCB-Inspector.project) | CODESYS generated code with [zero errors or warnings](evidence/live/build.log). Two [live runs](evidence/live/README.md) confirmed all eight routes by exit sensor. A separate jam test rejected reset. Loss of OIP polling inhibited motion. |

**A recovery failure worth reproducing.** Stop at OIP step 5, before the first item crosses the entry sensor. All four presence beams can be clear while a carrier remains on the belt. Falsely confirming an empty line allowed a restart with [five items collected and four exits credited](evidence/oip/invalid-clearance.csv). The [guarded offline variant](scene/PCB-Guarded.oip) also checks spawned count against both collection counts. It [refused the false reset](evidence/oip/protected-clearance.csv) and [accepted an empty-line restart](evidence/oip/protected-restart.csv). A carrier removed manually without a collection count requires clearing the simulation. This extra check is limited to the embedded variant. The external PLC needs an operator to account for all outstanding carriers. Recovery never automatically restarts motion.

### Reproduce the tests

The HTML file is self-contained and works offline. For the source tests, use Windows, Python 3.11 or newer, and a separate virtual environment. Run from the project root.

```powershell
py -3 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements-trace.txt
& $python -m pytest -q
& $python export_replay.py
& $python tests\replay_smoke.py
& $python tools\check_cell.py
```

The browser test uses locally installed Edge. The 3D test expects OIP 2026.12.13 in the per-user Programs folder. Each CSV row in the headless tests is a deterministic rerun ending at the stated physics step. To regenerate the benchmark in an empty copy, omit the evidence/evaluation directory in that copy and run `python evaluate_line.py freeze`, then `python evaluate_line.py run`. The freeze stage refuses to overwrite existing data. The evaluator uses only the Python standard library. The optional recording script uses FFmpeg and Edge.

Use the [R1.4 instructions](docs/ADVANCED.md) for the integrated HMI and PLC tests. The [R1.3 instructions](docs/FAULT_TESTS.md) and [original commissioning instructions](docs/COMMISSIONING.md) cover the earlier controllers. Run `python tools/verify_faults.py` to check the archived fault traces. See [release verification](evidence/verification.md) for the clean extraction test. The [original specification](PROJECT_SPEC.md) describes planned features as well as delivered ones. The acceptance CSV records actual coverage.

### Résumé wording for the verified scope

- Built a CODESYS and Open Industry Project virtual PCB cell with Data Matrix identification, SQLite traceability and OPC UA monitoring. Reduced wrong-board release requests from 40 to zero across 60 simulated label trials.

- Built and tested a CODESYS Structured Text release interlock against 40 input sequences and four timer scenarios, with zero mismatches across 1,864 output checks in PLC simulation.

- Built a Python PCB inspection simulator and compared three routing policies across 30,000 simulated board executions. ID matching with a 500 ms hold reduced unnecessary reviews from 300 to 200 versus immediate matching.
- Integrated a CODESYS Structured Text controller with Open Industry Project over Modbus TCP, verified eight simulated carrier routes using exit sensors, and tested jam recovery and loss of simulator polling.

OIP parts include the MIT license in each scene. The replay embeds [Inter and its font license](static/vendor/inter-LICENSE.txt). Engineering software is installed separately. This is a virtual teaching cell with no machine safety certification.

