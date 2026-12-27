// Evaluate an explicitly supplied historical layout. This estimator uses
// serial geometry. The current five-bar is in hardware/cad/legs/fivebar.py.
import { readFileSync } from 'node:fs';
import { evaluate, indexCatalog } from '../../../software/site/designer/model.js';

const root = new URL('../../../', import.meta.url).pathname;
const read = (p) => JSON.parse(readFileSync(root + p, 'utf8'));
const designPath = process.argv[2];
if (!designPath) {
  console.error('Historical layout only. Pass a design JSON explicitly. For the current five-bar, see hardware/cad/README.md.');
  process.exit(2);
}
const design = JSON.parse(readFileSync(designPath.startsWith('/') ? designPath : root + designPath, 'utf8'));
const index = read('hardware/catalog/index.json');
const catalog = indexCatalog(index.files.map((f) => read(`hardware/catalog/${f}`)));
const result = evaluate(design, catalog, read('hardware/catalog/materials.json'));
process.stdout.write(JSON.stringify(result, null, 2) + '\n');
