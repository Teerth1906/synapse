# Synapse Journal 11.7

## Can I tell when my fingers are curled and when they only look shorter?

**Active engineering time** · 1 hour, excluding breaks.

**Setup** · M1 Pro MacBook Pro, camera 0 at 640 × 480, OpenCV and MediaPipe. I used my right hand and aimed for 40 cm with the on-screen estimate before each trial. I didn’t independently measure that distance or log lighting and elbow support. I used the movement cues and my Y/N reports as labels. No side-view footage was reviewed.

### Opening observation

At **8.006 seconds into F2**, I was holding my wrist tipped with my middle, ring and little fingers curled. The 3D distance check counted **all three as straight**. The image and joint-angle checks counted zero.

I looked at the rest of the scoring second. The 3D check passed the hand in **30 out of 30 frames**. It did the same thing on F3, my second tipped curl. The measurement that handled every straight-finger tilt also let both tipped curls through.

### Why I revisited the extension check

In Entry 11.6, the original check rejected 145 of 150 frames in my tilted holds. When I pointed my fingers toward the lens, the wrist-to-tip distance in the image could shrink even if I kept my fingers straight. I needed to test two things together. Could I keep a straight hand visible during a tilt, and could I still reject a curled hand?

I added an upright curl and two tipped curls. For each, I folded my last three fingers toward my palm while keeping my thumb and index apart. On the pinch trials I kept those same three fingers extended. A PASS here means the extension check admits the hand. It tells me nothing about whether the thumb and index touched.

![Side views of an upright and tilted finger](figures/01-Finger.png)

*Figure 1 · Wrist 0, knuckle 9, middle joint 10, next joint 11 and fingertip 12. In this idealized side view the camera is to the right. The projected height shrinks even though the 3D length stays fixed and the middle joint stays straight.*

### How I compared three ways of measuring extension

I kept the old live rules unchanged. Offline, I gave each method the same three fingers and required two votes to pass.

- **M1 · Image ratio.** I divided the wrist-to-tip distance by the wrist-to-middle-knuckle distance in pixels. A finger counted as extended above 1.12.
- **M2 · 3D ratio.** I used the same calculation and cutoff with the tracker’s estimated 3D positions. I expected these distances to be less sensitive to the viewing angle.
- **M3 · Joint angle.** I measured the angle at the proximal interphalangeal joint, or PIP. For my middle finger I used the vectors from point 10 to points 9 and 11. I divided their dot product by the product of their lengths and took the inverse cosine. At least 150° counted as extended. The separate 30° line describes palm orientation.

For the middle finger on **F2 frame 9552**, the image ratio was 93.41 px ÷ 91.08 px ≈ **1.026**. The 3D ratio was 119.78 mm ÷ 85.10 mm ≈ **1.407**. The PIP angle was **118.35°**. Only M2 voted extended. A fingertip can still be far from the wrist when the finger bends.

I rebuilt the shared checks for tracking, finite coordinates, palm geometry, image boundaries, usable segment lengths, palm orientation availability and timing. I excluded missing or invalid measurements from all three methods together. I kept the 150 ms timing limit. I left the original extension vote out of this filter so it couldn’t eliminate every frame where a new method might help.

Ten software checks passed, including rigid rotation, scaling, boundary cases, missing points, broken segments, a timing gap and an old rejection with otherwise usable data. I reproduced all 4,261 logged extension counts in the new recording.

### What happened on the Entry 11.6 replay?

I reproduced the original 145 rejections out of 150 tilted hold frames. All 141 above 30° were rejected by M1. Among those 145 old rejections, M2 newly admitted **145**, M3 admitted **zero**, and none were unavailable. I had predicted about 105 and 115 newly admitted frames respectively.

The replay gave me a reason to test M2 on curls. I couldn’t call those 145 admissions correct because the same recording had motivated the change and I had no independent view of finger shape.

### What changed as I tipped my hand?

I completed six calibration holds, two practices and ten scored trials. I marked all ten Y. Each scored trial started open, then I made the requested shape at 2 s. From 4 to 7 s I either stayed upright or tipped slowly, held until 9 s and returned open. I scored the last second of the hold, from 8 to 9 s.

![Estimated palm angle, finger ratios, joint angles and shared availability on T1](figures/02-Sweep.png)

*Figure 2 · T1 was the first eligible open-hand tilt. All 150 frames from 4 to 9 seconds were available. The dashed lines mark 30°, 1.12 and 150°. Gold marks the scoring second.*

