"""The turret on the robot, swept: every pan at the tilts the firmware allows there, against the body, the lidar and the
turret's own base, plus the hard-stop tilts with no table (what a lost table would do).

    .venv/bin/python tools/engineering/robot/motion_screen.py     # writes hardware/exports/robot/motion-screen.json

The turret's own gates pose it on its stand, and hardware/cad/turret/turret_lidar.py sets the depression table against a
plain cylinder for the lidar and nothing else on the robot. This poses the turret on the P3 body with everything on the
deck. A mesh screen (cadagent.mechanical.pose_screen: its limits are in the report), not an exact-solid check.
"""
from __future__ import annotations

if __package__ in (None, ''):
    import sys as _checkout_sys
    from pathlib import Path as _CheckoutPath
    _checkout_sys.path.insert(0, str(_CheckoutPath(__file__).resolve().parents[3]))

import argparse
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[3]
OUT = R / 'hardware/exports/robot/motion-screen.json'
MARGIN_MM = 5.0                    # to anything that does not turn with it (docs/body/body-plan.md 1.5's rule at the lidar)
PAN_STEP = 5


def turret_groups(rows, T):
    """The turret's moving parts by the frame they turn with: {'pan': [...], 'tilt': [...]} (names as robot_view's rows)."""
    out = {'pan': [], 'tilt': []}
    for _, _, name, _, _ in rows:
        if not name.startswith('turret.'):
            continue
        part = name.split('.', 1)[1]
        if part not in T.frame and part not in T.bought:
            part = part.rsplit('_', 1)[0]                       # robot_view's second copy of a mirrored part
        frame = T.frame[part] if part in T.frame else T.bought[part][1]
        if frame in out:
            out[frame].append(name)
    return out


def poses(T, pan_x, min_tilt, about):
    G = T.G
    axis = (pan_x, 0.0, T.mount_z + G.tilt_t)
    out = {}
    for pan in range(-180, 180, PAN_STEP):
        low = min_tilt(pan)
        for tilt in sorted({low, 0.0, G.tilt_max, *(t for t in (-20.0, -15.0, -10.0, -5.0, 5.0) if t > low)}):
            P = about((pan_x, 0, 0), (0, 0, 1), pan)
            out[f'pan {pan} tilt {tilt:g}'] = {'pan': P, 'tilt': P @ about(axis, (0, 1, 0), -tilt)}
    return out


def run(out_path=OUT):
    from cadagent.mechanical.pose_screen import about, screen
    import hardware.cad.body.body_params as bp
    import hardware.cad.turret.turret as tu
    import tools.engineering.robot.robot_view as rv
    sys.path.insert(0, str(R / 'software'))
    from software.firmware.turret import config as C

    rows = rv.collect()
    tm = bp.tm()
    T = tu.Turret({'bodyTop': tm['face_z'] - 20.0 - tu.SADDLE_T})
    groups = turret_groups(rows, T)
    moving = {n for g in groups.values() for n in g}
    # the turret's own base is its gates' business (bearings, gear and slip ring touch by design): leave it out
    parts = {n: s for _, _, n, s, _ in rows if n in moving or not n.startswith('turret.')}
    own = lambda a, b: a in moving and b in moving
    cfg = C.Config(mount='robot')
    table = poses(T, tm['pan_x'], cfg.min_tilt, about)
    stops = poses(T, tm['pan_x'], lambda pan: T.G.tilt_min, about)
    report = screen(parts, groups, table, min_gap_mm=MARGIN_MM, near_mm=20.0, skip=own, out_path=out_path)
    lost = screen(parts, groups, stops, min_gap_mm=0.0, near_mm=20.0, skip=own)
    return report, lost


def main():
    argparse.ArgumentParser(description=__doc__.split('\n\n')[0]).parse_args()
    report, lost = run()
    row = lambda r: f"{r['gap_mm']:.1f} mm at {r['pose']}: {r['a']} / {r['b']}"
    print(f"{'pass' if report['pass'] else 'FAIL'}: {report['poses']} poses inside the firmware's table, {report['pairs']} pairs, "
          f"{MARGIN_MM:g} mm asked")
    for r in (report['failures'] or report['closest'])[:5]:
        print('  ', row(r))
    near = (lost['failures'] or lost['closest'])[:1]
    print(f"to the hard stops with no table: {'no contact' if lost['pass'] else 'CONTACT'}", *(row(r) for r in near))
    return 0 if report['pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
