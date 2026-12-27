# Synapse Journal 09.5

## Can I reach, twist and pinch without triggering another control?

**Active engineering time** · 2 hours 30 minutes, including documentation.

**Setup** · M1 Pro MacBook Pro, built-in FaceTime HD camera at 640 × 480, Python 3.12.14, MediaPipe 1.5.0, OpenCV 5.1.0 and MuJoCo 4.2.0. I used my right hand and treated the distances and angles as nominal cues. I didn’t independently measure my pose or the lighting.

### Opening observation

At 2.44 seconds into I1, I tipped my fingertips toward the lens. I wasn’t trying to pinch, but the controller requested **1.89% opening** and estimated that my hand was **63.08 cm away**. I had started at about 40 cm. The simulated arm stayed still because I was recording the commands in shadow mode.

Earlier, I’d managed five deliberate pinches in a row. I1 showed me why that result alone wasn’t enough to enable the gripper alongside reach.

### What I expected

In Entry 05, tipping my hand had triggered an accidental close. I expected that problem to return because palm height enters both the depth estimate and the normalized pinch calculation. A shorter projected palm makes the hand look farther away. For the opening to shrink too, the projected thumb–index gap has to shrink proportionally more than the palm height.

![Hand landmark diagram](figures/01-Mapping.png)

*Figure 1 · The wrist (0), thumb tip (4), index tip (8) and middle knuckle (9) supply three signals. The drawing shows the measurements schematically.*

### How I separated the controls

I measured every signal on each valid frame but let only one control move the arm. In reach mode, Entry 08’s solver could use all five joints. In roll mode I fixed the first four joints. For grip I fixed all five and moved the jaw. In shadow mode I froze all six angles. The camera preview showed only landmarks on a black background.

Before accepting an update, I checked all six joint limits, contact reports, finite values and the change from the previous pose. A tracking failure or an update older than 150 ms latched HOLD. I had to align within 5 mm or 5°, maintain valid tracking for two seconds and press Space to restart.

All 15 dry commands passed. A nonfinite reading, a 200 ms stale input and an out-of-range joint candidate each froze the output. Moving the simulated jaw from 0° to 60° changed the distance between two collision-box centers from 23.55 to 90.92 mm while the tool reference stayed fixed. Those center distances are a proxy for opening.

I calibrated with three open holds and three pinches. Each contributed 16 valid frames in the final second.

| Calibration | Value |
|---|---:|
| Palm height at 40 cm | 117.99 px |
| Neutral angle | −10.73° |
| Open gap / height | 1.1295 |
| Pinched gap / height | 0.1642 |
| Endpoint separation | 0.9653 |

### What happened when I changed distance?

At the end of R2 my palm measured 158.17 px tall. The estimated depth was 40 × 117.99 / 158.17 ≈ 29.84 cm. My gain of 1.5 mm/cm produced a request of +15.24 mm, which I capped at +15 mm. The verified X coordinate went from 391.446 to 406.420 mm, a change of **+14.974 mm**.

| Distance | Expected ΔX | Hits | Median ΔX | Depth MAE |
|---|---:|---:|---:|---:|
| 30 cm | +15 mm | 3/3 | +14.24 mm | 0.31 cm |
| 40 cm | 0 mm | 9/9 | −0.31 mm | 0.34 cm |
| 50 cm | −15 mm | 3/3 | −14.32 mm | 0.24 cm |

![Reach results](figures/02-Reach.png)

*Figure 2 · All 15 holds were recorded. Circles show the bounded hand request and dots show the verified change in X.*

All six nonzero cues moved in the correct direction. The mean absolute depth difference from the nominal distances was 0.315 cm. The command reached a clamp in 102 of 474 frames. The largest combined YZ drift was 0.044 mm and the largest roll change was 0.021°. The clamp can conceal larger errors outside the tested range.

### Could I turn the wrist?

I stopped my original attempt after T8 and restarted from T1 with the same calibration. I kept the interrupted log separately. In the complete run, all six nonzero cues turned the wrist in the intended direction, but only **8 of 15** were within 5°. The mean absolute error was 3.90°. My nine upright holds had a median offset of −4.71°. The right turns reached only 12.54° to 14.85°, while all three left turns hit the −20° clamp. I’d recheck neutral alignment before another run.

The input was the projected wrist-to-knuckle angle. This experiment didn’t measure anatomical forearm roll. No open-hand roll trial requested a close.

![Wrist roll and displacement](figures/03-Roll.png)

*Figure 3 · At −20° the measured displacement was 4.168 mm. The chord prediction was 2 × 12 × sin(10°) ≈ 4.17 mm.*

The reference sits about 12 mm off the roll axis. If I overwrite the wrist angle after solving for XYZ, I can move the point I just positioned.

