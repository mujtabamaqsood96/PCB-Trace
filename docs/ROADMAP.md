# What I would do next

The project runs entirely in simulation. These steps would show whether it holds up outside it, most useful first.

## 1. Test with a real camera

Print the [two label cards](labels.html) and read them with a webcam, using the [reader that is already in the repo](../station/camera.py). Try three lighting conditions, two angles and ten readings of each combination, 120 in total. Keep one lighting condition aside until the settings are final. Report wrong IDs, unread labels and the time to a steady reading.

This would test the label reader only. Inspecting real boards needs real board photos.

## 2. Make inspection cope with unfamiliar light

In lighting it was not trained on, the model rejected or sent to review 228 of 400 good boards. I would train on a wider range of light, add an image quality check, and then score it on a new set of boards. The current difficult-light set has been used once, so tuning on it would make its result meaningless.

Solder bridges come next. They were 7 of the 8 faulty boards missed in normal light.

## 3. Find the lost reply

Two long runs stopped when one Modbus reply went missing after about 42 seconds. The next step is to record the network traffic during a long run on a PC with nothing else running, and see which side stopped answering.

## 4. Find the line's speed limit

Vary the belt speed, the gap between boards and the inspection delay. Show where more boards get through, where good boards are sent to review without need, and where the line stops.

## Done so far

- **R1.9:** each image is tied to the simulated board it belongs to, and inspection results come from the image. [Inspection](INSPECTION.md)
- **R1.8.1:** the recorded run was replayed to check every board position and sensor reading. [Release history](HISTORY.md#r181--can-a-dashboard-miss-a-board)
