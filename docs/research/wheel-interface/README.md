# Which wheel fits the five-bar leg?

The **leg** has two powered hips, two passive knees and a separately driven wheel per side.
The **mount** is still open. The four holes in the current carrier belong to a different wheel
from the pneumatic hub selected in [D69](https://github.com/Valpatel/gyropup/blob/dev/docs/program/decisions.yaml).
[Issue #24](https://github.com/Valpatel/gyropup/issues/24) tracks measurement of both hubs before
the clamp design and load analysis. No hub measurements are on file for this study.

![Section of the carrier, bearing pair and provisional shaft at the shared axle](section.svg)

## What the section establishes

The section comes from the [five-bar CAD](https://github.com/Valpatel/gyropup/blob/c1de10a0b7f61c7735312346acbb61f368bc7798/hardware/cad/legs/fivebar.py)
at a 300 mm stance. Dimensions are in millimetres. Local y points outboard. The carrier and
the front eye meet at the axle. The bearings let them rotate relative to one another.
The wheel turns separately.

| Evidence | Reading | Limit |
| --- | --- | --- |
| Four-bolt carrier | The Ø22 passage runs from y53.99 to y74.80. A 45 mm grip flush with y80 would reach y35. | Only 20.81 mm of the span has this bore. A round Ø16 shaft leaves 3 mm radial space. There is no D-shaped seat. |
| Wheel study | The flat proxy uses a Ø17 shaft and a 65 mm drum. Its near face lies 2 mm from the carrier. | D69 proposes a hollow shaft with a nominal Ø16 round and 13.5 mm across the flat. The cover and shaft dimensions need separate measurements. |
| Cover clearance | With that same drum, moving the wheel plane out 6 mm would give the proposed 8 mm gap. Symmetric track would grow from 434.10 to 446.10 mm. | The closest surface in the shifted model is the shaft, 2.5 mm from the passage. A cover gap alone proves little about retention. |
| Wheel mass | The body ledger uses 3.53 kg per wheel and a 64 mm tyre envelope. The leg rig uses 4.00 kg and 54 mm. | Weigh each complete unit with tyre and tube. The assumptions differ by 470 g per wheel and 10 mm in width. |

The wheel planes have **different offsets**. In the leg rig the four-bolt BotWheel plane
is at y104.8, or 37.8 mm outboard of the link middle at y67. In the body study the plane
is at y114.5, or 47.5 mm outboard. That proxy exposes 86 mm of shaft from y82 to y−4.
The [nominal specification](../../../hardware/actuators/wheel-hub-motor/interfaces.md)
calls for a 76 mm shaft. Neither length establishes the available straight grip.

The older four-bolt screw comparison is a separate control in [#325](https://github.com/Valpatel/gyropup/issues/325).
Those screws have no role on a single-shaft wheel. The existing external cable path does
not establish a route through a hollow shaft.

## Record two independent units

Copy the [blank worksheet](https://github.com/Valpatel/gyropup/blob/dev/docs/research/wheel-interface/worksheet.json)
outside the checkout. Use one row per specimen. Keep the original observation records.
The [inventory](https://github.com/Valpatel/gyropup/blob/dev/hardware/actuators/wheel-hub-motor/inventory.json)
must contain dated arrivals and corresponding unit records. Leave unknowns null.

1. Identify each unit with its inventory number, side (left or right), observation date
   (YYYY-MM-DD) and a distinct record ID. Set `source` to `measured` only for observations.
2. Set station **s = 0** at the fixed shaft shoulder. Positive s points toward the free
   tip, inboard on either leg. Record the tip, the start and end of the uninterrupted
   straight grip and the last station clear of the lead or boot. Exclude threads,
   transitions and damaged areas. Record shaft diameter, profile, thickness across
   the flat, bore, lead diameter and the hardness method and result. If inspection
   confirms **no usable straight grip**, enter 0 for both `s_start_mm` and `s_end_mm`.
   Leave both null until inspected. Two zeros produce no seat interval and a 45 mm shortfall.
3. Record the signed rim centre and the furthest inboard rotating cover station over
   a complete turn. Include protruding fasteners in the cover station, swept cover
   diameter and full rotating hub width (`hub_swept_width_mm`, from outermost to
   innermost point over a turn). Exclude the shaft and tyre from hub width. A 52 mm
   drum with a screw projecting 5 mm past one face sweeps 57 mm. Record the tyre
   width, swept diameter and pressure at measurement. Use millimetres for all three
   diameters, from shaft through cover to tyre in increasing order. The axial cover
   and radial tyre run-out fields use the full indicator range. Measure the tyre sweep
   as twice the maximum radius from the shaft axis. At the low point of the same tread
   band the radius equals half the sweep diameter minus the full radial run-out. If it
   reaches the shaft radius, recheck the units, datum and indicator travel.
4. Include mass, measured Kv, phase resistance, inductance, pole pairs and Hall order.
   Use the same detection record as the inventory. Note the lead exit, bend clearance
   and observed sealing. The [wheel plan](../../legs/wheel-change-plan.md) lists the open work.

From the repository root, run the offline checks with a local copy of the worksheet.

```sh
python3 docs/research/wheel-interface/worksheet.py /path/to/observations.json
```

Omit the argument to see the missing inputs in the blank template. Exit 1 means incomplete
or inconsistent records. Exit 2 indicates a file or syntax error. Exit 0 means the two
records are complete and consistent with inventory. A complete record can still show a
shortfall. The script reads files only and never certifies hardware.

## Read the axial result

Where the rotating cover overlaps the seat radially, start at the later of the straight
grip start and the cover limit plus 8 mm. End at the earlier of the straight grip end
and cable limit. A usable interval shorter than 45 mm rules out that seat. Any spare
length permits axial travel. Subtract the signed rim station from each possible seat
start to get wheel-plane offset from the proposed face. Positive is outboard. A negative
offset puts the plane **inboard** of the face. Check the shoulder zero, the rim sign and
the installation drawing when `datum_review` appears. Travel measures the range of
possible seat positions, independent of the rim offset.

A feasible interval still leaves tolerances, bore eccentricity, flat orientation, cover
sweep, lead routing, retention, the wheel moment arm and measured loads unresolved.
The drawing is a comparison, with no clamp design or print approval.

## Reproduce the section

Use the project CAD environment with CadQuery and cad-agent. Run the geometric checks
in a separate interpreter because the body study selects a wheel proxy in process.

```sh
python -m docs.research.wheel-interface.envelope
python -m pytest -q docs/research/wheel-interface
```

The `--profiles` option prints the section paths. The tests compare the illustrated
contours with the CAD cross-section, distinguish shaft travel from wheel offset and
exercise missing, impossible and paired observations. Synthetic records exist only
inside the tests.
