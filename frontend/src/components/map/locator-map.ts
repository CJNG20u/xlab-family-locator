import { LitElement, html, nothing } from 'lit';
import { customElement, property, state } from 'lit/decorators.js';
import {
  AttributionControl,
  LngLatBounds,
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  setWorkerUrl,
  type GeoJSONSource,
  type MapMouseEvent,
} from 'maplibre-gl';

import {
  buildGeofenceCirclePolygon,
  createMapStyleInput,
  isOpenFreeMapSource,
  type GeoJsonFeatureCollection,
} from '@/components/map/amoledMapStyle';
import {
  layoutLabels,
  type CollisionLayout,
  type CollisionRect,
  type LabelPlacement,
} from '@/utils/markerCollision';
import type {
  Coordinate,
  FamilyMember,
  LocatorSettings,
  SavedPlace,
  TripRecord,
} from '@/types/familyLocator';

const MAPLIBRE_WORKER_URL = import.meta.env.DEV
  ? new URL('/maplibre-gl-worker.mjs', window.location.origin).href
  : new URL(/* @vite-ignore */ './maplibre-gl-worker.mjs', import.meta.url).href;

setWorkerUrl(MAPLIBRE_WORKER_URL);

const DEFAULT_CENTER: [number, number] = [0, 0];

const CATEGORY_GLYPH: Record<SavedPlace['category'], string> = {
  home: '⌂',
  work: '◈',
  school: '△',
  custom: '◎',
};

function placeGlyph(place: SavedPlace): string {
  if (place.icon?.includes('home')) return '⌂';
  if (place.icon?.includes('briefcase') || place.icon?.includes('work')) return '◈';
  if (place.icon?.includes('school')) return '△';
  if (place.icon?.includes('account-group')) return '◉';
  return CATEGORY_GLYPH[place.category] ?? '◎';
}

function isSafeAvatar(url: string | null | undefined): url is string {
  return typeof url === 'string' && (url.startsWith('data:image/') || url.startsWith('/'));
}

function markerLabel(member: FamilyMember): string {
  const first = member.name.split(' ')[0] || member.name;
  if (member.signalQuality === 'stale') return `${first} · stale`;
  if (!member.sharingEnabled) return `${first} · paused`;
  if (member.movementState === 'driving' && member.speedMph !== null) {
    return `${first} · ${Math.round(member.speedMph)} mph`;
  }
  return first;
}

interface PlaceMarkerEntry {
  id: string;
  marker: Marker;
  lng: number;
  lat: number;
  container: HTMLElement;
  label: HTMLElement;
  connector: HTMLElement;
  size: number;
  selected: boolean;
  labelText: string;
}

interface MemberMarkerEntry {
  id: string;
  marker: Marker;
  lng: number;
  lat: number;
  container: HTMLElement;
  avatar: HTMLElement;
  label: HTMLElement;
  connector: HTMLElement;
  tether: HTMLElement;
  arrow: HTMLElement;
  size: number;
  priority: number;
  selected: boolean;
  followed: boolean;
  stale: boolean;
  ringColor: string;
  labelText: string;
  heading: number | null;
}

function placeLabelStyle(selected: boolean): string {
  return [
    'position:absolute',
    'display:flex',
    'align-items:center',
    'gap:5px',
    'padding:3px 7px',
    'border-radius:7px',
    'font-size:11px',
    'line-height:1.2',
    'font-weight:600',
    'white-space:nowrap',
    'overflow:hidden',
    'text-overflow:ellipsis',
    'max-width:160px',
    'pointer-events:auto',
    'visibility:hidden',
    'opacity:0',
    'transition:opacity 100ms ease',
    'z-index:2',
    selected
      ? 'background:rgba(6,182,212,0.25);border:1px solid rgba(34,211,238,0.75);color:#A5F3FC;'
      : 'background:rgba(11,14,18,0.92);border:1px solid rgba(255,255,255,0.16);color:#E2E8F0;',
    'box-shadow:0 3px 12px rgba(0,0,0,0.72)',
  ].join(';');
}

function ringColorFor(member: FamilyMember): string {
  if (!member.sharingEnabled) return '#64748B';
  if (member.signalQuality === 'stale' || member.signalQuality === 'unknown') return '#F59E0B';
  if (member.movementState === 'driving') return '#06B6D4';
  return '#10B981';
}

function memberAvatarStyle(member: FamilyMember, highlight: boolean): string {
  const ringColor = ringColorFor(member);
  const stale = member.signalQuality === 'stale' || member.signalQuality === 'unknown';
  return [
    'position:absolute',
    'inset:0',
    'border-radius:9999px',
    'padding:2px',
    `background:${ringColor}`,
    `opacity:${stale ? '0.78' : '1'}`,
    `box-shadow:${
      highlight
        ? `0 0 0 4px rgba(6,182,212,0.22), 0 0 22px ${ringColor}`
        : '0 0 14px rgba(0,0,0,0.85)'
    }`,
    'transition:transform 140ms ease, box-shadow 160ms ease',
    'z-index:3',
  ].join(';');
}

function memberLabelStyle(member: FamilyMember): string {
  const stale = member.signalQuality === 'stale' || member.signalQuality === 'unknown';
  return [
    'position:absolute',
    'padding:2px 7px',
    'border-radius:6px',
    'background:rgba(0,0,0,0.88)',
    `border:1px solid ${stale ? 'rgba(245,158,11,0.45)' : 'rgba(255,255,255,0.16)'}`,
    'color:#F8FAFC',
    'font-size:11px',
    'line-height:1.2',
    'font-weight:600',
    'white-space:nowrap',
    'max-width:140px',
    'overflow:hidden',
    'text-overflow:ellipsis',
    'pointer-events:auto',
    'visibility:hidden',
    'opacity:0',
    'transition:opacity 100ms ease',
    'z-index:4',
  ].join(';');
}

function measureLabel(element: HTMLElement): number {
  const width = element.offsetWidth;
  if (width > 0) return width;
  return Math.min(160, Math.max(44, element.textContent.length * 6.4 + 18));
}

function measureLabelHeight(element: HTMLElement): number {
  const height = element.offsetHeight;
  return height > 0 ? height : 20;
}

