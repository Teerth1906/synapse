# Synapse Journal 10

## How much delay would I trade for a steadier gripper?

**Active engineering time** · 4 hours, including documentation.

**Setup** · M1 Pro MacBook Pro, built-in webcam at 640 × 480, Python 3.12.14, NumPy 2.5.5, MediaPipe 1.5.0 and MuJoCo 4.2.0. I reused the Entry 09 calibration. The intended posture was an open right palm facing the lens about 40 cm away. I didn’t record exact distance, elbow support or lighting.

### Opening observation

My left hold got worse with both filters. The raw signal varied by **1.955 mm RMS**. Averaging five readings raised that to **2.034 mm**. I expected the moving average to help most where the movement was largest, so I went back to the first second of that hold.

### Where I measured the movement

In Entry 09 I measured 0.594 mm of variation at the simulated tool after the motion limiter and inverse solver. This time I measured the position my palm requested before either step. I averaged landmarks 0, 5, 9, 13 and 17, applied the saved calibration and limited both normalized coordinates to ±100. Each unit of horizontal motion changed Y by 0.40 mm. Each vertical unit changed Z by 0.35 mm.

![Measurement point and three filter paths](figures/01-Flow.png)

*Figure 1 · I recorded one stream of YZ requests and replayed it through all three methods. The simulated arm stayed paused throughout capture, with zero accepted motion updates.*

A change here could come from my hand moving, the tracker shifting a landmark or both. I used a fresh raw baseline at each position so I could compare each filter with exactly the same movement.

### What I expected

I expected a trailing five-sample moving average (MA5) to give me the steadiest signal and a time-weighted exponential moving average (EMA) to respond faster. I doubted either could reject a sustained false pinch.

Before scoring, I required a median jitter reduction of at least 50% across five holds with no hold getting worse. I also required a median added delay of at most 80 ms across at least ten paired reaches and no missed crossings. At roughly 15 Hz, 80 ms allows just over one frame of additional delay.

### How I compared the filters

MA5 averaged the current reading and up to four consecutive earlier readings. EMA used the time since the last reading to set the weight of the new sample.

**α = 1 − exp(−Δt / 0.080)**

At the start of H1, the first two Y readings were −0.414 and −0.210 mm, separated by 65.89 ms. That gave α ≈ 0.561. My next estimate was −0.414 + 0.561 × (−0.210 + 0.414) ≈ **−0.300 mm**.

I tested both methods before scoring. A constant input stayed constant. A 30 mm step at 15 Hz gave MA5 outputs of 6, 12, 18, 24 and 30 mm. EMA started at 16.96 mm. A blank, a nonfinite value and a 200 ms gap each cleared the history. Changing a future input left earlier outputs unchanged.

### Could I hold still?

I recorded 13 seconds per hold. The first two seconds warmed up the filters, the next ten counted toward the score and the last second was spare. For each trace I measured the RMS distance of the YZ points from their own mean. This includes slow drift.

| Position | Valid / total | Raw RMS (mm) | MA5 (mm) | EMA (mm) | MA5 reduction | EMA reduction |
|---|---:|---:|---:|---:|---:|---:|
| Center | 150/150 | 0.449 | 0.420 | 0.429 | 6.58% | 4.49% |
| Right | 151/151 | 1.015 | 0.986 | 0.995 | 2.87% | 1.94% |
| Left | 150/150 | 1.955 | 2.034 | 1.983 | −4.04% | −1.42% |
| Up | 149/149 | 1.490 | 1.559 | 1.509 | −4.62% | −1.31% |
| Down | 150/150 | 0.450 | 0.434 | 0.439 | 3.71% | 2.61% |

![Jitter comparison](figures/02-Jitter.png)

*Figure 2 · Center gave the largest percentage improvement. MA5 reduced variation by 100 × (1 − 0.419866 / 0.449433) = 6.58%. Negative reductions mean variation increased.*

