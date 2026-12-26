# Synapse

I’m building a webcam controller for an SO-101 arm. My palm can steer a cursor on my MacBook. I’m testing the arm separately in MuJoCo while I work out why some hand movements trigger two commands.

![The simulated SO-101 with the joints and gripper reference labeled](experiments/06-simulation/figures/atlas.png)

## The shoulder went past 15°

I asked the shoulder for 15° and got 15.038° at the end of the move. When I went back through the samples, I found it had swung past 20° first. The point I was tracking on the gripper dipped **34 mm below its final height**.

[Watch the simulation (MP4)](experiments/06-simulation/Synapse-06.mp4) · [Trial 4 and how to run it](experiments/06-simulation/README.md) · [Journal 06](experiments/06-simulation/Journal-06.md)

## Why the gripper is still disconnected

I tipped my fingertips toward the camera without trying to pinch. The virtual gripper closed anyway. A fraction of a second later the tracker put my hand **71.84 cm** away. I was aiming for 40.

![Trial 8. Gripper opening falls to zero just before the distance estimate peaks. Gaps mark rejected frames.](experiments/05-gestures/trial8.png)

The gripper closed on all three fingertip tilts. I’d gotten all 30 distance zones right with my palm upright, so I would’ve missed the problem if I’d stopped there.

[Entry 05 measurements and setup](experiments/05-gestures/README.md) · [All experiments](experiments/README.md)

## The cursor test

I hit all 27 targets on the first scored run. Then I looked at the slowest one.

![Trial 26. The cursor traveled from the lower left toward the upper right. Its distance to the target had already fallen from 207 to 97 units when timing began.](experiments/04-cursor/trial26.png)

On trial 26 I was **53% of the way there before the clock started**. The program showed the yellow target during a 0.6 s warmup. I kept the original scores and changed the controller to hide the target until timing begins.

[Trial data and timing fix](experiments/04-cursor/README.md)

## Try the cursor

Tested on an M1 Pro Mac with Python 3.12. Camera capture uses AVFoundation. Run from the repository root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
curl -fL https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task -o hand_landmarker.task
python hand_lab.py
```

For the reach, tilt and pinch tests, run `python gesture_lab.py` after setup. [Calibration and keys](experiments/05-gestures/README.md#repeat-the-test)

`python hand_lab.py` checks a blank frame with the camera off. Expect `No hand`. To open the webcam, run the revised controller.

```sh
python cursor_04b.py
```

1. Hold your palm facing the camera. Tap **Space** and hold still for two seconds at each prompt: neutral, left, right, up, down.
2. Bring the ring back to the center dot and tap **Space** to start moving it.
3. Press **P** for nine practice targets or **T** for the scored run. Stay inside each circle for half a second. **Q** quits.

If tracking drops, the dot freezes. Bring your hand back, wait two seconds, line up the ring and dot, then tap **Space** again. This is still under test. The last live run ended after [seven scored recovery attempts](experiments/04-cursor/recovery/attempts.csv).

For the hand skeleton alone, run `python hand_lab.py --live --size 480`. The cursor moves only inside its own window. Local runs are ignored by Git.

[MediaPipe Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python) · [SO-101](https://huggingface.co/docs/lerobot/main/en/so101)

Teerth Mevada · Analysis and Documentation.
