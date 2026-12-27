# Simulating the five-bar leg

Start with the [mechanism and hardware status](https://github.com/Valpatel/gyropup/blob/dev/hardware/cad/README.md).
[robot_v2.py](https://github.com/Valpatel/gyropup/blob/dev/software/simulation/robot_v2.py) builds the two closed chains from the
[leg geometry](https://github.com/Valpatel/gyropup/blob/dev/hardware/cad/legs/fivebar.py). [controller_v2.py](https://github.com/Valpatel/gyropup/blob/dev/software/simulation/controller_v2.py)
uses the two hip angles on each side. The corresponding firmware kinematics live in
[gp_fivebar.c](https://github.com/Valpatel/gyropup/blob/dev/software/firmware/balance/src/core/gp_fivebar.c).

From the checkout root, with the CAD and MuJoCo environment active, choose a fresh
directory outside the checkout. Run a standing case first.

```sh
run=$(mktemp -d)
python tools/engineering/robot/simulate.py --out "$run/fivebar" --only stand
```

The [runner](https://github.com/Valpatel/gyropup/blob/dev/tools/engineering/robot/simulate.py) keeps the model, rig, scenarios
and evidence together. `scenarios/summary.json` identifies the model, records the
scenario verdicts and points to the generated files. `--v2` remains an optional alias.
Omitting `--only` runs the suite. A failing scenario returns a nonzero status.

For each side `l` and `r`, check these features in the generated XML before using a replay.

| Feature | Evidence |
| --- | --- |
| Fixed hip axes | `motor_f_*` and `motor_r_*` drive two separate arms attached to the base |
| Passive knees | `knee_f_*` and `knee_r_*` have no actuators |
| Shared axle | `apex_*` connects the lower links at the wheel and `wheel_*` has its own drive |

The four [RS-04s](https://github.com/Valpatel/gyropup/blob/dev/hardware/actuators/rs04/README.md) drive the two upper arms on each side.
Follow [#8](https://github.com/Valpatel/gyropup/issues/8) for leg work and
[#116](https://github.com/Valpatel/gyropup/issues/116) for fit evidence. The four-screw
carrier in CAD and the [proposed single-shaft hub](https://github.com/Valpatel/gyropup/blob/dev/docs/legs/wheel-change-plan.md)
require different mounts. [#24](https://github.com/Valpatel/gyropup/issues/24) tracks the hub
measurements and clamp. The [wheel section and W1 checks](https://github.com/Valpatel/gyropup/blob/dev/docs/research/wheel-interface/README.md)
explain why the full-robot budget and leg rig use different masses and tyre widths.
A successful simulation cannot qualify hardware.

The retired serial-leg experiment has incompatible
joints. Existing exports describe their recorded revisions only.
