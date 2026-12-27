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
