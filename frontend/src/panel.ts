import { LitElement, css, html, nothing, unsafeCSS, type TemplateResult } from 'lit';
import { customElement, property, state } from 'lit/decorators.js';

import { AdapterError, HomeAssistantWsAdapter, type ConnectionStatus } from '@/adapters/wsAdapter';
import '@/components/map/locator-map';
import { icon } from '@/components/ui/icons';
import { connectionBadge, errorBanner } from '@/components/ui/primitives';
import panelCss from '@/styles/panel.css?inline';
import type {
  AddFamilyMemberInput,
  AlertHistoryResult,
  AlertInput,
  EntityDiscovery,
  EntityMappingUpdate,
  FamilyLocatorAdapter,
  FamilyLocatorSnapshot,
  HaUser,
  MemberDiagnostics,
  NotificationTarget,
  PlaceInput,
  RoutingResult,
  SafetyEventType,
  SafetyHistoryResult,
  SafetyStatus,
  SavedPlace,
  ScreenId,
  SmartAlert,
  TripRecord,
  TripHistoryResult,
  SettingsUpdate,
  Weekday,
} from '@/types/familyLocator';
import type { HomeAssistant, PanelInfo, PanelRoute } from '@/types/hass';
import { renderAlerts } from '@/screens/alerts';
import { renderLiveDriving } from '@/screens/live-driving';
import { renderOverview } from '@/screens/overview';
import { renderPlaces } from '@/screens/places';
import { renderSafety } from '@/screens/safety';
import { renderSettings } from '@/screens/settings';
import { renderTrips } from '@/screens/trips';

const DESKTOP_TABS: Array<{ id: ScreenId; label: string }> = [
  { id: 'overview', label: 'Overview' },
  { id: 'live_driving', label: 'Live Drive' },
  { id: 'trips', label: 'Trips' },
  { id: 'alerts', label: 'Alerts' },
  { id: 'places', label: 'Places' },
  { id: 'safety', label: 'Safety' },
  { id: 'settings', label: 'Settings' },
];

const MOBILE_NAV: Array<{ id: ScreenId; label: string; iconName: Parameters<typeof icon>[0] }> = [
  { id: 'overview', label: 'Map', iconName: 'Map' },
  { id: 'trips', label: 'Trips', iconName: 'Route' },
  { id: 'alerts', label: 'Alerts', iconName: 'Bell' },
  { id: 'places', label: 'Places', iconName: 'MapPin' },
  { id: 'settings', label: 'Settings', iconName: 'Settings' },
];

function brandMark(): TemplateResult {
  return html`
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" class="shrink-0">
      <rect x="1.5" y="1.5" width="21" height="21" rx="6" fill="#0B0E12" stroke="url(#xlabGrad)" stroke-width="1.5" />
      <circle cx="12" cy="11" r="3.2" stroke="#22D3EE" stroke-width="1.8" />
      <path d="M12 14.2V18.5M7.5 11H5M19 11H16.5" stroke="#10B981" stroke-width="1.6" stroke-linecap="round" />
      <defs>
        <linearGradient id="xlabGrad" x1="2" y1="2" x2="22" y2="22" gradientUnits="userSpaceOnUse">
          <stop stop-color="#22D3EE" />
          <stop offset="1" stop-color="#10B981" />
        </linearGradient>
      </defs>
    </svg>
  `;
}

@customElement('xlab-family-locator-panel')
export class XlabFamilyLocatorPanel extends LitElement {
  static override styles = [
    unsafeCSS(panelCss),
    css`
      :host {
        display: block;
        height: 100%;
        min-height: 0;
      }
      .xlab-shell {
        height: 100%;
        min-height: calc(100dvh - var(--header-height, 56px));
      }
      @supports not (height: 100dvh) {
        .xlab-shell {
          min-height: calc(100vh - var(--header-height, 56px));
        }
      }
    `,
  ];

  @property({ attribute: false }) public hass?: HomeAssistant;
  @property({ type: Boolean }) public narrow = false;
  @property({ attribute: false }) public route?: PanelRoute;
  @property({ attribute: false }) public panel?: PanelInfo;
  @property({ attribute: false }) public adapter?: FamilyLocatorAdapter;

  @state() public snapshot: FamilyLocatorSnapshot | null = null;
  @state() public screen: ScreenId = 'overview';
  @state() public selectedMemberId: string | null = null;
  @state() public tripMemberFilter: string | null = null;
  @state() public connectionStatus: ConnectionStatus = 'reconnecting';
  @state() public loading = true;
  @state() public error: string | null = null;
  @state() public toast: { message: string; kind: 'success' | 'error' } | null = null;
  @state() public demoMode = false;

  // Overview
  @state() public overviewFocusNonce = 0;

  // Live driving
  @state() public liveFollowEnabled = true;
  @state() public liveFocusNonce = 0;
  @state() public mapFullscreen = false;
  @state() public routingResult: RoutingResult | null = null;
  @state() public routingLoading = false;
  @state() public routingError: string | null = null;

  // Trips
  @state() public tripsDateFilter: 'today' | '24h' | '3d' | '7d' | 'custom' = '7d';
  @state() public tripsMemberFilter = 'all';
  @state() public tripsSelectedId: string | null = null;
  @state() public tripsExpandedId: string | null = null;
  @state() public tripsCustomStart = new Date(Date.now() - 7 * 86_400_000).toISOString().slice(0, 10);
  @state() public tripsCustomEnd = new Date().toISOString().slice(0, 10);
  @state() public tripsFocusNonce = 0;
  @state() public tripsData: TripRecord[] = [];
  @state() public tripsLoading = false;
  @state() public tripsError: string | null = null;
  @state() public tripsMessage: string | null = null;
  @state() public tripsRecorderAvailable = true;
  @state() public tripsTotal = 0;
  @state() public tripsTruncated = false;
  @state() public tripsSource: 'recorder' | 'integration_store' = 'recorder';
  @state() public tripsAddressAvailable = false;
  @state() public tripsTotalDistance = 0;
  @state() public tripsTotalDistanceAvailable = true;
  @state() public tripsTotalRecordedDistance = 0;
  @state() public tripsTotalEstimatedDistance = 0;
  @state() public tripsTotalDistancePartial = false;
  @state() public tripsDistanceUnavailableCount = 0;
  @state() public tripsTotalDuration = 0;
  @state() public tripsLimit = 50;
  @state() public tripPlaybackId: string | null = null;
  @state() public tripPlaybackIndex = 0;
  @state() public tripPlaybackPlaying = false;
  @state() public tripPlaybackSpeed = 1;
  @state() public tripPlaybackPosition: [number, number] | null = null;
  @state() public pendingDeleteTripId: string | null = null;
  @state() public pendingDeleteVisibleTrips = false;
  @state() public tripsMenuOpen = false;

  // Places
  @state() public placesSelectedId: string | null = null;
  @state() public placesFocusNonce = 0;
  @state() public placeEditorOpen = false;
  @state() public editingPlaceId: string | null = null;
  @state() public placeName = '';
  @state() public placeLat = 0;
  @state() public placeLng = 0;
  @state() public placeRadius = 100;
  @state() public placeIcon = 'mdi:map-marker';
  @state() public placeDescription = '';
  @state() public placeError: string | null = null;
  @state() public placeSaving = false;
  @state() public placePickMode = false;
  @state() public placePositionSet = false;
  @state() public pendingRemovePlaceId: string | null = null;

