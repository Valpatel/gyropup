"""Offline check of a freshly collected four-bolt reference and a same-host control.

Requires two original collector directories with --emit-brep, independent
file digests and the pinned cad-agent checkout. Does not adopt either export.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools/site/assembly')]
from export_robot_guide import verified_parts
from robot_data import sha, vertices, landmarks, module_point
from tools.engineering.robot import current_motion as motion

KINDS = ('screws_wheel', 'washers_wheel')
FASTENERS = {s + '.' + k for s in 'LR' for k in KINDS}
INPUTS = {'hardware/cad/legs/fivebar.py', 'hardware/cad/rig/rig_integrity.py'}
PROBE = Path(__file__).with_name('wheel-motion-probe.mjs')
CAPTURE = PROBE.with_name('capture-carrier.mjs')


def measured(folder, digest):
    path = folder / 'collection.json'
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Unexpected input seal')
    doc = json.loads(raw)
    status = json.loads((folder / 'worker-result.json').read_bytes())
    assert status['status'] == 'COLLECTED_CANDIDATE_ONLY' and status['final_errors'] == []
    assert status['collection_sha256'] == digest and status['adoption_approved'] is False
    rows = verified_parts(doc, folder)
    assert len(rows) == status['parts'] == 224
    assert len({x['native_geometry']['file'] for x in rows}) == len(rows)
    assert not (folder / 'breps').is_symlink()
    for part in rows:
        item = part['native_geometry']
        brep = folder / item['file']
        assert brep.parent == folder / 'breps' and not brep.is_symlink()
        assert brep.resolve().is_relative_to(folder.resolve()) and sha(brep) == item['sha256']
        assert part['source_shape_valid'] is True
    assert doc['collector_sha256'] == doc['inputs']['tools/engineering/robot/robot_view.py']
    commit = doc['source_commit']
    assert subprocess.check_output(['git', 'rev-parse', commit + ':hardware'],
                                   cwd=ROOT, text=True).strip() == doc['hardware_tree']
    for name, value in {**doc['inputs'], **doc['producer_inputs']}.items():
        data = subprocess.check_output(['git', 'show', commit + ':' + name], cwd=ROOT)
        assert hashlib.sha256(data).hexdigest() == value
    return doc, {p['name']: p for p in rows}


def compare(control, candidate, old, fresh):
    for key in ('frame', 'runtime', 'configuration', 'datums', 'mount_reference', 'module_reference',
                'module_origins', 'native_geometry', 'runtime_package_origins', 'collector_sha256'):
        assert control[key] == candidate[key], 'Use the same collection platform and datums: ' + key
    # Native loader order can vary. Keep duplicate counts and every hash.
    def libraries(doc):
        return sorted((x['name'], x['sha256']) for x in doc['native_libraries'])

    assert libraries(control) and libraries(control) == libraries(candidate)
    assert control['producer_inputs'].keys() == candidate['producer_inputs'].keys()
    producer_changes = {k for k, v in candidate['producer_inputs'].items()
                        if v != control['producer_inputs'][k]}
    assert producer_changes <= {'tools/site/assembly/collect_robot_parts.py'}
    assert control['inputs'].keys() == candidate['inputs'].keys()
    changed = {n for n, h in candidate['inputs'].items() if h != control['inputs'][n]}
    assert changed == INPUTS, ('Changed CAD inputs', changed)
    assert old.keys() == fresh.keys()
    for name, item in fresh.items():
        for key in ('file', 'color', 'visible', 'source_group', 'compound'):
            assert item[key] == old[name][key], (name, key)
        for key in ('file', 'matrix'):
            assert item['native_geometry'][key] == old[name]['native_geometry'][key], (name, key)
    for key in ('sha256', 'bounds_mm'):
        assert {n for n in fresh if old[n][key] != fresh[n][key]} == FASTENERS, key
    # Report every BREP difference separately. Equal mesh bytes cannot
    # establish equality of the original solids or their tolerances.
    return sorted(n for n in fresh
                  if old[n]['native_geometry']['sha256'] != fresh[n]['native_geometry']['sha256'])


def axes_checks(folder, parts, offset):
    import cadquery as cq
    from tests.hardware.legs.test_wheel_carrier import axes, miss

    def read(name, side, radius, lo, hi):
        brep = folder / parts[side + '.' + name]['native_geometry']['file']
        solid = cq.Shape.importBrep(str(brep))
        assert solid.isValid()
        start, end = offset + lo, offset + hi
        if side == 'R':
            start, end = -end, -start
        return axes(solid, radius, start, end)

    errors = {}
    for side in 'LR':
        holes = read('wheel_link', side, 3.3, 54, 74.8)
        for kind, radius, end in [('screws_wheel', 3, 82.39), ('washers_wheel', 3.2, 53.99)]:
            errors[side + '.' + kind] = miss(read(kind, side, radius, 52.39, end), holes)
    return errors


def build_reference(fb, folder, parts, digest, revision, offset):
    home_frames, home = fb.link_frames(*fb.stance(300))
    joints, loops, components, probes, roles = {}, {}, {}, {}, {}
    for side in 'LR':
        sign = 1 if side == 'L' else -1
        prefix = side + '.'

        def pivot(pin):
            return list(module_point([home[pin][0], 0, home[pin][1]], side, offset))

        for name, parent, pin in [('upper_front', None, 'A'), ('upper_rear', None, 'B'),
                                  ('front_link', 'upper_front', 'C'), ('wheel_link', 'upper_rear', 'D')]:
            if parent:
                span = [-170, 170]
            else:
                low, high = fb.P['knee_in_deg'], fb.P['knee_out_deg']
                if name == 'upper_rear':
                    low, high = -180 - high, -180 - low
                start = -home_frames[name][1]
                span = [start - high, start - low]
            joints[prefix + name] = dict(parent=prefix + parent if parent else None, pivot=pivot(pin),
                                          axis=[0, sign, 0], range_deg=span)
        loops[side] = dict(closes=[prefix + 'front_link', prefix + 'wheel_link'],
                           pin=pivot('E'), inputs=[prefix + 'upper_front', prefix + 'upper_rear'])
        for kind in ('motor_front', 'motor_rear', 'upper_link_front', 'upper_link_rear',
                     'front_link', 'wheel_link', *KINDS):
            name = prefix + kind
            role = 'wheel_link' if name in FASTENERS else motion.LEG_OWNER[kind]
            roles[name] = role
            part = parts[name]
            points = vertices(folder / part['file'])
            selected = landmarks(points)
            probes[name] = dict(indices=[points.index(p) for p in selected],
                                file=part['file'], sha256=part['sha256'])
            components[name] = dict(joint=prefix + role if role != 'fixed' else None, points=selected)
    contract = motion.header('Five-bar hinge and bore ownership from CAD ' + revision +
                             ', fresh mesh vertices from ' + digest, joints, components)
    contract['loops'] = loops
    return contract, probes, roles


def check(args):
    import check_wheel_motion as native
    fb = native.fb
    before, old = measured(args.control, args.control_sha256)
    after, fresh = measured(args.candidate, args.candidate_sha256)
    different = compare(before, after, old, fresh)
    cfg = json.loads((ROOT / 'tools/engineering/robot/readme-design.json').read_bytes())
    assert before['hardware_tree'] == cfg['source']['hardware_tree']
    assert before['inputs'] == cfg['source']['files']
    assert after['runtime'] == cfg['runtime']
    for group in ('inputs', 'producer_inputs'):
        assert all(sha(ROOT / p) == v for p, v in after[group].items()), group
    offset = after['datums']['y_off_mm']
    assert offset == motion.accepted.Y_OFF
    original = axes_checks(args.control, old, offset)
    corrected = axes_checks(args.candidate, fresh, offset)
    assert min(original.values()) > 13 and max(corrected.values()) < 1e-6
    assert sha(ROOT / motion.PLAN) == motion.PLAN_SHA
    plan = json.loads((ROOT / motion.PLAN).read_bytes())
    tolerance = plan['tolerance_mm']
    toolkit = motion.load_motion(args.toolkit, cfg['toolkit']['revision'])
    contract, probes, roles = build_reference(
        fb, args.candidate, fresh, args.candidate_sha256, after['source_commit'], offset)
    poses = toolkit.required_poses(contract)
    payload = dict(parts=probes, folder=str(args.candidate.resolve()), rigid=poses, live=plan['live_poses'])
    run = subprocess.run(['node', str(PROBE)], input=json.dumps({'candidate': payload}),
                         stdout=subprocess.PIPE, text=True, check=True, timeout=90)
    result = json.loads(run.stdout)
    assert [r['id'] for r in result['baseline']] == [p['id'] for p in plan['live_poses']]
    worst = {}
    for pose, row in zip(plan['live_poses'], result['baseline'], strict=True):
        assert row['components'].keys() == roles.keys()
        for name, role in roles.items():
            points = contract['components'][name]['points']
            reference = motion.source_points(dict(source_part=name, role=role, points=points),
                                             pose, native.MECHANISM)
            err = native.error(reference, row['components'][name])
            worst[name] = max(worst.get(name, 0), err)
    assert max(worst.values()) < tolerance, worst
    faults = {n: [native.error(base['components'][n], row['components'][n])
                  for base, row in zip(result['baseline'][:2], result['slip'], strict=True)]
              for n in sorted(FASTENERS)}
    assert all(home < tolerance and moved > 5 for home, moved in faults.values()), faults
    source = 'Three candidate STL under product owners. Capture ' + sha(CAPTURE) + ', probe ' + sha(PROBE)
    evidence = {'control': args.control_sha256, 'candidate': args.candidate_sha256,
                'control_revision': before['source_commit'], 'candidate_revision': after['source_commit'],
                'platform': after['native_geometry']['hash_platform'],
                'libraries_compared': len(after['native_libraries']),
                'groups_compared': len(fresh), 'live_poses': len(plan['live_poses']),
                'live_components': len(roles), 'tolerance_mm': tolerance,
                'toolkit_revision': cfg['toolkit']['revision'],
                'brep_changes': different, 'mesh_changes': sorted(FASTENERS),
                'control_miss_mm': original, 'candidate_miss_mm': corrected,
                'live_max_mm': worst, 'translation_fault_home_and_low_mm': faults,
                'adoption_approved': False, 'physical_fit_tested': False}
    args.out.mkdir(mode=0o700)

    def save(name, row):
        (args.out / name).write_bytes((json.dumps(row, indent=2, allow_nan=False) + '\n').encode())

    save('reference.json', contract)
    save('commands.json', poses)
    save('live.json', {k: result[k] for k in ('baseline', 'slip')})
    for key, expected in [('samples', 'pass'), ('wrong', 'fail')]:
        trace = dict(schema_version=1, length_unit='mm', frame='assembly-home',
                     capture_source=source + ' ' + key, samples=result[key])
        report = toolkit.validate_motion_trace(contract, trace, tolerance_mm=tolerance)
        save(key + '.json', trace)
        save(key + '-report.json', report)
        assert report['status'] == expected
        assert report['sample_count'] == report['required_pose_count'] == len(poses)
        if key == 'samples':
            assert report['components'].keys() == roles.keys()
            assert set(report['loops']) == {'L', 'R'}
            evidence['motion_maxima_mm'] = {
                key: max(row[key] for row in report['components'].values())
                for key in ('max_error_mm', 'max_anchor_error_mm', 'max_radius_error_mm')}
            assert max(evidence['motion_maxima_mm'].values()) < tolerance
            assert all(not loop['skipped_inputs_deg'] for loop in report['loops'].values())
        else:
            assert {f.get('component') for f in report['failures']} == FASTENERS
        print(key, report['sample_count'], report['status'])
    save('summary.json', evidence)
    print('Peak live error in mm:', max(worst.values()))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Do not disable the test assertions')
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('control', 'candidate', 'toolkit', 'out'):
        parser.add_argument('--' + arg, type=Path, required=True)
    for arg in ('control', 'candidate'):
        parser.add_argument('--' + arg + '-sha256', required=True)
    check(parser.parse_args())
