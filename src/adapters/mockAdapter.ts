import type {
  EmergencyIncident,
  FamilyLocatorAdapter,
  FamilyLocatorSnapshot,
  FamilyMember,
  LocatorSettings,
  SafetyConfig,
  SavedPlace,
  SmartAlert,
  TripRecord,
} from '@/src/types/familyLocator';

// Original demonstration town centered around Cedar Valley / Oakridge (-122.6819, 45.5231)
const HOME_CENTER = { lat: 45.5231, lng: -122.6819 };

const INITIAL_PLACES: SavedPlace[] = [
  {
    id: 'place_home',
    name: 'Oakridge Home',
    category: 'home',
    address: '418 NW Cedar Crest Ave',
    lat: 45.5231,
    lng: -122.6819,
    radiusMeters: 150,
    haZoneEntityId: 'zone.home',
  },
  {
    id: 'place_work',
    name: 'Riverside Design Studio',
    category: 'work',
    address: '920 SW Harbor Way',
    lat: 45.5122,
    lng: -122.6685,
    radiusMeters: 180,
    haZoneEntityId: 'zone.riverside_studio',
  },
  {
    id: 'place_school',
    name: 'Westside High School',
    category: 'school',
    address: '1405 NW Alder Ridge Rd',
    lat: 45.5348,
    lng: -122.6962,
    radiusMeters: 220,
    haZoneEntityId: 'zone.westside_high',
  },
  {
    id: 'place_custom_nora',
    name: "Nora's Maple Court",
    category: 'custom',
    address: '2140 SE Hawthorne Blvd',
    lat: 45.5116,
    lng: -122.6438,
    radiusMeters: 140,
    haZoneEntityId: 'zone.nora_maple_court',
  },
];

const minutesAgoIso = (mins: number): string =>
  new Date(Date.now() - mins * 60_000).toISOString();

const hoursAgoIso = (hours: number): string =>
  new Date(Date.now() - hours * 3_600_000).toISOString();

