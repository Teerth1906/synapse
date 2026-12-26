# Synapse Journal 07

## Can I predict the gripper position from joint angles?

**Active engineering time** · 4 hours 30 minutes, including documentation.

**Setup** · M1 Pro MacBook Pro, 16 GB RAM, Python 3.12.15, NumPy 2.5.5, MuJoCo 4.2.0 and Matplotlib 3.11.2. I used the SO-101 in scene.xml and measured the gripperframe site in world coordinates. I calculated in metres and radians and reported positions in millimetres and angles in degrees.

### Opening observation

At the peak of the shoulder overshoot in Entry 06, my calculation placed the gripper **34.56 mm too high**. I changed just one thing. I gave the same calculation the six angles recorded at that instant instead of the angles I had commanded. It returned the recorded height of **123.99 mm**.

I already knew that the shoulder had swung past 15°. What I hadn’t worked out was how much clearance I would think I had if my controller relied on the command. An object 140 mm tall directly under the reference point would sit below my prediction and above the actual point.

### How I built the calculation

Forward kinematics starts with the angles of the joints and works out where the end of the arm is. I started with a flat arm so I could check the geometry without having to think about six motors at once.

The first link is 100 mm long and the second is 80 mm. If the shoulder turns through a and the elbow bends through b relative to the first link, the second link points at a + b in world coordinates.

**x = 100 cos(a) + 80 cos(a + b)**

**y = 100 sin(a) + 80 sin(a + b)**

For a = 30° and b = −60°, the second link points at −30°. The first link contributes 86.60 mm horizontally and 50 mm vertically. The second adds 69.28 mm horizontally and drops 40 mm. My prediction was **(155.88, 10.00) mm**. Using −60° directly would ignore the turn the elbow already inherited from the shoulder.

| Shoulder | Elbow | X (mm) | Y (mm) |
|---:|---:|---:|---:|
| 0° | 0° | 180.00 | 0.00 |
| 90° | 0° | 0.00 | 180.00 |
| 0° | 90° | 100.00 | 80.00 |
| 30° | −60° | 155.88 | 10.00 |

![Planar example and SO-101 axis diagram](results/01-Geometry.png)

*Figure 1 · The teaching arm on the left uses its own dimensions. The right panel projects the SO-101 joint origins onto the XZ plane at zero angles. The orange point marks the end of each calculation.*

For the SO-101, I followed the chain from the base through the shoulder, upper arm, lower arm, wrist and gripper to gripperframe. Each link has its own origin and axes. A 4 × 4 matrix stores the rotation in its upper-left block and the translation in its last column. The three columns of the rotation block describe the tool axes in the world frame once the chain is complete.

I started with the identity matrix. At every link I applied the fixed offset and orientation from Geometry.csv first, then the rotation around that hinge’s local Z axis.

    T = np.eye(4)
    for fixed, index in chain:
        T = T @ fixed
        if index is not None:
            T = T @ rot_z(q_rad[index])
    position_mm = T[:3, 3] * 1000

I checked the local joint axes, zero anchors and reference angles in the compiled model. A +90° test turned local +X into +Y. I also checked that the axes stayed perpendicular and unit length and that the rotation determinant stayed within 10⁻⁸ of +1.

The gripper body rotates with wrist roll. The moving jaw branches off that body, so its angle never enters the tool transform. At exactly zero angles I got **(391.3615, −0.9795, 246.3452) mm**, matching the pre-step position from Entry 06. The settled neutral height was slightly lower at 245.9970 mm.

### Did my prediction match the simulator?

I saved all 18 predictions before reading the replay reference. For the 12 new cases I assigned the joint positions directly and called mj_forward to refresh the geometry without advancing time. For the other six I used the coordinates saved during Entry 06. I scored each position against a 0.1 mm tolerance.

| Input | Within 0.1 mm | Mean error (mm) | Max error (mm) | Worst case |
|---|---:|---:|---:|---|
| Static checks | 12/12 | 5.920 × 10⁻¹⁴ | 1.302 × 10⁻¹³ | C9 |
| Entry 06 replay | 6/6 | 7.480 × 10⁻¹⁴ | 1.321 × 10⁻¹³ | Neutral |

For C9, my XYZ differences in millimetres were approximately (−1.137 × 10⁻¹³, 2.842 × 10⁻¹⁴, 5.684 × 10⁻¹⁴). Taking the square root of the sum of their squares gave **1.302 × 10⁻¹³ mm**. That’s the scale of floating-point rounding here. My code and MuJoCo share the same fixed geometry, so this tells me nothing about manufacturing tolerances.

C1 and C7 gave identical XYZ coordinates with the jaw at 0° and 60°. In Entry 06 the tool had moved 0.00127 mm during the powered jaw experiment. Here I fixed the other five angles exactly, which isolated the geometry of the jaw.

### What if I only know the command?

I entered the target angles (0°, 15°, 0°, 0°, 0°, 0°) once and compared that prediction against two moments in Trial 4. I kept these comparisons separate from the 18 checks.