@customElement('xlab-locator-map')
export class XlabLocatorMap extends LitElement {
  @property({ attribute: false }) public members: FamilyMember[] = [];
  @property({ attribute: false }) public places: SavedPlace[] = [];
  @property({ attribute: false }) public trips: TripRecord[] = [];
  @property({ attribute: false }) public playbackPosition: Coordinate | null = null;
  @property({ attribute: false }) public estimatedRoute: Coordinate[] = [];
  @property({ attribute: false }) public settings!: LocatorSettings;
  @property({ attribute: false }) public selectedMemberId: string | null = null;
  @property({ attribute: false }) public selectedPlaceId: string | null = null;
  @property({ attribute: false }) public followMemberId: string | null = null;
  @property({ type: Boolean }) public showGeofences = true;
  @property({ type: Boolean }) public showAccuracy = true;
  @property({ type: Number }) public focusNonce = 0;
  @property({ attribute: false }) public onSelectMember?: (memberId: string) => void;
  @property({ attribute: false }) public onSelectPlace?: (placeId: string) => void;
  @property({ type: Boolean }) public pickLocationMode = false;
  @property({ attribute: false }) public onPickLocation?: (lng: number, lat: number) => void;
  @property({ attribute: false }) public onUseOfflineMap?: () => void;

  @state() private mapError: string | null = null;
  @state() private tileErrorCount = 0;

  private map: MapLibreMap | null = null;
  private mapContainer: HTMLDivElement | null = null;
  private resizeObserver: ResizeObserver | null = null;
  private markers: Marker[] = [];
  private placeMarkerEntries = new Map<string, PlaceMarkerEntry>();
  private memberMarkerEntries = new Map<string, MemberMarkerEntry>();
  private collisionFrame: number | null = null;
  private pickMarker: Marker | null = null;
  private playbackMarker: Marker | null = null;
  private styleLoaded = false;
  private didInitialFit = false;
  private sourceKey = '';
  private loadWatchdog: number | null = null;

  protected override createRenderRoot(): HTMLElement {
    return this;
  }

  override connectedCallback(): void {
    super.connectedCallback();
    this.style.display = 'block';
    this.style.height = '100%';
    this.style.width = '100%';
  }

  protected override firstUpdated(): void {
    this.initializeMap();
  }

  protected override updated(changed: Map<string, unknown>): void {
    const map = this.map;
    if (!map) return;

    if (changed.has('settings') && this.settings) {
      const nextKey = `${this.settings.mapSource}|${this.settings.mapStyleUrl}|${this.settings.mapTileUrl}|${this.settings.mapAttribution}`;
      if (this.sourceKey && nextKey !== this.sourceKey) {
        this.sourceKey = nextKey;
        this.styleLoaded = false;
        this.mapError = null;
        this.tileErrorCount = 0;
        this.startLoadWatchdog();
        map.setStyle(this.createStyle());
        map.once('style.load', () => {
          this.styleLoaded = true;
          this.mapError = null;
          this.clearLoadWatchdog();
          this.improveLabelContrast();
          this.syncOverlays();
        });
      }
    }

    if (changed.has('pickLocationMode') && !this.pickLocationMode) {
      this.pickMarker?.remove();
      this.pickMarker = null;
    }

    if (changed.has('focusNonce') && this.focusNonce > 0) {
      this.focusSelection();
    }

    if (changed.has('members') || changed.has('places')) {
      this.syncMarkers();
      this.syncOverlays();
      if (this.followMemberId) this.followSelectedMember();
      if (!this.didInitialFit && this.members.some((member) => member.location)) {
        this.didInitialFit = true;
        this.fitFamily();
      }
    }

    if (changed.has('selectedMemberId') || changed.has('followMemberId')) {
      this.syncMarkers();
    }

    if (changed.has('showGeofences') || changed.has('showAccuracy') || changed.has('trips')) {
      this.syncOverlays();
    }
    if (changed.has('playbackPosition')) {
      this.syncPlaybackMarker();
    }
    if (changed.has('estimatedRoute')) {
      this.syncOverlays();
    }

    if (changed.has('followMemberId') && this.followMemberId) {
      this.followSelectedMember(false);
    }
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this.destroyMap();
  }

  private createStyle() {
    return createMapStyleInput(
      this.settings ?? {
        mapSource: 'amoled',
        mapStyleUrl: '',
        mapTileUrl: '',
        mapAttribution: '',
      }
    );
  }

  private attribution(): string | undefined {
    // OpenFreeMap's TileJSON already reports OpenStreetMap, OpenMapTiles and
    // OpenFreeMap credits. Local raster attribution lives on the style source.
    // A custom attribution would render the same credits twice in one control.
    return undefined;
  }

  private improveLabelContrast(): void {
    if (!this.map || !this.settings || !isOpenFreeMapSource(this.settings.mapSource)) {
      return;
    }
    const light = this.settings.mapSource === 'openfreemap_light';
    const textColor = light ? '#111827' : '#F8FAFC';
    const haloColor = light ? '#F8FAFC' : '#000000';
    try {
      const style = this.map.getStyle();
      for (const layer of style.layers ?? []) {
        if (layer.type !== 'symbol') continue;
        try {
          this.map.setPaintProperty(layer.id, 'text-color', textColor);
          this.map.setPaintProperty(layer.id, 'text-halo-color', haloColor);
          this.map.setPaintProperty(layer.id, 'text-halo-width', 1.4);
          this.map.setPaintProperty(layer.id, 'text-halo-blur', 0.2);
        } catch {
          // Some symbol layers do not expose text paint properties.
        }
      }
    } catch {
      // The style may not be fully available yet.
    }
  }

  private startLoadWatchdog(): void {
    this.clearLoadWatchdog();
    const source = this.settings?.mapSource;
    if (!source || source === 'amoled') return;
    this.loadWatchdog = window.setTimeout(() => {
      if (this.map && !this.styleLoaded) {
        this.mapError =
          'The selected map provider could not load. Check your network connection or switch to Offline AMOLED.';
      }
    }, 12000);
  }

  private clearLoadWatchdog(): void {
    if (this.loadWatchdog !== null) {
      window.clearTimeout(this.loadWatchdog);
      this.loadWatchdog = null;
    }
  }