const INITIAL_MEMBERS: FamilyMember[] = [
  {
    id: 'member_jordan',
    entityId: 'person.jordan_vance',
    deviceTrackerEntityId: 'device_tracker.jordan_pixel_9',
    batteryEntityId: 'sensor.jordan_pixel_9_battery_level',
    name: 'Jordan Vance',
    initials: 'JV',
    avatarUrl: '/src/assets/images/avatar_jordan_vance_1796922729241.jpg',
    accentColor: '#06B6D4',
    role: 'admin',
    deviceModel: 'Pixel 9 Pro',
    platform: 'android',
    encrypted: true,
    sharingEnabled: true,
    location: {
      lat: 45.5294,
      lng: -122.6774,
      accuracyMeters: 9,
      heading: 154,
      altitudeMeters: 42,
    },
    movementState: 'driving',
    signalQuality: 'live',
    currentStreet: 'NW Burnside & 19th Ave',
    batteryPercent: 84,
    isCharging: true,
    speedMph: 38,
    distanceFromHomeMiles: 1.4,
    etaMinutes: 6,
    etaDestination: 'Oakridge Home',
    lastUpdatedIso: minutesAgoIso(0.2),
    activeTripId: 'trip_jordan_active',
  },
  {
    id: 'member_clara',
    entityId: 'person.clara_vance',
    deviceTrackerEntityId: 'device_tracker.clara_iphone_16',
    batteryEntityId: 'sensor.clara_iphone_16_battery_level',
    name: 'Clara Vance',
    initials: 'CV',
    avatarUrl: '/src/assets/images/avatar_clara_vance_1796922729739.jpg',
    accentColor: '#10B981',
    role: 'admin',
    deviceModel: 'iPhone 16',
    platform: 'ios',
    encrypted: true,
    sharingEnabled: true,
    location: {
      lat: 45.5124,
      lng: -122.6687,
      accuracyMeters: 12,
      heading: 0,
    },
    movementState: 'stationary',
    signalQuality: 'live',
    currentStreet: '920 SW Harbor Way',
    savedPlaceId: 'place_work',
    savedPlaceName: 'Riverside Design Studio',
    batteryPercent: 62,
    isCharging: false,
    speedMph: 0,
    distanceFromHomeMiles: 2.1,
    etaMinutes: null,
    lastUpdatedIso: minutesAgoIso(2),
  },
  {
    id: 'member_theo',
    entityId: 'person.theo_vance',
    deviceTrackerEntityId: 'device_tracker.theo_galaxy_a55',
    batteryEntityId: 'sensor.theo_galaxy_a55_battery_level',
    name: 'Theo Vance',
    initials: 'TV',
    avatarUrl: '/src/assets/images/avatar_theo_vance_1796922731702.jpg',
    accentColor: '#F59E0B',
    role: 'member',
    deviceModel: 'Galaxy A55',
    platform: 'android',
    encrypted: true,
    sharingEnabled: true,
    location: {
      lat: 45.5345,
      lng: -122.6956,
      accuracyMeters: 18,
      heading: 82,
    },
    movementState: 'walking',
    signalQuality: 'low_battery',
    currentStreet: 'NW Alder Ridge Walkway',
    savedPlaceId: 'place_school',
    savedPlaceName: 'Westside High School',
    batteryPercent: 16,
    isCharging: false,
    speedMph: 3,
    distanceFromHomeMiles: 1.8,
    etaMinutes: null,
    lastUpdatedIso: minutesAgoIso(4),
  },
  {
    id: 'member_nora',
    entityId: 'person.nora_vance',
    deviceTrackerEntityId: 'device_tracker.nora_iphone_se',
    batteryEntityId: 'sensor.nora_iphone_se_battery_level',
    name: 'Nora Vance',
    initials: 'NV',
    avatarUrl: '/src/assets/images/avatar_nora_vance_1796922731395.jpg',
    accentColor: '#8B5CF6',
    role: 'dependent',
    deviceModel: 'iPhone SE',
    platform: 'ios',
    encrypted: true,
    sharingEnabled: true,
    location: {
      lat: 45.5117,
      lng: -122.6439,
      accuracyMeters: 24,
    },
    movementState: 'stationary',
    signalQuality: 'stale',
    currentStreet: '2140 SE Hawthorne Blvd',
    savedPlaceId: 'place_custom_nora',
    savedPlaceName: "Nora's Maple Court",
    batteryPercent: 91,
    isCharging: true,
    speedMph: null,
    distanceFromHomeMiles: 3.4,
    etaMinutes: null,
    lastUpdatedIso: minutesAgoIso(34),
  },
];

