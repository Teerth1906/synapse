# Synapse Journal 06

## What happens when I command a single joint on a virtual robotic arm?

**Active engineering time** · 5 hours, including setup, testing and documentation.

**Setup** · M1 Pro MacBook Pro, 16 GB RAM, Python 3.12.15, MuJoCo 4.2.0 and NumPy 2.5.5. I used the Robot Studio SO-101 model distributed with MuJoCo Menagerie, a 0.005 s timestep and standard gravity of −9.81 m/s² along Z.

## Opening observation

I asked the shoulder to move to +15°. If I’d checked only the final reading of 15.038°, I would have called that a nearly perfect result.

At 0.155 seconds, the shoulder had already reached **20.668°**. The gripper reference was just 123.99 mm above the floor. By the end of Trial 4 it was back at 158.17 mm. That extra 34.18 mm of downward travel could matter if I were reaching over an object.

## What I wanted to build

In Entry 05, tipping my fingers toward the webcam changed both estimated reach and grip. If I connected those signals to an unfamiliar arm, I’d have trouble telling whether unexpected movement came from my hand, the tracker or the robot.

I kept the camera disconnected. My first question was simpler. If I changed one motor target and held the other five at zero, where would the gripper go?

![Initial simulation](figures/initial.png)

*Figure 1 · The SO-101 before the first physics step. The base is fixed to the world.*

## Why I chose MuJoCo

I could start with an existing mechanical model and run the same motion under different loads. MuJoCo treats each link as a rigid body, so its shape stays fixed. The connected links form a multibody system. Each revolute joint permits rotation about one local axis. A position actuator applies torque to drive its joint toward a requested angle.

Kinematics tells me where the gripper is for a given set of angles. Dynamics explains how those angles change with time. For example, a link with more mass distributed far from its hinge has a larger moment of inertia. The same torque then produces less angular acceleration. That matters during the first fraction of a second after a command.

## Understanding the robotic arm

![Labeled arm and tool reference](figures/atlas.png)

*Figure 2 · The six joint locations, upper arm, forearm, fixed base and gripperframe site. The dots mark projected model coordinates.*

I followed the chain from the base to the moving jaw in so101.xml. The body elements connect the links, the joint elements define the hinges, and the inertial elements describe mass and rotational inertia. The mesh gives a link its appearance. Separate collision geometries determine where contact can occur. The scene files add the floor, lighting and, in one case, a free box.

| Joint | Joint range (rad) | Control range (rad) | What a positive command did here |
|---|---|---|---|
| Shoulder pan | ±1.91986 | ±1.91986 | Swung the whole chain toward −Y |
| Shoulder lift | ±1.7453293 | ±1.74533 | Lowered the upper arm and tool |
| Elbow flex | ±1.69 | ±1.69 | Bent the forearm downward |
| Wrist flex | ±1.658063 | ±1.65806 | Tipped the gripper downward |
| Wrist roll | −2.7438473 to 2.8412063 | −2.74385 to 2.84121 | Rotated the gripper around its long axis |
| Gripper | −0.174533 to 1.7453292 | −0.17453 to 1.74533 | Opened the moving jaw |

The small differences between the two ranges are consistent with rounding in the XML. I checked commands against both. The shoulder pan limit of 1.91986 radians is about 110°.

I counted six motors but only five joints that position and orient the gripper body. The sixth turns a jaw. For future inverse kinematics, I’ll prioritize XYZ position and wrist roll and allow other orientation constraints to relax when necessary.

## How I controlled individual joints

I used MjModel for the arm’s structure and settings and MjData for the changing angles, velocities, commands and contacts. Before stepping, the gripperframe site was at **(391.362, −0.979, 246.345) mm**. After one second at zero targets under gravity, it was at **(391.446, −0.979, 245.997) mm**. I used the second position as my baseline for the actuator sweep.

For each trial, the script reset the state, set gravity, zeroed all targets and ran 200 steps. It copied the starting coordinates, converted the selected target to radians by multiplying degrees by π/180 and advanced another 400 steps. I saved the starting sample and every subsequent step, including all six angles and velocities, tool XYZ, its rotation matrix and contact pairs.

At 5 ms per step, the simulation takes 200 steps per simulated second. Entry 05 updated at 16 FPS. If both ran in real time at those rates, there would be about 12 or 13 physics steps between hand measurements.

## How much did each joint move the gripper?

I extended the distance calculation from Entry 01 into three dimensions. **D = √(ΔX² + ΔY² + ΔZ²)** measures the straight-line change from the settled starting point. The error column is the absolute difference between the target and final joint angle.

