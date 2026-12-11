/**
 * Backend-agnostic data contracts for the xLab Family Locator panel.
 *
 * The production adapter fills these values exclusively from authenticated
 * Home Assistant WebSocket snapshots. Unsupported features are represented by
 * explicit capability flags and nullable telemetry, never by simulated data.
 */

export type DataOrigin = 'home_assistant' | 'demo';

export type ScreenId =
  | 'overview'
  | 'live_driving'
  | 'trips'
  | 'alerts'
  | 'places'
  | 'safety'
  | 'settings';

export type UnitSystem = 'imperial' | 'metric';
export type UnitSystemSource = 'home_assistant' | 'imperial' | 'metric';

export type MovementState =
  | 'driving'
  | 'walking'
  | 'cycling'
  | 'stationary'
  | 'unknown';

export type SignalQuality =
  | 'live'
  | 'stale'
  | 'unavailable'
  | 'unknown'
  | 'paused';

export type EntityStatus = 'available' | 'unavailable' | 'unknown' | 'missing' | 'not_mapped';

export type Coordinate = [number, number]; // [lng, lat]

export interface MemberLocation {
  lat: number;
  lng: number;
  accuracyMeters: number | null;
  heading?: number | null;
  altitudeMeters?: number | null;
}

export interface SensorDescriptor {
  entityId: string | null;
  status: EntityStatus;
  state: string | null;
  unit: string | null;
  lastUpdatedIso: string | null;
}

export interface FamilyMember {
  id: string;
  name: string;
  initials: string;
  avatarUrl?: string | null;
  accentColor: string;
  role: 'admin' | 'member' | 'dependent';
  deviceModel: string;
  platform: 'android' | 'ios' | 'other';
  privacyMode: 'home_assistant_local';
  sharingEnabled: boolean;

  trackerEntityId: string;
  batteryEntityId: string | null;
  chargingEntityId: string | null;
  activityEntityId: string | null;
  speedEntityId: string | null;
  addressEntityId: string | null;
  deviceId: string | null;

  deviceState: string | null;
  entityStatus: EntityStatus;
  location: MemberLocation | null;
  movementState: MovementState;
  movementSource: 'activity_sensor' | 'unknown' | 'paused';
  activityLabel: string | null;
  signalQuality: SignalQuality;
  locationLabel: string | null;
  addressLabel: string | null;
  addressStreet: string | null;
  addressCity: string | null;
  addressRegion: string | null;
  addressCountry: string | null;
  addressPostalCode: string | null;
  addressPlaceName: string | null;
  addressUpdatedIso: string | null;
  addressStale: boolean;
  currentStreet: string | null;
  zoneId: string | null;
  zoneName: string | null;
  savedPlaceId?: string | null;
  savedPlaceName?: string | null;

  batteryPercent: number | null;
  isCharging: boolean | null;
  speedMph: number | null;
  speedSource: 'speed_sensor' | 'device_tracker' | null;
  distanceFromHomeMiles: number | null;
  etaMinutes: number | null;
  etaDestination: string | null;
  lastUpdatedIso: string | null;
  locationUpdatedIso: string | null;
  staleAfterMinutes: number;
  warnings: string[];
  sensors: {
    tracker: SensorDescriptor;
    battery: SensorDescriptor;
    charging: SensorDescriptor;
    activity: SensorDescriptor;
    speed: SensorDescriptor;
    address: SensorDescriptor;
  };
  consentAt: string;
  historyShared?: boolean;
  historyUserId?: string | null;
}

export interface SavedPlace {
  id: string;
  name: string;
  category: 'home' | 'work' | 'school' | 'custom';
  address: string;
  lat: number;
  lng: number;
  radiusMeters: number;
  haZoneEntityId?: string | null;
  passive?: boolean;
  readOnly?: boolean;
  source?: 'ha_zone' | 'custom';
  icon?: string;
  description?: string;
  createdAtIso?: string;
  updatedAtIso?: string;
}

export type TripMovementType = 'driving' | 'walking' | 'cycling' | 'running' | 'stationary' | 'unknown';

