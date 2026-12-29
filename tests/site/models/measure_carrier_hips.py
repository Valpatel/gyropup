"""Compare the paired four-bolt candidate hips with the retained print.

The result is a diagnostic for independent review. It cannot authorize a
guide, replace a correspondence receipt, or certify a part for fabrication.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_carrier_collection as pair
import robot_current_print_match as retained
import robot_data
import robot_print_match as sampler

READER = '66d10769c3aacae171d015def3abb165e96f0fe233bb3b255f48a53255bc22ee'
FRAME = 'a1f7220346e0d24fe87ed94358c34f6eddfea999d48dc45e39ef9944d5c963b7'
ROOT = pair.ROOT
ASSEMBLY = ROOT / 'tools/site/assembly'


def check_inputs(args):
    if not __debug__:
        raise RuntimeError('The paired checks need assertions enabled')
    for module, digest in ((retained, FRAME), (robot_data, READER), (sampler, retained.SAMPLER_SHA)):
        path = Path(module.__file__).resolve()
        if path.parent != ASSEMBLY or robot_data.sha(path) != digest:
            raise ValueError('Unexpected comparison code')
    if robot_data.sha(ROOT / retained.ORIGINAL) != retained.ORIGINAL_SHA:
        raise ValueError('Retained print changed')
    before, old = pair.measured(args.control, args.control_sha256)
    after, fresh = pair.measured(args.candidate, args.candidate_sha256)
    pair.compare(before, after, old, fresh)
    cfg = json.loads((ROOT / 'tools/engineering/robot/readme-design.json').read_bytes())
    assert before['hardware_tree'] == cfg['source']['hardware_tree']
    assert before['inputs'] == cfg['source']['files']
    assert after['runtime'] == cfg['runtime']
    for group in ('inputs', 'producer_inputs'):
        assert all(robot_data.sha(ROOT / p) == v for p, v in after[group].items()), group
    assert after['datums']['y_off_mm'] == retained.Y_OFF
    for name in retained.INSTANCES:
        assert fresh[name]['sha256'] == old[name]['sha256'], name
    return after, fresh


def print_point(side, point):
    """Undo each module placement before applying the original print frame."""
    x, y, z = point
    if side == 'R':
        x, y = -x, -y
    elif side != 'L':
        raise ValueError('Unknown hip side')
    return sampler.hip_to_print((x, y - retained.Y_OFF, z))


def measure_side(original, mesh):
    reading = sampler.correspondence(original, mesh, retained.LIMIT)
    shifted = [tuple((p[0] + 3, p[1], p[2]) for p in face) for face in mesh]
    try:
        sampler.correspondence(original, shifted, retained.LIMIT)
    except ValueError as exc:
        if str(exc) != 'Manufacturing surface correspondence exceeds bound':
            raise
    else:
        raise ValueError('A 3 mm frame error passed the comparison')
    return {**reading, 'rejected_shift_mm': 3}


def measure(args):
    doc, parts = check_inputs(args)
    original = sampler.triangles(ROOT / retained.ORIGINAL)
    results = {}
    for name in retained.INSTANCES:
        part = parts[name]
        mesh = sampler.triangles(args.candidate / part['file'],
                                 lambda p, side=name[0]: print_point(side, p))
        results[name] = dict(mesh_sha256=part['sha256'], **measure_side(original, mesh))
    if check_inputs(args) != (doc, parts):
        raise ValueError('Inputs changed during the comparison')
    return {
        'scope': 'Candidate samples for independent review only',
        'adoption_approved': False, 'physical_qualification': False,
        'source_commit': doc['source_commit'],
        'control_sha256': args.control_sha256, 'candidate_sha256': args.candidate_sha256,
        'sampler_sha256': retained.SAMPLER_SHA, 'frame_sha256': FRAME, 'reader_sha256': READER,
        'original_sha256': retained.ORIGINAL_SHA, 'y_off_mm': retained.Y_OFF,
        'results': results,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('control', 'candidate'):
        parser.add_argument('--' + key, type=Path, required=True)
        parser.add_argument('--' + key + '-sha256', required=True)
    print(json.dumps(measure(parser.parse_args()), indent=2, sort_keys=True, allow_nan=False))