| Trial 4 | Recorded Z (mm) | Measured-angle FK Z (mm) | Command FK Z (mm) | Signed Z error (mm) | 3D error (mm) |
|---|---:|---:|---:|---:|---:|
| Peak, 0.155 s | 123.990 | 123.990 | 158.552 | +34.561 | 34.642 |
| End, 2.000 s | 158.166 | 158.166 | 158.552 | +0.386 | 0.386 |

![Two height comparisons for Trial 4](results/02-Overshoot.png)

*Figure 2 · The teal dot sits inside the recorded circle at both times. The orange diamond marks the height predicted from the command. A positive error means I predicted too much height.*

The **34.18 mm** in Entry 06 measured the change between the recorded peak and endpoint heights. Here I compared the peak with the ideal commanded pose. That pose was still 0.386 mm above the recorded endpoint, which explains why the two results differ.

### What part of the workspace did I sample?

Before sampling, I expected shoulder lift to change horizontal reach the most near zero. I defined reach as the distance from the world origin in the XY plane, √(X² + Y²). At −15° shoulder lift reduced that radius by **44.56 mm**. The largest change for pan was only 1.22 mm. Pan moved the tool a long way sideways in Entry 06 while keeping it at nearly the same radius.

I used NumPy’s default random generator with seed 7. I sampled each of the five arm angles uniformly between 90% of its signed limits and held the jaw at zero. In joint order that gave approximately ±99° for pan, ±90° for lift, ±87.15° for elbow flex, ±85.50° for wrist flex and −141.49° to +146.51° for roll.

All 3,000 configurations stayed inside the model limits. I kept every row and its contact geometry IDs. MuJoCo reported **no contact in 2,040 poses (68%)** and **contact in 960 poses (32%)**. Only the first group contributed to these bounds.

| Drawn | Included | X range (mm) | Y range (mm) | Z range (mm) | Max radius (mm) |
|---:|---:|---|---|---|---:|
| 500 | 354 | −241.66 to 456.73 | −423.76 to 417.01 | 8.87 to 523.55 | 461.30 |
| 3,000 | 2,040 | −308.65 to 478.76 | −433.98 to 419.02 | 7.05 to 526.57 | 479.37 |

![Top and side workspace projections](results/03-Workspace.png)

*Figure 3 · Teal points had no reported contact. Orange points had at least one. The cross marks the world origin, the diamond is settled neutral and the purple star marks sample 2865 in both views.*

[Explore all 3,000 poses in both views](results/Explore.html)

The farthest horizontal reach I found was **479.37 mm** at sample 2865. Its tool position was (478.76, 24.13, 99.45) mm. The six angles were (−3.83°, 76.66°, −71.53°, 1.98°, −21.60°, 0°). The top view shows how far the arm extended. The side view shows that the tool was still about 99 mm above the floor.

All six axis extremes changed as I increased the sample size. The largest radius grew by 18.08 mm using unrounded values. I can use this as a record of positions I found. I can’t assume that the corners of the box are reachable or that I found the maximum possible extension.

### Challenges and improvements

I counted **214 poses with contacts even though the tool was above the floor**. Sample 467 stood out because the tool was 191.79 mm high. I traced contact pair 6 and 15 to the shoulder and lower arm. The arm had folded back on itself. Checking the tool height alone would have missed that.

I repeated the sampling run and compared the exported CSVs byte for byte. They matched. I also compared the tool coordinates with MuJoCo across all 3,000 samples. The largest difference was 3.51 × 10⁻¹³ mm.

I’d sample more densely near the apparent boundaries and check the full motion between poses. An endpoint with no reported contact tells me very little about how the arm gets there. I still need to measure joint offsets, link dimensions and tool placement on the physical arm.

### Controller decision

I’ll use measured joint angles to estimate the current tool position and keep commands as targets. For Entry 08 I saved 30 distinct poses evenly spaced through the accepted rows. The solver will receive only XYZ and a sample ID. I’ll keep the original angles separate so I can check the solution afterward.

I’ll flag a solution if it fails to converge, exceeds the agreed position tolerance, violates a joint limit or produces contact. A different set of joint angles can still reach the same point. I’ll check the resulting position before judging it. I haven’t run inverse kinematics or tested paths yet.

### References and evidence

[Experiment code](lab07.py) · [Fixed geometry](Geometry.csv) · [Pre-run predictions](Predictions.md) · [Planar checks](results/Planar.csv) · [Saved predictions](results/Predicted.csv) · [Validation](results/Validation.csv) · [Command comparison](results/Command.csv) · [Radius test](results/Radius-test.csv) · [Workspace](results/Workspace.csv) · [Bounds](results/Bounds.csv) · [Geometry IDs](results/Geoms.csv) · [Targets only](results/Targets.csv) · [Held-out angles](results/Candidates.csv)

The model comes from [MuJoCo Menagerie, SO-101 revision 0b8773a](https://github.com/google-deepmind/mujoco_menagerie/tree/0b8773ab17a2472e819ac366cd9f73d4df352435/robotstudio_so101). The model download includes the original credits and license. The lab reading list covers [homogeneous transformations](https://modernrobotics.northwestern.edu/nu-gm-book-resource/3-3-1-homogeneous-transformation-matrices/), [local model coordinates](https://mujoco.readthedocs.io/en/stable/modeling.html) and [MuJoCo state calculations](https://mujoco.readthedocs.io/en/stable/programming/simulation.html).
