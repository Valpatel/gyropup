"""Gyropup's body (milestone M5): every number the body's CAD, layout, mass budget and checks use, in one place.

Robot frame (mm): x forward, y left, z up, origin on the hip axis between the two legs (as sim/robot_v2.py).

Nothing that another part of the project owns is retyped here. It is read from its source:
  - the hip frames' body interface (six M5 inserts per frame on the centre-plane face) is MEASURED from
    cad/fivebar.py hip_frame()'s solid: the round holes of the M5 insert pilot's size on the plane y = Y['centre_plane'],
    and the extent of the flat face they sit in (frame_mounts(); cached in build/body/, keyed by the sources' hashes);
  - the turret's TM pattern from cad/turret.py (TM_BOLTS, TM_DOWELS, TM_HOLE) and its foot and bumper from turret.Geo;
  - the J501 carrier, module and cooler from ~/Code/j501-agx/cad/parameters.json (J501_DIR, as cad/turret_box.py);
  - the VLP-16's mounting from catalog/sensors_compute.json.

What the body itself decides (docs/body-plan.md, changed where the build showed it had to; docs/body-frame.md):
  - The spine is TWO identical bent C-channels ("cheeks", 5052-H32 0.125 in) held 35 mm apart by M5 hex standoffs,
    each hip frame bolted to its own cheek's outer face with its six M5 inserts. The plan's one-piece 36 mm wide U,
    150 mm deep, cannot be bent: SendCutSend's bending guide asks for a U-channel's base to be at least twice its
    flanges (sendcutsend.com/guidelines/bending, read 2026-10-27), and the second flange would hit the press brake.
    A C-channel 162 tall with 22 mm flanges is well inside that rule, and one part number serves both sides (the
    right cheek is the left one turned 180 deg about z, as the right leg is the left one turned about z).
  - The cheeks' flanges turn OUT, under the floor tray and over the belly plate. Their outer faces sit at z = +-81,
    not +-76: the frame's M5 holes at z = +-67 must stay half a die width (8 mm, flat) from the bend's centreline, and
    the frame's insert bosses reach z = +-74.
  - The track and Y_OFF follow from the stock: SPINE_W = 35 + 2 x 3.175 = 41.35 mm between the frames' faces.
"""
from __future__ import annotations

# Support direct-file CLI execution as well as checkout package imports.
if __package__ in (None, ''):
    import sys as _checkout_sys
    from pathlib import Path as _CheckoutPath
    _checkout_sys.path.insert(0, str(_CheckoutPath(__file__).resolve().parents[3]))


import functools
import hashlib
import json
import math
import os
from pathlib import Path

R = (Path(__file__).resolve().parents[3])
CACHE = R / 'build' / 'body'
J501_DIR = Path(os.environ.get('J501_DIR', Path.home() / 'Code' / 'j501-agx'))
IN = 25.4

