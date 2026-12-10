import type {
  AddFamilyMemberInput,
  EntityDiscovery,
  EntityMappingUpdate,
  FamilyLocatorAdapter,
  AlertHistoryResult,
  AlertInput,
  FamilyLocatorSnapshot,
  HaUser,
  LocationRequestResult,
  NotificationTarget,
  PlaceInput,
  SafetyEvent,
  SafetyEventType,
  SafetyHistoryResult,
  SafetyStatus,
  MemberDiagnostics,
  SavedPlace,
  SmartAlert,
  DiagnosticsExport,
  RoutingResult,
  TripExportResult,
  TripHistoryQuery,
  TripHistoryResult,
  MapSourceUpdate,
  SettingsUpdate,
} from '@/types/familyLocator';
import type { HassConnection, HomeAssistant, WebSocketEvent } from '@/types/hass';

const COMMANDS = {
  getSnapshot: 'xlab_family_locator/get_snapshot',
  subscribe: 'xlab_family_locator/subscribe',
  discoverEntities: 'xlab_family_locator/discover_entities',
  memberAdd: 'xlab_family_locator/members/add',
  memberUpdate: 'xlab_family_locator/members/update',
  memberRemove: 'xlab_family_locator/members/remove',
  memberSetSharing: 'xlab_family_locator/members/set_sharing',
  settingsUpdate: 'xlab_family_locator/settings/update',
  mapSourceUpdate: 'xlab_family_locator/map/set_source',
  memberRequestLocation: 'xlab_family_locator/members/request_location',
  memberDiagnostics: 'xlab_family_locator/members/diagnostics',
  tripsQuery: 'xlab_family_locator/trips/query',
  tripsPurge: 'xlab_family_locator/trips/purge',
  tripsRemove: 'xlab_family_locator/trips/remove',
  tripsExport: 'xlab_family_locator/trips/export',
  routingRoute: 'xlab_family_locator/routing/route',
  diagnosticsExport: 'xlab_family_locator/diagnostics/export',
  usersList: 'xlab_family_locator/users/list',
  placeAdd: 'xlab_family_locator/places/add',
  placeUpdate: 'xlab_family_locator/places/update',
  placeRemove: 'xlab_family_locator/places/remove',
  alertAdd: 'xlab_family_locator/alerts/add',
  alertUpdate: 'xlab_family_locator/alerts/update',
  alertRemove: 'xlab_family_locator/alerts/remove',
  alertSetPaused: 'xlab_family_locator/alerts/set_paused',
  alertHistory: 'xlab_family_locator/alerts/history',
  alertHistoryClear: 'xlab_family_locator/alerts/history/clear',
  alertTest: 'xlab_family_locator/alerts/test',
  notificationTargets: 'xlab_family_locator/notifications/targets',
  safetyStatus: 'xlab_family_locator/safety/status',
  safetyTrigger: 'xlab_family_locator/safety/trigger',
  safetyAck: 'xlab_family_locator/safety/ack',
  safetyCancel: 'xlab_family_locator/safety/cancel',
  safetyResolve: 'xlab_family_locator/safety/resolve',
  safetyHistory: 'xlab_family_locator/safety/history',
  safetySettings: 'xlab_family_locator/safety/settings/update',
  safetyTest: 'xlab_family_locator/safety/test',
} as const;

export type ConnectionStatus = 'connected' | 'reconnecting' | 'offline';

export class AdapterError extends Error {
  readonly code: string;

  constructor(message: string, code = 'unknown_error') {
    super(message);
    this.name = 'AdapterError';
    this.code = code;
  }
}

function normalizeError(error: unknown): AdapterError {
  if (error instanceof AdapterError) return error;
  if (typeof error === 'object' && error !== null) {
    const record = error as Record<string, unknown>;
    const code = typeof record.code === 'string' ? record.code : 'unknown_error';
    const message =
      typeof record.message === 'string'
        ? record.message
        : 'Home Assistant rejected the request';
    return new AdapterError(message, code);
  }
  return new AdapterError(String(error));
}

/**
 * Production adapter.
 *
 * Every read and write is an authenticated Home Assistant WebSocket command.
 * Subscription updates are scoped to this connection; the integration never
 * broadcasts GPS data through the global event bus.
 */
export class HomeAssistantWsAdapter implements FamilyLocatorAdapter {
  readonly origin = 'home_assistant' as const;

  private readonly connection: HassConnection;
  private readonly statusListeners = new Set<(status: ConnectionStatus) => void>();
  private readonly onReady = () => this.emitStatus('connected');
  private readonly onDisconnected = () => this.emitStatus('reconnecting');
  private readonly onReconnectError = () => this.emitStatus('offline');
  private statusAttached = false;

  constructor(private readonly hass: HomeAssistant) {
    this.connection = hass.connection;
  }

  private async call<T>(message: Record<string, unknown>): Promise<T> {
    try {
      return await this.hass.callWS<T>(message);
    } catch (error) {
      throw normalizeError(error);
    }
  }