const INITIAL_TRIPS: TripRecord[] = [
  {
    id: 'trip_jordan_active',
    memberId: 'member_jordan',
    status: 'active',
    startedAtIso: minutesAgoIso(11),
    endedAtIso: null,
    startLabel: 'Westside High School',
    endLabel: 'Driving toward Oakridge Home',
    startPlaceId: 'place_school',
    durationMinutes: 11,
    distanceMiles: 2.3,
    avgSpeedMph: 29,
    maxSpeedMph: 44,
    hasEstimatedSegments: false,
    segments: [
      {
        id: 'seg_jordan_active_1',
        source: 'recorded_gps',
        coordinates: [
          [-122.6962, 45.5348],
          [-122.6924, 45.5341],
          [-122.6881, 45.5326],
          [-122.6835, 45.5318],
          [-122.6798, 45.5306],
          [-122.6774, 45.5294],
        ],
      },
    ],
  },
  {
    id: 'trip_jordan_morning',
    memberId: 'member_jordan',
    status: 'completed',
    startedAtIso: hoursAgoIso(3.5),
    endedAtIso: hoursAgoIso(3.1),
    startLabel: 'Oakridge Home',
    endLabel: 'Riverside Design Studio',
    startPlaceId: 'place_home',
    endPlaceId: 'place_work',
    durationMinutes: 14,
    distanceMiles: 3.8,
    avgSpeedMph: 24,
    maxSpeedMph: 41,
    hasEstimatedSegments: true,
    segments: [
      {
        id: 'seg_jm_1',
        source: 'recorded_gps',
        coordinates: [
          [-122.6819, 45.5231],
          [-122.6788, 45.5214],
          [-122.6752, 45.5189],
        ],
      },
      {
        id: 'seg_jm_2',
        source: 'estimated_gap',
        coordinates: [
          [-122.6752, 45.5189],
          [-122.6725, 45.5158],
          [-122.6704, 45.5138],
        ],
      },
      {
        id: 'seg_jm_3',
        source: 'recorded_gps',
        coordinates: [
          [-122.6704, 45.5138],
          [-122.6685, 45.5122],
        ],
      },
    ],
  },
  {
    id: 'trip_clara_commute',
    memberId: 'member_clara',
    status: 'completed',
    startedAtIso: hoursAgoIso(5.2),
    endedAtIso: hoursAgoIso(4.9),
    startLabel: 'Oakridge Home',
    endLabel: 'Riverside Design Studio',
    startPlaceId: 'place_home',
    endPlaceId: 'place_work',
    durationMinutes: 12,
    distanceMiles: 2.9,
    avgSpeedMph: 26,
    maxSpeedMph: 38,
    hasEstimatedSegments: false,
    segments: [
      {
        id: 'seg_cc_1',
        source: 'recorded_gps',
        coordinates: [
          [-122.6819, 45.5231],
          [-122.6795, 45.5205],
          [-122.6758, 45.5174],
          [-122.6721, 45.5142],
          [-122.6685, 45.5122],
        ],
      },
    ],
  },
  {
    id: 'trip_theo_school',
    memberId: 'member_theo',
    status: 'completed',
    startedAtIso: hoursAgoIso(26),
    endedAtIso: hoursAgoIso(25.6),
    startLabel: 'Westside High School',
    endLabel: 'Oakridge Home',
    startPlaceId: 'place_school',
    endPlaceId: 'place_home',
    durationMinutes: 19,
    distanceMiles: 1.9,
    avgSpeedMph: 6,
    maxSpeedMph: 14,
    hasEstimatedSegments: true,
    segments: [
      {
        id: 'seg_ts_1',
        source: 'recorded_gps',
        coordinates: [
          [-122.6962, 45.5348],
          [-122.6929, 45.5315],
          [-122.6894, 45.5286],
        ],
      },
      {
        id: 'seg_ts_2',
        source: 'estimated_gap',
        coordinates: [
          [-122.6894, 45.5286],
          [-122.6852, 45.5259],
          [-122.6819, 45.5231],
        ],
      },
    ],
  },
  {
    id: 'trip_nora_errand',
    memberId: 'member_nora',
    status: 'completed',
    startedAtIso: hoursAgoIso(98),
    endedAtIso: hoursAgoIso(97.5),
    startLabel: "Nora's Maple Court",
    endLabel: 'Oakridge Home',
    startPlaceId: 'place_custom_nora',
    endPlaceId: 'place_home',
    durationMinutes: 18,
    distanceMiles: 3.7,
    avgSpeedMph: 21,
    maxSpeedMph: 35,
    hasEstimatedSegments: false,
    segments: [
      {
        id: 'seg_ne_1',
        source: 'recorded_gps',
        coordinates: [
          [-122.6438, 45.5116],
          [-122.6521, 45.5142],
          [-122.6624, 45.5179],
          [-122.6732, 45.5208],
          [-122.6819, 45.5231],
        ],
      },
    ],
  },
];