# ------------------------------------------------------------------------------------------- SendCutSend (2026-10-27)
# sendcutsend.com/bending-calculator ("Bending specifications per material", 5052 aluminium, at 90 deg),
# sendcutsend.com/materials/5052-aluminum and /6061-aluminum (thicknesses; hardware, tapping, countersinking by
# thickness), sendcutsend.com/guidelines/bending (rules) and /guidelines/hardware/catalog (PEM dimensions).
SCS_READ = '2026-10-27'
STOCK = {
    # key: material, thickness (in), bendable, inside radius (in), K, bend deduction (in), min formed flange (in), die (in)
    '5052-0.125': {'material': '5052-H32 aluminium', 't_in': 0.125, 'bend': True, 'r_in': 0.125, 'k': 0.44, 'bd_in': 0.216,
                   'min_flange_in': 0.476, 'die_in': 0.630, 'countersink': True, 'hardware': True, 'density': 2.68,
                   'yield_mpa': 193.0, 'E_mpa': 70300.0},
    '5052-0.187': {'material': '5052-H32 aluminium', 't_in': 0.187, 'bend': True, 'r_in': 0.250, 'k': 0.43, 'bd_in': 0.356,
                   'min_flange_in': 0.798, 'die_in': 0.984, 'countersink': True, 'hardware': True, 'density': 2.68,
                   'yield_mpa': 193.0, 'E_mpa': 70300.0},
    # sendcutsend.com/bending-calculator, read 2026-10-27 (B6's battery tub): its table rounds, so the bend deduction computed
    # from its radius and K is 0.0995 in against the 0.096 it states (cad/test_body.py allows 0.004 in)
    '5052-0.063': {'material': '5052-H32 aluminium', 't_in': 0.063, 'bend': True, 'r_in': 0.035, 'k': 0.42, 'bd_in': 0.096,
                   'min_flange_in': 0.303, 'die_in': 0.472, 'countersink': False, 'hardware': True, 'density': 2.68,
                   'yield_mpa': 193.0, 'E_mpa': 70300.0},
    '5052-0.100': {'material': '5052-H32 aluminium', 't_in': 0.100, 'bend': True, 'r_in': 0.125, 'k': 0.40, 'bd_in': 0.191,
                   'min_flange_in': 0.463, 'die_in': 0.630, 'countersink': False, 'hardware': True, 'density': 2.68,
                   'yield_mpa': 193.0, 'E_mpa': 70300.0},
    '6061-0.100': {'material': '6061-T6 aluminium', 't_in': 0.100, 'bend': False, 'countersink': False, 'hardware': True,
                   'density': 2.70, 'yield_mpa': 276.0, 'E_mpa': 68900.0},
    '6061-0.125': {'material': '6061-T6 aluminium', 't_in': 0.125, 'bend': False, 'countersink': True, 'hardware': True,
                   'density': 2.70, 'yield_mpa': 276.0, 'E_mpa': 68900.0},
    # sendcutsend.com/materials/copper: C110 half-hard, 99.9 %, ~100 % IACS; tapping from 0.063 in; no hardware insertion
    'C110-0.125': {'material': 'C110 copper', 't_in': 0.125, 'bend': False, 'countersink': False, 'hardware': False, 'tapping': True,
                   'density': 8.94, 'yield_mpa': 250.0, 'E_mpa': 117000.0},
}
for _s in STOCK.values():
    _s['t'] = _s['t_in'] * IN
    if _s['bend']:
        _s['r'] = _s['r_in'] * IN
        _s['ossb'] = _s['r'] + _s['t']                                   # outside setback at 90 deg
        _s['ba'] = math.pi / 2 * (_s['r'] + _s['k'] * _s['t'])           # bend allowance at 90 deg
        _s['bd'] = 2 * _s['ossb'] - _s['ba']                             # = SendCutSend's bend deduction (checked in tests)
        _s['min_flange'] = _s['min_flange_in'] * IN
        _s['half_die'] = _s['die_in'] * IN / 2                           # cut features at least this far from a bend centreline
SCS_RULES = {
    'max_flat_in': (30.0, 44.0),             # instant pricing
    'min_flat_in': (0.25, 0.375),
    'min_hole_frac_t': 0.5,                  # holes and cutouts at least 50 % of the thickness (pre-flight checklist)
    'channel_base_to_flange': 2.0,           # "U/C-channel base must be at least 2x flange length for sheet metal"
    'max_bend_deg': 130.0,
    'box_flange_max_in_with_hardware': 3.0,
    # app.sendcutsend.com refuses every service (bending, countersinking, hardware, tapping) on a part narrower than
    # this: "This design does not meet our minimum width for this operation. The minimum width for this operation is
    # 1 in." (read on the 20 mm bus bar, 2026-10-27, with tools/sendcutsend_quote.py)
    'min_width_for_services_in': 1.0,
}
# PEM self-clinching nuts SendCutSend presses (catalogue: H hole to draw, K centre to cut edge, N centre to the edge
# of the bend allowance, M centre to centre for the same part; min sheet), inches
PEM = {
    'SS-M5-0': {'thread': 'M5', 'H_in': 0.251, 'K_in': 0.280, 'N_in': 0.280, 'M_in': 0.407, 'min_sheet_in': 0.031,
                'body_d': 9.0, 'body_h': 4.6, 'note': 'stainless M5 nut; body Ø and height are envelopes (est) for clash checks'},
    'S-M4-0': {'thread': 'M4', 'H_in': 0.212, 'K_in': 0.272, 'N_in': 0.272, 'M_in': 0.379, 'min_sheet_in': 0.031,
               'body_d': 7.9, 'body_h': 4.0, 'note': 'M4 nut; envelope est'},
    'S-M3-0': {'thread': 'M3', 'H_in': 0.168, 'K_in': 0.250, 'N_in': 0.250, 'M_in': 0.336, 'min_sheet_in': 0.031,
               'body_d': 6.4, 'body_h': 3.2, 'note': 'M3 nut; envelope est'},
    # flush nuts: nothing stands proud of either face (sheet >= 0.090 in): for plates used on both faces
    'F-M4-2': {'thread': 'M4', 'H_in': 0.290, 'K_in': 0.283, 'N_in': 0.283, 'M_in': 0.428, 'min_sheet_in': 0.090,
               'body_d': 0.0, 'body_h': 0.0, 'note': 'flush M4 nut'},
    'F-M5-2': {'thread': 'M5', 'H_in': 0.312, 'K_in': 0.315, 'N_in': 0.315, 'M_in': 0.471, 'min_sheet_in': 0.090,
               'body_d': 0.0, 'body_h': 0.0, 'note': 'flush M5 nut'},
}
for _p in PEM.values():
    for _k in ('H', 'K', 'N', 'M'):
        _p[_k] = _p[f'{_k}_in'] * IN