  public retryMap(): void {
    this.destroyMap();
    this.mapError = null;
    this.tileErrorCount = 0;
    this.styleLoaded = false;
    this.didInitialFit = false;
    this.initializeMap();
  }

  private initializeMap(): void {
    const container = this.querySelector<HTMLDivElement>('#xlab-map-canvas');
    if (!container || this.map) return;
    this.mapContainer = container;

    const locations = this.members
      .map((member) => member.location)
      .filter((location): location is NonNullable<FamilyMember['location']> => Boolean(location));
    const home = this.places.find((place) => place.category === 'home');
    const center: [number, number] = locations[0]
      ? [locations[0].lng, locations[0].lat]
      : home
        ? [home.lng, home.lat]
        : DEFAULT_CENTER;
    const zoom = locations.length > 0 ? 12.5 : home ? 11 : 1.3;
    this.sourceKey = `${this.settings?.mapSource ?? 'amoled'}|${this.settings?.mapStyleUrl ?? ''}|${this.settings?.mapTileUrl ?? ''}|${this.settings?.mapAttribution ?? ''}`;

    try {
      this.map = new MapLibreMap({
        container,
        style: this.createStyle(),
        center,
        zoom,
        maxZoom: 19,
        minZoom: 1,
        attributionControl: false,
        dragRotate: false,
        pitchWithRotate: false,
        touchPitch: false,
      });
    } catch {
      this.mapError =
        'MapLibre could not start. WebGL may be disabled in this WebView.';
      this.map = null;
      return;
    }

    this.map.addControl(
      new NavigationControl({ showCompass: false, visualizePitch: false }),
      'top-right'
    );
    this.map.addControl(
      new AttributionControl({
        compact: true,
        customAttribution: this.attribution(),
      }),
      'bottom-right'
    );
    this.startLoadWatchdog();

    this.map.on('load', () => {
      this.styleLoaded = true;
      this.tileErrorCount = 0;
      this.mapError = null;
      this.clearLoadWatchdog();
      this.improveLabelContrast();
      this.syncOverlays();
      this.syncMarkers();
      if (!this.didInitialFit && this.members.some((member) => member.location)) {
        this.didInitialFit = true;
        this.fitFamily();
      }
    });

    this.map.on('style.load', () => {
      this.styleLoaded = true;
      this.tileErrorCount = 0;
      this.mapError = null;
      this.clearLoadWatchdog();
      this.improveLabelContrast();
      this.syncOverlays();
    });

    this.map.on('click', (event: MapMouseEvent) => {
      if (!this.pickLocationMode || !this.onPickLocation) return;
      const map = this.map;
      if (!map) return;
      const { lng, lat } = event.lngLat;
      this.pickMarker?.remove();
      const pin = document.createElement('div');
      pin.style.cssText =
        'width:18px;height:18px;border-radius:9999px;background:#22D3EE;border:3px solid #020305;box-shadow:0 0 0 4px rgba(34,211,238,0.25);';
      this.pickMarker = new Marker({ element: pin, anchor: 'center' })
        .setLngLat([lng, lat])
        .addTo(map);
      this.onPickLocation(lng, lat);
    });

    const relayout = () => this.scheduleCollisionLayout();
    this.map.on('move', relayout);
    this.map.on('zoom', relayout);
    this.map.on('rotate', relayout);
    this.map.on('resize', relayout);
    this.map.on('idle', relayout);

    this.map.on('error', () => {
      if (this.settings?.mapSource && this.settings.mapSource !== 'amoled') {
        this.tileErrorCount += 1;
        if (this.tileErrorCount >= 3) {
          this.mapError =
            'Tiles from the selected map provider could not be loaded. Markers remain available offline.';
        }
      }
    });

    this.resizeObserver = new ResizeObserver(() => {
      this.map?.resize();
      this.scheduleCollisionLayout();
    });
    this.resizeObserver.observe(container);

    this.syncMarkers();
  }

  private destroyMap(): void {
    this.resizeObserver?.disconnect();
    this.resizeObserver = null;
    this.clearLoadWatchdog();
    this.clearMarkers();
    if (this.map) {
      this.map.remove();
      this.map = null;
    }
    this.mapContainer = null;
    this.styleLoaded = false;
  }

  private clearMarkers(): void {
    if (this.collisionFrame !== null) {
      window.cancelAnimationFrame(this.collisionFrame);
      this.collisionFrame = null;
    }
    for (const marker of this.markers) marker.remove();
    this.placeMarkerEntries.clear();
    this.memberMarkerEntries.clear();
    this.pickMarker?.remove();
    this.pickMarker = null;
    this.playbackMarker?.remove();
    this.playbackMarker = null;
    this.markers = [];
  }

  private syncMarkers(): void {
    const map = this.map;
    if (!map) return;

    const placeIds = new Set<string>();
    for (const place of this.places) {
      placeIds.add(place.id);
      const isSelected = place.id === this.selectedPlaceId;
      let entry = this.placeMarkerEntries.get(place.id);
      if (entry && entry.selected !== isSelected) {
        this.removeMarkerEntry(entry.marker);
        this.placeMarkerEntries.delete(place.id);
        entry = undefined;
      }
      if (!entry) {
        entry = this.createPlaceMarker(place);
        this.placeMarkerEntries.set(place.id, entry);
      }
      this.updatePlaceMarker(entry, place);
    }
    for (const [id, entry] of [...this.placeMarkerEntries]) {
      if (placeIds.has(id)) continue;
      this.removeMarkerEntry(entry.marker);
      this.placeMarkerEntries.delete(id);
    }

    const memberIds = new Set<string>();
    for (const member of this.members) {
      if (!member.sharingEnabled || !member.location) continue;
      memberIds.add(member.id);
      const selected = member.id === this.selectedMemberId;
      const followed = member.id === this.followMemberId;
      let entry = this.memberMarkerEntries.get(member.id);
      if (entry && (entry.selected !== selected || entry.followed !== followed)) {
        this.removeMarkerEntry(entry.marker);
        this.memberMarkerEntries.delete(member.id);
        entry = undefined;
      }
      if (!entry) {
        entry = this.createMemberMarker(member);
        this.memberMarkerEntries.set(member.id, entry);
      }
      this.updateMemberMarker(entry, member);
    }
    for (const [id, entry] of [...this.memberMarkerEntries]) {
      if (memberIds.has(id)) continue;
      this.removeMarkerEntry(entry.marker);
      this.memberMarkerEntries.delete(id);
    }

    this.scheduleCollisionLayout();
  }

