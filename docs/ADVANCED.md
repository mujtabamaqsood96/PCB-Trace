# R1.4 · Clean install and PLC comparison

This is the test record for R1.4. The release logic moved into its own PLC block, and its outputs were compared with expected values on every scan.

**29 December 2026** · [Integrated CODESYS project](../plc/hmi/PCB-HMI-Integrated.project) · [OIP scene](../scene/PCB-Line.oip) · [PLC source](../plc/hmi/Integrated.st) · [Release interlock](../plc/ReleasePermission.st) · [Build log](../plc/hmi/Integrated.log)

| Acceptance case | Result | Evidence |
|---|---|---|
| T30 · Clean deployment | Passed. Cell_HMI started a four-carrier batch on Control Win. Three pass exits and one review exit, four rejected repeats, zero alarms. | [Raw desktop samples](../evidence/commissioning/20261229-031411-desktop.csv) · [Checkout and file hashes](../evidence/advanced/checkout.json) |
| T31 · Reference replay | Passed. All four output bits agreed on all 348 input scans across 40 sequences. | [Frozen inputs and expected masks](../evidence/advanced/vectors.csv) · [Scan comparison](../evidence/advanced/comparison.csv) |
| T32 · Timing and recovery | Passed. Four native on-delay timer runs added 118 scans. The full controller also rejected reset while occupied and required a separate Start. | [Simulator buffer](../evidence/advanced/observed.csv) · [Controller recovery](../evidence/advanced/controller.log) · [Summary](../evidence/advanced/summary.json) |

The two simulator tests produced **1,864 individual output comparisons, zero mismatches**. These are 466 scans of four outputs each. The 662 desktop samples are a separate measurement.

## T30 · What was deployed

The workspace had no Git history. A local repository was seeded from the R1.3 distribution, then the test candidate was committed as `b17ab80ef36749abfee61a7bbd99a2ccea3b2b5f`. A separate clone started with an empty Git status. A new Python 3.12.10 virtual environment installed the pinned dependencies from downloaded wheels and passed pip check. The test reused installed CODESYS V3.5 SP22 Patch 6 x64, Control Win V3 x64 3.5.22.60, OIP desktop 2026.12.13 and Edge on the same Windows machine.

The original 24 automated checks passed in that clone. The exported replay retained its digest. The offline Edge test, OIP mechanical tests, two archived live audits and prior fault trace checks passed. All five earlier MP4 files opened with FFprobe. The [walkthrough](../evidence/PCB-incident.mp4), [live sorter video](../evidence/live/PCB-ControlWin.mp4) and [training HMI clip](../evidence/hmi/recovery-batch.mp4) illustrate earlier versions. The dated CSV is the record of this new desktop session. After acquisition, the release added evidence, documentation and offline verification tests. The deployed binary and scene match the tested commit.

### Direct Modbus run

The clean clone's HMI project was opened in CODESYS and its application ran on local Control Win. IR1 changed from 21571 to **21572**. The imported PCB-Line scene polled 127.0.0.1 port 502, with both register offsets zero. HR0 went from 0 to 16 as the ready input came on. Start was pressed on Cell_HMI. The [observer](../tools/observe_hmi.py) read the inputs and outputs. It issued no control commands. The separate operator register stayed zero throughout the recording.

| Inferred carrier | First gate sample | PLC hold | Sorter command | First exit sample | Exit |
|---|---:|---:|---:|---:|---|
| 041 | 4,531 ms | 307 ms | −1.85 m/s | 5,422 ms | Review |
| 042 | 7,125 ms | 0 ms | +1.85 m/s | 7,734 ms | Pass |
| 043 | 12,500 ms | 305 ms | +1.85 m/s | 13,391 ms | Pass |
| 044 | 14,938 ms | 0 ms | +1.85 m/s | 15,563 ms | Pass |

The first advancing sample was at 578 ms and the first complete sample at 16,250 ms. This gives **15.672 seconds** on the recorder clock. Each gate had one sorter start and one refused repeat before the corresponding exit. The final sample at 26,984 ms still had motion off. Register reads were sequential, so individual sample times have polling uncertainty.

## T31 · How the comparison works

The earlier commissioning program made its matching decision inline. R1.4 moves release permission into FB_ReleasePermission. The live batch used the new block inside PLC_PRG. The simulator [runner](../tools/run_permission.py) opened the same project, verified the block source against the published ST ignoring whitespace, removed Ethernet from its test copy and replaced only the calling program with an instrumented test program. The [simulation log](../evidence/advanced/permission.log) records a 20 ms task. Each task cycle captured the applied inputs and actual outputs into a PLC array. ScriptEngine read the completed buffer after the final scan.