# ------------------------------------------------------------------------------------------- sources' hashes


def _hash(*paths) -> str:
    h = hashlib.sha1()
    for p in paths:
        h.update(Path(p).read_bytes())
    for k in sorted(os.environ):
        if k.startswith('GYROPUP_'):                       # parameter overrides change the leg
            h.update(f'{k}={os.environ[k]}'.encode())
    return h.hexdigest()[:16]


# ------------------------------------------------------------------------------------------- the leg's interface


def _fivebar():
    """cad/fivebar.py (the leg, read only), with D69's wheel in place of the BotWheel while the leg still draws the
    BotWheel (its foot change is the leg workstream's, issue #25): the 10 in hub motor's tyre ring, hub drum and shaft as
    sim/wheel_study.py draws them, so the body's clash sweep, views, ledger and sim all see the wheel it will have."""
    import sys
    sys.path.insert(0, str((R / 'hardware/cad')))
    if str(R) not in sys.path:
        sys.path.insert(0, str(R))
    import hardware.cad.legs.fivebar as fivebar
    if fivebar.WHEEL == 'odrive-botwheel' and not getattr(fivebar, '_body_d69_wheel', False):
        from software.simulation import wheel_study as ws
        w = dict(ws.CANDIDATES[D69_WHEEL_KEY], **D69_WHEEL_CAD)
        ws._patch_cad(w)
        fivebar._body_d69_wheel = w
    return fivebar


D69_WHEEL_KEY = 'hb10'                       # sim/wheel_candidates.json
D69_WHEEL_CAD = {'od_mm': 254.0, 'tyre_width_mm': 64.0}     # D69's tyre is a 10 x 2.125 (54 mm); it is drawn 64 mm wide, as
                                                             # the wheel study drew its 10 x 2.5 candidate: the wider band is
                                                             # the conservative one for clearance and the roll lever


@functools.lru_cache(maxsize=1)
def frame_mounts() -> dict:
    """The hip frame's body interface (module frame of the LEFT leg: x forward, y outwards, z up; the face is the
    plane y = Y['centre_plane']):
      holes   [(x, z)] of the M5 inserts on that plane
      pilot_d the pilots' diameter (gmi M5 insert_pilot), depth the hole depth into the frame
      face    [(x0, x1, z0, z1, area)] the flat bearing faces on that plane (flange ends and boss faces)
      source  'fivebar.frame_mounts' when cad/fivebar.py publishes the pattern (the leg workstream's function, F3 of
              docs/leg-prototype-plan.md), else 'measured'; the faces are always measured from hip_frame()'s solid,
              and measured_holes is kept so a test can see the two agree.
    A change to the frame in cad/fivebar.py flows through here; nothing is copied."""
    fb = _fivebar()
    src = ((R / 'hardware/cad/legs/fivebar.py'), (R / 'hardware/cad/robot/gmi.py'), (R / 'hardware/cad/robot/interfaces.json'), (R / 'hardware/catalog/interfaces.json'))
    key = _hash(*src)
    f = CACHE / 'frame_mounts.json'
    if f.exists():
        d = json.loads(f.read_text())
        if d.get('key') == key:
            return d
    d = _measure_frame(fb, key)
    if hasattr(fb, 'frame_mounts'):                                      # the leg's own statement of the interface
        pub = fb.frame_mounts()
        import hardware.cad.robot.gmi as gmi
        d.update({'holes': sorted((round(x, 3), round(z, 3)) for x, z in pub['inserts_xz']), 'depth': pub['pilot_depth'],
                  'pilot_d': gmi.FAST[pub['thread']]['insert_pilot'], 'centre_plane_y': pub['plane_y'],
                  'source': 'fivebar.frame_mounts'})
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, indent=1) + '\n')
    return d


