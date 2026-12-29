# Synapse Journal 11.5

## Can I stop a false pinch without losing the next real one?

**Active engineering time** · 2 hours 30 minutes.

**Setup** · M1 Pro MacBook Pro, camera 0 at 640 × 480, OpenCV and MediaPipe. I used my right hand at a nominal 40 cm with the on-screen palm-height estimate. I didn’t independently measure distance or log lighting and elbow support.

### Opening observation

At **4.701 seconds** in R1, the instruction still said **SHOW OPEN**. The pinch cue was 1.299 seconds away. On frame 1056, the tracker estimated a 0% opening and a palm angle of 17.30°. Both rules classified my hand as CLOSED.

I went back through the tilt just before it. The largest usable angle was only 10.56°. My new rule was waiting for a reason to take away permission to close, and it never got one. Both rules reopened at 5.236 seconds, then closed again at 6.736 seconds during the intended pinch. That second close was on time, but the extra close had already spoiled the cycle.

### Why I added a memory of the last block

In Entry 11, only 31.64 ms separated the frame that blocked T01 from the false close that followed. Rule B could accept a pinch on the first valid frame back inside 30°. I wanted Rule C to see my hand reopen before accepting a new close.

Both rules close at an estimated opening of 20% or less and release at 35% or more. In between, they retain their previous grip decision. Rule C starts without permission. An angle above 30° clears permission, as does an invalid measurement. To get permission back, I have to show at least 35% opening for 100 ms or longer across at least three valid samples. A gap over 75 ms restarts an unfinished opening sequence. Invalid geometry, missing orientation or a timing fault such as a gap above 150 ms produces UNKNOWN.

![How B and C regain permission](figures/01-States.png)

*Figure 1 · B can close immediately after a reset. C waits for a sustained open reading. I expected that wait to prevent one of two predicted tilt errors, but also to cost me one of the two immediate pinches.*

### How I checked the logic

I passed all 12 original checks and all 12 new test groups. On the old recording, I reproduced B’s decisions on 2,456 frames with zero mismatches. C waited through all 55 frames of the T01 false close and reopened at 4.604 s. Both rules closed on P01 at 2.669 s. All 60 action frames in T02 were UNKNOWN. I used T01 to design the rule, so I kept that replay separate from the fresh results.

For the fresh test I recorded three open and three pinched holds. The thumb–index gap divided by palm height was 1.133 open and 0.205 pinched. The median neutral angle deviation was 2.12°. I practiced both sequences, then restarted the scored block after four attempts. I kept those earlier attempts separately and reused the six accepted holds from session 20261229-112625-764421. I left the thresholds unchanged.

The restart recorded **10/10 attempts** over 72 seconds of cues. I checked 2,113 frames against the saved B decisions and found zero mismatches. I marked T1 and Q1 as movement mistakes. T2, T4, Q2 and R2 had too few usable frames in at least one phase. That left **4/10 paired trials** — P1, T3, P2 and R1. I required a Y response, at least 50% shared usable frames in every phase, samples within 150 ms of both phase boundaries and no gap over 150 ms. I still counted observed errors on excluded trials.

### Could I tip my fingers without closing?

| Trial | Usable TIP frames | Peak usable angle | B closed? | C closed? | Paired comparison |
|---|---|---|---|---|---|
| T1 | 60/60 | 29.44° | No | No | I marked N |
| T2 | 20/60 | 14.15° | No | No | 33.3% coverage |
| T3 | 54/60 | 23.80° | No | No | Eligible |
| T4 | 17/60 | 22.48° | No | No | 28.3% coverage |

Neither method closed during the four tilt-only attempts or their returns. Only T3 was eligible, and B made no error for C to prevent. **Confirmed preventions were 0/4.** No valid angle block occurred during any of the eight TIP cues, including the mixed gestures. Missing frames leave parts of those movements unobserved.

![T3 opening, angle and decisions on the same clock](figures/02-Trace.png)

*Figure 2 · T3 was the only eligible tilt-only trial. Gray marks unusable readings and yellow marks C waiting for an open hand. Both resets during TIP came from invalid geometry.*

After the second interruption, my qualifying samples arrived at 2.835974, 2.870108, 2.903351 and 2.936100 s. Four samples spanned **(2.936100 − 2.835974) × 1,000 = 100.126 ms**. C returned to OPEN on the fourth sample. That demonstrated recovery from invalid data. Recovery from a tilt block was still untested during the intended movement.

