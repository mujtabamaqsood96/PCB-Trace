# R1.3 · Fault tests with the operator screen

This is the test record for R1.3, run on 29 December 2026.

**All three remaining fault cases passed on the local virtual cell.** The commissioning project adds a repeated release request, a guard against duplicate strokes and two counters on Cell_HMI. The controller ran in CODESYS Control Win V3 x64 3.5.22.60 with a 20 ms task. Open Industry Project 2026.12.13 provided both the desktop scene and the headless physics engine.

[PLC project](../plc/hmi/PCB-HMI-Commissioning.project) · [Structured Text](../plc/hmi/Commissioning.st) · [Build log](../plc/hmi/Commissioning.log) · [Desktop scene](../scene/PCB-Line.oip) · [Offline verifier](../tools/verify_faults.py)

## T23 · One stroke per pocket

I pressed Start on the connected CODESYS visualization for batch 4. OIP desktop polled Control Win directly on 127.0.0.1 port 502. A [read-only observer](../tools/observe_hmi.py) sampled both register blocks. Its operator word stayed zero since the visualization writes the internal UIStart bit. The first advancing sample and first complete sample were **15.531 s apart**.

For each selected result, the fixture requested the same release again after 60 ms of continued gate presence. Both requests went through the same decision branch. The PLC compared the batch and pocket with its last accepted pair. It counted actual rising edges of the sorter output on every scan, independently of the count of refused requests.

| Inferred token | PLC hold | Exit beam | Duplicate count | Sorter starts |
|---|---:|---|---:|---:|
| 041 | 306 ms | Review | 1 | 1 |
| 042 | 0 ms | Pass | 2 | 2 |
| 043 | 304 ms | Pass | 3 | 3 |
| 044 | 0 ms | Pass | 4 | 4 |

The [desktop trace](../evidence/commissioning/20261229-025124-desktop.csv) contains the four gate edges, four blocked repeats with the gate still occupied and four separate exit edges. [OIP collection counters](../evidence/commissioning/desktop-exits.jpg) agreed with the HMI. A separate [held-gate test](../evidence/commissioning/ide-simulation.log) kept the gate blocked through alarm 21. It recorded one decision, one duplicate, one stroke and zero exits.

## T24 · Loss of either side

**Polling stopped during travel.** A single local Modbus client exchanged OIP headless sensors and outputs with the real Control Win application. It closed its socket while the infeed was moving at 0.9 m/s, then reopened it and read the PLC before writing inputs. The [Control Win trace](../evidence/commissioning/20261229-024833-control-win.csv) shows motion at 6,219 ms and alarm 22 with all motion commands off at 7,375 ms. These observations bound the transition to a 1,156 ms interval. The configured server timeout was 750 ms. The exact trip instant was unobserved. The headless scene advanced 60 more physics steps under the stopped command and reported zero speed. An earlier [desktop disconnect](../evidence/live/README.md) gave the same latched alarm on the original controller.

**PLC stopped during travel.** With desktop OIP connected directly, the operator register started batch 6. After two entry events and before the first gate, I stopped the PLC application from CODESYS. Windows service shutdown came later. The [last sample](../evidence/commissioning/20261229-025400-desktop.csv) at 2,312 ms showed the infeed command on. The [observer](../evidence/commissioning/desktop-stop.log) timed out at 3,015 ms. This 703 ms gap measures the observer, not belt stopping time. The speed column in the desktop CSV is the signed **sorter** command. The infeed is output bit 0.

[Immediately after loss](../evidence/commissioning/plc-stop.jpg), the external PLC indicator turned red. [A later Watch view](../evidence/commissioning/stop-watch.jpg) showed the same two carrier positions with OIP still playing. Infeed, spawn and sorter enable were false and the sorter speed command was zero. The two remaining simulated carriers were cleared when the scene stopped. During an [earlier attempt](../evidence/commissioning/20261229-025231-desktop.csv) a separate idle command socket timed out, so the stop was withheld and the batch continued. Only batch 6 is used for loss of the PLC.

## T25 · Reconnect at an occupied gate

The same [Control Win trace](../evidence/commissioning/20261229-024833-control-win.csv) records the following sequence. OIP headless kept the carrier in place across the socket interruption without resetting the desktop scene. The [adapter](../tools/loopback_tests.py) replayed command history against the [OIP scene](../scene/PCB-Check.oip) using [I/O wiring only](../tools/cell_wire.st). The PLC made every routing decision.

1. Gate 041 was occupied at step 243 with two admitted and no exits. Polling stopped. With motion disabled in the disconnected test client, the same gate was still occupied at step 303.
2. A read before restoring inputs showed alarm 22. Restoring ready with the gate high left the fault latched. Acknowledge succeeded. Confirm empty was refused. Reset increased denials by one. Start produced no motion or new batch.
3. The test cleared both virtual carriers to represent manual removal, verified the empty scene, confirmed two removals and reset to stationary Ready. A separate Start completed a new batch with three pass and one review collections.

**Timing limitation.** The PLC accepted one decision for 041 between the last connected hold and the fault sample. Its 300 ms fixture delay is shorter than the 750 ms communication timeout. No exit was credited. A command can therefore be issued before loss is detected. Reconnection did not start motion. This test shows that the fault stays on after an outage is detected. It does not show an immediate stop on one lost packet, what happens in shorter gaps, or safety on real equipment.

## Repeat the checks

Use a local simulation only. Keep the engineering software and virtual environment versions in the [setup guide](../README.md). The packaged records can be checked without a running PLC.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tools\verify_faults.py
.\.venv\Scripts\python.exe tools\check_coupled.py
```

For a new live run, follow the [local network precautions](COMMISSIONING.md) and use **PCB-HMI-Commissioning.project** in SP22 Patch 6. Use the existing project environment. Check the target is the local test runtime. Download only to a known idle PCB test application. Open Cell_HMI, log in and run the application. A local copy named PCB-HMI-Live was used for this run. Signature 21571 distinguishes it from the legacy 21570 map. IR0 bit 7 marks a replay, bits 8–11 count strokes and bits 12–15 count blocked repeats. All other legacy words retain their meanings. The legacy commission.py intentionally rejects this signature.

- For T24 client loss and T25, begin with a fresh idle application, no other clients and OIP desktop stopped. Run `python tools/loopback_tests.py --local-control-win` using the configured environment. This opt-in mode owns HR0 and HR1. It checks the Windows service, signature and idle inputs. It replaces normal OIP desktop polling for these cases. Allow the script to finish before opening any other Modbus connection.
- For T23, open PCB-Line.oip, verify external client 127.0.0.1 port 502 and zero offsets, then press Play. Inspect the empty scene and ready input. Run `python tools/observe_hmi.py 55` and press Start on Cell_HMI. Check the two counters, exit beams and collections.
- For reverse loss, on an empty line start a new observer and batch. Use Shift+F8 in CODESYS while the infeed is moving. Check the OIP indicator, positions and wired tags. Stop the scene, reconcile both carriers, log out and stop the local runtime. A boot application may remain installed. Check its signature before the next use.

The additional [IDE co-simulation](../evidence/commissioning/coupled.log) uses CODESYS ScriptEngine and OIP headless directly. The [separate IDE socket test](../evidence/commissioning/20261229-024435-network.csv) used a [local adapter](../tools/loopback_plc.py) with a test watchdog and explicit zero commands on connection loss. Its final zero row is an adapter action. The [adapter log](../evidence/commissioning/adapter.log) and these records are supplementary. Desktop loss behavior is established by the direct Control Win run above.