def _measure_frame(fb, key) -> dict:
    """The interface measured from hip_frame()'s solid: M5 pilot circles and flat faces on the centre plane."""
    import hardware.cad.robot.gmi as gmi
    yc = fb.Y['centre_plane']
    pilot = gmi.FAST['M5']['insert_pilot']
    solid = fb.hip_frame().val()
    holes = set()
    for e in solid.Edges():
        if e.geomType() == 'CIRCLE' and abs(e.Center().y - yc) < 1e-3 and abs(2 * e.radius() - pilot) < 0.05:
            holes.add((round(e.Center().x, 3), round(e.Center().z, 3)))
    faces = []
    for fc in solid.Faces():
        if fc.geomType() == 'PLANE' and abs(fc.Center().y - yc) < 1e-3:
            b = fc.BoundingBox()
            faces.append((round(b.xmin, 2), round(b.xmax, 2), round(b.zmin, 2), round(b.zmax, 2), round(fc.Area(), 1)))
    # the pilot's depth: probe along y from the face until the hole's wall ends (the deepest circular edge of that size)
    depth = 0.0
    for e in solid.Edges():
        if e.geomType() == 'CIRCLE' and abs(2 * e.radius() - pilot) < 0.05:
            c = e.Center()
            if any(abs(c.x - x) < 1e-3 and abs(c.z - z) < 1e-3 for x, z in holes):
                depth = max(depth, c.y - yc)
    bb = solid.BoundingBox()
    return {'key': key, 'centre_plane_y': yc, 'holes': sorted(holes), 'measured_holes': sorted(holes), 'pilot_d': pilot,
            'depth': round(depth, 2), 'face': sorted(faces),
            'frame_bbox': [round(v, 2) for v in (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax)], 'source': 'measured',
            'basis': 'faces measured from cad/fivebar.py hip_frame() (planar faces and M5 pilot circles on the centre plane)'}


# ------------------------------------------------------------------------------------------- the spine

CHEEK = os.environ.get('GYROPUP_BODY_CHEEK', '5052-0.187')       # 3/16 in: 1/8 in fails the landing (cad/body_studies.py S1)
SPACER_L = float(os.environ.get('GYROPUP_BODY_SPACER_L', 31.0))     # hex standoffs between the cheeks' inner faces: McMaster's
                                    # 6 mm hex M4 F-F series has 30, 31 and 37 (no 35); 31 keeps the track at ~414 (the plan's 415.8)
SPINE_W = SPACER_L + 2 * STOCK[CHEEK]['t']          # between the two hip frames' centre-plane faces (40.5)
SPINE_X = (-92.0, 92.0)             # the cheeks' length: just inside the hip frames' flange ends (x +-95), so each front
                                    # RS-04's harness (it leaves its rear cover downwards at x ~ 95) drops past the cheek's
                                    # end into the belly, and the spine weighs 0.57 kg, not 0.93
CHEEK_FLANGE = float(os.environ.get('GYROPUP_BODY_CHEEK_FLANGE', 30.0))   # outward flanges (OML): an SS-M5-0 nut needs 7.6 mm (half die) from the bend and
                                    # 7.1 mm (K) to the edge, beyond the 6.35 mm setback
FLANGE_SCREW = {'size': 'M5', 'length': 12.0, 'key': 'screw_m5x12_button'}   # the tray and belly into the cheeks' flange nuts
# (an M5 x 10 left 2.8 mm of the SS-M5-0's thread engaged under the 3.2 mm tray: cad/body_joints.py)
FRAME_SCREW = {'size': 'M5', 'length': 12.0, 'head': 'ISO 7380 button head, 3 mm hex', 'torque_nm': 3.0,
               'why': f'through the {STOCK[CHEEK]["t"]:.2f} mm cheek it engages {12.0 - STOCK[CHEEK]["t"]:.1f} mm of the 7.9 mm insert and stays '
                      f'{11.0 - (12.0 - STOCK[CHEEK]["t"]):.1f} mm short of the pilot\'s 11 mm bottom; M5 x 16 would bottom out'}


FLANGE_NUT_CLEAR = 0.5              # mm from the flange nuts' ends to the hip frame


def y_off() -> float:
    """Where the left module's y = 0 (its AO face) sits in the robot frame: its centre-plane face on the cheek."""
    return SPINE_W / 2 - _fivebar().Y['centre_plane']


def track() -> float:
    """Tyre centre to tyre centre (mm): D69's 10 in tyre (its centre plane 7.5 mm plus half its width off the foot)."""
    return 2 * (y_off() + _fivebar().Y['wheel_boss'] + 7.5 + D69_WHEEL_CAD['tyre_width_mm'] / 2)


