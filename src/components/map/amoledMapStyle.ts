import type { StyleSpecification } from 'maplibre-gl';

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

// Pure self-contained AMOLED vector cartography around Oakridge / Cedar Valley (-122.68, 45.52)
// Ensures crisp rendering even offline or inside air-gapped Home Assistant networks.
const BASE_WATER_GEOJSON: GeoJsonFeatureCollection = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      properties: { name: 'Cedar River' },
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [-122.668, 45.555],
            [-122.662, 45.555],
            [-122.661, 45.534],
            [-122.663, 45.518],
            [-122.660, 45.495],
            [-122.666, 45.495],
            [-122.669, 45.518],
            [-122.667, 45.534],
            [-122.668, 45.555],
          ],
        ],
      },
    },
  ],
};

const BASE_PARKS_GEOJSON: GeoJsonFeatureCollection = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      properties: { name: 'Alder Ridge Reserve' },
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [-122.712, 45.544],
            [-122.697, 45.544],
            [-122.697, 45.533],
            [-122.712, 45.533],
            [-122.712, 45.544],
          ],
        ],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Cedar Crest Park' },
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [-122.691, 45.525],
            [-122.684, 45.525],
            [-122.684, 45.520],
            [-122.691, 45.520],
            [-122.691, 45.525],
          ],
        ],
      },
    },
    {
      type: 'Feature',
      properties: { name: 'Laurelwood Meadow' },
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [-122.648, 45.525],
            [-122.636, 45.525],
            [-122.636, 45.516],
            [-122.648, 45.516],
            [-122.648, 45.525],
          ],
        ],
      },
    },
  ],
};

function generateGridRoads(): GeoJsonFeatureCollection {
  const features: GeoJsonFeature[] = [];
  // Vertical avenues
  for (let i = 0; i <= 26; i++) {
    const lng = -122.72 + i * 0.0038;
    const isArterial = i % 4 === 0;
    features.push({
      type: 'Feature',
      properties: { kind: isArterial ? 'arterial' : 'local' },
      geometry: {
        type: 'LineString',
        coordinates: [
          [lng, 45.492],
          [lng, 45.556],
        ],
      },
    });
  }
  // Horizontal streets
  for (let j = 0; j <= 24; j++) {
    const lat = 45.494 + j * 0.0026;
    const isArterial = j % 4 === 0;
    features.push({
      type: 'Feature',
      properties: { kind: isArterial ? 'arterial' : 'local' },
      geometry: {
        type: 'LineString',
        coordinates: [
          [-122.722, lat],
          [-122.62, lat],
        ],
      },
    });
  }

  // Primary diagonal corridors (Burnside / Hawthorne / Alder Ridge)
  features.push(
    {
      type: 'Feature',
      properties: { kind: 'highway' },
      geometry: {
        type: 'LineString',
        coordinates: [
          [-122.718, 45.537],
          [-122.6962, 45.5348],
          [-122.6819, 45.5295],
          [-122.6685, 45.523],
          [-122.6438, 45.5116],
          [-122.624, 45.505],
        ],
      },
    },
    {
      type: 'Feature',
      properties: { kind: 'highway' },
      geometry: {
        type: 'LineString',
        coordinates: [
          [-122.6962, 45.5348],
          [-122.6819, 45.5231],
          [-122.6685, 45.5122],
          [-122.658, 45.498],
        ],
      },
    },
    {
      type: 'Feature',
      properties: { kind: 'arterial' },
      geometry: {
        type: 'LineString',
        coordinates: [
          [-122.705, 45.515],
          [-122.6819, 45.5231],
          [-122.664, 45.528],
          [-122.635, 45.529],
        ],
      },
    }
  );

  return { type: 'FeatureCollection', features };
}

const BASE_ROADS_GEOJSON = generateGridRoads();

export function createAmoledMapStyle(
  mode: 'amoled_vector' | 'carto_dark'
): StyleSpecification {
  const sources: StyleSpecification['sources'] = {
    'amoled-water': { type: 'geojson', data: BASE_WATER_GEOJSON },
    'amoled-parks': { type: 'geojson', data: BASE_PARKS_GEOJSON },
    'amoled-roads': { type: 'geojson', data: BASE_ROADS_GEOJSON },
  };

  const layers: StyleSpecification['layers'] = [
    {
      id: 'amoled-bg',
      type: 'background',
      paint: {
        'background-color': '#020305',
      },
    },
    {
      id: 'amoled-parks-fill',
      type: 'fill',
      source: 'amoled-parks',
      paint: {
        'fill-color': '#06150f',
        'fill-opacity': 0.9,
      },
    },
    {
      id: 'amoled-water-fill',
      type: 'fill',
      source: 'amoled-water',
      paint: {
        'fill-color': '#050e17',
      },
    },
    {
      id: 'amoled-roads-local',
      type: 'line',
      source: 'amoled-roads',
      filter: ['==', ['get', 'kind'], 'local'],
      paint: {
        'line-color': '#0f151d',
        'line-width': ['interpolate', ['linear'], ['zoom'], 10, 0.5, 15, 1.8],
      },
    },
    {
      id: 'amoled-roads-arterial',
      type: 'line',
      source: 'amoled-roads',
      filter: ['==', ['get', 'kind'], 'arterial'],
      paint: {
        'line-color': '#182230',
        'line-width': ['interpolate', ['linear'], ['zoom'], 10, 1.2, 15, 3.2],
      },
    },
    {
      id: 'amoled-roads-highway',
      type: 'line',
      source: 'amoled-roads',
      filter: ['==', ['get', 'kind'], 'highway'],
      paint: {
        'line-color': '#233246',
        'line-width': ['interpolate', ['linear'], ['zoom'], 10, 2, 15, 4.5],
      },
    },
  ];

  if (mode === 'carto_dark') {
    sources['carto-dark-tiles'] = {
      type: 'raster',
      tiles: [
        'https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png',
        'https://b.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png',
      ],
      tileSize: 256,
      attribution: '© OpenStreetMap contributors · CARTO',
    };
    layers.push({
      id: 'carto-dark-layer',
      type: 'raster',
      source: 'carto-dark-tiles',
      paint: {
        'raster-opacity': 0.85,
        'raster-contrast': 0.12,
        'raster-brightness-max': 0.85,
      },
    });
  }

  return {
    version: 8,
    name: 'xLab AMOLED Cartography',
    sources,
    layers,
  };
}

export function buildGeofenceCirclePolygon(
  lng: number,
  lat: number,
  radiusMeters: number,
  steps = 48
): GeoJsonPosition[] {
  const coords: GeoJsonPosition[] = [];
  const earthRadius = 6371000;
  const latRad = (lat * Math.PI) / 180;
  const dLat = radiusMeters / earthRadius;
  const dLng = dLat / Math.cos(latRad);

  for (let i = 0; i <= steps; i++) {
    const theta = (i / steps) * 2 * Math.PI;
    const pointLat = lat + ((dLat * Math.sin(theta)) * 180) / Math.PI;
    const pointLng = lng + ((dLng * Math.cos(theta)) * 180) / Math.PI;
    coords.push([pointLng, pointLat]);
  }
  return coords;
}
