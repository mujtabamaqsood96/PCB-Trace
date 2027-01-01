# How it works

## The problem

A factory line inspects circuit boards, then a sorter sends each one to PASS or REVIEW. The inspection result and the board travel separately: one through a network, one on a belt. If two boards swap places, a PASS for the good board can release the bad one. Nothing in the message is wrong. It is simply about a different board.

This project simulates that line and tests a fix: read the board's identity at the moment of release, and take the verdict from the same image.

## The parts

**The conveyor** is a simulation in Open Industry Project (OIP). It moves carriers, trips light beams and works the sorter.

**The controller** is a PLC program written in Structured Text, run in the CODESYS simulator. A PLC is the industrial computer that runs machines. This one runs its whole program about every 20 ms: read inputs, decide, set outputs.

**The vision station** is Python. When a board reaches the gate, it asks the simulation which body is there, takes that body's image, reads the label and inspects the parts. It sends the PLC a short message over Modbus TCP, a simple industrial network protocol.

**The history** is an SQLite database. A dashboard and an OPC UA server, a standard way for factory software to read data, show it to others.

## How a board is inspected

1. **Draw.** There is no real camera. A renderer draws a board with 16 parts and normal variation, then adds camera effects such as tilt, glare, blur and noise. The seed number decides everything, so any board can be redrawn exactly.
2. **Line up.** The code finds three gold dots, called fiducials, near the board's corners. From these it works out where every part should be. If it cannot find them, there is no usable image and no verdict is sent.
3. **Compare.** It cuts out each part and puts it next to the same part from a perfect "golden" board. Brightness and contrast are evened out first.
4. **Classify.** A small neural network with 49,285 parameters looks at each pair and gives five probabilities: OK, missing, shifted, reversed or bridged.
5. **Decide.** The worst part sets the board's score. A low score is a pass, a high score is a fail, and the band between is uncertain.

The simpler method it is compared with, image differencing, does steps 1 to 3 and then measures how different the two crops look. It has no idea which differences matter, so normal variation hides small defects such as solder bridges.

## How the PLC decides

| What the PLC sees | What it does |
|---|---|
| Label matches, verdict is pass | Release to PASS |
| Label matches, verdict is fail or uncertain | Send to REVIEW |
| Label unreadable | Send to REVIEW |
| Nothing within 500 ms | Send to REVIEW |
| Label is a different board | Stop, alarm 20 |
| Sorter or exit does not respond | Stop, alarm 21 |
| No new camera frame for 400 ms | Stop, alarm 22 |

After a stop, an operator must acknowledge, confirm the line is clear, reset, and then press Start separately. Reset alone never moves anything.

## What was measured

| | Trained model | Image differencing |
|---|---:|---:|
| Defective boards passed, normal light | 8 of 800 | 373 of 800 |
| Good boards rejected, normal light | 4 of 800 | 2 of 800 |
| Defective boards passed, hard light | 11 of 400 | 56 of 400 |
| Good boards rejected, hard light | 109 of 400 | 200 of 400 |

Inspection took a median of 27 ms per board on one CPU thread in Python. That excludes drawing the image and reading the label.

## What this does not show

- It says nothing about real boards. The same program drew the training and test images, so the test is easier than reality.
- The model does badly in unfamiliar light. It rejected or reviewed 228 of 400 good boards.
- Seven of its eight normal-light misses were solder bridges.
- Two long connected sessions failed because a reply was lost. Shorter sessions worked. The cause was not found. Three later runs stopped with alarm 22 because the laptop's CPU had slowed down.
- It is not a safety system, and it has not run on PLC hardware.

## Questions and answers

**1. What problem does this solve?**
It stops a correct verdict from being applied to the wrong board. In 60 PLC simulation trials, 40 had the wrong board or a hidden label. A rule that trusted board order released all 40. The label check released none: 20 stopped the line and 20 went to review.

**2. Why compare with a golden board instead of training on whole images?**
The layout is known, so the question is small: does this part look like it should? One small network can then serve all 16 parts, it needs less data, and it says which part failed.

**3. Could the model have memorised the test boards?**
Training, validation, test and hard-light boards use separate seed ranges. I fixed the thresholds on validation boards and recorded file hashes before scoring the test set once. The git commit came just after scoring, so the hash file is the only record of that order.

**4. Is the comparison with image differencing fair?**
It gets the same images, alignment and crops. I tried 27 versions on validation boards and kept the best. Both methods were tuned to reject 4 and review 16 of 2,000 good validation boards. On the test set the rates drifted slightly, to 4 and 2 rejects out of 800.

**5. Why have an "uncertain" result?**
A forced yes or no hides doubt. Uncertain boards go to a person. In normal light that was 10 of 1,600 boards. In hard light it was 165 of 800, including those with no usable image.

**6. What is the biggest weakness?**
Hard light. The model rejects too many good boards, which would make operators stop trusting it. I would train on wider lighting, add a check on image quality, and then test on a new unseen set. I left this set alone, because tuning on it would make its result meaningless.

**7. Did the PLC program change when inspection was added?**
No. The new verdicts use the existing codes, and code 3 now also means uncertain. The message's "result ID" field names the request being answered. The label read from the image goes in its own field, and the PLC compares that with the board it expects.

**8. How is an image tied to the right board?**
Each simulated body has an ID. When one first appears, the station files its image under that ID. At the gate it looks for bodies in the camera's view. If there is exactly one, it uses that image. If there are none or several, it sends nothing and the board goes to review.

**9. Why does a frozen camera stop the line instead of sending boards to review?**
Every message carries a frame number. If it stops rising, the sensor readings may be old too, so the PLC cannot trust that anything is where it seems. A missing verdict only affects one board. Stale inputs affect every decision.

**10. Is the browser demo the real system?**
It runs the real renderer and trained model, and matches Python on 240 of 240 boards. The PLC part is my JavaScript port, which matches all 70 recorded PLC trials. The conveyor is a simplified version. The full CODESYS and OIP system was run separately, and its raw logs are in the repo.
