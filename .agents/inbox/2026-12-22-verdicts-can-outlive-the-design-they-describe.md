# Recorded verdicts can outlive the design they describe

Symptoms: `cad-agent gates --build` stops on an assembly-step count; `cad-agent check` prints over 100 failures; the body
tests fail on `dev`; `simulate.py --v2` cannot build the current robot.

- The turret gate record still held the compute plinth's 6 parts and lacked the base board's 4. The hard-coded step count
  stopped every rebuild. `turret_dossier.py` now compares names.
- An unquoted `: ` in `S2-tilt.yaml` removed the whole tilt section; most lint errors were its echo.
- The hip frame's lower flange grew to z -81.5, but the cheek was sized from its upper end: 0.35 mm of overlap at eight
  nuts and the bend. `body_params._spine_reach` sizes each end from the measured frame.
- Two simulators imported the wrong `turret` module after the folder move, and v2 meshes were looked up from the working
  directory. Tests with stand-in models could not see it; `software/simulation/test_model_loads.py` uses MuJoCo.
- No workflow runs `tests/hardware/body`, `tests/hardware/turret` or the simulation tests, so none of this was reported.

Limits: CAD and simulation only. Battery retention, the module assembly sequence and the FEA shortfalls remain open.
