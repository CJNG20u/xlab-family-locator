/**
 * Development-only demonstration adapter.
 *
 * This file is imported exclusively by the standalone Vite development entry
 * (frontend/src/dev/dev.ts). It is never referenced by the production panel
 * entry, so production builds cannot fall back to simulated data.
 */

import type {
  AddFamilyMemberInput,
  HaUser,
  MemberDiagnostics,
  TripHistoryQuery,
  TripHistoryResult,
  EntityDiscovery,
  EntityMappingUpdate,
  FamilyLocatorAdapter,
  FamilyLocatorSnapshot,
  LocationRequestResult,
  MapSourceUpdate,
  SettingsUpdate,
} from '@/types/familyLocator';

const now = () => new Date().toISOString();

function baseSnapshot(): FamilyLocatorSnapshot {
  return {
    origin: 'demo',
    generatedAtIso: now(),
    members: [
      {
        id: 'demo_member_1',
        name: 'Demo Member',
        initials: 'DM',
        accentColor: '#06B6D4',
        role: 'member',
        deviceModel: 'Demo Phone',
        platform: 'android',
        privacyMode: 'home_assistant_local',
        sharingEnabled: true,
        trackerEntityId: 'device_tracker.demo_phone',
        batteryEntityId: 'sensor.demo_phone_battery_level',
        chargingEntityId: 'binary_sensor.demo_phone_is_charging',
        activityEntityId: 'sensor.demo_phone_activity',
        speedEntityId: null,
        addressEntityId: 'sensor.demo_phone_geocoded_location',
        deviceId: 'demo_device_1',
        deviceState: 'not_home',
        entityStatus: 'available',
        location: {
          lat: 0.0004,
          lng: 0.0006,
          accuracyMeters: 18,
          heading: 90,
          altitudeMeters: 12,
        },
        movementState: 'driving',
        movementSource: 'activity_sensor',
        activityLabel: 'in_vehicle',
        signalQuality: 'live',
        locationLabel: 'Testville, Test State, Testland',
        addressLabel: 'Testville, Test State, Testland',
        addressStreet: '1 Demo Street',
        addressCity: 'Testville',
        addressRegion: 'Test State',
        addressCountry: 'Testland',
        addressPostalCode: '00000',
        addressPlaceName: 'Demo Place',
        addressUpdatedIso: now(),
        addressStale: false,
        currentStreet: '1 Demo Street',
        zoneId: null,
        zoneName: null,
        savedPlaceId: null,
        savedPlaceName: null,
        batteryPercent: 72,
        isCharging: false,
        speedMph: 31,
        speedSource: 'speed_sensor',
        distanceFromHomeMiles: 1.2,
        etaMinutes: null,
        etaDestination: null,
        lastUpdatedIso: now(),
        locationUpdatedIso: now(),
        staleAfterMinutes: 15,
        warnings: [],
        sensors: {
          tracker: { entityId: 'device_tracker.demo_phone', status: 'available', state: 'not_home', unit: null, lastUpdatedIso: now() },
          battery: { entityId: 'sensor.demo_phone_battery_level', status: 'available', state: '72', unit: '%', lastUpdatedIso: now() },
          charging: { entityId: 'binary_sensor.demo_phone_is_charging', status: 'available', state: 'off', unit: null, lastUpdatedIso: now() },
          activity: { entityId: 'sensor.demo_phone_activity', status: 'available', state: 'in_vehicle', unit: null, lastUpdatedIso: now() },
          speed: { entityId: null, status: 'not_mapped', state: null, unit: null, lastUpdatedIso: null },
          address: { entityId: 'sensor.demo_phone_geocoded_location', status: 'available', state: '1 Demo Street', unit: null, lastUpdatedIso: now() },
        },
        consentAt: now(),
      },
      {
        id: 'demo_member_2',
        name: 'Demo Dependent',
        initials: 'DD',
        accentColor: '#10B981',
        role: 'dependent',
        deviceModel: 'Demo iPhone',
        platform: 'ios',
        privacyMode: 'home_assistant_local',
        sharingEnabled: false,
        trackerEntityId: 'device_tracker.demo_iphone',
        batteryEntityId: 'sensor.demo_iphone_battery_level',
        chargingEntityId: null,
        activityEntityId: null,
        speedEntityId: null,
        addressEntityId: null,
        deviceId: 'demo_device_2',
        deviceState: 'home',
        entityStatus: 'available',
        location: null,
        movementState: 'unknown',
        movementSource: 'paused',
        activityLabel: null,
        signalQuality: 'paused',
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
        savedPlaceId: null,
        savedPlaceName: null,
        batteryPercent: 44,
        isCharging: null,
        speedMph: null,
        speedSource: null,
        distanceFromHomeMiles: null,
        etaMinutes: null,
        etaDestination: null,
        lastUpdatedIso: now(),
        locationUpdatedIso: null,
        staleAfterMinutes: 15,
        warnings: [],
        sensors: {
          tracker: { entityId: 'device_tracker.demo_iphone', status: 'available', state: 'home', unit: null, lastUpdatedIso: now() },
          battery: { entityId: 'sensor.demo_iphone_battery_level', status: 'available', state: '44', unit: '%', lastUpdatedIso: now() },
          charging: { entityId: null, status: 'not_mapped', state: null, unit: null, lastUpdatedIso: null },
          activity: { entityId: null, status: 'not_mapped', state: null, unit: null, lastUpdatedIso: null },
          speed: { entityId: null, status: 'not_mapped', state: null, unit: null, lastUpdatedIso: null },
          address: { entityId: 'sensor.demo_phone_geocoded_location', status: 'available', state: '1 Demo Street', unit: null, lastUpdatedIso: now() },
        },
        consentAt: now(),
      },
    ],
    trips: [
      {
        id: 'trip_demo_active',
        memberId: 'demo_member_1',
        status: 'active',
        startedAtIso: new Date(Date.now() - 18 * 60000).toISOString(),
        endedAtIso: null,
        startLabel: 'Demo Depot',
        endLabel: 'In progress',
        startPlaceId: null,
        endPlaceId: null,
        durationMinutes: 18,
        distanceMiles: 3.2,
        recordedDistanceMiles: 3.2,
        distanceAvailable: true,
        distanceEstimated: false,
        avgSpeedMph: 22,
        avgSpeedSource: 'recorded_distance',
        maxSpeedMph: 41,
        maxSpeedSource: 'native',
        movementType: 'driving',
        movementSource: 'activity_sensor',
        recordedPoints: 12,
        dataCompletenessPercent: 92,
        averageSampleIntervalSeconds: 90,
        samplingDensityPerMinute: 0.67,
        routeConfidence: 'high',
        routeConfidencePercent: 92,
        sparseGps: false,
        startAddress: '1 Demo Street',
        endAddress: null,
        lastUpdatedIso: now(),
        hasEstimatedSegments: false,
        hasGpsGaps: false,
        routePoints: [[0.0006,0.0004],[0.0011,0.0006],[0.0015,0.0009],[0.002,0.0012]],
        gapConnections: [],
        segments: [{ id: 'demo_seg_active', source: 'recorded_gps', coordinates: [[0.0006,0.0004],[0.0011,0.0006],[0.0015,0.0009],[0.002,0.0012]] }],
      },
      {
        id: 'trip_demo_completed',
        memberId: 'demo_member_1',
        status: 'completed',
        startedAtIso: new Date(Date.now() - 3 * 60 * 60000).toISOString(),
        endedAtIso: new Date(Date.now() - 2.75 * 60 * 60000).toISOString(),
        startLabel: 'Demo Office',
        endLabel: 'Demo Depot',
        startPlaceId: null,
        endPlaceId: null,
        durationMinutes: 15,
        distanceMiles: 2.4,
        recordedDistanceMiles: 0.8,
        distanceAvailable: true,
        distanceEstimated: true,
        avgSpeedMph: 9,
        avgSpeedSource: 'estimated_gap_distance',
        maxSpeedMph: 38,
        maxSpeedSource: 'native',
        movementType: 'driving',
        movementSource: 'speed_activity_conflict',
        recordedPoints: 4,
        dataCompletenessPercent: 100,
        averageSampleIntervalSeconds: 300,
        samplingDensityPerMinute: 0.27,
        routeConfidence: 'low',
        routeConfidencePercent: 55,
        sparseGps: true,
        startAddress: '1 Demo Street',
        endAddress: '2 Demo Street',
        lastUpdatedIso: new Date(Date.now() - 2.75 * 60 * 60000).toISOString(),
        hasEstimatedSegments: true,
        hasGpsGaps: true,
        routePoints: [[0.003,0.002],[0.004,0.0025],[0.006,0.0035],[0.008,0.004]],
        gapConnections: [
          [[0.004,0.0025],[0.006,0.0035]],
          [[0.006,0.0035],[0.008,0.004]],
        ],
        segments: [
          { id: 'demo_seg_completed_a', source: 'recorded_gps', coordinates: [[0.003,0.002],[0.004,0.0025]] },
          { id: 'demo_seg_completed_b', source: 'recorded_gps', coordinates: [[0.006,0.0035],[0.008,0.004]] },
        ],
      },
    ],
    alerts: [],
    places: [
      {
        id: 'zone.home',
        name: 'Demo Home',
        category: 'home',
        address: '',
        lat: 0,
        lng: 0,
        radiusMeters: 150,
        haZoneEntityId: 'zone.home',
        readOnly: true,
      },
    ],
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
      haConnectionStatus: 'demo_mode',
      respectHaTheme: false,
      staleAfterMinutes: 15,
      allowNonAdminViewers: false,
      tripRetentionDays: 90,
      tripAutoLocationRefresh: false,
      tripHistoryVisibility: 'admins',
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
    integration: { domain: 'xlab_family_locator', version: '0.2.4-dev', staleAfterMinutes: 15, recorderHistory: true },
  };
}

