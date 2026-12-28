# Project DT | PCB inspection and routing

**Engineering specification 1.1 · Proposed design · 28 December 2026**

**Can we keep failed circuit boards out of the pass lane when inspection results arrive out of order, without sending every delayed board for manual review?**

Build one small electronics production cell with an inspection station, an indexed conveyor and a two-way gate. Let a reviewer delay a result, watch the wrong board get released under a deliberately simple controller, then replay the same workload with identity checks enabled. Show which boards changed lanes, what the controller knew and how much useful output the extra checks cost.

This document defines the experiment and the software to build. All timing values are proposed simulation parameters. All counts below describe planned tests or worked examples. No performance has been measured yet.

**Platform decision · revision 1.1** — Build the 3D cell in Open Industry Project for Windows. Use CODESYS Development System V3.5 and Control Win SL for the live PLC demonstration, with the integrated CODESYS visualization as the operator screen. Keep the Python reference model for experiments and public replay. Section 04 gives the alternatives, costs and first compatibility test. Section 06 replaces the original custom network map.


## 01 · Product decision

**Working title for a résumé** — PCB Inspection Line | Virtual Commissioning & Fault Testing

**First audience** — an automation, test or embedded engineer evaluating a graduate candidate. Within one minute they should understand the failure, see how they can reproduce it and find the evidence behind one numerical claim.

**Why this particular factory** — It connects your Lattice experience in FPGA integration and testing to the manufacturing floor. Your EV project already demonstrated MQTT, AWS telemetry and dashboards. Nexus-XLe demonstrated hardware control. Here the new evidence is an independently testable control decision, an industrial communications interface and the ability to reproduce a production defect.

| Decision | Proposed choice | Reason |
|---|---|---|
| Process | Single-board inspection, transport and sorting | A wrong decision has an observable consequence. There is no need to model a whole plant. |
| Primary question | How much does waiting for a matching result help? | A system that sends every board to review could look perfect on escaped defects alone. |
| First milestone | Local simulation, automated comparisons, replay and short video | A defensible project can be shown before a PLC or 3D scene is ready. |
| Main release | Open Industry Project 3D cell linked to CODESYS Control Win SL over Modbus TCP | Show the same incident in a working sensor-to-actuator loop. |
| Next experiment | Independently compare the Structured Text interlock to recorded Python test vectors | Adds evidence for PLC testing and commissioning. |
| Cost constraint | Use the present laptop and local software | No purchases, cloud services, proprietary factory models or training dataset required for the first release. |

