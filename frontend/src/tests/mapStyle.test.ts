import { describe, expect, it } from 'vitest';

import {
  createLocatorMapStyle,
  createMapStyleInput,
  isTileTemplate,
  mapSourceUsesNetwork,
  OPENFREEMAP_ATTRIBUTION,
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

  it('uses OpenFreeMap vector styles with proper attribution', () => {
    const dark = createMapStyleInput({
      mapSource: 'openfreemap_dark',
      mapStyleUrl: 'https://tiles.openfreemap.org/styles/dark',
      mapTileUrl: '',
      mapAttribution: OPENFREEMAP_ATTRIBUTION,
    });
    const light = createMapStyleInput({
      mapSource: 'openfreemap_light',
      mapStyleUrl: 'https://tiles.openfreemap.org/styles/liberty',
      mapTileUrl: '',
      mapAttribution: OPENFREEMAP_ATTRIBUTION,
    });
    expect(dark).toBe('https://tiles.openfreemap.org/styles/dark');
    expect(light).toBe('https://tiles.openfreemap.org/styles/liberty');
    expect(OPENFREEMAP_ATTRIBUTION).toContain('OpenStreetMap');
    expect(OPENFREEMAP_ATTRIBUTION).toContain('OpenMapTiles');
    expect(mapSourceUsesNetwork({ mapSource: 'openfreemap_dark' })).toBe(true);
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