export class MockFamilyLocatorAdapter implements FamilyLocatorAdapter {
  readonly origin = 'demo' as const;
  private snapshot = baseSnapshot();
  private listeners = new Set<(snapshot: FamilyLocatorSnapshot) => void>();
  private timer: number | null = null;
  private step = 0;

  private emit(): void {
    this.snapshot.generatedAtIso = now();
    for (const listener of this.listeners) listener(structuredClone(this.snapshot));
  }

  private start(): void {
    if (this.timer !== null) return;
    this.timer = window.setInterval(() => {
      this.step += 1;
      const member = this.snapshot.members[0];
      if (member?.location && member.sharingEnabled) {
        member.location.lat = Number((member.location.lat + 0.00012).toFixed(6));
        member.location.lng = Number((member.location.lng + 0.00008).toFixed(6));
        member.lastUpdatedIso = now();
        member.locationUpdatedIso = now();
      }
      this.emit();
    }, 4000);
  }

  async getSnapshot(): Promise<FamilyLocatorSnapshot> {
    this.start();
    return structuredClone(this.snapshot);
  }

  subscribe(listener: (snapshot: FamilyLocatorSnapshot) => void): () => void {
    this.start();
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
      if (this.listeners.size === 0 && this.timer !== null) {
        window.clearInterval(this.timer);
        this.timer = null;
      }
    };
  }

  subscribeStatus(listener: (status: 'connected' | 'reconnecting' | 'offline') => void): () => void {
    listener('connected');
    return () => undefined;
  }

  async discoverEntities(): Promise<EntityDiscovery> {
    const entity = (entityId: string, name: string, domain: string, hasLocation = false) => ({
      entityId,
      name,
      domain,
      state: 'demo',
      status: 'available' as const,
      deviceClass: null,
      unit: null,
      icon: null,
      lastUpdatedIso: now(),
      deviceModel: 'Demo Phone',
      manufacturer: 'Demo',
      platform: 'mobile_app',
      deviceId: 'demo_device_1',
      mappedMemberId: null,
      mappedMemberName: null,
      hasLocation,
    });
    return {
      persons: [entity('person.demo_member', 'Demo Member', 'person', true)],
      deviceTrackers: [entity('device_tracker.demo_phone', 'Demo Phone', 'device_tracker', true)],
      batteries: [entity('sensor.demo_phone_battery_level', 'Demo Phone Battery', 'sensor')],
      charging: [entity('binary_sensor.demo_phone_is_charging', 'Demo Phone Is Charging', 'binary_sensor')],
      activity: [entity('sensor.demo_phone_activity', 'Demo Phone Activity', 'sensor')],
      speed: [],
      addresses: [entity('sensor.demo_phone_geocoded_location', 'Demo Phone Geocoded Location', 'sensor')],
      mobileApps: [
        {
          deviceId: 'demo_device_1',
          name: 'Demo Phone',
          manufacturer: 'Google',
          model: 'Demo Phone',
          platform: 'android',
          trackerEntityId: 'device_tracker.demo_phone',
          batteryEntityId: 'sensor.demo_phone_battery_level',
          chargingEntityId: 'binary_sensor.demo_phone_is_charging',
          activityEntityId: 'sensor.demo_phone_activity',
          speedEntityId: null,
          addressEntityId: 'sensor.demo_phone_geocoded_location',
          notifyEntityId: 'notify.demo_phone_notify',
          notifyService: 'mobile_app_demo_phone',
          sensorCount: 6,
          trackerStatus: 'available',
          trackerState: 'not_home',
          lastUpdatedIso: now(),
          mappedMemberId: 'demo_member_1',
          mappedMemberName: 'Demo Member',
          enrollable: true,
        },
        {
          deviceId: 'demo_device_3',
          name: 'Demo Tablet',
          manufacturer: 'Apple',
          model: 'Demo iPad',
          platform: 'ios',
          trackerEntityId: 'device_tracker.demo_tablet',
          batteryEntityId: 'sensor.demo_tablet_battery_level',
          chargingEntityId: 'sensor.demo_tablet_battery_state',
          activityEntityId: null,
          speedEntityId: null,
          addressEntityId: 'sensor.demo_tablet_geocoded_location',
          notifyEntityId: 'notify.demo_tablet_notify',
          notifyService: 'mobile_app_demo_tablet',
          sensorCount: 4,
          trackerStatus: 'available',
          trackerState: 'home',
          lastUpdatedIso: now(),
          mappedMemberId: null,
          mappedMemberName: null,
          enrollable: true,
        },
      ],
      generatedAtIso: now(),
    };
  }

  async addFamilyMember(input: AddFamilyMemberInput): Promise<{ memberId: string }> {
    const id = `demo_${Date.now()}`;
    this.snapshot.members.push({
      ...this.snapshot.members[0]!,
      id,
      name: input.name,
      initials: input.name.slice(0, 2).toUpperCase(),
      trackerEntityId: input.tracker_entity_id,
      batteryEntityId: input.battery_entity_id ?? null,
      chargingEntityId: input.charging_entity_id ?? null,
      activityEntityId: input.activity_entity_id ?? null,
      speedEntityId: input.speed_entity_id ?? null,
      addressEntityId: input.address_entity_id ?? null,
      deviceId: input.device_id ?? null,
      role: input.role,
      platform: input.platform,
      deviceModel: input.device_model,
      location: { lat: 0.001, lng: 0.001, accuracyMeters: 20 },
      lastUpdatedIso: now(),
      consentAt: now(),
    });
    this.emit();
    return { memberId: id };
  }

  async updateMemberEntityMapping(memberId: string, mapping: EntityMappingUpdate): Promise<void> {
    const member = this.snapshot.members.find((item) => item.id === memberId);
    if (!member) throw new Error('Member not found');
    member.trackerEntityId = mapping.tracker_entity_id;
    member.batteryEntityId = mapping.battery_entity_id ?? null;
    member.chargingEntityId = mapping.charging_entity_id ?? null;
    member.activityEntityId = mapping.activity_entity_id ?? null;
    member.speedEntityId = mapping.speed_entity_id ?? null;
    member.addressEntityId = mapping.address_entity_id ?? null;
    if (mapping.device_id !== undefined) member.deviceId = mapping.device_id;
    if (mapping.name) member.name = mapping.name;
    if (mapping.device_model !== undefined) member.deviceModel = mapping.device_model;
    this.emit();
  }

  async updateMemberSharing(memberId: string, sharingEnabled: boolean): Promise<void> {
    const member = this.snapshot.members.find((item) => item.id === memberId);
    if (!member) throw new Error('Member not found');
    member.sharingEnabled = sharingEnabled;
    member.signalQuality = sharingEnabled ? 'live' : 'paused';
    if (!sharingEnabled) member.location = null;
    this.emit();
  }

  async removeFamilyMember(memberId: string): Promise<void> {
    this.snapshot.members = this.snapshot.members.filter((item) => item.id !== memberId);
    this.emit();
  }

  async updateSettings(patch: SettingsUpdate): Promise<void> {
    if (patch.unit_system) {
      this.snapshot.settings.unitSystemSource = patch.unit_system;
      this.snapshot.settings.unitSystem = patch.unit_system === 'imperial' ? 'imperial' : 'metric';
    }
    if (patch.show_place_geofences !== undefined) {
      this.snapshot.settings.showPlaceGeofences = patch.show_place_geofences;
    }
    if (patch.show_accuracy !== undefined) {
      this.snapshot.settings.showAccuracy = patch.show_accuracy;
    }
    this.emit();
  }

  async updateMapSource(patch: MapSourceUpdate): Promise<void> {
    this.snapshot.settings.mapSource = patch.map_source === 'amoled' || patch.external_tiles_consent ? patch.map_source : 'amoled';
    this.snapshot.settings.mapSourceConfigured = patch.map_source;
    this.snapshot.settings.mapTileUrl = patch.map_tile_url;
    this.snapshot.settings.mapAttribution = patch.map_attribution;
    this.snapshot.settings.externalTilesConsent = patch.external_tiles_consent;
    this.snapshot.settings.mapStyleUrl =
      this.snapshot.settings.mapSource === 'openfreemap_dark'
        ? 'https://tiles.openfreemap.org/styles/dark'
        : this.snapshot.settings.mapSource === 'openfreemap_light'
          ? 'https://tiles.openfreemap.org/styles/liberty'
          : '';
    this.emit();
  }

  async requestLocationUpdate(memberId: string): Promise<LocationRequestResult> {
    return { requested: true, memberId, retryAfterSeconds: 60 };
  }

  async queryTrips(_query: TripHistoryQuery): Promise<TripHistoryResult> {
    const trips = this.snapshot.trips;
    return {
      trips,
      total: trips.length,
      totalDistanceMiles: trips.reduce((total, trip) => total + (trip.distanceMiles ?? 0), 0),
      totalDistanceAvailable: trips.some((trip) => trip.distanceAvailable),
      totalDurationMinutes: trips.reduce((total, trip) => total + trip.durationMinutes, 0),
      offset: 0,
      limit: 50,
      recorderAvailable: true,
      message: null,
      truncated: false,
      addressAvailable: true,
      source: 'recorder',
    };
  }

  async purgeMemberTrips(memberId: string): Promise<{ removed: number }> {
    const before = this.snapshot.trips.length;
    this.snapshot.trips = this.snapshot.trips.filter((trip) => trip.memberId !== memberId);
    this.emit();
    return { removed: before - this.snapshot.trips.length };
  }

  async listUsers(): Promise<HaUser[]> {
    return [{ id: 'demo_user', name: 'Demo User', isAdmin: true, isActive: true }];
  }

  async getMemberDiagnostics(memberId: string): Promise<MemberDiagnostics> {
    return {
      memberId,
      recorderAvailable: true,
      lastGpsUpdateIso: now(),
      accuracyMeters: 18,
      gpsUpdatesLastHour: 14,
      rawGpsUpdatesLastHour: 16,
      averageIntervalSeconds: 240,
      nativeSpeedAvailable: true,
      activityAvailable: true,
      geocodedLocationAvailable: true,
      acceptedSamples: 14,
      rejectedSamples: 2,
      rejectionReasons: { low_accuracy: 1, impossible_speed: 1 },
      message: null,
    };
  }

  async updateMemberHistory(
    memberId: string,
    patch: { history_shared?: boolean; history_user_id?: string | null }
  ): Promise<void> {
    const member = this.snapshot.members.find((item) => item.id === memberId);
    if (!member) throw new Error('Member not found');
    if (patch.history_shared !== undefined) member.historyShared = patch.history_shared;
    if (patch.history_user_id !== undefined) member.historyUserId = patch.history_user_id;
    this.emit();
  }
}
