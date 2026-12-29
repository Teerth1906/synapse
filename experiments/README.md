# Bench notes

These are the measurements behind the tracker settings. The quoted distances and angles are pose targets. All camera tests used a MacBook Pro with an M1 Pro and 16 GB of memory.

## 01 · Can palm width separate a turn from a step back?

[Manual measurements](01-depth/manual.csv) from nine 640 × 480 images. The four clicks mark the index and little finger bases, the wrist and the middle finger base.

| Trial | Pose | Width | Height |
|---|---|---:|---:|
| B1 | 60 cm, straight | 59.12 px | 91.26 px |
| C3 | 40 cm, turned 45° | 59.47 px | 130.58 px |

The projected width of a flat palm scales roughly with cos(turn angle) / distance. The two poses look similar along one axis. Adding height helped separate them, but tipping the fingertips toward the lens could also shorten that measurement. Depth stays fixed for the first cursor test.

Here’s the same experiment with MediaPipe tracking the knuckles. Look at the last two hands. Their widths are nearly identical, but the wrist-to-knuckle distance changes by about 43 pixels.

![Hand landmarks at a common scale. The farther palm is 56 pixels wide and 84 high. The turned palm is 58 pixels wide and 127 high.](poses.svg)

*One frame from each of three live holds. Orange measures palm width, teal measures height. [Measurements](03-tracking/poses.csv) · [Plot script](../tools/plot_poses.py)*

## 02 · What did the webcam actually deliver?

The [camera benchmark](02-camera/benchmark-timings.csv) skipped ten frames and timed roughly five seconds per request with the preview off. Asking for 320 × 240 returned 640 × 480. Asking for 4K returned 1552 × 1552. Only the [synthetic test](02-camera/synthetic-timings.csv) converted a full 3840 × 2160 array.

At 640 × 480, capture and color conversion ran at 30.19 FPS. The mean time inside the color conversion call was 0.255 ms. These are different measurements. Neither measures hand-to-screen latency.

The original benchmark used opencv-python 5.1.0.95. The tracker environment uses the contrib build of the same release. Use a separate environment with numpy 2.5.5 and opencv-python 5.1.0.95 to reproduce the original setup exactly at the package level.

## 03 · How much can the controller trust a frame?

The tracker requires 21 finite image points and a width and height of at least one pixel. Width runs from point 5 to 17, height from 0 to 9, and pinch gap from 4 to 8. The cursor reference averages points 0, 5, 9, 13 and 17.

- [Nine repeat poses](03-tracking/comparison.csv) — Each measurement came from the end of a successful three-second hold. Turning at 40 cm reduced mean width by 29.5% and mean height by 0.4%. Recreating a pose introduces positioning error.
- [480p](03-tracking/480p.csv) and [720p](03-tracking/720p.csv) — The live tracker also drew and displayed the skeleton. These rates include work absent from the camera benchmark.
- [480p hold](03-tracking/steady-480p.csv) and [720p hold](03-tracking/steady-720p.csv) — Width varied by 0.49% and 2.30% respectively, measured as sample standard deviation divided by mean across ten one-second samples. Framing differed between holds.
- [Five-minute run](03-tracking/endurance.csv) — 8,979 usable results in 300.02 seconds. The longest gap between results was 112 ms.
- [Hand removal](03-tracking/recovery.csv) — Ten returns, five under one second. The timer started at a keypress, so it included the time needed to move back into view.

### The sideways trial

All 1,443 frames in [twelve short tests](03-tracking/environment.csv) passed the geometry check. In trial 11 I started with a fist and opened my hand sideways around two seconds in. I kept the [full sequence](03-tracking/sideways.csv) as a mixed pose.

After 2.4 seconds, the median apparent palm width was just 14.5 px. Dividing each thumb–index gap by its own frame’s width gave a median ratio of **7.45**. Width is a poor scale reference when the palm turns edge-on. The [gesture checks](03-tracking/checks.csv) also showed that a fist can look like a pinch. Before connecting a gripper, test both palm orientation and the posture of the other fingers.

## 04 and 04.5 · Palm to cursor

[Calibration, target timing and recovery tests](04-cursor/README.md)

## 05 · Reach, tilt and pinch

[Why tipping my fingertips closed the gripper](05-gestures/README.md)