def to_robot(p_module, side: str = 'left'):
    """A point (x, y, z) of the LEFT leg's module frame in the robot frame, for the left leg or the right one. The
    right leg is the left one turned 180 deg about z (the same motors and frame; the five-bar is symmetric in x), so
    a module point (x, y, z) is at (-x, -(y + Y_OFF), z) on the right."""
    x, y, z = p_module
    yo = y_off()
    return (x, y + yo, z) if side == 'left' else (-x, -(y + yo), z)


def _spine_reach(sign) -> float:
    """How far from z = 0 one flange's outer face must sit (sign 1: the upper flange, -1: the lower one). Four limits
    from the frame as measured: its M5 hole half a die width (flat) from the bend's centreline; the flange's inner face
    clear of the insert bosses; the frame's square edge on the web's flat, short of the bend's inside radius; and the
    flange nuts clear of the frame's end."""
    s = STOCK[CHEEK]
    m = frame_mounts()
    z_hole = max(sign * z for _, z in m['holes'])
    hole_r = 5.5 / 2                                                     # M5 clearance in the cheek
    z_rule = z_hole + hole_r + (s['half_die'] - s['ba'] / 2) + s['ossb']
    z_end = max(sign * z for f in m['face'] for z in f[2:4])             # the frame's end on the face
    z_clear = z_end + 2.0 + s['t']
    z_bend = z_end + s['ossb']
    z_nut = z_end + FLANGE_NUT_CLEAR + PEM['SS-M5-0']['body_h'] + s['t']
    return math.ceil(max(z_rule, z_clear, z_bend, z_nut) * 2 + 0.5) / 2  # rounded up to 0.5 mm, with margin


def z_spine_top() -> float:
    """The cheeks' upper flange outer face (= the floor tray's underside)."""
    return _spine_reach(1)


def z_spine_bottom() -> float:
    """The cheeks' lower flange outer face (= the belly plate's top), negative. The hip frame reaches further down than
    up (its bottom flange grew outwards: fivebar HIP bottom_t, flange_dz), so the cheek is not symmetric about z = 0."""
    return -_spine_reach(-1)


# ------------------------------------------------------------------------------------------- the box

TRAY = '5052-0.125'                 # 1/8 in: at 0.100 in the landing case T1 was SF 1.55 where the tray overhangs the cheeks' ends
DECK = '5052-0.100'
BELLY = '6061-0.100'
PALLET = '6061-0.125'
BODY_X = (-160.0, 160.0)            # the floor tray and deck, outside (OML)
BODY_HALF_Y = 127.0                 # 254 wide: the shell's side walls go outside this (T7)
TRAY_LIP = 15.0
DECK_LIP = 20.0
TOP = 216.0                         # the deck's top face (the sim's TOP)
# Four posts at the deck's corners (the battery lives in the belly, so no door path crosses the tray).
POSTS = [(142.0, 109.0), (142.0, -109.0), (-142.0, 109.0), (-142.0, -109.0)]
POST_W = 22.0                       # printed PA6-CF posts, square, M5 inserts at both ends
BELLY_HALF_Y = 57.0                 # the belly plate 320 x 114: the upper links' knee eye bosses sweep past at |y| >= 83
                                    # (fivebar EYE_BOSS), from z +31 down to -169; ISO 13854 asks 25 mm for a finger,
                                    # so nothing of the belly comes nearer (the plan's 160 mm plate left a 3 mm shear edge)
RISER_H = 30.0                      # D41: the turret stands on a 30 mm printed riser on the deck
LIDAR_TO_PAN = 143.0                # the turret's pan axis this far behind the lidar's: sim/robot_v2.py turret_clearance()
                                    # with its 5 mm gap to anything that turns (docs/body-plan.md 1.5)
ISOLATOR_H = 8.0                    # the compute pallet's rubber isolators (est until the part is chosen)


def z_tray_top() -> float:
    return z_spine_top() + STOCK[TRAY]['t']


def z_belly_top() -> float:
    return z_spine_bottom()


# ------------------------------------------------------------------------------------------- the turret (TM)


HEAD_BUDGET = {'mass_kg': 1.70, 'com_above_face_mm': 100.0,      # the turret plan's head payload budget (docs/turret-next-plan.md:
               'basis': 'docs/turret-next-plan.md 3.1 (proposed head payload budget)'}   # 1.639 kg with 30 balls today)
TURRET_GROMMET = (-130.0, -60.0)    # the turret harness through the deck, right rear: the turret's DT12 plug is on its right