| Trial | Joint | Target | Final (°) | Error (°) | Tool shift (mm) |
|---|---|---:|---:|---:|---:|
| 01 | Shoulder pan | -15° | -15.0000 | 0.0000 | 92.05 |
| 02 | Shoulder pan | 15° | 15.0000 | 0.0000 | 92.05 |
| 03 | Shoulder lift | -15° | -14.9746 | 0.0254 | 90.70 |
| 04 | Shoulder lift | 15° | 15.0382 | 0.0382 | 90.67 |
| 05 | Elbow flex | -15° | -14.9734 | 0.0266 | 76.93 |
| 06 | Elbow flex | 15° | 15.0270 | 0.0270 | 76.91 |
| 07 | Wrist flex | -15° | -14.9928 | 0.0072 | 41.69 |
| 08 | Wrist flex | 15° | 15.0072 | 0.0072 | 41.68 |
| 09 | Wrist roll | -15° | -14.9997 | 0.0003 | 3.13 |
| 10 | Wrist roll | 15° | 15.0004 | 0.0004 | 3.13 |
| 11 | Gripper | 0° | -0.0002 | 0.0002 | 0.00000 |
| 12 | Gripper | 20° | 19.9998 | 0.0002 | 0.00012 |
| 13 | Gripper | 40° | 39.9998 | 0.0002 | 0.00056 |
| 14 | Gripper | 60° | 59.9999 | 0.0001 | 0.00127 |

![Displacement and error for the arm joints](figures/comparison.png)

*Figure 3 · Equal 15° commands in both directions. The jaw has a separate scale and is compared below.*

Shoulder pan moved the reference **92.05 mm** in either direction. The same angle at the wrist roll joint moved it **3.13 mm**. I wanted to see if I could predict that small shift from the model geometry.

I measured the perpendicular distance from the wrist roll axis to gripperframe in the model and got 12.002 mm. As the wrist turns, the reference point traces a circle. My displacement calculation connects the starting and ending points with a straight line. That line is the chord of the circle.

For a radius r and a rotation θ, the chord length is **D = 2r sin(θ/2)**. I rounded the radius to 12 mm for a 15° turn from neutral.

**D = 2 × 12 × sin(7.5°) ≈ 3.13 mm**

| Wrist roll from neutral | Predicted displacement | Simulated displacement |
|---|---:|---:|
| Trial 9 · −15° | 3.13 mm | 3.13 mm |
| Trial 10 · +15° | 3.13 mm | 3.13 mm |

Both directions matched my prediction to two decimal places. If I placed the reference point directly on the roll axis, a pure roll would leave that point in place.

![Negative and positive roll](figures/roll.png)

*Figure 4 · The camera mount makes the change from −15° to +15° easy to see. Each pose is about 15° from neutral.*

Shoulder lift and elbow flex could both lower the gripper, but they took it in different directions along X. At +15°, shoulder lift moved it forward 22.52 mm while elbow flex moved it back 5.66 mm. Even the elbow’s zero target during the shoulder test allowed it to move briefly, reaching about +0.110°.

![Shoulder and jaw time histories](figures/response.png)

*Figure 5 · The first 0.55 seconds of Trials 4 and 14. The dashed line is the command. Each trial continued for two seconds.*

I calculated the percentage overshoot in Trial 4 relative to my 15° command.

**Overshoot = (20.668° − 15°) / 15° × 100 ≈ 37.79%**

The final angular error was only 0.0382°, yet the shoulder exceeded my command by nearly 38% on its first swing. For my next controller test, I’ll check how far the arm travels past the target and how long it takes to settle.

The shoulder oscillated around the target before staying within 2° from 0.215 s onward. The 60° jaw command took 0.325 s to stay inside the same band. None of the six joints exceeded 1°/s in the last quarter-second of any sweep trial.

I repeated Trial 6 twice. All three +15° elbow runs finished at **(385.782, −0.979, 169.301) mm**, identical at full logged precision. That checks my reset procedure. Physical repeatability still needs a separate test.

## What happened when I opened the gripper?

![Jaw at four targets](figures/jaws.png)

*Figure 6 · Four jaw targets from the same viewpoint. The upper jaw pivots while the opposing jaw stays attached to the gripper body.*

The jaw rotated through an arc. I measured the distance between the centers of fixed_jaw_box3 and moving_jaw_box3 as a way to follow opening. At 0°, 20°, 40° and 60° that distance grew from **23.55 to 45.42, 68.85 and 90.92 mm**. These points are inside collision shapes. A measurement between the gripping surfaces would be needed to predict what size object fits.

The 60° command displaced gripperframe by only **0.00127 mm**. The site belongs to the gripper body, so it doesn’t follow the moving fingertip. I’ll keep the tool position and the jaw opening as separate measurements.

![Arm and free box](figures/box.png)

*Figure 7 · The box scene after two seconds. No grasp was attempted.*

