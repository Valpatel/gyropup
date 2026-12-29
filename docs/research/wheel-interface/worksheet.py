"""Check a copy of worksheet.json against W1 inventory, offline and read-only.

Use an individual, dated record for each hub. See hardware/actuators/wheel-hub-motor/interfaces.md.
All s stations are mm along the shaft from the fixed shoulder (zero) toward the free end.
The straight D interval excludes threads, transitions and damaged sections. s_cable is its
independent upper limit from the lead or boot (use the tip only if unobstructed).
s_rim is the signed rim mid-plane. s_cover_max is the most inboard rotating cover point,
including fasteners, over a full turn. Include those fasteners in the swept width and diameter.

A complete record can rule out an axial arrangement. It cannot establish fit or qualify hardware.
"""
import argparse
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FOLDER = 'hardware/actuators/wheel-hub-motor'
INVENTORY = HERE.parents[2] / FOLDER / 'inventory.json'
BLANK = HERE / 'worksheet.json'

# Proposed seat and gap in docs/legs/wheel-change-plan.md, W2. Neither is an observation.
SEAT_MM, GAP_MM = 45, 8
SHARED = ('mass_g', 'kv_rpm_v', 'r_ohm', 'l_uh')
POSITIVE = SHARED + (
    'shaft_diameter_mm', 'across_flat_mm', 'bore_mm', 's_tip_mm', 'hub_swept_width_mm',
    'cover_sweep_diameter_mm', 'tyre_sweep_diameter_mm', 'tyre_width_mm', 'tyre_psi', 'lead_od_mm',
)
SIGNED = ('s_rim_mm', 's_cover_max_mm')
NONNEGATIVE = ('s_start_mm', 's_end_mm', 's_cable_mm', 'cover_axial_tir_mm', 'tyre_radial_tir_mm')
TEXT = ('record_id', 'shaft_hardness', 'cable_note', 'seal_note')
FIELDS = (('unit', 'side', 'source', 'measured_on', 'pole_pairs', 'profile', 'hall_order')
          + TEXT + POSITIVE + SIGNED + NONNEGATIVE)


def text(value):
    return isinstance(value, str) and value.strip().casefold() not in {
        '', '-', '?', 'unknown', 'n/a', 'none', 'tbd', 'nominal', 'listing', 'estimate',
    }


def number(value):
    # Exclude bool, nonfinite inputs and values too large for finite sums and differences.
    return type(value) in (int, float) and abs(value) < sys.float_info.max / 4


def positive_integer(value):
    return type(value) is int and number(value) and value > 0


def observed(value):
    try:
        stamp = date.fromisoformat(value)
        return stamp.isoformat() == value and stamp <= date.today()
    except (ValueError, TypeError):
        return False


def hall_record(value):
    # Inventory leaves the encoding open. Preserve the detection record without inferring wiring.
    return text(value) or (isinstance(value, list) and all(type(n) is int for n in value)
                           and len(set(value)) > 1)


def straight_segment(start, end, tip):
    # Two explicit zeros record the confirmed absence of a usable grip.
    return tip > 0 and (start == end == 0 or 0 <= start < end <= tip)


def observations(row):
    """Reject missing or inconsistent data before computing any envelope."""
    if not isinstance(row, dict):
        return ['expected a unit record']
    errors = []
    if row.keys() - set(FIELDS):
        errors.append('unrecognised field')
    missing = [key for key in FIELDS if row.get(key) is None]
    if missing:
        return errors + ['missing ' + ', '.join(missing)]
    for key in ('unit', 'pole_pairs'):
        if not positive_integer(row[key]):
            errors.append(key + ' must be a positive integer')
    for key, choices in [('side', ('left', 'right')), ('source', ('measured',)),
                         ('profile', ('single_flat', 'opposed_flats'))]:
        if row[key] not in choices:
            errors.append(key + ' must be ' + ' or '.join(choices))
    if not observed(row['measured_on']):
        errors.append('measured_on must be an observation date (YYYY-MM-DD)')
    if not hall_record(row['hall_order']):
        errors.append('hall_order needs detection text or an integer sequence')
    for key in TEXT:
        if not text(row[key]):
            errors.append(key + ' needs a record')
    for key in POSITIVE + SIGNED + NONNEGATIVE:
        value = row[key]
        if not number(value) or (key in POSITIVE and value <= 0) or (key in NONNEGATIVE and value < 0):
            errors.append('invalid ' + key)
    if errors:
        return errors

    if not row['bore_mm'] < row['across_flat_mm'] < row['shaft_diameter_mm']:
        errors.append('expected bore < across flat < shaft diameter')
    if row['profile'] == 'single_flat' and 2 * row['across_flat_mm'] <= row['shaft_diameter_mm']:
        errors.append('single flat cannot remove the shaft axis')
    if not straight_segment(row['s_start_mm'], row['s_end_mm'], row['s_tip_mm']):
        errors.append('expected start < end <= tip or two zeros for confirmed absence')
    if row['s_cable_mm'] > row['s_tip_mm']:
        errors.append('cable limit beyond shaft tip')
    if abs(row['s_cover_max_mm'] - row['s_rim_mm']) >= row['hub_swept_width_mm']:
        errors.append('cover and rim stations inconsistent with swept hub width')
    if row['cover_axial_tir_mm'] >= row['hub_swept_width_mm']:
        errors.append('cover run-out inconsistent with swept hub width')
    if not row['shaft_diameter_mm'] < row['cover_sweep_diameter_mm'] < row['tyre_sweep_diameter_mm']:
        errors.append('expected sweep diameters in mm with shaft < cover < tyre')
    # Swept radius is the maximum reading about the shaft axis. Subtract
    # the full indicator travel once to obtain the minimum tread radius.
    if row['tyre_sweep_diameter_mm'] - 2 * row['tyre_radial_tir_mm'] <= row['shaft_diameter_mm']:
        errors.append('minimum tread radius must exceed shaft radius')
    return errors


