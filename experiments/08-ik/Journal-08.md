# Synapse Journal 08

## Can I find joint angles that put the gripper where I want it?

**Active engineering time** · 4 hours, including documentation.

**Setup** · M1 Pro MacBook Pro, 16 GB RAM, Python 3.12.15, NumPy 2.5.5, MuJoCo 4.2.0 and Matplotlib 3.11.2. I used the Menagerie SO-101 model, revision 0b8773a, and the gripperframe reference from Entry 07. XYZ is in world millimetres. The solver uses radians internally and reports angles in degrees.

### Opening observation

My first attempt at target 1543 missed by **200.56 mm**. My second attempt was even worse at **242.96 mm**. On the third attempt, the error dropped to **0.052 mm** in ten updates.

I hadn’t moved the target or changed the calculation. I’d changed the joint angles where the search started. I knew from Entry 07 that the point was reachable, so this was a useful way to see how a solver could give up on a perfectly good target.

[Inspect target 1543 and the other 29 verified poses](results/Explore.html)

### Before I ran the solver

I expected the 30 independent targets to be the hardest test. Near a joint limit, the correction might point beyond the available range. I thought a different starting pose could help. I also expected several combinations of five angles to reach one XYZ position and thought the previous pose would save work on the short pan sweep.

![P2 error vector and first pan correction](results/01-Error.png)

*Figure 1 · In the top view, positive pan swings the tool toward negative Y. The enlarged view shows the error arrow from the current point to practice target P2.*

### From forward to inverse kinematics

In Entry 07, I supplied angles and calculated where the tool would be. This time I started with a desired point. I used the same forward calculation repeatedly to check whether each change in my proposed angles brought the tool closer.

For P2, I subtracted the settled neutral point from the target.

    Target     (390.019, −31.708, 245.997) mm
    Neutral    (391.446,  −0.979, 245.997) mm
    Difference ( −1.427, −30.728,   0.000) mm

Using the unrounded coordinates, the starting distance was **30.761 mm**. Most of the correction needed to be along negative Y.

I nudged each angle by 0.0001 radians in both directions and divided the resulting change in XYZ by the actual angular interval. At a joint limit I shortened the interval to stay inside the model. Those five columns make up the 3 × 5 Jacobian, J.

The pan column at neutral was approximately (−0.979, −352.610, 0) mm/rad. A small positive pan should reduce Y. For 0.1°, I predicted a Y change of −352.610 × π/1800 = **−0.6154 mm**. The first P2 correction increased pan by 4.983° while adjusting the other joints. That brought the remaining error down to 1.325 mm.

| Pan change | Predicted XYZ change (mm) | Forward calculation (mm) | Difference (mm) |
|---|---|---|---:|
| 0.1° | (−0.00171, −0.61542, 0) | (−0.00225, −0.61542, 0) | 0.000537 |
| 10° | (−0.171, −61.542, 0) | (−5.527, −61.215, 0) | 5.366 |

At 10°, most of the discrepancy was in X. The tool follows an arc while a single Jacobian predicts motion along the tangent. That’s why I recalculated J after each accepted change.

I used damped least squares. With three position coordinates and five adjustable joints, the Jacobian has no ordinary inverse. I solved a smaller system and used damping to discourage large corrections.

    e = target − current position
    (J Jᵀ + λ² I) y = e
    Δq = Jᵀ y

I tested λ = 10 and 20 mm/rad on the four practice points. Both took 0, 2, 2 and 4 updates respectively. The lower damping gave smaller errors on P2 and P3, while 20 worked better on P4. I kept the original value of 10. P1 started at the goal and required no update.

![Convergence at practice target P4](results/02-Practice.png)

*Figure 2 · At P4 the error fell from 76.38 to 0.15 mm in four accepted updates with λ = 10 mm/rad.*

I capped the largest joint correction at 5° by scaling the whole vector. I tried the full step, then half, a quarter and an eighth, clipping proposals to the joint limits. I accepted the first step that reduced error by more than 0.000001 mm. Each attempt stopped at 1 mm, at a contact goal, when improvement stalled or after 100 accepted updates. I retained the closest verified pose without reported contact.

### Did I reach the 30 saved targets?

I froze those settings before scoring. My inputs were the sample IDs and XYZ coordinates from Entry 07. I kept the generating angles hidden. Every request began at neutral. If it missed the 1 mm internal goal, I tried up to four additional starting poses, always in the same order. I chose the first four poses with no reported contacts from a pool of 100 generated with seed 8 inside 80% of the signed joint limits.

MuJoCo checked each proposed endpoint by setting its joint positions and refreshing the geometry. A hit required a finite pose within the joint limits, no reported contact and a 3D position error of at most 10 mm. I included all 30 errors in the mean. If no candidate qualified for output, the neutral hold would count as a miss.

| Method | Hits | Mean (mm) | Median (mm) | Maximum (mm) | Worst ID |
|---|---:|---:|---:|---:|---:|
| Neutral only | 27/30 | 15.748 | 0.319 | 200.558 | 1543 |
| With fallback starts | 30/30 | 0.319 | 0.304 | 0.672 | 2064 |

![Requested positions and verified results](results/03-Targets.png)

*Figure 3 · Each circle is a request and each cross is a verified result. At this scale the connecting lines are almost invisible. Even the largest final error, at target 2064, was under 0.7 mm.*

![All 30 target errors](results/04-Errors.png)

*Figure 4 · The log scale shows the three large neutral misses alongside the submillimetre results. The orange line marks the 10 mm scoring limit.*

Neutral alone achieved the required hit count but missed the mean-error goal. Just three targets accounted for the difference.

