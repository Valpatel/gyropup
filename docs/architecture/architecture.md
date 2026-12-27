# How Gyropup is engineered

One robot (D36), built and tested in pieces: one leg on a test rig, the turret on a bench stand, then the body around
two legs. Each piece goes through the same chain, and every step writes files the next one reads.

```mermaid
flowchart LR
    G[Geometry sweep<br>tools/engineering/legs/leg_synthesis.py] --> CAD[CAD<br>hardware/cad/legs/fivebar.py<br>hardware/cad/turret/turret.py]
    CAD --> B[Build: parts, assembly,<br>clash sweep, print plan,<br>parts list<br>hardware/cad/builders/build_leg.py]
    CAD --> S[Physics: the test rig<br>software/simulation/leg_rig.py]
    S --> L[Peak loads<br>hardware/exports/leg/rig-results.json]
    L --> F[Strength, every printed part<br>and the whole leg<br>hardware/cad/legs/leg_studies.py]
    F -->|too weak or too heavy| CAD
    B --> P[Print and buy]
    F --> P
    P --> T[Build it, test it on the rig,<br>feed the measurements back]
```

## The pieces

| Step | Code | Writes | What it checks |
|---|---|---|---|
| Geometry | `tools/engineering/legs/leg_synthesis.py` | `hardware/exports/leg/synthesis.json` | Push force at the motors' 60 N·m cap over the whole working range, joint angles away from dead points, links short enough to print |
| CAD | `hardware/cad/legs/fivebar.py`, `hardware/cad/robot/gmi.py` | (parts in memory) | Every printed part a single valid solid; bought parts at their real sizes |
| Build | `hardware/cad/builders/build_leg.py` | `hardware/exports/leg/*.step`, `*.stl`, `leg.json`, `print-plan.json`, `bom.json`, pictures | Checks for interference over the sampled motion and parts exceeding the 256 mm bed |
| Physics | `software/simulation/leg_rig.py` | `hardware/exports/leg/rig-results.json`, `rig_*.mp4` | Stand, squat, jump, drop, power loss: motor torque and speed, axle force, link forces, stop loads |
| Strength | `hardware/cad/legs/leg_studies.py` | `hardware/exports/leg/fea/` | Safety factor 2 everyday and 1.2 in rare events on humid printed PA6-CF; overload videos and the interactive 3D view |
| Turret | `hardware/cad/turret/turret.py`, `hardware/cad/builders/build_turret.py` | `hardware/exports/turret/` | The turret's parts, its ball path, its clashes, the bench stand |

The interface standard (`docs/architecture/mechanical-interfaces.md`, `hardware/cad/robot/interfaces.json`) keeps the motor-specific parts (output
adapters, motor seats) apart from everything else, so a motor can change without redesigning the links.

## What the numbers rest on

- Motor data from RobStride's drawings and STEP (lug pattern, output flange), the BotWheel from ODrive's drawing.
- Printed-material allowables: Bambu's dry PA6-CF data, times 0.6 for humidity and 0.8 for print defects.
- Estimates, flagged where they are used: the RS-04's rotor inertia (it sets how hard a landing is), the BotWheel
  tyre's stiffness, the RS-04's power-off damping. The test rig measures them.

The whole-robot model uses [the five-bar leg](https://github.com/Valpatel/gyropup/blob/dev/hardware/cad/legs/fivebar.py)
on both sides. Follow the [simulation guide](https://github.com/Valpatel/gyropup/blob/dev/software/simulation/README.md)
for a fresh model and scenario results. The earlier serial-leg training model is retired. Historical CAD,
replays and browser studies belong to their recorded revisions.

The rig and bench must establish physical fit and strength. In particular, the
[proposed single-shaft wheel](../legs/wheel-change-plan.md) needs a different mount from the
four-bolt wheel in the original leg assembly.
