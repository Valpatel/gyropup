"""Opt-in carrier fit regression. Run from the repository root with Node 22.15+,
CadQuery and python -m pytest -qs tests/site/models/check_wheel_motion.py.

Compare the measured fastener axes against both the Python source motion and
the Three scene graph. The retained meshes are separate, unmodified controls.
This checks sampled transforms only. It cannot accept CAD, graphics or hardware.
"""
import functools
import json
import math
from pathlib import Path
import subprocess

import pytest

from hardware.cad.body import body_params
from hardware.cad.legs import fivebar as fb
from tests.hardware.legs.test_wheel_carrier import axes
from tools.engineering.robot import current_motion as motion

ROOT = Path(__file__).resolve().parents[3]
BUNDLE = ROOT / 'software/site/assets/robot-current'
PROBE = Path(__file__).with_name('wheel-motion-probe.mjs')
MECHANISM = {'stance': fb.stance, 'link_frames': fb.link_frames}
GROUPS = ('screws_wheel', 'washers_wheel')


def error(a, b):
    return max(math.dist(p, q) for p, q in zip(a, b, strict=True))


def carrier_samples():
    """Order by quadrant in the D->E frame. Nearest-hole matching would miss a 90° slip."""
    link = fb.wheel_link()

    @functools.cache
    def measure(height, lean):
        frames, joints = fb.link_frames(*fb.stance(height, lean))
        (dx, dz), (x, z) = joints['D'], joints['E']
        angle = math.atan2(z - dz, x - dx)

        def ordered(shape, radius, start, end):
            points = axes(shape, radius, start, end)
            slots = {}
            for u, v in points:
                phase = (math.atan2(v - z, u - x) - angle) % math.tau
                slots[int(phase / (math.pi / 2))] = (u, v)
            assert len(slots) == 4
            return [slots[k] for k in range(4)]

        carrier = fb.place(link, *frames['wheel_link']).val()
        holes = ordered(carrier, 3.3, 54, 74.8)
        # The home stack goes through the assembly entry point. The sweep
        # needs only its two wheel groups and the drilled carrier.
        if (height, lean) == (300, 0):
            groups = fb.screw_groups(frames, joints)
        else:
            groups = dict(zip(GROUPS, fb.wheel_fasteners(frames['wheel_link']), strict=True))
        results = {}
        for kind, radius, end in [('screws_wheel', 3, 82.39), ('washers_wheel', 3.2, 53.99)]:
            solid = groups[kind].val()
            assert solid.BoundingBox().ymax == pytest.approx(end, abs=1e-6)
            centers = ordered(solid, radius, 52.39, end)
            assert error(holes, centers) < 1e-6
            results[kind] = [(u, y, v) for u, v in centers for y in (52.39, end)]
        return results

    return measure


def native(measure, pose, name):
    side, kind = name.split('.')
    sign = 1 if side == 'L' else -1
    height = pose['leg_mm'] + sign * pose['roll_mm'] / 2
    samples = measure(height, sign * pose['pitch_deg'])[kind]
    # body_params.to_robot turns the right module about Z. Use the same
    # stock datums without invoking the body builder's global wheel override.
    offset = body_params.SPINE_W / 2 - fb.Y['centre_plane']
    return [(sign * x, sign * (y + offset), z) for x, y, z in samples]


def probes(measure, home):
    # Hashes protect input integrity. The original motion contract owns
    # retained vertices. Only native witnesses are tested under new frames.
    assert motion.sha(BUNDLE / 'manifest.json') == motion.MODEL_SHA
    manifest = json.loads((BUNDLE / 'manifest.json').read_bytes())
    parts = {part['name']: part for part in manifest['parts']}
    groups = {}
    for side in 'LR':
        for kind in GROUPS:
            name = side + '.' + kind
            part = parts[name]
            assert part['owner'] == side + '.apex_point'
            assert motion.LEG_OWNER[kind] == 'E'
            path = BUNDLE / part['file']
            assert motion.sha(path) == part['sha256']
            points = motion.vertices(path)
            marks = motion.landmarks(points)
            groups[name] = dict(indices=[points.index(p) for p in marks], retained=marks,
                                axes=native(measure, home, name))
    return groups


@pytest.fixture(scope='module')
def sweep():
    assert motion.sha(ROOT / motion.PLAN) == motion.PLAN_SHA
    plan = json.loads((ROOT / motion.PLAN).read_bytes())
    poses = plan['live_poses']
    assert poses[0]['id'] == 'home' and len({p['id'] for p in poses}) == len(poses) == 15
    measure = carrier_samples()
    groups = probes(measure, poses[0])
    result = subprocess.run(['node', str(PROBE)], input=json.dumps(dict(poses=poses, groups=groups)),
                            stdout=subprocess.PIPE, text=True, check=True, timeout=45)
    rows = json.loads(result.stdout)
    assert [(r['id'], r['name']) for r in rows] == [(p['id'], n) for p in poses for n in groups]
    cases = []
    by_id = {p['id']: p for p in poses}
    for row in rows:
        pose = by_id[row['id']]
        name = row['name']
        trial = groups[name]
        target = native(measure, pose, name)
        results = {}
        retained_owner = motion.LEG_OWNER[name.split('.')[1]]
        for frame, owner in [('retained', retained_owner), ('wheel_link', 'wheel_link'),
                             ('apex_point', 'E'), ('wheel', 'wheel')]:
            points = trial['retained'] if frame == 'retained' else trial['axes']
            record = dict(source_part=name, points=points, role=owner)
            reference = motion.source_points(record, pose, MECHANISM)
            observed = row['points'][frame]
            assert error(reference, observed) < plan['tolerance_mm'], (name, pose['id'], frame)
            if frame == 'retained':
                results[frame] = error(reference, observed)
            else:
                results[frame] = (error(reference, target), error(observed, target))
        cases.append((pose['id'], name, results))
    return plan['tolerance_mm'], cases


def test_frozen_mesh_vertices_keep_their_original_motion(sweep):
    tolerance, cases = sweep
    assert len(cases) == 60
    worst = max(c['retained'] for _, _, c in cases)
    assert worst < tolerance
    print('Retained vertex maximum difference in mm', worst)


@pytest.mark.parametrize('side', 'LR')
@pytest.mark.parametrize('kind', GROUPS)
def test_native_axes_follow_link_and_reject_axle_or_tyre(sweep, side, kind):
    tolerance, cases = sweep
    name = side + '.' + kind
    rows = {pose: c for pose, group, c in cases if group == name}
    for source, index in [('Python', 0), ('Three', 1)]:
        errors = {frame: max(row[frame][index] for row in rows.values())
                  for frame in ('wheel_link', 'apex_point', 'wheel')}
        assert errors['wheel_link'] < tolerance
        assert max(rows['home'][frame][index] for frame in errors) < tolerance
        # Both incorrect parents preserve home. Translation fails with zero
        # wheel motion. A quarter-turn slips a bolt one hole at home height.
        assert rows['command-min']['apex_point'][index] > 5
        assert rows['home-reverse-wheel']['wheel'][index] > 25
        print(name, source, 'maximum axis errors in mm', errors)
