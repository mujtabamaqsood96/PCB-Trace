# Pixel inspection in R1.9

Every board, defect and camera effect here is simulated. The figures describe this simulator. They do not estimate performance on real boards.

## From board to message code

1. [board.js](../static/cell/board.js) draws a seeded board with 16 components, a Data Matrix label and normal part variation, then applies the camera: misalignment, exposure, uneven light, glare, blur and noise. Python runs this file in an embedded V8 engine and the browser demo runs it directly, so training and demo images have one source.
2. [pipeline.py](../station/inspection/pipeline.py) finds three copper fiducials, solves the board position and cuts a 48 × 48 crop around each component.
3. A 50,000-parameter CNN sees each crop next to the same crop from a golden board. It returns probabilities for OK, missing, shifted, reversed and solder bridge.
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

## Reproduce

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-inspect.txt
.\.venv\Scripts\python.exe -m station.inspection.evaluate
~~~

This redraws all 2,400 held-out boards, scores them on the CPU and checks every count against the saved evidence. To retrain, install `requirements-train.txt`, then run `station.inspection.dataset`, `station.inspection.train` and `station.inspection.baseline` as modules in that order. GPU training is not bit-for-bit repeatable, so a retrained model needs a new freeze and a new evidence folder.
