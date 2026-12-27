"""The five-bar leg (leg v2): both leg motors in the body, the wheel at the apex of the linkage.

One leg module, built for the LEFT side. Module frame: x forward, y outwards (away from the body), z up. The two motor
axes are parallel to y at (+D/2, 0) (front motor) and (-D/2, 0) (rear motor); y = 0 is their standard output face
(GMI AO-L), so the motors and the hip frame are at y < 0 and the linkage and the wheel at y > 0.

    front motor A --- upper link L1 --- knee C --- front lower link L2 ---.
                                                                          apex E = wheel axle
    rear motor  B --- upper link L1 --- knee D --- wheel link L2 ---------'

The linkage is a symmetric five-bar (research/wheel-legged-survey-2026-10-26.md, tools/leg_synthesis.py): two motors
D apart drive two equal upper links; two equal lower links meet at the wheel axle. The wheel link carries the wheel
on a hollow hub; the front lower link rides on that hub on a 61812. Its numbers came from a sweep of 330 printable geometries (tools/leg_synthesis.py):
the most vertical force at a 60 N m motor cap over the whole working region (leg 130-380 mm, +-20 deg lean at
220-340 mm), every joint at least 33 deg from a dead point, the knees below the hip line, the lower links short
enough to print on a 256 mm bed.

Layers along y, from the output face outwards (mm):
    0 .. 26     upper links (on the AO faces)
    28 .. 44    front lower link (its knee boss reaches out to 70)
    46 .. 70    wheel link (its knee boss reaches in to 28; its hub points in through the front link's apex eye)
    64.8        the BotWheel's boss face, in a recess in the wheel link's outer face; tyre 72.3 .. 116.9
    0 .. 44     the front link's apex eye (two 61812 28 mm apart on the wheel link's hub)
The wheel link is the outer one so the wheel sits right against it (37 mm from its middle to the wheel's), which keeps
the wheel's out-of-plane moment small where it is largest. Both knees are the same cartridge (two 6301-2RS in the lower
link, a 12 mm ISO 7379 shoulder screw clamped in the upper link by an M10 nut in a pocket). The apex is two 61812 in the
front link on the wheel link's hollow hub, held by a DIN 471 circlip: it carries moment, so the wheel's out-of-plane
load is shared by both sides of the loop, and the wheel's cable and a hex key for its four M6 screws come through the
middle.
"""
from __future__ import annotations

# Support direct-file CLI execution as well as checkout package imports.
if __package__ in (None, ''):
    import sys as _checkout_sys
    from pathlib import Path as _CheckoutPath
    _checkout_sys.path.insert(0, str(_CheckoutPath(__file__).resolve().parents[3]))


import functools
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq

import hardware.cad.robot.gmi as gmi

STD = gmi.STD
MOTOR = 'robstride-rs-04'
WHEEL = 'odrive-botwheel'

PARAMS = {
    'D': 150.0, 'l1': 150.0, 'l2': 250.0,              # five-bar: motor spacing, upper links, lower links
    'upper_t': 30.0, 'upper_w0': 46.0, 'upper_w1': 36.0,     # upper link: thickness (y), depth at the hub and at the knee
    'wheel_t': 26.0, 'wheel_w0': 42.0, 'wheel_w1': 36.0,     # wheel link: thickness, depth at the apex and at the knee
    'front_t': 20.0, 'front_w': 30.0,                    # front lower link (thickness: the leg's out-of-plane stiffness)
    'gap': 2.0,                                          # between layers (a DIN 433 M12 washer at each knee)
    'knee_out_deg': 3.0, 'knee_in_deg': -97.0,           # the front upper link's stops (from +x, ccw); the rear mirrors
    'stop_r': 60.0,                                      # stop posts: radius from the motor axis (between the lug screws)
    'stop_beta': 58.0,                                   # ... and their angle past the link's axis at its stop: 58 puts both of a
                                                         # motor's posts midway between two lug screws (100 + 2 x 58 = 6 x 36)
    'eye_r': 20.0, 'eye_stub_fillet': 7.5,               # the upper link's knee-eye stub (radius + 0.5) and its root fillet; past
                                                         # (20, 5) the knee end grows a round bulb (eye_r + fillet) to carry it.
                                                         # 5 -> 7.5 (Ø55 bulb) lifts the gate's E1 1.77 -> 2.07 and R3K 0.90 -> 1.06
                                                         # (the record's rerun), +25 g a link; 10 gave 2.40 / 1.20 at +37 g in the
                                                         # D74 sweep (issue #29)
    'apex_wall': 6.0, 'front_eye_fillet': 6.0,           # the front link's apex ring: wall round the 61812s, its inner-face fillet
    'wheel_boss_fillet': 16.0,                           # the wheel link's knee boss where it leaves the link's inner face
    'hub_root_d': 75.0, 'hub_root_fillet': 0.0,          # the wheel link's hub where it leaves the link: the shoulder's diameter
                                                         # from 2 mm past the 61812 to the link (64: the abutment only), its fillet
    'hollow': False, 'skin': 5.0,                        # links as closed boxes (cavity, 'skin' walls): tried 2026-10-26, it
                                                         # weakened the wheel link and the leg too much (cad/leg_studies.py); solid
}
if os.environ.get('GYROPUP_LEG_PARAMS'):
    PARAMS.update(json.loads(Path(os.environ['GYROPUP_LEG_PARAMS']).read_text()))
P = PARAMS

KC = {**STD['KC'], 'bearing': '6301-2RS', 'bearing_od': 37.0, 'bearing_w': 12.0, 'hub_od': 51.0,
      'shoulder_d': 31.0, 'C0_n': 4150.0, 'catalog': 'bearing_6301'}
# The knees: two 6301-2RS in each lower link's boss (issue #29). The 6201-2RS (12 x 32 x 10, C0 3.07 kN at McMaster)
# had s0 0.88 in the undamped power cut (R3) with the load on the worse bearing; the 6301 (12 x 37 x 12, SKF 6301-2RSH
# datasheet: C 10.1 kN, C0 4.15 kN, 60 g) fits the same Ø12 pin and the same 48 mm boss, 36 mm between centres. The
# boss keeps a 7 mm wall (Ø51); the outer races' shoulder is Ø31 (SKF's Da max 31.4). The inner races' spacer is the
# 5/8 in tube as before: its Ø15.9 face is under SKF's da min 17.6 for the 6301, which matters for axial load on the
# inner ring; a Ø18-19.4 spacer is the follow-up (issue #29).
AC = STD['AC-L']
FAST = STD['fasteners']
ISO7379_HEAD = {12: (18.0, 9.0)}                         # shoulder d: head diameter, head height (McMaster 92981A408 / A411)
M10_NUT = (17.0, 10.0)                                   # nyloc M10: across flats, height (DIN 985 is 10 mm)
STOP_PIN = (16.0, 40.0, 23.0)                            # each stop post (D53): a 52100 dowel, diameter x length (McMaster
                                                         # 98432A386, vented, its end tapped M8 for a puller), this deep in a
                                                         # blind hole in the hip frame's 24.1 mm web (a 1.1 mm floor)
TPU_SLEEVE = (32.0, 16.0)                                # the stop sleeve over it, OD x bore: an 8 mm wall of TPU 95A that the
                                                         # upper link's radial stop face squeezes square-on (D39, D53)
STOP_SLEEVE_TOP = 19.0                                   # y of the sleeve's top: a 3 mm cap over the pin's end (y 16). The link
                                                         # meets only TPU, over y 0..19; above, its stop face passes over the cap
PRINT_HOLE_COMP = 0.125                                  # mm on the diameter: a vertical printed hole comes out 0.05-0.20 under
                                                         # the CAD (assumed until coupon C1 measures it); a press-fit hole is
                                                         # drawn this much over its target so the band's middle lands on it
MOUTH_CHAMFER = 0.5                                      # mm x 45 deg: a lead-in where a press-fit hole opens on the bed face; the
                                                         # first layers squash into the hole (elephant's foot) (D74)
EYE_SLEEVE = (18.0, 12.0, 20.0)                          # the steel sleeves pressed into each upper link's knee eye: OD, ID,
                                                         # length (McMaster 96990A403, DIN 179 12 x 18 x 20, HRC 61)
EYE_SLEEVES = 2                                          # two, end to end, 40 mm: the knee pin cantilevers out to the lower
                                                         # link's bearings (their mid-plane 46 mm from the sleeves' middle),
                                                         # so the eye carries that moment as bearing pressure along the sleeves;
                                                         # one 20 mm sleeve put 110 MPa on the plastic in a collapse onto the
                                                         # stops (1.8 kN at the knee), two 31 MPa (cad/leg_studies.py)
EYE_BOSS = 20.0                                          # the eye stands this proud of the link's inner face (the sleeves, then
                                                         # the nut's pocket)



# ----------------------------------------------------------------------------------- kinematics

def motors():
    return (P['D'] / 2, 0.0), (-P['D'] / 2, 0.0)


def fk(phi1: float, phi2: float):
    """Joint points (x, z) in mm for motor angles phi1 (front) and phi2 (rear), radians from +x, ccw seen from +y...
    i.e. in the x-z plane with z up. Returns dict A, B, C, D, E or None when the lower links cannot meet."""
    (ax, az), (bx, bz) = motors()
    l1, l2 = P['l1'], P['l2']
    C = (ax + l1 * math.cos(phi1), az + l1 * math.sin(phi1))
    Dp = (bx + l1 * math.cos(phi2), bz + l1 * math.sin(phi2))
    vx, vz = C[0] - Dp[0], C[1] - Dp[1]
    r = math.hypot(vx, vz)
    if r > 2 * l2 or r < 1e-9:
        return None
    mx, mz = (C[0] + Dp[0]) / 2, (C[1] + Dp[1]) / 2
    h = math.sqrt(l2 * l2 - r * r / 4)
    nx, nz = -vz / r, vx / r
    E1, E2 = (mx + h * nx, mz + h * nz), (mx - h * nx, mz - h * nz)
    E = E1 if E1[1] < E2[1] else E2
    return {'A': (ax, az), 'B': (bx, bz), 'C': C, 'D': Dp, 'E': E}


def ik(x: float, z: float):
    """Motor angles (phi1, phi2) that put the wheel axle at (x, z), knees out; None if out of reach."""
    l1, l2 = P['l1'], P['l2']
    out = []
    for (px, pz), side in zip(motors(), (1, -1)):
        vx, vz = x - px, z - pz
        r = math.hypot(vx, vz)
        if r > l1 + l2 or r < abs(l1 - l2):
            return None
        a = (l1 * l1 - l2 * l2 + r * r) / (2 * r)
        h = math.sqrt(max(0.0, l1 * l1 - a * a))
        mx, mz = px + a * vx / r, pz + a * vz / r
        c1 = (mx - h * vz / r, mz + h * vx / r)
        c2 = (mx + h * vz / r, mz - h * vx / r)
        C = c1 if (c1[0] - c2[0]) * side > 0 else c2
        a = math.atan2(C[1] - pz, C[0] - px)
        if side < 0 and a > 0:                    # the rear link's angles run continuously from -183 to -83 deg
            a -= 2 * math.pi
        out.append(a)
    return tuple(out)


def stance(height_mm: float, lean_deg: float = 0.0):
    """Motor angles for a leg length (hip line to axle) and a lean (+ = wheel forward)."""
    a = math.radians(lean_deg)
    return ik(height_mm * math.sin(a), -height_mm * math.cos(a))


def jacobian(phi1: float, phi2: float, eps: float = 1e-6):
    """d(E)/d(phi) (mm/rad) by central differences."""
    J = [[0.0, 0.0], [0.0, 0.0]]
    for k in range(2):
        p = [phi1, phi2]
        p[k] += eps
        a = fk(*p)
        p[k] -= 2 * eps
        b = fk(*p)
        J[0][k] = (a['E'][0] - b['E'][0]) / (2 * eps)
        J[1][k] = (a['E'][1] - b['E'][1]) / (2 * eps)
    return J


def stop_angles():
    """(front out, front in, rear out, rear in) in radians: the rear mirrors the front about x = 0."""
    fo, fi = math.radians(P['knee_out_deg']), math.radians(P['knee_in_deg'])
    return fo, fi, -math.pi - fo, -math.pi - fi       # rear: continuous angles (-183 .. -83 deg), not wrapped


# ----------------------------------------------------------------------------------- the stack

@dataclass
class Stack:
    y: dict
    notes: list


def stack() -> Stack:
    _, ad = gmi.output_adapter(MOTOR, 'L')
    _, pl = gmi.motor_plate(MOTOR, 'L')
    mi = gmi.motor_interface(MOTOR)
    g = P['gap']
    y = {}
    y['ao_face'] = 0.0
    y['motor_out'] = -ad['z_face']                                       # the motor's output face
    y['frame'] = (y['motor_out'] + pl['z'][0], y['motor_out'] + pl['z'][1])   # lug face .. leg-side face
    y['bearing'] = (y['motor_out'] + pl['bearing_z'][0], y['motor_out'] + pl['bearing_z'][1])
    y['motor'] = (y['motor_out'] - mi['length'], y['motor_out'])
    y['upper'] = (0.0, P['upper_t'])
    y['front_link'] = (y['upper'][1] + g, y['upper'][1] + g + P['front_t'])
    y['wheel_link'] = (y['front_link'][1] + g, y['front_link'][1] + g + P['wheel_t'])
    y['knee_boss'] = (y['front_link'][0], y['wheel_link'][1])          # both lower links' knee bosses span both layers
    y['apex_eye'] = (0.0, y['front_link'][1])                            # the front link's apex eye reaches in over the
                                                                         # upper links' layer (nothing comes near the axle there)
    y['hub'] = (y['apex_eye'][0] - 6.0, y['wheel_link'][0])              # the wheel link's hub, pointing in through that eye;
                                                                         # 6 mm past it: a land for the circlip (DIN 471 >= 4.5)
    y['apex_bearing'] = (y['front_link'][0] + 3.0, y['front_link'][0] + 13.0)     # outer 61812
    y['apex_bearing_in'] = (3.0, 13.0)                                   # inner 61812: 28 mm apart, so the apex carries moment
    y['circlip'] = (0.8, 2.95)                                           # DIN 471-60 groove, inboard of the inner bearing
    w = gmi.motor_interface(WHEEL)
    boss_h = w['case']['spigot_h'] or 5.0
    y['wheel_boss'] = y['wheel_link'][1] - boss_h                       # the BotWheel's boss face, in a recess in the outer face:
                                                                         # its flange seats on the link's outer face, the boss's
                                                                         # end 0.2 off the recess's floor (WHEEL_RECESS_PLAY; until
                                                                         # 2026-10-28 the floor was the boss's face and the hub's
                                                                         # Ø64 shoulder stood 0.2 into the link: 250 mm3, issue #6)
    y['tyre'] = (y['wheel_boss'] + 7.5, y['wheel_boss'] + 7.5 + 44.6)    # BotWheel drawing: boss face 7.5 inboard of the tyre
    y['wheel'] = sum(y['tyre']) / 2
    y['centre_plane'] = y['motor'][0] - 2.0                              # where the two legs' frames meet in the body
    notes = []
    return Stack(y, notes)