  private removeMarkerEntry(marker: Marker): void {
    const index = this.markers.indexOf(marker);
    if (index >= 0) this.markers.splice(index, 1);
    marker.remove();
  }

  private createPlaceMarker(place: SavedPlace): PlaceMarkerEntry {
    const selected = place.id === this.selectedPlaceId;
    const container = document.createElement('button');
    container.type = 'button';
    container.className = 'xlab-place-marker';
    container.setAttribute('aria-label', `Focus ${place.name}`);
    container.style.cssText = [
      'position:relative',
      'width:14px',
      'height:14px',
      'padding:0',
      'border:0',
      'background:transparent',
      'cursor:pointer',
      'overflow:visible',
      'z-index:4',
    ].join(';');

    const connector = document.createElement('span');
    connector.className = 'xlab-connector';
    connector.style.cssText = [
      'position:absolute',
      'left:7px',
      'top:7px',
      'height:1px',
      'background:rgba(34,211,238,0.42)',
      'transform-origin:0 0',
      'pointer-events:none',
      'visibility:hidden',
      'z-index:0',
    ].join(';');

    const label = document.createElement('span');
    label.className = 'xlab-place-label';
    label.style.cssText = placeLabelStyle(selected);

    const dot = document.createElement('span');
    dot.textContent = placeGlyph(place);
    dot.style.cssText = [
      'position:absolute',
      'left:0',
      'top:0',
      'width:14px',
      'height:14px',
      'display:flex',
      'align-items:center',
      'justify-content:center',
      'border-radius:9999px',
      'background:rgba(11,14,18,0.95)',
      `border:1px solid ${selected ? 'rgba(34,211,238,0.85)' : 'rgba(255,255,255,0.28)'}`,
      `color:${selected ? '#67E8F9' : '#CBD5E1'}`,
      'font-size:8px',
      'line-height:1',
      'z-index:3',
    ].join(';');

    container.append(connector, label, dot);
    container.addEventListener('click', (event) => {
      event.stopPropagation();
      this.onSelectPlace?.(place.id);
    });
    const marker = new Marker({ element: container, anchor: 'center' })
      .setLngLat([place.lng, place.lat])
      .addTo(this.map!);
    this.markers.push(marker);
    return {
      id: place.id,
      marker,
      lng: place.lng,
      lat: place.lat,
      container,
      label,
      connector,
      size: 14,
      selected,
      labelText: '',
    };
  }

  private updatePlaceMarker(entry: PlaceMarkerEntry, place: SavedPlace): void {
    const labelText = `${placeGlyph(place)} ${place.name}`;
    entry.container.setAttribute('aria-label', `Focus ${place.name}`);
    if (entry.lng !== place.lng || entry.lat !== place.lat) {
      entry.lng = place.lng;
      entry.lat = place.lat;
      entry.marker.setLngLat([place.lng, place.lat]);
    }
    if (entry.labelText !== labelText) {
      entry.labelText = labelText;
      entry.label.textContent = labelText;
      entry.label.style.cssText = placeLabelStyle(entry.selected);
    }
  }

  private createMemberMarker(member: FamilyMember): MemberMarkerEntry {
    const location = member.location!;
    const selected = member.id === this.selectedMemberId;
    const followed = member.id === this.followMemberId;
    const size = selected || followed ? 48 : 42;

    const container = document.createElement('button');
    container.type = 'button';
    container.className = 'xlab-member-marker';
    container.setAttribute('aria-label', `Select ${member.name}`);
    container.style.cssText = [
      'position:relative',
      `width:${size}px`,
      `height:${size}px`,
      'padding:0',
      'border:0',
      'background:transparent',
      'cursor:pointer',
      'overflow:visible',
      `z-index:${selected || followed ? 12 : 10}`,
    ].join(';');
    container.addEventListener('click', (event) => {
      event.stopPropagation();
      this.onSelectMember?.(member.id);
    });

    const connector = document.createElement('span');
    connector.className = 'xlab-connector';
    connector.style.cssText = [
      'position:absolute',
      `left:${size / 2}px`,
      `top:${size / 2}px`,
      'height:1px',
      'background:rgba(34,211,238,0.5)',
      'transform-origin:0 0',
      'pointer-events:none',
      'visibility:hidden',
      'z-index:1',
    ].join(';');

    const tether = document.createElement('span');
    tether.className = 'xlab-cluster-tether';
    tether.style.cssText = [
      'position:absolute',
      `left:${size / 2}px`,
      `top:${size / 2}px`,
      'height:1px',
      'background:rgba(34,211,238,0.55)',
      'transform-origin:0 0',
      'pointer-events:none',
      'visibility:hidden',
      'z-index:0',
    ].join(';');

    const avatar = document.createElement('div');
    avatar.style.cssText = memberAvatarStyle(member, selected || followed);

    if (isSafeAvatar(member.avatarUrl)) {
      const image = document.createElement('img');
      image.src = member.avatarUrl;
      image.alt = member.name;
      image.referrerPolicy = 'no-referrer';
      image.style.cssText =
        'width:100%;height:100%;border-radius:9999px;object-fit:cover;border:2px solid #000;';
      avatar.appendChild(image);
    } else {
      const initials = document.createElement('div');
      initials.textContent = member.initials;
      initials.style.cssText =
        'width:100%;height:100%;border-radius:9999px;background:#12161c;color:#f8fafc;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;border:2px solid #000;';
      avatar.appendChild(initials);
    }

    const arrow = document.createElement('div');
    arrow.textContent = '▲';
    arrow.style.cssText = [
      'position:absolute',
      'right:-7px',
      'top:-7px',
      'width:18px',
      'height:18px',
      'display:flex',
      'align-items:center',
      'justify-content:center',
      'border-radius:9999px',
      'background:#06B6D4',
      'color:#020305',
      'font-size:10px',
      'line-height:1',
      `transform:rotate(${location.heading ?? 0}deg)`,
      'box-shadow:0 0 0 2px rgba(2,3,5,0.9)',
      'pointer-events:none',
      `visibility:${location.heading === null || location.heading === undefined ? 'hidden' : 'visible'}`,
    ].join(';');
    avatar.appendChild(arrow);

    const label = document.createElement('span');
    label.className = 'xlab-member-label';
    label.textContent = markerLabel(member);
    label.style.cssText = memberLabelStyle(member);

    container.append(connector, tether, avatar, label);
    const marker = new Marker({ element: container, anchor: 'center' })
      .setLngLat([location.lng, location.lat])
      .addTo(this.map!);
    this.markers.push(marker);
    return {
      id: member.id,
      marker,
      lng: location.lng,
      lat: location.lat,
      container,
      avatar,
      label,
      connector,
      tether,
      arrow,
      size,
      priority: selected || followed ? 120 : 100,
      selected,
      followed,
      stale: member.signalQuality === 'stale' || member.signalQuality === 'unknown',
      ringColor: ringColorFor(member),
      labelText: markerLabel(member),
      heading: location.heading ?? null,
    };
  }

