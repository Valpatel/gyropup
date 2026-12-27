// Public simulator availability. Archived source/data remain available to research tools.
export const PUBLIC_DESIGNS = Object.freeze([
  Object.freeze({ group: 'Gyropup', name: 'Gyropup v2 (five-bar)', file: 'v2', available: true }),
  Object.freeze({ group: 'Turret', name: 'Turret on the Orin AGX box', file: 'turret-box', available: true }),
]);
export const LEGACY_UNAVAILABLE = 'This selection is unavailable. The serial leg is retired. Showing the current five-bar Gyropup.';
export function resolvePublicDesign(value) {
  return PUBLIC_DESIGNS.find(design => design.file === value && design.available)?.file ?? 'v2';
}
