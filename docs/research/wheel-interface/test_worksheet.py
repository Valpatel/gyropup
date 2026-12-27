"""Offline W1 controls. The invented numbers exist only in tests and describe no specimen."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import worksheet as w  # noqa: E402


def fixture():
    left = dict(
        unit=7, side='left', record_id='control-A', measured_on='2001-02-03', source='measured',
        profile='single_flat', shaft_diameter_mm=20, across_flat_mm=17, bore_mm=6,
        s_tip_mm=80, s_start_mm=3, s_end_mm=70, s_cable_mm=57.1, s_cover_max_mm=4.1, s_rim_mm=-19,
        hub_swept_width_mm=52, cover_sweep_diameter_mm=131, tyre_sweep_diameter_mm=230,
        tyre_width_mm=54, tyre_psi=25, cover_axial_tir_mm=0, tyre_radial_tir_mm=0.21,
        mass_g=2810, kv_rpm_v=12, r_ohm=0.07, l_uh=41, pole_pairs=11, lead_od_mm=4,
        shaft_hardness='file control', hall_order='table A', cable_note='lead control', seal_note='seal control',
    )
    right = dict(left, unit=9, side='right', record_id='control-B', s_start_mm=22, s_end_mm=65,
                 mass_g=3060, s_cable_mm=80, s_cover_max_mm=-2)
    sheet = {'schema': 'gyropup.w1/1', 'units': [left, right]}
    inventory = {'schema': 'gyropup.inventory/1', 'folder': w.FOLDER, 'arrived': [{'date': '2001-02-01', 'count': 2}],
                 'units': [{key: row[key] for key in ('unit', 'side', 'hall_order', *w.SHARED)}
                           for row in (right, left)]}
    return sheet, inventory


class WorksheetTests(unittest.TestCase):
    def test_no_default_observations(self):
        blank = w.read(w.BLANK)
        self.assertEqual(blank['units'], [dict.fromkeys(w.FIELDS)] * 2)
        self.assertTrue(w.check(blank, w.read(w.INVENTORY))[0])
        sheet, inventory = fixture()
        inventory.update(arrived=[], units=[])
        errors, _ = w.check(sheet, inventory)
        self.assertEqual(len(errors), 3)  # arrivals and two independently missing units

    def test_complete_does_not_imply_space(self):
        errors, screens = w.check(*fixture())
        self.assertEqual(errors, [])
        self.assertEqual(screens['row 1'], dict(straight_mm=67, first_s_mm=12.1, last_s_mm=57.1,
                                                available_mm=45, shortfall_mm=0, travel_mm=0,
                                                outer_edge_s_interval=[12.1, 12.1], plane_from_face_mm=[31.1, 31.1]))
        self.assertEqual(screens['row 2']['shortfall_mm'], 2)
        sheet, inventory = fixture()
        sheet['units'][0].update(profile='opposed_flats', s_cable_mm=1)
        errors, screens = w.check(sheet, inventory)
        self.assertEqual(errors, [])
        self.assertEqual(screens['row 1']['available_mm'], 0)
        self.assertEqual(screens['row 1']['shortfall_mm'], 45)
        self.assertIsNone(screens['row 1']['plane_from_face_mm'])

    def test_both_units_are_required(self):
        for index in range(2):
            for field in w.FIELDS:
                sheet, inventory = fixture()
                del sheet['units'][index][field]
                errors, screens = w.check(sheet, inventory)
                self.assertIn(field, errors[0])
                self.assertNotIn('row ' + str(index + 1), screens)
                self.assertEqual(len(screens), 1)

    def test_diameters_must_enclose_the_shaft(self):
        for cover, tyre in ((13.1, 18), (20, 230), (19.9, 230), (131, 131), (131, 23)):
            with self.subTest(cover=cover, tyre=tyre):
                sheet, inventory = fixture()
                sheet['units'][0].update(cover_sweep_diameter_mm=cover, tyre_sweep_diameter_mm=tyre)
                errors, screens = w.check(sheet, inventory)
                self.assertIn('shaft < cover < tyre', ' '.join(errors))
                self.assertNotIn('row 1', screens)

    def test_tread_must_clear_the_shaft_even_at_minimum_radius(self):
        # Ø230 swept tyre and Ø20 shaft. 105 mm of indicator travel leaves
        # only 10 mm at the low point, exactly the shaft radius.
        for runout in (105, 110):
            with self.subTest(runout=runout):
                sheet, inventory = fixture()
                sheet['units'][0].update(tyre_radial_tir_mm=runout)
                errors, screens = w.check(sheet, inventory)
                self.assertIn('minimum tread radius', ' '.join(errors))
                self.assertNotIn('row 1', screens)

    def test_confirmed_missing_grip_and_unknown_are_distinct(self):
        sheet, inventory = fixture()
        row = sheet['units'][0]
        row.update(s_start_mm=0, s_end_mm=0)
        errors, screens = w.check(sheet, inventory)
        self.assertEqual(errors, [])
        screen = screens['row 1']
        for key in ('outer_edge_s_interval', 'plane_from_face_mm', 'first_s_mm', 'last_s_mm'):
            self.assertIsNone(screen[key])
        self.assertEqual(screen['available_mm'], 0)
        self.assertEqual(screen['shortfall_mm'], 45)
        for station in (None, 3):
            row.update(s_start_mm=station, s_end_mm=station)
            errors, screens = w.check(sheet, inventory)
            self.assertTrue(errors)
            self.assertNotIn('row 1', screens)

    def test_inboard_plane_prompts_datum_check(self):
        sheet, inventory = fixture()
        sheet['units'][0].update(s_rim_mm=19)
        errors, screens = w.check(sheet, inventory)
        self.assertEqual(errors, [])
        self.assertEqual(screens['row 1']['plane_from_face_mm'], [-6.9, -6.9])
        self.assertIn('inboard', screens['row 1']['datum_review'])

    def test_swept_width_includes_screw_heads(self):
        sheet, inventory = fixture()
        row = sheet['units'][0]
        # 52 mm hub from -52 to 0 plus a screw projecting to +5.
        row.update(s_rim_mm=-48, s_cover_max_mm=5, hub_swept_width_mm=57)
        self.assertEqual(w.check(sheet, inventory)[0], [])
        row.update(hub_swept_width_mm=52)
        self.assertTrue(w.check(sheet, inventory)[0])

    def test_invalid_observations(self):
        for key, value in (
            ('source', 'listing'), ('record_id', ' '), ('seal_note', 'TBD'), ('profile', 'round'),
            ('unit', True), ('pole_pairs', 2.5), ('pole_pairs', 10 ** 360),
            ('measured_on', '2001-02-29'), ('side', []),
            ('tyre_psi', '25'), ('lead_od_mm', True), ('kv_rpm_v', 0), ('mass_g', -1),
            ('shaft_diameter_mm', float('inf')), ('s_rim_mm', float('nan')), ('bore_mm', 17),
            ('across_flat_mm', 10), ('across_flat_mm', 20), ('s_start_mm', -1), ('s_end_mm', 3),
            ('s_end_mm', 81), ('s_cable_mm', 81), ('s_rim_mm', -70), ('cover_axial_tir_mm', 52),
            ('tyre_radial_tir_mm', 115), ('cover_sweep_diameter_mm', 230), ('extra_field', 1),
        ):
            with self.subTest(key=key, value=value):
                sheet, inventory = fixture()
                sheet['units'][0][key] = value
                errors, screens = w.check(sheet, inventory)
                self.assertTrue(errors)
                self.assertNotIn('row 1', screens)

    def test_reused_identity_and_inconsistent_inventory(self):
        for key in ('side', 'unit', 'record_id'):
            sheet, inventory = fixture()
            sheet['units'][1][key] = sheet['units'][0][key]
            self.assertIn('row 2: reused ' + key, w.check(sheet, inventory)[0])
        for key in ('side', 'hall_order', *w.SHARED):
            sheet, inventory = fixture()
            inventory['units'][0][key] = None
            self.assertIn('row 2: missing or inconsistent inventory ' + key, w.check(sheet, inventory)[0])
        sheet, inventory = fixture()
        inventory['units'].append(inventory['units'][0])
        self.assertTrue(w.check(sheet, inventory)[0])

    def test_inventory_formats_and_dates(self):
        sheet, inventory = fixture()
        inventory['units'][1]['hall_order'] = [1, 3, 2, 6, 4, 5]
        sheet['units'][0]['hall_order'] = [1, 3, 2, 6, 4, 5]
        self.assertEqual(w.check(sheet, inventory)[0], [])
        inventory['units'][1]['hall_order'][0] = True
        self.assertTrue(w.check(sheet, inventory)[0])
        for event in ({'date': '2001-02-01', 'count': True}, {'date': '2001-02-04', 'count': 2},
                      {'date': None, 'count': 2}, {'date': '2001-02-01', 'count': '2'}):
            sheet, inventory = fixture()
            inventory['arrived'] = [event]
            errors, screens = w.check(sheet, inventory)
            self.assertTrue(errors)
            self.assertEqual(len(screens), 2)  # inventory check independent of axial lengths

    def test_malformed_data(self):
        sheet, inventory = fixture()
        for shape in (None, {}, 1, [], [None], [[], {}], sheet['units'] * 2):
            self.assertTrue(w.check(dict(sheet, units=shape), inventory)[0])
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / 'observations.json'
            for bad in ('{"a":1,"a":2}', '[NaN]', '[Infinity]', '{'):
                data.write_text(bad, encoding='utf-8')
                self.assertRaises(ValueError, w.read, data)


if __name__ == '__main__':
    unittest.main()