I looked for three consecutive rejections with no missing samples and at most 75 ms between readings. On T1, M3 first met that condition starting at **4.968 s and 17.38°**. M1 followed at **5.369 s and 14.93°**. The palm estimate briefly dipped as I moved. M2 never produced a three-frame rejection. The estimate later rose above 30°, but its median during the scoring second was only 25.68°.

Across all five extended tilt sweeps, tracking was continuous. On the **169 shared frames above 30°**, M1 passed 22, M2 passed 169 and M3 passed zero. Those frames belong to just five movements. I counted trials separately to avoid treating consecutive images as independent experiments.

### Did curled fingers get through?

All ten attempts qualified. Each scoring second needed a completed Y response, at least ten shared frames, at least 50% coverage, samples within 150 ms of both edges and no timing gap above 150 ms. All **287 recorded hold frames** passed the common checks. I called a hold PASS at 80% or more passing frames, REJECT at 20% or less, and UNCERTAIN in between.

| Fresh result | Image ratio | 3D ratio | Joint angle |
|---|---:|---:|---:|
| Front-facing extended holds accepted | 2/2 | 2/2 | 2/2 |
| Tipped extended holds accepted | 1/5 | 5/5 | 0/5 |
| Curled holds correctly rejected | 3/3 | 1/3 | 3/3 |
| Curled holds wrongly accepted | 0/3 | 2/3 | 0/3 |
| Uncertain holds | 0 | 0 | 0 |
| Correct / eligible and attempted | 6/10 | 8/10 | 5/10 |

![Pass percentages for all ten holds by method](figures/03-Trials.png)

*Figure 3 · Green cells match the instructed shape. Orange cells disagree. All ten trials are included. A low pass rate is desirable on F1, F2 and F3.*

All three methods rejected F1, my upright curl. M1 admitted just one isolated frame on F3. M2 admitted 60 of the 90 curl frames, all in two uninterrupted runs on F2 and F3. M3 admitted none. No curl hold was uncertain.

Only **T3** had a median estimated palm deviation above 30° during the scoring second, at 35.54°. The other four medians were T1 25.68°, X1 18.79°, T2 28.61° and X2 26.89°. I kept them all in the results.

### My decision

**I’m keeping M1 as the reference.** I had required three tipped extended holds above 30° and got one. M2 gained four correct tilted holds but lost F2 and F3, both previously correct. M3 was my predicted favorite, yet it lost X1 and rejected every tipped extended hold. Neither candidate met the rule for advancing to a larger comparison.

Next I’d repeat an open tilt and a curled tilt with a synchronized side camera. I’d compare the same visible finger at the start of the tilt, the first sustained rejection and the final hold. That would help me investigate whether the estimated joints bent while my actual fingers stayed straight. I’d keep the thresholds fixed for that comparison.

I performed and labeled the movements myself. All three methods relied on one webcam model. A usable landmark estimate can still be wrong. I can’t establish actual joint angles, fingertip contact or grasp reliability from this session. No simulated or physical jaw moved.

### Evidence and references

[Entry 11.6](../11.6-pinch/Journal-11.6.md) · [Plan](Start.md) · [Predictions](Predictions.md) · [Schedule](Schedule.csv) · [Phase timing](Phases.csv) · [MediaPipe landmark guide](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker?tab=Python) · [Original checks](../09.5-gestures/signals05.py)

[Recorder](lab117.py) · [Analysis](analysis117.py) · [Synthetic session](test117.py) · [Measurement tests](results/Tests.csv) · [Historical replay](results/reference/Reference.csv) · [Figure calculations](plots117.py)

[Attempts](runs/20261229-143658-061301/Attempts.csv) · [Calibration](runs/20261229-143658-061301/Calibration.json) · [Settings](runs/20261229-143658-061301/Settings.json) · [Markers](runs/20261229-143658-061301/Markers.csv) · [Frames](runs/20261229-143658-061301/Frames.csv) · [Landmarks](runs/20261229-143658-061301/Landmarks.csv.gz)

[Finger measurements](results/20261229-143658-061301/Fingers.csv) · [Frame comparison](results/20261229-143658-061301/Comparison.csv) · [Trial scores](results/20261229-143658-061301/TrialScores.csv) · [First sustained rejections](results/20261229-143658-061301/Onsets.csv) · [Curl results](results/20261229-143658-061301/Curls.csv) · [Summary](results/20261229-143658-061301/Summary.csv)
