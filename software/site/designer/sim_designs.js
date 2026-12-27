// Public simulator availability. Archived source/data remain available to research tools.
export const PUBLIC_DESIGNS = Object.freeze([
  Object.freeze({ group: 'Gyropup', name: 'Gyropup v2 (five-bar)', file: 'v2', available: true }),
  Object.freeze({ group: 'Turret', name: 'Turret on the Orin AGX box', file: 'turret-box', available: true }),
]);
export const LEGACY_UNAVAILABLE = 'This selection is unavailable. The serial leg is retired. Showing the current five-bar Gyropup.';
export function resolvePublicDesign(value) {
  return PUBLIC_DESIGNS.find(design => design.file === value && design.available)?.file ?? 'v2';
}

// Restored <option>s are not part of the recording catalogue. Validate the
// active summary first, then verify that the response matches the selection.
export function isPublicReplay(key, state) {
  const scenarios = state.summary?.scenarios;
  return !state.bench && state.modelKey === 'v2' && !!scenarios &&
    typeof key === 'string' && /^v2\/[a-z0-9_-]+$/.test(key) && Object.hasOwn(scenarios, key.slice(3));
}

const recordedJoints = ['motor_f_l','knee_f_l','motor_r_l','knee_r_l','wheel_l',
  'motor_f_r','knee_f_r','motor_r_r','knee_r_r','wheel_r'];
export function matchesFiveBarRecording(key, run) {
  const layout = run?.qpos_layout;
  if (layout?.root !== 0 || typeof run.scenario !== 'string' || key !== 'v2/'+run.scenario) return false;
  const slots = recordedJoints.map(name => layout[name]);
  return slots.every(index => Number.isInteger(index) && index >= 7) && new Set(slots).size === slots.length;
}
