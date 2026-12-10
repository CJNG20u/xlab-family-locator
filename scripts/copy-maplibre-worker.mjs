import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const source = resolve(root, 'node_modules/maplibre-gl/dist/maplibre-gl-worker.mjs');
const destination = resolve(root, 'frontend/public/maplibre-gl-worker.mjs');

if (!existsSync(source)) {
  console.error('MapLibre worker source not found. Run npm install first.');
  process.exit(1);
}

mkdirSync(dirname(destination), { recursive: true });
const worker = readFileSync(source, 'utf8').replace(/\n?\/\/# sourceMappingURL=.*$/u, '\n');
writeFileSync(destination, worker);
console.log('Copied MapLibre worker to frontend/public/maplibre-gl-worker.mjs');
