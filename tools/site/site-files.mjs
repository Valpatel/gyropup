/** Site downloads are a subset of the paths understood by historical CAD tools. */
import {publicationFiles} from './source-layout.mjs';

const retired = ['exports/links', 'exports/sim/default', 'designs/default.json'];

export function siteFiles(sources) {
  const files = publicationFiles(sources);
  for (const file of files.keys()) {
    if (retired.some(folder => file === folder || file.startsWith(folder+'/'))) files.delete(file);
  }
  // Preserve the original hardware README for the recorded snapshot. Expose
  // the current instructions only when their authored source is tracked.
  files.delete('exports/sim/README.md');
  for (const [from, to] of [['sim/design-selection.md', 'designs/README.md'],
                            ['sim/snapshots.md', 'exports/sim/README.md']]) {
    if (!files.has(from)) continue;
    if (files.has(to)) throw new Error(`Publication collision: ${to}`);
    files.set(to, files.get(from));
    files.delete(from);
  }
  return files;
}