S = stack()
Y = S.y


# ----------------------------------------------------------------------------------- helpers

def ycyl(r, y0, y1, x=0.0, z=0.0):
    """A cylinder along y from y0 to y1 centred at (x, z)."""
    return cq.Workplane('XZ', origin=(0, y1, 0)).center(x, z).circle(r).extrude(y1 - y0)


def yslab(points, y0, y1):
    """A prism from an x-z outline, from y0 to y1."""
    return cq.Workplane('XZ', origin=(0, y1, 0)).polyline(points).close().extrude(y1 - y0)


def boss_fillet(outline, face_y, side, r=None, f=6.0, cx=0.0, arm_dir=1):
    """A fillet ring where a boss (radius r, round (cx, 0)) stands out of a link's face at face_y and runs on towards
    side = -1 (smaller y) or +1: those sharp inside corners carried the links' peak stresses (cad/leg_studies.py: the
    wheel link's knee boss in R1, the upper link's eye boss in the collapse). Clipped to the link's outline and to the
    arm's side of the boss (arm_dir = +1: the arm runs towards +x), so it is only where the face is."""
    r = KC['hub_od'] / 2 if r is None else r
    s = side
    ring = (cq.Workplane('XY').moveTo(r, face_y + s * f).lineTo(r, face_y).lineTo(r + f, face_y)
            .threePointArc((r + 0.2929 * f, face_y + s * 0.2929 * f), (r, face_y + s * f)).close()
            .revolve(360, (0, 0, 0), (0, 1, 0))).translate((cx, 0, 0))
    lo, hi = sorted((face_y, face_y + s * f))
    w = r + f + 2
    arm = cq.Workplane('XY').box(w, hi - lo + 0.02, 2 * w).translate((cx + arm_dir * w / 2, (lo + hi) / 2, 0))
    return ring.intersect(yslab(outline, lo - 0.01, hi + 0.01)).intersect(arm)


def link_outline(p0, p1, w0, w1, r0, r1, n=24):
    """A tapered link from p0 to p1 (x, z): end circles r0, r1 joined by tangent-ish straight sides of width w0 -> w1."""
    (x0, z0), (x1, z1) = p0, p1
    L = math.hypot(x1 - x0, z1 - z0)
    ux, uz = (x1 - x0) / L, (z1 - z0) / L
    nx, nz = -uz, ux
    pts = []
    for k in range(n + 1):                          # far end, half circle
        a = -math.pi / 2 + math.pi * k / n
        pts.append((x1 + r1 * (math.cos(a) * ux + math.sin(a) * nx), z1 + r1 * (math.cos(a) * uz + math.sin(a) * nz)))
    pts.append((x1 + w1 / 2 * nx - 0 * ux, z1 + w1 / 2 * nz))
    for k in range(n + 1):                          # near end, the other half
        a = math.pi / 2 + math.pi * k / n
        pts.append((x0 + r0 * (math.cos(a) * ux + math.sin(a) * nx), z0 + r0 * (math.cos(a) * uz + math.sin(a) * nz)))
    return _hull(pts + [(x0 + w0 / 2 * nx, z0 + w0 / 2 * nz), (x0 - w0 / 2 * nx, z0 - w0 / 2 * nz),
                        (x1 + w1 / 2 * nx, z1 + w1 / 2 * nz), (x1 - w1 / 2 * nx, z1 - w1 / 2 * nz)])


def _hull(pts):
    pts = sorted(set((round(x, 4), round(z, 4)) for x, z in pts))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def cavity(L, r0, r1, y0, y1, keep0, keep1, skin=None):
    """A closed internal cavity in a link built from (0, 0) to (L, 0) as the hull of end circles r0 and r1: it leaves
    'skin' mm of wall on both faces and both edges, and the ends solid (keep0, keep1 mm from the joint centres). The
    link stays a closed box, which is what carries the leg's out-of-plane bending and twist for the least plastic;
    the bridge over the cavity is printed (about 20-30 mm wide)."""
    t = skin if skin is not None else P['skin']
    a, b = keep0, L - keep1
    if b - a < 10 or (y1 - y0) < 2 * t + 4:
        return None
    hw = lambda x: r0 + (r1 - r0) * x / L - t
    pts = [(a, -hw(a)), (b, -hw(b)), (b, hw(b)), (a, hw(a))]
    return yslab(pts, y0 + t, y1 - t)


def mouth_chamfer(r, y_face, into, x=0.0, z=0.0, c=None):
    """A c x 45 deg lead-in (MOUTH_CHAMFER) to cut where a round hole (radius r, its axis along y at (x, z)) opens on
    the face at y_face; into: +1 when the hole runs from the face towards +y, -1 towards -y."""
    c = MOUTH_CHAMFER if c is None else c
    return cq.Workplane('XY').add(cq.Solid.makeCone(r + c + 1.0, r, c + 1.0, pnt=cq.Vector(x, y_face - into * 1.0, z),
                                                    dir=cq.Vector(0, into, 0)))


def knee_cartridge_cut(y0, y1):
    """The knee seats in a lower link's knee boss (y0..y1), at the local origin: a KC bearing at each end, the
    KC shoulder's web between."""
    bo, bw = KC['bearing_od'], KC['bearing_w']
    c = ycyl(bo / 2 + 0.02, y0 - 0.01, y0 + bw).union(ycyl(bo / 2 + 0.02, y1 - bw, y1 + 0.01))
    return c.union(ycyl(KC['shoulder_d'] / 2, y0 - 1, y1 + 1))


def knee_spacer_length() -> float:
    """The aluminium spacer between a knee's two inner races (mm): the knee boss less its two bearings."""
    kb0, kb1 = Y['knee_boss']
    return kb1 - kb0 - 2 * KC['bearing_w']


# ----------------------------------------------------------------------------------- printed parts

RS04_LUG0, RS04_DOWELS = -15.0, (3.0, 183.0)     # in the vendor STEP's own frame: first M4 lug, the two Ø5 locating holes
RS04_HARNESS = 75.0                              # ... and the harness grommet: a radial Ø7.3 exit near the rear cover (r 58)


def lug_angles(front: bool = True):
    """The 10 lug screws' angles (deg, from +x, ccw in x-z) round the front or rear motor; the rear mirrors the front."""
    th0, _ = lug_clock()
    a = [th0 + 36 * j for j in range(10)]
    return a if front else [180.0 - v for v in a]


DOWEL_POST_GAP = 16.0                            # mm, a dowel hole's centre to a stop post's: Ø5 hole, the pin's Ø16, 5.5 wall


@functools.lru_cache(maxsize=2)
def step_turn(front: bool = True):
    """How far to turn the vendor STEP about its own axis: its lugs on lug_angles() (any of ten turns, 36 deg apart),
    and of those the one whose harness grommet points out nearest level, the front motor forwards and the rear one
    backwards (away from the frame's flanges), with its two dowel holes clear of the stop posts. Both motors are the
    same part turned, never mirrored: a placed STEP angle a shows at -(a + turn)."""
    base = -RS04_LUG0 - lug_angles(front)[0]
    want = 0.0 if front else 180.0
    (ax, _), (bx, _) = motors()
    mx, rp = (ax if front else bx), gmi.motor_interface(MOTOR)['case']['bolts']['pcd'] / 2
    posts = stop_posts()

    def clear(turn):
        return all(math.hypot(mx + rp * math.cos(math.radians(-(d + turn))) - px, rp * math.sin(math.radians(-(d + turn))) - pz) >= DOWEL_POST_GAP
                   for d in RS04_DOWELS for px, pz in posts)
    turns = sorted((base + 36 * k for k in range(10)), key=lambda t: abs((-(RS04_HARNESS + t) - want + 180) % 360 - 180))
    return next(t for t in turns if clear(t)) % 360


def dowel_angles(front: bool = True):
    """The motor's two Ø5 locating holes (deg) where its turn puts them (the frame's dowel holes fix that turn)."""
    return [-(d + step_turn(front)) for d in RS04_DOWELS]


def harness_angle(front: bool = True) -> float:
    """Where the motor's harness leaves it (deg, from +x in x-z, about its own axis)."""
    return (-(RS04_HARNESS + step_turn(front)) + 180) % 360 - 180


@functools.lru_cache(maxsize=1)
def lug_clock():
    """The motors' lug pattern rotation (deg) that puts both stop posts between lug screws (10 x M4 on PCD 106)."""
    a_out, a_in = stop_post_angles()
    best = None
    for k in range(360):
        th = k * 0.5
        lugs = [th + 36 * j for j in range(10)]
        gap = min(min(abs(((a - l) + 180) % 360 - 180) for l in lugs) for a in (a_out, a_in))
        if best is None or gap > best[0]:
            best = (gap, th)
    return best[1], best[0]


UPPER_HUB_R, UPPER_EYE_R = 36.0, 20.0           # the link's end circles: they set its edges, and the stops' clearance


def upper_half_width(r: float) -> float:
    """The upper link's half-width at a distance r from the motor axis: its outline is the hull of the hub and eye
    circles (and the w0/w1 sides), so near the hub the circle's tangent sets it."""
    L, r0, r1 = P['l1'], UPPER_HUB_R, UPPER_EYE_R
    sb = (r0 - r1) / L                                    # the external tangent's slope
    tangent = (r0 - (r0 - r1) * r / L) / math.sqrt(1 - sb * sb)
    sides = P['upper_w0'] / 2 + (P['upper_w1'] - P['upper_w0']) / 2 * r / L
    return max(tangent, sides)


def edge_touch_angle(s: float, r: float | None = None) -> float:
    """The angle (deg, from the link's axis) at which a circle of radius s round a point at radius r (default the
    posts') touches the upper link's own straight edge: r sin(t) = half_width(r cos(t)) + s, solved by bisection."""
    r = P['stop_r'] if r is None else r
    lo, hi = 0.0, math.pi / 2
    for _ in range(60):
        t = (lo + hi) / 2
        if r * math.sin(t) < upper_half_width(r * math.cos(t)) + s:
            lo = t
        else:
            hi = t
    return math.degrees(hi)


def stop_post_angles():
    """Where the front motor's two stop posts sit (deg from +x about A): P['stop_beta'] past each stop angle, at
    P['stop_r']. The upper link meets a post's sleeve with a radial stop face (stop_dogs), so the post can sit anywhere
    its sleeve clears the link's own edge; it must, with room for the squeeze (review M6, D53)."""
    b = P['stop_beta']
    clear = b - edge_touch_angle(TPU_SLEEVE[0] / 2)
    if clear < 3.0:
        raise ValueError(f"stop_beta {b} deg: the sleeve clears the upper link's edge by only {clear:.1f} deg (>= 3)")
    return P['knee_out_deg'] + b, P['knee_in_deg'] - b


def stop_arm() -> float:
    """The stop force's lever about the motor's axis (mm). The sleeve (radius s, its pin at radius r) presses square on
    the link's radial stop face, so the force runs along the face's normal through the pin's axis, sqrt(r^2 - s^2) from
    the motor's axis. (Against the link's straight edge, as before D53, it was 31 mm: the post took 1.9 x T / 58 mm.)"""
    return math.sqrt(P['stop_r'] ** 2 - (TPU_SLEEVE[0] / 2) ** 2)


def stop_dog_angle() -> float:
    """The upper link's stop faces: radial, this far (deg) each side of its axis, tangent to the sleeve at the stop."""
    return P['stop_beta'] - math.degrees(math.asin(TPU_SLEEVE[0] / 2 / P['stop_r']))


def stop_contact_h() -> float:
    """How much of the link's thickness meets the sleeve (mm along y): from its inner face to the sleeve's top."""
    return STOP_SLEEVE_TOP - Y['upper'][0]


def stop_pin_y() -> tuple:
    """(bottom, top) y of each stop pin: STOP_PIN[2] down into the frame's web from its leg-side face."""
    y0 = Y['frame'][1] - STOP_PIN[2]
    return y0, y0 + STOP_PIN[1]


STOP_BOSS_R = 18.0                               # the hip frame's boss round each stop pin: a 10 mm wall round the Ø16 hole
                                                 # (the knee-out ones' ears: Ø36 is the most the frame takes and still fits
                                                 # the bed turned, 248.9 of 250 mm)
STOP_HOLE_PLAY = 0.05                            # mm on the radius: the pin's hole Ø16.1 as drawn (a printed hole closes up)
STOP_EAR_BACK = 40.0                             # mm: the knee-out posts' ears backed on the motor side, behind the web: the
                                                 # frame round the post at the 60 N m cap (E3o) needs it, and it buries the
                                                 # top flange's end, whose root the ear's lobe loaded (the frame's landing case:
                                                 # SF 1.13 with the lobe alone, 1.22 so; 1.33 before the stops were redone)
