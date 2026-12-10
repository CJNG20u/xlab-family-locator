import type { StyleSpecification } from 'maplibre-gl';

import type { LocatorSettings } from '@/types/familyLocator';

export type GeoJsonPosition = [number, number];

export interface GeoJsonFeature {
  type: 'Feature';
  properties: Record<string, string | number | boolean>;
  geometry:
    | { type: 'Point'; coordinates: GeoJsonPosition }
    | { type: 'LineString'; coordinates: GeoJsonPosition[] }
    | { type: 'Polygon'; coordinates: GeoJsonPosition[][] };
}

export interface GeoJsonFeatureCollection {
  type: 'FeatureCollection';
  features: GeoJsonFeature[];
}

export const OPENFREEMAP_STYLE_URLS = {
  openfreemap_dark: 'https://tiles.openfreemap.org/styles/dark',
  openfreemap_light: 'https://tiles.openfreemap.org/styles/liberty',
} as const;

export const OPENFREEMAP_ATTRIBUTION =
  '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors · ' +
  '<a href="https://www.openmaptiles.org/">OpenMapTiles</a> · ' +
  '<a href="https://openfreemap.org/">OpenFreeMap</a>';

/**
 * Build the AMOLED MapLibre style.
 *
 * The prototype contained a hand-drawn fictional street grid. That data is
 * intentionally removed: a family safety product must never present invented
 * roads as real geography. The default AMOLED style is a true black canvas
 * with real markers, real HA zones and GPS accuracy overlays only.
 */
export function createLocatorMapStyle(
  settings: Pick<LocatorSettings, 'mapSource' | 'mapTileUrl' | 'mapAttribution'>
): StyleSpecification {
  const style: StyleSpecification = {
    version: 8,
    name: 'xLab AMOLED Locator',
    sources: {},
    layers: [
      {
        id: 'xlab-background',
        type: 'background',
        paint: {
          'background-color': '#020305',
        },
      },
    ],
  };

  if (settings.mapSource === 'local_tiles' && isTileTemplate(settings.mapTileUrl)) {
    style.sources['xlab-basemap'] = {
      type: 'raster',
      tiles: [settings.mapTileUrl],
      tileSize: 256,
      attribution: settings.mapAttribution || undefined,
      maxzoom: 22,
    };
    style.layers.push({
      id: 'xlab-basemap-raster',
      type: 'raster',
      source: 'xlab-basemap',
      paint: {
        'raster-opacity': 0.95,
        'raster-contrast': 0.1,
        'raster-resampling': 'linear',
        'raster-brightness-max': 0.9,
      },
    });
  }

  return style;
}

export function isTileTemplate(url: string): boolean {
  return Boolean(url) && ['{z}', '{x}', '{y}'].every((token) => url.includes(token));
}

export function mapSourceUsesNetwork(settings: Pick<LocatorSettings, 'mapSource'>): boolean {
  return settings.mapSource !== 'amoled';
}

export function isOpenFreeMapSource(source: LocatorSettings['mapSource']): boolean {
  return source === 'openfreemap_dark' || source === 'openfreemap_light';
}

export function createMapStyleInput(
  settings: Pick<LocatorSettings, 'mapSource' | 'mapStyleUrl' | 'mapTileUrl' | 'mapAttribution'>
): StyleSpecification | string {
  if (isOpenFreeMapSource(settings.mapSource)) {
    return (
      settings.mapStyleUrl ||
      OPENFREEMAP_STYLE_URLS[settings.mapSource as keyof typeof OPENFREEMAP_STYLE_URLS]
    );
  }
  return createLocatorMapStyle(settings);
}

export function buildGeofenceCirclePolygon(
  lng: number,
  lat: number,
  radiusMeters: number,
  steps = 64
): GeoJsonPosition[] {
  const coords: GeoJsonPosition[] = [];
  const earthRadius = 6_371_000;
  const latRad = (lat * Math.PI) / 180;
  const dLat = radiusMeters / earthRadius;
  const dLng = dLat / Math.cos(latRad);

  for (let i = 0; i <= steps; i += 1) {
    const theta = (i / steps) * 2 * Math.PI;
    const pointLat = lat + ((dLat * Math.sin(theta)) * 180) / Math.PI;
    const pointLng = lng + ((dLng * Math.cos(theta)) * 180) / Math.PI;
    coords.push([pointLng, pointLat]);
  }
  return coords;
}
