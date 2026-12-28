# R1.4 verification · 29 December 2026

The [clean checkout and advanced PLC report](../docs/ADVANCED.md) completes T30, T31 and T32. It includes the local commit, direct desktop trace, CODESYS simulator log and all scan comparisons.

# R1.3 verification · 29 December 2026

The [commissioning report](../docs/FAULT_TESTS.md) records the direct desktop run and the separate headless disconnect test. Both used CODESYS Control Win and a copy of the commissioning project from the working directory.

In a clean extraction, the [ScriptEngine test](../tools/coupled_cell.py) ran the packaged HMI controller in IDE simulation against OIP headless. The [fresh run log](commissioning/clean-coupled.log) records alarm 22, a denied reset at an occupied gate, two removals, stationary recovery and a new batch. Four strokes, four refused repeats and four independent exits matched the packaged trace. The last OIP sample reflects the preceding command. The readback for the next command was stopped.

A second fresh extraction used the installed Python environment, OIP and Edge. All 24 pytest checks passed, including two negative checks against deliberately altered copies of the commissioning data. Regenerating the replay retained its SHA-256 hash. Edge at 1280 × 720 passed the offline controls and JSON export test. OIP reran the routing and recovery scenarios, including the known blind spot between sensors and the inventory guard. Both earlier Control Win traces and the new commissioning traces passed independent offline checks. FFprobe read the published incident, training and controller clips. The original videos predate the R1.3 fault tests.

To repeat the IDE test, extract a disposable copy, close any other CODESYS simulation and run the following in PowerShell from that copy. This writes new coupled logs into the disposable copy. Use the Python environment described in the [README](../README.md).

```powershell
$ide = 'C:\Program Files\CODESYS 3.5.22.60\CODESYS\Common\CODESYS.exe'
$script = (Resolve-Path .\tools\coupled_cell.py).Path
$arguments = @('--profile="CODESYS V3.5 SP22 Patch 6"', '--noUI', ('--runscript="{0}"' -f $script))
Start-Process -FilePath $ide -ArgumentList $arguments -WindowStyle Hidden -Wait
Get-Content .\evidence\commissioning\coupled.log -Tail 4
.\.venv\Scripts\python.exe tools\check_coupled.py
```

R1.3 reused installed dependencies on this PC. The direct run from a fresh checkout and optional comparisons were completed in R1.4.

---

# R1 verification, 28 December 2026

A fresh extraction of the local release archive used the existing Python environment, Edge and OIP installation. The run completed at 21:34 local time. Only the acceptance record and this verification note were added or updated after the clean rerun.

- 21 pytest checks passed, including a second accounting of all 300 runs from the archived events.
- Regenerating PCB Replay.html from the extracted inputs preserved its SHA-256 digest.
- The offline Edge test at 1280 × 720 passed stepping, seeking, playback, selecting a carrier, comparing policies, viewing results and downloading a JSON trace. It checked visible PCB geometry and the timeline fit.
- The extracted source regenerated the PLC text and the three OIP scenes. OIP headless verified routing, the blocked stroke, denied reset and separate Start after recovery.
- Invalid clearance reproduced four confirmed exits against five collected items. The separate guarded offline scene rejected that reset and completed an empty-line restart.

The local CODESYS server was stopped after an earlier desktop session change. This extraction test did not commission the external PCB scene, run on a new machine, or exercise the remaining live acceptance cases.