@functools.lru_cache(maxsize=1)
def tm() -> dict:
    """The turret's mounting face (cad/turret.py): bolts, dowels, centre hole, the foot and bumper, and where the
    pan axis stands on the body (docs/body-plan.md 1.5: 143 mm behind the lidar's axis, the turret's depression table
    is computed for that). The turret's interface file exports/turret/mount.json (docs/turret-next-plan.md N5) wins for
    the mass and centre when it exists; until then the head budget (1.70 kg, centre <= 100 mm above the face)."""
    import sys
    sys.path.insert(0, str((R / 'hardware/cad')))
    import hardware.cad.turret.turret as tu
    G = tu.Geo()
    out = {'bolts': [tuple(p) for p in tu.TM_BOLTS], 'dowels': [tuple(p) for p in tu.TM_DOWELS], 'hole_d': tu.TM_HOLE,
           'bolt': 'M5', 'dowel_d': 5.0, 'foot_r': G.base_r, 'bumper_r': G.bumper_r[1], 'pan_x': lidar()['x'] - LIDAR_TO_PAN,
           'face_z': TOP + RISER_H, 'mass_kg': HEAD_BUDGET['mass_kg'], 'com_above_face_mm': HEAD_BUDGET['com_above_face_mm'],
           'mass_basis': HEAD_BUDGET['basis'], 'grommet_xy': TURRET_GROMMET}
    f = (R / 'hardware/exports/turret/mount.json')
    if f.exists():
        m = json.loads(f.read_text())
        mk = m.get('mass_kg') or ((m.get('mass_g') or 0) / 1000.0) or None
        com = m.get('com_mm') or m.get('centre_mm')
        if mk:
            out['mass_kg'] = max(mk, HEAD_BUDGET['mass_kg'])
            out['mass_basis'] = 'exports/turret/mount.json (the budget when larger)'
        if com:                                   # mount.json's TM frame: z above the TM face (#137: frame T until then)
            if m.get('frame_t_above_face_mm') is None:
                raise ValueError('exports/turret/mount.json has no frame_t_above_face_mm: it predates the TM-face frame '
                                 '(#137); regenerate it (cad/turret_mount.py)')
            out['com_above_face_mm'] = max(float(com[2]), HEAD_BUDGET['com_above_face_mm'])
        out['mount_json'] = m
    return out


def turret_plug_box() -> dict:
    """The turret's DT06-12SA plug and its withdrawal, as a box in the robot frame (x0, x1, y0, y1, z0, z1): from
    exports/turret/mount.json's dt12 boxes (the plug body and its 30 mm withdrawal, in the TM frame) when the file exists,
    else from cad/turret.py's receptacle (DT, DT_Z, the base's -y pad at dt_y; DT_Z is in the turret's frame T, whose
    origin is the pan base's foot, FRAME_T_ABOVE_TM above the TM face: 0 since D76): the plug 44 x 28 standing from the flange
    face and sweeping 30 mm further out to withdraw. Nothing of the body may enter it (B6 keeps the shell out of it)."""
    import sys
    t = tm()
    m = t.get('mount_json') or {}
    b = (m.get('dt12') or {}).get('boxes') or {}
    if b.get('plug_body') and b.get('withdrawal_sweep'):              # the turret's own, in the TM frame (pan axis, TM face)
        pb, sw = b['plug_body'], b['withdrawal_sweep']
        lo = [min(pb['min_mm'][k], sw['min_mm'][k]) for k in range(3)]
        hi = [max(pb['max_mm'][k], sw['max_mm'][k]) for k in range(3)]
        return {'box': (t['pan_x'] + lo[0], t['pan_x'] + hi[0], lo[1], hi[1], t['face_z'] + lo[2], t['face_z'] + hi[2]),
                'source': 'exports/turret/mount.json dt12.boxes (plug_body, withdrawal_sweep)'}
    sys.path.insert(0, str((R / 'hardware/cad')))
    import hardware.cad.turret.turret as tu
    G = tu.Geo()
    pl, f = tu.DT['plug'], tu.DT['flange']
    y_in = -(G.dt_y + f[1])                                           # the flange's outer face: where the plug seats
    y_out = y_in - pl[1] - tu.DT['sweep']
    zc = t['face_z'] + tu.FRAME_T_ABOVE_TM + tu.DT_Z                  # frame T's DT_Z, from the TM face (#137)
    return {'box': (t['pan_x'] - pl[0] / 2, t['pan_x'] + pl[0] / 2, y_out, y_in, zc - pl[2] / 2, zc + pl[2] / 2),
            'source': 'cad/turret.py DT, DT_Z + FRAME_T_ABOVE_TM and Geo.dt_y (until exports/turret/mount.json, N5)'}