**Terminology.** Project DT is the working folder name. Call the first release a *simulated PCB inspection line* or *software-in-the-loop virtual commissioning testbed*. It models an invented line. A physical twin claim would require a real identified asset, synchronized observations and validation against it. A real network connection between two programs alone cannot demonstrate that. [NIST's discussion of model credibility](https://www.nist.gov/publications/credibility-consideration-digital-twins-manufacturing) informs this distinction.

## 02 · Evidence and differentiation

### What real production equipment does

- [Keysight's PCBA test example](https://www.keysight.com/blogs/en/tech/2024/07/01/creatingbarcodeforpanelboards-final) explains how unit serial numbers associate boards with test measurements. Use one board per carrier and two simulated readers. Panel handling is outside the first scope.
- [The Hermes Standard Q&A](https://www.the-hermes-standard.info/q-a/) describes transferring board identity and production information between SMT machines. It motivates following the board across stations. Our register map is project-specific. It does not implement IPC-HERMES-9852.
- [Manncorp's inspection conveyor](https://www.manncorp.com/products/pcb-inspection-conveyor-aoi-spi) separates suspect boards for inspection while good boards continue. Represent that function with a pass lane and review tray. The geometry and cycle times here are original simplifications.
- [IPC-1782B's scope](https://www.ipc.org/TOC/IPC-1782B_TOC.pdf) places traceability in electronics manufacturing. Use a board history and a reason for each decision. No compliance assessment is proposed.

An asynchronous result arriving after another board's result is our **constructed stress case**. Those sources establish the industrial context. They provide no measured fault probability or evidence that a particular vendor has this defect.

### What employers can inspect

| Hiring signal | Evidence to hand over | How to demonstrate it |
|---|---|---|
| [BEUMER graduate automation](https://jobs.smartrecruiters.com/BEUMERGroup1/744000154976400) describes virtual commissioning, PLC programming, I/O and documentation | State diagram, I/O table, controller tests and CODESYS project | Disconnect the controller. Show the stop, reset conditions and a clean restart. |
| [Avanceon application engineering](https://avanceon.breezy.hr/p/e9f8f353f1c0-application-engineer) covers interlocks, Modbus, alarms and factory acceptance tests | Modbus trace, alarm list and documented acceptance results | Read one input block and trace the output command to a board. |
| [Bosch Malaysia test engineering](https://jobs.smartrecruiters.com/BoschGroup/744000128397279-test-engineer) highlights test coverage, troubleshooting, scripting and efficiency | Fault matrix, automated regression suite and throughput comparison | Explain the slowest good board and one failed test found during development. |
| [Abu Dhabi automation role](https://jobs.smartrecruiters.com/GhobashGroup/744000118165588) includes acceptance testing and commissioning | Reproducible acceptance checklist with expected and actual output | Demonstrate why clearing an alarm does not authorize motion. |

These descriptions are skill references. Some roles have nationality or experience restrictions. The project does not establish eligibility or vendor-specific PLC experience.

### What already exists

| Reference | Existing capability | Decision for this project |
|---|---|---|
| [Unity conveyor](https://github.com/Dr-AMH/IndustrialConveyorDigitalTwin) and [automated sorting cell](https://github.com/KiskuAryan/DigitalTwinUnity) | Virtual sensors, machine status, sorting, jam detection and recovery | Keep the visuals compact. Lead with the wrong board leaving the line. |
| [Factory I/O failure injection](https://docs.factoryio.com/manual/failure-injection/) | Operators can override sensor signals and hide injected failures | Inject faults below the controller interface and record what was actually visible. |
| [HSU TwinFlow](https://github.com/imb-hsu/twinflow) | Configurable simulations, fault labels and held-out evaluation | Reserve unseen workloads and keep the answer key out of the control path. |

**Differentiator.** A reviewer can select one escaped board, inspect the evidence available at the gate, change the decision rule and rerun the same input schedule. They can see the trade-off among escapes, unnecessary reviews and good boards per minute. The contribution is the implementation and evidence for this particular problem. No claim of research priority or a first-ever invention is needed.

## 03 · The demonstration

### The two-board incident

This is a hand-worked example to build and test against. Board 041 is defective. Board 042 is good. The inspection service finishes 042 first. A gate reader independently reports which board is physically present.

| Simulated time | Observation | Arrival-order baseline | Identity check with a 500 ms wait |
|---|---|---|---|
| 0.00 s | 041 enters inspection | Begin tracking | Begin tracking |
| 1.00 s | 042 enters inspection | Two boards in flight | Two boards in flight |
| 1.45 s | PASS for 042 arrives | First result in queue | Save under 042 |
| 3.00 s | 041 reaches the gate | Apply PASS from 042 to 041 | No result for 041. Hold the gate. |
| 3.30 s | FAIL for 041 arrives | Too late to reverse the decision | Route 041 to review. Record 300 ms wait. |
| 4.00 s | 042 reaches the gate | Apply FAIL from 041 to 042 | Use PASS for 042 and release it. |

The route command commits at the decision time. The simulated exit confirms 250 ms later. A third policy sends an unmatched board to review immediately. Run a second example where 041 is **good** and its PASS arrives at 3.30 s. Only that second example demonstrates why a bounded wait can save a good board from unnecessary review.

### What the viewer should see

1. Open a saved incident with **041** selected. Show a quiet side view of the boards and a large marker over the gate. Hide the defect label until the decision is made.
2. Freeze at 3.00 s. Put **Board at gate 041** beside **Result received 042 · PASS**. Let the viewer predict the outcome before revealing it.
3. Reveal the baseline's wrong release. Switch to the same incident under identity matching. Draw a line from the decision to the exact result event it consumed.
4. Show the late-good case, then the actual comparison chart. A replay badge must distinguish stored events from a running simulated line.
5. End with one limitation. A wrong PASS carrying a valid, matching ID can still escape. Demonstrate that counterexample separately.

**Minimum visual acceptance.** The board ID, result ID and destination remain legible in a 1280 × 720 recording. Use labels, symbols and contrasting shapes together. A user can pause, step, select a board and replay without a mouse using focusable controls. Never use an animation timer as the source of production counts.

## 04 · Scope, tools and prerequisites

### What to have ready

| Item | Evidence from the laptop | Plan |
|---|---|---|
| Windows workstation | RTX 5060 Laptop GPU, 16 GB RAM and about 287 GB free on T at inspection | Run one local application and one browser. No GPU compute is assumed. |
| Editor and history | VS Code installation, Git, Python 3.10, 3.11 and 3.12, Edge and FFmpeg | Start a local Git repository during implementation. Use Python 3.12 in a fresh project environment and record the exact versions that pass tests. |
| Preliminary setup | A Python 3.10 environment exists with FastAPI, Uvicorn, pyModbusTCP, pytest and HTTPX. Imports were checked for the first four. | Treat this as a preliminary setup only. Resolve current compatible dependencies in the new environment, run a smoke test and freeze the tested set. Keep environments and caches out of Git. |
| Front end | The previous Three.js files are available locally. | Use the plant simulator for 3D. Keep SVG for a standalone incident viewer. |
| Local prerequisites | Windows 11 64-bit. No Npcap or CODESYS service appeared in the local check. The Windows simulator download endpoint responded. | Verify the exact desktop build and runtime before committing to scene design. Neither the software pair nor its network path has been tested here. |
| Inputs | No factory data or hardware assumed | Write synthetic JSON scenarios. Use original board geometry and labels. Keep internship materials and company data out of the repository. |

### Software architecture decisions

| Responsibility | Tool | Boundary and justification |
|---|---|---|
| 3D virtual plant | [Open Industry Project, Windows desktop](https://www.openindustryproject.org/) | Model the feeder, carriers, inspection station, photoeyes, stop, diverter and two exit sensors. Choose the maintained successor to the [archived Godot version](https://github.com/Open-Industry-Project/Open-Industry-Project-Godot). |
| Industrial controller | [CODESYS Development System V3.5](https://www.codesys.com/products/engineering/development-system/) and [Control Win SL](https://store.codesys.com/en/codesys-control-win-sl-1.html) | IEC 61131-3 Structured Text for the release interlock and state sequence. The IDE is free. The bundled Windows runtime permits two-hour demo sessions followed by manual restart. The vendor lists Npcap for Modbus TCP. Use a real running soft PLC for external I/O. |
| Live operator interface | [CODESYS integrated visualization](https://www.codesys.com/products/visualization/) | Build one engineering screen with current board ID, verdict ID, countdown, alarm reason, Start, Acknowledge and Reset. No separate web visualization license assumed. |
| Device interface | [Modbus TCP using the desktop simulator as client](https://www.openindustryproject.org/guides/plc-server/) | OIP writes sensor words to the PLC server and reads output words. Verify this before building detailed assets. |
| Benchmark and review | Python 3.12, pytest, SQLite or CSV, embedded JSON and SVG | A deterministic, accelerated model scores all policies. Use its offline HTML replay for reviewers without either industrial tool. Report this benchmark separately from the 3D run. |
| Video | Local screen capture and FFmpeg | Caption the views as recorded simulation, live PLC demo or offline benchmark. Include a clean start, fault and recovery. |

### Why this combination

The transferable industrial experience comes from programming a controller, mapping I/O, tracing a fault and commissioning it against a moving line. [CODESYS reports compatible devices from over 500 manufacturers](https://www.codesys.com/ecosystem/discover-codesys/codesys-inside/). OIP supplies the open, editable plant. Its adoption is not being equated with Siemens or other industrial vendors.

| Option | Cost or constraint | Decision |
|---|---|---|
| [OIP](https://github.com/Open-Industry-Project/Open-Industry-Project) with its internal PLC | MIT-licensed simulator with a subset of IEC languages. Desktop downloads can lag the repository. | Permanent no-cost fallback for the demo. Archive the scene and record the build used. Name the actual runtime on every clip. |
| [Factory I/O](https://factoryio.com/start-trial) | Full-featured trial lasts 30 days. | Useful short-term alternative if OIP cannot model the cell. Keep the public demonstration usable beyond the trial. |
| [Siemens Tecnomatix Plant Simulation Student](https://resources.sw.siemens.com/en-GB/download-tecnomatix-plant-simulation-student-software/) | Student eligibility, private learning use and 80-object limit. | Attractive for factory throughput studies if eligible. Avoid depending on student access after graduation. |
| [Siemens TIA Portal V21](https://cache.industry.siemens.com/dl/files/774/109989774/att_1350725/v1/Install_STEP7_WinCC_V21_enUS.pdf) | STEP 7 trial is time-limited to 21 days. External simulation connectivity needs separate verification. | Best considered for a later Siemens-specific port if a target role justifies it. |
| [Beckhoff TwinCAT 3 Usermode Runtime](https://www.beckhoff.com/en-en/products/automation/twincat/tcxxxx-twincat-3-base/tc1700.html) | TC1700 engineering runtime is free. Products it uses may require trial licenses. OIP ADS support varies by build. | Alternative for Beckhoff-focused roles. No need to learn two PLC environments in week one. |
| [NVIDIA Isaac Sim 6.0.1](https://docs.isaacsim.omniverse.nvidia.com/6.0.1/installation/requirements.html) | Minimum 32 GB RAM versus 16 GB on this laptop. | Skip for this project. The difficult part is matching inspection messages to carriers. |
| [Ignition Maker Edition](https://inductiveautomation.com/ignition/maker-edition) | Free for personal noncommercial use. | Optional SCADA exercise after the live cell works. Confirm usage terms before sharing any gateway assets. |

### First integration test

Time-box the initial check to 90 minutes of hands-on work after downloads. Use the Windows desktop application, not the browser editor, for native Modbus. The [connection reference](https://www.openindustryproject.org/guides/reference/) distinguishes build-dependent features. Verify that the installer actually offers the chosen mode. Record exact versions, the selected network adapter and the register bases.

1. Place one belt, one carrier and one photoeye. In Control Win SL create a Modbus TCP server device and a cyclic Structured Text task. Use a local-only connection. Verify which interface the server binds before running.
2. Trace the sensor bit in the IDE. A rising edge must stop the belt and latch a hold. Provide an explicit release request to clear the beam. Check ten passes, ten holds and ten releases without a duplicate. Save a trace and a short clip.
3. Interrupt communication while moving. Verify actual stop behavior in both programs. Distinguish PLC output state from what the simulator retains on disconnect. Require acknowledgment, reconciliation, reset and a separate start. If either side retains motion, record a failed test and address it before claiming link-loss handling.
4. Verify whether the selected build can deliver an independently read carrier ID. If unavailable, feed a documented synthetic ID sequence through a test fixture triggered by the sensor. Label this as scripted identity. Do not claim barcode recognition. Verify both exits independently.
5. If integration exceeds the time box, keep M1 moving. Use the built-in OIP PLC for the scene and test CODESYS logic offline if feasible. Document which link failed. A separate offline test cannot count as a live CODESYS connection.

Share original source, scene files, traces and recorded demonstrations under the applicable terms. Link to vendor installers separately. Keep proprietary runtimes, third-party licensed libraries and license credentials out of the repository.

## 05 · Plant and controller specification

### Python reference model and logical boundaries

```text
Frozen board schedule ──► Plant, sensors and inspection service
                              │ observations      ▲ commands
                              ▼                   │
                           I/O adapter ◄────► Controller
                              │                   │
                              └──────► Event log ◄┘
                                          │
Ground truth ──────────────────────► Offline scorer ──► Report
                                          │
Recorded events ───────────────────► Replay and operator screen
```

The plant owns actual board identity, location, true condition, fault schedule and actuator progress. The controller sees only reader values, inspection messages, feedback and operator commands. The evaluator joins the hidden truth after the decision. The interface must never send an inspection verdict directly to a simulated actuator.

### Mechanical model

| Field | Starting value | Meaning |
|---|---|---|
| Time step | 50 ms, integer ticks | All scheduled times are integer multiples of 50 ms. Wall time matters only in live mode. |
| Conveyor | Three independently indexed 400 mm zones | Each zone holds one board. Each transfer takes 1,000 ms. The first gate arrival is 3,000 ms after admission if unobstructed. |
| Buffer | Three transport positions and one gate pocket | Downstream moves first. Block admission when zone 1 is occupied. Keep the input queue in order. No passing or overlap. |
| Readers | One at admission and one at the gate | Each produces an ID and valid bit. The gate also has an independent occupied bit and a pocket sequence number. |
| Inspection | One asynchronous job per admission | The synthetic service sends an ID, verdict and message number. A later job may finish first. Delivery latency is independent of conveyor motion. |
| Actuator | One release or review stroke per pocket, 250 ms to exit feedback | Once started, the route is immutable. Missing feedback at 750 ms latches a fault. |
| Patience | 500 ms from first gate occupancy | A matching verdict on the deadline counts. A later one is logged and cannot reopen the decision. |
| Session | One to 1,000 boards, each with a unique positive serial within a run | Format 41 as 041 on the screen. Use the pair of run ID and board ID for all joins. No rework loops in release one. |

The numbers are design choices to expose races in a short demo. They are not factory measurements. Each tick completes prior strokes, advances eligible zones downstream first, admits at most one board, delivers due messages, samples inputs, applies one controller transition and records the resulting commands. Deliver equal-time messages in message-number order before evaluating a deadline. Log requested and actual entry separately. Blocked entries keep their assigned board identities and relative inspection delays.

### Competing policies

| Policy | Decision with readable gate ID | Purpose |
|---|---|---|
| A · Arrival order | Consume the oldest delivered verdict regardless of ID. If empty wait up to 500 ms, then review. | Deliberately weak teaching baseline. It models an order assumption, not a claim about commercial PLCs. |
| B · Match immediately | Use the matching verdict if already available. Otherwise review now. | Strong conservative comparison for estimating the cost and value of waiting. |
| C · Match and wait | Use an exact match or hold up to 500 ms. Review on timeout. | Candidate to evaluate. Do not assume it wins. |

All policies see the same observations and use the same actuators, unknown-ID rule, watchdog and reset sequence. A deliberately ignores the verdict's board ID for assignment. Apply common transport-level deduplication by message number. A distinct retransmission with a new message number is a separate stress test. The controller never sees a fault label, future event or true quality.

### Identity and recovery rules

- **R1 · Admission.** Track an ordered list of admitted IDs. A zero, unreadable or reused entry ID blocks admission and raises an identity fault. Require operator reconciliation. Never silently invent a passing ID.
- **R2 · Verdict.** For B and C, index by run and board. Ignore exact duplicates and log them. Two different verdicts for one ID before commitment make it disputed and force review. Unknown or expired IDs have no authority. A conflict discovered after release creates a traceability alert and preserves the original route.
- **R3 · Gate.** Only one command may be accepted per pocket sequence. Missing gate ID sends that physical pocket to review using the pocket token. A valid ID inconsistent with the expected head of the line blocks motion until reconciliation. A suspect pocket must be reviewed before subsequent releases.
- **R4 · Release.** Under C, the gate must be occupied, the ID readable and expected, the verdict unambiguous and matching, the link healthy, and the actuator ready. A FAIL or expired hold selects review. Never reuse an old release command on the next pocket.
- **R5 · Confirmation.** Issue a command once. Record a completed outcome only on exit feedback with the expected route and token. A wrong exit, missing feedback or communication loss stops further admissions and new strokes. An accepted stroke may finish. Preserve its status for reconciliation.
- **R6 · Recovery.** Acknowledge silences the alarm. Remove the fault, restore fresh communications and verify the pocket and last confirmed exit. Reset only after those checks. An unresolved pocket requires recorded manual removal to review in the simulator. Resume requires a separate Start. Never count a manual removal twice.

| State | Allowed action | Exit condition |
|---|---|---|
| READY | Inspect configuration, select scenario and policy | Start with healthy I/O |
| RUNNING | Admit, advance, accumulate observations | Gate occupied, operator pause, fault or input exhausted |
| WAITING | Hold the current pocket, allow upstream buffering | Matching result, dispute, invalid ID, timeout or fault |
| ROUTING | Wait for one confirmed stroke | Matching feedback or fault |
| PAUSED | Freeze simulation time, allow inspection and single stepping in local mode | Resume, one step or end run |
| FAULTED | Inhibit new commands, retain evidence and accept recovery inputs | Acknowledge, clear, reconcile and reset to READY |
| COMPLETE | Display final results and export | Create a separate run to change inputs |

The gate state runs alongside upstream transport. Pause freezes the offline clock only. During the industrial demo, stop the line explicitly and log wall-clock intervals. The educational control model has no machine safety certification.

## 06 · Interfaces and data contracts

### Processes and timing

**M1** uses direct calls between Python modules. Integer ticks, queue rules and fixed travel times in section 05 apply to this reference model. **M2** uses a running OIP scene and a cyclic CODESYS task. Each has its own clock. Measure actual timing. Start with a 20 ms PLC task and adjust after observing communication intervals. Never force a 3D replay to match the reference clock.

### Live Modbus TCP map

Use the [OIP PLC-server guide](https://www.openindustryproject.org/guides/plc-server/) and the [CODESYS Modbus TCP Server Device settings](https://content.helpme-codesys.com/en/CODESYS%20Modbus/_mod_edt_slave_device_tcp.html). Target loopback 127.0.0.1 port 502 if supported and unused. Verify the actual local binding, configured port and zero-based offsets. Leave internal PLC logic in charge of all actuator commands. Disable the competing built-in PLC while using external control.

| Signal | OIP tag | PLC server register relative to configured base | Test |
|---|---|---|---|
| Gate photoeye | %IX0.0 | Holding 0, bit 0 | Cover and clear the beam. Verify both transitions. |
| Entry photoeye | %IX0.1 | Holding 0, bit 1 | Each rising edge registers one carrier. |
| Pass exit | %IX0.2 | Holding 0, bit 2 | Only this feedback confirms a pass. |
| Review exit | %IX0.3 | Holding 0, bit 3 | Only this feedback confirms a review. |
| Conveyor run | %QX0.0 | Input 0, bit 0 | Confirm motion stops at the gate. |
| Review diverter | %QX0.1 | Input 0, bit 1 | Confirm selection before releasing the carrier. |
| Gate release | %QX0.2 | Input 0, bit 2 | One release per pocket. Verify the selected part's polarity and stroke. |

OIP writes holding registers across its entire mapped span, including gaps. Reserve those words exclusively for the scene. The PLC supplies output values through input registers. Record the actual server-device I/O mapping in the test report. Do not assume that PLC variable addresses and OIP tag labels have identical offsets.

**Inspection fixture.** Start with the two-board incident. A separate test program generates only timestamped inspection messages and any explicitly scripted reader values. Keep it isolated from the release function block. Use the gate sensor to time the nominal 300 ms delayed verdict after arrival in the live example. Log the actual interval. Preserve the original absolute times for M1. Make clear which signals come from a virtual sensor and which come from a fixture. Neither controller can read the quality answer key.

**Loss of communication.** Measure normal poll gaps before selecting the timeout. Use the server watchdog, check its status and test application-level inhibition. Never infer a healthy connection solely from a zero-valued photoeye. Verify the simulated motor separately when the PLC stops responding. A dropped link must invalidate pending actions. The operator must reconcile the pocket and authorize a fresh start. A local controller reset cannot prove that a disconnected simulated plant stopped.

### State and alarm dictionary

Use state codes 0 READY, 1 RUNNING, 2 WAITING, 3 ROUTING, 4 PAUSED, 5 FAULTED and 6 COMPLETE. Process fault conditions before operator requests. Use reason 0 for idle, 1 for a matched PASS, 2 for a matched FAIL, 3 for waiting, 4 for a baseline assignment and the codes below for anomalies. Preserve all events when multiple conditions occur. Display a blocking fault ahead of a warning.

| Reason | Trigger | Response and evidence |
|---|---|---|
| 10 · Missing result | Deadline elapsed, or policy B found no match | Review once. Record arrival tick, deadline and any eventual message. |
| 11 · Disputed | Contradictory verdicts before commitment | Review and retain both message numbers. |
| 12 · Unreadable | Gate ID invalid while occupied | Review by token. Mark serial attribution uncertain to the operator. |
| 13 · Stale | Unknown, repeated or expired message | Log the rejected event and original ID. Escalate a late contradiction for investigation. |
| 20 · Identity fault | Entry ID invalid or reused, or a valid gate ID is unexpected | Stop new admissions and routes. Reconcile inventory before reset. |
| 21 · Actuator fault | Missing, inconsistent or wrong-route exit feedback | Retain the last command and confirmed exit. Reconcile the pocket before reset. |
| 22 · Link fault | Watchdog expired | Invalidate epoch. Restore communications and reconcile before reset. |
| 23 · Capacity fault | Inspection message queue exceeds its configured capacity | Stop and preserve the complete input fixture. Correct the fixture or extend the interface before a fresh run. |

Result numbers must be unique within an epoch except for transport retries. The adapter attaches the source epoch to every result on receipt and flushes queued messages when changing runs. Test stale input at the adapter boundary as well as inside the controller. The first release assumes no valid-ID reuse within one run and one outstanding gate action.

### Operator interface

Use the integrated CODESYS engineering visualization for live commands. Show PLC status, gate occupied, observed ID and source, selected result, wait time, route request, both exit counters and alarm text. Disable invalid transitions. Show a clear banner when test fixtures supply identity. Use a separate read-only HTML viewer for completed benchmark runs. A FastAPI service can wait until a remote viewer is justified.

### Storage and replay

| Record | Required fields |
|---|---|
| runs | UUID, scenario version and digest, code revision, policy, timeout, seed, mode, start UTC, tick duration, status |
| events | Run, sequence, simulated tick, source, event type, observed ID, pocket token, message ID, payload, optional wall time |
| decisions | Run, pocket, decision tick, observed ID, evidence event number, reason, route, wait ticks, confirmation tick |
| truth | Separate scoring file containing physical serial, true quality, intended injection and actual affected event. Keep outside control logic. |
| outcomes | Scorer join of physical board to confirmed route, attribution mismatch, wait, completion time and unresolved reason |

Use unique keys for run plus event sequence, run plus pocket decision and run plus actual outcome. Retain the scenario and manifest beside each export. Mark an unfinished session interrupted after a crash. Never infer exits from commands alone.

**Two meanings of replay.** Playback seeks recorded events without rerunning the controller. A policy comparison launches a new run from identical offered arrivals, quality and relative result delays. Backpressure may change actual admission times. Compare by persistent serial and report such differences. Never splice a changed choice onto the original future animation.

### Screen design

- **Header** — running, paused, replay or faulted label, simulated clock, scenario, controller and I/O mode.
- **Main view** — inspection head, three numbered zones, reader, gate, pass lane and review tray. Use original board geometry with a serial, copper contacts, an IC and connector. Keep a fixed oblique camera and clear line markings.
- **Evidence panel** — gate ID, received result ID, selected message, remaining wait and plain-language reason. Highlight a mismatch in amber. Reveal a confirmed escape in red with a warning icon after scoring.
- **Timeline** — admission, result, gate arrival, decision and exit on aligned tracks. Keyboard stepping, seek to incident, replay at 0.25× or 1× and jump to the consumed event.
- **Results** — comparison table, counts behind rates, paired throughput chart and trace export. Fall back to the SVG schematic if WebGL fails.

## 07 · Experiments and scoring

### Workload design

Save generated fixtures before testing. Every policy gets an identical fixture for a given load, family and seed. Give each board a planned admission tick, stable serial, hidden quality and a list of messages with delivery offsets from actual admission. Use a seeded generator. Save the inputs, generator revision and checksums.

| Family | Intervention | Expected stress |
|---|---|---|
| F0 · Normal | All results after 250–750 ms in 50 ms increments | Establish normal throughput and correct assignments. |
| F1 · Reordered | Ten non-overlapping adjacent pairs. Delay each first result to 3,100–3,450 ms. Neighbor gets normal timing. | Arrival order can differ from board order. |
| F2 · Late | Ten separate boards delayed to 3,550–4,200 ms | Exercise expiration, late messages and the cost of waiting. |
| F3 · Missing | Drop the only verdict for ten boards | Measure review workload and queue corruption under A. |
| F4 · Duplicate | Send ten extra copies with fresh message numbers 100 ms after originals | Test per-board idempotence beyond transport deduplication. |

Each workload has 100 boards and exactly ten defects. For F1 choose ten disjoint pairs first, place one defect per pair, five first and five second. Fill remaining places with good boards. For F2–F4 randomly choose five defective and five good targets from shuffled populations. For F0 shuffle without interventions. These elevated rates are deliberate stress cases. Never present them as factory prevalence.

**Development** — seeds 1–3 and hand-written fixtures. Choose the 500 ms policy before opening the reserved workloads.

**Evaluation** — seeds 101–110, spacings of 1,000 and 1,500 ms, five families and 100 boards per fixture. That gives 100 distinct workloads and 10,000 board instances, replayed through three policies for 30,000 simulated board executions. If results drive changes, preserve the first report and generate a fresh reserved set.

Drain the line until every board is confirmed and outstanding messages are logged or until 30 simulated seconds after the final offered arrival. Report incomplete runs. Keep jams, operator pauses, communication loss and corrupted truth outside this timing benchmark. Count actual delayed-at-gate cases because upstream blocking may mask a scheduled delay.

### Measures

| Measure | Calculation | Interpretation |
|---|---|---|
| Escaped defect rate | Defective boards confirmed on pass / defective boards admitted | Primary quality metric. Include counts. |
| Unnecessary review rate | Good boards confirmed in review / good boards admitted | Avoidable operator workload. |
| Wrong attribution rate | Decisions consuming another board's message / decisions consuming a message | Captures assignment errors even when verdicts agree. |
| Useful throughput | 60,000 × good boards confirmed on pass / elapsed simulated ms from first admission to final exit | Penalizes both lost good boards and delays. List incomplete runs separately. |
| Gate wait | Decision tick minus first occupied tick, converted to ms | Report median, nearest-rank p95 and maximum by family. Exclude actuator stroke time. |
| Completeness | Offered, admitted, pass, review, waiting and unresolved counts | At normal completion offered equals admitted and confirmed pass plus review. |
| TCP timing | Measured poll gap, PLC cycle time, sensor-to-command delay, disconnect detection and observed motion | Separate from the offline benchmark. Capture both clocks where possible. |

Show raw values by family, load and policy, then aggregate counts with denominators. Compute paired C minus B differences for useful throughput and unnecessary reviews on each identical workload. Report the median paired difference and range. Show C versus A for the constructed incident. Use N/A for a zero denominator. Include a workload where waiting has no benefit. Never select the best seed as the résumé result.

### Release criteria

1. All three policies must route the clean fixture correctly. A must reproduce the intentionally wrong decision in the two-board example.
2. Under valid identity and truthful inspection assumptions, C should show zero wrong attributions, zero escaped defects and no silent losses on the defined F0–F4 set. Investigate any exception before making this claim. A higher throughput is not required.
3. Demonstrate at least one late good board saved relative to B on the hand-built test. Quantify any wait penalty.
4. Compare C on two incidents in Python and on the live line. Match decisions and confirmed routes for equivalent observations. Explain differences in timing. No claim of identical physical behavior.
5. Record actual, expected, evidence path, build revision and status for each applicable acceptance case. Never mark an unrun test as passed.

**Counterexample.** Send a false PASS carrying the correct ID of a defective board, with no contradictory evidence. Expect C to accept it. The project protects the association between a board and its inspection record. It cannot verify inspection accuracy, catch every duplicated identity or validate a physical sensor. Show this limitation in the report.

### Robustness check after the first release

Repeat B and C with 0, 250, 500 and 1,000 ms wait limits, treating B as the zero-wait case. Add a faster arrival stream or slower gate so waiting creates genuine contention. Report the trade-off between useful throughput and unnecessary reviews. Do not claim an optimal timeout for hardware. Explain which operating assumption changes the recommendation.

## 08 · Acceptance test register

Use the accompanying [acceptance CSV](ACCEPTANCE_TESTS.csv) as a working test log. M1 covers the first demonstrable build. M2 covers industrial communication and the complete release. M3 applies only if the extended PLC comparison is built. All tests begin unrun. A deliberate failure under policy A is the correct result for T02.

| ID | Stage | Setup and action | Expected observation |
|---|---|---|---|
| T01 | M1 | Feed ten boards with alternating known PASS and FAIL results in order. | All policies pass five and review five. No wrong assignments. |
| T02 | M1 | Play the 041/042 incident under A. | 041 consumes the PASS for 042. 042 is reviewed. Exactly one defect escapes. |
| T03 | M1 | Play the same pair under C. | 041 waits 300 ms and goes to review. 042 passes. Neither message is misassigned. |
| T04 | M1 | Change 041 to good with a matching late PASS at 3.30 s. | B reviews 041. C releases it after 300 ms. |
| T05 | M1 | Deliver matching PASS at 3.45, 3.50 and 3.55 s in isolated runs. | C passes the first two. The third times out and goes to review. |
| T06 | M1 | Drop one good board's verdict. Follow with three normal boards. | C reviews the missing result and correctly routes the following three. |
| T07 | M1 | Repeat one message number. Then resend the same content with a fresh number. | C logs both duplicates and commits a single stroke. |
| T08 | M1 | Supply contradictory results for one board before the gate. | C records a dispute and reviews the board regardless of order. |
| T09 | M1 | Deliver a contradictory result after a confirmed pass. | The completed route remains unchanged. A traceability alert identifies the affected board. |
| T10 | M1 | Inject an unrecognized result ID and reuse an old run's message. | Neither authorizes a release under C. Both anomalies remain in the trace. |
| T11 | M1 | Remove a gate ID while the pocket is occupied. | One review by pocket token. No new board inherits the unreadable board's PASS. |
| T12 | M1 | Reuse an entry serial. Then simulate an unexpected valid gate serial separately. | Admission or routing stops at the discrepancy. Recovery requires reconciliation. |
| T13 | M1 | Block a stroke and withhold exit feedback for 750 ms. | Latched fault. No second stroke or false completed count. |
| T14 | M1 | Acknowledge while blocked. Try reset. Then resolve, reconcile, reset and Start. | Invalid reset refused. Reset alone leaves the line ready and stationary. |
| T15 | M1 | Offer boards every 500 ms for a short burst and then drain. | Positions remain exclusive. No overtakes or lost boards. Actual admission times show blocking. |
| T16 | M1 | Replay twice with the same configuration. | Identical ordered simulation events after stripping wall times and run IDs. |
| T17 | M1 | Hide truth fields and change only the evaluator's labels on a fixed observation log. | Controller decisions remain identical. Scoring changes. |
| T18 | M1 | Supply a false PASS with the correct ID on a defective board. | The scorer identifies an escape and exposes the stated limitation. |
| T19 | M1 | Pause at the incident and step once. Seek back and resume replay. | One step advances 50 ms. Counts and selected evidence match the event log. |
| T20 | M1 | Score an all-good run and an interrupted run. | Defect rate displays N/A for no defects. Interrupted run is flagged with unresolved IDs. |
| T21 | M1 | Run the reserved manifest across A, B and C. | 100 paired workload sets. Reconcile all 300 runs and publish counts including exceptions. |
| T22 | M2 | Run ten sensor-triggered holds and releases using OIP and the CODESYS server. | Ten correct cycles. Save the versioned map, trace and motion clip. |
| T23 | M2 | Hold the same presence signal high and repeat the release request. | No second stroke until a new pocket is detected. |
| T24 | M2 | Disconnect OIP polling during an active cycle. Separately stop the controller. | Measure both directions. Verify the PLC inhibits motion and observe the simulated belt stopping. Record either failure. |
| T25 | M2 | Restore communications with an occupied pocket. | No automatic restart. Reconcile, acknowledge, reset and give a separate Start. |
| T26 | M2 | Route a known pass and a known fail through separate exits. | Exit sensors independently confirm both destinations. No credit for a command by itself. |
| T27 | M2 | Run both incidents under C with the live controller and compare against Python. | Reconcile routes, timing differences and signal sources. Describe synthetic IDs explicitly. |
| T28 | M2 | Use the integrated visualization to acknowledge an unresolved fault and request reset. | Clear evidence of rejected reset. Start remains inhibited. |
| T29 | M2 | Open exported replay without vendor software. Check keyboard controls at 1280 × 720. | Step, pause, select and replay work. The mode label distinguishes offline evidence from live control. |
| T30 | M2 | Set up from a clean checkout and reproduce the published demo. | Setup instructions, licenses, trace, report and linked video match the release. |
| T31 | M3 | Replay release-permission vectors in the Structured Text simulator. | Compare every output tick with the reference, including disagreement and stale input. Save the trace. |
| T32 | M3 | Test timer boundaries, recovery and loss of readiness in the PLC simulator. | No stale pass command. Show the exact tested scope, clock and simulator version. |

## 09 · Build schedule and scope cuts

**Working assumption** — four focused hours per day around job applications. The times below are planning estimates for a small solo build with coding assistance. Treat each exit check as the decision to move on. Continue applying in parallel.

| Block | Hours | Work in order | Exit evidence |
|---|---|---|---|
| 1 · Reproduce | 2–3 | Create repository, environment and one-command test entry. Write the two fixtures by hand. Implement the baseline before the fix. | A failing board visibly consumes the wrong result in a saved trace. |
| 2 · Control | 4–5 | Model zones, readers, independent gate feedback, B and C, invalid IDs and recovery. Add the first edge tests. | Both example traces reconcile with the hand calculations. |
| 3 · Evaluate | 3–5 | Separate scoring from control, generate stress cases, run development tests and freeze the settings. Run the reserved suite and check exceptions. | Per-board CSV, paired report, one limitation and one investigated failure. |
| 4 · Demonstrate | 3–5 | Build a read-only HTML and SVG replay from exported JSON with a fixed camera and timeline. Test keyboard controls. | Someone can explain why 041 was released without reading the code. |
| 5 · Package | 2–3 | Finish T01–T21. Write the setup guide, record the short video, link evidence and rehearse the explanation. | **M1, 14–21 hours total.** Ready for an honest simulation and testing résumé entry once verified. |
| 6 · Integrate | 6–10 | Prove the single-belt link first, then add the sensors, two exits, CODESYS Structured Text interlock and inspection fixture. | Real I/O trace and observed routing. |
| 7 · Present | 5–8 | Finish the CODESYS operator screen, recovery tests and recorded demo. Complete T22–T30. | **M2, another 11–18 hours.** Claim only the industrial functions actually observed. |
| 8 · Extend | 4–8 | Compare the same CODESYS block with recorded Python vectors and investigate disagreements. | **M3, optional.** Versioned trace and comparison report. |

M1 is roughly four to six sessions at the assumed pace. M2 brings the total to 25–39 hours. Reserve another session for unexpected integration problems if needed. The fastest useful checkpoint after blocks 1 and 2 is a two-board technical walkthrough. Avoid calling it a finished factory system.

### If time becomes tight

1. Keep the failure reproduction, three policies, evidence trail, limits and controlled comparison. Drop decorative 3D work first.
2. If UI development stalls, generate a self-contained replay of two saved runs with play, pause and step. The initial article and clip can use that file.
3. If communications work stalls, release M1 under its accurate title. Do not infer Modbus performance from the in-memory results. Give the protocol issue a short reproducible test of its own.
4. If all workloads perform equally, check that the intended delayed verdict actually reached the gate late. Preserve the original run. Report a null result if the logic is correct.
5. If you only have time for one extension after M1, prioritize the protocol and recovery tests for automation applications. For electronics test roles prioritize the board-level failure report.

### Suggested repository after implementation

```text
README.md                  One incident, one chart, quick start and limits
src/cell/plant.py          Zones, readers, inspection service and actuators
src/cell/control.py        Pure scan function and policies A, B, C
scene/                     Open Industry Project scene, version and I/O map
src/cell/scenarios.py      Frozen fixture generation and fault injection
src/cell/score.py          Independent truth join and performance measures
src/cell/replay.py         Offline incident exporter
web/                       SVG replay and license files
fixtures/                  Hand examples, manifests and parameter sets
tests/                     Unit, integration and replay regression tests
evidence/                  Representative trace, results and short video
docs/                      I/O map, control narrative, test log and limitations
plc/                       CODESYS project, original ST and test vectors
```

**Proposed commands for the future README.** These are interface requirements for the implementation. They do not run yet.

```text
python -m pytest -q
python -m cell demo --scenario swapped-pair --policy match-wait
python -m cell evaluate --manifest fixtures/reserved.json --out evidence
python -m cell compare --board 41 --out evidence/incident.html
python -m cell compare-trace --input evidence/plc.csv
```

Provide a Windows launcher for the local demo after setup. A reviewer should be able to open the exported incident without Python, a server, internet access or a login. Embed the replay's small JSON directly, label it recorded simulation and avoid browser file-loading restrictions. Exclude local environments, package caches, logs with machine paths and private job records from Git.

## 10 · Extensions worth the extra time

### First choice for automation roles

Use the CODESYS release-permission function block already exercised in M2. Provide recorded input vectors from the reference as an independent regression suite. In the fallback path, identify the actual PLC simulator used and label offline evidence separately.

Inputs include occupied, read valid, expected ID, actual ID, result valid, result ID, verdict, timeout, dispute, actuator ready and link healthy. Outputs are hold, release, review and fault. The Python correlator supplies the matching candidate. The PLC block independently checks whether release is permitted. Export identical scan vectors for both implementations and compare every output. Test with the simulator's watch view or an instrumented test program. A compile alone proves syntax only. An offline vector comparison does not establish live PLC communication.

### Best physical extension

Use a spare webcam and two printed ID tags attached to existing boards or cardboard carriers. Read the tags with a camera at a marked gate. Record ordering, missed reads, false reads and timestamp delay over repeated passes under two lighting conditions. Feed observed IDs into the same controller. Report exactly what was physical, including manual carrier movement. Keep the conveyor model labeled simulated. If no camera or tags are available, skip this phase.

A later motorized test rig could compare measured travel time and sensor timing with the model. Only describe a synchronized physical twin after identifying the actual asset, recording real state updates, calibrating model parameters and testing on fresh runs. Do not connect prototype control outputs to production machinery.

### Longer-term technical contribution

Compare the existing second reader with a single-reader tracking approach. Introduce a deliberately removed board between stations. Identify when an extra reader catches a mismatch and when both approaches remain uncertain. This gives a hardware cost versus traceability question. A measured experiment like this is more useful here than training an anomaly detector on synthetic labels generated by the same rules.

## 11 · Portfolio and ownership

### Release contents

- A repository landing page with the wrong-board incident, a replay link, one comparison chart and a short setup path. Tag a reproducible revision when ready.
- A one-page engineering note covering what went wrong, evidence at the decision, fix, alternative, measured cost and one known failure.
- The acceptance register with real outcomes, input manifests, representative raw traces, test commands and software versions. Keep in-memory, TCP, PLC and physical results separate.
- A 60–75 second captioned video. Show a side-by-side result early. Preserve the source run so every on-screen number can be checked.
- A browser-openable offline replay. Any public deployment should expose recorded evidence only. Keep the operator API local.

### Video storyboard

| Time | Visual | What to explain |
|---|---|---|
| 0–7 s | 041 goes to pass. Freeze on 042's inspection record. | A failed board just passed using another board's result. |
| 7–18 s | Rewind to the two admissions and reversed message arrival. | A queue assumes results come back in order. |
| 18–33 s | Same board reaches the identity-aware gate. Step through the hold and FAIL. | Match the observed serial and wait only to a defined deadline. |
| 33–46 s | Late good board under B and C. | Review immediately or wait briefly. Show the operational cost. |
| 46–60 s | Real chart with sample size, test mode and one adverse case. | Explain the measured trade-off without promising factory performance. |
| 60–70 s | Known limitation, replay and repository. | A valid-looking but incorrect inspection is still a problem. |

### Personal engineering decisions

Before coding, sketch the two-board timeline and predict each policy's output. Write down why the hold begins at the gate and what should happen on the deadline. During development preserve one genuinely surprising trace, how you diagnosed it and a regression test. Record a short voice explanation in your own words. These artifacts make the project yours and help you answer follow-up questions without memorizing a script.

**Three interview checks**

1. Why does matching alone not settle the design? Immediate review protects identity but can waste good boards.
2. How do you know the controller is not reading the answer key? Show the observation type, no-truth test and independent scorer.
3. What fails in a real line? Discuss identity reuse, wrong inspection verdicts, scan jitter, feedback uncertainty and what measurements would be needed.

### Résumé wording after verification

**After M1** — Built a Python simulation of a PCB inspection line and compared three routing policies under delayed, missing and duplicated test results. Replayed individual board histories to investigate incorrect releases and unnecessary reviews.

**Measured bullet template** — Across [verified workload count] simulated workloads, [policy] changed unnecessary reviews from [B count / good boards] to [C count / good boards], with [measured change] in good boards per minute. State the escape count and denominator separately.

**After M2** — Integrated the simulated plant and controller over Modbus TCP and verified stale-command rejection, communication-loss handling and restart behavior with [verified count] tests.

**After M3** — Tested a Structured Text release interlock in CODESYS against [verified count] recorded input sequences and compared its outputs with a Python reference.

Use only the lines supported by the completed release. For a one-page résumé, keep two bullets and one link. Leave projected numbers and unfinished tools out. No application, publication or résumé change is part of this planning document.
