# Synapse Journal 11

## Can I tip my fingers toward the camera without closing the gripper?

**Active engineering time** · 4 hours, excluding breaks.

**Setup** · M1 Pro MacBook Pro, camera 0 at 640 × 480, Python 3.12.14, MediaPipe 1.5.0, OpenCV 5.1.0 and NumPy 2.5.5. I used my right hand. I didn’t record lighting, camera angle or elbow support.

### Opening observation

For one frame, my new rule did exactly what I expected. At **2.636 seconds** into T01, I was tipping my fingertips toward the camera. The estimated palm angle reached **30.71°**, so the new rule blocked the grip signal. About 32 milliseconds later, the estimate fell to **21.36°** and the opening dropped to **14.47%**. Both methods called it a pinch.

The part I’d missed was the timing. The only frame that exceeded my angle limit came **before** the original rule asked to close. By the time I needed the protection, it was gone.

### Why I tried palm orientation

In Entry 10, both filters still produced false closes on I1 and I9. I9 had too few valid frames for a reliable comparison. I1 gave me a clue. The camera saw a 13.65 px gap between my thumb and index finger and a palm height of 74.83 px. Their ratio was 0.1824, close to my old pinched reference of 0.1642. Smoothing that measurement could still leave me with a convincing pinch signal.

I wanted to see whether the direction my palm faced could help distinguish a tilt from a deliberate pinch. I ran both rules on the same frames. The program recorded decisions only. It never moved a simulated or physical jaw.

![Measured pinch and tilt landmarks and a side view of the palm normal](figures/01-Geometry.png)

*Figure 1 · I reconstructed the first two views from recorded landmarks, mirrored like the preview. Orange connects thumb tip 4 and index tip 8. Wrist 0 and finger bases 5 and 17 define the palm plane. I used middle knuckle 9 to measure palm height. The side sketch shows how the perpendicular vector changes from n₀ to n when the palm tips. Its angle is illustrative.*

### How I measured the angle

I restarted after I misunderstood the cue order and distances. I kept the earlier attempts separate and reduced the original 40 trials to a **10-trial pilot**. The new run started with three open holds and three pinched holds at a nominal 40 cm, then two practice cues. All six calibration holds passed. I accepted all ten scored attempts without reporting a mistake.

The previous calibration helped guide my distance during setup. After recalibration the program estimated distance in centimetres as 40 × 110.20 divided by the current palm height in pixels. The estimate assumes a similar palm orientation, so I used it for positioning. I didn’t independently measure distance with a ruler.

**Rule A** used the image-plane ratio q = d(4, 8) / d(0, 9). My new pinched reference was 0.1926 and my open reference was 1.0698. I calculated opening as 100 × (q − 0.1926) / (1.0698 − 0.1926), limited to 0–100%. At 20% or below the rule closed. At 35% or above it reopened. Between them it kept its last decision. This gap between thresholds helps avoid rapid switching.

**Rule B** added an orientation check. I took the cross product of the 3D vectors from my wrist to landmarks 5 and 17 and divided it by its length. This gave me a unit vector perpendicular to the palm. I averaged the vectors from the open calibration holds and normalized the result to get my reference n₀. My median neutral deviation was 1.42°.

At frame 5439 of T01, n₀ ≈ (0.2277, 0.2545, −0.9399) and n ≈ (0.5205, 0.0446, −0.8527). Using the unrounded vectors, the angle was arccos(n · n₀) ≈ arccos(0.9313) ≈ **21.36°**. That’s the tracker’s estimate of palm orientation. I didn’t measure my actual wrist angle.

Above 30°, B returned BLOCKED and cleared its own previous decision. A missing palm normal left B UNKNOWN. Invalid hand geometry or a timing gap or processing age over 150 ms cleared both decisions. I counted an unknown frame separately from a deliberate block.

### Could I still pinch deliberately?

Each trial gave me two seconds open, two seconds for the action and two seconds to return open. A clean pinch needed one close during the action and one release during the return, with no interruptions between them. I required at least half the frames in each phase to be usable by both rules, complete phase coverage and no gap over 150 ms.

| Target | Estimated start by trial | Clean A | Clean B |
|---|---|---|---|
| 30 cm | P04 · 30.7 cm | 1/1 | 1/1 |
| 40 cm | P01 · 40.2, P02 · 40.5, P05 · 40.4 cm | 3/3 | 3/3 |
| 50 cm | P03 · 47.1 cm | 1/1 | 1/1 |
| Total | Five attempts | 5/5 | 5/5 |

