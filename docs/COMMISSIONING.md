# PCB-Inspector commissioning notes

For the current 21572 application see the [R1.4 instructions](ADVANCED.md). For 21571 use the [R1.3 commissioning report](FAULT_TESTS.md). The instructions below cover the earlier 21570 application.

## Scope

Use only a local Windows simulation with no physical I/O. The earlier [conveyor test](compatibility/README.md) has a different map. The external project uses CODESYS Control Win V3 x64 3.5.22.60, a 20 ms cyclic task, Modbus Server 4.6.0.0 and a 750 ms server timeout. OIP desktop 2026.12.13 is the client. The PLC returned signature 21570 on the local [idle read](../evidence/live/20261228-170530-read.csv) and later completed [two live batches and fault tests](../evidence/live/README.md). The reader verifies that signature but does not include it as a CSV column.

## Start and verify

1. Close other test clients. Use an isolated local environment. Confirm Windows Firewall is active and blocks unsolicited inbound connections. The server's adapter binding is disabled because Control Win rejected the loopback adapter on this machine. That makes it listen on **0.0.0.0 TCP 502** while active. Both OIP and the recorder target 127.0.0.1. Do not add firewall exceptions.
2. Start CODESYS Gateway and the local Control Win V3 x64 runtime. If the downloaded boot application starts, check the listener owner before opening OIP. Otherwise open [PCB-Inspector.project](../plc/PCB-Inspector.project) in SP22 Patch 6. Select the local machine under Gateway-1, verify the target is Control Win x64, sign in locally and start the PCB application. Do not replace another controller application.
3. Check `Get-NetTCPConnection -LocalPort 502 -State Listen` and use `Get-Process -Id <OwningProcess>` to verify CODESYSControlService. Run `.\.venv\Scripts\python.exe tools\commission.py read`. It should return an idle row. Stop if the signature check fails.
4. Open [PCB-Line.oip](../scene/PCB-Line.oip) and check External PLC, loopback, port 502, and base offsets 0. Press Play. Inspect the empty line. Verify a second read shows sensors 16, no operator command, no alarm, and state 0 or 6. A Start launches the full four-carrier fixture.
5. Run `.\.venv\Scripts\python.exe tools\commission.py run` for a logged start. Expect decisions 041/REVIEW, 042/PASS, 043/PASS, 044/PASS, four feedback events and final state 6. Confirm the actual exit sensor transitions in the CSV. The script writes only operator keys in holding register 1. It never writes sensor bits or conveyor outputs. The PLC itself generates the simulated results. A session log appears in evidence/live.
6. On a clear, stationary cell, the command `jam` injects a blocked sorter, repeats Start, acknowledges and requests reset while blocked. Alarm 21 must remain. Stop the simulation and account for every carrier, including between beams. Clear the virtual scene to remove outstanding carriers to manual review. Restart the empty simulation, check all positions, and use `recover` only after confirming removal. This command acknowledges, **attests a complete physical check** and requests reset. It leaves the cell stationary. Start separately.
7. Stop the simulation and use Online → Reset Warm on this test application to clear the listener. Verify no port 502 listener remains, log out and stop the local test service if required. Recheck port ownership after a runtime restart because a boot application may be retained.

Do not run the polling recorder during a disconnect test. Another client can affect server watchdog behavior. Check loss of each side separately. A single ready beam is a permissive, not proof of fresh communication. Loss of OIP polling latched alarm 22. The [new HMI tests](FAULT_TESTS.md) cover controller loss during motion and recovery with an occupied pocket. Exact trip timing remains unmeasured. Do not treat an unchanged last value as fresh feedback.

## Register map, zero based

| Register | Meaning from least significant bit |
|---|---|
| HR0, OIP → PLC | Gate, entry, pass eye, review eye, ready, Start, Jam, Ack, Check, Reset, Stop |
| HR1, operator → PLC | Start, Ack, Confirm removal, Reset, Jam, Stop |
| IR0, PLC → OIP | Convey, review indicator, sorter run, feed, fault, acknowledged, checked |
| IR1 | Project signature 21570 |
| IR2–3 | SortSpeed REAL, low word first. Positive to pass, negative to review |
| IR4 | State bits 0–2, alarm 3–7, epoch 8–11, denied resets 12–15 |
| IR5 | Gate ID low byte, selected result ID high byte |
| IR6 | Latest result ID low byte, verdict high byte (1 PASS, 2 FAIL) |
| IR7 | Entries 0–2, pockets 3–5, decisions 6–8, reason 9–15 |
| IR8 | Last wait in milliseconds |
| IR9 | Pass bits 0–3, review 4–7, last reconciled removal count 8–15 |

States 0 ready, 1 advancing, 2 holding, 3 diverting, 5 fault, 6 complete. Alarms 20 identity or sequence, 21 motion or exit, 22 permissive lost, 24 stop. The two register reads are sequential. CSV time is local monotonic elapsed milliseconds. It is independent of both the PLC and simulation clocks.

## Rebuild

Run `python tools/compile_logic.py` then `python tools/build_cell.py` to regenerate the program and scenes. The unguarded embedded scene adds one automatic start. The guarded variant also checks inventory. The external scene uses real mapped I/O and a separate Start. An optional [CODESYS script](../tools/build_codesys.py) targets the installed ScriptEngine and specified device versions. It writes PCB-Inspector-rebuilt.project separately. Check the resulting offline build log and configure the local gateway before commissioning. The supplied binary is the original build, independent of that optional script.

