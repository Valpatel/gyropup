"""The simulators reach the CAD turret and their meshes: both broke in the move to hardware/ and software/, unseen, because
the other tests stand in for the model."""
import struct

import pytest

mujoco = pytest.importorskip('mujoco')


def _tetra(path):
    p = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)]
    tris = [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)]
    path.write_bytes(b'\0' * 80 + struct.pack('<I', 4) + b''.join(
        struct.pack('<12fH', 0, 0, 0, *(c for i in t for c in p[i]), 0) for t in tris))


@pytest.mark.parametrize('meshdir, folder', [('meshdir="../rig" ', 'rig'), ('', 'build')])
def test_meshes_are_found_from_any_working_directory(tmp_path, monkeypatch, meshdir, folder):
    from software.simulation.scenarios import with_mesh_folder
    for d in ('build', 'rig', 'elsewhere'):
        (tmp_path / d).mkdir()
    _tetra(tmp_path / folder / 'part.stl')
    monkeypatch.chdir(tmp_path / 'elsewhere')
    xml = (f'<mujoco><compiler {meshdir}angle="radian"/><asset><mesh name="part" file="part.stl"/></asset>'
           '<worldbody><geom type="mesh" mesh="part"/></worldbody></mujoco>')
    assert mujoco.MjModel.from_xml_string(with_mesh_folder(xml, tmp_path / 'build')).nmesh == 1


def test_the_feed_study_reads_the_cad_turret():
    from software.simulation.turret_feed import geo
    G, tu = geo()
    assert tu.__name__ == 'hardware.cad.turret.turret' and G.tilt_min < 0 < G.tilt_max