const INITIAL_ALERTS: SmartAlert[] = [
  {
    id: 'alert_theo_school',
    name: 'Theo arrives at Westside High by 08:15',
    memberId: 'member_theo',
    triggerType: 'scheduled_arrival',
    placeId: 'place_school',
    scheduledTime: '08:15',
    days: ['mon', 'tue', 'wed', 'thu', 'fri'],
    recipientMemberIds: ['member_jordan', 'member_clara'],
    paused: false,
    lastTriggeredIso: hoursAgoIso(25),
  },
  {
    id: 'alert_clara_home',
    name: 'Clara arrives at Oakridge Home',
    memberId: 'member_clara',
    triggerType: 'arrival',
    placeId: 'place_home',
    days: ['mon', 'tue', 'wed', 'thu', 'fri'],
    recipientMemberIds: ['member_jordan'],
    paused: false,
  },
  {
    id: 'alert_nora_departure',
    name: "Nora leaves Nora's Maple Court",
    memberId: 'member_nora',
    triggerType: 'departure',
    placeId: 'place_custom_nora',
    days: ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'],
    recipientMemberIds: ['member_jordan', 'member_clara'],
    paused: false,
  },
  {
    id: 'alert_theo_battery',
    name: 'Theo phone battery below 20%',
    memberId: 'member_theo',
    triggerType: 'low_battery',
    batteryThreshold: 20,
    days: ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'],
    recipientMemberIds: ['member_jordan', 'member_clara'],
    paused: false,
    lastTriggeredIso: minutesAgoIso(4),
  },
  {
    id: 'alert_nora_unavailable',
    name: 'Nora location unavailable over 45 min',
    memberId: 'member_nora',
    triggerType: 'location_unavailable',
    unavailableMinutes: 45,
    days: ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'],
    recipientMemberIds: ['member_jordan'],
    paused: true,
  },
];

const INITIAL_SAFETY: SafetyConfig = {
  sosEnabled: true,
  crashDetectionExperimental: false,
  crashDetectionSupported: false,
  crashCountdownSeconds: 60,
  emergencyContacts: [
    {
      id: 'ec_jordan',
      name: 'Jordan Vance',
      relation: 'Primary Admin',
      phone: '+1 (503) 555-0142',
      notifyService: 'notify.mobile_app_jordan_pixel_9',
      enabled: true,
    },
    {
      id: 'ec_clara',
      name: 'Clara Vance',
      relation: 'Partner',
      phone: '+1 (503) 555-0189',
      notifyService: 'notify.mobile_app_clara_iphone_16',
      enabled: true,
    },
    {
      id: 'ec_neighbor',
      name: 'David Mercer',
      relation: 'Trusted Neighbor',
      phone: '+1 (503) 555-0194',
      notifyService: 'notify.sms_gateway',
      enabled: false,
    },
  ],
  incidents: [
    {
      id: 'inc_drill_1',
      type: 'test_drill',
      memberId: 'member_jordan',
      triggeredAtIso: hoursAgoIso(72),
      locationLabel: 'Oakridge Home (418 NW Cedar Crest Ave)',
      lat: HOME_CENTER.lat,
      lng: HOME_CENTER.lng,
      status: 'resolved',
      note: 'Scheduled family SOS notification verification drill via Home Assistant.',
    },
  ],
};

const INITIAL_SETTINGS: LocatorSettings = {
  unitSystem: 'imperial',
  mapStyle: 'amoled_vector',
  showTrafficVectors: true,
  showPlaceGeofences: true,
  historyRetentionDays: 30,
  notifications: {
    pushEnabled: true,
    criticalSosBypassMute: true,
    quietHoursEnabled: true,
    quietHoursStart: '22:30',
    quietHoursEnd: '06:30',
  },
  haConnectionStatus: 'demo_mode',
  respectHaTheme: true,
};

function cloneSnapshot(snapshot: FamilyLocatorSnapshot): FamilyLocatorSnapshot {
  return JSON.parse(JSON.stringify(snapshot)) as FamilyLocatorSnapshot;
}

