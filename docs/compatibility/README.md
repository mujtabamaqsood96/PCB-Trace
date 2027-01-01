# R1 · Conveyor connection test

Before building the line, this test checked that the 3D conveyor and the PLC could exchange signals over Modbus TCP.

## Findings

**T22 passed twice on 28 December 2026.** Open Industry Project desktop exchanged Modbus TCP data directly with the installed CODESYS Control Win x64 runtime. The PLC ran the [Structured Text program](ControlWin/PLC_PRG.st) on a 20 ms task. OIP supplied the sensor states and received the belt and feeder commands. [Watch the second run](ControlWin/T22-direct-modbus.mp4) or inspect the [tested PLC project](ControlWin/DT-Conveyor.project) and [external scene](ControlWin/ControlWin-live.oip).

| Direct run | I/O samples | Stops / releases / exits | Ready to final stop | Median sampled hold | Evidence |
|---|---:|---:|---:|---:|---|
| First | 1,362 | 10 / 10 / 10 | 34.718 s | 515 ms | [Trace](ControlWin/controlwin-20261228-163521.csv) · [Cycles](ControlWin/controlwin-20261228-163521.json) · [Connections](ControlWin/direct-endpoints.txt) |
| Repeat | 659 | 10 / 10 / 10 | 34.469 s | 485 ms | [Trace](ControlWin/controlwin-20261228-163831.csv) · [Cycles](ControlWin/controlwin-20261228-163831.json) · [Connections](ControlWin/repeat-endpoints.txt) |

The [read-only recorder](../../tools/observe_controlwin.py) sampled holding register 0 and input registers 0–4 over a separate TCP connection. It issued no commands. [Windows still showed the direct OIP connection after the recorder exited](ControlWin/oip-only-endpoints.txt). OIP reported FC16 writes and FC04 reads. The [checker](../../tools/check_controlwin.py) verified each feed, gate event, stop, release, gate clearance and exit transition, counter progression, fault status and a final stop lasting at least 0.95 s. Both runs ended with both commands off and fault zero. The traces include idle time before OIP connected. The first recording method produced black frames. The 39-second silent clip covers the repeat run at normal speed.

The programmed hold is 500 ms. The two register reads occur sequentially, and a short command edge can appear one sample before its sensor edge. Observed holds ranged from 468 to 562 ms. They measure sampled command intervals. These tests show that the two programs work together with simulated cartons. They do not measure physical braking, safety performance or network latency.

| Component | Evidence |
|---|---|
| Open Industry Project 2026.12.13 | Installed. Headless engine and native 3D editor both opened the bench. |
| Npcap 1.90 | Installer exited successfully. Windows reported the npcap service running. |
| CODESYS Installer 2.6.1.0 | Installed. The CLI listed 64-bit SP22 Patch 6 and downloaded its 1,367,381,608-byte setup. Windows verified the CODESYS Development GmbH signature. |
| CODESYS Development System V3.5 SP22 Patch 6 x64 | Installed. The [initial build](ControlWin/codesys-build.log) generated code with zero errors and warnings. The adapter binding was corrected in the IDE before the live tests. |
| CODESYS Control Win V3 x64 3.5.22.60 | Installed. After Windows approval, Control Win, Gateway V3 and ServiceControl were all running. Control Win listened on TCP 11740. At startup the Modbus listener on TCP 502 was absent. |

## Two-way simulation on 28 December 2026

| Run | I/O samples | Gate stops / releases / exits | Wall time to final sample | Evidence |
|---|---:|---:|---:|---|
| First | 182 | 10 / 10 / 10 | 37.310 s | [Events](ControlWin/first-cosim.csv) · [Trace](ControlWin/first-cosim.json) |
| Repeat | 183 | 10 / 10 / 10 | 37.299 s | [Events](ControlWin/cosim.csv) · [Trace](ControlWin/cosim.json) |

The [script](../../tools/codesys_cosim.py) requires IDE simulation mode. It runs [the scene](ControlWin/ControlWin-logic.oip) through oip-headless with [a pass-through program](ControlWin/wire.st) replacing the internal controller. At each exchange it replays the command history and advances the observation point by 11 physics frames at 60 Hz. It writes changed beam states into the simulated CODESYS application and reads its output word for the next interval. The 20 ms task and all timer, feeder and gate decisions run in [CODESYS](ControlWin/PLC_PRG.st).

The [trace check](../../tools/check_cosim.py) compared each OIP actuator state with the previous CODESYS command and checked the order of feed, gate detection, stop, release, gate clearance, exit detection and exit clearance for each carrier. Both runs ended with both commands off. Times show when the script sampled the states. Sampling is too coarse to measure the PLC hold time, physical braking or network latency.

- **Fault injection passed.** With one carrier in transit, the script forced the simulated ready input low. CODESYS switched both commands off and latched the fault. OIP reflected the commands. Restoring the input left the fault latched. This checks the [permissive logic](ControlWin/codesys-drop.log). A network timeout still needs its own test.
- **Replay passed.** A separate [CODESYS simulation](ControlWin/codesys-replay.log) used gate and exit event times from the earlier Python diagnostic. The script synthesized intermediate beam states. This was a one-way replay.
- The updated [internal OIP logic check](ControlWin/logic.json) passed 39 assertions. The [external scene](ControlWin/ControlWin-live.oip) passed archive validation.

Close the bench project in the editor before rerunning. From the project root in PowerShell, run the following commands. The last two tests are independent of the two-way run.