export interface TripRecord {
  id: string;
  memberId: string;
  status: 'active' | 'completed';
  startedAtIso: string;
  endedAtIso: string | null;
  startLabel: string;
  endLabel: string;
  startPlaceId?: string | null;
  endPlaceId?: string | null;
  durationMinutes: number;
  distanceMiles: number | null;
  recordedDistanceMiles: number | null;
  distanceAvailable: boolean;
  distanceEstimated: boolean;
  avgSpeedMph: number | null;
  avgSpeedSource: string | null;
  maxSpeedMph: number | null;
  maxSpeedSource: 'native' | 'estimated_gps' | null;
  hasEstimatedSegments: boolean;
  hasGpsGaps: boolean;
  movementType: TripMovementType;
  movementSource:
    | 'activity_sensor'
    | 'speed_sensor'
    | 'estimated_speed'
    | 'speed_activity_conflict'
    | 'conflicting_evidence'
    | 'unknown';
  recordedPoints: number;
  dataCompletenessPercent: number;
  averageSampleIntervalSeconds: number | null;
  samplingDensityPerMinute: number | null;
  routeConfidence: 'high' | 'medium' | 'low' | 'unavailable';
  routeConfidencePercent: number;
  sparseGps: boolean;
  stopMinutes: number;
  interrupted: boolean;
  startAddress: string | null;
  endAddress: string | null;
  lastUpdatedIso: string;
  segments: RouteSegment[];
  routePoints: Coordinate[];
  gapConnections: Coordinate[][];
}

export interface MemberDiagnostics {
  memberId: string;
  recorderAvailable: boolean;
  lastGpsUpdateIso: string | null;
  accuracyMeters: number | null;
  gpsUpdatesLastHour: number;
  rawGpsUpdatesLastHour: number;
  averageIntervalSeconds: number | null;
  nativeSpeedAvailable: boolean;
  activityAvailable: boolean;
  geocodedLocationAvailable: boolean;
  platform: 'android' | 'ios' | 'other';
  deviceModel: string;
  trackerEntityId: string;
  notificationAvailable: boolean;
  notificationTargetReason: string | null;
  locationSource: string;
  directionDegrees: number | null;
  freshness: SignalQuality;
  capabilities: Array<{ key: string; label: string; available: boolean }>;
  missingCapabilities: string[];
  recommendedSettings: string[];
  acceptedSamples: number;
  rejectedSamples: number;
  rejectionReasons: Record<string, number>;
  message: string | null;
}

export interface RouteSegment {
  id: string;
  coordinates: Coordinate[];
  source: 'recorded_gps' | 'estimated_gap';
}

export type AlertTriggerType =
  | 'arrival'
  | 'departure'
  | 'scheduled_arrival'
  | 'scheduled_departure'
  | 'low_battery'
  | 'location_unavailable'
  | 'location_restored'
  | 'battery_recovered'
  | 'charging_started'
  | 'charging_stopped'
  | 'speed_threshold'
  | 'extended_stay'
  | 'trip_started'
  | 'trip_completed';

export type Weekday = 'mon' | 'tue' | 'wed' | 'thu' | 'fri' | 'sat' | 'sun';

export interface SmartAlert {
  id: string;
  name: string;
  memberId: string;
  triggerType: AlertTriggerType;
  alertType: AlertTriggerType;
  placeId: string | null;
  scheduledTime: string | null;
  batteryThreshold: number | null;
  unavailableMinutes: number | null;
  speedThresholdMph: number | null;
  stayMinutes: number | null;
  days: Weekday[];
  activeStart: string | null;
  activeEnd: string | null;
  graceMinutes: number;
  cooldownMinutes: number;
  exceptionDates: string[];
  recipientMemberIds: string[];
  paused: boolean;
  lastTriggeredIso: string | null;
  createdAtIso: string;
  updatedAtIso: string;
}

export interface AlertInput {
  name: string;
  member_id: string;
  alert_type: AlertTriggerType;
  place_id?: string | null;
  scheduled_time?: string | null;
  battery_threshold?: number | null;
  unavailable_minutes?: number | null;
  speed_threshold_mph?: number | null;
  stay_minutes?: number | null;
  days: Weekday[];
  active_start?: string | null;
  active_end?: string | null;
  grace_minutes?: number;
  cooldown_minutes?: number;
  exception_dates?: string[];
  recipient_member_ids: string[];
}