The arm sweep produced no contacts. In the box scene the box center started at (500, 0, 30) mm and settled at Z = 29.939 mm. Four contacts linked floor geometry 0 and box geometry 51. The free box added three translations and three rotations. Its quaternion uses four orientation coordinates, so the scene had 13 position coordinates and 12 velocity components. The arm base stayed fixed.

## How did gravity affect positioning?

I changed gravity before each reset baseline. The position controllers stayed active even at a 0° target. I subtracted the zero-gravity result from the loaded result in each pair.

| Runs | Lift target | Loaded angle | Zero-g angle | Δ angle | Loaded Z (mm) | Zero-g Z (mm) | ΔZ (mm) |
|---|---:|---:|---:|---:|---:|---:|---:|
| G1, G2 | −15° | −14.9746° | −15° | +0.0254° | 325.025 | 325.297 | −0.271 |
| G3, G4 | 0° | +0.0329° | 0° | +0.0329° | 245.997 | 246.345 | −0.348 |
| G5, G6 | +15° | +15.0382° | +15° | +0.0382° | 158.166 | 158.552 | −0.386 |

![Gravity effect on vertical position](figures/gravity.png)

*Figure 8 · Gravity lowered the reference in every pair. Differences use unrounded coordinates.*

The largest drop was **0.386 mm** at +15°. At neutral the shoulder shifted by 0.0329°, the elbow by 0.0277° and the pan stayed essentially unchanged. Gravity acts differently about each axis.

For a simple example, a 0.2 kg point mass held 0.15 m horizontally from a hinge produces a torque of 0.2 × 9.81 × 0.15 = **0.2943 N·m**. That example illustrates how the lever arm matters. The actual model distributes mass across several links.

## Where the simulation struggled

The largest final error was only 0.0382°, yet the same trial overshot by 5.668°. For clearance above a table, I care about the lowest point during the move. Checking only the endpoint would have missed it.

MuJoCo reported no contacts during the 14 actuator sweep trials. I haven’t yet measured the minimum clearance between individual links and surrounding objects. Larger combined motions could still cause collisions. The model doesn’t establish how accurately my physical arm will reproduce motor friction, backlash, printed-part flex, calibration offsets or behavior under payload.

## Requirements verification

| Check | Target | Result |
|---|---|---|
| Model and inventory | Loads, six joints | Passed · six named hinges |
| Independent response | 6/6 | Passed · all six responded |
| Sweep and command limits | 14 trials, zero violations | Passed · 14/14 within both ranges |
| Tool coordinates | XYZ available | Passed · position and orientation logged |
| Repeatability | Three identical starts | Passed · identical final XYZ |
| Jaw movement | Four configurations | Passed · opening proxy increased each time |
| Gravity | Six cases | Passed · three matched pairs |
| Contacts | Identify active pairs | Passed · floor and box detected |
| Final angular error | ≤2° unobstructed | Passed · maximum 0.0382° |
| Late motion | Flag speeds above 1°/s | No flags in the final 0.25 s |
| Numerical stability | Finite states, no solver warnings | Passed across 22 arm runs |

## What I’d change

I’d repeat Trial 4 with a gradual command and compare the peak angle, minimum tool height and settling time. Then I’d measure the closest point on the jaw itself. The tool site alone can’t tell me whether a fingertip will clear a table.

## Controller decision

For Entry 07 I’ll use zero targets after one second under normal gravity as my neutral pose. I’ll use measured angles in radians for calculations, degrees for reporting and gripperframe in the world frame for XYZ. The jaw stays independent.

I’ll start with pan, lift and elbow for position, then test wrist flex and roll for orientation. Wrist flex moved the tool almost 42 mm, so I’ll include its translation in the calculation. The joint ranges covered this experiment. I still need to map the reachable workspace before deciding whether they cover the hand motions I want.

## References and evidence

I used the [MuJoCo overview](https://mujoco.readthedocs.io/en/stable/overview.html), [Python guide](https://mujoco.readthedocs.io/en/stable/python.html), [Menagerie SO-101 model](https://github.com/google-deepmind/mujoco_menagerie/tree/0b8773ab17a2472e819ac366cd9f73d4df352435/robotstudio_so101), [original SO-ARM project](https://github.com/TheRobotStudio/SO-ARM100) and [LeRobot hardware guide](https://huggingface.co/docs/lerobot/main/en/so101). The model package includes its original credits and Apache 2.0 license.

[Simulation code](lab06.py) · [Model output](run.txt) · [Inventory](Inventory.csv) · [Sweep](Sweep.csv) · [Repeats](Repeats.csv) · [Gravity](Gravity.csv) · [Contacts](Box.csv) · [Timing and orientation](Metrics.csv) · [Trial 4 trace](data/4.csv) · [Video replay](Synapse-06.mp4)