| Target | Neutral error (mm) | Selected start | Final error (mm) |
|---|---:|---:|---:|
| 714 | 76.651 | 2 | 0.425 |
| 1115 | 186.722 | 2 | 0.563 |
| 1543 | 200.558 | 3 | 0.052 |

Target 1543 was at (−193.644, −24.450, 325.625) mm. The first search used 100 updates and ended at the positive pan limit near +110°. The second stalled after 35 updates at the opposite pan limit. The third finished near −8.83° of pan. Its verified point was (−193.604, −24.456, 325.592) mm.

Across 34 attempts, the solver clipped **246 proposals** before evaluation. Zero invalid states reached the model. No logged search pose was rejected for contact, and no selected endpoint had a reported contact. That leaves contact rejection untested by these 30 requests. The largest disagreement between my forward calculation and MuJoCo was 2.55 × 10⁻¹³ mm. Both calculations share the same model geometry.

Median request time was **10.89 ms** and the 95th percentile was **67.62 ms**. These offline measurements include retries and verification. They exclude camera processing, plotting and file writes.

### What happened outside the workspace?

I needed a way to distinguish a search that got stuck from a point the arm couldn’t possibly reach. Each fixed offset keeps its length when rotated. The triangle inequality gives an upper bound on the distance from the world origin by adding those lengths.

**0 + 73.49789 + 64.77522 + 116.00002 + 135.00019 + 63.72456 + 98.85826 ≈ 551.856 mm**

Entry 07’s 479.37 mm was the largest horizontal radius in a sample. The new bound applies in three dimensions. A target inside it can still be blocked by contact or joint limits.

I tested (1000, 0, 0), (0, −1000, 0) and (0, 0, 1000) mm. All three returned **outside_bound** with zero updates and zero joint change. The held point remained (391.446, −0.979, 245.997) mm.

### Does a smooth target produce smooth joint changes?

I ran the same 41 points in order twice. Each point had one attempt. I compared each accepted output with the previous output, regardless of where the search started. If a candidate missed, the previous output would stay in place.

| Initial guess | Hits | Max jump (°) | Jumps above 5° | Median updates | Return gap (mm) |
|---|---:|---:|---:|---:|---:|
| Neutral | 41/41 | 1.0057 | 0 | 2 | 0.000 |
| Previous accepted pose | 41/41 | 0.9990 | 0 | 1 | 0.054 |

![Continuity of both passes](results/05-Path.png)

*Figure 5 · The upper plot compares output changes with the 5° review line. The lower plot enlarges the differences around 1°. Neither pass required a hold.*

The previous-pose pass halved the median update count. Both passes stayed close to a 1° maximum change. The neutral pass returned to exactly the starting angles. On the previous-pose pass the largest first-to-last difference was 0.0281° at shoulder lift. The final point was 0.054 mm from the starting point, within my stopping tolerance.

I also tried the neutral practice target with two initial wrist rolls offset by ±30°. The final rolls were −29.97° and +29.97°, yet both tool points were within 0.062 mm of the target. That matters for Synapse. The gripper could reach an object with its jaws facing the wrong way.

### Requirements and decision

| Test | Goal | Observed | Decision |
|---|---|---|---|
| Saved targets | ≥27/30 within 10 mm, no endpoint contact | 30/30, zero contacts | Passed |
| Mean over all 30 | ≤10 mm | 0.319 mm | Passed |
| Joint limit violations | 0 | 0 | Passed |
| Impossible requests | 3/3 rejected, no pose change | 3/3, zero updates | Passed |
| Previous-pose continuity | 41/41, maximum jump ≤5° | 41/41, 0.9990° | Passed |

For Entry 09 I’ll start each nearby request from the last accepted pose. If a request exceeds the reach bound or fails verification, I’ll hold the previous output. I’ll reserve fallback starts for recovery and check any resulting jump before accepting a new configuration.

The 5° cap inside the solver limits a single numerical update. A whole search can take many updates, so I still need a separate check between outputs. I’ll keep intermediate guesses out of the motion controller. The 41 targets had no timing specification, and I haven’t checked clearance along the motion between endpoints.

I controlled XYZ only. Wrist roll remained free and the jaw stayed at zero. The next simulation needs to address how camera targets translate into motion. Wrist orientation, pinch control and physical accuracy remain open questions.

### References and evidence

[Solver](lab08.py) · [Frozen parameters](results/Parameters.json) · [Starts](results/Starts.csv) · [Jacobian](results/Jacobian.csv) · [Linearization](results/Linearization.csv) · [Practice](results/Practice.csv) · [Wrist-roll comparison](results/PracticeBranches.csv)

[First scored results](results/Results.csv) · [Attempts](results/Attempts.csv) · [Iteration trace](results/Trace.csv) · [Outside requests](results/Outside.csv) · [Path outputs](results/Continuity.csv) · [Path summary](results/PathSummary.csv) · [Interactive endpoint viewer](results/Explore.html)

The assignment’s reading list includes [Modern Robotics on numerical IK](https://modernrobotics.northwestern.edu/nu-gm-book-resource/6-2-numerical-inverse-kinematics-part-1-of-2/), [Buss on damped least squares](https://www.cs.cmu.edu/~15464-s13/lectures/lecture6/iksurvey.pdf) and [MuJoCo simulation state](https://mujoco.readthedocs.io/en/stable/programming/simulation.html). The [SO-101 Menagerie model](https://github.com/google-deepmind/mujoco_menagerie/tree/0b8773ab17a2472e819ac366cd9f73d4df352435/robotstudio_so101) retains its original credits and license.
