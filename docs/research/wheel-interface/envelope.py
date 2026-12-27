"""D69 geometric screens, mm. No measurements, production exports or fit approval.

From the root run python -m docs.research.wheel-interface.envelope.
Add --profiles to emit the measured SVG paths for the section in mm.
Use the project's CAD environment with CadQuery and cad-agent. The wheel shape
comes from body_params._fivebar(), which selects the study proxy in process.
"""
import argparse
import json
import math


from .worksheet import GAP_MM as COVER_GAP, SEAT_MM as GRIP

NOMINAL_D = 16.0  # Study assumption in D69, independent of the CAD proxy.


def wheel_plane(*, face_y, middle_y, datum_y, plane_y, cover_y):
    """Hold proxy cover-to-plane distance fixed, retaining the uncut face."""
    if not all(math.isfinite(x) for x in (face_y, middle_y, datum_y, plane_y, cover_y)):
        raise ValueError('Finite dimensions required')
    shift = max(0., face_y + COVER_GAP - cover_y)
    target = plane_y + shift
    return {
        'face_y': face_y, 'carrier_mid_y': middle_y, 'module_offset': datum_y,
        'plane_y': plane_y, 'cover_y': cover_y, 'gap': cover_y - face_y,
        'outward_shift': shift, 'shifted_plane_y': target,
        'track': 2 * (datum_y + plane_y), 'shifted_track': 2 * (datum_y + target),
        'plane_from_mid': plane_y - middle_y, 'shifted_plane_from_mid': target - middle_y,
        'seat_y': [face_y - GRIP, face_y],
        'shifted_plane_from_seat_outer_middle_inner': [target - face_y + t for t in (0, GRIP / 2, GRIP)],
    }


