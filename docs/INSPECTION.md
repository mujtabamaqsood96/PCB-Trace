# Pixel inspection in R1.9

Every board, defect and camera effect here is simulated. The figures describe this simulator. They do not estimate performance on real boards.

## From board to message code

1. [board.js](../static/cell/board.js) draws a seeded board with 16 components, a Data Matrix label and normal part variation, then applies the camera: misalignment, exposure, uneven light, glare, blur and noise. Python runs this file in an embedded V8 engine and the browser demo runs it directly, so training and demo images have one source.
2. [pipeline.py](../station/inspection/pipeline.py) finds three copper fiducials, solves the board position and cuts a 48 × 48 crop around each component.
3. A 49,285-parameter CNN sees each crop next to the same crop from a golden board. It returns probabilities for OK, missing, shifted, reversed and solder bridge.
4. The highest defect probability among the 16 sites sets the message code.

| Result | Message to the PLC | Effect in the unchanged PLC logic |
|---|---|---|
| Below the pass threshold | Code 1 | Pass, if the label also matches |
| At or above the fail threshold | Code 2 | Review, reason 2 |
| Between the two | Code 3 | Review, reason 11 |
| Fiducials not found, so no usable image | No message | The 500 ms timeout sends the board to review, reason 10 |

Code 3 meant "disputed" before R1.9. It now also covers "uncertain". The PLC treats both the same way and its program text did not change. The HMI still shows the word DISPUTE for code 3.

## What counts as a defect

| Type | Rule |
|---|---|
| Missing | The part is absent. Pads and solder remain. |
| Shifted | An added offset of 3 to 8 px, or rotation of 0.13 to 0.4 rad. Good parts vary by up to 2 px per axis and 0.045 rad. |
| Reversed | Turned 180°. ICs, diodes, LED and electrolytic capacitors only. |
| Bridge | Solder joining two neighbouring IC pins, 2 to 7 px long. |

Good boards may carry an alternate vendor's markings on 15% of parts, plus dust, tone and solder variation.

## Data split

Splits use separate ranges of board seeds, so no board appears twice.

| Set | Boards | Use |
|---|---:|---|
| Train | 5,000, several defects each | Fit the CNN |
| Validation | 2,000 good, 1,000 defective | Choose thresholds for both methods |
| Test | 800 good, 800 with exactly one defect | Scored once |
| Hard lighting | 400 good, 400 with exactly one defect | Scored once. Exposure, gradient, glare, blur and noise ranges sit outside training |

## Baseline

The baseline uses the same registration and crops. It normalises each crop's brightness and contrast, then takes the largest 3 × 3-averaged difference from the golden crop at the best local shift within two cells. 27 variants were compared on validation boards and the best was kept. Both methods were tuned to the same validation budgets: 4 of 2,000 good boards rejected and 16 more sent to review.

## Results

See [results.md](../evidence/inspection/results.md) for the full tables, [boards.csv](../evidence/inspection/boards.csv) for every board and [summary.json](../evidence/inspection/summary.json) for the counts.

- On the test set the CNN passed 8 of 800 defective boards and rejected 4 of 800 good ones. Differencing passed 373 of 800 and rejected 2 of 800. Rejection rates matched on validation and drifted slightly on test.
- Seven of the CNN's eight misses were solder bridges.
- Under hard lighting the CNN passed 11 of 400 defective boards but rejected 109 of 400 good ones, and 63 of 800 images were unusable. The model is not robust to lighting it has not seen. Labels were unreadable on 429 of those 800 images, and none was misread.

The renderer was made harder once before the test set was opened, because the first version was too easy to separate the methods. The settings and model hashes were then written to [frozen.json](../evidence/inspection/frozen.json) before scoring. The matching git commit was made just after scoring, so the order rests on that file and not on the commit history.

## Tie the image to the carrier

[binding.py](../station/inspection/binding.py) keeps a manifest from OIP body ID to image file. An entry is made when a body first appears. When the PLC asks for a board, the station lists the bodies inside a 0.82 m camera view over the gate.

