# Synapse

I’m using my MacBook webcam to steer a simulated SO-101 arm. I can move the gripper left, right, up and down with my palm. I’ve also tried reaching forward, turning the wrist and pinching, one at a time.

![Paused preview with the hand tracker, simulated arm and two markers showing where I’m aiming and where the gripper is](experiments/09-live/results/Hand-2058.png)

## I curled three fingers and the tracker still counted them as straight

I tried making the controller wait for an open hand after a bad pinch. That cleared the 55 frames I’d saved from the first failure. Then I tipped my hand eight more times and never tripped the angle check once.

I went back through the recordings to see what the code was throwing away. Measuring finger length in 3D brought back all 145 frames I’d lost in the last test. It also called my fingers straight for every frame of two curled holds. That’s why a pinch still can’t move the jaw in these tests.

![Ten holds scored with image distance, 3D distance and knuckle angle](experiments/11.7-extension/figures/03-Trials.png)

[11.5 · Waiting for an open hand](experiments/11.5-recovery/Journal-11.5.md) · [11.6 · Pinch or tilt?](experiments/11.6-pinch/Journal-11.6.md) · [11.7 · Curled fingers](experiments/11.7-extension/Journal-11.7.md)

## My pinch check worked one frame too early

I tipped my fingers toward the webcam without trying to pinch. I’d added a rule that blocks a grip request when my palm tilts more than 30°. For one frame the tracker put me at 30.71°. The rule kicked in.

About 32 milliseconds later, the tracker put me back at 21.36°. That’s when my thumb and index finger looked close enough to count as a pinch. Both versions of the code said “closed” for the next 55 frames.

![The brief block in Rule B comes just before both rules report a pinch](experiments/11-palm-angle/figures/02-Trace.png)

I kept the jaw disconnected for this test. That one frame gave me the idea for the next test. What if I had to open my hand again first?

[Replay the ten trials](experiments/11-palm-angle/README.md) · [Journal 11](experiments/11-palm-angle/Journal-11.md)

## I held my hand to the left. Why did the tracker see it move up?

I tried two filters to steady the point my palm was asking the arm to reach. I expected averaging five frames to help most on my shakiest hold. Instead, the variation went from 1.955 mm to 2.034 mm.

When I plotted just the height, I saw the requested position drift up **5.28 mm** over ten seconds. Both filters followed it. I can’t tell from the recording how much of that was my hand moving and how much was the tracker.

![Vertical drift during the left and upper holds, with both filters following the raw signal](experiments/10-filtering/figures/05-Drift.png)

The five-frame average also added about 136 ms to a typical reach in replay. I’m keeping the raw signal for now.

[Run the comparison](experiments/10-filtering/README.md) · [Journal 10](experiments/10-filtering/Journal-10.md)

## I got five pinches in a row. Then I tipped my hand.

I kept my thumb and index finger apart and bent my fingertips toward the webcam. At 2.44 seconds the controller asked for **1.89% opening**. It also put my hand 63 cm from the lens. I’d started around 40 cm away.

I’d frozen the simulated arm for this test so I could watch what each gesture was asking it to do. I’m keeping pinch separate from reach until I can tell those movements apart.

[See the two signals](experiments/09.5-gestures/figures/05-Interference.png) · [Run the experiment](experiments/09.5-gestures/README.md) · [Journal 09.5](experiments/09.5-gestures/Journal-09.5.md)

## Why did it take me 2.45 seconds to move down 25 mm?

I hit all 12 targets. The median time was 1.45 seconds, but on my eighth try I took a full second longer. When I plotted my hand and the gripper together, I could see that halfway down I’d moved my hand back up. The gripper followed me.

I wanted 20 updates a second. I got 15.02. Drawing the arm half as often only brought that up to 15.30, so I’m keeping the full preview.

[Try the webcam controller](experiments/09-live/README.md) · [See the trace](experiments/09-live/results/04-Trace.png) · [Journal 09](experiments/09-live/Journal-09.md)

## It took three tries to reach target 1543

I saved 30 points from the workspace map below and hid the joint angles that got the arm there. My inverse kinematics solver reached 27 of them from the same starting pose.

Target 1543 was the worst miss. The gripper ended up **200.56 mm away**. I changed the starting angles and tried again. This time it missed by 242.96 mm. On the third try it landed **0.052 mm** from the same point.

![Errors for all 30 targets. The three tall lines show where changing the starting pose helped.](experiments/08-ik/results/04-Errors.png)

Those three tall lines were the only targets that needed another try. After the retries, all 30 simulated positions were within 0.7 mm. I still had a problem with orientation. The solver could put the gripper in the right spot with the jaws facing two very different ways.

[Explore the 30 poses and run the solver](experiments/08-ik/README.md) · [Journal 08](experiments/08-ik/Journal-08.md)

## The gripper was 192 mm off the floor. The arm still hit itself.

I sampled 3,000 poses in MuJoCo. In 214 of them the gripper reference was above the floor and the simulator still reported contact. I pulled up sample 467 to see what had happened. The arm had folded back far enough for the lower arm to touch the shoulder.

![Top and side views of 3,000 simulated poses. Orange marks contact. The star marks the farthest horizontal reach I found.](experiments/07-kinematics/results/03-Workspace.png)

The purple star is sample 2865, the farthest I got from the base horizontally at **479.37 mm**. I checked each pose separately. I still need to check the motion between them.

[Explore the poses and repeat the experiment](experiments/07-kinematics/README.md) · [Journal 07](experiments/07-kinematics/Journal-07.md)

## The shoulder went past 15°

![The simulated SO-101 with the joints and gripper reference labeled](experiments/06-simulation/figures/atlas.png)

I asked the shoulder for 15° and got 15.038° at the end of the move. When I went back through the samples, I found it had swung past 20° first. The point I was tracking on the gripper dipped **34 mm below its final height**.

[Watch the simulation (MP4)](experiments/06-simulation/Synapse-06.mp4) · [Trial 4 and how to run it](experiments/06-simulation/README.md) · [Journal 06](experiments/06-simulation/Journal-06.md)

## The first time a tilt looked like a pinch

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