  private attachStatus(): void {
    if (this.statusAttached) return;
    this.statusAttached = true;
    this.connection.addEventListener('ready', this.onReady);
    this.connection.addEventListener('disconnected', this.onDisconnected);
    this.connection.addEventListener('reconnect-error', this.onReconnectError);
  }

  private detachStatus(): void {
    if (!this.statusAttached) return;
    this.statusAttached = false;
    this.connection.removeEventListener('ready', this.onReady);
    this.connection.removeEventListener('disconnected', this.onDisconnected);
    this.connection.removeEventListener('reconnect-error', this.onReconnectError);
  }

  private emitStatus(status: ConnectionStatus): void {
    for (const listener of this.statusListeners) listener(status);
  }

  subscribeStatus(listener: (status: ConnectionStatus) => void): () => void {
    this.attachStatus();
    this.statusListeners.add(listener);
    return () => {
      this.statusListeners.delete(listener);
      if (this.statusListeners.size === 0) this.detachStatus();
    };
  }

  async getSnapshot(): Promise<FamilyLocatorSnapshot> {
    return this.call<FamilyLocatorSnapshot>({ type: COMMANDS.getSnapshot });
  }

  subscribe(listener: (snapshot: FamilyLocatorSnapshot) => void): () => void {
    let active = true;
    let unsubscribe: (() => Promise<void>) | null = null;

    void this.connection
      .subscribeMessage<WebSocketEvent<FamilyLocatorSnapshot>>(
        (message) => {
          if (!active || message.type !== 'event') return;
          listener(message.event);
        },
        { type: COMMANDS.subscribe }
      )
      .then((remove) => {
        if (!active) {
          void remove();
          return;
        }
        unsubscribe = remove;
        this.emitStatus('connected');
      })
      .catch(() => {
        this.emitStatus('offline');
      });

    return () => {
      active = false;
      if (unsubscribe) void unsubscribe();
      unsubscribe = null;
    };
  }

  async discoverEntities(): Promise<EntityDiscovery> {
    return this.call<EntityDiscovery>({ type: COMMANDS.discoverEntities });
  }

  async addFamilyMember(input: AddFamilyMemberInput): Promise<{ memberId: string }> {
    return this.call<{ memberId: string }>({ type: COMMANDS.memberAdd, ...input });
  }

  async updateMemberEntityMapping(
    memberId: string,
    mapping: EntityMappingUpdate
  ): Promise<void> {
    await this.call({
      type: COMMANDS.memberUpdate,
      member_id: memberId,
      ...mapping,
    });
  }

  async updateMemberSharing(memberId: string, sharingEnabled: boolean): Promise<void> {
    await this.call({
      type: COMMANDS.memberSetSharing,
      member_id: memberId,
      sharing_enabled: sharingEnabled,
    });
  }

  async removeFamilyMember(memberId: string): Promise<void> {
    await this.call({ type: COMMANDS.memberRemove, member_id: memberId });
  }

  async updateSettings(patch: SettingsUpdate): Promise<void> {
    await this.call({ type: COMMANDS.settingsUpdate, ...patch });
  }

  async updateMapSource(patch: MapSourceUpdate): Promise<void> {
    await this.call({ type: COMMANDS.mapSourceUpdate, ...patch });
  }

  async requestLocationUpdate(memberId: string): Promise<LocationRequestResult> {
    return this.call<LocationRequestResult>({
      type: COMMANDS.memberRequestLocation,
      member_id: memberId,
    });
  }

  async queryTrips(query: TripHistoryQuery): Promise<TripHistoryResult> {
    return this.call<TripHistoryResult>({
      type: COMMANDS.tripsQuery,
      member_id: query.memberId ?? null,
      start: query.start,
      end: query.end,
      offset: query.offset ?? 0,
      limit: query.limit ?? 50,
    });
  }

  async purgeMemberTrips(memberId: string): Promise<{ removed: number }> {
    return this.call<{ removed: number }>({
      type: COMMANDS.tripsPurge,
      member_id: memberId,
    });
  }

  async removeTrips(tripIds: string[]): Promise<{ removed: number }> {
    return this.call<{ removed: number }>({
      type: COMMANDS.tripsRemove,
      trip_ids: tripIds,
    });
  }

  async exportDiagnostics(): Promise<DiagnosticsExport> {
    return this.call<DiagnosticsExport>({ type: COMMANDS.diagnosticsExport });
  }

  async routeToPlace(memberId: string, placeId: string): Promise<RoutingResult> {
    return this.call<RoutingResult>({
      type: COMMANDS.routingRoute,
      member_id: memberId,
      place_id: placeId,
    });
  }

  async exportTrips(
    query: TripHistoryQuery,
    format: 'csv' | 'gpx'
  ): Promise<TripExportResult> {
    return this.call<TripExportResult>({
      type: COMMANDS.tripsExport,
      member_id: query.memberId ?? null,
      start: query.start,
      end: query.end,
      format,
    });
  }

  async listUsers(): Promise<HaUser[]> {
    const result = await this.call<{ users: HaUser[] }>({
      type: COMMANDS.usersList,
    });
    return result.users;
  }

