# Check a moving fastener against the bore in its own carrier

At `c3bdea7f` on 2026-12-27, the four M6 screws and washers followed the wheel
centre but the clearance pattern rotated with the lower link. In the 300 mm
stance each shank missed its nearest bore by 13.116 mm. The four screws
intersected the carrier by 2,353.56 mm³ in total. The clash sweep skipped
the pair as intentional mates. These are clearance bores. The intended
threaded interface is in the wheel, beyond the link.

Build the pattern in the part's local frame, then place the screws and
washers with that part. Check the actual cylinder axes and the material
intersection. For a stand-in wheel, rotate the entire printed part and
its nut pockets. Moving just the holes would produce a different print.
Use the fastener length specific to the assembly. The wheel uses 30 mm,
the bench foot uses 40 mm and the latter's nut seat is at Y = 84.5 mm.
A 30 mm screw ends at Y = 82.39 mm, short of that seat.

On 2026-12-27, `python -m pytest -q tests/hardware/legs/ tests/hardware/manufacturing/test-motor-day-render-inputs.py`
passed 25 tests, including the six-pose cylinder comparison, printed
foot and a control reproducing the old interference. The complete
`tools.evidence.manufacturing.motor_day.scene()` returned 59 groups and
the bench screw shanks reached Y = 92.39 mm. The screw–carrier,
washer–carrier, screw–washer, screw–foot and carrier–foot intersections
each had zero solid volume.

## Scope and provenance

This describes the modeled four-bolt interface only. The proposed single-shaft
hub needs its own measurements and clamp. This test does not measure
preload, physical tolerances or material strength.

The original 266-part collection and its baked motion records still contain
the previous geometry. Their translation-only fastener ownership maps in
`tools/site/robot_current_model.py` and `tools/engineering/robot/current_motion.py`
describe those bytes. When collecting a new assembly, regenerate its STL files,
bind both groups to the wheel link on each side, and compare independent traces
against that new collection. Do not attach new poses to the old meshes or
refresh a digest without rerunning its producer. See #325.

## What a matching home view can miss

On 2026-12-27, with the carrier correction at `c82ebfaf`, both the original
step metadata and the bill of materials still passed the stand's reuse check.
The printed disc had turned and the bolts were 10 mm longer. The guard now
compares each named, placed BREP before writing the first part. Capture those
bytes before running intersections or tessellation. A boolean operation can
change the kernel's stored tolerances without changing the nominal dimensions.
Two independent fresh builds gave identical digests for all 59 groups. A new
kernel can invalidate this cache. A missing or mismatched receipt requires
fresh drawings. Original images stay with the inputs that made them.

Run the source checks and the additional motion check with the CAD environment
and the project's Node version.

```sh
python -m pytest -q tests/hardware/legs/ tests/hardware/manufacturing/test-motor-day-render-inputs.py
python -m pytest -qs tests/site/models/check_wheel_motion.py
```

Both the reference transform and the browser scene graph were exercised on
15 recorded poses. For the native fastener axes on the moving link the maximum
measured error was under 0.000013 mm. Translation alone exceeded 0.02 mm for
48 of 60 side/group cases and missed by up to 5.737 mm. Using spinning tyre
coordinates instead missed by up to 35.909 mm. Index the four bores in carrier
coordinates so a quarter turn cannot pass by matching the next hole.

The browser test samples retained vertices with their original ownership.
It evaluates the corrected stack as separate witness points, leaving the active
guide and the 224 original meshes untouched. Collection from a reviewed
revision, independent review of the new ownership and the affected visual
checks are still required before the new geometry can replace the old guide.