# ------------------------------------------------------------------------------------------- the lidar (VLP-16)


@functools.lru_cache(maxsize=1)
def lidar() -> dict:
    """The VLP-16 from catalog/sensors_compute.json, as near the deck's front edge as its front locating pin may be:
    the pin's hole must stay half a die (flat) from the deck's front bend, which sets the lidar 5.2 mm back from flush
    (the plan had it flush, x = 108.35; nothing in its view changes: its -15 deg beam passes 22 mm over the deck's
    edge). The cable gland points to +y, so the pins lie fore and aft."""
    cat = json.loads(((R / 'hardware/catalog/sensors_compute.json')).read_text())
    s = next(c for c in cat if c['id'] == 'velodyne-vlp-16')['specs']
    d = s['diameter_mm']
    m = s['mounting']
    pin_sep = 88.9                                                       # "88.9 mm (3.50 in) apart" (m['locating'])
    pin_d = 4.06
    assert '88.9' in m['locating'] and '4.06' in m['locating'], 'VLP-16 locating pattern changed in the catalogue'
    st = STOCK[DECK]
    bend_c = BODY_X[1] - st['ossb'] + st['ba'] / 2                       # the front bend's centreline (flat measure)
    x_pin = bend_c - st['half_die'] - pin_d / 2
    x = min(BODY_X[1] - d / 2, math.floor((x_pin - pin_sep / 2) * 10) / 10)
    return {'d': d, 'h': s['height_mm'], 'oc': s['optical_center_above_base_mm'], 'fov_v': s['fov_v_deg'], 'mass_g': s['mass_g'],
            'x': x, 'centre_thread': '1/4-20 UNC', 'centre_clear_d': 6.8, 'pins': [(x - pin_sep / 2, 0.0), (x + pin_sep / 2, 0.0)],
            'pin_hole_d': 4.06, 'cable_dir': (0.0, 1.0), 'basis': m['centre'] + '; ' + m['locating']}


# ------------------------------------------------------------------------------------------- the J501 (read only)


J501_SNAPSHOT = (R / 'hardware/vendor/j501/parameters-0.9-g48r.json')      # B10: a dated copy, so the body
J501_SNAPSHOT_SOURCE = J501_SNAPSHOT.with_name('SOURCE.json')                            # builds without the J501 project


def j501_used(P: dict) -> dict:
    """The parts of the J501 project's parameters.json the body reads: a change in any of them is a change to the body."""
    enc = P['enclosure']
    return {'revision': P.get('revision'), 'pcb': P['pcb'], 'cooler': P['cooler'], 'ports': P['ports'],
            'underside_envelopes': P.get('underside_envelopes'), 'thermal_fan': (P.get('thermal') or {}).get('fan'),
            'board_support_height': enc['board_support_height'], 'heatsink_screw': enc['heatsink_screw']}


@functools.lru_cache(maxsize=1)
def j501_params() -> dict:
    """The J501's parameters: the live file of the j501-agx project when it is on this machine (J501_DIR), else the
    snapshot vendored in this repo (references/vendor/j501/, with its git hash in SOURCE.json). cad/test_body.py fails
    when the two differ in anything the body reads, until the snapshot is updated on purpose (cad/body_params.py
    --snapshot-j501)."""
    live = J501_DIR / 'cad' / 'parameters.json'
    f = live if live.exists() else J501_SNAPSHOT
    P = json.loads(f.read_text())
    P['_source'] = str(f) if f == live else str(f.relative_to(R))
    return P


def snapshot_j501():
    """Copy the live J501 parameters into references/vendor/j501/ with where they came from (B10)."""
    import datetime
    import subprocess
    live = J501_DIR / 'cad' / 'parameters.json'
    git = lambda *a: subprocess.run(['git', '-C', str(J501_DIR), *a], capture_output=True, text=True).stdout.strip()
    J501_SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    J501_SNAPSHOT.write_bytes(live.read_bytes())
    src = {'from': '~/Code/j501-agx/cad/parameters.json (the j501-agx project, read only)', 'commit': git('rev-parse', 'HEAD'),
           'branch': git('rev-parse', '--abbrev-ref', 'HEAD'), 'dirty': bool(git('status', '--short', 'hardware/cad/robot/parameters.json')),
           'sha1': hashlib.sha1(live.read_bytes()).hexdigest(), 'revision': json.loads(live.read_text()).get('revision'),
           'copied_on': datetime.date.today().isoformat(),
           'photo_note': 'the G48R cooler\'s centre on the PCB is from the user\'s photos (IMG_1852-1854), about +-3 mm: measure the fan '
                         'centre from the PCB edges when the carrier is on the pallet (B14) and update the J501 project, then this copy'}
    J501_SNAPSHOT_SOURCE.write_text(json.dumps(src, indent=1) + '\n')
    return src