  async getMemberDiagnostics(memberId: string): Promise<MemberDiagnostics> {
    return this.call<MemberDiagnostics>({
      type: COMMANDS.memberDiagnostics,
      member_id: memberId,
    });
  }

  async addPlace(input: PlaceInput): Promise<SavedPlace> {
    const result = await this.call<{ place: SavedPlace }>({
      type: COMMANDS.placeAdd,
      ...input,
    });
    return result.place;
  }

  async updatePlace(placeId: string, input: Partial<PlaceInput>): Promise<SavedPlace> {
    const result = await this.call<{ place: SavedPlace }>({
      type: COMMANDS.placeUpdate,
      place_id: placeId,
      ...input,
    });
    return result.place;
  }

  async removePlace(placeId: string): Promise<void> {
    await this.call({ type: COMMANDS.placeRemove, place_id: placeId });
  }

  async addAlert(input: AlertInput): Promise<SmartAlert> {
    const result = await this.call<{ alert: SmartAlert }>({
      type: COMMANDS.alertAdd,
      ...input,
    });
    return result.alert;
  }

  async updateAlert(alertId: string, input: Partial<AlertInput>): Promise<SmartAlert> {
    const result = await this.call<{ alert: SmartAlert }>({
      type: COMMANDS.alertUpdate,
      alert_id: alertId,
      ...input,
    });
    return result.alert;
  }

  async removeAlert(alertId: string): Promise<void> {
    await this.call({ type: COMMANDS.alertRemove, alert_id: alertId });
  }

  async setAlertPaused(alertId: string, paused: boolean): Promise<SmartAlert> {
    const result = await this.call<{ alert: SmartAlert }>({
      type: COMMANDS.alertSetPaused,
      alert_id: alertId,
      paused,
    });
    return result.alert;
  }

  async queryAlertHistory(offset = 0, limit = 50): Promise<AlertHistoryResult> {
    return this.call<AlertHistoryResult>({
      type: COMMANDS.alertHistory,
      offset,
      limit,
    });
  }

  async clearAlertHistory(): Promise<{ removed: number }> {
    return this.call<{ removed: number }>({ type: COMMANDS.alertHistoryClear });
  }

  async testAlert(alertId: string): Promise<{
    result: string;
    sent: number;
    failed: number;
    requested: number;
    failureReasons: string[];
  }> {
    return this.call({
      type: COMMANDS.alertTest,
      alert_id: alertId,
    });
  }

  async listNotificationTargets(): Promise<NotificationTarget[]> {
    const result = await this.call<{ targets: NotificationTarget[] }>({
      type: COMMANDS.notificationTargets,
    });
    return result.targets;
  }

  async getSafetyStatus(): Promise<SafetyStatus> {
    return this.call<SafetyStatus>({ type: COMMANDS.safetyStatus });
  }

  async triggerSafetyEvent(
    eventType: SafetyEventType,
    memberId: string,
    message = ''
  ): Promise<SafetyEvent> {
    const result = await this.call<{ event: SafetyEvent }>({
      type: COMMANDS.safetyTrigger,
      event_type: eventType,
      member_id: memberId,
      message,
    });
    return result.event;
  }

  async acknowledgeSafetyEvent(eventId: string): Promise<SafetyEvent> {
    const result = await this.call<{ event: SafetyEvent }>({
      type: COMMANDS.safetyAck,
      event_id: eventId,
    });
    return result.event;
  }

  async cancelSafetyEvent(eventId: string): Promise<SafetyEvent> {
    const result = await this.call<{ event: SafetyEvent }>({
      type: COMMANDS.safetyCancel,
      event_id: eventId,
    });
    return result.event;
  }

  async resolveSafetyEvent(eventId: string, note = ''): Promise<SafetyEvent> {
    const result = await this.call<{ event: SafetyEvent }>({
      type: COMMANDS.safetyResolve,
      event_id: eventId,
      note,
    });
    return result.event;
  }

  async querySafetyHistory(offset = 0, limit = 50): Promise<SafetyHistoryResult> {
    return this.call<SafetyHistoryResult>({
      type: COMMANDS.safetyHistory,
      offset,
      limit,
    });
  }

  async testSafetyNotification(): Promise<{
    result: string;
    sent: number;
    requested: number;
    failureReasons: string[];
  }> {
    return this.call({
      type: COMMANDS.safetyTest,
    });
  }

  async updateSafetySettings(patch: {
    enabled?: boolean;
    contact_member_ids?: string[];
    include_location?: boolean;
    cancellation_seconds?: number;
  }): Promise<SafetyStatus> {
    return this.call<SafetyStatus>({
      type: COMMANDS.safetySettings,
      ...patch,
    });
  }

  async updateMemberHistory(
    memberId: string,
    patch: { history_shared?: boolean; history_user_id?: string | null }
  ): Promise<void> {
    await this.call({ type: COMMANDS.memberUpdate, member_id: memberId, ...patch });
  }
}