def seat_window(*, s_rim, s_cover_max, s_start, s_end, s_cable, s_tip):
    """Necessary axial space where the cover and seat overlap radially.

    Local y points outboard. The station s increases inboard, so a shaft
    station lies at y = wheel_plane_y + s_rim - s. Report the plane relative
    to the proposed outer face to avoid assuming an unmeasured installation.
    """
    values = (s_rim, s_cover_max, s_start, s_end, s_cable, s_tip)
    if not all(number(v) for v in values):
        raise ValueError('finite dimensions required')
    if not (straight_segment(s_start, s_end, s_tip) and 0 <= s_cable <= s_tip):
        raise ValueError('inconsistent straight segment or cable station')
    # Avoid rounding a measured 45 mm segment below the limit.
    rim, cover, start, end, cable, _ = (Decimal(str(v)) for v in values)
    first = max(start, cover + GAP_MM)
    last = min(end, cable)
    available = max(Decimal(0), last - first)
    edges = [first, last - SEAT_MM] if available >= SEAT_MM else None
    screen = {
        'straight_mm': float(end - start),
        'first_s_mm': float(first) if end else None,
        'last_s_mm': float(last) if end else None,
        'available_mm': float(available),
        'shortfall_mm': float(max(Decimal(0), SEAT_MM - available)),
        'outer_edge_s_interval': [float(v) for v in edges] if edges else None,
        'plane_from_face_mm': [float(v - rim) for v in edges] if edges else None,
        'travel_mm': float(max(Decimal(0), available - SEAT_MM)),
    }
    if edges and edges[0] < rim:
        screen['datum_review'] = 'Plane can lie inboard of the seat face. Check shoulder zero and rim sign.'
    return screen


def axial(row):
    return seat_window(**{key: row[key + '_mm'] for key in (
        's_rim', 's_cover_max', 's_start', 's_end', 's_cable', 's_tip')})


def check(sheet, inventory):
    errors, screens = [], {}
    if not isinstance(sheet, dict) or set(sheet) != {'schema', 'units'} or sheet['schema'] != 'gyropup.w1/1':
        return ['expected gyropup.w1/1 worksheet'], screens
    rows = sheet['units']
    if not isinstance(rows, list) or len(rows) != 2:
        return ['expected two unit records'], screens

    if (not isinstance(inventory, dict) or inventory.get('schema') != 'gyropup.inventory/1'
            or inventory.get('folder') != FOLDER):
        return ['wrong hub inventory'], screens
    arrivals, units = inventory.get('arrived'), inventory.get('units')
    if not isinstance(arrivals, list) or not all(
            isinstance(a, dict) and positive_integer(a.get('count')) and observed(a.get('date')) for a in arrivals):
        errors.append('invalid inventory arrival date or count')
        arrivals = []
    elif sum(a['count'] for a in arrivals) < 2:
        errors.append('inventory lacks two arrivals')
    if not isinstance(units, list):
        return errors + ['inventory lacks unit records'], screens

    seen, dates = set(), []
    for index, row in enumerate(rows, start=1):
        prefix = f'row {index}: '
        invalid = observations(row)
        if invalid:
            errors.extend(prefix + message for message in invalid)
            continue
        dates.append(row['measured_on'])
        for key in ('unit', 'side', 'record_id'):
            identity = key, str(row[key]).strip().casefold()
            if identity in seen:
                errors.append(prefix + 'reused ' + key)
            seen.add(identity)
        records = [u for u in units if isinstance(u, dict) and positive_integer(u.get('unit'))
                   and u['unit'] == row['unit']]
        if len(records) != 1:
            errors.append(prefix + 'expected one matching inventory unit')
        else:
            record = records[0]
            for key in ('side', 'hall_order') + SHARED:
                value = record.get(key)
                if (value != row[key] or (key in SHARED and not number(value))
                        or (key == 'hall_order' and not hall_record(value))):
                    errors.append(prefix + 'missing or inconsistent inventory ' + key)
        screens[f'row {index}'] = axial(row)
    for n, stamp in enumerate(sorted(dates), start=1):
        if arrivals and sum(a['count'] for a in arrivals if a['date'] <= stamp) < n:
            errors.append('observations precede recorded arrivals')
            break
    return errors, screens


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicate JSON key')
    return result


def nonfinite(token):
    raise ValueError('non-finite JSON number')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique, parse_constant=nonfinite)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worksheet', nargs='?', type=Path, default=BLANK)
    args = parser.parse_args()
    try:
        errors, screens = check(read(args.worksheet), read(INVENTORY))
    except (OSError, ValueError, RecursionError):
        parser.error('cannot read worksheet or inventory as JSON with unique keys')
    print(json.dumps({
        'intake_complete': not errors, 'errors': errors,
        'provisional_w2': {'seat_mm': SEAT_MM, 'cover_gap_mm': GAP_MM, 'rows': screens},
        'limits': 'Axial lengths only. Verify original measurements. No fit, qualification or fabrication decision.',
    }, indent=2, allow_nan=False))
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