STOP_EAR_CLEAR = 66.0                            # ... outside this radius from the motor's axis (its case is Ø120)
STOP_EAR_FILLET = 3.5                            # ... that face rounded into the web's back face (to 2.5 mm off the motor)
STOP_FOOT_LAND = 0.5                             # mm: unqualified local shoulder land beyond the 3.5 mm blend, not a fit tolerance
STOP_EAR_CORNER = True                           # the knee-out lobe also blended into the flange's corner
GUSSET_RUNOUT = 12.0                             # mm: the frame's gussets between the motors run out tangent to the web
                                                 # this far below the old triangle's tip (z 28 -> 16; the cable pass is Ø18).
                                                 # The turn case's (E1) peak then sits at the bottom flange's square end, on
                                                 # its root (x 93, z -63). Tried there and dropped (2026-10-28, 17.75 kg): a
                                                 # 6 mm root fillet trimmed round the motors (a step: SF 1.20 against 1.77
                                                 # without), the web blended from the flange's corner into the ring (1.40:
                                                 # a stiffer end draws more), a backing block like the knee-out ears' (a
                                                 # knife edge under the flange: 0.51) and the flanges 1.5 mm thicker
                                                 # towards the motors (1.51); a 15 x 5 mm snipe at the bottom flange's ends
                                                 # gave 1.81 but took the landing case (R1) from 1.6 to 1.35; a variable-
                                                 # radius root fillet (6 mm, shrinking to 1 over the motors) 1.66, its peak
                                                 # over the motor where the fillet is thinnest. Whatever
                                                 # stiffens the flange's end draws more into that corner; a sharp re-entrant
                                                 # corner, whose 4 mm value moves 10-15 % with small changes nearby
FLANGE_T, FLANGE_X = 13.0, 95.0                  # the hip frame's top and bottom flanges: thickness, half-length (mm).
                                                 # They carry the leg to the body across the print's layers (it prints
                                                 # web-down): 7 mm gave SF 0.75 in a landing across the layers, 13 about 1.3
# Issue #29 (2026-10-31, 18.75 kg a leg, the corrected out-of-plane loads): the turn case (E1) read SF 1.50 at 4 mm on
# the recording host (1.59 on the x86 one), its peak at the bottom flange's square root (x 93). Screened at 4 mm:
#   root_r 5 alone                    E1 1.50 (the fillet over the motors is thin; the peak stays at the root)
#   root_r 6, dz 3, 16 / 16           R1 2.02, E1 1.96, E3o 2.59, E3i 2.75, R3o 1.27
#   bent 5052 flanges (SendCutSend)   no 5052 sheet meets the root moment and still clears the tray and the cheeks'
#                                     flange with the inserts where they are (research/hip-frame-29/bent-flange-check.json)
#   print on its end (layers x)       passes every case on the layers' bond, but stands 274 mm: not on the 250 mm bed
# then cad-agent optimise (NSGA-II, 36 trials, research/hip-frame-29): 14 of the 36 failed the body or bed check before
# any FEA. Trials 1, 8 (and 30, its repeat), 25, 28, 32 and 34 met every case; these two led (4 mm, first host):
#   trial 1  root_r 7.5, dz 1.5, 13 / 18   R1 2.05, E1 2.06, E3o 2.42, E3i 2.75, R3o 1.19, 1106 g   <- HIP below
#   trial 8  root_r 7, dz 2.5, 13 / 17     R1 2.01, E1 2.05, E3o 2.41, E3i 2.75, R3o 1.18, 1101 g
# Trial 1 on the recording host reads R1 2.00 and E1 2.08 at 4 mm, but 1.79 and 1.81 at 3 mm. Its peak has moved to the
# tip of each knee-out ear's backing block, where it ends on the web's motor face (x +-120, z 45, r 64 from the motor):
# a sharp corner, so it is not converged. Two fixes there failed: the block run on to the ear's edge (E1 1.33: a knife
# edge at r 66) and a revolved fillet round the boss side (the mesher refused its slivers). Next: a fillet along the
# whole foot of the block (on a local solid), checked at 3 and 2.5 mm. The stop_foot_r candidate below is
# unqualified until fresh geometry/interfaces and strength evidence have been accepted.
HIP = {                                          # the hip frame's shape beyond the body interface (issue #29's sweep;
    'top_t': FLANGE_T,                           # GYROPUP_HIP_PARAMS, a JSON file, overrides it). Each flange's thickness:
    'bottom_t': 18.0,                            # it grows outwards (the inner face stays at ring + flange_dz) and the web
                                                 # with it, so the flange's root is that deep. The interface does not move:
                                                 # the inserts stay at frame_mounts() (FLANGE_T), the mount plane at the
                                                 # centre plane.
    'haunch': 0.0,                               # 0: the extra thickness runs the flange's whole length; L > 0: it tapers
                                                 # off L mm from the web (a haunch at the root, where the bending peaks)
    'flange_dz': 1.5,                            # mm: both flanges moved out from the motors' ring (their inner faces at
                                                 # +-(ring + dz)), which leaves room for a root fillet over the motors
    'root_r': 7.5,                               # mm: the flanges' roots on the motor side rounded, up to this radius and
    'root_gap': 0.75,                            # ... less where a motor's can (OD) comes within root_gap of the fillet
    'stop_foot_r': STOP_EAR_FILLET,               # issue #8 candidate: whole outer-foot blend; native interfaces,
                                                 # clearance and strength are unverified (0 = retained baseline).
    'bed_clip': True,                            # the bottom flange's outer corners cut back to the 45 deg lines through
                                                 # today's corners (|x| + |z| <= FLANGE_X + ring + FLANGE_T), so the frame
                                                 # still fits the bed turned (printplan.fits: 248.9 of 250 mm)
}
if os.environ.get('GYROPUP_HIP_PARAMS'):
    HIP.update(json.loads(Path(os.environ['GYROPUP_HIP_PARAMS']).read_text()))


def frame_ring_r() -> float:
    """The hip frame's ring round each motor (mm): clear of the lug screws and of the 61812's seat."""
    b = gmi.motor_interface(MOTOR)['case']['bolts']
    return max(b['pcd'] / 2 + gmi.clear(b['thread']) + 4.5, AC['bearing_od'] / 2 + 6)


def frame_mounts() -> dict:
    """Where the hip frame is carried (the body, or the test rig's carriage plate): six M5 heat-set inserts in the
    flange ends, (x, z) mm in the leg's frame, axes along y. The mount plane is the flange end faces at
    y = Y['centre_plane']; the carrier sits on the -y side of it and its screws go in along +y."""
    zf = frame_ring_r()
    return {'plane_y': Y['centre_plane'], 'thread': 'M5', 'pilot_depth': 11.0, 'boss_r': 7.0, 'boss_len': 12.0,
            'inserts_xz': [(x, s * (zf + FLANGE_T / 2 + 1.5)) for s in (1, -1) for x in (-FLANGE_X + 12, 0.0, FLANGE_X - 12)]}


class HipFootBlendError(RuntimeError):
    """Failed native construction with owned diagnostic shapes, never a valid candidate."""

    def __init__(self, context, shapes):
        super().__init__('Backing-foot fillet construction failed')
        self.foot_context = context
        self.foot_shapes = shapes


def _foot_topology(shape, name, *, single=True):
    """Reject unsafe operands, including a BRepCheck-valid self-intersection."""
    from OCP.BOPAlgo import BOPAlgo_CheckerSI
    from OCP.BRep import BRep_Tool
    from OCP.TopTools import TopTools_ListOfShape

    solids = shape.Solids()
    if not solids or (single and len(solids) != 1) or not shape.isValid():
        raise ValueError(f'{name} has invalid topology ({len(solids)} solids)')
    if not shape.Shells() or not all(BRep_Tool.IsClosed_s(s.wrapped) for s in shape.Shells()):
        raise ValueError(f'{name} has an open shell')
    args = TopTools_ListOfShape()
    args.Append(shape.wrapped)
    check = BOPAlgo_CheckerSI()
    check.SetArguments(args)
    check.SetRunParallel(False)
    check.SetNonDestructive(True)
    check.Perform()
    if check.HasErrors() or check.HasWarnings() or check.DS().Interferences().Size():
        raise ValueError(f'{name} failed the self-interference check')
    peak = max(BRep_Tool.Tolerance_s(t.wrapped)
               for t in shape.Vertices() + shape.Edges() + shape.Faces())
    # The source polygon is rounded to four decimal places in mm. Never
    # increase a BREP tolerance to heal the shape or to accept a clearance.
    if not math.isfinite(peak) or peak > 1e-4:
        raise ValueError(f'{name} exceeds the backing polygon precision ({peak} mm)')
    return {'valid': True, 'solids': len(solids), 'max_tolerance_mm': peak, 'interferences': 0}


