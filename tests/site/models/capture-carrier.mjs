/** Test-only. Localize freshly exported STL vertices on the actual Three
 * leg frames. Never change the old parts, their parents or the site assets. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {join} from 'node:path';
import {Mesh, Matrix4} from 'three';
import {STLLoader} from 'three/addons/loaders/STLLoader.js';

const drivers = {
  motor_front: 'fixed', motor_rear: 'fixed',
  upper_link_front: 'upper_front', upper_link_rear: 'upper_rear',
  front_link: 'front_link', wheel_link: 'wheel_link',
  screws_wheel: 'wheel_link', washers_wheel: 'wheel_link',
};

export async function captureCarrier(robot, input, pose, sample) {
  const {parts, folder, rigid, live} = input;
  const basis = new Matrix4().set(0,1,0,0, 0,0,1,0, 1,0,0,0, 0,0,0,1)
    .multiply(new Matrix4().makeScale(.001,.001,.001));
  const loader = new STLLoader();
  const attached = [];
  try {
    pose(live[0]);
    const home = Object.fromEntries(Object.keys(rigid[0]).map(k => [k, robot.owners[k].rotation.x]));
    for (const [name, rec] of Object.entries(parts)) {
      assert.match(rec.file, /^meshes\/[\w.-]+\.stl$/);
      const raw = await readFile(join(folder, rec.file));
      assert.equal(createHash('sha256').update(raw).digest('hex'), rec.sha256);
      const geometry = loader.parse(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length));
      assert.equal(geometry.index, null);
      const [side, kind] = name.split('.');
      const parent = robot.owners[side + '.' + drivers[kind]];
      // Use the same model-space basis and inverse home as the product loader.
      geometry.applyMatrix4(basis).applyMatrix4(parent.matrixWorld.clone().invert());
      const mesh = new Mesh(geometry);
      mesh.name = 'trial.' + name;
      parent.add(mesh);
      attached.push({mesh, name, parent, indices: rec.indices});
    }
    assert.equal(attached.length, 16);
    function observe() {
      robot.group.updateWorldMatrix(true, true);
      return Object.fromEntries(attached.map(({mesh, name, indices}) => {
        const pos = mesh.geometry.attributes.position;
        assert(indices.every(i => Number.isSafeInteger(i) && i >= 0 && i < pos.count));
        return [name, sample(pos, mesh, indices)];
      }));
    }
    function capture(angles, i) {
      pose(live[0]);
      const measured = {};
      for (const [joint, degrees] of Object.entries(angles)) {
        const owner = robot.owners[joint];
        owner.rotation.x = home[joint] + degrees * Math.PI / 180;
        measured[joint] = (owner.rotation.x - home[joint]) * 180 / Math.PI;
      }
      return {id: 'loop-' + i, angles_deg: measured, components: observe()};
    }
    const samples = rigid.map(capture);
    const baseline = live.map(p => {pose(p); return {id:p.id, components:observe()};});
    pose(live[0]);
    assert.deepEqual(observe(), baseline[0].components);
    // Reparent at home preserving world pose. A zero-pose test alone passes.
    for (const {name,mesh} of attached) {
      if (name.endsWith('.screws_wheel') || name.endsWith('.washers_wheel'))
        robot.owners[name[0] + '.apex_point'].attach(mesh);
    }
    const slip = [live[0], live[1]].map(p => {pose(p); return {id:p.id, components:observe()};});
    const wrong = rigid.map(capture);
    return {samples, baseline, slip, wrong};
  } finally {
    for (const {mesh} of attached) {
      mesh.removeFromParent();
      mesh.geometry.dispose();
      mesh.material.dispose();
    }
  }
}
