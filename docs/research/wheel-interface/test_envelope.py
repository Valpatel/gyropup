"""Opt-in geometry screens. All station examples below are synthetic controls."""
import importlib
import json
import math
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree

import pytest

env = importlib.import_module('docs.research.wheel-interface.envelope')
w1 = importlib.import_module('docs.research.wheel-interface.worksheet')


def example(**overrides):
    # A simple synthetic segment with a 65 mm symmetric cover and a shoulder
    # flush to its inboard face. No physical wheel has supplied these values.
    data = dict(s_rim=-32.5, s_cover_max=0, s_start=0, s_end=76, s_cable=76, s_tip=76)
    return w1.seat_window(**(data | overrides))


def test_travel_is_independent_of_rim_offset():
    base, moved = example(), example(s_rim=-40)
    assert base['outer_edge_s_interval'] == moved['outer_edge_s_interval'] == [8, 31]
    assert base['travel_mm'] == moved['travel_mm'] == 23
    assert base['plane_from_face_mm'] == [40.5, 63.5]
    assert moved['plane_from_face_mm'] == [48, 71]
    assert example(s_cover_max=2)['plane_from_face_mm'] == [42.5, 63.5]


def test_interrupted_flat_and_cable_can_exclude_a_long_shaft():
    assert example(s_start=11, s_end=56)['outer_edge_s_interval'] == [11, 11]
    denied = example(s_start=11, s_end=56, s_cable=55)
    assert denied['outer_edge_s_interval'] is denied['plane_from_face_mm'] is None
    assert denied['shortfall_mm'] == 1
    assert example(s_end=45)['shortfall_mm'] == 8


@pytest.mark.parametrize('invalid', [
    {'s_start': -1}, {'s_end': 77}, {'s_start': 31, 's_end': 30},
    {'s_cable': 77}, {'s_cable': None}, {'s_rim': math.nan},
    {'s_tip': math.inf}, {'s_cover_max': False},
])
def test_invalid_station_rejected(invalid):
    with pytest.raises(ValueError):
        example(**invalid)


@pytest.fixture(scope='module')
def native():
    # The body selects its wheel proxy globally. Keep that choice and CAD
    # imports in a fresh interpreter, away from other tests.
    if any(importlib.util.find_spec(name) is None for name in ('cadquery', 'cadagent')):
        pytest.skip('Native screens require the project CAD environment')
    probe = """
from importlib import import_module
import json
module = import_module('docs.research.wheel-interface.envelope')
data, solids = module.study()
print(json.dumps([data, module.profiles(solids)], allow_nan=False))
"""
    return json.loads(subprocess.check_output([sys.executable, '-B', '-c', probe], text=True))


def test_unmodified_carrier_gauges(native):
    report, _ = native
    pairs = report['carrier_relations']
    assert pairs['gauge_16']['gap_mm'] == pytest.approx(3)
    assert pairs['gauge_22']['state'] == 'touching'
    assert pairs['gauge_24']['state'] == 'overlapping'
    volume = math.pi * (12**2 - 11**2) * 20.81
    assert pairs['gauge_24']['overlap_mm3'] == pytest.approx(volume, abs=.001)
    assert report['throat_mm']['span_shortfall'] == pytest.approx(24.19)
    assert not report['old_lead']['internal_channel_enabled']


def test_actual_axial_and_radial_budgets(native):
    report, _ = native
    plane = report['plane_mm']
    assert plane['rig_plane_y'] == pytest.approx(104.8)
    assert plane['rig_plane_from_mid'] == pytest.approx(37.8)
    assert plane['plane_from_mid'] == pytest.approx(47.5)
    assert plane['proxy_exposed_shaft'] == pytest.approx(86)
    assert plane['seat_y'] == [35, 80]
    assert plane['plane_y'] == pytest.approx(114.5)
    assert plane['shifted_plane_y'] == pytest.approx(120.5)
    assert plane['track'] == pytest.approx(434.0996)
    assert plane['shifted_track'] == pytest.approx(446.0996)
    assert plane['shifted_plane_from_seat_outer_middle_inner'] == pytest.approx([40.5, 63, 85.5])
    pairs = report['carrier_relations']
    assert pairs['drum']['gap_mm'] == pytest.approx(2)
    assert pairs['drum_shifted']['gap_mm'] == pytest.approx(8)
    assert pairs['wheel_shifted']['gap_mm'] == pytest.approx(2.5)
    assert pairs['tyre_shifted']['gap_mm'] == pytest.approx(8.5)


def test_bearing_journal_and_ring(native):
    report, _ = native
    coords = report['coaxial_diameter_y_min_y_max_mm']
    for diameter, low, high in [(48, -6, 53.99), (57, .8, 2.95), (60, 2.95, 45),
                                (22, 53.99, 74.8), (50.06, 74.8, 80)]:
        assert [diameter, low, high] in coords['carrier']
    assert [60, 3, 13] in coords['races'] and [60, 35, 45] in coords['races']
    pairs = report['carrier_relations']
    assert pairs['front']['gap_mm'] == pytest.approx(1.52)
    assert pairs['spacer']['gap_mm'] == pytest.approx(.1)
    assert pairs['clip']['state'] == pairs['races']['state'] == 'touching'


def test_section_uses_measured_contours(native):
    _, paths = native
    svg = ElementTree.parse(Path(__file__).with_name('section.svg'))
    saved = {p.attrib['id']: p.attrib['d'] for p in svg.findall('.//{*}path[@id]')}
    assert saved == paths
