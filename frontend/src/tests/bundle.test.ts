import { existsSync, readFileSync, statSync } from 'node:fs';
import { resolve } from 'node:path';

import { describe, expect, it } from 'vitest';

const repoRoot = resolve(import.meta.dirname, '../../..');
const bundlePath = resolve(
  repoRoot,
  'custom_components/xlab_family_locator/frontend/xlab-family-locator-panel.js'
);
const workerPath = resolve(
  repoRoot,
  'custom_components/xlab_family_locator/frontend/maplibre-gl-worker.mjs'
);

describe('production frontend artifact', () => {
  it('ships the panel and MapLibre worker locally', () => {
    expect(existsSync(bundlePath)).toBe(true);
    expect(existsSync(workerPath)).toBe(true);
    expect(statSync(bundlePath).size).toBeGreaterThan(100_000);
    expect(statSync(workerPath).size).toBeGreaterThan(100_000);
  });

  it('contains no development mock data or simulated production members', () => {
    const bundle = readFileSync(bundlePath, 'utf8');
    for (const forbidden of [
      'MockFamilyLocatorAdapter',
      'Demo Member',
      'Demo Dependent',
      'demo_member',
      'Demo Data',
      'demo_member_1',
    ]) {
      expect(bundle, `Prod bundle must not contain ${forbidden}`).not.toContain(forbidden);
    }
  });

  it('loads no external JavaScript CDN and keeps responsive safe-area CSS', () => {
    const bundle = readFileSync(bundlePath, 'utf8');
    for (const cdn of [
      'unpkg.com',
      'cdn.jsdelivr.net',
      'cdnjs.cloudflare.com',
      'esm.sh',
      'generativelanguage.googleapis.com',
    ]) {
      expect(bundle).not.toContain(cdn);
    }
    expect(bundle).toContain('tiles.openfreemap.org/styles/dark');
    expect(bundle).toContain('tiles.openfreemap.org/styles/liberty');
    expect(bundle).not.toContain('cartocdn.com');
    expect(bundle).not.toContain('CARTO Dark Matter');
    expect(bundle).toContain('safe-area-inset-bottom');
    expect(bundle).toContain('100dvh');
    expect(bundle).toContain('maplibregl-ctrl');
  });

  it('does not ship a fake E2EE claim', () => {
    const bundle = readFileSync(bundlePath, 'utf8');
    expect(bundle).not.toContain('E2EE');
    expect(bundle).not.toContain('End-to-end encrypted');
  });
});