// Live driving simulation waypoints for Jordan so the Live Driving screen shows real-time motion
const JORDAN_LIVE_ROUTE: Array<{
  lng: number;
  lat: number;
  street: string;
  speed: number;
  eta: number;
  distHome: number;
}> = [
  { lng: -122.6774, lat: 45.5294, street: 'NW Burnside & 19th Ave', speed: 38, eta: 6, distHome: 1.4 },
  { lng: -122.6782, lat: 45.5282, street: 'NW 20th Ave Southbound', speed: 34, eta: 5, distHome: 1.2 },
  { lng: -122.6791, lat: 45.5269, street: 'NW Glisan & 21st Ave', speed: 31, eta: 4, distHome: 0.9 },
  { lng: -122.6801, lat: 45.5256, street: 'NW Hoyt St Corridor', speed: 28, eta: 3, distHome: 0.6 },
  { lng: -122.6810, lat: 45.5243, street: 'NW Cedar Crest Approach', speed: 22, eta: 2, distHome: 0.3 },
  { lng: -122.6816, lat: 45.5234, street: '418 NW Cedar Crest Ave', speed: 12, eta: 1, distHome: 0.1 },
];

export class MockFamilyLocatorAdapter implements FamilyLocatorAdapter {
  readonly origin = 'demo' as const;
  private snapshot: FamilyLocatorSnapshot;
  private listeners = new Set<(snapshot: FamilyLocatorSnapshot) => void>();
  private routeStep = 0;
  private timerId: number | null = null;

  constructor() {
    this.snapshot = this.buildInitialSnapshot();
  }

  private buildInitialSnapshot(): FamilyLocatorSnapshot {
    return {
      origin: 'demo',
      generatedAtIso: new Date().toISOString(),
      members: JSON.parse(JSON.stringify(INITIAL_MEMBERS)) as FamilyMember[],
      trips: JSON.parse(JSON.stringify(INITIAL_TRIPS)) as TripRecord[],
      alerts: JSON.parse(JSON.stringify(INITIAL_ALERTS)) as SmartAlert[],
      places: JSON.parse(JSON.stringify(INITIAL_PLACES)) as SavedPlace[],
      safety: JSON.parse(JSON.stringify(INITIAL_SAFETY)) as SafetyConfig,
      settings: JSON.parse(JSON.stringify(INITIAL_SETTINGS)) as LocatorSettings,
    };
  }

  private emit(): void {
    this.snapshot.generatedAtIso = new Date().toISOString();
    const copy = cloneSnapshot(this.snapshot);
    this.listeners.forEach((listener) => listener(copy));
  }

  private ensureDemoSimulation(): void {
    if (this.timerId !== null || typeof window === 'undefined') return;
    this.timerId = window.setInterval(() => {
      this.routeStep = (this.routeStep + 1) % JORDAN_LIVE_ROUTE.length;
      const wp = JORDAN_LIVE_ROUTE[this.routeStep];
      const jordan = this.snapshot.members.find((m) => m.id === 'member_jordan');
      if (jordan && jordan.sharingEnabled) {
        jordan.location = {
          ...jordan.location,
          lat: wp.lat,
          lng: wp.lng,
          heading: 162,
        };
        jordan.currentStreet = wp.street;
        jordan.speedMph = wp.speed;
        jordan.etaMinutes = wp.eta;
        jordan.distanceFromHomeMiles = wp.distHome;
        jordan.lastUpdatedIso = new Date().toISOString();

        const activeTrip = this.snapshot.trips.find((t) => t.id === 'trip_jordan_active');
        if (activeTrip) {
          const seg = activeTrip.segments[0];
          if (this.routeStep === 0) {
            seg.coordinates = [
              [-122.6962, 45.5348],
              [-122.6924, 45.5341],
              [-122.6881, 45.5326],
              [-122.6835, 45.5318],
              [-122.6798, 45.5306],
              [wp.lng, wp.lat],
            ];
            activeTrip.distanceMiles = 2.3;
          } else {
            seg.coordinates.push([wp.lng, wp.lat]);
            activeTrip.distanceMiles = Number((2.3 + this.routeStep * 0.2).toFixed(1));
          }
          activeTrip.durationMinutes = 11 + this.routeStep;
        }
      }
      this.emit();
    }, 3500);
  }