  // Alerts
  @state() public alertHistory: AlertHistoryResult | null = null;
  @state() public alertHistoryLoading = false;
  @state() public alertHistoryError: string | null = null;
  @state() public alertEditorOpen = false;
  @state() public editingAlertId: string | null = null;
  @state() public alertName = '';
  @state() public alertMemberId = '';
  @state() public alertType: SmartAlert['triggerType'] = 'arrival';
  @state() public alertPlaceId = '';
  @state() public alertScheduledTime = '08:00';
  @state() public alertBatteryThreshold = 15;
  @state() public alertUnavailableMinutes = 30;
  @state() public alertSpeedThreshold = 25;
  @state() public alertStayMinutes = 60;
  @state() public alertDays: Weekday[] = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
  @state() public alertActiveStart = '';
  @state() public alertActiveEnd = '';
  @state() public alertGraceMinutes = 0;
  @state() public alertCooldownMinutes = 30;
  @state() public alertExceptionDates: string[] = [];
  @state() public alertRecipientIds: string[] = [];
  @state() public alertPaused = false;
  @state() public alertError: string | null = null;
  @state() public alertSaving = false;
  @state() public pendingRemoveAlertId: string | null = null;
  @state() public alertTestStatus: Record<string, string> = {};
  @state() public pendingClearAlertHistory = false;
  @state() public notificationTargets: NotificationTarget[] = [];
  @state() public notificationTargetsLoading = false;

  // Safety
  @state() public safetyStatus: SafetyStatus | null = null;
  @state() public safetyHistory: SafetyHistoryResult | null = null;
  @state() public safetyLoading = false;
  @state() public safetyError: string | null = null;
  @state() public safetyMemberId = '';
  @state() public safetyPendingSos = false;
  @state() public safetyHistoryLoading = false;

  // Settings / enrollment
  @state() public addMemberOpen = false;
  @state() public addMemberError: string | null = null;
  @state() public addMemberSaving = false;
  @state() public addMemberDiscovery: EntityDiscovery | null = null;
  @state() public addMemberDiscoveryLoading = false;
  @state() public addName = '';
  @state() public addRole: 'admin' | 'member' | 'dependent' = 'member';
  @state() public addPlatform: 'android' | 'ios' | 'other' = 'android';
  @state() public addModel = '';
  @state() public addTracker = '';
  @state() public addBattery = '';
  @state() public addCharging = '';
  @state() public addActivity = '';
  @state() public addSpeed = '';
  @state() public addAddress = '';
  @state() public addDeviceId = '';
  @state() public addSharing = true;
  @state() public addConsent = false;
  @state() public editingMemberId: string | null = null;
  @state() public editName = '';
  @state() public editRole: 'admin' | 'member' | 'dependent' = 'member';
  @state() public editPlatform: 'android' | 'ios' | 'other' = 'android';
  @state() public editModel = '';
  @state() public editTracker = '';
  @state() public editBattery = '';
  @state() public editCharging = '';
  @state() public editActivity = '';
  @state() public editSpeed = '';
  @state() public editAddress = '';
  @state() public editDeviceId = '';
  @state() public editError: string | null = null;
  @state() public editSaving = false;
  @state() public pendingRemoveMemberId: string | null = null;
  @state() public discovery: EntityDiscovery | null = null;
  @state() public discoveryLoading = false;
  @state() public discoveryError: string | null = null;
  @state() public requestCooldowns: Record<string, number> = {};
  @state() public haUsers: HaUser[] = [];
  @state() public memberDiagnostics: Record<string, MemberDiagnostics> = {};
  @state() public diagnosticsLoading: Record<string, boolean> = {};
  @state() public usersLoading = false;
  @state() public pendingPurgeMemberId: string | null = null;
  private tripsRequestId = 0;

