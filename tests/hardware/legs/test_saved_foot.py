"""Replay the archived first backing-foot failure without rebuilding the robot.

Run explicitly with the CAD Python environment. A reflection of a saved
operand checks handedness only. No second assembled foot or FEA is implied.
"""
import json
import math
from pathlib import Path

import pytest

cq = pytest.importorskip('cadquery')

from hardware.cad.legs import fivebar as fb
from tools.engineering.legs.hip_frame_geometry import rejoin_inputs


STUDY = Path(__file__).resolve().parents[3] / '.agents/plans/hip-study'
SAVED = STUDY / 'failed-rejoin'


@pytest.fixture(scope='module')
def context():
    declared = json.loads((STUDY / 'foot-geometry-inputs.json').read_text())
    return rejoin_inputs(SAVED, declared['rejoin_diagnostic']['inputs'])['context']


def load(name, side=1):
    shape = cq.Shape.importBrep(str(SAVED / (name + '.brep')))
    return shape if side == 1 else shape.mirror('YZ')


def saved_case(context, side):
    plane, radius = fb.Y['frame'][0], context['radius_mm']
    points = [(side * e['start_mm'][0], e['start_mm'][2]) for e in context['edges']]
    footprint = fb._hull(points)
    assert len(points) == len(footprint) == 38
    base = load('retained-base', side)
    block = load('source-back', side)
    assert block.BoundingBox().ymin == pytest.approx(plane - fb.STOP_EAR_BACK)
    center = 75 * side
    void, cylinder = fb._foot_motor_cuts(center, plane, radius)
    for shape, r, high in ((cylinder, 66, plane + radius + 1), (void, 62.5, plane + 1)):
        bounds = shape.BoundingBox()
        assert (bounds.xmin, bounds.xmax, bounds.ymin, bounds.ymax) == pytest.approx(
            (center - r, center + r, plane - 41, high))
    back = cq.Workplane(obj=block).cut(fb.ycyl(66, plane - 41, plane + 1, center))
    return (cq.Workplane(obj=base), back, cq.Workplane(obj=block),
            footprint, plane, radius, void, cylinder)


def test_archived_operand_can_pass_validity_and_still_be_unsafe(context):
    old = load('rounded-local')
    assert old.isValid() and len(old.Solids()) == 1
    with pytest.raises(ValueError, match='self-interference|precision'):
        fb._foot_topology(old, 'Archived operand')


def test_short_motor_cut_is_rejected_before_rejoin(context):
    args = saved_case(context, 1)
    _, _, _, _, plane, radius, _, _ = args
    short = fb.ycyl(66, plane - radius - 1, plane + radius + 1, 75).val()
    with pytest.raises(fb.HipFootBlendError) as exc:
        fb._backing_foot_blend(*args[:-1], short)
    assert 'does not span' in str(exc.value.__cause__)
    assert 'raw-finished' not in exc.value.foot_shapes


@pytest.mark.parametrize('side', [1, -1])
def test_saved_rejoin_keeps_material_and_restores_the_motor_cut(context, side):
    args = saved_case(context, side)
    base, _, _, footprint, plane, radius, _, cylinder = args
    result, report = fb._backing_foot_blend(*args)
    finished = result.val()
    assert len(report['edges']) == 38
    for step in ('before_refinement', 'after_refinement'):
        state = report['join_state'][step]
        assert state['valid'] and state['solids'] == 1
        assert state['interferences'] == 0 and state['max_tolerance_mm'] <= 1e-4
    assert report['removed_mm3'] == report['motor_void_intrusion_mm3'] == 0.
    assert report['shoulder_width_mm'] == 4. and report['shoulder_depth_mm'] == 3.5
    # Below the web, the middle witness lies between the 62.5 and 66 mm radii.
    assert [finished.isInside((side * 105, -55, z)) for z in (50, 56, 61)] == [False, False, True]
    added = finished.cut(base.val())
    assert not base.val().cut(finished).Solids()
    assert not added.intersect(cylinder).Solids()
    assert fb._foot_volume(added) == pytest.approx(report['added_mm3'], abs=1e-3)
    assert added.Volume() == pytest.approx(788.493, abs=1e-2)
    # At each height the added area of a convex offset u is P*u + pi*u².
    # Integrate u = r - sqrt(r² - h²) over the quarter circle, independently
    # of the kernel and the final trim. This also catches a missing corner.
    perimeter = sum(e['length_mm'] for e in context['edges'])
    expected = (perimeter * radius**2 * (1 - math.pi / 4)
                + math.pi * radius**3 * (5 / 3 - math.pi / 2))
    assert report['fillet_added_mm3'] == pytest.approx(expected, abs=1e-5)
    assert 0 <= report['max_relative_volume_error_estimate'] <= 1e-10
    assert abs(report['volume_residual_mm3']) <= 1e-3
    assert fb._foot_volume(finished) - fb._foot_volume(base.val()) == pytest.approx(
        fb._foot_volume(added), abs=1e-3)
    envelope = (cq.Workplane('XZ', origin=(0, plane + radius, 0))
                .polyline(footprint).close().offset2D(4., kind='arc').extrude(7.).val())
    assert not added.cut(envelope).Solids()