export interface AlertHistoryEntry {
  id: string;
  alertId: string;
  alertType: AlertTriggerType;
  memberId: string;
  occurredAtIso: string;
  placeId: string | null;
  placeName: string | null;
  result: 'requested' | 'sent' | 'partial' | 'failed' | 'skipped';
  failureReason: string | null;
  recipientMemberIds: string[];
  notificationResult: string | null;
}

export interface AlertHistoryResult {
  events: AlertHistoryEntry[];
  total: number;
  offset: number;
  limit: number;
  stats: {
    activeAlerts: number;
    pausedAlerts: number;
    triggeredToday: number;
  };
}

export interface NotificationTarget {
  memberId: string;
  name: string;
  platform: 'android' | 'ios' | 'other';
  deviceModel: string;
  available: boolean;
  reason: string | null;
  consentGiven: boolean;
}

export interface PlaceInput {
  name: string;
  lat: number;
  lng: number;
  radius_meters: number;
  icon: string;
  description: string;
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

export type SafetyEventType =
  | 'sos'
  | 'checkin_ok'
  | 'checkin_arrived'
  | 'checkin_help'
  | 'checkin_contact';

export interface SafetyEvent {
  id: string;
  eventType: SafetyEventType;
  memberId: string;
  createdAtIso: string;
  status: 'pending' | 'active' | 'acknowledged' | 'resolved' | 'cancelled';
  message: string;
  locationLabel: string | null;
  locationAgeMinutes: number | null;
  accuracyMeters: number | null;
  batteryPercent: number | null;
  notificationResult: string;
  failureReason: string | null;
  acknowledgedBy: string[];
  acknowledgedAtIso: string | null;
  resolvedAtIso: string | null;
  resolvedBy: string | null;
  resolutionNote: string | null;
  dispatchAtIso: string | null;
}

export interface SafetyStatus {
  enabled: boolean;
  settings: {
    enabled: boolean;
    contactMemberIds: string[];
    includeLocation: boolean;
    cancellationSeconds: number;
  };
  activeEvents: SafetyEvent[];
  contacts: Array<{
    memberId: string;
    name: string;
    platform: 'android' | 'ios' | 'other';
    deviceModel: string;
    available: boolean;
    reason: string | null;
  }>;
  stats: {
    active: number;
    acknowledged: number;
    resolved: number;
  };
}

export interface SafetyHistoryResult {
  events: SafetyEvent[];
  total: number;
  offset: number;
  limit: number;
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
  unitSystemSource: UnitSystemSource;
  mapSource: 'amoled' | 'openfreemap_dark' | 'openfreemap_light' | 'local_tiles';
  mapSourceConfigured: 'amoled' | 'openfreemap_dark' | 'openfreemap_light' | 'local_tiles';
  externalTilesConsent: boolean;
  mapStyleUrl: string;
  mapTileUrl: string;
  mapAttribution: string;
  showTrafficVectors: boolean;
  showPlaceGeofences: boolean;
  showAccuracy: boolean;
  historyRetentionDays: number;
  notifications: NotificationPreferences;
  haConnectionStatus: 'demo_mode' | 'connected' | 'reconnecting' | 'offline';
  respectHaTheme: boolean;
  staleAfterMinutes: number;
  allowNonAdminViewers: boolean;
  tripRetentionDays: number;
  tripAutoLocationRefresh: boolean;
  tripHistoryVisibility: 'admins' | 'viewers';
  alertIncludePlaceNames: boolean;
  alertGeofenceDwellMinutes: number;
  alertMaxAccuracyMeters: number;
  alertHistoryRetentionDays: number;
  routingProvider: 'disabled' | 'osrm' | 'valhalla';
  routingUrl: string;
  routingConsent: boolean;
  routingAvailable: boolean;
}

export interface Capabilities {
  liveLocations: boolean;
  battery: boolean;
  activity: boolean;
  speed: boolean;
  zonesReadOnly: boolean;
  memberManagement: boolean;
  sharingControls: boolean;
  tripHistory: boolean;
  savedPlaces: boolean;
  alerts: boolean;
  safety: boolean;
  crashDetection: boolean;
  routing: boolean;
  geocoding: boolean;
  notifications: boolean;
  history: boolean;
  nativeDeviceDiscovery: boolean;
  darkStreetMap: boolean;
  locationUpdateRequest: boolean;
}

export interface ViewerInfo {
  isAdmin: boolean;
  canConfigure: boolean;
  canView: boolean;
}

export interface IntegrationInfo {
  domain: string;
  version: string;
  staleAfterMinutes: number;
  recorderHistory: boolean;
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
  capabilities: Capabilities;
  viewer: ViewerInfo;
  integration: IntegrationInfo;
}

export interface DiscoveredEntity {
  entityId: string;
  name: string;
  domain: string;
  state: string | null;
  status: EntityStatus;
  deviceClass: string | null;
  unit: string | null;
  icon: string | null;
  lastUpdatedIso: string | null;
  deviceModel: string | null;
  manufacturer: string | null;
  platform: string | null;
  deviceId: string | null;
  mappedMemberId: string | null;
  mappedMemberName: string | null;
  hasLocation: boolean;
}

export interface EntityDiscovery {
  persons: DiscoveredEntity[];
  deviceTrackers: DiscoveredEntity[];
  batteries: DiscoveredEntity[];
  charging: DiscoveredEntity[];
  activity: DiscoveredEntity[];
  speed: DiscoveredEntity[];
  addresses: DiscoveredEntity[];
  mobileApps: MobileAppDevice[];
  generatedAtIso: string;
}

export interface MobileAppDevice {
  deviceId: string;
  name: string;
  manufacturer: string | null;
  model: string | null;
  platform: 'android' | 'ios' | 'other';
  trackerEntityId: string | null;
  batteryEntityId: string | null;
  chargingEntityId: string | null;
  activityEntityId: string | null;
  speedEntityId: string | null;
  addressEntityId: string | null;
  notifyEntityId: string | null;
  notifyService: string | null;
  sensorCount: number;
  trackerStatus: EntityStatus;
  trackerState: string | null;
  lastUpdatedIso: string | null;
  mappedMemberId: string | null;
  mappedMemberName: string | null;
  enrollable: boolean;
}

export interface AddFamilyMemberInput {
  name: string;
  role: FamilyMember['role'];
  platform: FamilyMember['platform'];
  device_model: string;
  tracker_entity_id: string;
  battery_entity_id?: string | null;
  charging_entity_id?: string | null;
  activity_entity_id?: string | null;
  speed_entity_id?: string | null;
  address_entity_id?: string | null;
  device_id?: string | null;
  sharing_enabled?: boolean;
  consent_given: true;
}

export interface EntityMappingUpdate {
  name?: string;
  role?: FamilyMember['role'];
  platform: FamilyMember['platform'];
  device_model?: string;
  tracker_entity_id: string;
  battery_entity_id?: string | null;
  charging_entity_id?: string | null;
  activity_entity_id?: string | null;
  speed_entity_id?: string | null;
  address_entity_id?: string | null;
  device_id?: string | null;
}

export interface SettingsUpdate {
  unit_system?: UnitSystemSource;
  show_place_geofences?: boolean;
  show_accuracy?: boolean;
}

export interface MapSourceUpdate {
  map_source: 'amoled' | 'openfreemap_dark' | 'openfreemap_light' | 'local_tiles';
  map_tile_url: string;
  map_attribution: string;
  external_tiles_consent: boolean;
}

export interface LocationRequestResult {
  requested: boolean;
  memberId: string;
  retryAfterSeconds: number;
}

export interface TripHistoryQuery {
  memberId?: string | null;
  start: string;
  end: string;
  offset?: number;
  limit?: number;
}

export interface TripHistoryResult {
  trips: TripRecord[];
  total: number;
  totalDistanceMiles: number;
  totalDistanceAvailable: boolean;
  totalRecordedDistanceMiles: number;
  totalEstimatedDistanceMiles: number;
  totalDistancePartial: boolean;
  distanceUnavailableTripCount: number;
  totalDurationMinutes: number;
  offset: number;
  limit: number;
  recorderAvailable: boolean;
  message: string | null;
  truncated: boolean;
  addressAvailable: boolean;
  source: 'recorder' | 'integration_store';
}

export interface RoutingResult {
  provider: 'osrm' | 'valhalla';
  distanceMiles: number;
  durationMinutes: number;
  coordinates: Coordinate[];
  estimated: true;
  memberId: string;
  placeId: string;
  placeName: string;
}

export interface TripExportResult {
  filename: string;
  mime: string;
  content: string;
  tripCount: number;
}

export interface DiagnosticsExport {
  filename: string;
  mime: string;
  content: string;
}

export interface HaUser {
  id: string;
  name: string;
  isAdmin: boolean;
  isActive: boolean;
}

export interface FamilyLocatorAdapter {
  readonly origin: DataOrigin;
  getSnapshot(): Promise<FamilyLocatorSnapshot>;
  subscribe(listener: (snapshot: FamilyLocatorSnapshot) => void): () => void;
  subscribeStatus?(listener: (status: 'connected' | 'reconnecting' | 'offline') => void): () => void;
  discoverEntities(): Promise<EntityDiscovery>;
  addFamilyMember(input: AddFamilyMemberInput): Promise<{ memberId: string }>;
  updateMemberEntityMapping(memberId: string, mapping: EntityMappingUpdate): Promise<void>;
  updateMemberSharing(memberId: string, sharingEnabled: boolean): Promise<void>;
  removeFamilyMember(memberId: string): Promise<void>;
  updateSettings(patch: SettingsUpdate): Promise<void>;
  updateMapSource(patch: MapSourceUpdate): Promise<void>;
  requestLocationUpdate(memberId: string): Promise<LocationRequestResult>;
  queryTrips(query: TripHistoryQuery): Promise<TripHistoryResult>;
  purgeMemberTrips(memberId: string): Promise<{ removed: number }>;
  removeTrips(tripIds: string[]): Promise<{ removed: number }>;
  exportTrips(query: TripHistoryQuery, format: 'csv' | 'gpx'): Promise<TripExportResult>;
  routeToPlace(memberId: string, placeId: string): Promise<RoutingResult>;
  exportDiagnostics(): Promise<DiagnosticsExport>;
  listUsers(): Promise<HaUser[]>;
  getMemberDiagnostics(memberId: string): Promise<MemberDiagnostics>;
  addPlace(input: PlaceInput): Promise<SavedPlace>;
  updatePlace(placeId: string, input: Partial<PlaceInput>): Promise<SavedPlace>;
  removePlace(placeId: string): Promise<void>;
  addAlert(input: AlertInput): Promise<SmartAlert>;
  updateAlert(alertId: string, input: Partial<AlertInput>): Promise<SmartAlert>;
  removeAlert(alertId: string): Promise<void>;
  setAlertPaused(alertId: string, paused: boolean): Promise<SmartAlert>;
  queryAlertHistory(offset?: number, limit?: number): Promise<AlertHistoryResult>;
  clearAlertHistory(): Promise<{ removed: number }>;
  testAlert(alertId: string): Promise<{
    result: string;
    sent: number;
    failed: number;
    requested: number;
    failureReasons: string[];
  }>;
  listNotificationTargets(): Promise<NotificationTarget[]>;
  getSafetyStatus(): Promise<SafetyStatus>;
  triggerSafetyEvent(
    eventType: SafetyEventType,
    memberId: string,
    message?: string
  ): Promise<SafetyEvent>;
  acknowledgeSafetyEvent(eventId: string): Promise<SafetyEvent>;
  cancelSafetyEvent(eventId: string): Promise<SafetyEvent>;
  resolveSafetyEvent(eventId: string, note?: string): Promise<SafetyEvent>;
  querySafetyHistory(offset?: number, limit?: number): Promise<SafetyHistoryResult>;
  testSafetyNotification(): Promise<{
    result: string;
    sent: number;
    requested: number;
    failureReasons: string[];
  }>;
  updateSafetySettings(patch: {
    enabled?: boolean;
    contact_member_ids?: string[];
    include_location?: boolean;
    cancellation_seconds?: number;
  }): Promise<SafetyStatus>;
  updateMemberHistory(
    memberId: string,
    patch: { history_shared?: boolean; history_user_id?: string | null }
  ): Promise<void>;
}