  private initialized = false;
  private initializing = false;
  private unsubscribeSnapshot: (() => void) | null = null;
  private unsubscribeStatus: (() => void) | null = null;
  private toastTimer: number | null = null;
  private requestTimers: number[] = [];
  private tripPlaybackTimer: number | null = null;
  private lastHass: HomeAssistant | null = null;

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this.teardownAdapter();
    if (this.toastTimer !== null) {
      window.clearTimeout(this.toastTimer);
      this.toastTimer = null;
    }
    for (const timer of this.requestTimers) window.clearTimeout(timer);
    this.requestTimers = [];
    this.stopTripPlayback();
  }

  protected override willUpdate(changed: Map<string, unknown>): void {
    if (changed.has('hass') && this.hass && this.hass !== this.lastHass) {
      this.lastHass = this.hass;
      void this.initializeAdapter();
    }
    if (changed.has('adapter') && this.adapter && !this.initialized) {
      void this.initializeAdapter();
    }
  }

  private async initializeAdapter(): Promise<void> {
    if (this.initialized || this.initializing) return;
    if (!this.adapter && !this.hass) return;
    this.initializing = true;
    this.loading = true;
    this.error = null;

    try {
      if (!this.adapter) {
        if (!this.hass) return;
        this.adapter = new HomeAssistantWsAdapter(this.hass);
      }
      const adapter = this.adapter;
      this.demoMode = adapter.origin === 'demo';
      this.unsubscribeSnapshot = adapter.subscribe((snapshot) => this.applySnapshot(snapshot));
      this.unsubscribeStatus = adapter.subscribeStatus?.((status) => {
        const wasDisconnected = this.connectionStatus !== 'connected';
        this.connectionStatus = status;
        if (status === 'connected' && wasDisconnected) {
          void this.refreshSnapshot();
        }
      }) ?? null;
      this.initialized = true;
      await this.refreshSnapshot();
    } catch (error) {
      this.error = this.errorMessage(error);
      this.loading = false;
    } finally {
      this.initializing = false;
    }
  }

  private teardownAdapter(): void {
    this.unsubscribeSnapshot?.();
    this.unsubscribeSnapshot = null;
    this.unsubscribeStatus?.();
    this.unsubscribeStatus = null;
    this.initialized = false;
  }

  private errorMessage(error: unknown): string {
    if (error instanceof AdapterError) {
      if (error.code === 'unauthorized') {
        return 'You are not authorized to view family locations. Ask a Home Assistant administrator to grant access.';
      }
      if (error.code === 'not_found' || error.code === 'not_loaded') {
        return 'xLab Family Locator is not configured or is currently unloaded. Open Settings → Devices & services to finish setup.';
      }
      return error.message;
    }
    return error instanceof Error ? error.message : 'Unable to reach Home Assistant.';
  }

  public async refreshSnapshot(): Promise<void> {
    if (!this.adapter || !this.initialized) return;
    try {
      this.applySnapshot(await this.adapter.getSnapshot());
    } catch (error) {
      this.error = this.errorMessage(error);
      this.loading = false;
    }
  }

  private applySnapshot(snapshot: FamilyLocatorSnapshot): void {
    this.snapshot = snapshot;
    this.loading = false;
    this.error = null;
    this.connectionStatus = 'connected';
    const memberExists = snapshot.members.some(
      (member) => member.id === this.selectedMemberId
    );
    if (!memberExists) {
      const firstLocated = snapshot.members.find((member) => member.location);
      this.selectedMemberId = firstLocated?.id ?? snapshot.members[0]?.id ?? null;
    }
    if (
      this.placesSelectedId &&
      !snapshot.places.some((place) => place.id === this.placesSelectedId)
    ) {
      this.placesSelectedId = snapshot.places[0]?.id ?? null;
    }
    if (!this.placesSelectedId && snapshot.places.length > 0) {
      this.placesSelectedId = snapshot.places[0]?.id ?? null;
    }
    if (this.screen === 'trips' && snapshot.trips.length > 0) {
      const liveTrips = snapshot.trips.filter(
        (trip) =>
          this.tripsMemberFilter === 'all' || trip.memberId === this.tripsMemberFilter
      );
      const liveIds = new Set(liveTrips.map((trip) => trip.id));
      this.tripsData = [
        ...liveTrips,
        ...this.tripsData.filter((trip) => !liveIds.has(trip.id)),
      ];
      this.tripsTotal = Math.max(this.tripsTotal, this.tripsData.length);
      if (liveIds.has(this.tripsSelectedId ?? '')) this.tripsFocusNonce += 1;
    }
  }

  public retry(): void {
    this.teardownAdapter();
    void this.initializeAdapter();
  }

  public showToast(message: string, kind: 'success' | 'error' = 'success'): void {
    this.toast = { message, kind };
    if (this.toastTimer !== null) window.clearTimeout(this.toastTimer);
    this.toastTimer = window.setTimeout(() => {
      this.toast = null;
      this.toastTimer = null;
    }, 3200);
  }

  public navigate(screen: ScreenId): void {
    if (screen !== 'trips' && this.tripPlaybackId) this.stopTripPlayback();
    this.screen = screen;
    if (screen === 'trips') {
      this.tripMemberFilter = null;
      this.tripsMemberFilter = 'all';
      void this.loadTrips();
    }
    if (screen === 'alerts') {
      void this.loadAlertHistory();
    }
    if (screen === 'safety') {
      void this.loadSafety();
    }
    if (screen === 'settings') {
      void this.loadDiscovery();
      void this.loadUsers();
    }
  }

  public openMemberTrips(memberId: string): void {
    this.tripMemberFilter = memberId;
    this.tripsMemberFilter = memberId;
    this.tripsSelectedId = null;
    this.tripsExpandedId = null;
    this.screen = 'trips';
    void this.loadTrips();
  }

  private tripRange(): { start: string; end: string } {
    const end = new Date();
    let start: Date;
    if (this.tripsDateFilter === 'today') {
      start = new Date();
      start.setHours(0, 0, 0, 0);
    } else if (this.tripsDateFilter === '24h') {
      start = new Date(end.getTime() - 24 * 3_600_000);
    } else if (this.tripsDateFilter === '3d') {
      start = new Date(end.getTime() - 3 * 86_400_000);
    } else if (this.tripsDateFilter === '7d') {
      start = new Date(end.getTime() - 7 * 86_400_000);
    } else {
      start = new Date(`${this.tripsCustomStart}T00:00:00`);
      end.setTime(new Date(`${this.tripsCustomEnd}T23:59:59`).getTime());
    }
    return { start: start.toISOString(), end: end.toISOString() };
  }

  public async loadTrips(append = false): Promise<void> {
    if (!this.adapter || !this.snapshot) return;
    const requestId = ++this.tripsRequestId;
    this.tripsLoading = true;
    this.tripsError = null;
    const range = this.tripRange();
    try {
      const result: TripHistoryResult = await this.adapter.queryTrips({
        memberId: this.tripsMemberFilter === 'all' ? null : this.tripsMemberFilter,
        start: range.start,
        end: range.end,
        offset: append ? this.tripsData.length : 0,
        limit: this.tripsLimit,
      });
      if (requestId !== this.tripsRequestId) return;
      this.tripsData = append ? [...this.tripsData, ...result.trips] : result.trips;
      this.tripsTotal = result.total;
      this.tripsTotalDistance = result.totalDistanceMiles;
      this.tripsTotalDistanceAvailable = result.totalDistanceAvailable;
      this.tripsTotalRecordedDistance = result.totalRecordedDistanceMiles;
      this.tripsTotalEstimatedDistance = result.totalEstimatedDistanceMiles;
      this.tripsTotalDistancePartial = result.totalDistancePartial;
      this.tripsDistanceUnavailableCount = result.distanceUnavailableTripCount;
      this.tripsTotalDuration = result.totalDurationMinutes;
      this.tripsMessage = result.message;
      this.tripsRecorderAvailable = result.recorderAvailable;
      this.tripsTruncated = result.truncated;
      this.tripsSource = result.source;
      this.tripsAddressAvailable = result.addressAvailable;
      if (
        !this.tripsData.some((trip) => trip.id === this.tripsSelectedId)
      ) {
        this.tripsSelectedId = this.tripsData[0]?.id ?? null;
        this.tripsExpandedId = this.tripsData[0]?.id ?? null;
      }
      this.tripsFocusNonce += 1;
    } catch (error) {
      if (requestId === this.tripsRequestId) {
        this.tripsError = this.errorMessage(error);
        this.tripsData = [];
      }
    } finally {
      if (requestId === this.tripsRequestId) this.tripsLoading = false;
    }
  }

  public selectTrip(tripId: string): void {
    this.tripsSelectedId = tripId;
    this.tripsExpandedId = this.tripsExpandedId === tripId ? null : tripId;
    this.tripsFocusNonce += 1;
  }

  public async loadAlertHistory(append = false): Promise<void> {
    if (!this.adapter || !this.snapshot?.viewer.canConfigure || this.alertHistoryLoading) {
      return;
    }
    this.alertHistoryLoading = true;
    this.alertHistoryError = null;
    try {
      const result = await this.adapter.queryAlertHistory(
        append ? this.alertHistory?.events.length ?? 0 : 0,
        50
      );
      this.alertHistory =
        append && this.alertHistory
          ? {
              ...result,
              events: [...this.alertHistory.events, ...result.events],
              total: result.total,
            }
          : result;
    } catch (error) {
      this.alertHistoryError = this.errorMessage(error);
    } finally {
      this.alertHistoryLoading = false;
    }
  }

  public async loadNotificationTargets(): Promise<void> {
    if (!this.adapter || this.notificationTargetsLoading || this.notificationTargets.length) {
      return;
    }
    this.notificationTargetsLoading = true;
    try {
      this.notificationTargets = await this.adapter.listNotificationTargets();
    } catch {
      this.notificationTargets = [];
    } finally {
      this.notificationTargetsLoading = false;
    }
  }

  public openAlertEditor(alert?: SmartAlert, placeId?: string): void {
    if (!this.snapshot) return;
    this.alertEditorOpen = true;
    this.alertError = null;
    this.editingAlertId = alert?.id ?? null;
    const firstMember = this.snapshot.members[0];
    this.alertName = alert?.name ?? '';
    this.alertMemberId = alert?.memberId ?? firstMember?.id ?? '';
    this.alertType = alert?.triggerType ?? 'arrival';
    this.alertPlaceId = alert?.placeId ?? placeId ?? this.snapshot.places[0]?.id ?? '';
    this.alertScheduledTime = alert?.scheduledTime ?? '08:00';
    this.alertBatteryThreshold = alert?.batteryThreshold ?? 15;
    this.alertUnavailableMinutes = alert?.unavailableMinutes ?? 30;
    this.alertSpeedThreshold = alert?.speedThresholdMph ?? 25;
    this.alertStayMinutes = alert?.stayMinutes ?? 60;
    this.alertDays = alert ? [...alert.days] : ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
    this.alertActiveStart = alert?.activeStart ?? '';
    this.alertActiveEnd = alert?.activeEnd ?? '';
    this.alertGraceMinutes = alert?.graceMinutes ?? 0;
    this.alertCooldownMinutes = alert?.cooldownMinutes ?? 30;
    this.alertExceptionDates = alert ? [...alert.exceptionDates] : [];
    this.alertRecipientIds = alert ? [...alert.recipientMemberIds] : this.alertMemberId ? [this.alertMemberId] : [];
    this.alertPaused = alert?.paused ?? false;
    void this.loadNotificationTargets();
  }

  public closeAlertEditor(): void {
    this.alertEditorOpen = false;
    this.editingAlertId = null;
    this.alertError = null;
  }

  private alertPayload(): AlertInput {
    const placeTypes = ['arrival', 'departure', 'scheduled_arrival', 'scheduled_departure'];
    const locationTypes = ['location_unavailable', 'location_restored'];
    return {
      name: this.alertName.trim(),
      member_id: this.alertMemberId,
      alert_type: this.alertType,
      place_id: placeTypes.includes(this.alertType) ? this.alertPlaceId || null : null,
      scheduled_time: ['scheduled_arrival', 'scheduled_departure'].includes(this.alertType)
        ? this.alertScheduledTime
        : null,
      battery_threshold: this.alertType === 'low_battery' ? Number(this.alertBatteryThreshold) : null,
      unavailable_minutes: locationTypes.includes(this.alertType)
        ? Number(this.alertUnavailableMinutes)
        : null,
      speed_threshold_mph:
        this.alertType === 'speed_threshold' ? Number(this.alertSpeedThreshold) : null,
      stay_minutes:
        this.alertType === 'extended_stay' ? Number(this.alertStayMinutes) : null,
      days: this.alertDays,
      active_start: this.alertActiveStart || null,
      active_end: this.alertActiveEnd || null,
      grace_minutes: Number(this.alertGraceMinutes) || 0,
      cooldown_minutes: Number(this.alertCooldownMinutes) || 0,
      exception_dates: this.alertExceptionDates,
      recipient_member_ids: this.alertRecipientIds,
    };
  }

  public async saveAlert(): Promise<void> {
    if (!this.adapter || this.alertSaving) return;
    if (!this.alertName.trim()) {
      this.alertError = 'Alert name is required.';
      return;
    }
    if (!this.alertMemberId) {
      this.alertError = 'Select a family member.';
      return;
    }
    if (this.alertRecipientIds.length === 0) {
      this.alertError = 'Select at least one notification recipient.';
      return;
    }
    this.alertSaving = true;
    this.alertError = null;
    try {
      if (this.editingAlertId) {
        await this.adapter.updateAlert(this.editingAlertId, this.alertPayload());
      } else {
        await this.adapter.addAlert(this.alertPayload());
      }
      this.showToast('Alert saved');
      this.closeAlertEditor();
      await this.loadAlertHistory();
    } catch (error) {
      this.alertError = this.errorMessage(error);
    } finally {
      this.alertSaving = false;
    }
  }

  public async toggleAlertPaused(alert: SmartAlert): Promise<void> {
    if (!this.adapter) return;
    try {
      await this.adapter.setAlertPaused(alert.id, !alert.paused);
      this.showToast(alert.paused ? 'Alert resumed' : 'Alert paused');
      await this.loadAlertHistory();
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async removeAlert(alertId: string): Promise<void> {
    if (!this.adapter) return;
    try {
      await this.adapter.removeAlert(alertId);
      this.pendingRemoveAlertId = null;
      this.showToast('Alert deleted');
      await this.loadAlertHistory();
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async testAlert(alertId: string): Promise<void> {
    if (!this.adapter) return;
    this.alertTestStatus = {
      ...this.alertTestStatus,
      [alertId]: 'Sending test notification…',
    };
    try {
      const result = await this.adapter.testAlert(alertId);
      const reason = result.failureReasons.length
        ? ` · ${result.failureReasons.join('; ')}`
        : '';
      const status = `${result.result} · ${result.sent}/${result.requested} sent to service${reason}`;
      this.alertTestStatus = { ...this.alertTestStatus, [alertId]: status };
      this.showToast(
        result.result === 'sent' ? 'Test notification sent to service' : status,
        result.result === 'failed' ? 'error' : 'success'
      );
    } catch (error) {
      const message = this.errorMessage(error);
      this.alertTestStatus = { ...this.alertTestStatus, [alertId]: message };
      this.showToast(message, 'error');
    }
  }

  public async clearAlertHistory(): Promise<void> {
    if (!this.adapter) return;
    try {
      const result = await this.adapter.clearAlertHistory();
      this.pendingClearAlertHistory = false;
      this.showToast(`${result.removed} alert history entries cleared`);
      await this.loadAlertHistory();
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public toggleAlertDay(day: Weekday): void {
    this.alertDays = this.alertDays.includes(day)
      ? this.alertDays.filter((item) => item !== day)
      : [...this.alertDays, day];
  }

  public toggleAlertRecipient(memberId: string): void {
    this.alertRecipientIds = this.alertRecipientIds.includes(memberId)
      ? this.alertRecipientIds.filter((item) => item !== memberId)
      : [...this.alertRecipientIds, memberId];
  }

  public openPlaceEditor(place?: SavedPlace): void {
    if (!this.snapshot) return;
    this.placeEditorOpen = true;
    this.placeError = null;
    this.pendingRemovePlaceId = null;
    this.editingPlaceId = place?.source === 'custom' ? place.id : null;
    this.placeName = place?.source === 'custom' ? place.name : '';
    this.placeLat = place?.source === 'custom' ? place.lat : this.snapshot.members.find((m) => m.location)?.location?.lat ?? 0;
    this.placeLng = place?.source === 'custom' ? place.lng : this.snapshot.members.find((m) => m.location)?.location?.lng ?? 0;
    this.placeRadius = place?.radiusMeters ?? 100;
    this.placeIcon = place?.icon ?? 'mdi:map-marker';
    this.placeDescription = place?.description ?? '';
    this.placePositionSet = Boolean(place?.source === 'custom' || this.snapshot.members.find((m) => m.location)?.location);
    this.placePickMode = true;
  }

  public closePlaceEditor(): void {
    this.placeEditorOpen = false;
    this.editingPlaceId = null;
    this.placeError = null;
    this.placePickMode = false;
    this.placePositionSet = false;
  }

  public pickPlaceOnMap(lng: number, lat: number): void {
    if (!this.placeEditorOpen) return;
    this.placeLng = Number(lng.toFixed(6));
    this.placeLat = Number(lat.toFixed(6));
    this.placePositionSet = true;
    this.showToast('Map pin set for new place');
  }

  public async savePlace(): Promise<void> {
    if (!this.adapter || this.placeSaving) return;
    if (!this.placeName.trim()) {
      this.placeError = 'Place name is required.';
      return;
    }
    if (!this.placePositionSet) {
      this.placeError = 'Choose a map position for this place.';
      return;
    }
    this.placeSaving = true;
    this.placeError = null;
    const payload: PlaceInput = {
      name: this.placeName.trim(),
      lat: this.placeLat,
      lng: this.placeLng,
      radius_meters: Number(this.placeRadius),
      icon: this.placeIcon,
      description: this.placeDescription.trim(),
    };
    try {
      if (this.editingPlaceId) {
        await this.adapter.updatePlace(this.editingPlaceId, payload);
      } else {
        const place = await this.adapter.addPlace(payload);
        this.placesSelectedId = place.id;
      }
      this.showToast('Place saved');
      this.closePlaceEditor();
    } catch (error) {
      this.placeError = this.errorMessage(error);
    } finally {
      this.placeSaving = false;
    }
  }

  public async removePlace(placeId: string): Promise<void> {
    if (!this.adapter) return;
    try {
      await this.adapter.removePlace(placeId);
      this.pendingRemovePlaceId = null;
      this.showToast('Custom place deleted');
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  private playbackTrip(): TripRecord | null {
    return this.tripsData.find((trip) => trip.id === this.tripPlaybackId) ?? null;
  }

  public startTripPlayback(tripId: string): void {
    const trip = this.tripsData.find((item) => item.id === tripId);
    if (!trip || trip.routePoints.length === 0) return;
    this.stopTripPlayback();
    this.tripsSelectedId = tripId;
    this.tripPlaybackId = tripId;
    this.tripPlaybackIndex = 0;
    this.tripPlaybackPosition = trip.routePoints[0] ?? null;
    this.tripPlaybackPlaying = true;
    this.tripsFocusNonce += 1;
    this.scheduleTripPlayback();
  }

  public toggleTripPlayback(): void {
    if (!this.tripPlaybackId) return;
    this.tripPlaybackPlaying = !this.tripPlaybackPlaying;
    if (this.tripPlaybackPlaying) this.scheduleTripPlayback();
    else this.clearTripPlaybackTimer();
  }

  public stopTripPlayback(): void {
    this.clearTripPlaybackTimer();
    this.tripPlaybackId = null;
    this.tripPlaybackPosition = null;
    this.tripPlaybackPlaying = false;
    this.tripPlaybackIndex = 0;
  }

  public seekTripPlayback(index: number): void {
    const trip = this.playbackTrip();
    if (!trip) return;
    const clamped = Math.max(0, Math.min(index, trip.routePoints.length - 1));
    this.tripPlaybackIndex = clamped;
    this.tripPlaybackPosition = trip.routePoints[clamped] ?? null;
  }

  public setTripPlaybackSpeed(speed: number): void {
    this.tripPlaybackSpeed = speed;
    if (this.tripPlaybackPlaying) {
      this.clearTripPlaybackTimer();
      this.scheduleTripPlayback();
    }
  }

  private clearTripPlaybackTimer(): void {
    if (this.tripPlaybackTimer !== null) {
      window.clearInterval(this.tripPlaybackTimer);
      this.tripPlaybackTimer = null;
    }
  }

  private scheduleTripPlayback(): void {
    this.clearTripPlaybackTimer();
    const trip = this.playbackTrip();
    if (!trip) return;
    const delay = Math.max(120, Math.round(900 / this.tripPlaybackSpeed));
    this.tripPlaybackTimer = window.setInterval(() => {
      const current = this.playbackTrip();
      if (!current) {
        this.stopTripPlayback();
        return;
      }
      const next = this.tripPlaybackIndex + 1;
      if (next >= current.routePoints.length) {
        this.tripPlaybackIndex = Math.max(0, current.routePoints.length - 1);
        this.tripPlaybackPosition =
          current.routePoints[this.tripPlaybackIndex] ?? null;
        this.tripPlaybackPlaying = false;
        this.clearTripPlaybackTimer();
        return;
      }
      this.seekTripPlayback(next);
    }, delay);
  }

  public async removeTrip(tripId: string): Promise<void> {
    if (!this.adapter) return;
    try {
      const result = await this.adapter.removeTrips([tripId]);
      this.tripsData = this.tripsData.filter((trip) => trip.id !== tripId);
      this.tripsTotal = Math.max(0, this.tripsTotal - result.removed);
      if (this.tripsSelectedId === tripId) this.tripsSelectedId = null;
      if (this.tripPlaybackId === tripId) this.stopTripPlayback();
      this.pendingDeleteTripId = null;
      this.showToast(`${result.removed} trip record(s) deleted`);
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async removeVisibleTrips(): Promise<void> {
    if (!this.adapter) return;
    const ids = this.tripsData.map((trip) => trip.id);
    if (ids.length === 0) return;
    try {
      const result = await this.adapter.removeTrips(ids);
      this.tripsData = [];
      this.tripsTotal = Math.max(0, this.tripsTotal - result.removed);
      this.tripsSelectedId = null;
      this.tripsExpandedId = null;
      this.pendingDeleteVisibleTrips = false;
      this.stopTripPlayback();
      this.showToast(`${result.removed} trip record(s) deleted`);
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async exportTrips(format: 'csv' | 'gpx'): Promise<void> {
    if (!this.adapter) return;
    const range = this.tripRange();
    try {
      const result = await this.adapter.exportTrips(
        {
          memberId: this.tripsMemberFilter === 'all' ? null : this.tripsMemberFilter,
          start: range.start,
          end: range.end,
        },
        format
      );
      const blob = new Blob([result.content], { type: result.mime });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = result.filename;
      anchor.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1500);
      this.showToast(`${result.tripCount} trip(s) exported locally`);
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async loadUsers(): Promise<void> {
    if (!this.adapter || !this.snapshot?.viewer.canConfigure || this.usersLoading) return;
    if (this.haUsers.length > 0) return;
    this.usersLoading = true;
    try {
      this.haUsers = await this.adapter.listUsers();
    } catch {
      this.haUsers = [];
    } finally {
      this.usersLoading = false;
    }
  }

  public async loadMemberDiagnostics(memberId: string): Promise<void> {
    if (!this.adapter || this.diagnosticsLoading[memberId]) return;
    this.diagnosticsLoading = { ...this.diagnosticsLoading, [memberId]: true };
    try {
      const result = await this.adapter.getMemberDiagnostics(memberId);
      this.memberDiagnostics = { ...this.memberDiagnostics, [memberId]: result };
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    } finally {
      this.diagnosticsLoading = { ...this.diagnosticsLoading, [memberId]: false };
    }
  }

  public async updateMemberHistory(
    memberId: string,
    patch: { history_shared?: boolean; history_user_id?: string | null }
  ): Promise<void> {
    if (!this.adapter) return;
    try {
      await this.adapter.updateMemberHistory(memberId, patch);
      this.showToast('Trip history permissions updated');
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async purgeMemberTrips(memberId: string): Promise<void> {
    if (!this.adapter) return;
    try {
      const result = await this.adapter.purgeMemberTrips(memberId);
      this.tripsData = this.tripsData.filter((trip) => trip.memberId !== memberId);
      this.pendingPurgeMemberId = null;
      this.showToast(`${result.removed} integration-owned trip record(s) removed`);
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public openLiveDriving(memberId: string): void {
    this.selectedMemberId = memberId;
    this.liveFocusNonce += 1;
    this.screen = 'live_driving';
  }

  public async exportDiagnostics(): Promise<void> {
    if (!this.adapter) return;
    try {
      const result = await this.adapter.exportDiagnostics();
      const blob = new Blob([result.content], { type: result.mime });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = result.filename;
      anchor.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1500);
      this.showToast('Privacy-safe diagnostics exported locally');
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async routeToPlace(memberId: string, placeId: string): Promise<void> {
    if (!this.adapter) return;
    this.routingLoading = true;
    this.routingError = null;
    try {
      this.routingResult = await this.adapter.routeToPlace(memberId, placeId);
    } catch (error) {
      this.routingError = this.errorMessage(error);
      this.routingResult = null;
      this.showToast(this.routingError, 'error');
    } finally {
      this.routingLoading = false;
    }
  }

  public clearRoute(): void {
    this.routingResult = null;
    this.routingError = null;
  }

  public toggleMapFullscreen(): void {
    this.mapFullscreen = !this.mapFullscreen;
  }

  public selectMember(memberId: string): void {
    this.selectedMemberId = memberId || null;
  }

  public focusOverview(memberId: string | null, placeId: string | null = null): void {
    if (memberId !== null) this.selectedMemberId = memberId;
    if (placeId !== null) this.placesSelectedId = placeId;
    this.overviewFocusNonce += 1;
  }

  public requestCooldownRemaining(memberId: string): number {
    const until = this.requestCooldowns[memberId] ?? 0;
    return Math.max(0, Math.ceil((until - Date.now()) / 1000));
  }

  public async requestLocationUpdate(memberId: string): Promise<void> {
    if (!this.adapter) return;
    const remaining = this.requestCooldownRemaining(memberId);
    if (remaining > 0) {
      this.showToast(`Location update already requested. Try again in ${remaining}s.`, 'error');
      return;
    }
    try {
      const result = await this.adapter.requestLocationUpdate(memberId);
      this.requestCooldowns = {
        ...this.requestCooldowns,
        [memberId]: Date.now() + result.retryAfterSeconds * 1000,
      };
      this.showToast('Location update requested. Waiting for the device to report.');
      const timer = window.setTimeout(() => {
        const next = { ...this.requestCooldowns };
        delete next[memberId];
        this.requestCooldowns = next;
      }, result.retryAfterSeconds * 1000);
      this.requestTimers.push(timer);
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async updateMapSource(
    source: 'amoled' | 'openfreemap_dark' | 'openfreemap_light' | 'local_tiles',
    externalTilesConsent: boolean,
    tileUrl?: string,
    attribution?: string
  ): Promise<void> {
    if (!this.adapter || !this.snapshot) return;
    try {
      await this.adapter.updateMapSource({
        map_source: source,
        map_tile_url: tileUrl ?? this.snapshot.settings.mapTileUrl,
        map_attribution: attribution ?? this.snapshot.settings.mapAttribution,
        external_tiles_consent: externalTilesConsent,
      });
      this.showToast(
        source === 'amoled'
          ? 'Offline AMOLED map enabled'
          : `${source === 'openfreemap_dark' ? 'OpenFreeMap Dark' : source === 'openfreemap_light' ? 'OpenFreeMap Light' : 'Self-hosted tiles'} enabled`
      );
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async updateSettings(patch: SettingsUpdate): Promise<void> {
    if (!this.adapter) return;
    try {
      await this.adapter.updateSettings(patch);
      this.showToast('Settings updated');
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async updateMemberSharing(memberId: string, enabled: boolean): Promise<void> {
    if (!this.adapter) return;
    try {
      await this.adapter.updateMemberSharing(memberId, enabled);
      this.showToast(enabled ? 'Location sharing resumed' : 'Location sharing paused');
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async removeMember(memberId: string): Promise<void> {
    if (!this.adapter) return;
    try {
      await this.adapter.removeFamilyMember(memberId);
      this.pendingRemoveMemberId = null;
      this.showToast('Member removed');
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async loadSafety(): Promise<void> {
    if (!this.adapter || !this.snapshot?.viewer.canConfigure || this.safetyLoading) {
      return;
    }
    this.safetyLoading = true;
    this.safetyError = null;
    if (!this.safetyMemberId && this.snapshot.members[0]) {
      this.safetyMemberId = this.snapshot.members[0].id;
    }
    try {
      const [status, history] = await Promise.all([
        this.adapter.getSafetyStatus(),
        this.adapter.querySafetyHistory(0, 50),
      ]);
      this.safetyStatus = status;
      this.safetyHistory = history;
    } catch (error) {
      this.safetyError = this.errorMessage(error);
    } finally {
      this.safetyLoading = false;
    }
  }

  public async updateSafetySettings(patch: {
    enabled?: boolean;
    contact_member_ids?: string[];
    include_location?: boolean;
    cancellation_seconds?: number;
  }): Promise<void> {
    if (!this.adapter) return;
    try {
      this.safetyStatus = await this.adapter.updateSafetySettings(patch);
      this.showToast('Safety settings updated');
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async testSafetyNotification(): Promise<void> {
    if (!this.adapter) return;
    try {
      const result = await this.adapter.testSafetyNotification();
      const reasons = result.failureReasons.length
        ? `: ${result.failureReasons.join('; ')}`
        : '';
      this.showToast(
        `${result.result} · ${result.sent}/${result.requested} sent to service${reasons}`,
        result.result === 'failed' ? 'error' : 'success'
      );
      await this.loadSafety();
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public toggleSafetyContact(memberId: string): void {
    const contacts = this.safetyStatus?.settings.contactMemberIds ?? [];
    void this.updateSafetySettings({
      contact_member_ids: contacts.includes(memberId)
        ? contacts.filter((item) => item !== memberId)
        : [...contacts, memberId],
    });
  }

  public async triggerSafety(eventType: SafetyEventType, message = ''): Promise<void> {
    if (!this.adapter || !this.safetyMemberId) return;
    try {
      const event = await this.adapter.triggerSafetyEvent(
        eventType,
        this.safetyMemberId,
        message
      );
      this.safetyPendingSos = false;
      this.showToast(
        event.notificationResult === 'failed'
          ? event.failureReason ?? 'Safety notification failed'
          : `Safety event sent to service (${event.notificationResult})`,
        event.notificationResult === 'failed' ? 'error' : 'success'
      );
      await this.loadSafety();
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async acknowledgeSafety(eventId: string): Promise<void> {
    if (!this.adapter) return;
    try {
      await this.adapter.acknowledgeSafetyEvent(eventId);
      this.showToast('Safety alert acknowledged');
      await this.loadSafety();
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async cancelSafety(eventId: string): Promise<void> {
    if (!this.adapter) return;
    try {
      await this.adapter.cancelSafetyEvent(eventId);
      this.showToast('Safety event cancelled');
      await this.loadSafety();
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async resolveSafety(eventId: string): Promise<void> {
    if (!this.adapter) return;
    try {
      await this.adapter.resolveSafetyEvent(eventId, 'Resolved from Safety Center');
      this.showToast('Safety event resolved');
      await this.loadSafety();
    } catch (error) {
      this.showToast(this.errorMessage(error), 'error');
    }
  }

  public async loadDiscovery(force = false): Promise<void> {
    if (!this.adapter || !this.snapshot?.viewer.canConfigure) return;
    if (this.discoveryLoading) return;
    if (this.discovery && !force) return;
    this.discoveryLoading = true;
    this.discoveryError = null;
    try {
      this.discovery = await this.adapter.discoverEntities();
    } catch (error) {
      this.discoveryError = this.errorMessage(error);
    } finally {
      this.discoveryLoading = false;
    }
  }

  public async loadAddMemberDiscovery(): Promise<void> {
    if (!this.snapshot?.viewer.canConfigure) return;
    if (this.addMemberOpen) {
      this.addMemberOpen = false;
      return;
    }
    this.addMemberOpen = true;
    this.addMemberError = null;
    this.addDeviceId = '';
    this.addMemberDiscovery = null;
    this.addMemberDiscoveryLoading = true;
    if (!this.adapter) return;
    try {
      this.addMemberDiscovery = await this.adapter.discoverEntities();
    } catch (error) {
      this.addMemberError = this.errorMessage(error);
    } finally {
      this.addMemberDiscoveryLoading = false;
    }
  }

  public selectNativeDevice(device: {
    deviceId: string;
    name: string;
    platform: 'android' | 'ios' | 'other';
    model: string | null;
    trackerEntityId: string | null;
    batteryEntityId: string | null;
    chargingEntityId: string | null;
    activityEntityId: string | null;
    speedEntityId: string | null;
    addressEntityId: string | null;
    mappedMemberId: string | null;
    enrollable: boolean;
  }): void {
    if (device.mappedMemberId || !device.enrollable) return;
    this.addDeviceId = device.deviceId;
    this.addTracker = device.trackerEntityId ?? '';
    this.addBattery = device.batteryEntityId ?? '';
    this.addCharging = device.chargingEntityId ?? '';
    this.addActivity = device.activityEntityId ?? '';
    this.addSpeed = device.speedEntityId ?? '';
    this.addAddress = device.addressEntityId ?? '';
    this.addPlatform = device.platform;
    if (device.model) this.addModel = device.model;
    if (!this.addName.trim()) this.addName = device.name;
  }

  public async submitAddMember(): Promise<void> {
    if (!this.adapter || this.addMemberSaving) return;
    if (!this.addName.trim()) {
      this.addMemberError = 'Enter a display name.';
      return;
    }
    if (!this.addDeviceId) {
      this.addMemberError = 'Select a native Home Assistant Companion device.';
      return;
    }
    if (!this.addTracker) {
      this.addMemberError = 'The selected Companion device has no device tracker entity.';
      return;
    }
    if (!this.addConsent) {
      this.addMemberError = 'Explicit participant consent is required before enrollment.';
      return;
    }
    this.addMemberSaving = true;
    this.addMemberError = null;
    const input: AddFamilyMemberInput = {
      name: this.addName.trim(),
      role: this.addRole,
      platform: this.addPlatform,
      device_model: this.addModel.trim(),
      tracker_entity_id: this.addTracker,
      battery_entity_id: this.addBattery || null,
      charging_entity_id: this.addCharging || null,
      activity_entity_id: this.addActivity || null,
      speed_entity_id: this.addSpeed || null,
      address_entity_id: this.addAddress || null,
      device_id: this.addDeviceId || null,
      sharing_enabled: this.addSharing,
      consent_given: true,
    };
    try {
      await this.adapter.addFamilyMember(input);
      this.addMemberOpen = false;
      this.addName = '';
      this.addTracker = '';
      this.addBattery = '';
      this.addCharging = '';
      this.addActivity = '';
      this.addSpeed = '';
      this.addAddress = '';
      this.addDeviceId = '';
      this.addConsent = false;
      this.addModel = '';
      this.showToast('Family member enrolled');
    } catch (error) {
      this.addMemberError = this.errorMessage(error);
    } finally {
      this.addMemberSaving = false;
    }
  }

  public startEditMember(memberId: string): void {
    const member = this.snapshot?.members.find((item) => item.id === memberId);
    if (!member) return;
    this.editingMemberId = memberId;
    this.editName = member.name;
    this.editRole = member.role;
    this.editPlatform = member.platform;
    this.editModel = member.deviceModel;
    this.editTracker = member.trackerEntityId;
    this.editBattery = member.batteryEntityId ?? '';
    this.editCharging = member.chargingEntityId ?? '';
    this.editActivity = member.activityEntityId ?? '';
    this.editSpeed = member.speedEntityId ?? '';
    this.editAddress = member.addressEntityId ?? '';
    this.editDeviceId = member.deviceId ?? '';
    this.editError = null;
    void this.loadDiscovery();
  }

  public async saveMemberMapping(): Promise<void> {
    if (!this.adapter || !this.editingMemberId || this.editSaving) return;
    if (!this.editTracker) {
      this.editError = 'A tracker entity is required.';
      return;
    }
    this.editSaving = true;
    this.editError = null;
    const mapping: EntityMappingUpdate = {
      name: this.editName.trim(),
      role: this.editRole,
      platform: this.editPlatform,
      device_model: this.editModel.trim(),
      tracker_entity_id: this.editTracker,
      battery_entity_id: this.editBattery || null,
      charging_entity_id: this.editCharging || null,
      activity_entity_id: this.editActivity || null,
      speed_entity_id: this.editSpeed || null,
      address_entity_id: this.editAddress || null,
      device_id: this.editDeviceId || null,
    };
    try {
      await this.adapter.updateMemberEntityMapping(this.editingMemberId, mapping);
      this.editingMemberId = null;
      this.showToast('Member mapping saved');
    } catch (error) {
      this.editError = this.errorMessage(error);
    } finally {
      this.editSaving = false;
    }
  }

  private toggleMenu(): void {
    this.dispatchEvent(
      new CustomEvent('hass-toggle-menu', { bubbles: true, composed: true })
    );
  }

  private header(): TemplateResult {
    const snapshot = this.snapshot;
    const driving = snapshot?.members.find(
      (member) => member.sharingEnabled && member.movementState === 'driving'
    );
    return html`
      <header class="h-12 md:h-14 shrink-0 px-3 md:px-5 bg-black border-b border-white/[0.08] flex items-center justify-between gap-3">
        <div class="flex items-center gap-2 min-w-0">
          ${this.narrow
            ? html`<button
                type="button"
                aria-label="Open Home Assistant sidebar"
                class="mr-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-zinc-300 hover:bg-white/[0.06] hover:text-white"
                @click=${this.toggleMenu}
              >${icon('Menu', { size: 18 })}</button>`
            : nothing}
          ${brandMark()}
          <div class="flex items-baseline gap-2.5 min-w-0">
            <h1 class="font-display text-sm md:text-base font-bold tracking-tight text-zinc-100 whitespace-nowrap shrink-0">
              xLab Family Locator
            </h1>
            ${this.demoMode
              ? html`<span class="hidden sm:inline text-xs text-amber-400/90 whitespace-nowrap shrink-0">Demo build</span>`
              : html`<span class="hidden xl:inline">${connectionBadge(this.connectionStatus)}</span>`}
          </div>
        </div>

        <nav aria-label="Panel sections" class="hidden md:flex items-center gap-1 lg:gap-2 overflow-x-auto">
          ${DESKTOP_TABS.map((tab) => {
            const active = this.screen === tab.id;
            return html`<button
              type="button"
              @click=${() => this.navigate(tab.id)}
              aria-current=${active ? 'page' : 'false'}
              class="px-3 py-1.5 rounded-lg text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${active
                ? 'bg-white/[0.09] text-cyan-300'
                : 'text-zinc-400 hover:text-zinc-100 hover:bg-white/[0.04]'}"
            >${tab.label}</button>`;
          })}
        </nav>

        <div class="flex items-center gap-2 shrink-0">
          ${driving && this.screen === 'overview'
            ? html`<button
                type="button"
                @click=${() => this.openLiveDriving(driving.id)}
                class="md:hidden inline-flex items-center gap-1.5 min-h-[36px] px-2.5 py-1 rounded-lg bg-cyan-500/15 border border-cyan-400/40 text-xs font-medium text-cyan-300 whitespace-nowrap shrink-0"
              >${icon('Navigation', { size: 14 })}<span>Live</span></button>`
            : nothing}
          <button
            type="button"
            @click=${() => this.navigate('safety')}
            title="Safety and emergency tools. Manual SOS is planned for v0.4.0."
            class="inline-flex items-center gap-1.5 min-h-[36px] px-3 py-1.5 rounded-xl border text-xs font-semibold transition-colors whitespace-nowrap shrink-0 ${this.screen ===
            'safety'
              ? 'bg-white/[0.08] border-white/20 text-zinc-100'
              : 'bg-[#0b0e12] border-white/10 text-zinc-300 hover:border-white/25 hover:text-white'}"
          >${icon('ShieldAlert', { size: 14 })}<span>Safety</span></button>
        </div>
      </header>
    `;
  }

  private screenContent(): TemplateResult {
    switch (this.screen) {
      case 'overview':
        return renderOverview(this);
      case 'live_driving':
        return renderLiveDriving(this);
      case 'trips':
        return renderTrips(this);
      case 'alerts':
        return renderAlerts(this);
      case 'places':
        return renderPlaces(this);
      case 'safety':
        return renderSafety(this);
      case 'settings':
        return renderSettings(this);
      default:
        return renderOverview(this);
    }
  }

  private mobileNav(): TemplateResult {
    return html`
      <nav aria-label="Mobile navigation" class="xlab-mobile-nav md:hidden shrink-0 bg-[#07090c]/95 backdrop-blur-md border-t border-white/[0.08] grid grid-cols-5 items-center">
        ${MOBILE_NAV.map(({ id, label, iconName }) => {
          const active = this.screen === id || (id === 'overview' && this.screen === 'live_driving');
          return html`<button
            type="button"
            @click=${() => this.navigate(id)}
            aria-current=${active ? 'page' : 'false'}
            class="h-full flex flex-col items-center justify-center gap-0.5 text-[11px] font-medium transition-colors ${active
              ? 'text-cyan-400'
              : 'text-zinc-400 hover:text-zinc-200'}"
          >${icon(iconName, { size: 19 })}<span class="leading-none">${label}</span></button>`;
        })}
      </nav>
    `;
  }

  protected override render(): TemplateResult {
    if (this.loading) {
      return html`
        <div class="xlab-shell flex flex-col items-center justify-center gap-3 text-zinc-400">
          <div class="h-9 w-9 animate-spin rounded-full border-2 border-cyan-400/30 border-t-cyan-400"></div>
          <div class="text-sm">Loading xLab Family Locator…</div>
        </div>
      `;
    }

    if (this.error || !this.snapshot) {
      return html`
        <div class="xlab-shell flex items-center justify-center p-6">
          <div class="w-full max-w-lg space-y-4 rounded-2xl border border-white/10 bg-[#0b0e12] p-6">
            <div class="flex items-center gap-2 text-zinc-100">
              ${icon('ShieldAlert', { size: 20, className: 'text-rose-400' })}
              <h2 class="font-display text-base font-semibold">Unable to load family locations</h2>
            </div>
            ${errorBanner(this.error ?? 'No snapshot available.')}
            <div class="flex flex-wrap gap-2">
              <button
                type="button"
                class="min-h-[40px] rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-black hover:bg-cyan-400"
                @click=${this.retry}
              >Try again</button>
              <a
                href="/config/integrations/integration/xlab_family_locator"
                class="min-h-[40px] rounded-xl border border-white/10 px-4 py-2 text-xs font-medium text-zinc-200 hover:bg-white/5"
              >Open integration settings</a>
            </div>
          </div>
        </div>
      `;
    }

    if (!this.snapshot.viewer.canView) {
      return html`
        <div class="xlab-shell flex items-center justify-center p-6">
          <div class="w-full max-w-lg rounded-2xl border border-rose-500/30 bg-rose-950/25 p-6 text-rose-100">
            <div class="flex items-center gap-2">
              ${icon('Lock', { size: 20, className: 'text-rose-400' })}
              <h2 class="font-display text-base font-semibold">Family locations are restricted</h2>
            </div>
            <p class="mt-2 text-sm text-rose-200/80">
              Your Home Assistant account is authenticated but is not authorized to view family
              location data. An administrator can enable non-admin viewer access in the integration
              options.
            </p>
          </div>
        </div>
      `;
    }

    return html`
      <div class="xlab-shell flex flex-col overflow-hidden">
        ${this.header()}
        <main class="flex-1 min-h-0 overflow-hidden bg-black">${this.screenContent()}</main>
        ${this.mobileNav()}
        ${this.mapFullscreen
          ? html`<div class="fixed inset-0 z-[80] bg-black">
              <xlab-locator-map
                .members=${this.snapshot.members}
                .places=${this.snapshot.places}
                .trips=${this.snapshot.trips}
                .settings=${this.snapshot.settings}
                .selectedMemberId=${this.selectedMemberId}
                .followMemberId=${this.liveFollowEnabled ? this.selectedMemberId : null}
                .showGeofences=${this.snapshot.settings.showPlaceGeofences}
                .showAccuracy=${this.snapshot.settings.showAccuracy}
                .focusNonce=${this.liveFocusNonce}
                .onSelectMember=${(memberId: string) => {
                  this.selectedMemberId = memberId;
                  this.liveFocusNonce += 1;
                }}
                .onUseOfflineMap=${this.snapshot.viewer.canConfigure
                  ? () => void this.updateMapSource('amoled', false, '', '')
                  : undefined}
              ></xlab-locator-map>
              <div class="absolute left-3 top-3 z-10 flex flex-wrap gap-2">
                <button type="button" class="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl border border-white/10 bg-[#0b0e12]/92 px-3 text-xs font-medium text-zinc-100 backdrop-blur-md" @click=${() => this.toggleMapFullscreen()}>${icon('X', { size: 14 })}<span>Close map</span></button>
                <button type="button" class="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl border border-white/10 bg-[#0b0e12]/92 px-3 text-xs font-medium text-zinc-100 backdrop-blur-md" @click=${() => { this.mapFullscreen = false; this.focusOverview(this.selectedMemberId); }}>${icon('Compass', { size: 14 })}<span>Family</span></button>
              </div>
            </div>`
          : nothing}
        ${this.toast
          ? html`<div class="pointer-events-none fixed inset-x-0 bottom-20 z-[60] flex justify-center px-4">
              <div class="pointer-events-auto rounded-xl border px-4 py-2 text-xs font-medium shadow-2xl ${this
                .toast.kind === 'error'
                ? 'border-rose-400/40 bg-rose-950/95 text-rose-100'
                : 'border-emerald-400/40 bg-emerald-950/95 text-emerald-100'}">
                ${this.toast.message}
              </div>
            </div>`
          : nothing}
      </div>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    'xlab-family-locator-panel': XlabFamilyLocatorPanel;
  }
}
