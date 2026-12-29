# What would make PCB Trace a stronger digital twin?

The strongest next demonstration is to move two labeled carriers out of order, then show the measured identity, PLC decision and final bin on the same timeline. The current project demonstrates each part in simulation. The next step is to connect them to the same moving object.

## New evidence in R1.8.1

The [motion reconstruction](../station/motion.py) replays the previous command word through OIP up to the next archived physics step. Recorded sensor and collection values are checked after each replay. The [geometry audit](../station/geometry.py) uses carrier centers, box dimensions and sensor locations from the scene to predict the four beam states. It matches 332 of 332 values over 83 samples, including repeated polls. There are 117 carrier observations. These checks use the same simulator and archive. They establish internal consistency only.

Download [Carrier Replay](../Carrier%20Replay.html) and open it locally. The chart uses a different scale along each axis. C1 through C4 are simulator bodies. The packed keys in the OIP motion array were observed on this installed build. Recheck the format when changing versions. A body key identifies a simulated object, and the Data Matrix reading identifies a separate tray image. Their association is still a test fixture.

| Recorded production samples retained | Exit edges seen | End-of-run PLC count |
|---|---:|---:|
| All 59 | 4 | 4 |
| Even indices | 1 | 4 |
| Odd indices | 3 | 4 |

The high samples have zero-based indices 16, 25, 45 and 53. Only 16 is even. A dashboard counting these pulses directly could lose events. The stored PLC totals remain available even after a short pulse disappears. This is an offline sampling experiment. The same commands and trajectory apply in all three views.

From a Python 3.12 environment with [the trace dependencies](../requirements-trace.txt), use the following commands.

~~~powershell
python -m station.geometry
python -m pytest -q
~~~

On Windows with OIP headless installed, run `python -m station.motion` to reconstruct the CSV in `.cache`. Compare against [the recorded positions](../evidence/trace/motion.csv) before replacing any evidence. The hosted workflow verifies the archived data. It does not run the proprietary PLC IDE.

## Recommended build order

The effort estimates assume the current Windows stack and access to a webcam. Each stage can stand alone in an interview.

### 1. Bind identity to the moving carrier · 1–2 days

Replace the tray iterator in [the bench](../station/bench.py) with a manifest keyed by a body ID at spawn. At the scanner, locate the single body intersecting the gate and request its label image. Preserve the expected pocket, the body, the decoded label, and the fixture verdict as separate fields. Keep ground truth outside the release logic. Test a normal batch, a swapped pair, a duplicate serial, a masked label, a reinserted carrier and two bodies in the scan zone. Require a unique confirmed exit or an explicit unresolved disposition per admitted body. Reject ambiguous reader events.

Record a split-screen demonstration using the 3D scene, label crop, selected decision, and exit counter. Keep one failure case where the wrong association would have released a board. The OPC Foundation's [Machine Vision model](https://reference.opcfoundation.org/specs/OPC-40100-1/full) is a useful reference for job, recipe and result identifiers. Map the fields explicitly before claiming interoperability.

### 2. Measure the physical gap · half a day for a webcam pilot

Use [the printable cards](labels.html) and [the opt-in reader](../station/camera.py). Current camera mode is a local preview. Extend it to capture timestamps and anonymous results with operator consent. Use two cards, three lighting conditions, two viewing angles and ten presentations per combination. That gives 120 trials. Set aside one lighting condition before tuning. Score incorrect IDs, no-reads and time to a stable three-frame read on the held-out condition. Report denominators and the 95th percentile. Keep image acquisition time separate from the existing in-memory decoding measurement.

For a fuller physical twin, measure a small belt or sliding carrier between two marked points with a camera. Calibrate travel time using one set of runs and report the absolute timing error on separate runs at a second speed. A camera-only test validates the reader. It cannot validate the dynamics of a conveyor. [NIST's manufacturing digital twin program](https://www.nist.gov/programs-projects/digital-twins-advanced-manufacturing) emphasizes model validation and quantified uncertainty.

### 3. Find the operating limit · about one day

Vary speed, spacing, verdict delay and observer cadence over fixed, recorded scenarios. Preserve the controller's current interlocks. Test with both ordinary and deliberately delayed messages. Show where throughput improves, where good boards get unnecessary review and where the line stops. Choose an operating point on development runs and retest on untouched cases. Publish raw events, medians and worst cases. Do not infer a universal safe speed from a simulated sweep.

### 4. Replace fixture verdicts with measured defects · 2–4 days for a baseline

Start with aligned image differencing and connected components on [DeepPCB](https://github.com/tangsanli5201/DeepPCB). The dataset has 1,500 image pairs, six defect classes and some artificial defects. Respect the dataset terms and keep images out of this repo unless redistribution is authorized. Keep related boards together across splits. Report detection precision and recall by defect, false accepts and inference latency. Evaluate good-board rejection only with a defensible independent good-board set. Keep an uncertain result on review. Separate defect decisions from identity errors in the evidence.

These skills overlap with the inspection equipment, computer vision, PLC and database responsibilities described on [ViTrox's engineering careers page](https://jobs.vitrox.com/career-explore/index.php?cat=rd&job=37). For immediate applications, show the swap stop and sampling experiment first. Add camera and physical validation figures only after measuring them.