def _foot_volume(shape, estimates=None):
    """Adaptive surface integration for differences of full-frame volumes."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    props = GProp_GProps()
    error = BRepGProp.VolumeProperties_s(shape.wrapped, props, 1e-10)
    volume = props.Mass()
    if not 0 <= error <= 1e-10 or not math.isfinite(volume) or volume <= 0:
        raise ValueError('Invalid or unconverged backing-foot volume')
    if estimates is not None:
        estimates.append(error)
    return volume


def _foot_empty(shape, message):
    if not shape.isValid() or shape.Solids() or shape.Volume() != 0:
        raise ValueError(message)


def _foot_corner_edge(x, z, plane, radius, normal):
    """Exact rational quarter circle. Keep the pole as a surface of revolution.

    Rotating a native circle here can give a horn torus (major = minor
    radius). The failed operand had 14 mm vertex tolerances at such a corner.
    The middle pole is the tangent intersection, with weight cos(45 degrees).
    """
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.Geom import Geom_BezierCurve
    from OCP.TColgp import TColgp_Array1OfPnt
    from OCP.TColStd import TColStd_Array1OfReal
    from OCP.gp import gp_Pnt

    nx, nz = normal
    poles = TColgp_Array1OfPnt(1, 3)
    poles.SetValue(1, gp_Pnt(x, plane - radius, z))
    poles.SetValue(2, gp_Pnt(x, plane, z))
    poles.SetValue(3, gp_Pnt(x + radius * nx, plane, z + radius * nz))
    weights = TColStd_Array1OfReal(1, 3)
    for i, weight in enumerate((1., math.sqrt(.5), 1.), 1):
        weights.SetValue(i, weight)
    return BRepBuilderAPI_MakeEdge(Geom_BezierCurve(poles, weights)).Edge()


def _rounded_foot(footprint, low, plane, radius, shoulder):
    """Construct the complete backing before restoring the cylindrical cut.

    A quarter cylinder follows each straight source edge. Sweep the same
    profile between successive outward normals at the convex corners.
    shoulder is the real offset solid used by the contact-ownership check.
    """
    from cadquery.occ_impl.shapes import TOLERANCE
    from OCP.BRep import BRep_Tool
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Vec

    if (not math.isfinite(radius) or radius <= 0 or low >= plane - radius
            or len(footprint) < 3 or footprint != _hull(footprint)):
        raise ValueError('Expected a full-depth backing and source convex hull')

    def on_plane(face, y):
        box = face.BoundingBox()
        return max(abs(box.ymin - y), abs(box.ymax - y)) <= TOLERANCE

    block = yslab(footprint, low, plane - radius).val()
    faces = [f for f in block.Faces() if not on_plane(f, plane - radius)]
    faces.extend(f for f in shoulder.Faces() if not on_plane(f, plane))
    land, = [f for f in shoulder.Faces() if on_plane(f, plane)]
    inner = (cq.Workplane('XZ', origin=(0, plane, 0)).polyline(footprint)
             .close().offset2D(radius, kind='arc').val())
    faces.append(cq.Face.makeFromWires(land.outerWire(), [inner]))

    edges = list(zip(footprint, footprint[1:] + footprint[:1]))
    normals = []
    for (x, z), (ex, ez) in edges:
        dx, dz = ex - x, ez - z
        length = math.hypot(dx, dz)
        normals.append((dz / length, -dx / length))
    t = radius / math.sqrt(2.)
    for i, ((x, z), (ex, ez)) in enumerate(edges):
        nx, nz = normals[i]
        px, pz = normals[i - 1]
        turn = math.atan2(px * nz - pz * nx, px * nx + pz * nz)
        if not 0 < turn < math.pi:
            raise ValueError('Backing-foot corner must be strictly convex')
        arc = cq.Edge.makeThreePointArc(
            (x, plane - radius, z),
            (x + nx * (radius - t), plane - radius + t, z + nz * (radius - t)),
            (x + nx * radius, plane, z + nz * radius))
        side = BRepPrimAPI_MakePrism(arc.wrapped, gp_Vec(ex - x, 0, ez - z)).Shape()
        axis = gp_Ax1(gp_Pnt(x, plane, z), gp_Dir(0, -1, 0))
        edge = _foot_corner_edge(x, z, plane, radius, (px, pz))
        corner = BRepPrimAPI_MakeRevol(edge, axis, turn, True).Shape()
        faces.extend((cq.Shape.cast(side), cq.Shape.cast(corner)))

    shell = cq.Shell.makeShell(faces)
    if (shell.ShapeType() != 'Shell' or not BRep_Tool.IsClosed_s(shell.wrapped)
            or len(shell.Faces()) != len(faces)):
        raise ValueError('Backing-foot construction did not close with every face')
    return cq.Solid.makeSolid(shell)


def _foot_motor_cuts(mx, plane, radius):
    """Keep the existing protected void and trim the entire backing to R66."""
    low = plane - STOP_EAR_BACK - 1
    void = ycyl(STOP_EAR_CLEAR - STOP_EAR_FILLET, low, plane + 1, mx)
    cut = ycyl(STOP_EAR_CLEAR, low, plane + radius + 1, mx)
    return void.val(), cut.val()


def _backing_foot_blend(web, back, uncut_back, footprint, plane_y, radius, motor_void, motor_cut):
    """Blend the sharp outer back/web contact, owned by the actual source-built back.

    The existing cylindrical motor-side round stays separate. TOLERANCE is the
    CadQuery representation tolerance, not an engineering clearance allowance.
    """
    from cadquery.occ_impl.shapes import TOLERANCE
    joined = web.union(back).val()
    if len(joined.Solids()) != 1 or not joined.isValid():
        raise ValueError('Backing-foot input must be one valid solid')
    joined = joined.Solids()[0]
    # The old web has less than one radius of support at four failed edges.
    # Add a real, bounded shoulder; construct the full foot before the motor cut.
    # Neither the temporary uncut block nor any construction material is kept.
    width = radius + STOP_FOOT_LAND
    shoulder = (cq.Workplane('XZ', origin=(0, plane_y + radius, 0))
                .polyline(footprint).close().offset2D(width, kind='arc').extrude(radius))
    local = shoulder.union(uncut_back).val()
    if len(local.Solids()) != 1 or not local.isValid():
        raise ValueError('Local backing-foot support must be one valid solid')
    local = local.Solids()[0]
    owners = [(face, face.BoundingBox()) for face in uncut_back.val().Faces()
              if face.geomType() == 'PLANE' and abs(face.normalAt().y) <= TOLERANCE]
    selected, records = [], []
    for edge in local.Edges():
        bb = edge.BoundingBox()
        if abs(bb.ymin - plane_y) > TOLERANCE or abs(bb.ymax - plane_y) > TOLERANCE:
            continue
        faces = edge.ancestors(local, 'Face').Faces()
        web_faces = [face for face in faces if face.geomType() == 'PLANE'
                     and face.normalAt().y < -1 + TOLERANCE]
        sides = [face for face in faces if face.geomType() == 'PLANE'
                 and abs(face.normalAt().y) <= TOLERANCE]
        if not web_faces or not sides:
            continue
        samples = [edge.positionAt(t) for t in (0.0, 0.5, 1.0)]
        matches = [face for face, bounds in owners if all(
            bounds.xmin-TOLERANCE <= point.x <= bounds.xmax+TOLERANCE
            and bounds.ymin-TOLERANCE <= point.y <= bounds.ymax+TOLERANCE
            and bounds.zmin-TOLERANCE <= point.z <= bounds.zmax+TOLERANCE
            and cq.Vertex.makeVertex(*point.toTuple()).distance(face) <= TOLERANCE for point in samples)]
        if not matches:
            continue
        if len(faces) != 2 or len(web_faces) != 1 or len(sides) != 1 or len(matches) != 1:
            raise ValueError('Backing-foot contact ownership is ambiguous')
        if edge.geomType() != 'LINE':
            raise ValueError('Outer backing-foot contact is not a source polygon edge')
        # A reentrant foot has material in both cross-quadrants; a convex edge does not.
        delta = (sides[0].normalAt() - web_faces[0].normalAt()).normalized()
        probe = min(radius / 10, edge.Length() / 100)
        if probe <= 10 * TOLERANCE or not all(local.isInside(
                samples[1] + delta * (sign * probe), TOLERANCE) for sign in (-1, 1)):
            raise ValueError('Backing-foot edge is not an unambiguous concave contact')
        selected.append(edge)
        records.append({'type': edge.geomType(), 'length_mm': edge.Length(),
                        'start_mm': list(samples[0].toTuple()), 'end_mm': list(samples[-1].toTuple()),
                        'centre_mm': list(samples[1].toTuple()), 'source_owner': 'backing-block outer side'})
    if len(selected) != len(footprint):
        raise ValueError('Full source polygon backing-foot contact was not selected')
    shapes = {'unfilleted-local': local, 'source-back': uncut_back.val(), 'retained-base': joined}
    join_state = {}
    stage = 'rounded backing'
    try:
        low = uncut_back.val().BoundingBox().ymin
        rounded = _rounded_foot(footprint, low, plane_y, radius, shoulder.val())
        shapes['rounded-local'] = rounded
        _foot_topology(rounded, stage)
        _foot_empty(local.cut(rounded), 'Backing-foot blend removed supported material')
        estimates = []
        fillet_added = _foot_volume(rounded, estimates) - _foot_volume(local, estimates)
        if not math.isfinite(fillet_added) or fillet_added <= 0:
            raise ValueError('Backing-foot blend added no material')

        # Carry the complete backing through the original cylindrical cut.
        # Subtracting its coincident source first created an invalid thin shell.
        stage = 'full-depth motor cut'
        bounds = motor_cut.BoundingBox()
        if bounds.ymin >= low or bounds.ymax <= plane_y + radius:
            raise ValueError('Motor cut does not span the complete backing')
        support = rounded.cut(motor_cut)
        shapes['trimmed-backing'] = support
        _foot_topology(support, stage)
        _foot_empty(support.intersect(motor_cut), 'Backing-foot cut left material inside the motor cylinder')

        stage = 'post-blend rejoin'
        raw = joined.fuse(support)
        shapes['raw-finished'] = raw
        join_state['before_refinement'] = _foot_topology(raw, 'Raw rejoin')
        finished = raw.clean()
        shapes['finished-local'] = finished
        join_state['after_refinement'] = _foot_topology(finished, 'Refined rejoin')

        stage = 'retained material and shoulder bounds'
        removed = joined.cut(finished)
        _foot_empty(removed, 'Backing-foot rejoin removed retained material')
        added = finished.cut(joined)
        shapes['rounded-addition'] = added
        _foot_topology(added, 'Net shoulder growth', single=False)
        gain = _foot_volume(added, estimates)
        balance = _foot_volume(finished, estimates) - _foot_volume(joined, estimates) - gain
        if abs(balance) > 1e-3:
            raise ValueError('Backing-foot rejoin has inconsistent volume')
        envelope = (cq.Workplane('XZ', origin=(0, plane_y + radius, 0))
                    .polyline(footprint).close().offset2D(width, kind='arc').extrude(2 * radius).val())
        _foot_empty(added.cut(envelope), 'Backing-foot growth escaped the shoulder')
        intrusion = added.intersect(motor_void)
        _foot_empty(intrusion, 'Backing-foot blend enters the retained motor-clearance region')
    except Exception as error:
        raise HipFootBlendError(
            {'radius_mm': radius, 'edges': records, 'stage': stage,
             'shoulder_width_mm': width, 'shoulder_depth_mm': radius, 'join_state': join_state,
             'status': 'FAILED_CONSTRUCTION; no candidate qualification'}, shapes) from error
    return cq.Workplane(obj=finished), {'radius_mm': radius, 'edges': records,
                                      'shoulder_land_mm': STOP_FOOT_LAND, 'shoulder_width_mm': width,
                                      'shoulder_depth_mm': radius, 'fillet_added_mm3': fillet_added,
                                      'join_state': join_state,
                                      'removed_mm3': removed.Volume(), 'added_mm3': gain,
                                      'volume_residual_mm3': balance,
                                      'max_relative_volume_error_estimate': max(estimates),
                                      'motor_void_intrusion_mm3': intrusion.Volume()}


def hip_frame(foot_diagnostics=None):
    """The hip frame (printed PA6-CF): one web holding both motors on their output-side lugs (10 x M4) and a 61812
    support bearing each around the output adapters' journals, so leg bending goes into the frame, not into the
    motors' 61810. Flanges top and bottom run inwards to the body's centre plane and carry it (6 x M5 inserts in
    their ends: the body, or the test rig's carriage; frame_mounts()). Four stop posts limit the upper links: Ø16 steel
    pins 23 mm into blind holes in the web, TPU sleeves over them (D53). A cable pass between the motors for the wheel
    and motor leads. Printed web-down: it fits the bed turned 45 deg."""
    foot_radius = float(HIP['stop_foot_r'])
    if not math.isfinite(foot_radius) or foot_radius < 0:
        raise ValueError('Backing-foot radius must be finite and nonnegative')
    foot_reports = []
    yf0, yf1 = Y['frame']
    b = gmi.motor_interface(MOTOR)['case']['bolts']
    ring_r = frame_ring_r()
    (ax, _), (bx, _) = motors()
    fl_x = FLANGE_X
    t_of = {1: HIP['top_t'], -1: HIP['bottom_t']}            # each flange's thickness (HIP)
    fl_t = t_of[1]                                           # the top one's, which the stop ears' lobes meet
    web = ycyl(ring_r, yf0, yf1, ax).union(ycyl(ring_r, yf0, yf1, bx)).union(
        cq.Workplane('XY').box(2 * ax, yf1 - yf0, 2 * ring_r).translate((0, (yf0 + yf1) / 2, 0)))
    zf = ring_r + HIP['flange_dz']                           # flanges: z from zf .. zf + t (above the motors' Ø120)
    z_lo, z_hi = -(zf + t_of[-1]), zf + t_of[1]
    web = web.union(cq.Workplane('XY').box(2 * fl_x, yf1 - yf0, z_hi - z_lo).translate((0, (yf0 + yf1) / 2, (z_hi + z_lo) / 2)))
    mt = frame_mounts()
    yc = mt['plane_y']
    for s in (1, -1):
        t = t_of[s]
        if HIP['haunch'] > 0 and t > FLANGE_T:               # the extra thickness only near the root, tapering off
            fl = cq.Workplane('XY').box(2 * fl_x, yf0 - yc, FLANGE_T).translate((0, (yf0 + yc) / 2, s * (zf + FLANGE_T / 2)))
            L = min(HIP['haunch'], yf0 - yc)
            wedge = [(yf0 + 0.01, s * (zf + FLANGE_T - 0.01)), (yf0 + 0.01, s * (zf + t)), (yf0 - L, s * (zf + FLANGE_T - 0.01))]
            fl = fl.union(cq.Workplane('YZ', origin=(-fl_x, 0, 0)).polyline(wedge).close().extrude(2 * fl_x))
        else:
            fl = cq.Workplane('XY').box(2 * fl_x, yf0 - yc, t).translate((0, (yf0 + yc) / 2, s * (zf + t / 2)))
        web = web.union(fl)
        for x, zb in mt['inserts_xz']:                         # end bosses with M5 inserts (the body or the rig)
            if zb * s > 0:
                boss = ycyl(mt['boss_r'], yc, yc + mt['boss_len'], x, zb)
                web = web.union(boss).cut(ycyl(FAST[mt['thread']]['insert_pilot'] / 2, yc - 1, yc + mt['pilot_depth'], x, zb))
        # a gusset between the motors (x = 0, where no motor is) from the flange down the web's inner face; its edge
        # runs out tangent to the web (a quadratic curve through the old triangle's tip, GUSSET_RUNOUT further down):
        # the triangle's sharp tip on the web was the frame's peak in the turn case (E1)
        web = web.union(yslab([(-3.5, s * zf), (3.5, s * zf), (3.5, s * (zf - 34)), (-3.5, s * (zf - 34))], yf0 - 0.01, yf0 + 0.01))
        p0, pc, p2 = (yc + 18, zf), (yf0 + 0.01, zf - 34), (yf0 + 0.01, zf - 34 - GUSSET_RUNOUT)
        edge = [p0] + ([tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t ** 2 * c for a, b, c in zip(p0, pc, p2))
                        for t in (k / 12 for k in range(1, 12))] + [p2] if GUSSET_RUNOUT > 0 else [pc])
        g = cq.Workplane('YZ', origin=(-3.5, 0, 0)).polyline([(yf0 + 0.01, s * zf)] + [(y_, s * z_) for y_, z_ in edge]).close().extrude(7.0)
        web = web.union(g)
    circle = lambda cx, cz, r: [(cx + r * math.cos(2 * math.pi * k / 48), cz + r * math.sin(2 * math.pi * k / 48)) for k in range(48)]
    for k, (px, pz) in enumerate(stop_posts()):               # bosses round the stop posts; the knee-out ones stand out past
        web = web.union(ycyl(STOP_BOSS_R, yf0, yf1, px, pz))   # the motor's ring, so each is blended into the ring and the
        if k < 2:                                              # flange's corner (their hull): a round boss there left
            mx, sx = (ax, 1) if k == 0 else (bx, -1)           # notches the stop's push tore at (cad/leg_studies.py E3o)
            # (the polygon encloses the boss by 0.3 mm and takes the ring and the corner 1 mm inside them, so it meets
            # each at an angle: tangent seams there left slivers the print's STL could not close)
            lobe = _hull(circle(px, pz, STOP_BOSS_R + 0.3) + circle(mx, 0.0, ring_r - 1.0)
                         + ([(sx * (fl_x - 1.0), zf + fl_t - 1.0)] if STOP_EAR_CORNER else []))
            web = web.union(yslab(lobe, yf0, yf1))
            if STOP_EAR_BACK > 0:                              # and backed on the motor side, outside the motor's Ø120: the
                # hull of the boss and the flange's end face (not of the ring: hugging the motor it thinned to a knife
                # edge, which the frame's landing case tore at), so it also fills the corner of the flange's end; its
                # face towards the motor rounded into the web (a square step there tore in the landing case too)
                blk = _hull(circle(px, pz, STOP_BOSS_R + 0.3) + [(sx * (fl_x - 1.0), zf + 0.5), (sx * (fl_x - 1.0), zf + fl_t - 1.0)])
                uncut_back = yslab(blk, yf0 - STOP_EAR_BACK, yf0 + 0.01)
                back = uncut_back.cut(ycyl(STOP_EAR_CLEAR, yf0 - STOP_EAR_BACK - 1, yf0 + 1, mx))
                f, rc = STOP_EAR_FILLET, STOP_EAR_CLEAR
                prof = [(mx + rc, yf0 + 0.01), (mx + rc - f, yf0 + 0.01)]
                prof += [(mx + rc - f + f * math.cos(math.radians(90 - 90 * k / 8)), yf0 - f + f * math.sin(math.radians(90 - 90 * k / 8))) for k in range(9)]
                ring = cq.Workplane('XY').polyline(prof).close().revolve(360, (mx, 0, 0), (mx, 1, 0))
                if foot_radius:
                    # Preserve the smallest radius reached by the existing motor-side round.
                    motor_void, motor_cut = _foot_motor_cuts(mx, yf0, foot_radius)
                    web, report = _backing_foot_blend(
                        web, back, uncut_back, blk, yf0, foot_radius, motor_void, motor_cut)
                    foot_reports.append(dict(report, side=sx, motor_x_mm=mx))
                else:
                    web = web.union(back)
                web = web.union(ring.intersect(yslab(blk, yf0 - f - 1.0, yf0 + 0.02)))
    if foot_radius:
        from cadquery.occ_impl.shapes import TOLERANCE
        if len(foot_reports) != 2 or {row['side'] for row in foot_reports} != {-1, 1}:
            raise ValueError('Both mirrored backing feet must be blended')
        def signature(edge, side):
            return [edge['length_mm'], *(side * edge['centre_mm'][0], *edge['centre_mm'][1:]),
                    *(side * edge['start_mm'][0], *edge['start_mm'][1:]),
                    *(side * edge['end_mm'][0], *edge['end_mm'][1:])]
        left, right = foot_reports
        unmatched = [signature(edge, right['side']) for edge in right['edges']]
        for edge in left['edges']:
            row = signature(edge, left['side'])
            matches = []
            for i, other in enumerate(unmatched):
                reversed_ends = other[:4] + other[7:] + other[4:7]
                if any(all(abs(a-b) <= TOLERANCE for a,b in zip(row, candidate))
                       for candidate in (other, reversed_ends)):
                    matches.append(i)
            if len(matches) != 1:
                raise ValueError('Backing-foot selections are not unambiguously mirrored')
            unmatched.pop(matches[0])
        if unmatched:
            raise ValueError('Backing-foot selection omitted a mirrored contact')
    if foot_diagnostics is not None:
        foot_diagnostics.update({'radius_mm': foot_radius, 'blocks': foot_reports,
                                 'qualification': 'geometry candidate; interfaces/clearance/strength unverified'})
    if HIP['root_r'] > 0:                                    # the flanges' roots rounded on the motor side (HIP)
        for s_ in (1, -1):
            web = web.union(root_fillet(s_, zf, yf0, fl_x, (ax, bx)))
    # the motors: lug screws (counterbored from the leg side, deep so a stocked length engages), the bore
    for mx, front in ((ax, True), (bx, False)):
        for a in lug_angles(front):
            x, z = mx + b['pcd'] / 2 * math.cos(math.radians(a)), b['pcd'] / 2 * math.sin(math.radians(a))
            web = web.cut(ycyl(gmi.clear(b['thread']) / 2, yf0 - 1, yf1 + 1, x, z))
            web = web.cut(ycyl(gmi.clear(b['thread']) * 0.95, yf1 - LUG_CB, yf1 + 1, x, z))
        for a in dowel_angles(front):                        # Ø5 steel dowels into the motor's locating holes
            x, z = mx + b['pcd'] / 2 * math.cos(math.radians(a)), b['pcd'] / 2 * math.sin(math.radians(a))
            web = web.cut(ycyl(2.5 + PRINT_HOLE_COMP / 2 + 0.015, yf0 - 1, yf0 + 12.0, x, z))   # a close fit once printed,
            # epoxy-bonded: the dowel locates the motor in its H7 hole; in the plastic a press would split the web (D74)
        web = web.cut(ycyl(AC['bearing_od'] / 2 + 0.3, yf0 - 1, Y['bearing'][0], mx))          # the 61812 slides in from the
        web = web.cut(ycyl(AC['bearing_od'] / 2, Y['bearing'][0] - 0.01, Y['bearing'][1], mx))   # motor side, is pressed for its
        web = web.cut(ycyl(AC['lip_d'] / 2, Y['bearing'][1] - 0.01, yf1 + 1, mx))              # last 10 mm, stops on the lip
    # stop posts: blind holes for the Ø16 steel pins, 23 deep from the leg-side face (a 1.1 mm floor on the motor side,
    # bridged in the print); a light fit dialled on the post coupon, the pin bonded with structural epoxy (D53, D74)
    for (px, pz) in stop_posts():
        web = web.cut(ycyl(STOP_PIN[0] / 2 + STOP_HOLE_PLAY, yf1 - STOP_PIN[2], yf1 + 1, px, pz))
        web = web.cut(mouth_chamfer(STOP_PIN[0] / 2 + STOP_HOLE_PLAY, yf1, -1, px, pz))   # the mouth is on the bed
    web = web.cut(ycyl(9.0, yf0 - 1, yf1 + 1, 0.0, 0.0))                # cable pass between the motors
    # a relief in the leg-side face at the bottom, between the motors: the wheel link's hub end (5 mm proud of the
    # frame's face plane, the circlip's land) passes here at the leg's shortest, and a power cut squeezes the knee-out
    # stops' TPU up to 7.4 deg further (D39)
    hub_y = Y['hub'][0]
    r_top, r_bot = -(ring_r + FLANGE_T) + 22.0, z_lo - 2.0   # its top where the hub passes; its floor below the frame
    web = web.cut(cq.Workplane('XY').box(64.0, yf1 + 1 - (hub_y - 1.5), r_top - r_bot).translate((0.0, (yf1 + 1 + hub_y - 1.5) / 2, (r_top + r_bot) / 2)))
    if HIP['bed_clip'] and zf + t_of[-1] > ring_r + FLANGE_T:   # the bottom corners back on today's 45 deg lines (bed fit),
                                                                 # whenever the bottom face stands out past today's
        d = fl_x + ring_r + FLANGE_T
        for sx in (1, -1):
            tri = [(sx * (d - (zf + t_of[-1]) - 1.0), z_lo - 1.0), (sx * (fl_x + 1.0), z_lo - 1.0), (sx * (fl_x + 1.0), -(d - fl_x - 1.0))]
            web = web.cut(yslab(tri, yc - 1.0, yf1 + 1.0))
    return web


def root_fillet_r(x, zf, motors_x):
    """The root fillet's radius at x (mm): HIP['root_r'], less where a motor's can (gmi OD) would come within
    HIP['root_gap'] of the fillet's edge on the web face (zf - r), never under 0.5."""
    rc = gmi.motor_interface(MOTOR)['od'] / 2
    r = HIP['root_r']
    for mx in motors_x:
        if abs(x - mx) < rc:
            r = min(r, zf - HIP['root_gap'] - math.sqrt(rc * rc - (x - mx) ** 2))
    return max(0.5, r)


def root_fillet(s, zf, yf0, fl_x, motors_x, step=2.5):
    """A variable-radius fillet in the corner between a flange's inner face (z = s * zf) and the web's motor-side face
    (y = yf0), along x from -fl_x to fl_x: a loft through its quarter-round sections (root_fillet_r), each reaching
    0.2 mm into the flange and the web so it fuses."""
    xs = [-fl_x + k * step for k in range(int(round(2 * fl_x / step)) + 1)]
    wires = []
    for x in xs:
        r = root_fillet_r(x, zf, motors_x)
        cy, cz = yf0 - r, zf - r                                     # the round's centre (z for the top flange)
        arc = [(cy + r * math.cos(math.radians(a)), cz + r * math.sin(math.radians(a))) for a in range(90, -1, -10)]
        pts = [(yf0 + 0.2, zf + 0.2)] + [(arc[0][0], zf + 0.2)] + arc[1:-1] + [(yf0 + 0.2, arc[-1][1])]
        w = cq.Workplane('YZ', origin=(x, 0, 0)).polyline([(y_, s * z_) for y_, z_ in pts]).close().wires().val()
        wires.append(w)
    return cq.Workplane('XY').add(cq.Solid.makeLoft(wires, True))


def stop_posts():
    """(x, z) of the four stop posts on the frame."""
    (ax, _), (bx, _) = motors()
    a_out, a_in = stop_post_angles()
    r = P['stop_r']
    pts = []
    for a in (a_out, a_in):
        pts.append((ax + r * math.cos(math.radians(a)), r * math.sin(math.radians(a))))
        pts.append((bx - r * math.cos(math.radians(a)), r * math.sin(math.radians(a))))   # mirrored about x = 0
    return pts


HUB_HEAD_CB = (10.0, 5.5)    # the upper links' hub counterbores for the M5 x 40 heads (Ø8.5 x 5): Ø, depth; 15.5 mm of
                             # each screw then goes into the adapter's 16 mm threads
STOP_DOG_R = 70.0            # the upper link's stop faces run flat out to this radius from the motor's axis: past the
                             # sleeve's contact (stop_arm(), 57.8 mm) by more than the squeezed patch's half-width
STOP_DOG_TAPER_X = 110.0     # ... and their backs taper straight into the link's edge here, along its axis (a shallow
                             # 16 deg step: an arc meeting the edge square made a notch that cost the link's landing case
                             # 15 %, cad/leg_studies.py R1)
STOP_DOG_FILLET = 10.0       # the faces' roots, where they leave the link's edge, rounded (mm)


def _arc_pts(c, r, a0, a1, n=8):
    """Points on a circle (centre c, radius r) from angle a0 to a1 (rad), the ends included."""
    return [(c[0] + r * math.cos(a0 + (a1 - a0) * k / n), c[1] + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]


def stop_dogs():
    """The upper link's two stop faces (D53), in its own frame: by the hub on each edge, a radial face at
    +-stop_dog_angle() from its axis out to STOP_DOG_R, its tip rounded, its back a straight taper into the link's edge
    at STOP_DOG_TAPER_X, its root filleted into the edge. A post's sleeve is pushed square to the face, so the stop's
    force acts stop_arm() from the motor's axis and the face does not slide on the TPU. One part is both the front and
    the rear link (turned, not mirrored), and each face is the knee-out stop of one and the knee-in stop of the other:
    the two faces mirror."""
    a = math.radians(stop_dog_angle())
    f = (math.cos(a), math.sin(a))                                   # along the face, outwards
    tip_r = 3.0                                                      # the tip's round: no edge into the TPU
    t_far = (STOP_DOG_TAPER_X, upper_half_width(STOP_DOG_TAPER_X) - 1.0)   # the taper ends 1 mm inside the edge
    # the tip: a round of tip_r tangent to the face and to the taper
    p_end = (STOP_DOG_R * f[0], STOP_DOG_R * f[1])
    g = (t_far[0] - p_end[0], t_far[1] - p_end[1])
    g = (g[0] / math.hypot(*g), g[1] / math.hypot(*g))               # along the taper, outwards
    turn = math.acos(max(-1.0, min(1.0, f[0] * g[0] + f[1] * g[1])))
    back = tip_r * math.tan(turn / 2)                                # the round's tangent points sit this far from the corner
    n_in = (f[1], -f[0])                                             # the face's inward normal (towards the link's axis)
    t1 = (p_end[0] - back * f[0], p_end[1] - back * f[1])
    ctr = (t1[0] + tip_r * n_in[0], t1[1] + tip_r * n_in[1])
    tip = _arc_pts(ctr, tip_r, math.atan2(-n_in[1], -n_in[0]), math.atan2(-n_in[1], -n_in[0]) - turn)
    # the root: a fillet between the link's edge (towards the hub) and the face (outwards) where the face leaves the edge
    sb = (UPPER_HUB_R - UPPER_EYE_R) / P['l1']
    e = (-math.sqrt(1 - sb * sb), sb)                                # the edge's direction towards the hub
    z0 = UPPER_HUB_R / math.sqrt(1 - sb * sb)                        # the edge line: z = z0 + e_z / e_x * x
    x0 = z0 / (math.tan(a) + sb / math.sqrt(1 - sb * sb))           # where the face's line meets the edge's
    X0 = (x0, x0 * math.tan(a))
    half = math.acos(max(-1.0, min(1.0, e[0] * f[0] + e[1] * f[1]))) / 2     # half the open angle between them
    dt = STOP_DOG_FILLET / math.tan(half)
    T1, T2 = (X0[0] + dt * e[0], X0[1] + dt * e[1]), (X0[0] + dt * f[0], X0[1] + dt * f[1])
    bis = (e[0] + f[0], e[1] + f[1])
    bis = (bis[0] / math.hypot(*bis), bis[1] / math.hypot(*bis))
    C = (X0[0] + STOP_DOG_FILLET / math.sin(half) * bis[0], X0[1] + STOP_DOG_FILLET / math.sin(half) * bis[1])
    a1, a2 = math.atan2(T1[1] - C[1], T1[0] - C[0]), math.atan2(T2[1] - C[1], T2[0] - C[0])
    if a2 - a1 > math.pi:
        a2 -= 2 * math.pi
    elif a1 - a2 > math.pi:
        a2 += 2 * math.pi
    root = _arc_pts(C, STOP_DOG_FILLET, a1, a2)
    inside = [(STOP_DOG_TAPER_X - 20.0, 0.0), (20.0, 0.0)]           # back along the link's axis, inside it
    out = None
    for s in (1, -1):
        pol = root + tip + [t_far] + inside
        dog = yslab([(x, s * z) for x, z in pol], 0.0, P['upper_t'])
        out = dog if out is None else out.union(dog)
    return out


def upper_link():
    """Upper link (printed PA6-CF, flat): the AO-L face at the motor (8 x M5 from the outer face, heads proud), and
    at the knee an eye boss standing EYE_BOSS proud of the inner face: two steel sleeves end to end for the knee's
    shoulder screw, then a pocket for its M10 nyloc. By the hub, a radial stop face on each edge (stop_dogs). Built for
    the front motor, pointing along +x from the origin (the rear one is the same part)."""
    l1, t = P['l1'], P['upper_t']
    out = link_outline((0, 0), (l1, 0), P['upper_w0'], P['upper_w1'], UPPER_HUB_R, UPPER_EYE_R)
    re, fe = P['eye_r'], P['eye_stub_fillet']
    u = yslab(out, 0.0, t)
    bulb = eye_bulb_r()
    if bulb:                                                                    # the knee end grown round a bigger stub
        u = u.union(ycyl(bulb, 0.0, t, l1, 0))
    u = u.union(ycyl(re - 0.5, -EYE_BOSS, 0.01, l1, 0))                       # inside the outline's polygon: no slivers
    u = u.union(stop_dogs())
    if bulb:                                                                    # the stub's root filleted all round, on the bulb
        u = u.union(ring_fillet(re - 0.5, 0.0, -1, fe, l1).intersect(ycyl(bulb, -fe - 0.01, 0.01, l1, 0)))
    else:
        u = u.union(boss_fillet(out, 0.0, -1, r=re - 0.5, f=fe, cx=l1, arm_dir=-1))   # where the arm meets the boss
    u = u.cut(gmi.place(gmi.std_face_mate('L', depth=t + 2), (0, 0, 0), (0, 1, 0)))
    # the 8 M5 heads sit in counterbores, below the hub's outer face: at the knee-out stops the front link passes
    # over the front hub, 2 mm off that face (review M1: proud heads were hit below a 106 mm leg)
    ao = STD['AO-L']
    for (x, y) in gmi.circle_pts(ao['pcd'], angles=gmi.ao_bolt_deg(ao)):         # motor frame (x, y) -> link (x, -y)
        u = u.cut(ycyl(HUB_HEAD_CB[0] / 2, t - HUB_HEAD_CB[1], t + 1, x, -y))
    u = u.cut(ycyl(EYE_SLEEVE[0] / 2 + PRINT_HOLE_COMP / 2, eye_sleeve_end(), t + 1, l1, 0))   # the steel sleeves, pressed in
    u = u.cut(mouth_chamfer(EYE_SLEEVE[0] / 2 + PRINT_HOLE_COMP / 2, t, -1, l1))   # from outside (the bed face): about 0.02 mm
                                                                              # of press at the band's middle, epoxy-bonded (D74)
                                                                              # (the inner one's end in the nut pocket: the nut clamps steel)
    u = u.cut(ycyl(6.03, -EYE_BOSS - 1, t + 1, l1, 0))                     # the shoulder: 12 mm (through the nut pocket)
    if P['hollow']:
        cv = cavity(l1, UPPER_HUB_R, UPPER_EYE_R, 0.0, t, UPPER_HUB_R + 10.0, UPPER_EYE_R + 10.0)
        u = u.cut(cv) if cv is not None else u
        if cv is not None:                                                   # the wheel's cable (used on the rear link)
            u = u.cut(cq.Workplane('XY').box(CABLE_EXIT[0], t / 2, CABLE_EXIT[1]).translate((l1 - UPPER_EYE_R - 14.0, t * 0.75, 0)))
            u = u.cut(cq.Workplane('XY').box(CABLE_EXIT[0], t / 2, CABLE_EXIT[1]).translate((CABLE_OUT_R, t * 0.25, 0)))
    top = eye_sleeve_end() + 1.5                                           # the pocket reaches 1.5 past the sleeves' end: the nut on steel for a short stack (review S2)
    hexa = cq.Workplane('XZ', origin=(0, top, 0)).center(l1, 0).polygon(6, M10_NUT[0] / math.cos(math.pi / 6) + 0.3).extrude(top + EYE_BOSS + 0.5)
    return u.cut(hexa)


def eye_bulb_r():
    """The upper link's knee end grown into a round bulb when the eye stub is bigger than today's (radius, or None)."""
    if P['eye_r'] <= UPPER_EYE_R and P['eye_stub_fillet'] <= 5.0:
        return None
    return P['eye_r'] + P['eye_stub_fillet']


def eye_sleeve_end():
    """y of the inner end of an upper link's eye sleeves: where the knee's nut bears."""
    return P['upper_t'] - EYE_SLEEVES * EYE_SLEEVE[2]


FRONT_KNEE_FILLET = 16.0     # mm: where the front link's knee boss stands out of its outer face into the wheel link's layer
                             # (the link's peak in the turn case, E1, at 17.75 kg and the 10 in wheel: 6 mm SF 1.62, 10 mm 1.82,
                             # 14 mm 2.05)
FRONT_EYE_FILLET = P['front_eye_fillet']   # (front_link() reads P at call time, for sweeps) mm: the front link's apex eye, where it stands in out of the link's inner face towards the
                             # upper links' layer, rounded into the arm (issue #5: the eye-to-arm corner)


def front_link():
    """Front lower link (printed PA6-CF, flat on its inner face): the knee boss with two KC bearings reaching out over the
    wheel link's layer, a 16 mm body, and the apex eye reaching in over the upper links' layer with two 61812s 28 mm
    apart on the wheel link's hub (each pressed against a central web), so the apex carries the wheel's out-of-plane
    moment into both sides of the loop. Built from the knee (origin) towards +x."""
    l2 = P['l2']
    y0, y1 = Y['front_link']
    e0, e1 = Y['apex_eye']
    kb0, kb1 = Y['knee_boss']
    r_eye = AC['bearing_od'] / 2 + P['apex_wall']
    outline = link_outline((0, 0), (l2, 0), P['front_w'], P['front_w'] + 12, KC['hub_od'] / 2, r_eye)
    f = yslab(outline, y0, y1)
    f = f.union(ycyl(KC['hub_od'] / 2, kb0, kb1)).union(boss_fillet(outline, y1, +1, f=FRONT_KNEE_FILLET)).union(ycyl(r_eye, e0, e1, l2))
    if P['front_eye_fillet'] > 0:                                            # where the apex eye stands out of the inner face
        f = f.union(boss_fillet(outline, y0, -1, r=r_eye - 0.5, f=P['front_eye_fillet'], cx=l2, arm_dir=-1))
    f = f.cut(knee_cartridge_cut(kb0, kb1))
    ao, ai = Y['apex_bearing'], Y['apex_bearing_in']
    f = f.cut(ycyl(36.0, e0 - 1, e1 + 1, l2, 0))                            # Ø72 web between the seats: the outer races' shoulders
    f = f.cut(ycyl(AC['bearing_od'] / 2 + 0.02, ao[0], e1 + 1, l2))          # outer 61812, pressed from the outer side
    f = f.cut(ycyl(AC['bearing_od'] / 2 + 0.02, e0 - 1, ai[1], l2))          # inner 61812, pressed from the inner side
    f = f.cut(mouth_chamfer(AC['bearing_od'] / 2 + 0.02, e0, +1, l2))        # its mouth is on the bed
    if P['hollow']:
        cv = cavity(l2, KC['hub_od'] / 2, r_eye, y0, y1, KC['hub_od'] / 2 + 10.0, r_eye + 10.0)
        f = f.cut(cv) if cv is not None else f
    return f


WHEEL_RECESS_PLAY = 0.2     # mm: the BotWheel's Ø50 x 5 boss (height 5 +- 0.1) clears the recess's floor; its flange
                             # seats on the wheel link's outer face
WHEEL_BOSS_FILLET = P['wheel_boss_fillet']   # (wheel_link() reads P at call time, for sweeps) mm: where the wheel link's knee boss leaves its inner face, the link's peak in a landing's
                             # full axle spike (cad/leg_studies.py R1w; 6 mm gave SF 1.13 at 14.75 kg; 10 -> 16 with the hub root
                             # at Ø75 took the layer check's R1w from 0.70 to 0.88 and R1 to 1.49 in the record's rerun, +12 g:
                             # D74, issue #29. The hub root's corner is sharp (hub_root_fillet 0), so R1w there is mesh-dependent)


def wheel_link():
    """Wheel link (printed PA6-CF, flat on its outer face): the knee boss with two KC bearings reaching in over the front
    link's layer, a 24 mm body, and the apex foot: the BotWheel's Ø50 boss in a recess in the outer face, its 4 x M6 x 30
    through the foot from the inner side (heads inside the hub), and the hollow hub pointing in through the front link's
    apex eye: Ø60 for the 61812's inner race against a Ø64 shoulder, a DIN 471-60 circlip groove at its end, Ø48 inside
    so the wheel's cable and a hex key pass. Built from the knee (origin) towards +x."""
    l2 = P['l2']
    y0, y1 = Y['wheel_link']
    kb0, kb1 = Y['knee_boss']
    w = gmi.motor_interface(WHEEL)
    r_foot = 42.0
    outline = link_outline((0, 0), (l2, 0), P['wheel_w1'], P['wheel_w0'], KC['hub_od'] / 2, r_foot)
    k = yslab(outline, y0, y1)
    k = k.union(ycyl(KC['hub_od'] / 2, kb0, kb1)).union(boss_fillet(outline, y0, -1, f=P['wheel_boss_fillet']))   # the boss reaches in, filleted
    k = k.cut(knee_cartridge_cut(kb0, kb1))
    k = k.cut(mouth_chamfer(KC['bearing_od'] / 2 + 0.02, kb1, -1))           # the outer 6301's mouth is on the bed
    h0, h1 = Y['hub']
    ab0, ab1 = Y['apex_bearing']
    k = k.union(ycyl(32.0, ab1, h1 + 0.01, l2)).union(ycyl(30.0, h0, ab1 + 0.01, l2))   # Ø64 shoulder, then the Ø60 journal
    if P['hub_root_d'] > 64.0:                                                              # the root grown past the bearing's face
        k = k.union(ycyl(P['hub_root_d'] / 2, ab1 + HUB_ROOT_GAP, h1 + 0.01, l2))
    if P['hub_root_fillet'] > 0:                                                            # into the link's inner face
        k = k.union(ring_fillet(P['hub_root_d'] / 2, h1, -1, min(P['hub_root_fillet'], HUB_ROOT_R_MAX - P['hub_root_d'] / 2), l2))
    c0, c1 = Y['circlip']
    k = k.cut(ycyl(31.0, c0, c1, l2).cut(ycyl(28.5, c0 - 1, c1 + 1, l2)))                 # the circlip groove (Ø57)
    k = k.cut(ycyl(24.0, h0 - 1, h1 - 0.01, l2))                                            # Ø48 bore: cable and hex key
    boss = w['case']['boss_d'] or 50.0
    k = k.cut(ycyl(boss / 2 + 0.03, Y['wheel_boss'] - WHEEL_RECESS_PLAY, y1 + 1, l2))
    bw = w['case']['bolts']
    for (x, z) in gmi.circle_pts(bw['pcd'], bw['count'] or 4, 45.0):
        k = k.cut(ycyl(gmi.clear('M6') / 2, h1 - 1, y1 + 1, l2 + x, z))                     # heads on the foot's inner face
    k = k.cut(ycyl(11.0, h1 - 1, y1 + 1, l2))                                               # the cable: Ø22 through the foot
    if P['hollow']:
        cv = cavity(l2, KC['hub_od'] / 2, r_foot, y0, y1, KC['hub_od'] / 2 + 10.0, r_foot + 10.0)
        k = k.cut(cv) if cv is not None else k
        yc = (y0 + y1) / 2
        k = k.cut(cq.Workplane('YZ', origin=(l2 - r_foot - 14.0, 0, 0)).center(yc, 0).circle(CABLE_PASS / 2).extrude(r_foot + 14.0))   # foot hole -> cavity
        k = k.cut(cq.Workplane('XY').box(CABLE_EXIT[0], y1 - y0, CABLE_EXIT[1]).translate((CABLE_EXIT_X, (y0 + yc) / 2 - 1, 0)))       # out of the inner face
    return k


WHEEL_WASHER = (6.4, 11.0, 1.6)   # DIN 433 M6 under each BotWheel screw's head on the foot's inner face (D74): 61 mm2
                                  # of plastic under it instead of 44 under a bare Ø10 head; its Ø11 reaches r 23.5 in the
                                  # hub's Ø48 bore. The screw goes 1.6 mm less into the wheel: about 7.4 mm (1.2 d)
HUB_ROOT_GAP = 2.0           # mm from the outer 61812's face (y apex_bearing[1]) to where a grown hub root may start
HUB_ROOT_R_MAX = 37.5        # the front link's seat bore is r 39 and turns round the hub: 1.5 mm of radial room


def ring_fillet(r, face_y, side, f, cx=0.0):
    """A full fillet ring where a round boss (radius r, round (cx, 0)) leaves a face at face_y towards side (-1: -y)."""
    s = side
    return (cq.Workplane('XY').moveTo(r, face_y + s * f).lineTo(r, face_y).lineTo(r + f, face_y)
            .threePointArc((r + 0.2929 * f, face_y + s * 0.2929 * f), (r, face_y + s * f)).close()
            .revolve(360, (0, 0, 0), (0, 1, 0))).translate((cx, 0, 0))


def apex_spacer():
    """The ring between the two apex 61812s' inner races (printed PA6-CF): with the hub's shoulder and the circlip it
    holds both inner races in place. On the apex axis, at the origin."""
    a, b = Y['apex_bearing_in'][1], Y['apex_bearing'][0]
    return ycyl(33.0, a + 0.1, b - 0.1).cut(ycyl(30.1, a - 1, b + 1))


# the BotWheel's cable (phases 3 x 18 AWG in a sleeve + the hall/encoder lead): through the wheel link's cavity, round the
# rear knee, through the rear upper link's cavity, into the body past the hip frame's edge
CABLE_D = 9.0                                             # the two leads together, sleeved (interfaces.json cables: 7.5 + 4.5)
CABLE_PASS = 18.0                                         # the channel from the foot's centre hole into the wheel link's cavity
CABLE_EXIT = (22.0, 16.0)                                 # slots through a link's wall (along the link, across it)
CABLE_EXIT_X = 23.0 + 22.0                                # the wheel link's exit, from the knee
CABLE_OUT_R = 90.0                                        # where the cable leaves the rear upper link for the body: past
                                                         # the stop posts' sleeves (to 76) and the frame's edge (62)


def cable(phi1: float, phi2: float):
    """The wheel's cable at a pose, as a swept tube clipped along the outside of the loop: out of the hub's inner end
    at the axle, out under the apex eye, along the wheel link's outer edge, round the outside of the rear knee (on the
    bisector of the knee's outside angle, clear of both eyes at any knee angle), along the rear upper link's outer edge,
    and into the body 90 mm from the hip axis (past the stop posts and the frame's edge). The wrap at the knee and the
    loop at the hip take the joints' swing: a route to try on the rig."""
    fr, j = link_frames(phi1, phi2)
    loop = [j[k] for k in 'ACEDB']                                  # the loop's outline, x-z
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(loop, loop[1:] + loop[:1]))
    turn = 1.0 if area > 0 else -1.0                                # +1: counter-clockwise in x-z

    def unit(v):
        n = math.hypot(*v)
        return (v[0] / n, v[1] / n)

    def outward(p, q):
        """The outward normal of the loop's edge p -> q (the side away from the loop's inside)."""
        d = unit((q[0] - p[0], q[1] - p[1]))
        return (turn * d[1], -turn * d[0]), d

    E, D, B = j['E'], j['D'], j['B']
    n_w, d_w = outward(E, D)                                        # the wheel link, traversed apex -> knee
    n_u, d_u = outward(D, B)                                        # the rear upper link, knee -> hip
    bis = (n_w[0] + n_u[0], n_w[1] + n_u[1])
    if math.hypot(*bis) < 0.3:                                      # folded flat: straight past the knee's tip
        bis = (d_w[0] - d_u[0], d_w[1] - d_u[1])
    bis = unit(bis)
    l1, l2 = P['l1'], P['l2']
    w0, w1 = Y['wheel_link']
    wm = (w0 + w1) / 2
    hw = lambda x: KC['hub_od'] / 2 + (42.0 - KC['hub_od'] / 2) * x / l2     # the wheel link's half-width, x from the knee
    r = CABLE_D / 2 + 2.0
    r_knee = max(KC['hub_od'] / 2, eye_bulb_r() or UPPER_EYE_R) + r + 4.0   # round the knee, clear of the boss and the eye

    def on(p0, d, s, n, off, y):
        return cq.Vector(p0[0] + s * d[0] + off * n[0], y, p0[1] + s * d[1] + off * n[1])
    y_hub = Y['hub'][0] - 4.0
    pts = [cq.Vector(E[0], y_hub, E[1]),
           on(E, d_w, 0.0, n_w, AC['bearing_od'] / 2 + 12.0, y_hub),
           on(E, d_w, 30.0, n_w, hw(l2 - 30) + r, wm),
           on(E, d_w, l2 / 2, n_w, hw(l2 / 2) + r, wm),
           on(E, d_w, l2 - 45.0, n_w, hw(45.0) + r, wm),
           on(D, d_w, 0.0, n_w, r_knee, wm),
           on(D, d_w, 0.0, bis, r_knee, (Y['upper'][1] + w0) / 2),
           on(D, d_u, 0.0, n_u, r_knee, P['upper_t'] / 2),
           on(D, d_u, 40.0, n_u, upper_half_width(l1 - 40.0) + r, P['upper_t'] / 2),
           on(D, d_u, l1 - CABLE_OUT_R - 10.0, n_u, upper_half_width(CABLE_OUT_R + 10.0) + r, P['upper_t'] / 2),
           on(D, d_u, l1 - CABLE_OUT_R - 5.0, n_u, upper_half_width(CABLE_OUT_R + 5.0) + r, -20.0),
           on(D, d_u, l1 - CABLE_OUT_R, n_u, upper_half_width(CABLE_OUT_R) + r, -60.0)]
    path = cq.Workplane('XY').spline([(p.x, p.y, p.z) for p in pts], includeCurrent=False)
    prof = cq.Workplane(cq.Plane(origin=pts[0], xDir=cq.Vector(1, 0, 0), normal=(pts[1] - pts[0]).normalized())).circle(CABLE_D / 2)
    return prof.sweep(path, transition='round')


def cable_check(heights=(105, 130, 170, 220, 270, 320, 370, 390), min_mm3=5.0):
    """Where the drawn cable route runs into a part, at a few stances: {height: [[part, mm3], ...]}. A real cable gives
    way a little; a route that cuts through a link at some stance needs moving there."""
    out = {}
    for h in heights:
        phi = stance(h)
        c = cable(*phi)
        hits = []
        for n, (sh, _) in assembly(*phi).items():
            if sh is None or n in ('wheel_cable', 'wheel_hub') or n.startswith('motor'):
                continue
            try:
                v = c.intersect(sh).val().Volume()
            except Exception:
                v = 0.0
            if v > min_mm3:
                hits.append([n, round(v)])
        out[h] = hits
    return out


KNEE_PIN_STOCK = (50, 55, 60, 70, 80, 90, 100)             # ISO 7379 Ø12 shoulder lengths McMaster stocks (mm)
LUG_CB = 8.5                                             # 24.1 mm frame - 8.5 mm counterbore = 15.6 mm nominal grip;
                                                         # M4 x 20 penetrates 4.4 mm into the drawing's 5 mm-min thread.
                                                         # Measure printed grip and screw length before assembly;
                                                         # the nominal 0.6 mm reserve is not a qualified tolerance stack.


def knee_pin_length():
    """The knee's shoulder screw: the longest stocked shoulder that still lets the nut clamp the stack (head on the
    outer washer, nut on the eye sleeve's end), and how far the shoulder's end sits from the nut (the thread reaches through it)."""
    room = Y['knee_boss'][1] + 2.0 - eye_sleeve_end()                 # from the head's washer to the nut's face (the sleeves' end)
    L = max(l for l in KNEE_PIN_STOCK if l <= room - 0.5)
    return L, round(room - L, 2)


def stop_sleeve():
    """TPU 95A sleeve on a stop pin (D53), on its axis at the origin: Ø32 from the frame's face to y 19, an 8 mm wall,
    a 3 mm cap over the pin's end, printed cap-down. Its bore is 0.2 mm under the pin (a stretch fit, dialled on the
    coupon), which holds it without glue: nothing pulls it along the pin. Pulled off by hand, it uncovers the pin's
    tapped end (a puller) and the two lug screws beside the pin."""
    od, idd = TPU_SLEEVE
    y0 = Y['frame'][1]
    return ycyl(od / 2, y0, STOP_SLEEVE_TOP).cut(ycyl(idd / 2 - 0.1, y0 - 1, stop_pin_y()[1]))


# ----------------------------------------------------------------------------------- bought parts (envelopes)

def bearing(d, D, w, y0, x=0.0, z=0.0):
    return ycyl(D / 2, y0, y0 + w, x, z).cut(ycyl(d / 2, y0 - 1, y0 + w + 1, x, z))


def shoulder_screw(d, length, thread_len, head_y, x, z, inward=True):
    """ISO 7379 envelope: head outboard at head_y, shoulder and thread towards -y."""
    hd, hh = ISO7379_HEAD[int(d)]
    td = {12: 10.0}[int(d)]
    s = ycyl(hd / 2, head_y, head_y + hh, x, z).union(ycyl(d / 2, head_y - length, head_y, x, z))
    return s.union(ycyl(td / 2, head_y - length - thread_len, head_y - length, x, z))


def botwheel():
    """The BotWheel from its drawing (no STEP without an Onshape login): tyre Ø171.3 x 44.6, a closed hub, the stator
    boss Ø50 x 5 on the inner side."""
    w = gmi.motor_interface(WHEEL)
    od = w['od'] or 171.3
    t0, t1 = Y['tyre']
    tyre = ycyl(od / 2, t0, t1).cut(ycyl(od / 2 - 16, t0 - 1, t1 + 1))
    hub = ycyl(od / 2 - 16, t0 + 3, t1 - 3).union(ycyl(32.0, Y['wheel_boss'] + 5.0, t0 + 3))
    boss = ycyl(25.0, Y['wheel_boss'], Y['wheel_boss'] + 5.0)
    return tyre, hub.union(boss)


@dataclass
class Leg:
    parts: dict          # printed, in their own frames (see the builders)
    meta: dict
    bought: dict         # name -> (shape in its link frame, link, mass_g, note)


@functools.lru_cache(maxsize=1)
def leg_parts() -> Leg:
    parts, meta = {}, {}

    def add(name, shape, material, qty, note, fea='pa6_cf_xy', solid=True, made='print', machining=None):
        """made: 'print' (the print plan) or 'cnc' (ordered online at an instant price from the STEP: exports/leg/cnc/);
        machining: for a cnc part, (the part in the frame it is machined in, the callouts the order needs)."""
        parts[name], meta[name] = shape, {'material': material, 'qty': qty, 'note': note, 'fea_material': fea, 'solid': solid, 'made': made,
                                          'machining': machining}

    ad, adi = gmi.output_adapter(MOTOR, 'L')
    add('hip_frame', hip_frame(), 'pa6-cf', 1, 'printed PA6-CF web-down (turned 45 deg on the bed), 100 % solid; '
        '20 x M4 into the motors, 2 x 61812 pressed in from the motor side onto a 2 mm lip (no retainers), 6 x M5 inserts in the flange ends, 4 x Ø16 stop pins in blind holes (23 deep, epoxy-bonded, D74)',
        fea='pa6_cf_z')                          # judged across the layers: web-down, its flanges carry the leg along print-z
    add('output_adapter', gmi.place(ad, (0, Y['motor_out'], 0), (0, 1, 0)), adi['material'], 2, adi['note'],
        fea='al6061' if adi['made'] == 'cnc' else 'pa6_cf_z', made=adi['made'], machining=(ad, adi['spec']) if adi['made'] == 'cnc' else None)
    add('upper_link', upper_link(), 'pa6-cf', 2, f"printed PA6-CF flat, {P['upper_t']:.0f} mm, 100 % solid; 8 x M5 into the adapter; "
        'the knee shoulder screw clamped by an M10 nyloc in a pocket; a radial stop face each side of the hub')
    add('front_link', front_link(), 'pa6-cf', 1, f"printed PA6-CF flat on its inner face, {P['front_t']:.0f} mm body; two {KC['bearing']} at the knee, "
        'two 61812 at the apex (pressed against a central web)')
    add('wheel_link', wheel_link(), 'pa6-cf', 1, f"printed PA6-CF flat on its outer face, {P['wheel_t']:.0f} mm body; two {KC['bearing']} at the knee; "
        'the BotWheel in its outer face (4 x M6 from inside the hub), the hub for the apex 61812 (DIN 471-60 circlip)')
    add('apex_spacer', apex_spacer(), 'pa6-cf', 1, 'printed PA6-CF ring between the apex 61812s\' inner races', fea=None)
    add('stop_sleeve', stop_sleeve(), 'tpu95', 4, 'printed TPU 95A cap-down, 100 % solid; a stretch fit on the stop pins', fea=None, solid=True)
    bought = {}
    return Leg(parts, meta, bought)


# ----------------------------------------------------------------------------------- posing

LINKS = ('frame', 'upper_front', 'upper_rear', 'front_link', 'wheel_link', 'wheel')


def link_frames(phi1: float, phi2: float):
    """Where each moving link is: origin (x, z) and rotation (deg about +y as cadquery turns it) for each link."""
    j = fk(phi1, phi2)
    (ax, az), (bx, bz) = j['A'], j['B']
    C, Dp, E = j['C'], j['D'], j['E']
    deg = math.degrees
    # cadquery's rotation about +y turns +x towards -z, so a link pointing at angle a (ccw from +x in x-z) is turned -a
    ang = lambda p, q: math.atan2(q[1] - p[1], q[0] - p[0])
    return {
        'upper_front': ((ax, az), -deg(ang((ax, az), C))),
        'upper_rear': ((bx, bz), -deg(ang((bx, bz), Dp))),
        'front_link': (C, -deg(ang(C, E))),
        'wheel_link': (Dp, -deg(ang(Dp, E))),
        'wheel': (E, 0.0),
    }, j


def place(shape, origin, rot_deg):
    s = shape.rotate((0, 0, 0), (0, 1, 0), rot_deg) if rot_deg else shape
    return s.translate((origin[0], 0, origin[1]))


def assembly(phi1: float, phi2: float, with_bought: bool = True):
    """Every part of the leg at motor angles phi1, phi2: {name: (shape, material/kind)} in the module frame."""
    L = leg_parts()
    fr, j = link_frames(phi1, phi2)
    out = {}
    out['hip_frame'] = (L.parts['hip_frame'], 'made')
    out['output_adapter_front'] = (place(L.parts['output_adapter'], *fr['upper_front']), 'made')   # bolted to its link: turns with it
    out['output_adapter_rear'] = (place(L.parts['output_adapter'], *fr['upper_rear']), 'made')
    out['upper_link_front'] = (place(L.parts['upper_link'], *fr['upper_front']), 'made')
    out['upper_link_rear'] = (place(L.parts['upper_link'], *fr['upper_rear']), 'made')
    out['front_link'] = (place(L.parts['front_link'], *fr['front_link']), 'made')
    out['wheel_link'] = (place(L.parts['wheel_link'], *fr['wheel_link']), 'made')
    for k, (px, pz) in enumerate(stop_posts()):
        out[f'stop_sleeve_{k + 1}'] = (L.parts['stop_sleeve'].translate((px, 0, pz)), 'made')
    out['apex_spacer'] = (L.parts['apex_spacer'].translate((j['E'][0], 0, j['E'][1])), 'made')
    if with_bought:
        for name, (shape, kind) in bought_parts(fr, j).items():
            out[name] = (shape, kind)
    return out


@functools.lru_cache(maxsize=1)
def motor_model():
    """The RS-04 (vendor STEP when here, slow to load: cached)."""
    return gmi.motor_body(MOTOR)


def _phis(j):
    """The motor angles back from a joint dict (for helpers that take angles)."""
    (ax, az), (bx, bz) = j['A'], j['B']
    return (math.atan2(j['C'][1] - az, j['C'][0] - ax), _rear(math.atan2(j['D'][1] - bz, j['D'][0] - bx)))


def _rear(a):
    return a - 2 * math.pi if a > 0 else a


def screw(d, length, head_d, head_h, at, axis_y_sign, x, z):
    """A socket head cap screw: head from 'at' outwards (-axis), shank 'length' along axis_y_sign."""
    if axis_y_sign < 0:
        return ycyl(head_d / 2, at, at + head_h, x, z).union(ycyl(d / 2, at - length, at, x, z))
    return ycyl(head_d / 2, at - head_h, at, x, z).union(ycyl(d / 2, at, at + length, x, z))


SCREWS = {   # what each screw group is, its size, and where its head seats (catalog/hardware.json keys)
    'lugs': ('screw_m4x20', 'M4 x 20 into the motors\' lugs, head seats 8.5 mm down in the hip frame; 4.4 mm nominal penetration'),
    'links': ('screw_m5x40', 'M5 x 40 through the upper links\' hubs into the adapters\' tapped holes, heads in counterbores'),
    'outputs': ('screw_m5x25', 'M5 x 25 through the adapters into the motors\' output flanges, heads in pockets below the standard face'),
    'wheel': ('screw_m6x30', 'M6 x 30 from inside the hub into the BotWheel\'s flange'),
}


def upper_output_screws():
    """Project-authored screw envelopes in one upper link's local frame (not vendor STEP).

    Keep each of the nine stocked output screws individually identifiable for
    the public renderer. Engineering fit checks still require the vendor model.
    """
    _, adi = gmi.output_adapter(MOTOR, 'L')
    ob, hd = gmi.motor_interface(MOTOR)['output']['bolts'], adi['head']
    return [(f'output_screw_{i + 1}', screw(5.0, hd['length'], hd['d'], hd['h'],
             Y['motor_out'] + adi['z_head_seat'], -1, x, -y))
            for i, (x, y) in enumerate(gmi.circle_pts(ob['pcd'], angles=ob['angles']))]


def screw_groups(fr, j):
    """Every screw of the leg as one envelope per group."""
    out = {}
    (ax, _), (bx, _) = motors()
    yf0, yf1 = Y['frame']
    b = gmi.motor_interface(MOTOR)['case']['bolts']
    lugs = None
    for mx, front in ((ax, True), (bx, False)):
        for a in lug_angles(front):
            x, z = mx + b['pcd'] / 2 * math.cos(math.radians(a)), b['pcd'] / 2 * math.sin(math.radians(a))
            sc = screw(4.0, 20.0, 7.0, 4.0, yf1 - LUG_CB, -1, x, z)
            lugs = sc if lugs is None else lugs.union(sc)
    out['screws_lugs'] = lugs
    # the hubs' screws turn with their links and adapters: built in the link's frame (a motor-frame point (x, y) sits
    # at (x, -y) there, gmi.place's turn) and placed as the link is
    ao = STD['AO-L']
    output_screws = upper_output_screws()
    links = outputs = None
    for key in ('upper_front', 'upper_rear'):
        hub = None
        for (x, y) in gmi.circle_pts(ao['pcd'], angles=gmi.ao_bolt_deg(ao)):
            sc = screw(5.0, 40.0, 8.5, 5.0, P['upper_t'] - HUB_HEAD_CB[1], -1, x, -y)
            hub = sc if hub is None else hub.union(sc)
        links = place(hub, *fr[key]) if links is None else links.union(place(hub, *fr[key]))
        ring = None
        for _, sc in output_screws:
            ring = sc if ring is None else ring.union(sc)
        outputs = place(ring, *fr[key]) if outputs is None else outputs.union(place(ring, *fr[key]))
    out['screws_links'] = links
    out['screws_outputs'] = outputs
    ex, ez = j['E']
    wheel, washers = None, None
    wd, wD, wt = WHEEL_WASHER
    for (x, z) in gmi.circle_pts(36.0, 4, 45.0):
        yw = Y['hub'][1] - 0.01 - wt                                 # on the hub bore's floor (the bore stops 0.01 short)
        sc = screw(6.0, 30.0, 10.0, 6.0, yw, 1, ex + x, ez + z)
        wa = bearing(wd, wD, wt, yw, ex + x, ez + z)
        wheel = sc if wheel is None else wheel.union(sc)
        washers = wa if washers is None else washers.union(wa)
    out['screws_wheel'] = wheel
    out['washers_wheel'] = washers
    return out


def bought_parts(fr, j):
    """The bought parts, placed: motors (vendor STEP when here), bearings, shoulder screws, nuts, the wheel."""
    out = {}
    (ax, _), (bx, _) = motors()
    body, how = motor_model()
    for name, mx, front in (('motor_front', ax, True), ('motor_rear', bx, False)):
        m = body.rotate((0, 0, 0), (0, 0, 1), step_turn(front)) if how == 'step' else body
        out[name] = (gmi.place(m, (mx, Y['motor_out'], 0), (0, 1, 0)), 'bought')
        out[f'bearing_61812_{name[6:]}'] = (bearing(60, 78, 10, Y['bearing'][0], mx), 'bought')
    kb0, kb1 = Y['knee_boss']
    for key, (p, _) in (('front', fr['front_link']), ('rear', fr['wheel_link'])):
        x, z = p
        bo, bw = KC['bearing_od'], KC['bearing_w']
        out[f'knee_bearing_{key}_in'] = (bearing(12, bo, bw, kb0, x, z), 'bought')
        out[f'knee_bearing_{key}_out'] = (bearing(12, bo, bw, kb1 - bw, x, z), 'bought')
        out[f'knee_pin_{key}'] = (shoulder_screw(12, knee_pin_length()[0], 16, kb1 + 2.0, x, z), 'bought')
        out[f'knee_washer_{key}'] = (bearing(13, 20, 2, kb1, x, z).union(bearing(13, 20, 2, P['upper_t'], x, z)), 'bought')   # DIN 433 M12
        out[f'knee_spacer_{key}'] = (bearing(12.6, 15.9, kb1 - kb0 - 2 * KC['bearing_w'], kb0 + KC['bearing_w'], x, z), 'bought')   # 6061 tube
    for key in ('upper_front', 'upper_rear'):                       # the steel sleeves in the upper links' knee eyes
        (ox, oz), rot = fr[key]
        a = math.radians(-rot)
        out[f'eye_sleeve_{key[6:]}'] = (bearing(EYE_SLEEVE[1], EYE_SLEEVE[0], EYE_SLEEVES * EYE_SLEEVE[2], eye_sleeve_end(),
                                                ox + P['l1'] * math.cos(a), oz + P['l1'] * math.sin(a)), 'bought')
        nut_face = eye_sleeve_end()                                    # the nut bears on the sleeves' end, steel on steel
        nut = (cq.Workplane('XZ', origin=(0, nut_face, 0)).center(P['l1'], 0).polygon(6, M10_NUT[0] / math.cos(math.pi / 6))
               .extrude(M10_NUT[1]).cut(ycyl(5.0, nut_face - M10_NUT[1] - 1, nut_face + 1, P['l1'], 0)))
        out[f'knee_nut_{key}'] = (place(nut, (ox, oz), rot), 'bought')   # in its link's hex pocket, turned with it
    ex, ez = j['E']
    out['apex_61812'] = (bearing(60, 78, 10, Y['apex_bearing'][0], ex, ez).union(bearing(60, 78, 10, Y['apex_bearing_in'][0], ex, ez)), 'bought')
    out['apex_circlip'] = (bearing(57.0, 66.0, 2.0, Y['circlip'][0] + 0.05, ex, ez), 'bought')
    p0, p1 = stop_pin_y()
    for (px, pz) in stop_posts():                       # the stop pins (Ø16 x 40, 23 mm into the frame's web)
        out.setdefault('stop_posts', (None, 'bought'))
        s = ycyl(STOP_PIN[0] / 2, p0, p1, px, pz)
        out['stop_posts'] = (s if out['stop_posts'][0] is None else out['stop_posts'][0].union(s), 'bought')
    for name, shape in screw_groups(fr, j).items():
        out[name] = (shape, 'bought')
    try:
        out['wheel_cable'] = (cable(*[math.atan2(fr['upper_front'][0][1], 1) * 0 + v for v in _phis(j)]), 'bought')
    except Exception:                                    # a sweep that does not close is drawn without the cable
        pass
    tyre, hub = botwheel()
    out['wheel_tyre'] = (tyre.translate((ex, 0, ez)), 'bought')
    out['wheel_hub'] = (hub.translate((ex, 0, ez)), 'bought')
    return out


STATIC = ('hip_frame', 'output_adapter', 'motor_', 'bearing_61812', 'stop_')     # fixed to the frame (the adapters turn
                                                                                 # in place: mated to their motors)


def stop_travel() -> float:
    """How far (rad) an upper link can squeeze its stop sleeve before its stop face meets the pin: the sleeve's whole
    8 mm wall, less 0.5 mm left unsqueezed, at stop_arm() (7.4 deg). No steel sits within the link's reach: the pin
    ends 3 mm under the sleeve's cap, with no head (review M6, D53)."""
    wall = (TPU_SLEEVE[0] - TPU_SLEEVE[1]) / 2
    return (wall - 0.5) / stop_arm()


def stop_poses():
    """(label, phi1, phi2) at the stops: both knees out (the shortest leg), both in (the longest), the two leans
    between, and the two symmetric ones with the sleeves squeezed to 0.5 mm off the pins (a power cut lands there)."""
    fo, fi, ro, ri = stop_angles()
    s = stop_travel()
    return [('knees out', fo, ro), ('knees in', fi, ri), ('front out, rear in', fo, ri), ('front in, rear out', fi, ro),
            ('knees out, squeezed', fo + s, ro - s), ('knees in, squeezed', fi - s, ri + s)]


def clashes(heights=(130, 200, 260, 320, 380), leans=(-20, 0, 20), min_mm3=5.0, with_bought=True, poses=()):
    """Pairs of parts that overlap at a set of stances (heights x leans) and at named poses ((label, phi1, phi2), e.g.
    stop_poses()). Returns [[a, b, mm3, (height, lean) or label], ...]. The motors are their envelopes here (the vendor
    model is slow to intersect and nothing that moves comes near them); two fixed parts are checked once."""
    import itertools
    out, todo = [], []
    fo, fi, ro, ri = stop_angles()
    for h in heights:
        for lean in (leans if 200 <= h <= 340 else (0,)):
            phi = stance(h, lean)
            if phi is None or not (fi <= phi[0] <= fo) or not (ro <= phi[1] <= ri):
                out.append(['out of range', '', 0, (h, lean)])           # past a stop: the stop is doing its job
            else:
                todo.append(((h, lean), phi))
    todo += [(label, (p1, p2)) for label, p1, p2 in poses]
    real = gmi.STEP_FRAMES.pop(MOTOR, None)
    motor_model.cache_clear()
    try:
        first = True
        for key, phi in todo:
            asm = {n: s for n, (s, _) in assembly(*phi, with_bought=with_bought).items()
                   if s is not None and n != 'wheel_cable'}                  # the cable has its own check: cable_check()
            boxes = {n: (s.val() if hasattr(s, 'val') else s).BoundingBox() for n, s in asm.items()}
            for (n1, s1), (n2, s2) in itertools.combinations(asm.items(), 2):
                if not first and n1.startswith(STATIC) and n2.startswith(STATIC):
                    continue
                b1, b2 = boxes[n1], boxes[n2]
                if b1.xmax < b2.xmin or b2.xmax < b1.xmin or b1.ymax < b2.ymin or b2.ymax < b1.ymin or b1.zmax < b2.zmin or b2.zmax < b1.zmin:
                    continue
                if _mated(n1, n2):
                    continue
                try:
                    v = s1.intersect(s2).val().Volume()
                except Exception:
                    v = 0.0
                if v > min_mm3:
                    out.append([n1, n2, round(v, 1), key])
            first = False
    finally:
        if real:
            gmi.STEP_FRAMES[MOTOR] = real
        motor_model.cache_clear()
    return out


MATES = [('output_adapter_front', 'motor_front'), ('output_adapter_rear', 'motor_rear'), ('hip_frame', 'motor_front'),
         ('hip_frame', 'motor_rear'), ('hip_frame', 'bearing_61812_front'), ('hip_frame', 'bearing_61812_rear'),
         ('output_adapter_front', 'bearing_61812_front'), ('output_adapter_rear', 'bearing_61812_rear'),
         ('wheel_link', 'apex_61812'), ('front_link', 'apex_61812'), ('wheel_link', 'wheel_hub'), ('wheel_link', 'apex_circlip'),
         ('wheel_link', 'apex_spacer'), ('apex_spacer', 'apex_61812'),
         ('hip_frame', 'stop_posts'), ('stop_sleeve', 'stop_posts'), ('hip_frame', 'screws_lugs'), ('motor_', 'screws_lugs'),
         ('upper_link', 'screws_links'), ('output_adapter', 'screws_links'), ('wheel_link', 'screws_wheel'), ('wheel_hub', 'screws_wheel'),
         ('output_adapter', 'screws_outputs'), ('motor_', 'screws_outputs'),
         ('wheel_link', 'wheel_cable'),
         ('wheel_hub', 'wheel_cable'),
         ('upper_link', 'eye_sleeve'), ('eye_sleeve', 'knee_pin'),
         ('upper_link', 'stop_sleeve')]          # they meet at the stops; at stop_poses()' squeezed ones the TPU is working


def _mated(a, b):
    for x, y in MATES:
        if (a.startswith(x) and b.startswith(y)) or (a.startswith(y) and b.startswith(x)):
            return True
    for key in ('front', 'rear'):                      # each knee's own cartridge parts touch their links by design
        owners = {'front': ('upper_link_front', 'front_link'), 'rear': ('upper_link_rear', 'wheel_link')}[key]
        kparts = (f'knee_bearing_{key}', f'knee_pin_{key}', f'knee_washer_{key}', f'knee_nut_{key}', f'knee_spacer_{key}')
        if (a.startswith(kparts) and b.startswith(owners + kparts)) or (b.startswith(kparts) and a.startswith(owners + kparts)):
            return True
    return False