  private updateMemberMarker(entry: MemberMarkerEntry, member: FamilyMember): void {
    const location = member.location!;
    entry.container.setAttribute('aria-label', `Select ${member.name}`);
    if (entry.lng !== location.lng || entry.lat !== location.lat) {
      entry.lng = location.lng;
      entry.lat = location.lat;
      entry.marker.setLngLat([location.lng, location.lat]);
    }
    const stale = member.signalQuality === 'stale' || member.signalQuality === 'unknown';
    if (entry.stale !== stale) {
      entry.stale = stale;
      entry.avatar.style.cssText = memberAvatarStyle(member, entry.selected || entry.followed);
      entry.label.style.cssText = memberLabelStyle(member);
      entry.ringColor = ringColorFor(member);
    } else {
      const ringColor = ringColorFor(member);
      if (entry.ringColor !== ringColor) {
        entry.ringColor = ringColor;
        entry.avatar.style.background = ringColor;
        entry.avatar.style.boxShadow =
          entry.selected || entry.followed
            ? `0 0 0 4px rgba(6,182,212,0.22), 0 0 22px ${ringColor}`
            : '0 0 14px rgba(0,0,0,0.85)';
      }
    }
    const labelText = markerLabel(member);
    if (entry.labelText !== labelText) {
      entry.labelText = labelText;
      entry.label.textContent = labelText;
    }
    const heading = location.heading ?? null;
    if (entry.heading !== heading) {
      entry.heading = heading;
      entry.arrow.style.transform = `rotate(${heading ?? 0}deg)`;
      entry.arrow.style.visibility = heading === null ? 'hidden' : 'visible';
    }
  }

  private scheduleCollisionLayout(): void {
    if (this.collisionFrame !== null) {
      window.cancelAnimationFrame(this.collisionFrame);
    }
    this.collisionFrame = window.requestAnimationFrame(() => {
      this.collisionFrame = null;
      this.layoutMarkerLabels();
    });
  }

  private layoutMarkerLabels(): void {
    const map = this.map;
    const container = this.mapContainer;
    if (!map || !container) return;
    const width = container.clientWidth;
    const height = container.clientHeight;
    if (width <= 0 || height <= 0) return;
    const mapRect = container.getBoundingClientRect();

    const placePoints = new Map<string, { x: number; y: number }>();
    for (const entry of this.placeMarkerEntries.values()) {
      const point = map.project([entry.lng, entry.lat]);
      placePoints.set(entry.id, { x: point.x, y: point.y });
    }

    const memberPoints = new Map<string, { x: number; y: number }>();
    for (const entry of this.memberMarkerEntries.values()) {
      const point = map.project([entry.lng, entry.lat]);
      memberPoints.set(entry.id, { x: point.x, y: point.y });
    }

    const memberOffsets = this.clusterMemberOffsets(memberPoints);
    const memberEntries = [...this.memberMarkerEntries.values()];

    for (const entry of memberEntries) {
      const offset = memberOffsets.get(entry.id) ?? { dx: 0, dy: 0 };
      entry.avatar.style.transform = `translate(${offset.dx}px, ${offset.dy}px)`;
      this.drawTether(
        entry.tether,
        entry.size / 2,
        entry.size / 2,
        offset.dx,
        offset.dy
      );
    }

    const obstacles: CollisionRect[] = [];
    for (const entry of memberEntries) {
      const base = memberPoints.get(entry.id);
      if (!base) continue;
      const offset = memberOffsets.get(entry.id) ?? { dx: 0, dy: 0 };
      obstacles.push({
        left: base.x + offset.dx - entry.size / 2,
        top: base.y + offset.dy - entry.size / 2,
        width: entry.size,
        height: entry.size,
      });
    }

    for (const control of container.querySelectorAll('.maplibregl-ctrl')) {
      const rect = control.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) continue;
      obstacles.push({
        left: rect.left - mapRect.left,
        top: rect.top - mapRect.top,
        width: rect.width,
        height: rect.height,
      });
    }

    for (const trip of this.trips) {
      const endpoints = [trip.routePoints[0], trip.routePoints[trip.routePoints.length - 1]];
      for (const coordinate of endpoints) {
        if (!coordinate) continue;
        const point = map.project(coordinate);
        obstacles.push({ left: point.x - 7, top: point.y - 7, width: 14, height: 14 });
      }
    }
    if (this.playbackPosition) {
      const point = map.project(this.playbackPosition);
      obstacles.push({ left: point.x - 9, top: point.y - 9, width: 18, height: 18 });
    }