def cylinders(solid):
    """Return coaxial BRep faces as diameter and axial bounds, in the apex frame."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    rows = []
    for face in solid.Faces():
        if face.geomType() != 'CYLINDER':
            continue
        surface = BRepAdaptor_Surface(face.wrapped).Cylinder()
        p = surface.Location()
        if abs(surface.Axis().Direction().Y()) < .999999 or math.hypot(p.X(), p.Z()) > 1e-5:
            continue
        bounds = face.BoundingBox()
        rows.append([round(n, 5) for n in (2 * surface.Radius(), bounds.ymin, bounds.ymax)])
    return sorted(rows)


def relation(a, b):
    try:
        from cadagent.review.gates import Tolerances, relate
    except ModuleNotFoundError as exc:
        if exc.name not in ('cadagent.review', 'cadagent.review.gates'):
            raise
        from cadagent.gates import Tolerances, relate
    if not a.isValid() or not b.isValid() or not a.Solids() or not b.Solids():
        raise ValueError('Expected valid solids')
    rel = relate(a, b, Tolerances()).to_dict()
    if not rel['exact'] or rel['state'] not in ('apart', 'touching', 'overlapping'):
        raise ValueError(f"Unresolved relation {rel['state']}")
    return {k: rel[k] for k in ('state', 'gap_mm', 'overlap_mm3')}


def study():
    """Keep y in module coordinates, put the XZ origin at E, and point +X along D→E."""
    from hardware.cad.body import body_params as body
    from hardware.cad.legs import fivebar as fb
    from software.simulation import wheel_study

    params = dict(wheel_study.CANDIDATES[body.D69_WHEEL_KEY], **body.D69_WHEEL_CAD)
    frames, joints = fb.link_frames(*fb.stance(300.))
    (ex, ez), rotation = joints['E'], frames['wheel_link'][1]

    def local(shape, link):
        posed = fb.place(shape, *frames[link]).translate((-ex, 0, -ez))
        return posed.rotate((0, 0, 0), (0, 1, 0), -rotation).val()

    carrier = local(fb.wheel_link(), 'wheel_link')
    front = local(fb.front_link(), 'front_link')
    spacer = fb.apex_spacer().val()
    # Same concentric race and retaining-ring envelopes as fivebar.bought_parts.
    def race(key):
        lo, hi = fb.Y[key]
        return fb.bearing(60, 78, hi - lo, lo).val()

    races = race('apex_bearing_in').fuse(race('apex_bearing'))
    clip = fb.bearing(57., 66., 2., fb.Y['circlip'][0] + .05).val()
    # Keep the stock screw comparison separate. These are neither a D69
    # attachment nor an excuse to exempt an interference from review.
    screws = fb.screw_groups(frames, joints)['screws_wheel'].translate((-ex, 0, -ez))
    screws = screws.rotate((0, 0, 0), (0, 1, 0), -rotation).val()
    # Read the rig datum before the body replaces the wheel proxy in this interpreter.
    rig_plane = sum(fb.Y['tyre']) / 2
    tyre_wp, wheel_wp = body._fivebar().botwheel()
    tyre, wheel = tyre_wp.val(), wheel_wp.val()
    plane = tyre.BoundingBox().center.y
    width = params['hub_width_mm']
    cover = plane - width / 2
    drum = fb.ycyl(params['hub_od_mm'] / 2, cover, cover + width).val()
    face = fb.Y['wheel_link'][1]
    budget = wheel_plane(face_y=face, middle_y=sum(fb.Y['wheel_link']) / 2, datum_y=body.y_off(),
                         plane_y=plane, cover_y=cover)
    budget['rig_plane_y'] = rig_plane
    budget['rig_plane_from_mid'] = rig_plane - budget['carrier_mid_y']
    budget['proxy_exposed_shaft'] = cover - wheel.BoundingBox().ymin
    shift = (0, budget['outward_shift'], 0)
    shapes = dict(carrier=carrier, front=front, spacer=spacer, races=races, clip=clip,
                  tyre=tyre, drum=drum, wheel=wheel)
    surfaces = {k: cylinders(s) for k, s in shapes.items()}
    throat, = [row for row in surfaces['carrier'] if row[0] == 22.]
    diameter, start, end = throat
    # These filled gauges bound occupancy only. A D-flat, cable void, split,
    # fasteners or actual bearing fits are not inferred from a cylinder.
    gauges = {f'gauge_{d:g}': fb.ycyl(d / 2, face - GRIP, face).val()
              for d in (NOMINAL_D, diameter, diameter + 2)}
    checks = {k: relation(carrier, s) for k, s in (shapes | gauges).items() if k != 'carrier'}
    for name in ('drum', 'wheel', 'tyre'):
        checks[name + '_shifted'] = relation(carrier, shapes[name].translate(shift))
    result = {
        'scope': 'Model-only section at 300 mm. W1 inputs absent. No release or physical qualification.',
        'carrier_rotation_deg': rotation,
        'plane_mm': budget,
        'coaxial_diameter_y_min_y_max_mm': surfaces,
        'throat_mm': {'span': end - start, 'span_shortfall': GRIP - (end - start),
                      'allowance_per_side_16_round': (diameter - NOMINAL_D) / 2,
                      'allowance_per_side_study_axle': (diameter - params['axle_d_mm']) / 2},
        'old_lead': {'sleeve_mm': fb.CABLE_D, 'internal_channel_enabled': fb.P['hollow'],
                     'exit_station_y_mm': fb.Y['hub'][0] - 4.},
        'carrier_relations': checks,
        'old_four_bolt_control_only': {'carrier_to_screws': relation(carrier, screws),
                                       'drum_to_screws': relation(drum, screws)},
    }
    return result, shapes


def profiles(shapes):
    """Axial cut through opposite clearance holes at 45° in the carrier frame.

    Output coordinates are (module y, signed radius). Normalize winding, start
    vertex and wire order so changes in kernel enumeration do not change paths.
    """
    import cadquery as cq

    plane = cq.Face.makePlane(300, 300, (0, 60, 0), (0, 0, 1))
    paths = {}
    for name, shape in shapes.items():
        cut = shape.rotate((0, 0, 0), (0, 1, 0), 45).intersect(plane)
        wires = []
        for wire in cut.Wires():
            if not wire.IsClosed():
                raise ValueError('Open section')
            points = [(round(p.y, 3), round(p.x, 3)) for p in wire.sample(.03)[0]]
            turns = [seq[i:] + seq[:i] for seq in (points, points[::-1]) for i in range(len(seq))]
            wires.append('M' + ' '.join(f'{y or 0:g},{r or 0:g}' for y, r in min(turns)) + 'Z')
        if not wires:
            raise ValueError(f'Missing {name} section')
        paths[name] = ' '.join(sorted(wires))
    return paths


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profiles', action='store_true')
    options = parser.parse_args()
    report, geometry = study()
    print(json.dumps(profiles(geometry) if options.profiles else report, indent=2, allow_nan=False))
