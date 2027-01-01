# R1.8 · Label check and line history

This is the technical record for R1.8: what was tested, how to repeat it, and every Modbus register. For an overview, read [How it works](EXPLAIN.md).

[Walkthrough](../evidence/trace/walkthrough.mp4) · [Offline review](../PCB%20Trace.html) · [Project](../plc/hmi/PCB-HMI-Trace.project) · [Build log](../plc/hmi/Trace.log)

Save the standalone HTML and open it in a browser. Choose **Swapped label** first. The carrier shows 042 and the result names 041. No sorter command or exit time is recorded, because the board never moved. Under **Production batch**, choose PCB 041 to see a successful review exit. Under **60 reader trials**, select a numbered sample to see the input image and PLC scan.

## What was tested

| Part | How it works | Limits |
|---|---|---|
| Read | [OpenCV and ZXing-C++](../station/reader.py) read Data Matrix pixels. Only one recognized PCB-041 through PCB-044 symbol is accepted. | Generated labels. No physical camera was used. |
| Control | [Trace.st](../plc/hmi/Trace.st) calls the existing [release block](../plc/ReleasePermission.st) in the CODESYS 20 ms task. | SP22 Patch 6 IDE simulation for R1.8. The [native Control Win and desktop test](ADVANCED.md) covers R1.4. |
| Motion | [Bench](../station/bench.py) exchanges sensor and actuator words through [an IDE Modbus adapter](../tools/trace_sim.py). OIP headless computes motion and beam states. | The fixture tray is independent of the expected ID. Labels are separate images, with no camera tracking of the simulated cartons. The opt-in `--inspect` mode added in R1.9 binds [images to bodies](INSPECTION.md#tie-the-image-to-the-carrier). |
| History | [SQLite](../station/history.py) stores samples, commands, exits and events. [FastAPI](../station/dashboard.py) and an [OPC UA gateway](../station/gateway.py) read its contents. | Local and read-only. The OPC UA server is a Python copy of the data, not the one built into CODESYS. |

The OIP adapter deterministically reruns the scene to each successive physics step. PLC timers run in real time. Python process startup, scheduling and communications affect observed times. The faults are simulated, and this is not a safety system.

## Paired test and limits

The [input table](../evidence/trace/inputs.csv) contains 20 presentations each of visible 041, visible 042 and masked 042. Each group has ten angle and scale settings in two lighting conditions. All offer a fixture PASS for 041. A separate instance of the release block assumes the board is 041. Only the reader-based controller can drive the simulated sorter. The independently supplied truth column is used for scoring.

| Input | Order-only release requests | Reader-based outcome |
|---|---|---|
| Correct 041 | 20 correct | 20 pass requests |
| Swapped 042 | 20 incorrect | 20 alarm 20 stops without a stroke |
| Masked 042 | 20 incorrect | 20 review requests |

Trusting order gave 40 incorrect requests and reading the label gave none. The test set was made difficult on purpose, so these are not real-world rates. Reading a label cannot show that the inspection result is right, or that the label is on the right board. The masked images are from 042 only. The [timings](../evidence/trace/summary.json) cover decoding in memory, excluding camera acquisition, file I/O, PLC processing and transport.

The remaining [output rows](../evidence/trace/outputs.csv) have zero-based indices 60–69. They cover a frozen frame, stale source job, wrong pocket, wrong result ID, conflicting verdict, valid fail, stale job followed by a fresh message, same-sequence replay, lost gate occupancy and unavailable actuator. A 500 ms result timeout sends the board to review. A valid matching result at the decision deadline has priority. The [audit](../station/audit.py) checks what happened to each message.

## Connected evidence

The [raw archive](../evidence/trace/cell.jsonl) contains 83 poll samples and three end-of-run summaries with 22 PLC event records. Each sample carries the exact ten holding and ten input words, step, elapsed time and collection bins. Select the run and expected pocket together when investigating a mismatch. A confirmed exit requires a rising PLC count, and the offline audit separately checks the beam and destination bin.

- The swap run feeds tray image 2 first. The reader returns 042 against a PASS for 041. There are zero strokes and zero collected boards.
- The freeze run stops producing physics frames while Ready stays high and polling continues. Frame 31 stays fixed. The PLC records a saturated 400 ms TON and alarm 22. The client sees the stop 406 ms after the first sample of that frame. That interval has polling uncertainty. With motion commands off, the simulated drive reaches rest after a further 60 physics steps.
- The batch run uses all four saved images in order. The first verdict is FAIL. Three are PASS. Four strokes and four blocked repeats yield one review and three passes. The 12.031 s interval is between the start acknowledgement and the last observation. It is specific to this bench.

The test clears a stopped simulation by creating an empty scene and pulsing acknowledge, clearance confirmation and reset. This stands in for an operator removing and counting every carrier. Earlier [fault tests](FAULT_TESTS.md) document occupied resets. The current bench never starts a second run until reset succeeds.

## Run locally

Use Python 3.12 on Windows. Start in an extracted copy of the release. For the first six commands no vendor IDE, runtime, camera or physical equipment is required.

~~~powershell
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements-trace.txt
& $python -m station.audit
& $python -m pytest -q
& $python -m station.history
& $python -m station.gateway --check
& $python -m tools.check_trace_services
~~~

The final check uses Edge, a disposable SQLite database, a loopback server and a client subscription. It replays the saved swap and batch, checks that the browser follows the newest run, and verifies HTTP POST is refused. The [gateway check](../evidence/trace/opc.json) attempts a counter write and verifies the original value remains.

Run `python -m station.dashboard --serve` from the activated environment for the [local dashboard](http://127.0.0.1:8178/). Use `python -m station.gateway` in another terminal for the local OPC UA endpoint `opc.tcp://127.0.0.1:48418/trace/`. Namespace `urn:pcb:trace:1` contains the Cell object and nine tags including Cell.passed and Cell.alarm. The gateway allows anonymous unencrypted reads on loopback. Use it only in a local lab. Stop either service with Ctrl+C. A connected display means the history service responds. A stopped PLC can leave a valid last record.

The local database lives in `.cache/station.sqlite`. Importing the same records twice changes nothing, and conflicting records raise an error. This query shows the history of one board.

~~~sql
SELECT run, expected, observed, command, confirmed, gate_ms, command_ms, exit_ms, alarm
FROM boards WHERE expected=41 OR observed=41 ORDER BY run;
~~~

### Repeat the engineering runs

Use a working copy. The included binary is ready to inspect. To rebuild it in a separate copy, move that copy's Trace project aside, run `python tools/make_trace.py` and use the SP22 ScriptEngine to execute `.cache/build_trace.py`. Keep the existing Integrated project and source intact. The [generator](../tools/make_trace.py) derives the Trace source from the earlier version and updates the visualization. The generated production project compiled with zero errors and warnings.

For a new run, create the cache directory and define the script launcher in PowerShell.

~~~powershell
New-Item -ItemType Directory -Force .cache | Out-Null
$ide = 'C:\Program Files\CODESYS 3.5.22.60\CODESYS\Common\CODESYS.exe'
function Start-TraceSimulation([string]$script) {
  $file = (Resolve-Path -LiteralPath $script).Path
  Start-Process -FilePath $ide -ArgumentList @('--profile="CODESYS V3.5 SP22 Patch 6"', '--noUI', ('--runscript="{0}"' -f $file)) -WindowStyle Hidden -PassThru
}
$session = Start-TraceSimulation 'tools\trace_vectors.py'
Wait-Process -Id $session.Id
Get-Content .cache\vectors.log -Tail 4
~~~

The [test harness](../tools/trace_vectors.py) checks both PLC source bodies against the project before replacing the mapped I/O with local test variables in a temporary copy. It injects sensor and result fields and records actual decisions in `.cache/trace-plc.csv`. Compare against the archived table using decision fields. Scan numbers and timer readings can vary. Run `python -m station.reader` only in a scratch copy to regenerate images and timing data.

For the connected run, install OIP with its headless executable in the default per-user location as in [commissioning](COMMISSIONING.md). Launch a fresh IDE simulation per bench run. Keep the desktop scene stopped. Allow the server log to show LISTENING before running the client.

~~~powershell
$session = Start-TraceSimulation 'tools\trace_sim.py'
Get-Content .cache\server18.log -Wait
~~~

Press Ctrl+C to stop following the log after LISTENING. Then run the following commands.

~~~powershell
try { & $python -m station.bench }
finally {
  Set-Content .cache\finish-trace 'stop'
  Wait-Process -Id $session.Id
  Remove-Item -LiteralPath .cache\finish-trace
}
~~~

The test adapter binds to 127.0.0.1 port 15028 and closes after twelve minutes or a stop marker. It copies prepared input values and a compact output snapshot. The ST controller supplies every route decision. The client logs each attempt separately under `.cache`. Earlier development runs exposed IDE variable-reference and polling timeouts. The adapter now prepares changed fields only. The transport timeout is three seconds. The PLC freshness limit remains 400 ms. Do not count a run with a timing fault or interruption as a pass. R1.8 was not run on Control Win.

### Register map and recovery

All offsets start at zero. FC16 writes a single consistent ten-word block. FC04 reads ten words. This is a new interface. The earlier desktop scene does not supply the extended packet.

| Holding offset | Purpose |
|---|---|
| 0 | Sensor bits 0–4 for gate, entry, pass, review and Ready |
| 1 | Low byte for Start, acknowledge, confirm, reset, jam and stop bits. High byte selects the diagnostic page |
| 2–4 | Fresh frame sequence, message sequence and message job |
| 5 | Pocket in low byte. Code in high byte, with 0 absent, 1 pass, 2 fail and 3 disputed. From R1.9 code 3 also means the image inspection was uncertain. Both go to review with reason 11 |
| 6–9 | Decoded label, result ID, source job and active job tag |

IR0 holds command bits, stroke and duplicate counts. IR1 is 21578. IR2 echoes the frame. IR3 echoes the page and low message byte. IR4 holds the state and alarm. Page 0 IR5–9 contain gate and read IDs, result and verdict, packed counters and reason, gate hold time and exit counts. Page 1 IR5–9 contain job, discard count, full message acknowledgement, fault age and event count. Pages 2–17 return the ring slot's scan number, event kind, expected ID, observed ID and the current event count.

A frame advances only after an OIP physics update. Page reads reuse the old sequence. Within a job, message numbers must increase. Acknowledgement means the message was consumed, including discarded messages. Use distinct job tags for each batch. The 16-bit IDs are scoped to a local session and cannot authenticate a producer. The bench reads the first event immediately and retrieves the remaining 16 at completion, checking the counter for overrun. The PLC ring is volatile. SQLite retains the collected records.

### Optional physical reader check

Print [the two labels](labels.html) and show one at a time. Only an explicit `python -m station.camera --camera 0` opens the webcam. It shows a local preview, reports a label after three consistent frames and exits after one minute or Q. No frames are saved or sent to the PLC. This step is unverified.

Regenerate the portable HTML with `python -m station.dashboard` after restoring the release archive into a fresh database. `python tools/record_trace.py` uses Edge and FFmpeg for the silent 48-second walkthrough.

