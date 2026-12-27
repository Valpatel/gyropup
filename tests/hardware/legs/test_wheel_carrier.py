"""Inspect the actual bores and metal envelopes in the four-bolt wheel assembly, in mm."""
import math

import pytest

pytest.importorskip('cadquery')
from OCP.BRepAdaptor import BRepAdaptor_Surface  # noqa: E402
from hardware.cad.legs import fivebar as fb  # noqa: E402


def axes(shape, radius, low, high):
    """Pick the four longitudinal cylinder faces crossing the expected axial interval."""
    points = []
    for face in shape.Faces():
        if face.geomType() != 'CYLINDER':
            continue
        cy = BRepAdaptor_Surface(face.wrapped).Cylinder()
        if abs(cy.Axis().Direction().Y()) < .999999 or abs(cy.Radius() - radius) > 1e-6:
            continue
        bb = face.BoundingBox()
        if bb.ymin <= low + 1e-5 and bb.ymax >= high - 1e-5:
            points.append((cy.Location().X(), cy.Location().Z()))
    assert len(points) == 4
    return points


def miss(fasteners, holes):
    # Match one-to-one even if the kernel enumerates the solids differently.
    remaining = holes.copy()
    distances = []
    for axis in fasteners:
        match = min(remaining, key=lambda p: math.dist(axis, p))
        distances.append(math.dist(axis, match))
        remaining.remove(match)
    return max(distances)


def overlap(a, b):
    common = a.intersect(b)
    assert common.isValid()
    return sum(part.Volume() for part in common.Solids())


@pytest.fixture(scope='module')
def link():
    return fb.wheel_link()


@pytest.mark.parametrize('height,lean', [(130, 0), (260, 0), (300, 0), (380, 0), (280, -15), (280, 15)])
def test_screws_and_washers_follow_carrier_bores(link, height, lean):
    frames, joints = fb.link_frames(*fb.stance(height, lean))
    rim = fb.place(link, *frames['wheel_link']).val()
    parts = fb.screw_groups(frames, joints)
    screws, washers = (parts[k].val() for k in ('screws_wheel', 'washers_wheel'))
    for group in (screws, washers):
        assert len(group.Solids()) == 4 and group.isValid()
        assert overlap(rim, group) < 1e-6
    assert not fb._mated('wheel_link', 'screws_wheel')
    holes = axes(rim, fb.gmi.clear('M6') / 2, 54, 74.8)
    assert miss(axes(screws, 3, 52.39, 82.39), holes) < 1e-6
    assert miss(axes(washers, 3.2, 52.39, 53.99), holes) < 1e-6
    if height == 300:
        # Control for the retired translation-only placement at the same axle.
        x, z = joints['E']
        old = screws.rotate((x, 0, z), (x, 1, z), -frames['wheel_link'][1])
        assert miss(axes(old, 3, 52.39, 82.39), holes) > 13
        assert overlap(rim, old) > 2300


def test_stand_uses_printed_foot_and_long_screws(link, monkeypatch):
    from hardware.cad.builders import build_rig
    from tools.evidence.manufacturing import motor_day

    # Keep the actual printed disc, carrier and M6 groups. Omit the unrelated frame and stand.
    frames, joints = fb.link_frames(*fb.stance(motor_day.STANCE))
    rim = fb.place(link, *frames['wheel_link']).val()
    parts = fb.screw_groups(frames, joints)
    monkeypatch.setattr(build_rig, 'leg_parts', lambda *_: {
        'leg_' + key: (parts[key].val(), 'moving') for key in ('screws_wheel', 'washers_wheel')
    })
    monkeypatch.setattr(motor_day, 'stand_parts', lambda: ({}, {}))
    scene, _, meta = motor_day.scene()
    # Take this before the contact checks, which can change kernel tolerances.
    # The parts list, item numbers, camera and explode vectors are identical
    # even for a shorter screw or a disc in a different angular position.
    saved = {'placed_brep_sha256': motor_day.placed_geometry(scene)}
    motor_day.require_rendered_geometry(saved, motor_day.placed_geometry(motor_day.scene()[0]))
    foot, screws = scene['foot'], scene['leg_screws_wheel']
    assert meta['screw'] == 'screw_m6x40'
    holes = axes(rim, fb.gmi.clear('M6') / 2, 54, 74.8)
    assert miss(axes(foot, 3.3, meta['y_face'], meta['nut_seat_y']), holes) < 1e-6
    assert miss(axes(screws, 3, 52.39, 92.39), holes) < 1e-6
    assert overlap(foot, screws) < 1e-6
    assert screws.BoundingBox().ymax > meta['nut_seat_y'] + 6

    for changed in (
        {**scene, 'leg_screws_wheel': parts['screws_wheel'].val()},
        {**scene, 'foot': foot.rotate((0, 0, -motor_day.STANCE), (0, 1, -motor_day.STANCE), 10)},
    ):
        with pytest.raises(SystemExit, match='placed stand geometry'):
            motor_day.require_rendered_geometry(saved, motor_day.placed_geometry(changed))


def test_no_render_rejects_unbound_stand_before_overwriting_parts(tmp_path, monkeypatch):
    import sys
    from tools.evidence.manufacturing import motor_day

    out = tmp_path / 'motor-day'
    monkeypatch.setattr(motor_day, 'OUT', out)
    monkeypatch.setattr(motor_day, 'scene', lambda: ({'foot': motor_day.foot()[0].val()}, {}, {}))
    monkeypatch.setattr(motor_day, 'export_parts', lambda *_: pytest.fail('unbound export'))
    monkeypatch.setattr(sys, 'argv', ['motor_day.py', '--no-render'])
    with pytest.raises(SystemExit, match='render again'):
        motor_day.main()
    assert not out.exists()