    const labels = [
      ...memberEntries.flatMap((entry) => {
        const base = memberPoints.get(entry.id);
        if (!base) return [];
        const offset = memberOffsets.get(entry.id) ?? { dx: 0, dy: 0 };
        return [
          {
            id: `member:${entry.id}`,
            anchor: { x: base.x + offset.dx, y: base.y + offset.dy },
            width: measureLabel(entry.label),
            height: measureLabelHeight(entry.label),
            priority: entry.priority,
            gap: entry.size / 2 + 12,
            placements: [
              'bottom',
              'top',
              'right',
              'left',
              'bottom-right',
              'bottom-left',
              'top-right',
              'top-left',
            ] as LabelPlacement[],
            connector: true,
          },
        ];
      }),
      ...[...this.placeMarkerEntries.values()].flatMap((entry) => {
        const anchor = placePoints.get(entry.id);
        if (!anchor) return [];
        return [
          {
            id: `place:${entry.id}`,
            anchor,
            width: measureLabel(entry.label),
            height: measureLabelHeight(entry.label),
            priority: 60,
            gap: 34,
            connector: true,
          },
        ];
      }),
    ];

    const layouts = new Map(
      layoutLabels(labels, {
        viewportWidth: width,
        viewportHeight: height,
        padding: 10,
        obstacles,
        labelGap: 12,
      }).map((layout) => [layout.id, layout])
    );

    for (const entry of this.placeMarkerEntries.values()) {
      const anchor = placePoints.get(entry.id);
      if (!anchor) continue;
      const layout = layouts.get(`place:${entry.id}`);
      if (!layout) {
        entry.label.style.visibility = 'hidden';
        entry.connector.style.visibility = 'hidden';
        continue;
      }
      const originX = anchor.x - entry.size / 2;
      const originY = anchor.y - entry.size / 2;
      this.positionLabel(entry.label, layout, originX, originY);
      this.drawConnector(
        entry.connector,
        entry.size / 2,
        entry.size / 2,
        layout,
        originX,
        originY
      );
    }

