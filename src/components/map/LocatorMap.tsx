import React, { useEffect, useMemo, useRef } from 'react';
import {
  LngLatBounds,
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  setWorkerUrl,
  type GeoJSONSource,
  type MapMouseEvent,
} from 'maplibre-gl';
import maplibreWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';

setWorkerUrl(maplibreWorkerUrl);
import type {
  FamilyMember,
  SavedPlace,
  TripRecord,
} from '@/src/types/familyLocator';
import {
  buildGeofenceCirclePolygon,
  createAmoledMapStyle,
  type GeoJsonFeature,
  type GeoJsonFeatureCollection,
} from '@/src/components/map/amoledMapStyle';
import { getMinutesSince } from '@/src/utils/formatters';

interface LocatorMapProps {
  members: FamilyMember[];
  places: SavedPlace[];
  trips?: TripRecord[];
  selectedMemberId?: string | null;
  selectedPlaceId?: string | null;
  followMemberId?: string | null;
  showGeofences?: boolean;
  mapStyle?: 'amoled_vector' | 'carto_dark';
  focusNonce?: number;
  onSelectMember?: (memberId: string) => void;
  onSelectPlace?: (placeId: string) => void;
  onMapClickCoordinate?: (coord: { lat: number; lng: number }) => void;
  className?: string;
}

const DEFAULT_CENTER: [number, number] = [-122.677, 45.522];

function buildGeofencesGeoJson(
  places: SavedPlace[],
  selectedPlaceId?: string | null
): GeoJsonFeatureCollection {
  return {
    type: 'FeatureCollection',
    features: places.map((place) => ({
      type: 'Feature',
      properties: {
        id: place.id,
        selected: place.id === selectedPlaceId ? 1 : 0,
        category: place.category,
      },
      geometry: {
        type: 'Polygon',
        coordinates: [
          buildGeofenceCirclePolygon(place.lng, place.lat, place.radiusMeters),
        ],
      },
    })),
  };
}

function buildRoutesGeoJson(
  trips: TripRecord[],
  sourceKind: 'recorded_gps' | 'estimated_gap'
): GeoJsonFeatureCollection {
  const features: GeoJsonFeature[] = [];
  for (const trip of trips) {
    for (const seg of trip.segments) {
      if (seg.source !== sourceKind || seg.coordinates.length < 2) continue;
      features.push({
        type: 'Feature',
        properties: {
          tripId: trip.id,
          active: trip.status === 'active' ? 1 : 0,
        },
        geometry: {
          type: 'LineString',
          coordinates: seg.coordinates,
        },
      });
    }
  }
  return { type: 'FeatureCollection', features };
}

function buildEndpointsGeoJson(trips: TripRecord[]): GeoJsonFeatureCollection {
  const features: GeoJsonFeature[] = [];
  for (const trip of trips) {
    const first = trip.segments[0]?.coordinates[0];
    const lastSeg = trip.segments[trip.segments.length - 1];
    const last = lastSeg?.coordinates[lastSeg.coordinates.length - 1];
    if (first) {
      features.push({
        type: 'Feature',
        properties: { role: 'start' },
        geometry: { type: 'Point', coordinates: first },
      });
    }
    if (last && trip.status === 'completed') {
      features.push({
        type: 'Feature',
        properties: { role: 'end' },
        geometry: { type: 'Point', coordinates: last },
      });
    }
  }
  return { type: 'FeatureCollection', features };
}