  async getSnapshot(): Promise<FamilyLocatorSnapshot> {
    this.ensureDemoSimulation();
    return cloneSnapshot(this.snapshot);
  }

  subscribe(listener: (snapshot: FamilyLocatorSnapshot) => void): () => void {
    this.ensureDemoSimulation();
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
      if (this.listeners.size === 0 && this.timerId !== null && typeof window !== 'undefined') {
        window.clearInterval(this.timerId);
        this.timerId = null;
      }
    };
  }

  async createAlert(alert: Omit<SmartAlert, 'id'>): Promise<SmartAlert> {
    const created: SmartAlert = {
      ...alert,
      id: `alert_${Date.now()}`,
    };
    this.snapshot.alerts = [created, ...this.snapshot.alerts];
    this.emit();
    return created;
  }

  async updateAlert(alert: SmartAlert): Promise<SmartAlert> {
    this.snapshot.alerts = this.snapshot.alerts.map((item) =>
      item.id === alert.id ? { ...alert } : item
    );
    this.emit();
    return alert;
  }

  async toggleAlertPaused(alertId: string): Promise<void> {
    this.snapshot.alerts = this.snapshot.alerts.map((item) =>
      item.id === alertId ? { ...item, paused: !item.paused } : item
    );
    this.emit();
  }

  async deleteAlert(alertId: string): Promise<void> {
    this.snapshot.alerts = this.snapshot.alerts.filter((item) => item.id !== alertId);
    this.emit();
  }

  async savePlace(place: Omit<SavedPlace, 'id'> & { id?: string }): Promise<SavedPlace> {
    if (place.id) {
      const updated: SavedPlace = { ...place, id: place.id };
      this.snapshot.places = this.snapshot.places.map((p) =>
        p.id === place.id ? updated : p
      );
      this.emit();
      return updated;
    }
    const created: SavedPlace = {
      ...place,
      id: `place_${Date.now()}`,
      haZoneEntityId: `zone.${place.name.toLowerCase().replace(/[^a-z0-9]+/g, '_')}`,
    };
    this.snapshot.places = [...this.snapshot.places, created];
    this.emit();
    return created;
  }

  async deletePlace(placeId: string): Promise<void> {
    this.snapshot.places = this.snapshot.places.filter((p) => p.id !== placeId);
    this.emit();
  }

  async updateMemberSharing(memberId: string, sharingEnabled: boolean): Promise<void> {
    this.snapshot.members = this.snapshot.members.map((m) =>
      m.id === memberId
        ? {
            ...m,
            sharingEnabled,
            signalQuality: sharingEnabled ? 'live' : 'offline',
            movementState: sharingEnabled ? m.movementState : 'unknown',
          }
        : m
    );
    this.emit();
  }

  async updateMemberEntityMapping(
    memberId: string,
    mapping: { deviceTrackerEntityId: string; batteryEntityId: string; deviceModel: string }
  ): Promise<void> {
    this.snapshot.members = this.snapshot.members.map((m) =>
      m.id === memberId ? { ...m, ...mapping } : m
    );
    this.emit();
  }

  async addFamilyMember(input: {
    name: string;
    role: FamilyMember['role'];
    platform: FamilyMember['platform'];
    deviceModel: string;
    deviceTrackerEntityId: string;
    batteryEntityId: string;
  }): Promise<FamilyMember> {
    const slug = input.name.toLowerCase().replace(/[^a-z0-9]+/g, '_');
    const initials = input.name
      .split(' ')
      .map((part) => part[0])
      .join('')
      .slice(0, 2)
      .toUpperCase();
    const colors = ['#06B6D4', '#10B981', '#F59E0B', '#8B5CF6', '#EC4899'];
    const created: FamilyMember = {
      id: `member_${Date.now()}`,
      entityId: `person.${slug}`,
      deviceTrackerEntityId: input.deviceTrackerEntityId,
      batteryEntityId: input.batteryEntityId,
      name: input.name,
      initials: initials || 'FM',
      accentColor: colors[this.snapshot.members.length % colors.length],
      role: input.role,
      deviceModel: input.deviceModel,
      platform: input.platform,
      encrypted: true,
      sharingEnabled: true,
      location: {
        lat: HOME_CENTER.lat + 0.0025,
        lng: HOME_CENTER.lng - 0.0032,
        accuracyMeters: 15,
      },
      movementState: 'stationary',
      signalQuality: 'live',
      currentStreet: '418 NW Cedar Crest Ave',
      savedPlaceId: 'place_home',
      savedPlaceName: 'Oakridge Home',
      batteryPercent: 78,
      isCharging: false,
      speedMph: 0,
      distanceFromHomeMiles: 0.1,
      etaMinutes: null,
      lastUpdatedIso: new Date().toISOString(),
    };
    this.snapshot.members = [...this.snapshot.members, created];
    this.emit();
    return created;
  }

  async removeFamilyMember(memberId: string): Promise<void> {
    this.snapshot.members = this.snapshot.members.filter((m) => m.id !== memberId);
    this.snapshot.alerts = this.snapshot.alerts.filter((a) => a.memberId !== memberId);
    this.emit();
  }

  async triggerManualSos(memberId: string, note?: string): Promise<EmergencyIncident> {
    const member =
      this.snapshot.members.find((m) => m.id === memberId) ?? this.snapshot.members[0];
    const incident: EmergencyIncident = {
      id: `inc_${Date.now()}`,
      type: 'manual_sos',
      memberId: member.id,
      triggeredAtIso: new Date().toISOString(),
      locationLabel: member.savedPlaceName
        ? `${member.savedPlaceName} (${member.currentStreet})`
        : member.currentStreet,
      lat: member.location.lat,
      lng: member.location.lng,
      status: 'active',
      note:
        note?.trim() ||
        'Manual SOS dispatched to enabled Home Assistant notification services (Demo Mode).',
    };
    this.snapshot.safety = {
      ...this.snapshot.safety,
      incidents: [incident, ...this.snapshot.safety.incidents],
    };
    this.emit();
    return incident;
  }

  async resolveIncident(
    incidentId: string,
    status: 'resolved' | 'cancelled'
  ): Promise<void> {
    this.snapshot.safety = {
      ...this.snapshot.safety,
      incidents: this.snapshot.safety.incidents.map((inc) =>
        inc.id === incidentId ? { ...inc, status } : inc
      ),
    };
    this.emit();
  }

  async updateSafetyConfig(patch: Partial<SafetyConfig>): Promise<void> {
    this.snapshot.safety = {
      ...this.snapshot.safety,
      ...patch,
    };
    this.emit();
  }

  async updateSettings(patch: Partial<LocatorSettings>): Promise<void> {
    this.snapshot.settings = {
      ...this.snapshot.settings,
      ...patch,
      notifications: patch.notifications
        ? { ...this.snapshot.settings.notifications, ...patch.notifications }
        : this.snapshot.settings.notifications,
    };
    this.emit();
  }

  async purgeMemberHistory(memberId: string): Promise<void> {
    this.snapshot.trips = this.snapshot.trips.filter((t) => t.memberId !== memberId);
    this.emit();
  }

  async resetDemoData(): Promise<void> {
    this.routeStep = 0;
    this.snapshot = this.buildInitialSnapshot();
    this.emit();
  }
}

export const defaultLocatorAdapter: FamilyLocatorAdapter = new MockFamilyLocatorAdapter();