@functools.lru_cache(maxsize=1)
def j501() -> dict:
    """The J501 carrier, the AGX module's tie-down and the cooler, from the j501-agx project (read only)."""
    P = j501_params()
    pcb, cool, enc = P['pcb'], P['cooler'], P['enclosure']
    return {'pcb': (pcb['width'], pcb['depth'], pcb['thickness']), 'holes': [tuple(h) for h in pcb['mount_holes']],
            'module_holes': [tuple(h) for h in pcb['module_mount_centers']], 'cooler': tuple(cool['size']),
            'cooler_c': tuple(cool['center_in_pcb']), 'agx_top': cool['agx_top_above_pcb_top'], 'tim': cool['tim_thickness'],
            'cooler_clear_top': cool.get('minimum_fan_clearance', cool.get('minimum_top_clearance', 2.0)),
            'cooler_model': cool.get('model'), 'spreader': cool.get('spreader'), 'fan': cool.get('fan'),
            'aux_fins': cool.get('aux_fins'), 'fins': (cool.get('heatsink') or {}).get('fins'),
            'standoff_h': enc['board_support_height'],
            'tie_screw': enc['heatsink_screw'], 'lowest_component': pcb['lowest_component'],
            'revision': P.get('revision'), 'source': P['_source'], 'ports': P['ports']}


# The carrier's X runs along the robot's x and its port edges face the sides: its front edge (DC-IN, LAN, audio) is the
# robot's right (-y), its rear edge (USB, HDMI, the J25 CAN/DIO terminal, REC/RST) the left (+y) (docs/body-plan.md 1.9).
J501_AT = (-150.0, -81.5)          # robot (x, y) of the PCB's origin corner


def pcb_to_robot(xp, yp):
    return (J501_AT[0] + xp, J501_AT[1] + yp)


def z_pallet_top() -> float:
    return z_tray_top() + ISOLATOR_H + STOCK[PALLET]['t']


def j501_stack() -> dict:
    """Heights (robot z) of the compute stack on its pallet."""
    j = j501()
    z_pcb0 = z_pallet_top() + j['standoff_h']
    z_pcb1 = z_pcb0 + j['pcb'][2]
    z_cool0 = z_pcb1 + j['agx_top'] + j['tim']
    return {'pallet_top': z_pallet_top(), 'pcb_bottom': z_pcb0, 'pcb_top': z_pcb1, 'cooler_bottom': z_cool0,
            'cooler_top': z_cool0 + j['cooler'][2], 'fan_xy': pcb_to_robot(*j['cooler_c'])}


# ------------------------------------------------------------------------------------------- the leg's sweep


LEG_RANGE = (101.5, 392.0)          # hip line to axle, the stops (exports/leg/leg.json leg_range_mm)
LEANS = (-20.0, 0.0, 20.0)


def summary() -> dict:
    """The numbers other parts of the project read (the sim, the designer): printed by cad/test_body.py."""
    fb = _fivebar()
    return {'spine_w_mm': round(SPINE_W, 3), 'y_off_mm': round(y_off(), 3), 'track_mm': round(track(), 2),
            'z_spine_top_mm': z_spine_top(), 'z_tray_top_mm': round(z_tray_top(), 3), 'top_mm': TOP,
            'body_x_mm': BODY_X, 'body_half_y_mm': BODY_HALF_Y, 'tm_face_z_mm': tm()['face_z'], 'pan_axis_x_mm': round(tm()['pan_x'], 2),
            'lidar_axis_x_mm': round(lidar()['x'], 2), 'wheel_y_module_mm': fb.Y['wheel_boss'] + 7.5 + D69_WHEEL_CAD['tyre_width_mm'] / 2, 'centre_plane_module_mm': fb.Y['centre_plane']}


if __name__ == '__main__':
    import sys
    if '--snapshot-j501' in sys.argv:
        print(json.dumps(snapshot_j501(), indent=1))
    else:
        print(json.dumps(summary(), indent=1))