All 750 scored readings qualified on the first attempt. There were no resets inside the scoring windows. The longest gap was 87.15 ms, below the 150 ms limit. My raw mean positions were 0.41 to 1.23 mm from the intended targets, comfortably within 8 mm.

![Vertical drift during the left and upper holds](figures/05-Drift.png)

*Figure 3 · The shaded area is the end of warm-up. During the left hold, mean Z rose from 240.19 to 245.46 mm between the first and last 15 scored readings.*

I had aimed left, but much of the movement was vertical. The shift of **5.28 mm** took long enough that both filters followed it. MA5 also carried lower readings into the scoring window. Smoothing the short fluctuations didn’t keep the average position from moving. I can’t separate my own posture changes from tracking drift using these logs alone.

### What did it cost in response time?

I replayed all 12 reaches from Entry 09 using the original palm goals and controller timestamps. I kept the history running across cues, including at least one second before each cue. I counted the first sample past halfway only if the next sample confirmed it. Halfway was 15 mm horizontally and 12.5 mm vertically.

| Method | Paired reaches | Median added delay | Maximum | Missed crossings |
|---|---:|---:|---:|---:|
| MA5 | 12/12 | 135.88 ms | 206.55 ms | 0 |
| EMA | 12/12 | 66.84 ms | 78.52 ms | 0 |

![Trial 8 crossing times](figures/03-Trial8.png)

*Figure 4 · In Trial 8, raw and EMA crossed 12.5 mm at 1.119 s. MA5 crossed at 1.183 s. The dots mark the first sample of each confirmed crossing.*

The raw signal reached 15.25 mm, then slipped back to 11.13 mm before I continued downward. The first crossing still counted under the rule I had chosen. Raw and EMA crossed on the same frame in Trials 8 and 9. A delay shorter than a frame can disappear in that comparison. I excluded no trials and saw no negative delays.

This replay measures added filter delay. I still need external footage to measure the full time from moving my hand to seeing the arm respond.

### Did smoothing change the false pinch?

I replayed five intentional pinches and twelve interference trials from Entry 09.5. The raw state calculation matched every logged state. Opening at or below 20% meant closed, and 35% or above meant released. I cleared the state whenever a reading was invalid.

![Finger tilt replay](figures/04-Pinch.png)

*Figure 5 · In I1 both filtered signals crossed the 20% threshold. Gray marks missing measurements. Only 33 of 60 action samples were usable.*

Raw requests gave four clean cycles out of five. Both filters removed the extra early close in G3 and produced five clean cycles. Entry 09.5’s original 5/5 result measured the rate-limited simulated jaw. Here I was examining what my hand requested.

All three methods still triggered a false close in **I1 and I9**. Only seven of the twelve interference trials had at least 50% valid coverage. I9 fell below that cutoff, so one of seven evaluable trials had a false close. The filters helped with a brief extra transition but didn’t solve the fingertip-tilt problem.

### My decision

**I’ll keep the raw YZ signal for now.** MA5 reduced jitter by a median of 2.87% and missed the response target. EMA passed the delay target but reduced jitter by only 1.94%. Both made the left and upper holds worse. Neither earned a live controller test under the rules I set.

I’d repeat the left and upper holds with documented elbow support and a longer settling period to see how much variation comes from posture. For pinch, I’ll collect fresh landmarks so I can compare palm orientation during deliberate pinches and fingertip tilts. I’ll keep grip, roll and reach separate. Live grip recovery, external latency and physical validation remain open.

### Evidence and references

[Predictions and rules](Predictions.md) · [Filter code](analysis10.py) · [Verification](verify10.py) · [Dry checks](results/Checks.txt) · [Marked holds](results/Holds.csv) · [Jitter](results/Jitter.csv) · [Delay](results/Delay.csv) · [Pinch replay](results/Pinch.csv) · [Filtered samples](results/Filtered.csv)

The capture used the project’s Entry 09 landmark preview and calibration. The replays used [Entry 09 cue times](inputs/09/Targets.csv) and [Entry 09.5 opening signals](inputs/095/Frames.csv). I performed the five holds.
