# Synapse Journal 09

## Can I steer a simulated SO-101 with my hand in real time?

**Active engineering time** · 5 hours including documentation.

**Setup** · MacBook Pro M1 Pro, 16 GB, FaceTime HD camera at 640 × 480 through AVFoundation, Python 3.12.14, OpenCV 5.1.0, MediaPipe 1.5.0 and MuJoCo 4.2.0. I reused the Entry 04B calibration for my right palm. I aimed for about 40 cm from the lens. I didn’t measure lighting or exact distance.

### Opening observation

I hit all 12 targets, but the gripper took almost twice as long to reach one downward target as it took to reach a typical upward one. Trial 8 took **2.45 seconds**. Looking at the trace, I could see the hand goal reverse briefly before the gripper reached the cue. The arm was following a correction I made with my hand.

### Before I connected the camera

Entry 08 could find a pose for a single point. I wanted the arm to follow a stream of points and stop when I stopped. At 20 updates per second I had 50 ms per frame. The previous median solver time of 10.89 ms would leave 39.11 ms. A 67.62 ms request would already be 17.62 ms over budget. I expected tracking and drawing the arm to compete for the remaining time, so I started each search from the last accepted pose and disabled fallback searches.

![Camera and hold logic](results/01-Loop.png)

*Figure 1 · A missing hand, invalid geometry, stale frame or failed pose check freezes the output. Returning my hand alone cannot restart it.*

### Mapping my palm to the arm

I averaged landmarks 0, 5, 9, 13 and 17. I used the raw camera coordinates for calibration and mirrored only the preview. The camera looks across the arm’s reach axis, X. I fixed X at 391.446 mm and used Y for rightward movement and Z for upward movement.

**Goal = (391.446, −0.979 + 0.40u, 245.997 + 0.35v) mm**

At frame 2058, u = −4.093 and v = 56.230. That gave a goal of (391.446, −2.617, 265.678) mm. I was paused, so I could move the white ring while the green tool marker stayed still.

| Dry test | Goal | Result |
|---|---|---|
| Plane sequence | Within 2 mm | 17/17 across 181 updates |
| Invalid requests | Freeze output | NaN and +1000 mm rejected |
| Calibration | Center and four signs | Centered within ±10 and reached all four directions |

Each intermediate request moved at most 4 mm toward the hand goal. I accepted the pose only after checking joint limits, contacts, a 1 mm position tolerance and a 5° joint-change limit. Unlike Entry 06, this preview sets verified poses directly. It doesn’t simulate motor response.

![Live hand and SO-101 preview](results/Hand-2058.png)

*Figure 2 · My saved camera frame shows the tracked hand and the simulated arm while paused. The inset separates the requested position from the verified output.*

### Could I stop where I intended?

When I stopped halfway up, the tool stopped too. When I moved my hand back to the middle, the tool returned. I used Space to pause the controller separately.

During the 10.02-second stillness test, all 151 frames were valid and accepted with zero holds. The RMS distance of the tool from its mean position was **0.594 mm**. I calculated it by averaging the squared 3D distances from the mean and taking the square root.

I returned within 8 mm of center for half a second before each cue. Once it appeared I had five seconds to keep the verified site within 10 mm of the fixed cue for 0.5 seconds.

| Direction | Hits | Median completion time | Misses |
|---|---:|---:|---:|
| Right | 3/3 | 1.58 s | 0 |
| Left | 3/3 | 1.45 s | 0 |
| Up | 3/3 | 1.25 s | 0 |
| Down | 3/3 | 1.53 s | 0 |

![Twelve movements in the YZ plane](results/03-Aiming.png)

*Figure 3 · Each panel overlays three attempts. The dashed circle marks the 10 mm scoring zone. Dots show the final positions.*

The median across all 12 attempts was 1.45 s. I counted a backward step when the tool moved more than 1 mm away along the cue direction between updates. Trials 2 and 3 each had one such step and Trial 8 had five. I still completed all three.

![Downward cue on trial eight](results/04-Trace.png)

*Figure 4 · Trial 8. The cue stays at −25 mm. The hand goal shows where I aimed, the circles show the limited requests and the green line shows the verified output.*

