import { describe, expect, it, vi } from 'vitest';

import { AdapterError, HomeAssistantWsAdapter } from '@/adapters/wsAdapter';
import type { FamilyLocatorSnapshot } from '@/types/familyLocator';

function snapshot(): FamilyLocatorSnapshot {
  return {
    origin: 'home_assistant',
    generatedAtIso: '2026-01-01T00:00:00Z',
    members: [],
    trips: [],
    alerts: [],
    places: [],
    safety: {
      sosEnabled: false,
      crashDetectionExperimental: false,
      crashDetectionSupported: false,
      crashCountdownSeconds: 0,
      emergencyContacts: [],
      incidents: [],
    },
    settings: {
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
    },
    capabilities: {
      liveLocations: true,
      battery: true,
      activity: true,
      speed: true,
      zonesReadOnly: true,
      memberManagement: true,
      sharingControls: true,
      tripHistory: false,
      savedPlaces: false,
      alerts: false,
      safety: false,
      crashDetection: false,
      routing: false,
      geocoding: false,
      notifications: false,
      history: false,
      nativeDeviceDiscovery: true,
      darkStreetMap: true,
      locationUpdateRequest: true,
    },
    viewer: { isAdmin: true, canConfigure: true, canView: true },
    integration: {
      domain: 'xlab_family_locator',
      version: '0.1.0',
      staleAfterMinutes: 15,
      recorderHistory: false,
    },
  };
}

function createHass() {
  const callWS = vi.fn(async (message: Record<string, unknown>) => {
    if (message.type === 'xlab_family_locator/get_snapshot') return snapshot();
    if (message.type === 'xlab_family_locator/members/request_location') {
      return { requested: true, memberId: 'member_1', retryAfterSeconds: 60 };
    }
    if (message.type === 'xlab_family_locator/discover_entities') {
      return {
        persons: [],
        deviceTrackers: [],
        batteries: [],
        charging: [],
        activity: [],
        speed: [],
        generatedAtIso: '2026-01-01T00:00:00Z',
      };
    }
    return { memberId: 'member_1' };
  });
  const subscribeMessage = vi.fn(async (_cb: unknown, _msg: unknown) => vi.fn());
  const listeners = new Map<string, () => void>();
  const connection = {
    callWS: undefined,
    subscribeMessage,
    addEventListener: vi.fn((event: string, listener: () => void) => {
      listeners.set(event, listener);
    }),
    removeEventListener: vi.fn((event: string) => {
      listeners.delete(event);
    }),
  };
  return { callWS, connection, listeners };
}

describe('HomeAssistantWsAdapter', () => {
  it('uses authenticated WS commands for all writes', async () => {
    const hass = createHass();
    const adapter = new HomeAssistantWsAdapter(hass as never);

    const result = await adapter.getSnapshot();
    expect(result.origin).toBe('home_assistant');
    expect(hass.callWS).toHaveBeenCalledWith({
      type: 'xlab_family_locator/get_snapshot',
    });

    await adapter.addFamilyMember({
      name: 'Test',
      role: 'member',
      platform: 'android',
      device_model: 'Phone',
      tracker_entity_id: 'device_tracker.phone',
      consent_given: true,
    });
    expect(hass.callWS).toHaveBeenLastCalledWith(
      expect.objectContaining({
        type: 'xlab_family_locator/members/add',
        consent_given: true,
      })
    );

    await adapter.updateMemberSharing('member_1', false);
    expect(hass.callWS).toHaveBeenLastCalledWith({
      type: 'xlab_family_locator/members/set_sharing',
      member_id: 'member_1',
      sharing_enabled: false,
    });

    await adapter.updateSettings({ unit_system: 'imperial', show_accuracy: false });
    expect(hass.callWS).toHaveBeenLastCalledWith({
      type: 'xlab_family_locator/settings/update',
      unit_system: 'imperial',
      show_accuracy: false,
    });

    await adapter.updateMapSource({
      map_source: 'openfreemap_dark',
      map_tile_url: '',
      map_attribution: '© OpenStreetMap contributors · OpenMapTiles · OpenFreeMap',
      external_tiles_consent: true,
    });
    expect(hass.callWS).toHaveBeenLastCalledWith({
      type: 'xlab_family_locator/map/set_source',
      map_source: 'openfreemap_dark',
      map_tile_url: '',
      map_attribution: '© OpenStreetMap contributors · OpenMapTiles · OpenFreeMap',
      external_tiles_consent: true,
    });

    const request = await adapter.requestLocationUpdate('member_1');
    expect(request.requested).toBe(true);
    expect(hass.callWS).toHaveBeenLastCalledWith({
      type: 'xlab_family_locator/members/request_location',
      member_id: 'member_1',
    });
  });

  it('subscribes on the connection and cleans up', async () => {
    const hass = createHass();
    const adapter = new HomeAssistantWsAdapter(hass as never);
    const listener = vi.fn();
    const unsubscribe = adapter.subscribe(listener);

    expect(hass.connection.subscribeMessage).toHaveBeenCalledWith(
      expect.any(Function),
      { type: 'xlab_family_locator/subscribe' }
    );
    unsubscribe();
  });

  it('normalizes Home Assistant errors without leaking secrets', async () => {
    const hass = createHass();
    hass.callWS.mockRejectedValueOnce({ code: 'unauthorized', message: 'Unauthorized' });
    const adapter = new HomeAssistantWsAdapter(hass as never);

    const promise = adapter.getSnapshot();
    await expect(promise).rejects.toBeInstanceOf(AdapterError);
    await expect(promise).rejects.toMatchObject({ code: 'unauthorized' });
  });
});
