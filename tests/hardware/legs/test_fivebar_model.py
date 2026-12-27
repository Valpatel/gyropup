"""Fast compiled-MJCF controls. A label or a count of three motors per leg cannot identify a five-bar."""
from pathlib import Path

import pytest

mujoco = pytest.importorskip('mujoco')
from software.simulation.scenarios import require_fivebar, run  # noqa: E402

GEOMETRY = {'D_mm': 150, 'l1_mm': 150, 'l2_mm': 250, 'y_off_mm': 100}


def example():
    # Symmetric, unloaded fixture. The hip angles bring both knees to x=0.
    bodies, pins, motors = [], [], []
    for side, y in (('l', .1), ('r', -.1)):
        for arm, x, angle in (('f', .075, 120), ('r', -.075, 60)):
            tag = f'{arm}_{side}'
            wheel = '' if arm == 'f' else f'''
                <body name="wheel_{side}" pos=".25 0 0">
                  <joint name="wheel_{side}" axis="0 1 0"/><geom size=".01"/>
                </body>'''
            bodies.append(f'''
              <body name="upper_{tag}" pos="{x} {y} 0" euler="0 {angle} 0">
                <joint name="motor_{tag}"/><geom size=".01"/>
                <body name="lower_{tag}" pos=".15 0 0" euler="0 {-angle} 0">
                  <joint name="knee_{tag}"/><geom size=".01"/>{wheel}
                </body>
              </body>''')
        pins.append(f'<connect name="apex_{side}" body1="lower_f_{side}" body2="lower_r_{side}" anchor=".25 0 0"/>')
        for name in ('motor_f', 'motor_r', 'wheel'):
            motors.append(f'<motor name="{name}_{side}" joint="{name}_{side}"/>')
    return f'''<mujoco><default><joint axis="0 -1 0"/></default>
        <worldbody><body name="base">{''.join(bodies)}</body></worldbody>
        <equality>{''.join(pins)}</equality><actuator>{''.join(motors)}</actuator></mujoco>'''


def test_current_leg_fixture_and_retired_metadata():
    require_fivebar(mujoco.MjModel.from_xml_string(example()), GEOMETRY)
    with pytest.raises(ValueError, match='five-bar'):
        run(Path('unread.xml'), {'kind': 'serial'}, None)


@pytest.mark.parametrize('original, defect', [
    ('<worldbody>', '<option><flag equality="disable"/></option><worldbody>'),
    ('<worldbody>', '<option><flag constraint="disable"/></option><worldbody>'),
    ('<worldbody>', '<option><flag actuation="disable"/></option><worldbody>'),
    ('name="wheel_l" axis=', 'name="wheel_l" pos=".04 0 0" axis='),
    ('<joint name="knee_f_l"/>', '<joint name="knee_f_l" axis="0 0 1"/>'),
    ('<joint name="knee_f_l"/>', '<joint name="knee_f_l"/><joint name="tilt" axis="0 0 1"/>'),
    ('0.075 -0.1 0', '0.075 0.1 0'),
    ('<motor name="wheel_l"', '<motor name="wheel_l" gear="0"'),
    ('<actuator>', '<tendon><fixed name="strap"><joint joint="knee_f_l" coef="1"/></fixed></tendon>'
                   '<actuator><motor name="pull" tendon="strap"/>'),
    ('joint="motor_f_l"', 'joint="knee_f_l"'),
    ('joint="motor_r_r"', 'joint="knee_r_r"'),
    ('joint="wheel_l"', 'joint="knee_f_l"'),
    ('name="apex_l"', 'name="apex_l" active="false"'),
    ('name="apex_r"', 'name="old_pin"'),
    ('body2="lower_r_r"', 'body2="lower_r_l"'),
    ('anchor=".25 0 0"', 'anchor=".20 0 0"'),
    ('pos=".25 0 0"', 'pos=".24 0 0"'),
    ('pos=".15 0 0"', 'pos=".16 0 0"'),
    ('pos="0.075 0.1 0"', 'pos="0 0.1 0"'),
])
def test_rejects_wrong_drives_or_loop_geometry(original, defect):
    xml = example()
    assert original in xml
    model = mujoco.MjModel.from_xml_string(xml.replace(original, defect, 1))
    with pytest.raises(ValueError, match='five-bar'):
        require_fivebar(model, GEOMETRY)
