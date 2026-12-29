# Synapse Journal 11.6

## Can my webcam tell a pinch from a tilt?

**Active engineering time** · 1 hour, excluding breaks.

**Setup** · M1 Pro MacBook Pro, camera 0 at 640 × 480, OpenCV and MediaPipe. I used my right hand with a nominal 40 cm target and an on-screen distance estimate based on palm height. I didn’t independently verify distance or log lighting and elbow support. I collected fresh calibration in session 20261229-142005-525090.

### Opening observation

At **2.638 seconds into T3**, I was supposed to tip my fingertips toward the lens while keeping my thumb and index finger apart. On frame 7227, the image measurement gave me **19.70% open**. The 3D measurement gave me **100% open**. One said pinch and the other said open.

That looked like the difference I’d been hoping to find. Then I checked the last second of the hold. **All 30 frames had failed the finger-extension check.** I had one interesting disagreement during the movement and no usable way to compare the held pose on that trial.

### Why I tested the measurements

In Entry 11.5, an ordinary pinch reached an estimated 37.56°, while the usable tilt readings in R1 peaked at just 10.56°. Later in R1, both rules closed during SHOW OPEN. Before changing the 30° threshold, I wanted to know whether the system could still measure my fingers when it detected a tilt.

I predicted that one of five tilt movements and one of three ordinary pinches would cross 30° on usable frames. I expected 3D to help when my fingertips overlapped in the image. I added a fourth pose so I could try to change finger contact while keeping my wrist tipped.

![Four hand poses and measured distances](figures/01-Poses.png)

*Figure 1 · The top row shows my palm facing the webcam. In the bottom row my fingertips point toward the viewer. Orange connects thumb tip 4 and index tip 8. Blue connects wrist 0 and middle knuckle 9. These sketches show the instructions, not measured angles.*

### How I compared the gaps

I completed six calibration holds, two practices and ten scored trials. I marked all ten Y. Each trial started with my palm open. For X, I kept the wrist bent while touching thumb to index. That was the difference from the quick pinch in Entry 11.5.

I divided the thumb–index gap by palm height, using pixels for both distances in 2D and estimated metres for both in 3D. MediaPipe’s world coordinates are centered on the hand. The model estimates depth from the same camera image, so neither measurement independently verifies contact.

I took the median ratio in the last second of each calibration hold, then the median of three holds per pose. The 2D endpoints were **0.19601 pinched and 0.96326 open**. The 3D endpoints were **0.57834 and 0.86402**. Both spans exceeded the 0.15 minimum. The smaller 3D span means a given ratio change has a larger effect on its opening percentage.

For T3 frame 7227, I calculated opening as 100 × (ratio − pinched reference) ÷ (open reference − pinched reference).

- **2D** · 100 × (0.34717 − 0.19601) ÷ (0.96326 − 0.19601) ≈ 19.70%.
- **3D** · 100 × (0.87836 − 0.57834) ÷ (0.86402 − 0.57834) ≈ 105.0%, clipped to 100%.

I used the same valid frames for both methods. I checked hand geometry, finite landmarks, palm lengths, orientation and timing. I kept rejected rows for diagnosis. The five software checks covered known distances, scale, rotation, invalid measurements and classification boundaries. I also checked the reconstructed 2D ratios and extension counts against the recorder. The run contained 2,897 frames, including calibration and practice, with 21 landmark records per frame.

### What disappeared when I tilted?

![T1 angle, finger extension and opening over time](figures/02-Visibility.png)

*Figure 2 · T1 was the first tilt with lost measurements. During the gold scoring window, the first five frames passed. At 5.196 s only one finger met the extension rule. The gray angle readings continued while both opening traces went blank.*

During the initial **TIP cue from 2 to 4 seconds**, four of five trials crossed 30° using all timely palm orientation estimates. Three still crossed on usable frames. Of 131 above-threshold frames, only four survived. None of the three ordinary pinches crossed 30° during its pinch cue.

The effect was stronger during the **held comparison from 5 to 6 seconds**. Every tilted trial crossed 30°. Across those trials, 141 of 150 frames exceeded 30° and **all 141 were rejected**. Only 5 of 150 frames passed overall. All five came from T1, with a median estimated angle of 13.37°. That overlaps the front-facing trials’ medians of 8.82° to 14.45°.