```powershell
.\tools\verify_codesys.ps1
.\.venv\Scripts\python.exe tools\check_cosim.py
.\tools\verify_codesys.ps1 -Mode drop
.\tools\verify_codesys.ps1 -Mode replay
```

## Direct Modbus configuration · T22-r1

The initial attempt to bind to Windows Loopback Pseudo-Interface 1 returned **ERROR INVALID INTERFACE** in the Modbus TCP Server Device. The runtime adapter list omitted that interface. The tested project has **Bind to adapter cleared**. Control Win listened on all IPv4 interfaces at `0.0.0.0:502`. OIP and the recorder used `127.0.0.1:502` only. The Windows firewall profiles were enabled with default inbound blocking. No firewall exceptions were added. Use this configuration only on an isolated test PC with inbound traffic blocked. The application was reset to STOP and the port verified closed after testing.

The server watchdog is 1000 ms. Both register bases are zero. The editor displayed two holding registers and five input registers. Only the first holding register carries sensor data. OIP uses the external PLC polling option and has no internal control program in this scene.

| Direction | Register | CODESYS address | Meaning |
|---|---|---|---|
| OIP to PLC | Holding 0 bits 0, 1, 2 | %IX0.0 to %IX0.2 | GateEye, ExitEye, ReadyBeam |
| PLC to OIP | Input 0 bits 0, 1 | %QX0.0, %QX0.1 | RunBelt, FeedBox |
| PLC diagnostics | Input 1 to 4 | %QW1 to %QW4 | Stops, releases, exits, fault |

The extra normally closed beam is clear upstream of the source. It inhibits startup until the first ready input arrives. After each run, the recorder exited and OIP disconnected. The [first](ControlWin/after-disconnect.txt) and [repeat](ControlWin/repeat-disconnect.txt) readbacks showed sensor word 0, command word 0, counters 10/10/10 and fault 1. This was an end-of-run disconnect check. An interruption during live travel and the exact watchdog delay remain untested.

To repeat on the same isolated bench, close any diagnostic server, open the tested PLC project, connect to the local Control Win device with simulation off and start from a warm reset. Start the application, then run ` .\.venv\Scripts\python.exe tools\observe_controlwin.py` from the workspace root. Confirm all registers start at zero. Start the external OIP scene and confirm the loopback endpoint. After the terminal count, run ` .\.venv\Scripts\python.exe tools\check_controlwin.py <trace.csv>` with the path printed by the recorder. Stop the scene and warm-reset the test application to close the listener.

## Earlier OIP checks

- [Conveyor-offline.oip](Conveyor-offline.oip) — 48 assertions passed. One beam, feeder count and discharge counter. [Test record](offline-test.json).
- [Controller-check.oip](Controller-check.oip) — 39 assertions passed. Two beams and the [Structured Text test logic](PLC_PRG.st). Ten stop commands, ten releases and ten exit clearances. All ten command holds measured 500 ms on the simulated clock. The tenth exit cleared at 33.5367 simulated seconds. These are command intervals, not physical braking times. [Cycle log](internal-cycles.csv) and [raw checks](logic-test.json).
- [Python loopback diagnostic](python-self-test.json) — Python client and Python server on localhost port 15020. This only tests the diagnostic harness.
- [Conveyor-external.oip](Conveyor-external.oip) — loaded in OIP desktop with the external Modbus client selected. The first attempt [timed out](first-attempt-timeout.json) while the connection confirmation was pending. On the [successful retry](external-client-to-python.json), OIP connected to a temporary **Python** Modbus TCP server on 127.0.0.1 port 502. Across 1,739 holding-register writes, the test program observed ten gate arrivals, issued ten stop and release commands and observed ten trailing exit edges. The final exit came 34.672 wall-clock seconds after the first write. The median hold command interval was 507.5 ms. No velocity sensor was instrumented, so these are command intervals. The Python server closed after the run. This result applies to that server only.

Run `tools\verify_oip.ps1` from the project directory to rerun the two internal OIP tests and validate the external archive. All three archives include their parts. The test generator uses catalog components from OIP’s [Carton Transfer example](https://github.com/Open-Industry-Project/Open-Industry-Project/blob/main/examples/machines/CartonTransfer.oip), with the [MIT license](OIP-LICENSE.txt). The original vendor example also passed [both included tests](carton-transfer-results.json).

## Earlier four-bit diagnostic fixture

Use this mapping only for the two-beam test. The full production line in the spec has a different I/O assignment. The desktop simulator is the Modbus TCP client and the local controller is the server. Target 127.0.0.1 port 502, both register bases zero. Only one test server can own the port. Keep the bench separate from real equipment.

| OIP tag | PLC variable | Modbus mapping |
|---|---|---|
| %IX0.0 | GateEye | Holding register 0 bit 0 |
| %IX0.1 | ExitEye | Holding register 0 bit 1 |
| %QX0.0 | RunBelt | Input register 0 bit 0 |
| %QX0.1 | FeedBox | Input register 0 bit 1 |

This earlier scene lacks the ready beam required by the CODESYS project. Use the five-bit scene listed above for the Control Win test.

See the [OIP PLC server guide](https://www.openindustryproject.org/guides/plc-server/) and [CODESYS server mapping reference](https://content.helpme-codesys.com/en/CODESYS%20Modbus/_mod_edt_slave_device_tcp.html).
