import { afterEach, describe, expect, it, vi } from 'vitest';

import type { FamilyMember, LocatorSettings } from '@/types/familyLocator';

const mocks = vi.hoisted(() => ({
  maps: [] as any[],
  markers: [] as any[],
  controls: [] as any[],
  workerUrl: vi.fn(),
}));

vi.mock('maplibre-gl', () => {
  class FakeMap {
    options: Record<string, unknown>;
    removed = false;
    markers: FakeMarker[] = [];

    constructor(options: Record<string, unknown>) {
      this.options = options;
      mocks.maps.push(this);
    }

    listeners: Record<string, ((...args: unknown[]) => void) | undefined> = {};
    addControl(control: unknown): void {
      mocks.controls.push(control);
    }
    on(event: string, callback: (...args: unknown[]) => void): void {
      this.listeners[event] = callback;
    }
    once(): void {}
    emit(event: string): void {
      this.listeners[event]?.();
    }
    resize(): void {}
    remove(): void {
      this.removed = true;
    }
    getSource(): undefined {
      return undefined;
    }
    addSource(): void {}
    addLayer(): void {}
    getLayer(): undefined {
      return undefined;
    }
    flyTo(): void {}
    easeTo(): void {}
    fitBounds(): void {}
    getZoom(): number {
      return 12;
    }
    getStyle(): { layers: unknown[] } {
      return { layers: [] };
    }
    setPaintProperty(): void {}
  }

  class FakeMarker {
    element: HTMLElement;
    removed = false;

    constructor(options: { element: HTMLElement }) {
      this.element = options.element;
      mocks.markers.push(this);
    }

    setLngLat(): this {
      return this;
    }

    addTo(map: FakeMap): this {
      map.markers.push(this);
      return this;
    }

    remove(): void {
      this.removed = true;
    }
  }

  class FakeBounds {
    extend(): void {}
    getCenter(): [number, number] {
      return [0, 0];
    }
  }

  return {
    Map: FakeMap,
    Marker: FakeMarker,
    LngLatBounds: FakeBounds,
    NavigationControl: class {},
    AttributionControl: class {
      options?: unknown;
      constructor(options?: unknown) {
        this.options = options;
      }
    },
    setWorkerUrl: mocks.workerUrl,
  };
});

import '@/components/map/locator-map';
import type { XlabLocatorMap } from '@/components/map/locator-map';

const settings: LocatorSettings = {
  unitSystem: 'metric',
  unitSystemSource: 'home_assistant',
  mapSource: 'amoled',
  mapSourceConfigured: 'amoled',
  externalTilesConsent: false,
  mapStyleUrl: '',
  mapTileUrl: '',
  mapAttribution: '',
  showTrafficVectors: false,
  showPlaceGeofences: true,
  showAccuracy: true,
  historyRetentionDays: 0,
  notifications: {
    pushEnabled: false,
    criticalSosBypassMute: false,
    quietHoursEnabled: false,
    quietHoursStart: '00:00',
    quietHoursEnd: '00:00',
  },
  haConnectionStatus: 'connected',
  respectHaTheme: false,
  staleAfterMinutes: 15,
  allowNonAdminViewers: false,
  tripRetentionDays: 90,
  tripHistoryVisibility: 'admins',
};

