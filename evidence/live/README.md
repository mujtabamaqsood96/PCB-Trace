# PCB inspection on CODESYS Control Win and Open Industry Project

**28 December 2026 · Local software commissioning**  
[Watch the repeat run](PCB-ControlWin.mp4) · [First run](first-run.mp4) · [Register map](../../docs/COMMISSIONING.md) · [Direct connection](direct-endpoints.txt)

## Why the first board waits

The first result says PASS for carrier 042, but 041 is at the gate. Using results in arrival order would release 041 incorrectly. The controller holds the gate for up to 500 ms for the correct ID. In the first pair, 041 receives FAIL and goes to review. In the second pair, 043 receives a late PASS and avoids unnecessary review.

OIP supplied the simulated entry, gate and exit beams. Control Win ran a 20 ms Structured Text task and commanded the feeder, conveyor and reversing sorter. The [test fixture](../../plc/inspection_fixture.st) supplied inspection results in order 042, 041, 044, 043. The gate IDs were inferred from the pocket sequence. The test assumes no overtaking and no missed carriers. It does not exercise a barcode reader or camera. The logging client operated virtual push buttons and sampled signals. OIP communicated directly with the PLC on 127.0.0.1 port 502.

## Eight confirmed routes in two complete batches

| Carrier | Inspection result | Reference hold | PLC hold, first / repeat | Exit beam, both runs |
|---|---|---:|---:|---|
| 041 | Late FAIL | 300 ms | 309 / 308 ms | Review |
| 042 | Early PASS | 0 ms | 0 / 0 ms | Pass |
| 043 | Late PASS | 300 ms | 305 / 308 ms | Pass |
| 044 | Early PASS | 0 ms | 0 / 0 ms | Pass |

The [first trace](20261228-215057-run.csv) took 15.515 s from sampled advance to complete. The [repeat](20261228-215224-run.csv) took 15.609 s after jam recovery. Each captured 264 samples with a median gap of 62 ms during motion. The wall clock, controller timer and 50 ms Python reference clock differ. Sequential register reads can show a one-sample gap even when the PLC records a zero hold. The [first report](20261228-215057-run.json) and [repeat report](20261228-215224-run.json) separate these measurements.

Run the following from the project root to regenerate both JSON reports from the saved logs without connecting a PLC.

```powershell
python tools/verify_live.py evidence/live/20261228-215057-run.csv evidence/live/20261228-215224-run.csv
```

## Faults and recovery

- **Blocked sorter.** The [jam trace](20261228-215132-jam.csv) shows two admissions, sustained gate presence, one routing decision, zero confirmed exits, alarm 21 and a rejected reset. Repeated Start did not override the fault. This tests Start inhibition. A repeated release request for the same pocket remains a separate test.
- **Restart.** Clearing the simulated scene removed both outstanding carriers. The [recovery trace](20261228-215217-recover.csv) recorded two manual removals and a stationary reset. A separate Start began the repeat run. The removal field retains the previous reconciliation count across batches.
- **Loss of OIP polling.** [Before disconnect](20261228-215435-read.csv), two carriers had entered and the conveyor was on. The recorder disconnected before OIP stopped. The [next read](20261228-215438-read.csv) showed alarm 22, no motion commands and zero exits. [Reconnecting](20261228-215444-read.csv) left the fault latched until [reconciliation and reset](20261228-215455-recover.csv). The samples do not establish the exact time to trip. See the subsequent [R1.3 report](../../docs/FAULT_TESTS.md) for the controller-stop and occupied-reconnect tests.

## Design limitation

All presence beams can be clear with a carrier between sensors. The [offline inventory check](../oip/protected-clearance.csv) blocked a false empty-line confirmation using spawn and collection counts. The external controller still relies on operator inspection. Its next improvement is independent inventory reconciliation with explicit handling of manual removals. The tested cell is a simulation with no physical safety validation.