I traced all 145 rejected hold frames to one check. The middle, ring and little fingertips are each measured from the wrist in the camera image. At least two distances must exceed 1.12 times the projected palm height. Pointing my fingers toward the lens can shorten those projected distances. A failed check alone can’t tell me whether my fingers physically curled.

### Which measurement separated the gestures?

I scored the last second of each pose, from 3 to 4 seconds for O and P or 5 to 6 seconds for T and X. A trial needed a completed Y response, at least ten valid pairs, at least 50% coverage, samples within 150 ms of both edges and no gap above 150 ms. I used each method’s median opening. Up to 20% meant PINCH, at least 35% meant OPEN and anything between was uncertain. I applied no angle veto or memory to these labels.

| Pose | Eligible / attempted | 2D correct / eligible | 3D correct / eligible | Correct / attempted per method | Uncertain 2D / 3D |
|---|---|---|---|---|---|
| Open, facing camera | 2/2 | 2/2 | 2/2 | 2/2 | 0 / 0 |
| Pinched, facing camera | 3/3 | 3/3 | 3/3 | 3/3 | 0 / 0 |
| Open, tipped | 0/3 | — | — | 0/3 | — |
| Pinched, tipped | 0/2 | — | — | 0/2 | — |
| Total | 5/10 | 5/5 | 5/5 | 5/10 | 0 / 0 |

![Matched trial medians with exclusions](figures/03-Gaps.png)

*Figure 3 · Both methods classified the same five eligible trials correctly. Neither had a unique win. The five exclusions are missing comparisons, so 5/10 describes the yield of correct results across attempts. It does not mean five poses were misclassified.*

I checked brief low readings separately. T3 was the only open or tilt-only trial with a reading at or below 20%, and only in 2D for one frame. During the return from P1–P3, both methods stayed low for roughly 0.37–0.47 seconds after the release cue. That interval can include my own reaction time. X1 had one low frame in both methods at 6.539 s. I can’t infer a sustained close from a single reading.

### My decision

**I’m keeping 2D as the baseline and leaving the gripper disconnected.** I needed eight eligible trials, at least two per pose and at least two tilted holds with usable angles above 30°. I got five eligible trials, no eligible tilted poses and no usable above-threshold hold. The advantage of 3D remains unresolved.

Next I’d record a slow open-hand tilt and plot each fingertip’s projected length alongside its estimated 3D length. I’d mark the instant each finger drops below the existing cutoff and compare that with a side view of the hand. I’d test any revised visibility check on fresh holds before changing the controller.

This was a single-person experiment with self-reported movements and no independent angle or touch sensor. Both measurements depended on the same tracker. No simulated or physical jaw moved.

### Evidence and references

[Previous journal](../11.5-recovery/Journal-11.5.md) · [MediaPipe hand landmark output](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python) · [Original geometry checks](../09.5-gestures/signals05.py) · [Predictions](Predictions.md) · [Protocol](Start.md) · [Schedule](Schedule.csv) · [Phase timing](Phases.csv)

[Recorder](lab116.py) · [Offline analysis](analysis116.py) · [Synthetic recorder test](test116.py) · [Measurement checks](results/MeasurementChecks.txt) · [Plot code](plots116.py)

[Attempts](runs/20261229-142005-525090/Attempts.csv) · [Settings](runs/20261229-142005-525090/Settings.json) · [Calibration](runs/20261229-142005-525090/Calibration.json) · [Markers](runs/20261229-142005-525090/Markers.csv) · [Frames](runs/20261229-142005-525090/Frames.csv) · [Landmarks](runs/20261229-142005-525090/Landmarks.csv.gz)

[Endpoints](results/20261229-142005-525090/Endpoints.csv) · [Paired measurements](results/20261229-142005-525090/Features.csv) · [Visibility](results/20261229-142005-525090/Visibility.csv) · [Trial scores](results/20261229-142005-525090/Trials.csv) · [Low readings](results/20261229-142005-525090/LowReadings.csv)