About 1.07 seconds after the cue, the hand goal was only 13.71 mm below center. Roughly half a second later it was 11.58 mm below center. I was still short of the target. The verified site stayed within 1 mm of each intermediate request, so the larger gap was between my aim and the cue.

### What happened when my hand disappeared?

I ran five planned stationary removals and five while moving. **All 10 froze with zero recorded drift across all six joint angles.** I checked every logged frame from the last valid output through the frame before manual restart. No trial resumed automatically. The largest first move after pressing Space was 0.368°.

The first five labels describe my intended starting condition. The tool moved as I withdrew my hand, even in the stationary group. Six interruptions started with rejected geometry and four with no hand detected. Valid geometry returned in under two seconds in three trials, so the full removal interval wasn’t consistent.

![Recovery trial seven](results/05-Recovery.png)

*Figure 5 · In Trial 7 valid tracking returned about 1.62 s after loss. The tool remained frozen until I pressed Space about 5.06 s after loss.*

Every V keypress came after the first valid frame on return. I couldn’t calculate an honest under-one-second reacquisition count. The time I spent out of view and aligning my palm also contributed to the total interruption.

### Was the response fast enough?

| Run | Control Hz | Accepted Hz | Display Hz | Arm renders/s | p95 loop (ms) | Longest gap (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Every frame | 15.02 | 15.02 | 15.02 | 15.02 | 70.54 | 97.49 |
| Alternate frames | 15.30 | 15.30 | 15.30 | 7.66 | 82.79 | 116.69 |

The first run accepted 902 of 902 updates in 60.035 seconds. The second accepted 919 of 919 in 60.070 seconds and rendered the arm 460 times. Neither had missing geometry, holds or rejected updates. I divided the counts by the full elapsed time.

Mean rendering time fell from 13.66 to 7.13 ms per loop, while camera read time rose from 18.70 to 23.19 ms. The control calculation averaged about 1.3 ms in both runs. Skipping alternate renders gained only 0.27 Hz using unrounded rates. The 95th-percentile loop time also got worse. I’d keep full rendering and measure camera waiting and window processing separately next.

At 60 fps a video frame lasts 16.67 ms. Eight frames would mean about 133 ms. That’s an example calculation. I had no external video starts to score, so hand-to-display latency remains unmeasured.

### What happened to reach, roll and pinch?

I reached the five-hour cutoff after the plane tests. I kept the jaw at zero and let the solver use wrist roll for position. Entry 09.5 will test reach, projected tilt and pinch separately. Overwriting wrist roll after solving XYZ could shift the reference point.

### Requirements and controller decision

| Check | Target | Measured | Decision |
|---|---|---|---|
| Live aiming | ≥10/12 | 12/12 | Passed |
| Accepted outputs | No limit violations or contacts | 4,285 accepted, none reported | Passed |
| Largest joint change | ≤5° | 0.904° | Passed |
| Loss | 10 freezes, zero automatic resumes | 10/10, zero | Passed |
| Reacquisition | Count under 1 s | Late event markers | Repeat |
| Control frequency | ≥20 Hz | Best 15.30 Hz | Missed |
| Hand-to-display | Median below 150 ms | No external recording | Deferred |

I’ll keep YZ steering, full rendering and manual restart for the next simulation. My next priority is to measure where the rest of the frame time goes. These checks establish how the static preview behaved. They leave path clearance, motor dynamics and hardware performance untested.

### Evidence and references

[Controller](lab09.py) · [Dry run](results/DryRun.csv) · [Calibration](results/UsedCalibration.csv) · [Frame log (gzip)](results/Frames.csv.gz) · [Targets](results/Targets.csv) · [Recovery](results/Recovery.csv) · [Performance](results/Steady.csv) · [Analysis](report09.py)

The lab references [MediaPipe Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker), [MuJoCo Python](https://mujoco.readthedocs.io/en/stable/python.html) and the [SO-101 model](https://github.com/google-deepmind/mujoco_menagerie/tree/0b8773ab17a2472e819ac366cd9f73d4df352435/robotstudio_so101).