Both rules closed on the same frame in all five cycles. Median and maximum added classification delay were **0 ms**. That comparison only tells me whether B waited for another frame. It doesn’t measure the time from my fingers moving to a motor responding. No pinch action frames were blocked.

### What happened when I tipped my hand?

![Aligned opening, angle and classification states during T01](figures/02-Trace.png)

*Figure 2 · The shaded region marks the tilt cue. At 2.636 s the opening was still 24.66%, above the close threshold. At 2.667 s both rules closed. They stayed closed for 55 consecutive frames and reopened at 4.503 s, half a second into the return. All 177 frames were usable.*

For a non-pinch cue I counted any close during the action or return as an error. For paired comparison I required at least 50% shared action coverage with no gap over 150 ms and a complete action interval. I kept every attempt in the totals. Neither rule closed before a cue.

| Motion | Evaluable | False close A | False close B | B blocked / unknown during action |
|---|---|---|---|---|
| Fingertips toward lens | 1/2 | 1/2 | 1/2 | T01 · 1/60 and 0/60. T02 · 0/60 and 60/60 |
| Pinky edge toward lens | 1/1 | 0/1 | 0/1 | 35/60 and 6/60 |
| Reach toward camera | 1/1 | 0/1 | 0/1 | 0/60 and 0/60 |
| Relaxed fist | 0/1 | 0/1 | 0/1 | 0/54 and 37/54 |

**T02 was inconclusive.** The tracker returned a palm normal in all 60 action frames, but the image showed fewer than two extended fingers among my middle, ring and little fingers in every frame. The geometry check rejected all 60 before the grip rules could decide. The same check left only 17 of 54 usable frames during the fist. I can’t tell from the logs alone how much came from finger posture versus projection.

On S01 the angle check blocked 35 frames, but A never tried to close. Across the three evaluable non-pinch trials, both rules made the same one error. I found **zero confirmed angle-based rejections** and zero errors unique to B.

![Attempt and outcome counts by gesture for both rules](figures/03-Comparison.png)

*Figure 3 · The top row counts successful pinch cycles. The remaining rows count unintended closes. Pale bars include every attempt. The right column shows why I can’t count a quiet fist or the second tilt as a successful rejection.*

Across 60 seconds of scored cues, I recorded 1,766 frames, or 29.43 frames per second. Both methods had usable inputs on 1,615 frames, or **26.92 usable frames per second**. That average hides the entire two-second gap in T02. All 12 synthetic checks passed. Replaying all 2,456 frames, including calibration and practice, reproduced every recorded decision.

### My decision

**I’m keeping the jaw disconnected.** My original plan required zero false closes and at least two confirmed tilt rejections. B still closed on T01 and prevented none. The shorter pilot also couldn’t establish the original targets of 19 clean pinches out of 20, 18 paired timing samples, eight evaluable tips and 14 evaluable non-fist trials out of 16.

I performed and labeled the gestures myself, and only one fingertip trial was evaluable. I can explain the recorded decisions, but I can’t verify physical finger contact from the saved landmarks alone. The recorder stored no webcam photos.

Next I’d test whether requiring a visible open hand after a block prevents the close I saw in T01. I’d also try a real pinch immediately after a tilt to measure how often that extra step gets in the way. I’d keep the original results unchanged and test the new rule on fresh movements.

### Evidence and references

[Pre-test predictions](Predictions.md) · [Original criteria](Start.md) · [Shortened schedule](results/20261227-210050-323454/Schedule.csv) · [Calibration](results/20261227-210050-323454/Calibration.json) · [Attempts](results/20261227-210050-323454/Attempts.csv)

[Frame log](results/20261227-210050-323454/Frames.csv) · [Landmarks](results/20261227-210050-323454/Landmarks.csv.gz) · [Checks](results/20261227-210050-323454/Checks.csv) · [Replay discrepancies](results/20261227-210050-323454/Replay.csv) · [Trial scores](results/20261227-210050-323454/Trials.csv) · [Coverage](results/20261227-210050-323454/Coverage.csv) · [Summary](results/20261227-210050-323454/Summary.csv)

[Recorder](lab11.py) · [Replay and scoring](analysis11.py) · [Figure calculations](figures11.py) · [Entry 10](../10-filtering/Journal-10.md) · [Measurement functions](../09.5-gestures/signals05.py)