The [vector generator](../tools/permission_vectors.py) gets gate timing and route decisions for 16 sequences from the existing [Python policy C model](../cell.py). The other 24 sequences use explicit expected outcomes for invalid inputs, conflicting results, wrong carrier IDs, previous runs, repeated requests and recovery. The expected column stays outside the PLC stimulus. The [comparator](../tools/compare_permission.py) checks index continuity, every echoed input and all four output bits. Tests also deliberately corrupt an input and insert a late release into copies of the observations to demonstrate that the checks detect both errors.

The raw signal mask assigns 1 to Hold, 2 to Release, 4 to Review and 8 to Fault. Zero means no active output. Release and Review are single-scan requests. A continued high beam cannot authorize another stroke. The input mask follows the flag column order in vectors.csv, starting at bit 0. The six remaining inputs are numeric. The vector time column specifies logical stimulus time. A value of −1 marks an empty rearm scan. Simulated 499, 500 and 501 ms inputs exercise decision priority by setting the timeout bit explicitly.

## T32 · Real timer scans and recovery

A separate set of four runs used a native Standard.TON with a 500 ms preset and a second long-running TON to measure elapsed controller time. A reset scan separated each run. The recorder checked every scan through three additional scans after timeout. The first scan where the timer reports elapsed is the deadline scan.

| Scenario | Last scan before deadline | First due scan | Observed output |
|---|---:|---:|---|
| No result | 496 ms | 516 ms | Review once |
| Matching PASS on the due scan | 478 ms | 500 ms | Release once |
| PASS one scan after the due scan | 494 ms | 514 ms | Review on timeout, no later release |
| Actuator unavailable on the due scan | 480 ms | 500 ms | Fault, latched after readiness returned |

The nominal 20 ms task does not guarantee a scan at exactly 500 ms. These measurements describe the local simulator. A result first visible on the due scan wins over timeout. They do not show the order of events within one scan, or an exact 500 ms cutoff.

The [full-program test](../tools/verify_integrated.py) separately exercised held presence, readiness loss during routing, reset denial, clearance, an operator stop and an unavailable actuator. The last fault blocked the decision before any stroke. Restoring the actuator alone left the fault latched. Acknowledgment, empty-line confirmation and an accepted reset cleared it with motion off. A separate Start began batch 5.

### Scope and limitations

- OIP provides simulated carriers, sensors and exit events. The live fixture infers ID from order and supplies synthetic results. Reader disagreement, stale source epochs and disputes were injected at the function block inputs in simulation. There is no physical reader or inspection hardware.
- R1.4 inhibits a new decision if the actuator is unavailable at the gate. R1.3's jam scenario recorded a decision and then a missing exit. Historical traces retain the original behavior.
- The [R1.3 link-loss timing limitation](FAULT_TESTS.md) still matters. A loss can precede its detection by the server watchdog. The block acts on the readiness input it receives. These tests say nothing about physical safety.

## Reproduce the tests

Use the [Python setup](../README.md) in a fresh copy. When cloning the supplied Git bundle on Windows, use `git clone -c core.autocrlf=false PCB-Inspection-R1.4.bundle pcb-check` to preserve bytes. The final commit includes the verification records. Check out the candidate hash above separately to inspect the exact pre-test tree. Use the final commit for the offline audit.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m pytest -q
& $python tools\compare_permission.py
```

For T30, use an isolated local simulation and the [network checks](COMMISSIONING.md). Open PCB-HMI-Integrated.project with the existing project environment, select the local Control Win test target, log in and run the application. Confirm IR1 equals 21572. Import PCB-Line.oip and verify External PLC, 127.0.0.1, port 502 and both offsets zero. Press Play in OIP. With an empty line and Ready lit, run `python tools/observe_hmi.py 45 --integrated` and press Start in Cell_HMI. Compare the four exit edges and final counts. Stop the simulation and local runtime after testing. Earlier tools targeting 21570 or 21571 intentionally reject this revision. A boot application may persist between sessions.

For a new IDE run, use a disposable copy and close any existing IDE simulation. The following runs the named ScriptEngine scripts in sequence. The first records into .cache and the second replaces the local controller test log. Check for a new completion message in each log before accepting results.

```powershell
$ide = 'C:\Program Files\CODESYS 3.5.22.60\CODESYS\Common\CODESYS.exe'
foreach ($name in 'run_permission.py','verify_integrated.py') {
    $script = (Resolve-Path ".\tools\$name").Path
    $opts = @('--profile="CODESYS V3.5 SP22 Patch 6"', '--noUI', ('--runscript="{0}"' -f $script))
    Start-Process -FilePath $ide -ArgumentList $opts -WindowStyle Hidden -Wait
}
Get-Content .cache\permission.log -Tail 3
Get-Content evidence\advanced\controller.log -Tail 3
& $python tools\compare_permission.py --new
```

To rebuild the binary, use [build_integrated.py](../tools/build_integrated.py) through the same ScriptEngine command in a working copy with the prior Integrated project moved aside. It uses the R1.3 commissioning project and the standalone permission block. Keep the original archived evidence with the original binary.