### What happened to the next real pinch?

I counted a clean cycle only when a paired trial started open, closed exactly once in the pinch window and stayed closed until a direct release in the final two seconds. The early-close column counts trials with an extra close before the intended cue.

| Gesture | Paired | Clean B / attempted | Clean C / attempted | Clean B and C among paired | Early B / C | Added delay |
|---|---|---|---|---|---|---|
| Ordinary | 2/2 | 1/2 | 1/2 | 1/2 | 0 / 0 | 0 ms |
| Immediate after tilt | 0/2 | 0/2 | 0/2 | N/A | 0 / 0 | N/A |
| Reopen first | 1/2 | 0/2 | 0/2 | 0/1 | 1 / 1 | N/A |

**P1 showed the opposite problem.** I wanted to pinch, and the opening estimate reached 0%. The estimated angle peaked at 37.56°. Both rules blocked 49 consecutive frames from 2.761 to 4.396 s. The original angle check was enough to miss this pinch. On P2 both rules closed at 2.634 s and released at 4.436 s.

![Immediate and open-first cues aligned at the end of TIP](figures/03-Return.png)

*Figure 3 · Rule C’s state aligned to the end of each tilt. The shaded interval is the requested pinch. Q trials end two seconds earlier than R trials. The short dark mark in Q2 came during the final return, after the pinch window.*

- **Q1** closed at 5.072 s under both rules. I marked this movement N. **Q2** had just 7/46 usable pinch frames and neither rule closed. C regained permission at 5.505 s after missing readings. Two angle-blocked frames occurred later during the return. C regained permission at 6.806 s. Neither Q trial established the cost of pinching immediately after a tilt block.
- **R1** produced the early close I described above. **R2** regained permission at 4.604 s after invalid readings, then both rules closed at 6.572 s. Only 17/58 tilt frames were usable, so I excluded it from the paired comparison.

P2 was my only jointly clean cycle. Median and maximum added classification delay were both **0 ms for one pair**. I observed no clean B cycle lost under C. I can’t infer a typical delay from one pair. The two seconds of SHOW OPEN were part of the instructions. Time from a qualifying TIP block to restored permission was unavailable for both Q and R.

### My decision

**I’m keeping the jaw disconnected.** The replay checks passed, but only four trials qualified. I needed two confirmed preventions and no early closes. I got zero preventions and one early close. C completed one of six intended cycles under the scoring rules, with only one timing pair against a minimum of four. Neither mixed gesture tested uninterrupted recovery after a TIP block.

I’d start the next session with a short practice that shows my estimated angle and whether the tracker can still measure my fingers. I’d check whether I can cross 30° with my thumb and index apart, then make an ordinary pinch while staying below 30°. I’d hide that feedback again for scoring. Lowering the threshold immediately could make the P1 problem worse.

I performed and labeled the movements myself. The recorder saved landmarks rather than video, so I can’t verify actual finger contact or the cause of the R1 reading. The experiment classified grip requests only. No simulated or physical jaw moved.

### Evidence and references


[Predictions](Predictions.md) · [Criteria](Start.md) · [Schedule](Schedule.csv) · [Cue timing](Phases.csv) · [Previous journal](../11-palm-angle/Journal-11.md)

[Recorder](lab115.py) · [Offline scoring](analysis115.py) · [Plots](plots115.py) · [Original checks](Checks.csv) · [New checks](results/StateChecks.csv) · [Historical replay](results/reference/Findings.md)

[Calibration and first attempts](runs/20261229-112625-764421/Attempts.csv) · [Restart](runs/20261229-113055-766013/Resume.json) · [Calibration](runs/20261229-113055-766013/Calibration.json) · [Settings](runs/20261229-113055-766013/Settings.json) · [Final attempts](runs/20261229-113055-766013/Attempts.csv) · [Frames](runs/20261229-113055-766013/Frames.csv) · [Landmarks](runs/20261229-113055-766013/Landmarks.csv.gz)

[Decisions](results/20261229-113055-766013/Decisions.csv) · [Replay discrepancies](results/20261229-113055-766013/Replay.csv) · [Coverage](results/20261229-113055-766013/PhaseCoverage.csv) · [Scores](results/20261229-113055-766013/Scoring.csv) · [Recovery](results/20261229-113055-766013/Recovery.csv)
