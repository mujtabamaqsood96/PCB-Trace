# PCB inspection operator screen

The integrated CODESYS Visualization is called **Cell_HMI**. The projects were built in CODESYS V3.5 SP22 Patch 6 x64. The display runs inside the engineering IDE. WebVisu and TargetVisu are omitted. The earlier [controller](../plc/PCB-Inspector.project) and [live Modbus results](../evidence/live/README.md) are preserved separately.

[Watch the simulated recovery batch](../evidence/hmi/recovery-batch.mp4) · [Completed batch](../evidence/hmi/batch.png) · [Rejected reset](../evidence/hmi/reset-denied.png)

![Cell HMI showing a rejected reset for an occupied gate](../evidence/hmi/reset-denied.png)

## Integrated R1.4 project

The [current project](../plc/hmi/PCB-HMI-Integrated.project) runs FB_ReleasePermission and uses signature 21572. See the [live checkout and PLC report](ADVANCED.md) for the startup procedure, replay vectors and timer measurements.

## R1.3 live commissioning

Open [PCB-HMI-Commissioning.project](../plc/hmi/PCB-HMI-Commissioning.project) for the tested Control Win and OIP integration. It adds counters for blocked duplicates and sorter starts to the external visualization. The [R1.3 report](FAULT_TESTS.md) covers the direct desktop batch, both link-loss tests and occupied recovery. The video above uses the separate training fixture.

## Open the demonstration

1. Open [PCB-HMI-Training.project](../plc/hmi/PCB-HMI-Training.project) in CODESYS. Use the installed project environment without updating libraries. Double-click **Cell_HMI** in the application tree.
2. Check **Online → Simulation** and the red SIMULATION indicator. This project has no Ethernet or Modbus device. It generates local software signals. No Control Win service, OIP or real equipment is needed.
3. Press **Alt+F8**. Confirm creation of **Sim.Device.Application** only if prompted. Press **F5** to run the simulated controller. Close the bottom Watch and Breakpoints panes or reduce visualization zoom if the lower row is hidden.
4. Use the green **Start** on the screen. A four-carrier batch takes about 16 seconds in the training fixture. Both complete batches in the test recorded three pass exits and one review exit.
5. To finish, use **Shift+F8** to stop the simulator and **Ctrl+F8** to log out. Offline edit mode shows placeholders like %s and %d. The display resolves them when the application is online.

## Repeat the fault test

| Action | What to check |
|---|---|
| Start another batch, then press Block sorter before the first carrier reaches the gate | [Fault 21](../evidence/hmi/fault.png) appears with two pending and zero confirmed exits. Motion stops. |
| Acknowledge and press Reset while blocked | [Reset denied](../evidence/hmi/reset-denied.png) appears in event history. The denial counter increments. |
| Attempt Start | [Batch 2 remains faulted](../evidence/hmi/restart-inhibited.png). There are no new admissions. |
| Remove training carriers | The training fixture clears the jam and both simulated carriers. [Confirm empty becomes available](../evidence/hmi/cleared.png). |
| Account for both carriers, Confirm empty, then Reset | [Ready](../evidence/hmi/ready.png) shows two manual removals. Feed, infeed and sorter are off. |
| Issue a separate Start | [Batch 3](../evidence/hmi/restarted.png) finishes with zero pending. |

The last gate token, matched ID, wait and verdict remain visible for diagnosis. Gate 0 means the gate beam is clear. Matched ID 000 means no result has been selected. Last result is the latest incoming message and may refer to another board. Last removal refers to the previous reconciliation. The three most recent events are held in memory. Batch time counts active seconds. Ready input reports a permissive, not independent proof that communication is fresh.

## External project and limitations

[PCB-HMI-External.project](../plc/hmi/PCB-HMI-External.project) retains the [Modbus register map](COMMISSIONING.md) and omits all training input controls. The engineering HMI writes internal command requests. The controller evaluates interlocks and determines outputs. Sensor IDs and inspection messages still come from a four-carrier fixture. Confirm empty is an operator assertion. Check between beams and account for all outstanding carriers before using it. A blocked reset deliberately reaches the PLC so the operator can see its rejection.

The commissioning variant was downloaded to the local Control Win runtime. Check the running signature before selecting a test tool after a restart. The original live routing clips predate the HMI. The training model uses timers and excludes OIP physics. These projects are virtual demonstrations without a safety rating.

### Ready loss and occupied recovery in IDE simulation

The [external-program test](../tools/verify_hmi.py) enables IDE simulation and verifies the mode before login. It drives the mapped inputs and operator request bits through the CODESYS scripting API. During the first review decision it cleared ReadyBeam, then restored it while GateEye remained true. [The log](../evidence/hmi/external-simulation.log) shows alarm 22 latched, outputs off, Start locked, one decision, and reset denied. After simulated removal, a separate Start advanced the batch number. The Stop request triggered alarm 24 and stopped both conveyors. The test did not disconnect a live network connection. The [R1.3 commissioning run](FAULT_TESTS.md) subsequently interrupted the Modbus connection with an OIP carrier at the gate.

## Rebuild and evidence

[Training build](../plc/hmi/Training.log) · [External build](../plc/hmi/External.log) · [Training ST](../plc/hmi/Training.st) · [External ST](../plc/hmi/External.st)

From a working copy, run `python tools/generate_hmi.py` to produce the two controller variants from the verified PLC text. Move any prior HMI project binaries aside in that copy. Run [build_hmi.py](../tools/build_hmi.py) with the installed CODESYS ScriptEngine, using the project files on disk with no unsaved edits. The builder creates both projects and refuses to overwrite an existing HMI project. See the [CODESYS visualization scripting reference](https://content.helpme-codesys.com/en/ScriptingEngine/ScriptVisualizationObject.html) for the native object and input action APIs.

