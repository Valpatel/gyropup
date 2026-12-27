import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFile } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
import { siteFiles } from '../../../tools/site/site-files.mjs';
import { PUBLIC_DESIGNS, LEGACY_UNAVAILABLE, resolvePublicDesign, isPublicReplay, matchesFiveBarRecording } from '../../../software/site/designer/sim_designs.js';

const LEGACY_DESIGN = 'designs/default.json';

test('public choices contain only the current robot and its independent bench', () => {
  assert.deepEqual(PUBLIC_DESIGNS.filter(d => d.available).map(d => d.file), ['v2', 'turret-box']);
  assert.equal(PUBLIC_DESIGNS.some(d => d.file === LEGACY_DESIGN), false);
  assert.match(LEGACY_UNAVAILABLE, /serial.*retired.*five-bar/i);
});
test('links and restored values cannot opt into the retired loader', () => {
  for (const value of [LEGACY_DESIGN, '@designer', 'v1', '../designs/default.json', '', null, undefined]) {
    assert.equal(resolvePublicDesign(value), 'v2', String(value));
  }
  for (const value of ['v2', 'turret-box']) assert.equal(resolvePublicDesign(value), value);
});
test('v1 design and procedural research source remain available', async () => {
  const design = JSON.parse(await readFile(new URL('../../../hardware/designs/default.json', import.meta.url)));
  assert.ok(design.name);
  const source = await readFile(new URL('../../../software/site/designer/robot3d.js', import.meta.url), 'utf8');
  assert.match(source, /export function buildRobot/);
});

test('retired identities stay out of the bundle alongside valid design downloads', () => {
  for (const source of ['hardware/designs/default.json', 'hardware/exports/sim/default/drive.mp4',
                        'hardware/exports/sim/default/summary.json', 'hardware/exports/links/manifest.json',
                        'hardware/exports/links/shin/part.stl']) {
    assert.equal(siteFiles([source]).size, 0, source);
  }
  for (const path of ['exports/sim/v2/summary.json', 'exports/sim/turret_box/manifest.json',
                       'exports/sim/default-other/preserved.json', 'exports/links-guide/diagram.svg',
                       'designs/future.json']) {
    assert.equal(siteFiles(['hardware/' + path]).get(path), 'hardware/' + path);
  }
});

test('guide aliases never expose untracked or competing files', () => {
  assert.equal(siteFiles(['hardware/exports/sim/README.md']).size, 0);
  assert.throws(() => siteFiles(['hardware/designs/README.md','software/simulation/design-selection.md']),
    /Publication collision/);
});

test('the historical layout estimator requires an explicit source file', () => {
  const run = (...args) => spawnSync(process.execPath, ['tools/engineering/robot/derive.mjs', ...args],
    {cwd: new URL('../../../', import.meta.url), encoding: 'utf8'});
  const implicit = run();
  assert.equal(implicit.status, 2);
  assert.match(implicit.stderr, /five-bar/);
  assert.equal(implicit.stdout, '');
  const explicit = run('hardware/designs/default.json');
  assert.equal(explicit.status, 0, explicit.stderr);
  assert.ok(JSON.parse(explicit.stdout).mass.total_kg > 0);
});


test('only named recordings on the active five-bar are selectable', () => {
  const state = {modelKey:'v2', bench:false, summary:{scenarios:{drive:{}}}};
  assert.equal(isPublicReplay('v2/drive', state), true);
  for (const key of ['default/drive','v2/../default/drive','v2/missing','v2/toString','v2/drive?x',null])
    assert.equal(isPublicReplay(key, state), false, String(key));
  for (const edit of [{bench:true},{summary:null},{modelKey:'designs/default.json'}])
    assert.equal(isPublicReplay('v2/drive', {...state,...edit}), false);
});

test('all stored five-bar runs match their scenario and distinct leg joints, no serial run does', async () => {
  const load = async name => JSON.parse(await readFile(new URL('../../../hardware/exports/sim/'+name+'.json', import.meta.url)));
  const {scenarios} = await load('v2/summary');
  assert.ok(Object.keys(scenarios).includes('drive'));
  for (const name of Object.keys(scenarios)) {
    const key = 'v2/'+name;
    const run = await load(key);
    assert.ok(matchesFiveBarRecording(key, run), key);
    assert.equal(matchesFiveBarRecording(key+'-other', run), false);
    run.qpos_layout.knee_f_r = run.qpos_layout.knee_r_r;
    assert.equal(matchesFiveBarRecording(key, run), false);
  }
  const retired = await load('default/summary');
  assert.ok(Object.keys(retired.scenarios).includes('drive'));
  for (const name of Object.keys(retired.scenarios)) {
    assert.equal(matchesFiveBarRecording('v2/'+name, await load('default/'+name)), false, name);
  }
});