- Exactly one body: its image supplies both the label and the verdict.
- No body or more than one: nothing is sent, and the 500 ms timeout sends the board to review.

The station never sees a board's true serial or defects. Those sit in `truth.json`, which only the scorer opens.

The message has three relevant fields. `MsgRead` is the ID decoded from the image. `MsgCode` is the verdict from the same image. `MsgResult` names the request being answered, so it equals the ID the PLC expects. The PLC still compares `MsgRead` with its own expected ID, which is what stops a swapped board. In this mode `MsgResult` is not a second identity reading.

## Connected runs

`station.bench --inspect` ran eight cases against the unchanged PLC program in CODESYS IDE simulation, with OIP headless supplying motion. This is simulation throughout. No PLC hardware or camera was used.

| Case | Outcome |
|---|---|
| Normal batch | 4 passed |
| Swapped pair | Stopped at the first board, alarm 20 |
| Duplicate serial | First board passed, second stopped, alarm 20 |
| Masked label | 1 reviewed (reason 12), 3 passed |
| Defective boards | 3 reviewed (reason 2). **The solder bridge passed** |
| Uncertain board | 1 reviewed (reason 11), 3 passed |
| Lamp off, no usable image | 1 reviewed after 500 ms (reason 10), 3 passed |
| Two bodies in view | 2 reviewed after 500 ms (reason 10), 2 passed |

Across 27 boards at the gate, 17 passed, 8 went to review and 2 were stopped. No board passed under the wrong identity. One of four defective boards passed: the model scored that bridge 0.33, below the 0.60 pass threshold. It stays in the evidence.

The uncertain board was chosen because the model is unsure of it. It is the first hard-lit good board that scored code 3. The two-body case uses a copy of the scene with the spawner 0.13 m further along, so carriers follow more closely.

The first two attempts ran all eight cases in one session and failed. One Modbus request got no reply within 3 s, about 42 s after connecting, both times in the masked-label case. The masked-label case passed in a fresh session, and all eight cases passed when split into sessions of at most three. The cause was not found.

Later attempts to repeat a long session without the masked label did not settle it. Three stopped within two seconds of starting with alarm 22, because samples arrived more than 400 ms apart. The laptop's CPU was running several times slower than normal around those runs. The watchdog did its job, but it means the connected bench needs a PC that is not throttled. All failed logs are in [raw](../evidence/inspection/cell/raw).

[cell.jsonl](../evidence/inspection/cell/cell.jsonl) holds every sample and `python -m station.inspection.cell_audit` scores it. To repeat a session on a PC with CODESYS and OIP:

~~~powershell
.\tools\run_connected.ps1 -Python .\.venv\Scripts\python.exe -Bench '--inspect --case swap --case masked'
~~~

## The browser demo

[Break the Cell.html](../Break%20the%20Cell.html) runs the same renderer and the same weights in JavaScript. On 240 boards from separate seeds, 160 in normal light and 80 in hard light, Edge and Python produced identical images, verdicts, sites and labels. The largest probability difference was 0.000003. [Counts](../evidence/inspection/browser.json) · [Every board](../evidence/inspection/browser.csv)

The page uses a JavaScript port of the PLC decision logic. It matches the recorded CODESYS trials on state, alarm, reason, pass, review and discarded messages in all 70 rows. It is not the PLC. The line's clock pauses while the model runs, so the demo says nothing about real-time performance.

`python -m tests.demo_browser --channel msedge --save` repeats the [screenshots](../evidence/inspection/demo). `python -m station.inspection.agreement --channel msedge` repeats the comparison. `python tools/record_demo.py` records the video.

## Reproduce

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-inspect.txt
.\.venv\Scripts\python.exe -m station.inspection.evaluate
~~~

This redraws all 2,400 held-out boards, scores them on the CPU and checks every count against the saved evidence. To retrain, install `requirements-train.txt`, then run `station.inspection.dataset`, `station.inspection.train` and `station.inspection.baseline` as modules in that order. GPU training is not bit-for-bit repeatable, so a retrained model needs a new freeze and a new evidence folder.