    for (const entry of this.memberMarkerEntries.values()) {
      const base = memberPoints.get(entry.id);
      if (!base) continue;
      const offset = memberOffsets.get(entry.id) ?? { dx: 0, dy: 0 };
      const layout = layouts.get(`member:${entry.id}`);
      if (!layout) {
        entry.label.style.visibility = 'hidden';
        entry.connector.style.visibility = 'hidden';
        continue;
      }
      const originX = base.x - entry.size / 2;
      const originY = base.y - entry.size / 2;
      this.positionLabel(entry.label, layout, originX, originY);
      this.drawConnector(
        entry.connector,
        entry.size / 2 + offset.dx,
        entry.size / 2 + offset.dy,
        layout,
        originX,
        originY
      );
    }
  }

  private clusterMemberOffsets(
    points: Map<string, { x: number; y: number }>
  ): Map<string, { dx: number; dy: number }> {
    const entries = [...points.entries()];
    const groups: Array<Array<[string, { x: number; y: number }]>> = [];
    for (const entry of entries) {
      let group = groups.find((candidate) =>
        candidate.some(
          ([, point]) => Math.hypot(point.x - entry[1].x, point.y - entry[1].y) <= 42
        )
      );
      if (!group) {
        group = [];
        groups.push(group);
      }
      group.push(entry);
    }
    const offsets = new Map<string, { dx: number; dy: number }>();
    for (const group of groups) {
      if (group.length === 1) {
        offsets.set(group[0]?.[0] ?? '', { dx: 0, dy: 0 });
        continue;
      }
      const avatarRadius = Math.max(
        ...group.map(([id]) => (this.memberMarkerEntries.get(id)?.size ?? 44) / 2)
      );
      const radius = Math.min(
        42,
        avatarRadius + 7 + Math.max(0, group.length - 2) * 2
      );
      group.forEach(([id], index) => {
        const angle = -Math.PI / 2 + (index * Math.PI * 2) / group.length;
        offsets.set(id, {
          dx: Math.round(Math.cos(angle) * radius),
          dy: Math.round(Math.sin(angle) * radius),
        });
      });
    }
    return offsets;
  }

  private positionLabel(
    label: HTMLElement,
    layout: CollisionLayout,
    originX: number,
    originY: number
  ): void {
    label.style.left = `${layout.left - originX}px`;
    label.style.top = `${layout.top - originY}px`;
    label.style.visibility = 'visible';
    label.style.opacity = '1';
  }

  private drawConnector(
    element: HTMLElement,
    startX: number,
    startY: number,
    layout: CollisionLayout,
    originX: number,
    originY: number
  ): void {
    if (!layout.connector) {
      element.style.visibility = 'hidden';
      return;
    }
    const endX = layout.connector.end.x - originX;
    const endY = layout.connector.end.y - originY;
    this.drawLine(element, startX, startY, endX - startX, endY - startY);
  }

  private drawTether(
    element: HTMLElement,
    startX: number,
    startY: number,
    dx: number,
    dy: number
  ): void {
    if (Math.abs(dx) < 2 && Math.abs(dy) < 2) {
      element.style.visibility = 'hidden';
      return;
    }
    this.drawLine(element, startX, startY, dx, dy);
  }

  private drawLine(
    element: HTMLElement,
    startX: number,
    startY: number,
    dx: number,
    dy: number
  ): void {
    const length = Math.hypot(dx, dy);
    if (length < 2) {
      element.style.visibility = 'hidden';
      return;
    }
    element.style.width = `${length}px`;
    element.style.transform = `rotate(${Math.atan2(dy, dx)}rad)`;
    element.style.left = `${startX}px`;
    element.style.top = `${startY}px`;
    element.style.visibility = 'visible';
  }

  private accuracyGeoJson(): GeoJsonFeatureCollection {
    if (!this.showAccuracy) {
      return { type: 'FeatureCollection', features: [] };
    }
    return {
      type: 'FeatureCollection',
      features: this.members
        .filter(
          (member) =>
            member.sharingEnabled &&
            member.location &&
            member.location.accuracyMeters !== null
        )
        .map((member) => {
          const location = member.location!;
          const radius = Math.max(location.accuracyMeters!, 1);
          return {
            type: 'Feature' as const,
            properties: {
              memberId: member.id,
              stale: member.signalQuality === 'stale' ? 1 : 0,
            },
            geometry: {
              type: 'Polygon' as const,
              coordinates: [buildGeofenceCirclePolygon(location.lng, location.lat, radius)],
            },
          };
        }),
    };
  }

  private zonesGeoJson(): GeoJsonFeatureCollection {
    if (!this.showGeofences) {
      return { type: 'FeatureCollection', features: [] };
    }
    return {
      type: 'FeatureCollection',
      features: this.places.map((place) => ({
        type: 'Feature' as const,
        properties: {
          id: place.id,
          selected: place.id === this.selectedPlaceId ? 1 : 0,
          category: place.category,
        },
        geometry: {
          type: 'Polygon' as const,
          coordinates: [
            buildGeofenceCirclePolygon(place.lng, place.lat, place.radiusMeters),
          ],
        },
      })),
    };
  }

  private routeGeoJson(): GeoJsonFeatureCollection {
    const features = [];
    for (const trip of this.trips) {
      for (const segment of trip.segments) {
        if (segment.coordinates.length < 2) continue;
        features.push({
          type: 'Feature' as const,
          properties: { tripId: trip.id, active: trip.status === 'active' ? 1 : 0 },
          geometry: {
            type: 'LineString' as const,
            coordinates: segment.coordinates,
          },
        });
      }
    }
    return { type: 'FeatureCollection', features };
  }

  /**
   * Dashed bridges between recorded segments. They make a Recorder gap visible
   * and are never treated as recorded GPS or used for distance statistics.
   */
  private routeGapGeoJson(): GeoJsonFeatureCollection {
    const features = [];
    for (const trip of this.trips) {
      for (const connection of trip.gapConnections) {
        if (connection.length < 2) continue;
        features.push({
          type: 'Feature' as const,
          properties: { tripId: trip.id },
          geometry: {
            type: 'LineString' as const,
            coordinates: connection,
          },
        });
      }
    }
    return { type: 'FeatureCollection', features };
  }

  private routePointsGeoJson(): GeoJsonFeatureCollection {
    const features = [];
    for (const trip of this.trips) {
      for (const coordinate of trip.routePoints) {
        features.push({
          type: 'Feature' as const,
          properties: { tripId: trip.id },
          geometry: { type: 'Point' as const, coordinates: coordinate },
        });
      }
    }
    return { type: 'FeatureCollection', features };
  }

  private routeEndpointsGeoJson(): GeoJsonFeatureCollection {
    const features = [];
    for (const trip of this.trips) {
      const first = trip.routePoints[0];
      const last = trip.routePoints[trip.routePoints.length - 1];
      if (first) {
        features.push({
          type: 'Feature' as const,
          properties: { role: 'start' },
          geometry: { type: 'Point' as const, coordinates: first },
        });
      }
      if (last) {
        features.push({
          type: 'Feature' as const,
          properties: { role: 'end' },
          geometry: { type: 'Point' as const, coordinates: last },
        });
      }
    }
    return { type: 'FeatureCollection', features };
  }

  private upsertSource(map: MapLibreMap, id: string, data: GeoJsonFeatureCollection): void {
    const existing = map.getSource(id) as GeoJSONSource | undefined;
    if (existing) {
      existing.setData(data as unknown as Parameters<GeoJSONSource['setData']>[0]);
    } else {
      map.addSource(id, {
        type: 'geojson',
        data: data as unknown as Parameters<GeoJSONSource['setData']>[0],
      });
    }
  }

  private syncPlaybackMarker(): void {
    const map = this.map;
    if (!map) return;
    this.playbackMarker?.remove();
    this.playbackMarker = null;
    if (!this.playbackPosition) return;
    const dot = document.createElement('div');
    dot.style.cssText =
      'width:16px;height:16px;border-radius:9999px;background:#22D3EE;border:3px solid #020305;box-shadow:0 0 0 5px rgba(34,211,238,0.25),0 0 18px rgba(34,211,238,0.7);';
    this.playbackMarker = new Marker({ element: dot, anchor: 'center' })
      .setLngLat(this.playbackPosition)
      .addTo(map);
  }

  private syncOverlays(): void {
    const map = this.map;
    if (!map || !this.styleLoaded) return;

    this.upsertSource(map, 'xlab-accuracy', this.accuracyGeoJson());
    this.upsertSource(map, 'xlab-zones', this.zonesGeoJson());
    this.upsertSource(map, 'xlab-routes-recorded', this.routeGeoJson());
    this.upsertSource(map, 'xlab-routes-estimated', this.routeGapGeoJson());
    this.upsertSource(map, 'xlab-route-points', this.routePointsGeoJson());
    this.upsertSource(map, 'xlab-estimated-road-route', {
      type: 'FeatureCollection',
      features:
        this.estimatedRoute.length >= 2
          ? [
              {
                type: 'Feature' as const,
                properties: {},
                geometry: {
                  type: 'LineString' as const,
                  coordinates: this.estimatedRoute,
                },
              },
            ]
          : [],
    });
    this.upsertSource(map, 'xlab-route-endpoints', this.routeEndpointsGeoJson());

    if (!map.getLayer('xlab-accuracy-fill')) {
      map.addLayer({
        id: 'xlab-accuracy-fill',
        type: 'fill',
        source: 'xlab-accuracy',
        paint: {
          'fill-color': ['case', ['==', ['get', 'stale'], 1], '#F59E0B', '#06B6D4'],
          'fill-opacity': 0.1,
        },
      });
    }
    if (!map.getLayer('xlab-accuracy-stroke')) {
      map.addLayer({
        id: 'xlab-accuracy-stroke',
        type: 'line',
        source: 'xlab-accuracy',
        paint: {
          'line-color': ['case', ['==', ['get', 'stale'], 1], '#F59E0B', '#22D3EE'],
          'line-width': 1.2,
          'line-opacity': 0.65,
          'line-dasharray': [2, 2],
        },
      });
    }
    if (!map.getLayer('xlab-zones-fill')) {
      map.addLayer({
        id: 'xlab-zones-fill',
        type: 'fill',
        source: 'xlab-zones',
        paint: {
          'fill-color': ['case', ['==', ['get', 'selected'], 1], '#06B6D4', '#10B981'],
          'fill-opacity': ['case', ['==', ['get', 'selected'], 1], 0.16, 0.06],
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
          'line-color': ['case', ['==', ['get', 'active'], 1], '#06B6D4', '#10B981'],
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
          'line-color': ['case', ['==', ['get', 'active'], 1], '#22D3EE', '#10B981'],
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
    if (!map.getLayer('xlab-estimated-road-route-line')) {
      map.addLayer({
        id: 'xlab-estimated-road-route-line',
        type: 'line',
        source: 'xlab-estimated-road-route',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': '#A78BFA',
          'line-width': 4,
          'line-opacity': 0.9,
          'line-dasharray': [1.5, 1.5],
        },
      });
    }
    if (!map.getLayer('xlab-route-points-circle')) {
      map.addLayer({
        id: 'xlab-route-points-circle',
        type: 'circle',
        source: 'xlab-route-points',
        paint: {
          'circle-radius': 2.6,
          'circle-color': '#E2E8F0',
          'circle-opacity': 0.9,
          'circle-stroke-width': 1,
          'circle-stroke-color': '#020305',
        },
      });
    }
    if (!map.getLayer('xlab-route-endpoints-circle')) {
      map.addLayer({
        id: 'xlab-route-endpoints-circle',
        type: 'circle',
        source: 'xlab-route-endpoints',
        paint: {
          'circle-radius': 6,
          'circle-color': ['case', ['==', ['get', 'role'], 'start'], '#10B981', '#F43F5E'],
          'circle-stroke-width': 2,
          'circle-stroke-color': '#000000',
        },
      });
    }
    if (!map.getLayer('xlab-zones-stroke')) {
      map.addLayer({
        id: 'xlab-zones-stroke',
        type: 'line',
        source: 'xlab-zones',
        paint: {
          'line-color': ['case', ['==', ['get', 'selected'], 1], '#22D3EE', '#10B981'],
          'line-width': ['case', ['==', ['get', 'selected'], 1], 2, 1.2],
          'line-opacity': 0.7,
          'line-dasharray': [3, 2],
        },
      });
    }
  }

  private focusSelection(): void {
    const map = this.map;
    if (!map) return;

    if (this.selectedPlaceId) {
      const place = this.places.find((item) => item.id === this.selectedPlaceId);
      if (place) {
        map.flyTo({ center: [place.lng, place.lat], zoom: 15, duration: 650 });
        return;
      }
    }

    if (this.selectedMemberId) {
      const member = this.members.find((item) => item.id === this.selectedMemberId);
      if (member?.location) {
        map.flyTo({
          center: [member.location.lng, member.location.lat],
          zoom: 15,
          duration: 650,
        });
        return;
      }
    }

    if (this.trips.length > 0) {
      const bounds = new LngLatBounds();
      let hasRoute = false;
      for (const trip of this.trips) {
        for (const coordinate of trip.routePoints) {
          bounds.extend(coordinate as [number, number]);
          hasRoute = true;
        }
      }
      if (hasRoute) {
        map.fitBounds(bounds, {
          padding: { top: 72, bottom: 72, left: 48, right: 48 },
          maxZoom: 15,
          duration: 650,
        });
        return;
      }
    }

    this.fitFamily();
  }

  private followSelectedMember(animate = true): void {
    const map = this.map;
    if (!map || !this.followMemberId) return;
    const member = this.members.find((item) => item.id === this.followMemberId);
    if (!member?.location) return;
    map.easeTo({
      center: [member.location.lng, member.location.lat],
      zoom: Math.max(map.getZoom(), 14.2),
      duration: animate ? 750 : 0,
    });
  }

  public fitFamily(): void {
    const map = this.map;
    if (!map) return;

    const bounds = new LngLatBounds();
    let hasCoordinates = false;
    let coordinatesCount = 0;

    for (const member of this.members) {
      if (!member.sharingEnabled || !member.location) continue;
      bounds.extend([member.location.lng, member.location.lat]);
      hasCoordinates = true;
      coordinatesCount += 1;
    }

    if (!hasCoordinates) {
      const home = this.places.find((place) => place.category === 'home');
      if (home) {
        map.easeTo({ center: [home.lng, home.lat], zoom: 11, duration: 600 });
      } else {
        map.easeTo({ center: DEFAULT_CENTER, zoom: 1.3, duration: 600 });
      }
      return;
    }

    if (coordinatesCount === 1) {
      map.easeTo({ center: bounds.getCenter(), zoom: 14.5, duration: 650 });
      return;
    }

    map.fitBounds(bounds, {
      padding: { top: 72, bottom: 72, left: 48, right: 48 },
      maxZoom: coordinatesCount <= 2 ? 15.2 : 14.2,
      duration: 650,
    });
  }

  public focusMember(memberId: string): void {
    const member = this.members.find((item) => item.id === memberId);
    if (!member?.location || !this.map) return;
    this.map.flyTo({
      center: [member.location.lng, member.location.lat],
      zoom: 14,
      duration: 650,
    });
  }

  protected override render() {
    return html`
      <div class="relative h-full w-full overflow-hidden bg-black">
        <div id="xlab-map-canvas" class="h-full w-full"></div>
        ${this.mapError
          ? html`<div
              class="absolute inset-0 z-20 flex items-center justify-center bg-black/90 p-6 text-center"
            >
              <div class="max-w-md rounded-2xl border border-amber-500/40 bg-amber-950/80 p-5 text-sm text-amber-100">
                <div class="mb-3 font-semibold">Map could not load</div>
                <p class="text-xs leading-relaxed text-amber-100/85">${this.mapError}</p>
                <div class="mt-4 flex flex-wrap justify-center gap-2">
                  <button
                    type="button"
                    class="min-h-[36px] rounded-lg bg-amber-400 px-3 py-1.5 text-xs font-semibold text-black hover:bg-amber-300"
                    @click=${this.retryMap}
                  >Retry</button>
                  ${this.onUseOfflineMap
                    ? html`<button
                        type="button"
                        class="min-h-[36px] rounded-lg border border-white/20 px-3 py-1.5 text-xs font-medium text-zinc-100 hover:bg-white/10"
                        @click=${this.onUseOfflineMap}
                      >Use Offline AMOLED</button>`
                    : nothing}
                </div>
              </div>
            </div>`
          : nothing}
        <div
          aria-hidden="true"
          class="pointer-events-none absolute inset-x-0 top-0 h-12 bg-gradient-to-b from-black/45 to-transparent"
        ></div>
      </div>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    'xlab-locator-map': XlabLocatorMap;
  }
}