const member: FamilyMember = {
  id: 'member_1',
  name: 'Test Person',
  initials: 'TP',
  accentColor: '#06B6D4',
  role: 'member',
  deviceModel: 'Phone',
  platform: 'android',
  privacyMode: 'home_assistant_local',
  sharingEnabled: true,
  trackerEntityId: 'device_tracker.phone',
  batteryEntityId: null,
  chargingEntityId: null,
  activityEntityId: null,
  speedEntityId: null,
  addressEntityId: null,
  deviceId: 'device_1',
  deviceState: 'not_home',
  entityStatus: 'available',
  location: { lat: 45.5, lng: -122.6, accuracyMeters: 10 },
  movementState: 'stationary',
  movementSource: 'activity_sensor',
  activityLabel: 'still',
  signalQuality: 'live',
  locationLabel: null,
  addressLabel: null,
  addressStreet: null,
  addressCity: null,
  addressRegion: null,
  addressCountry: null,
  addressPostalCode: null,
  addressPlaceName: null,
  addressUpdatedIso: null,
  addressStale: false,
  currentStreet: null,
  zoneId: null,
  zoneName: null,
  batteryPercent: 50,
  isCharging: false,
  speedMph: 0,
  speedSource: null,
  distanceFromHomeMiles: 1,
  etaMinutes: null,
  etaDestination: null,
  lastUpdatedIso: '2026-01-01T00:00:00Z',
  locationUpdatedIso: '2026-01-01T00:00:00Z',
  staleAfterMinutes: 15,
  warnings: [],
  sensors: {
    tracker: { entityId: 'device_tracker.phone', status: 'available', state: 'not_home', unit: null, lastUpdatedIso: null },
    battery: { entityId: null, status: 'not_mapped', state: null, unit: null, lastUpdatedIso: null },
    charging: { entityId: null, status: 'not_mapped', state: null, unit: null, lastUpdatedIso: null },
    activity: { entityId: null, status: 'not_mapped', state: null, unit: null, lastUpdatedIso: null },
    speed: { entityId: null, status: 'not_mapped', state: null, unit: null, lastUpdatedIso: null },
    address: { entityId: null, status: 'not_mapped', state: null, unit: null, lastUpdatedIso: null },
  },
  consentAt: '2026-01-01T00:00:00Z',
};

describe('xlab-locator-map lifecycle', () => {
  afterEach(() => {
    document.body.innerHTML = '';
    mocks.maps.length = 0;
    mocks.markers.length = 0;
    mocks.controls.length = 0;
  });

  it('creates and destroys MapLibre and all markers', async () => {
    const element = document.createElement('xlab-locator-map') as XlabLocatorMap;
    element.settings = settings;
    element.members = [member];
    element.places = [
      {
        id: 'zone.home',
        name: 'Home',
        category: 'home',
        address: '',
        lat: 45.5,
        lng: -122.6,
        radiusMeters: 100,
      },
    ];
    document.body.append(element);
    await element.updateComplete;

    expect(mocks.maps).toHaveLength(1);
    expect(mocks.markers.length).toBeGreaterThanOrEqual(2);

    const map = mocks.maps[0];
    element.remove();

    expect(map.removed).toBe(true);
    expect(mocks.markers.every((marker) => marker.removed)).toBe(true);
  });

  it('shows a retry/offline error and switches back to AMOLED', async () => {
    const onUseOfflineMap = vi.fn();
    const element = document.createElement('xlab-locator-map') as XlabLocatorMap;
    element.settings = {
      ...settings,
      mapSource: 'openfreemap_dark',
      mapStyleUrl: 'https://tiles.openfreemap.org/styles/dark',
    };
    element.members = [member];
    element.onUseOfflineMap = onUseOfflineMap;
    document.body.append(element);
    await element.updateComplete;

    const map = mocks.maps[mocks.maps.length - 1];
    map.emit('error');
    map.emit('error');
    map.emit('error');
    await element.updateComplete;

    expect(element.shadowRoot ?? element.textContent).toBeTruthy();
    expect(element.textContent).toContain('Map could not load');
    expect(element.textContent).toContain('Retry');
    const offline = [...element.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Use Offline AMOLED')
    );
    expect(offline).toBeTruthy();
    offline!.click();
    expect(onUseOfflineMap).toHaveBeenCalledOnce();
    element.remove();
  });

  it('does not create a marker for a paused member', async () => {
    mocks.markers.length = 0;
    const element = document.createElement('xlab-locator-map') as XlabLocatorMap;
    element.settings = settings;
    element.members = [{ ...member, sharingEnabled: false, location: null, signalQuality: 'paused' }];
    element.places = [];
    document.body.append(element);
    await element.updateComplete;
    expect(mocks.markers).toHaveLength(0);
    element.remove();
  });
});

  it('renders one compact attribution control without duplicate credits', async () => {
    const element = document.createElement('xlab-locator-map') as XlabLocatorMap;
    element.settings = {
      ...settings,
      mapSource: 'openfreemap_dark',
      mapStyleUrl: 'https://tiles.openfreemap.org/styles/dark',
      externalTilesConsent: true,
    };
    element.members = [member];
    element.places = [];
    document.body.append(element);
    await element.updateComplete;

    const attributions = mocks.controls.filter(
      (control) => 'options' in control && control.options
    );
    expect(attributions).toHaveLength(1);
    expect(attributions[0].options).toMatchObject({
      compact: true,
      customAttribution: undefined,
    });
    element.remove();
  });
