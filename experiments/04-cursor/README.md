# Steering a cursor with one hand

## 04 · The first 27 targets

The [original controller](../../cursor_lab.py) maps the average of five palm landmarks to a square spanning −100 to +100 on each axis. At five [calibration positions](Calibration.csv), it takes the median of the last second of a two-second hold. Each direction gets its own scale. Moving up by one camera pixel shifted my dot 1.13 units. Moving right by one pixel shifted it just 0.44.

After nine practice targets, I tried each of nine positions three times. A hit meant staying within ten units of the center for half a second. I made [27/27](Targets.csv), with a mean endpoint error of 3.70 units. Those are screen-space controls. I haven’t mapped them to the arm’s reach.

![Path and distance for the slowest successful trial](trial26.png)

[Trial 26](trial26.csv) started 206.65 units from the upper-right target. When scoring started, the gap was 96.54. The target had been visible during preparation. That gave me time to start moving.

| Clock, including the final hold | Mean over 27 hits | Trial 26 |
|---|---:|---:|
| Original score | 1.27 s | 2.24 s |
| First to last logged frame | 1.84 s | 2.81 s |

The [reconstructed intervals](timing-review.csv) help explain the difference. Neither clock records the instant the monitor refreshed.

### Why the dot still uses raw position

I replayed three stationary holds and five horizontal moves through two [exponential smoothers](Stability.csv). At α = 0.5, median RMS jitter fell 5.77% and the median center crossing came 32 ms later. At α = 0.2, the reduction was 15.29% with 101 ms of added delay. I wanted at least 30% less jitter for at most 100 ms.

The [60-second run](performance.csv) returned a position for all 1,440 frames, but the full loop ran at **23.98 FPS** against a goal of 25. The [first boundary run](attempts.csv) lost tracking at the lower-right corner. The second reached all eight limits.

## 04.5 · Fixing the clock and the restart

The [first loss test](Checks.csv) passed 5 of 10 attempts. Four early Space presses got through because the test checked the wait after the controller had already resumed. Once, I paused before removing my hand.

The [revised controller](../../cursor_04b.py) hides the target during preparation and logs the call to display it. After a loss it waits for two seconds of valid input and checks alignment before accepting a restart.

- **Simulated inputs** — [Ten recovery sequences and 27 target presentations](../../tests/test_04b.py) passed.
- **Webcam retest** — [Three of seven scored attempts](recovery/attempts.csv) completed the full procedure. Four ended with a manual pause before hand loss. The session ended during attempt eight. [Six key events](recovery/blocked.csv) were blocked, including repeats. The [audit](recovery/audit.csv) recorded zero automatic restarts and zero cursor movements while paused.

Next I need a full ten-trial recovery run and a fresh speed measurement. The revised timing has only been checked with simulated targets so far.

### Repeat the tests

Follow the [Mac setup](../../README.md#try-the-cursor) and run `python cursor_04b.py`. After calibration, align the ring and dot and press Space.

| Key | Test |
|---|---|
| P / T | Practice / scored targets |
| L | Move away from center, remove your hand without pressing Space, return away from the dot, wait for the alignment prompt, then align and tap Space |
| V | Move continuously for 60 seconds to profile the loop |
| R / Q | Recalibrate between runs / quit |

Results go to `cursor-runs-04B/`. The original `python cursor_lab.py` writes to `cursor-runs/` and retains the early target reveal for comparison. In the original version, **S** saves the camera view locally.
