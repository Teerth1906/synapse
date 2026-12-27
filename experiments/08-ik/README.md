# 08 · Finding the joint angles

I picked 30 points from [the workspace map](../07-kinematics/README.md) and gave the solver just their XYZ coordinates. I kept the angles that produced those points out of the test.

[Download the interactive viewer](https://raw.githubusercontent.com/Teerth1906/synapse/main/experiments/08-ik/results/Explore.html) and open the saved HTML file in a browser. It works offline and opens on target 1543. Each image shows the final pose for one target.

## Why I tried 1543 three times

I knew the arm could reach this point because I’d already seen it there in the simulation. On the first try the base turned all the way to one limit. On the second it went to the other limit. Both times the gripper ended up more than 20 cm away.

| Starting pose | Updates | Final pan | Distance from target |
|---|---:|---:|---:|
| Neutral | 100 | +110° | 200.558 mm |
| Second | 35 | −110° | 242.958 mm |
| Third | 10 | −8.83° | 0.052 mm |

[Starting angles](results/Starts.csv) · [Every attempt](results/Attempts.csv) · [Candidate angles at each update](results/Trace.csv)

I used damped least squares to adjust five joints while keeping the jaw at zero. I stopped searching at 1 mm and scored each verified endpoint against a 10 mm tolerance. Starting from neutral worked for 27 points. Allowing up to four other starting poses brought the mean error across all 30 down from 15.748 to 0.319 mm.

## What happens when the target moves?

For a sequence of 41 nearby points, I tried starting each search from the last accepted pose. The median dropped from two updates to one. Both passes reached all 41 points.

![Joint changes along the same 41 targets, starting from neutral or the last accepted pose](results/05-Path.png)

I also tried reaching the same point with the wrist tilted in opposite directions. Both solutions came within 0.062 mm, with [almost 60° between the wrist roll angles](results/PracticeBranches.csv). I’ll need to control which way the jaws face before I can use this to pick something up.

[Journal 08](Journal-08.md) · [Target results](results/Results.csv) · [Continuity tests](results/PathSummary.csv) · [Out-of-reach requests](results/Outside.csv)

## Repeat the experiment

Use [the model and Python environment from Entry 06](../06-simulation/README.md#repeat-the-run). If you’re starting fresh, follow that setup through the package install. From the repository root on macOS, run

```sh
source experiments/06-simulation/.venv/bin/activate
cd experiments/08-ik
python bench.py
python lab08.py
run=$(ls -dt runs/2*/ | head -1)
python review.py "$run"
python viewer08.py "$run"
open "${run}Explore.html"
```

The last two commands are optional. Building the viewer needs an OpenGL context. New measurements go in `runs/`. The [original run](results/) keeps the timings from my MacBook. The solver tests static poses in MuJoCo. I haven’t checked the motion between them.
