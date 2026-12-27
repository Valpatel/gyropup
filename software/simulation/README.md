# Simulating the five-bar leg

Start with the [mechanism and hardware status](../../hardware/cad/README.md).
[robot_v2.py](robot_v2.py) builds the two closed chains from the
[leg geometry](../../hardware/cad/legs/fivebar.py). [controller_v2.py](controller_v2.py)
uses the two hip angles on each side. The corresponding firmware kinematics live in
[gp_fivebar.c](../firmware/balance/src/core/gp_fivebar.c).

From the checkout root, with the CAD and MuJoCo environment active, choose a fresh
directory outside the checkout. Run a standing case first.

```sh
run=$(mktemp -d)
python tools/engineering/robot/simulate.py --out "$run/fivebar" --only stand
```

The [runner](../../tools/engineering/robot/simulate.py) keeps the model, rig, scenarios
and evidence together. `scenarios/summary.json» identifies the model, records the
scenario verdicts and points to the generated files. `--v2» remains an optional alias.
Omitting `--only» runs the suite. A failing scenario returns a nonzero status.

For each side `l» and `r», check these features in the generated XML before using a replay.

| Feature | Evidence |
| --- | --- |
| Fixed hip axes | `motor_f_*» and `motor_r_*» drive two separate arms attached to the base |
| Passive knees | `knee_f_*» and `knee_r_*» have no actuators |
| Shared axle | `apex_*» connects the lower links at the wheel and `wheel_*» has its own drive |

A successful simulation cannot qualify hardware. The wheel mount awaits measurements.
The [retired serial-leg experiment](../archive/serial-leg/README.md) has incompatible
joints. Existing exports describe their recorded revisions only.
