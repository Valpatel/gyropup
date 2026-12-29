/** Offline measurements in the original assembly frame. No scene or asset is replaced. */
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {json} from 'node:stream/consumers';
import {registerHooks} from 'node:module';
import {CURRENT_ROBOT_SOURCE} from '../../../software/site/designer/robot_current_source.js';

const site = new URL('../../../software/site/', import.meta.url);
const vendor = new URL('designer/kit/vendor/three/', site);
registerHooks({resolve(specifier, context, next) {
  if (specifier === 'three') return {url: new URL('three.module.min.js', vendor).href, shortCircuit: true};
  if (specifier.startsWith('three/addons/')) {
    return {url: new URL(specifier.slice('three/'.length), vendor).href, shortCircuit: true};
  }
  return next(specifier, context);
}});
const {Vector3, Float32BufferAttribute} = await import('three');
const {buildCurrentRobot} = await import('../../../software/site/designer/current_robot.js');

async function fetcher(url, {signal}) {
  assert.equal(url.origin, 'https://fixture.invalid');
  assert.match(url.pathname, /^\/web\/robot-current\/(manifest\.json|meshes\/[\w.-]+\.stl)$/);
  const path = url.pathname.replace('/web/', 'assets/');
  return new Response(await readFile(new URL(path, site), {signal}));
}

const {poses, groups, candidate} = await json(process.stdin);
const robot = await buildCurrentRobot('https://fixture.invalid/', {source: CURRENT_ROBOT_SOURCE, fetcher});
const rad = Math.PI / 180;
function pose({leg_mm, pitch_deg, roll_mm, wheel_deg}) {
  robot.setPose({legMM: leg_mm, rollMM: roll_mm, pitch: pitch_deg * rad, wheel: wheel_deg * rad});
  // Report in assembly coordinates, leaving the scale and joint transforms intact.
  robot.base.position.set(0, 0, 0);
  robot.base.quaternion.identity();
  robot.group.updateWorldMatrix(true, true);
}

function sample(attribute, object, indices) {
  return indices.map(i => {
    const p = new Vector3().fromBufferAttribute(attribute, i).applyMatrix4(object.matrixWorld);
    return [p.z * 1000, p.x * 1000, p.y * 1000];
  });
}

try {
  assert.equal(robot.parts.length, 228);
  if (candidate) {
    const {captureCarrier} = await import('./capture-carrier.mjs');
    process.stdout.write(JSON.stringify(await captureCarrier(robot, candidate, pose, sample)));
  } else {
    pose(poses[0]);
    const probes = {};
    for (const [name, {indices, axes}] of Object.entries(groups)) {
      const {mesh, owner} = robot.parts.find(part => part.mesh.name === name);
      const side = name[0];
      assert.equal(owner, side + '.apex_point');
      assert.equal(mesh.parent, robot.owners[owner]);
      const carrier = robot.parts.find(part => part.mesh.name === side + '.wheel_link');
      assert.equal(carrier.mesh.parent, robot.owners[side + '.wheel_link']);
      // Keep the retained STL attached to its original owner. Localize independent
      // native axis probes under each real frame once at home, just like the loader.
      const samples = {retained: () => sample(mesh.geometry.attributes.position, mesh, indices)};
      for (const role of ['wheel_link', 'apex_point', 'wheel']) {
        const parent = robot.owners[side + '.' + role];
        const points = new Float32BufferAttribute(axes.flatMap(([x, y, z]) => [y / 1000, z / 1000, x / 1000]), 3);
        points.applyMatrix4(parent.matrixWorld.clone().invert());
        samples[role] = () => sample(points, parent, axes.map((_, i) => i));
      }
      probes[name] = samples;
    }
    function snapshot(p) {
      pose(p);
      return Object.entries(probes).map(([name, samples]) => ({
        id: p.id, name,
        points: Object.fromEntries(Object.entries(samples).map(([key, read]) => [key, read()])),
      }));
    }
    const rows = poses.flatMap(snapshot);
    assert.deepEqual(snapshot(poses[0]), rows.slice(0, Object.keys(probes).length));
    process.stdout.write(JSON.stringify(rows));
  }
} finally {
  robot.dispose();
}
