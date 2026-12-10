export type DataOrigin = 'demo' | 'home_assistant';

export type ScreenId =
  | 'overview'
  | 'live_driving'
  | 'trips'
  | 'alerts'
  | 'places'
  | 'safety'
  | 'settings';

export type UnitSystem = 'imperial' | 'metric';

export type MovementState = 'driving' | 'walking' | 'stationary' | 'unknown';

export type SignalQuality = 'live' | 'stale' | 'offline' | 'low_battery';

export type Coordinate = [number, number]; // [lng, lat]

export interface FamilyMember {
  id: string;
  entityId: string;
  deviceTrackerEntityId: string;
  batteryEntityId: string;
  name: string;
  initials: string;
  avatarUrl?: string;
  accentColor: string;
  role: 'admin' | 'member' | 'dependent';
  deviceModel: string;
  platform: 'android' | 'ios';
  encrypted: boolean;
  sharingEnabled: boolean;
  location: {
    lat: number;
    lng: number;
    accuracyMeters: number;
    heading?: number;
    altitudeMeters?: number;
  };
  movementState: MovementState;
  signalQuality: SignalQuality;
  currentStreet: string;
  savedPlaceId?: string;
  savedPlaceName?: string;
  batteryPercent: number;
  isCharging: boolean;
  speedMph: number | null;
  distanceFromHomeMiles: number;
  etaMinutes: number | null;
  etaDestination?: string;
  lastUpdatedIso: string;
  activeTripId?: string;
}

export interface RouteSegment {
  id: string;
  coordinates: Coordinate[];
  source: 'recorded_gps' | 'estimated_gap';
}

export interface TripRecord {
  id: string;
  memberId: string;
  status: 'active' | 'completed';
  startedAtIso: string;
  endedAtIso: string | null;
  startLabel: string;
  endLabel: string;
  startPlaceId?: string;
  endPlaceId?: string;
  durationMinutes: number;
  distanceMiles: number;
  avgSpeedMph: number;
  maxSpeedMph: number;
  hasEstimatedSegments: boolean;
  segments: RouteSegment[];
}

export type AlertTriggerType =
  | 'arrival'
  | 'departure'
  | 'scheduled_arrival'
  | 'scheduled_departure'
  | 'low_battery'
  | 'location_unavailable';

export type Weekday = 'mon' | 'tue' | 'wed' | 'thu' | 'fri' | 'sat' | 'sun';

export interface SmartAlert {
  id: string;
  name: string;
  memberId: string;
  triggerType: AlertTriggerType;
  placeId?: string;
  scheduledTime?: string; // HH:mm
  batteryThreshold?: number;
  unavailableMinutes?: number;
  days: Weekday[];
  recipientMemberIds: string[];
  paused: boolean;
  lastTriggeredIso?: string;
}

export type PlaceCategory = 'home' | 'work' | 'school' | 'custom';

export interface SavedPlace {
  id: string;
  name: string;
  category: PlaceCategory;
  address: string;
  lat: number;
  lng: number;
  radiusMeters: number;
  haZoneEntityId?: string;
}

export interface EmergencyContact {
  id: string;
  name: string;
  relation: string;
  phone: string;
  notifyService: string;
  enabled: boolean;
}

export interface EmergencyIncident {
  id: string;
  type: 'manual_sos' | 'test_drill';
  memberId: string;
  triggeredAtIso: string;
  locationLabel: string;
  lat: number;
  lng: number;
  status: 'active' | 'resolved' | 'cancelled';
  note: string;
}

export interface SafetyConfig {
  sosEnabled: boolean;
  crashDetectionExperimental: boolean;
  crashDetectionSupported: boolean;
  crashCountdownSeconds: number;
  emergencyContacts: EmergencyContact[];
  incidents: EmergencyIncident[];
}

export interface NotificationPreferences {
  pushEnabled: boolean;
  criticalSosBypassMute: boolean;
  quietHoursEnabled: boolean;
  quietHoursStart: string;
  quietHoursEnd: string;
}

export interface LocatorSettings {
  unitSystem: UnitSystem;
  mapStyle: 'amoled_vector' | 'carto_dark';
  showTrafficVectors: boolean;
  showPlaceGeofences: boolean;
  historyRetentionDays: 7 | 30 | 90 | 365;
  notifications: NotificationPreferences;
  haConnectionStatus: 'demo_mode' | 'connected' | 'reconnecting';
  respectHaTheme: boolean;
}

export interface FamilyLocatorSnapshot {
  origin: DataOrigin;
  generatedAtIso: string;
  members: FamilyMember[];
  trips: TripRecord[];
  alerts: SmartAlert[];
  places: SavedPlace[];
  safety: SafetyConfig;
  settings: LocatorSettings;
}

export interface FamilyLocatorAdapter {
  readonly origin: DataOrigin;
  getSnapshot(): Promise<FamilyLocatorSnapshot>;
  subscribe(listener: (snapshot: FamilyLocatorSnapshot) => void): () => void;
  createAlert(alert: Omit<SmartAlert, 'id'>): Promise<SmartAlert>;
  updateAlert(alert: SmartAlert): Promise<SmartAlert>;
  toggleAlertPaused(alertId: string): Promise<void>;
  deleteAlert(alertId: string): Promise<void>;
  savePlace(place: Omit<SavedPlace, 'id'> & { id?: string }): Promise<SavedPlace>;
  deletePlace(placeId: string): Promise<void>;
  updateMemberSharing(memberId: string, sharingEnabled: boolean): Promise<void>;
  updateMemberEntityMapping(
    memberId: string,
    mapping: { deviceTrackerEntityId: string; batteryEntityId: string; deviceModel: string }
  ): Promise<void>;
  addFamilyMember(input: {
    name: string;
    role: FamilyMember['role'];
    platform: FamilyMember['platform'];
    deviceModel: string;
    deviceTrackerEntityId: string;
    batteryEntityId: string;
  }): Promise<FamilyMember>;
  removeFamilyMember(memberId: string): Promise<void>;
  triggerManualSos(memberId: string, note?: string): Promise<EmergencyIncident>;
  resolveIncident(incidentId: string, status: 'resolved' | 'cancelled'): Promise<void>;
  updateSafetyConfig(patch: Partial<SafetyConfig>): Promise<void>;
  updateSettings(patch: Partial<LocatorSettings>): Promise<void>;
  purgeMemberHistory(memberId: string): Promise<void>;
  resetDemoData(): Promise<void>;
}
