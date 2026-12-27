# Check self-interference before joining a rounded backing

On 27 December 2026 UTC the saved first backing from [the failed
rejoin](../plans/hip-study/failed-rejoin/construction-failure.json) at
`770e1c5f` passed `isValid()` as one solid. `BOPAlgo_CheckerSI` still
found **26 interference pairs**. Peak edge or vertex tolerance reached
**14 mm** at a corner where the torus's major and minor radii were both
3.5 mm. The original unrounded part and retained base had no such pairs.
The original subtraction returned an invalid result with three solids.
Carrying that same round through a full-depth motor cut also failed. A single validity
flag hid a bad operand before the final union.

## Construction and checks

Keep each of the 38 owned edges and the actual 4 mm shoulder, including
the 0.5 mm land. Use a quarter-cylinder along each straight side. At a
convex corner, sweep a rational quadratic quarter circle through the
change in the outward normal. The middle pole is the tangent intersection
with weight √½. A circular profile represented as a torus reproduced
excessive tolerances here. Keeping the exact arc as a surface of revolution
avoids that representation.

Sew all faces, verify closure and face count, then restore the original
R66 motor cut across the entire backing before joining the retained base.
The R62.5 protected region alone is insufficient. At x = 105, y = −55,
the z = 56 mm witness lies between the two radii and must be empty.
Require valid closed solids, a clean self-interference report and bounded
representation tolerances before accepting either join stage. Test both
material differences, the actual shoulder envelope and the motor void.
Record net growth separately from the complete trimmed backing.

Reproduction with CadQuery 2.8.0 and cadquery-ocp 7.9.3.1.1 from the
checkout root on the study branch, with no product overrides.

```sh
python -B -m pytest -q tests/hardware/legs/test_saved_foot.py
# 4 passed
```

The test verifies the archived hashes, rejects the defective round and
a short cutter and exercises the sealed part and its reflection. The
untrimmed addition also agrees with the integrated area of convex offsets,
`perimeter × u + π × u²`, for the 3.5 mm quarter circle. Net growth on
the saved side was 788.4934 mm³. Subtracting default kernel volume
estimates produced a 0.0035 mm³ discrepancy. Adaptive integration at
relative precision 10⁻¹⁰ gave a residual under 0.001 mm³. Repeating at
10⁻¹² on the saved solids agreed to within 0.000001 mm³. Keep the
residual bound and record the largest relative error estimate.

The [earlier partial run](../plans/hip-study/saved-rejoin-partial-report.json)
still failed after 120.23 seconds. Its manifest, logs and source pins stay
historical. This replay checked one intermediate part. A reflected copy
does not model the second join onto an already modified frame. Require a
separately reviewed, freshly pinned comparison of both complete frames,
interfaces and vendor geometry before any new strength study. The previous
E1 shortfall, actual hardware fit and print qualification remain open.
See #8 and #265.