## 06 · SO-101 simulation

[Shoulder overshoot, wrist roll and gravity](06-simulation/README.md) · [Full journal](06-simulation/Journal-06.md)

## 07 · Forward kinematics and workspace

[Explore 3,000 poses](07-kinematics/README.md) · [Joint angles and contact IDs](07-kinematics/results/Workspace.csv) · [Full journal](07-kinematics/Journal-07.md)

## 08 · Inverse kinematics

[Three tries at target 1543](08-ik/README.md) · [All 30 results](08-ik/results/Results.csv) · [Full journal](08-ik/Journal-08.md)

## 09 · Steering the simulated arm

I used the last pose as the starting point for the next one. I reached all 12 targets and the arm stayed put each time I took my hand out of view. I had to line up the markers and press Space to take control again.

[Run the controller](09-live/README.md) · [Journal 09](09-live/Journal-09.md) · [Target times](09-live/results/Targets.csv)

## 09.5 · Reach, wrist roll and pinch

I hit all 15 reach targets. My wrist turned the right way on every turn, but only 8 of 15 holds landed within 5° of the cue. Even when I thought I was holding my hand upright, the median reading was −4.71°.

[Gesture lab](09.5-gestures/README.md) · [Journal 09.5](09.5-gestures/Journal-09.5.md) · [Roll measurements](09.5-gestures/results/gestures/Trials.csv)

## 10 · How much delay would I trade for a steadier gripper?

I recorded five holds with the arm paused, then replayed the same twelve reaches from Entry 09 through both filters. The exponential average added about 67 ms at the halfway point and cut median jitter by just 1.94%. I’d been aiming for 50%.

[Repeat the analysis](10-filtering/README.md) · [Journal 10](10-filtering/Journal-10.md) · [Crossing times](10-filtering/results/Delay.csv)

## 11 · Can a tilt look like a pinch?

Both rules caught all five deliberate pinches. Only one of my two fingertip tilts had enough usable readings to compare them, and both rules got that one wrong.

[Journal 11](11-palm-angle/Journal-11.md) · [Replay the pilot](11-palm-angle/README.md) · [Trial scores](11-palm-angle/results/20261227-210050-323454/Trials.csv)

## 11.5–11.7 · Where the pinch check breaks

I followed the false pinch back through three checks. [Waiting for an open hand](11.5-recovery/Journal-11.5.md) helped on the old recording. [Comparing fingertip gaps](11.6-pinch/Journal-11.6.md) showed how often the code rejected my hand before it even got to the pinch. [Curling my fingers](11.7-extension/Journal-11.7.md) exposed the cost of letting more frames through.

To rerun the analysis from this directory, use the [09.5 environment](09.5-gestures/README.md). These commands read the recorded numbers and overwrite the result tables. The scripts open compressed landmark files directly.

```sh
cd 11.5-recovery
python analysis115.py reference
python analysis115.py runs/20261229-113055-766013
cd ../11.6-pinch
python analysis116.py runs/20261229-142005-525090
cd ../11.7-extension
python analysis117.py --reference
python analysis117.py runs/20261229-143658-061301
```

In 11.5 the earlier folder holds calibration and practice. I restarted the scored run at P1. Each folder includes the trial order, scoring criteria and plotting script.

## Repeat a run

From the repository root, follow the [setup instructions](../README.md#try-the-cursor). Choose one command at a time.

```sh
python first_frame.py --practice
python camera_lab.py synthetic --seconds 2
python camera_lab.py benchmark --seconds 5
python hand_lab.py --live --mode poses
python hand_lab.py --live --mode motion --size 480
python hand_lab.py --live --mode motion --size 720
python hand_lab.py --live --mode steady --size 480
python hand_lab.py --live --mode checks
python hand_lab.py --live --mode environment
python hand_lab.py --live --mode recovery
python hand_lab.py --live --mode endurance
python hand_report.py
```

Press Space to start each prompted trial. During recovery, press Space again once the hand is fully out of view. The camera benchmark replaces its last local CSV in `camera-runs/`. Tracking sessions have separate folders in `hand-runs/`. The report compares motion runs against the published MacBook baselines.

For offline checks, run `python -m unittest discover -s tests`. To redraw the three poses with the Python standard library, run `python tools/plot_poses.py`.
