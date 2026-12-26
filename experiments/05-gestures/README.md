# 05 · Can I reach without closing the gripper?

In [the first test](../README.md#01--can-palm-width-separate-a-turn-from-a-step-back) I got nearly the same palm width by turning my hand and by moving it back. This time I used palm height. I measured from my wrist to the base of my middle finger.

At 40 cm that line measured [124.41 pixels](calibration.csv). On trial 8 it shrank to 69.27 pixels as I tipped my fingers toward the lens. My code treated the whole change as distance.

```
40 cm × 124.41 / 69.27 = 71.84 cm
```

![Estimated distance and gripper opening over five seconds](trial8.png)

At 2.40 s the opening hit zero. By 2.54 s it was back up to 25.45%, but the gripper still read closed. The shaded band shows why. I close at 20% and release at 35%. Between them I keep the previous state. Gaps are frames where the tracker withheld the measurements.

[Trial 8 samples](trial8.csv) · [Plot script](../../tools/plot_trial8.py)

I used the same palm height to scale the gap between my thumb and index finger. Both measurements changed during the tilt. I didn’t independently track the position of my hand, so I can’t tell how much of that 31.84 cm jump came from actual movement.

## What worked

| Test | Result |
|---|---|
| [Upright palm at 30, 40 and 50 cm](depth.csv) | 30/30 correct zones. Mean absolute error was 1.82 cm. All ten 50 cm estimates came up short. |
| [Tilt in the camera image](tilt.csv) | 12/12 nonzero angles had the right sign. Mean absolute error across 15 holds was 5.25° against the requested angles. |
| [Pinch and release](pinch.csv) | 19/20 complete cycles. Cycle 2 ended before the tracker registered a release. |
| [Other movements](interference.csv) | Four of 12 trials triggered a close. All three fingertip tilts and one fist. Trial 3 triggered twice. Removing my hand cleared both readings three times out of three. |

I restarted the interference test after two attempts and kept the calibration. The table uses the complete retry. Some trials lost tracking partway through. I counted false closes even if the rest of the trial failed the geometry check.

The [dashboard log](timing.csv) covers 13,506 updates in 14 minutes and 4 seconds during the distance, tilt and pinch tests. That’s 16 FPS against my target of 25. I skipped the separate endurance run.

I’m keeping reach, tilt and grip on screen as measurements. Only X and Y can steer the cursor. I still need a way to measure forearm roll and a better way to tell a pinch from a change in palm angle.

## Repeat the test

Use the [Mac setup](../../README.md#try-the-cursor), then run `python gesture_lab.py`. Keep the laptop still and measure from the lens to the center of your palm. I used my right hand.

1. At 40 cm, tap **Space** for each two-second hold. Do three open palms, then three pinches with the other fingers extended.
2. Press **D** for distance or **A** for tilt. Match the prompt, tap **Space** and hold for two seconds. The distance cutoffs are 35 and 45 cm. Positive tilt points right in the mirrored preview.
3. Press **G** for pinch cycles. Start open, tap **Space**, then follow the prompts to pinch and reopen.
4. Press **I** for the interference test. Start open, tap **Space** and wait for the movement prompt. Keep the pose until the trial ends.
5. Press **Q** to save the report and plots. Local runs go in `gesture-runs/`. **S** saves a camera screenshot.

You can leave XY paused throughout. The optional **X** toggle uses your own cursor calibration saved as `04b-reference.csv` in the repository root.