### Could I pinch and release?

I calculated opening by scaling the thumb–index gap divided by palm height between my calibrated endpoints. The jaw target in degrees was 0.6 times the opening percentage. A reading at or below 20% meant closed. At 35% or above it meant released. Between the thresholds I kept the previous state.

All five cycles produced exactly one displayed close and one release in the correct phases. There were no holds. Each reached 0° and reopened past the release threshold. G2 finished near 58° rather than fully open. At 5° per update a full sweep needs at least 12 updates, about 0.81 seconds at the measured grip rate.

![G3 pinch cycle](figures/04-Grip.png)

*Figure 4 · In G3 the request briefly crossed the close threshold at 1.85 s and released at 2.12 s. The rate-limited jaw never completed that early close. It closed at 2.72 s during the intentional pinch and released at 4.70 s. Tracking stayed valid.*

### When did a gesture affect a second control?

| Gesture | False-close trials | Evaluable | Peak unintended reach | Peak absolute roll request |
|---|---:|---:|---:|---:|
| Fingers toward lens | 2/3 | 2/3 | 15.00 mm | 20.00° |
| Fist | 0/3 | 0/3 | 4.33 mm | 6.80° |
| Sideways | 0/3 | 2/3 | 15.00 mm | 8.03° |
| Reach only | 0/3 | 3/3 | Intended | 7.42° |

![False close and depth estimates in I1](figures/05-Interference.png)

*Figure 5 · Gray gaps mark rejected measurements. At 2.44 s the palm height was 74.83 px and the thumb–index gap was 13.65 px. Their ratio of 0.182 was close to the pinched calibration endpoint.*

I1 and I9 both produced false close requests. Only seven trials had valid readings for at least half the action interval. I1 qualified and I9 didn’t, so the result was **2/12 overall and 1/7 among evaluable trials**. All three fists were inconclusive. I can’t count missing readings as successful rejection of a pinch. Entry 05 had four false-close trials out of twelve, but calibration and coverage differed between sessions.

### Requirements and decisions

| Check | Goal | Observed | Decision |
|---|---|---|---|
| Reach | ≥12/15 and 6/6 signs | 15/15 and 6/6 | Passed |
| Roll | ≥12/15 and 6/6 signs | 8/15 and 6/6 | Missed accuracy |
| Grip | ≥4/5 clean cycles | 5/5 | Passed in isolation |
| Interference | Zero false closes, 12 evaluable | 2 false-close trials, 7 evaluable | Missed |
| Recovery | Three freezes, no automatic restart | Two live, one replay | Live grip unverified |
| Accepted poses | Zero contacts or limit violations | None in 4,057 accepted live updates across all attempts through review | Passed |
| Frequency | 20 Hz | Reach 15.09, roll 15.03, grip 14.90 Hz | Below target |

I calculated rates from elapsed frame intervals inside the timed cues. Shadow logged 14.94 frames per second with all movement disabled.

| Recovery check | Tracking gap | Max drift | First resumed change |
|---|---:|---:|---:|
| L1 reach, live | 1.67 s | 0° | 0.851° |
| L2 roll, live | 1.13 s | 0° | 3.000° |
| L3 grip, offline replay | 2.00 s scripted | 0° | 2.000° |

Both live checks stayed frozen until I pressed Space. Neither recorded a full two-second tracking gap. L2 stayed in HOLD for another 3.19 seconds after the first valid reading. These intervals include time out of view and cannot establish detector latency. Following the false closes, the formal grip check used a recorded I1 loss segment extended to two seconds and scripted inputs. My earlier live grip attempt had no scored L3 cue.

I’ll keep reach available as an isolated simulation control. I’ll leave roll and grip as separate tests until I can correct the neutral bias and block false pinch requests during fingertip tilt. My next experiment would compare palm orientation and finger extension before accepting a pinch. Combined control stays disabled. Entry 09’s external latency and reacquisition measurements are still outstanding. I haven’t tested motor dynamics, grasping or physical hardware.

### References and evidence

[Controller](lab095.py) · [Analysis](analysis095.py) · [Dry checks](results/dry/Dry.csv) · [Calibration](results/reach/Calibration.csv) · [Reach and interrupted roll](results/reach/Trials.csv) · [Full roll and grip](results/gestures/Trials.csv) · [Interference](results/gestures/Interference.csv) · [Live recovery](results/recovery/Loss.csv) · [Grip replay](results/replay/Loss.csv)

The experiment used the supplied MediaPipe tracker, the Entry 08 solver and the [SO-101 Menagerie model](https://github.com/google-deepmind/mujoco_menagerie/tree/0b8773ab17a2472e819ac366cd9f73d4df352435/robotstudio_so101).