export const LocatorMap: React.FC<LocatorMapProps> = ({
  members,
  places,
  trips = [],
  selectedMemberId,
  selectedPlaceId,
  followMemberId,
  showGeofences = true,
  mapStyle = 'amoled_vector',
  focusNonce = 0,
  onSelectMember,
  onSelectPlace,
  onMapClickCoordinate,
  className = '',
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const memberMarkersRef = useRef<Map<string, Marker>>(new Map());
  const placeMarkersRef = useRef<Map<string, Marker>>(new Map());
  const styleLoadedRef = useRef(false);

  const geofenceGeoJson = useMemo(
    () => buildGeofencesGeoJson(showGeofences ? places : [], selectedPlaceId),
    [places, selectedPlaceId, showGeofences]
  );

  const recordedRoutesGeoJson = useMemo(
    () => buildRoutesGeoJson(trips, 'recorded_gps'),
    [trips]
  );

  const estimatedRoutesGeoJson = useMemo(
    () => buildRoutesGeoJson(trips, 'estimated_gap'),
    [trips]
  );

  const endpointsGeoJson = useMemo(() => buildEndpointsGeoJson(trips), [trips]);

  // Keep latest callbacks in refs to avoid recreating MapLibre listeners
  const callbacksRef = useRef({
    onSelectMember,
    onSelectPlace,
    onMapClickCoordinate,
  });
  callbacksRef.current = { onSelectMember, onSelectPlace, onMapClickCoordinate };

  // Latest overlay geojson refs for initial style load
  const latestGeoJsonRef = useRef({
    geofenceGeoJson,
    recordedRoutesGeoJson,
    estimatedRoutesGeoJson,
    endpointsGeoJson,
  });
  latestGeoJsonRef.current = {
    geofenceGeoJson,
    recordedRoutesGeoJson,
    estimatedRoutesGeoJson,
    endpointsGeoJson,
  };

  const syncOverlaySources = (map: MapLibreMap) => {
    const data = latestGeoJsonRef.current;

    const upsertGeoJsonSource = (id: string, geojson: GeoJsonFeatureCollection) => {
      const existing = map.getSource(id) as GeoJSONSource | undefined;
      if (existing) {
        existing.setData(geojson as unknown as Parameters<GeoJSONSource['setData']>[0]);
      } else {
        map.addSource(id, {
          type: 'geojson',
          data: geojson as unknown as Parameters<GeoJSONSource['setData']>[0],
        });
      }
    };

    upsertGeoJsonSource('xlab-geofences', data.geofenceGeoJson);
    upsertGeoJsonSource('xlab-routes-recorded', data.recordedRoutesGeoJson);
    upsertGeoJsonSource('xlab-routes-estimated', data.estimatedRoutesGeoJson);
    upsertGeoJsonSource('xlab-route-endpoints', data.endpointsGeoJson);

    if (!map.getLayer('xlab-geofences-fill')) {
      map.addLayer({
        id: 'xlab-geofences-fill',
        type: 'fill',
        source: 'xlab-geofences',
        paint: {
          'fill-color': [
            'case',
            ['==', ['get', 'selected'], 1],
            '#06B6D4',
            '#10B981',
          ],
          'fill-opacity': ['case', ['==', ['get', 'selected'], 1], 0.16, 0.07],
        },
      });
    }

    if (!map.getLayer('xlab-geofences-stroke')) {
      map.addLayer({
        id: 'xlab-geofences-stroke',
        type: 'line',
        source: 'xlab-geofences',
        paint: {
          'line-color': [
            'case',
            ['==', ['get', 'selected'], 1],
            '#22D3EE',
            '#10B981',
          ],
          'line-width': ['case', ['==', ['get', 'selected'], 1], 2, 1.2],
          'line-opacity': 0.75,
          'line-dasharray': [3, 2],
        },
      });
    }

    if (!map.getLayer('xlab-routes-recorded-halo')) {
      map.addLayer({
        id: 'xlab-routes-recorded-halo',
        type: 'line',
        source: 'xlab-routes-recorded',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': [
            'case',
            ['==', ['get', 'active'], 1],
            '#06B6D4',
            '#10B981',
          ],
          'line-width': 9,
          'line-opacity': 0.22,
          'line-blur': 4,
        },
      });
    }

    if (!map.getLayer('xlab-routes-recorded-line')) {
      map.addLayer({
        id: 'xlab-routes-recorded-line',
        type: 'line',
        source: 'xlab-routes-recorded',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': [
            'case',
            ['==', ['get', 'active'], 1],
            '#22D3EE',
            '#10B981',
          ],
          'line-width': 3.5,
          'line-opacity': 0.95,
        },
      });
    }

    if (!map.getLayer('xlab-routes-estimated-line')) {
      map.addLayer({
        id: 'xlab-routes-estimated-line',
        type: 'line',
        source: 'xlab-routes-estimated',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': '#F59E0B',
          'line-width': 3,
          'line-opacity': 0.85,
          'line-dasharray': [2, 2.5],
        },
      });
    }

    if (!map.getLayer('xlab-route-endpoints-circle')) {
      map.addLayer({
        id: 'xlab-route-endpoints-circle',
        type: 'circle',
        source: 'xlab-route-endpoints',
        paint: {
          'circle-radius': 5.5,
          'circle-color': [
            'case',
            ['==', ['get', 'role'], 'start'],
            '#10B981',
            '#F43F5E',
          ],
          'circle-stroke-width': 2,
          'circle-stroke-color': '#000000',
        },
      });
    }
  };

  // Initialize MapLibre GL JS once
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const map = new MapLibreMap({
      container,
      style: createAmoledMapStyle(mapStyle),
      center: DEFAULT_CENTER,
      zoom: 12.6,
      attributionControl: { compact: true },
    });

    map.addControl(
      new NavigationControl({ showCompass: true, visualizePitch: false }),
      'top-right'
    );

    // Suppress non-fatal tile fetch warnings in offline/sandbox environments
    map.on('error', () => {
      // Vector fallback layers remain visible underneath
    });

    map.on('load', () => {
      styleLoadedRef.current = true;
      syncOverlaySources(map);
    });

    map.on('click', (ev: MapMouseEvent) => {
      callbacksRef.current.onMapClickCoordinate?.({
        lat: Number(ev.lngLat.lat.toFixed(5)),
        lng: Number(ev.lngLat.lng.toFixed(5)),
      });
    });

    mapRef.current = map;

    const resizeObserver = new ResizeObserver(() => {
      if (mapRef.current === map) {
        map.resize();
      }
    });
    resizeObserver.observe(container);

    return () => {
      resizeObserver.disconnect();
      memberMarkersRef.current.forEach((m) => m.remove());
      memberMarkersRef.current.clear();
      placeMarkersRef.current.forEach((m) => m.remove());
      placeMarkersRef.current.clear();
      styleLoadedRef.current = false;
      mapRef.current = null;
      map.remove();
    };
  }, []);

  // Update base style when user toggles mapStyle in Settings
  const prevStyleRef = useRef(mapStyle);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || prevStyleRef.current === mapStyle) return;
    prevStyleRef.current = mapStyle;
    styleLoadedRef.current = false;
    map.setStyle(createAmoledMapStyle(mapStyle));
    map.once('style.load', () => {
      styleLoadedRef.current = true;
      syncOverlaySources(map);
    });
  }, [mapStyle]);

  // Sync GeoJSON data sources smoothly
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleLoadedRef.current) return;
    syncOverlaySources(map);
  }, [geofenceGeoJson, recordedRoutesGeoJson, estimatedRoutesGeoJson, endpointsGeoJson]);

  // Sync Place Markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const currentIds = new Set(places.map((p) => p.id));
    for (const [id, marker] of placeMarkersRef.current.entries()) {
      if (!currentIds.has(id)) {
        marker.remove();
        placeMarkersRef.current.delete(id);
      }
    }

    for (const place of places) {
      const isSelected = place.id === selectedPlaceId;
      let marker = placeMarkersRef.current.get(place.id);
      if (!marker) {
        const el = document.createElement('button');
        el.type = 'button';
        el.setAttribute('aria-label', `Focus ${place.name}`);
        el.className =
          'group flex items-center gap-1.5 rounded-lg px-2 py-1 text-[11px] font-medium transition-transform duration-150 focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400';
        el.addEventListener('click', (e) => {
          e.stopPropagation();
          callbacksRef.current.onSelectPlace?.(place.id);
        });
        marker = new Marker({ element: el, anchor: 'center' })
          .setLngLat([place.lng, place.lat])
          .addTo(map);
        placeMarkersRef.current.set(place.id, marker);
      } else {
        marker.setLngLat([place.lng, place.lat]);
      }

      const el = marker.getElement();
      el.style.backgroundColor = isSelected
        ? 'rgba(6, 182, 212, 0.22)'
        : 'rgba(11, 14, 18, 0.88)';
      el.style.border = isSelected
        ? '1px solid rgba(34, 211, 238, 0.7)'
        : '1px solid rgba(255, 255, 255, 0.14)';
      el.style.color = isSelected ? '#67E8F9' : '#CBD5E1';
      el.style.boxShadow = '0 4px 14px rgba(0,0,0,0.6)';

      const glyph =
        place.category === 'home'
          ? '⌂'
          : place.category === 'work'
            ? '◈'
            : place.category === 'school'
              ? '△'
              : '◎';
      el.textContent = `${glyph} ${place.name}`;
    }
  }, [places, selectedPlaceId]);

  // Sync Family Member Markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const currentIds = new Set(members.map((m) => m.id));
    for (const [id, marker] of memberMarkersRef.current.entries()) {
      if (!currentIds.has(id)) {
        marker.remove();
        memberMarkersRef.current.delete(id);
      }
    }

    for (const member of members) {
      const isSelected = member.id === selectedMemberId;
      const isFollowed = member.id === followMemberId;
      const staleMinutes = getMinutesSince(member.lastUpdatedIso);
      const isStale = !member.sharingEnabled || member.signalQuality === 'stale' || staleMinutes > 20;

      let marker = memberMarkersRef.current.get(member.id);
      if (!marker) {
        const wrapper = document.createElement('button');
        wrapper.type = 'button';
        wrapper.setAttribute('aria-label', `Select ${member.name}`);
        wrapper.className =
          'relative flex flex-col items-center cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 rounded-full';
        wrapper.addEventListener('click', (e) => {
          e.stopPropagation();
          callbacksRef.current.onSelectMember?.(member.id);
        });
        marker = new Marker({ element: wrapper, anchor: 'center' })
          .setLngLat([member.location.lng, member.location.lat])
          .addTo(map);
        memberMarkersRef.current.set(member.id, marker);
      } else {
        marker.setLngLat([member.location.lng, member.location.lat]);
      }

      const el = marker.getElement();
      el.innerHTML = '';

      const ringColor = !member.sharingEnabled
        ? '#64748B'
        : member.movementState === 'driving'
          ? '#06B6D4'
          : member.signalQuality === 'low_battery' || isStale
            ? '#F59E0B'
            : '#10B981';

      const outer = document.createElement('div');
      outer.style.position = 'relative';
      outer.style.width = isSelected || isFollowed ? '48px' : '42px';
      outer.style.height = isSelected || isFollowed ? '48px' : '42px';
      outer.style.borderRadius = '9999px';
      outer.style.padding = '2px';
      outer.style.background = ringColor;
      outer.style.opacity = isStale ? '0.72' : '1';
      outer.style.boxShadow =
        isSelected || isFollowed
          ? `0 0 0 4px rgba(6,182,212,0.22), 0 0 22px ${ringColor}`
          : `0 0 14px rgba(0,0,0,0.85)`;
      outer.style.transition = 'transform 160ms ease, box-shadow 160ms ease';

      if (member.avatarUrl) {
        const img = document.createElement('img');
        img.src = member.avatarUrl;
        img.alt = member.name;
        img.referrerPolicy = 'no-referrer';
        img.style.width = '100%';
        img.style.height = '100%';
        img.style.borderRadius = '9999px';
        img.style.objectFit = 'cover';
        img.style.border = '2px solid #000000';
        outer.appendChild(img);
      } else {
        const initialsBox = document.createElement('div');
        initialsBox.textContent = member.initials;
        initialsBox.style.width = '100%';
        initialsBox.style.height = '100%';
        initialsBox.style.borderRadius = '9999px';
        initialsBox.style.background = '#12161c';
        initialsBox.style.color = '#f8fafc';
        initialsBox.style.display = 'flex';
        initialsBox.style.alignItems = 'center';
        initialsBox.style.justifyContent = 'center';
        initialsBox.style.fontSize = '12px';
        initialsBox.style.fontWeight = '700';
        initialsBox.style.border = '2px solid #000000';
        outer.appendChild(initialsBox);
      }

      const label = document.createElement('div');
      label.textContent =
        member.movementState === 'driving' && member.speedMph
          ? `${member.name.split(' ')[0]} · ${member.speedMph} mph`
          : member.name.split(' ')[0];
      label.style.marginTop = '4px';
      label.style.padding = '2px 7px';
      label.style.borderRadius = '6px';
      label.style.background = 'rgba(0, 0, 0, 0.84)';
      label.style.border = '1px solid rgba(255, 255, 255, 0.14)';
      label.style.color = '#F8FAFC';
      label.style.fontSize = '11px';
      label.style.fontWeight = '600';
      label.style.whiteSpace = 'nowrap';

      el.appendChild(outer);
      el.appendChild(label);
    }
  }, [members, selectedMemberId, followMemberId]);

  // Follow-person camera tracking (Live Driving mode)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !followMemberId) return;
    const target = members.find((m) => m.id === followMemberId);
    if (!target) return;
    map.easeTo({
      center: [target.location.lng, target.location.lat],
      zoom: 14.3,
      duration: 750,
    });
  }, [followMemberId, members]);

  // Explicit camera focus when user taps a member, place, or trip
  useEffect(() => {
    const map = mapRef.current;
    if (!map || focusNonce === 0) return;

    if (selectedPlaceId) {
      const place = places.find((p) => p.id === selectedPlaceId);
      if (place) {
        map.flyTo({ center: [place.lng, place.lat], zoom: 14.6, duration: 650 });
        return;
      }
    }

    if (selectedMemberId) {
      const member = members.find((m) => m.id === selectedMemberId);
      if (member) {
        map.flyTo({
          center: [member.location.lng, member.location.lat],
          zoom: 14.0,
          duration: 650,
        });
        return;
      }
    }

    if (trips.length > 0) {
      const bounds = new LngLatBounds();
      let hasCoords = false;
      for (const t of trips) {
        for (const s of t.segments) {
          for (const c of s.coordinates) {
            bounds.extend(c);
            hasCoords = true;
          }
        }
      }
      if (hasCoords) {
        map.fitBounds(bounds, { padding: 56, maxZoom: 14.2, duration: 650 });
        return;
      }
    }

    // Center across all family members
    if (members.length > 0) {
      const bounds = new LngLatBounds();
      members.forEach((m) => bounds.extend([m.location.lng, m.location.lat]));
      map.fitBounds(bounds, { padding: 64, maxZoom: 13.8, duration: 650 });
    }
  }, [focusNonce]);

  return (
    <div className={`relative w-full h-full bg-black overflow-hidden ${className}`}>
      <div ref={containerRef} className="w-full h-full" />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-12 bg-gradient-to-b from-black/45 to-transparent"
      />
    </div>
  );
};
