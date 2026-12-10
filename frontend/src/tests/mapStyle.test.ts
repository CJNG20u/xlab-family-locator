import { describe, expect, it } from 'vitest';

import {
  createLocatorMapStyle,
  isTileTemplate,
  mapSourceUsesNetwork,
} from '@/components/map/amoledMapStyle';

describe('map styles', () => {
  it('keeps AMOLED offline with no invented geography', () => {
    const style = createLocatorMapStyle({
      mapSource: 'amoled',
      mapTileUrl: '',
      mapAttribution: '',
    });
    expect(style.sources).toEqual({});
    expect(style.layers).toHaveLength(1);
    expect(style.layers[0]?.id).toBe('xlab-background');
    expect(mapSourceUsesNetwork({ mapSource: 'amoled' })).toBe(false);
  });

  it('adds real CARTO Dark Matter raster tiles with attribution', () => {
    const style = createLocatorMapStyle({
      mapSource: 'carto_dark',
      mapTileUrl: '',
      mapAttribution: '© OpenStreetMap contributors · CARTO',
    });
    const source = style.sources['xlab-basemap'];
    expect(source).toMatchObject({ type: 'raster' });
    expect((source as { attribution: string }).attribution).toContain('OpenStreetMap');
    expect(style.layers.some((layer) => layer.id === 'xlab-basemap-raster')).toBe(true);
    expect(mapSourceUsesNetwork({ mapSource: 'carto_dark' })).toBe(true);
  });

  it('accepts self-hosted XYZ templates and rejects malformed ones', () => {
    expect(isTileTemplate('https://maps.local/{z}/{x}/{y}.png')).toBe(true);
    expect(isTileTemplate('https://maps.local/tiles')).toBe(false);
    const style = createLocatorMapStyle({
      mapSource: 'local_tiles',
      mapTileUrl: 'https://maps.local/{z}/{x}/{y}.png',
      mapAttribution: 'Self-hosted',
    });
    expect(style.sources['xlab-basemap']).toMatchObject({
      type: 'raster',
      tiles: ['https://maps.local/{z}/{x}/{y}.png'],
    });
  });
});
