import { html, nothing, type TemplateResult } from 'lit';

import { icon } from '@/components/ui/icons';
import {
  connectionBadge,
  errorBanner,
  memberAvatar,
  privacyNotice,
  toggleSwitch,
} from '@/components/ui/primitives';
import type { XlabFamilyLocatorPanel } from '@/panel';
import type {
  DiscoveredEntity,
  EntityDiscovery,
  FamilyMember,
  MobileAppDevice,
} from '@/types/familyLocator';
import { formatAccuracy, formatRelativeTime } from '@/utils/formatters';

function trackerItems(discovery: EntityDiscovery | null): DiscoveredEntity[] {
  if (!discovery) return [];
  return [...discovery.persons, ...discovery.deviceTrackers];
}

function itemsFor(
  discovery: EntityDiscovery | null,
  kind: 'tracker' | 'battery' | 'charging' | 'activity' | 'speed' | 'address'
): DiscoveredEntity[] {
  if (!discovery) return [];
  switch (kind) {
    case 'tracker':
      return trackerItems(discovery);
    case 'battery':
      return discovery.batteries;
    case 'charging':
      return discovery.charging;
    case 'activity':
      return discovery.activity;
    case 'speed':
      return discovery.speed;
    case 'address':
      return discovery.addresses;
  }
}

function entitySelect(options: {
  label: string;
  value: string;
  items: DiscoveredEntity[];
  currentMissing?: boolean;
  emptyLabel?: string;
  disabled?: boolean;
  onChange: (value: string) => void;
}): TemplateResult {
  const { label, value, items, emptyLabel, disabled = false, onChange } = options;
  const hasValue = items.some((item) => item.entityId === value);
  return html`
    <label class="block text-xs text-zinc-400">
      ${label}
      <select
        ?disabled=${disabled}
        class="mt-1 w-full rounded-lg border border-white/15 bg-[#0b0e12] px-3 py-2 text-sm text-zinc-100 disabled:opacity-50"
        @change=${(event: Event) => onChange((event.target as HTMLSelectElement).value)}
      >
        ${emptyLabel ? html`<option value="" ?selected=${!value}>${emptyLabel}</option>` : nothing}
        ${value && !hasValue
          ? html`<option value=${value} selected>${value} (not found or disabled)</option>`
          : nothing}
        ${items.map(
          (item) => html`<option value=${item.entityId} ?selected=${item.entityId === value}>
            ${item.name} · ${item.entityId}${item.status !== 'available' ? ` · ${item.status}` : ''}${item.mappedMemberId && item.entityId !== value ? ' · already mapped' : ''}
          </option>`
        )}
      </select>
    </label>
  `;
}

function mapSourceLabel(source: string): string {
  switch (source) {
    case 'openfreemap_dark':
      return 'OpenFreeMap Dark (recommended)';
    case 'openfreemap_light':
      return 'OpenFreeMap Light';
    case 'local_tiles':
      return 'Self-hosted map tiles';
    default:
      return 'Offline AMOLED (no external basemap)';
  }
}

function warningText(member: FamilyMember): string | null {
  if (member.warnings.length === 0) return null;
  const labels: Record<string, string> = {
    tracker_missing: 'Tracker entity missing',
    tracker_unavailable: 'Tracker unavailable',
    tracker_unknown: 'Tracker state unknown',
    battery_entity_missing: 'Battery entity missing',
    no_coordinates: 'No coordinates in current state',
    address_missing: 'Geocoded address entity missing',
    address_unavailable: 'Geocoded address sensor unavailable',
    address_unknown: 'Geocoded address unknown',
    address_stale: 'Geocoded address is stale',
  };
  return member.warnings.map((warning) => labels[warning] ?? warning).join(' · ');
}

export function renderSettings(panel: XlabFamilyLocatorPanel): TemplateResult {
  const snapshot = panel.snapshot!;
  const canConfigure = snapshot.viewer.canConfigure;
  const discovery = panel.discovery;

  return html`
    <div class="mx-auto h-full max-w-5xl space-y-5 overflow-y-auto p-4 lg:p-6">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-lg font-semibold text-zinc-100">Settings & Privacy</h2>
          <p class="mt-0.5 text-xs text-zinc-400">
            Local enrollment, entity mapping, sharing controls and display preferences.
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          ${snapshot.origin === 'demo'
            ? html`<span class="rounded-full border border-amber-400/30 bg-amber-400/10 px-3 py-1 text-xs font-medium text-amber-300">Development demo adapter</span>`
            : html`<span class="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-xs font-medium text-zinc-300">Home Assistant · v${snapshot.integration.version}</span>`}
          ${canConfigure
            ? html`<button type="button" class="min-h-[34px] rounded-lg border border-white/10 px-2.5 text-[11px] text-zinc-300 hover:bg-white/5" @click=${() => void panel.exportDiagnostics()}>Export diagnostics</button>`
            : nothing}
        </div>
      </div>

      ${!canConfigure
        ? html`<div class="rounded-xl border border-amber-500/30 bg-amber-950/25 px-4 py-3 text-xs text-amber-100">
            Read-only view. A Home Assistant administrator must change members, sharing controls or
            settings.
          </div>`
        : nothing}

      <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div class="space-y-3 rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5">
          <div class="flex items-center justify-between">
            <div class="flex items-center gap-2 text-sm font-semibold text-zinc-100">
              ${icon('Server', { size: 16, className: 'text-cyan-400' })}<span>Home Assistant connection</span>
            </div>
            ${connectionBadge(snapshot.origin === 'demo' ? 'connected' : panel.connectionStatus)}
          </div>
          <p class="text-xs leading-relaxed text-zinc-400">
            ${snapshot.origin === 'demo'
              ? 'This development build uses an isolated mock adapter. Production installs use authenticated Home Assistant WebSocket commands only.'
              : 'The panel uses Home Assistant’s authenticated WebSocket session. Location updates are scoped to this connection and are not broadcast as unrestricted Home Assistant events.'}
          </p>
          <div class="border-t border-white/[0.06] pt-3 text-xs text-zinc-400">
            <div class="flex items-center justify-between gap-3">
              <span>Viewer role</span>
              <span class="font-medium ${snapshot.viewer.isAdmin ? 'text-emerald-400' : 'text-amber-400'}">
                ${snapshot.viewer.isAdmin ? 'Administrator' : 'Read-only viewer'}
              </span>
            </div>
            <div class="mt-1.5 flex items-center justify-between gap-3">
              <span>Stale threshold</span>
              <span class="font-mono text-zinc-200">${snapshot.settings.staleAfterMinutes} min</span>
            </div>
          </div>
          <a
            href="/config/integrations/integration/xlab_family_locator"
            class="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-white/[0.08]"
          >${icon('Settings', { size: 14, className: 'text-cyan-400' })}<span>Open integration options</span></a>
        </div>

        <div class="space-y-3 rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5">
          <div class="flex items-center gap-2 text-sm font-semibold text-zinc-100">
            ${icon('ShieldCheck', { size: 16, className: 'text-emerald-400' })}<span>Privacy & security boundaries</span>
          </div>
          <ul class="space-y-2 text-xs leading-relaxed text-zinc-400">
            <li class="flex items-start gap-2">
              ${icon('Lock', { size: 13, className: 'mt-0.5 shrink-0 text-emerald-400' })}
              <span>Only enrollment, consent and display settings are stored by the integration. Live GPS, battery and speed are read from Home Assistant state and are not duplicated into a second database.</span>
            </li>
            <li class="flex items-start gap-2">
              ${icon('Lock', { size: 13, className: 'mt-0.5 shrink-0 text-emerald-400' })}
              <span>No cloud account, subscription, advertisement, telemetry or external location relay is used by the backend.</span>
            </li>
            <li class="flex items-start gap-2">
              ${icon('AlertTriangle', { size: 13, className: 'mt-0.5 shrink-0 text-amber-400' })}
              <span>This is <strong>not end-to-end encrypted</strong>. Home Assistant administrators can read entity state and the Recorder database.</span>
            </li>
            <li class="flex items-start gap-2">
              ${icon('AlertTriangle', { size: 13, className: 'mt-0.5 shrink-0 text-amber-400' })}
              <span>Pausing sharing here hides the member from this panel. It does not disable the Companion app’s underlying location collection or reporting to Home Assistant.</span>
            </li>
            <li class="flex items-start gap-2">
              ${icon('AlertTriangle', { size: 13, className: 'mt-0.5 shrink-0 text-amber-400' })}
              <span>Integration-level permissions cannot protect location data exposed through unrelated Home Assistant APIs, dashboards, exports or the Recorder.</span>
            </li>
          </ul>
        </div>
      </div>

      <div class="space-y-4 rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 class="text-sm font-semibold text-zinc-100">Family members & device mapping</h3>
            <p class="mt-0.5 text-xs text-zinc-400">
              Enroll participants explicitly. Devices are never enrolled automatically.
            </p>
          </div>
          <button
            type="button"
            ?disabled=${!canConfigure}
            @click=${() => void panel.loadAddMemberDiscovery()}
            class="inline-flex min-h-[38px] items-center gap-1.5 whitespace-nowrap rounded-xl bg-cyan-500 px-3.5 py-1.5 text-xs font-semibold text-black hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-40"
          >${icon('Plus', { size: 14 })}<span>Add Member</span></button>
        </div>

        ${panel.addMemberOpen
          ? html`<div class="rounded-xl border border-cyan-400/35 bg-black p-4">
              <div class="mb-3 flex items-center justify-between gap-2">
                <h4 class="text-sm font-semibold text-zinc-100">Enroll a participant</h4>
                <button
                  type="button"
                  aria-label="Close enrollment form"
                  class="flex h-9 w-9 items-center justify-center rounded-lg text-zinc-400 hover:bg-white/10 hover:text-white"
                  @click=${() => (panel.addMemberOpen = false)}
                >${icon('X', { size: 16 })}</button>
              </div>

              ${panel.addMemberDiscoveryLoading
                ? html`<div class="mb-3 flex items-center gap-2 text-xs text-zinc-400">
                    ${icon('LoaderCircle', { size: 14, className: 'animate-spin' })}<span>Discovering Home Assistant entities…</span>
                  </div>`
                : nothing}
              ${errorBanner(panel.addMemberError)}

              <div class="mt-3 rounded-xl border border-white/[0.08] bg-[#0b0e12] p-3">
                <div class="mb-2 flex items-center justify-between gap-2">
                  <div>
                    <div class="text-xs font-semibold text-zinc-200">Native Companion device</div>
                    <div class="text-[11px] text-zinc-500">Only devices registered by the official Home Assistant mobile_app integration appear here.</div>
                  </div>
                  ${panel.addDeviceId
                    ? html`<span class="shrink-0 rounded-full border border-emerald-400/30 bg-emerald-400/10 px-2 py-0.5 text-[10px] font-medium text-emerald-300">Selected</span>`
                    : nothing}
                </div>
                ${(panel.addMemberDiscovery?.mobileApps ?? []).length === 0
                  ? html`<div class="rounded-lg border border-dashed border-white/10 bg-black/40 px-3 py-4 text-xs text-zinc-400">
                      No native Companion devices found. Install or open the official Home Assistant
                      Companion app, enable its sensors, then refresh discovery.
                      <a class="mt-1 block text-cyan-400 hover:text-cyan-300" href="https://companion.home-assistant.io/docs/core/location/" target="_blank" rel="noreferrer">Companion location documentation</a>
                    </div>`
                  : html`<div class="space-y-1.5">
                      ${(panel.addMemberDiscovery?.mobileApps ?? []).map(
                        (device: MobileAppDevice) => {
                          const selected = panel.addDeviceId === device.deviceId;
                          const blocked = Boolean(device.mappedMemberId) || !device.enrollable;
                          const sensors = [
                            device.trackerEntityId ? 'GPS' : null,
                            device.batteryEntityId ? 'Battery' : null,
                            device.chargingEntityId ? 'Charging' : null,
                            device.activityEntityId ? 'Activity' : null,
                            device.speedEntityId ? 'Speed' : null,
                            device.addressEntityId ? 'Address' : null,
                          ].filter(Boolean);
                          return html`<button
                            type="button"
                            ?disabled=${blocked || panel.addMemberSaving}
                            @click=${() => panel.selectNativeDevice(device)}
                            class="flex w-full items-start justify-between gap-3 rounded-lg border px-3 py-2.5 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${selected
                              ? 'border-cyan-400/50 bg-cyan-500/10'
                              : 'border-white/[0.08] bg-black/40 hover:border-white/20'}"
                          >
                            <div class="flex min-w-0 items-start gap-2.5">
                              <span class="mt-0.5 text-cyan-400">${icon('Smartphone', { size: 16 })}</span>
                              <span class="min-w-0">
                                <span class="block truncate text-xs font-semibold text-zinc-100">${device.name}</span>
                                <span class="block truncate text-[11px] text-zinc-400">${device.model ?? device.manufacturer ?? 'Companion device'} · ${device.platform}</span>
                                <span class="mt-1 flex flex-wrap gap-1">
                                  ${sensors.map((label) => html`<span class="rounded border border-white/10 bg-white/[0.04] px-1.5 py-0.5 text-[10px] text-zinc-400">${label}</span>`)}
                                  ${device.mappedMemberName ? html`<span class="rounded border border-amber-400/25 bg-amber-400/10 px-1.5 py-0.5 text-[10px] text-amber-300">${device.mappedMemberName}</span>` : nothing}
                                </span>
                              </span>
                            </div>
                            <span class="shrink-0 text-[10px] ${device.trackerStatus === 'available' ? 'text-emerald-400' : 'text-amber-400'}">${device.trackerStatus ?? 'unknown'}</span>
                          </button>`;
                        }
                      )}
                    </div>`}
              </div>

              <div class="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                <label class="block text-xs text-zinc-400">
                  Display name
                  <input
                    type="text"
                    required
                    placeholder="e.g. Alex Doe"
                    .value=${panel.addName}
                    @input=${(event: Event) => (panel.addName = (event.target as HTMLInputElement).value)}
                    class="mt-1 w-full rounded-lg border border-white/15 bg-[#0b0e12] px-3 py-2 text-sm text-zinc-100"
                  />
                </label>
                <label class="block text-xs text-zinc-400">
                  Device model (optional)
                  <input
                    type="text"
                    placeholder="e.g. Pixel 9"
                    .value=${panel.addModel}
                    @input=${(event: Event) => (panel.addModel = (event.target as HTMLInputElement).value)}
                    class="mt-1 w-full rounded-lg border border-white/15 bg-[#0b0e12] px-3 py-2 text-sm text-zinc-100"
                  />
                </label>
                <label class="block text-xs text-zinc-400">
                  Platform
                  <select
                    class="mt-1 w-full rounded-lg border border-white/15 bg-[#0b0e12] px-3 py-2 text-sm text-zinc-100"
                    @change=${(event: Event) => (panel.addPlatform = (event.target as HTMLSelectElement).value as 'android' | 'ios' | 'other')}
                  >
                    <option value="android" ?selected=${panel.addPlatform === 'android'}>Android</option>
                    <option value="ios" ?selected=${panel.addPlatform === 'ios'}>iOS</option>
                    <option value="other" ?selected=${panel.addPlatform === 'other'}>Other</option>
                  </select>
                </label>
                <label class="block text-xs text-zinc-400">
                  Role
                  <select
                    class="mt-1 w-full rounded-lg border border-white/15 bg-[#0b0e12] px-3 py-2 text-sm text-zinc-100"
                    @change=${(event: Event) => (panel.addRole = (event.target as HTMLSelectElement).value as 'admin' | 'member' | 'dependent')}
                  >
                    <option value="member" ?selected=${panel.addRole === 'member'}>Member</option>
                    <option value="admin" ?selected=${panel.addRole === 'admin'}>Admin</option>
                    <option value="dependent" ?selected=${panel.addRole === 'dependent'}>Dependent</option>
                  </select>
                </label>
                ${entitySelect({
                  label: 'Person or device tracker (required)',
                  value: panel.addTracker,
                  items: itemsFor(panel.addMemberDiscovery, 'tracker'),
                  emptyLabel: 'Choose a tracker…',
                  disabled: panel.addMemberSaving,
                  onChange: (value) => {
                    panel.addTracker = value;
                    if (!panel.addModel) {
                      const item = itemsFor(panel.addMemberDiscovery, 'tracker').find(
                        (candidate) => candidate.entityId === value
                      );
                      if (item?.deviceModel) panel.addModel = item.deviceModel;
                    }
                  },
                })}
                ${entitySelect({
                  label: 'Battery sensor (optional)',
                  value: panel.addBattery,
                  items: itemsFor(panel.addMemberDiscovery, 'battery'),
                  emptyLabel: 'Not mapped',
                  disabled: panel.addMemberSaving,
                  onChange: (value) => (panel.addBattery = value),
                })}
                ${entitySelect({
                  label: 'Charging sensor (optional)',
                  value: panel.addCharging,
                  items: itemsFor(panel.addMemberDiscovery, 'charging'),
                  emptyLabel: 'Not mapped',
                  disabled: panel.addMemberSaving,
                  onChange: (value) => (panel.addCharging = value),
                })}
                ${entitySelect({
                  label: 'Activity sensor (optional)',
                  value: panel.addActivity,
                  items: itemsFor(panel.addMemberDiscovery, 'activity'),
                  emptyLabel: 'Not mapped',
                  disabled: panel.addMemberSaving,
                  onChange: (value) => (panel.addActivity = value),
                })}
                ${entitySelect({
                  label: 'Speed sensor (optional)',
                  value: panel.addSpeed,
                  items: itemsFor(panel.addMemberDiscovery, 'speed'),
                  emptyLabel: 'Not mapped',
                  disabled: panel.addMemberSaving,
                  onChange: (value) => (panel.addSpeed = value),
                })}
                ${entitySelect({
                  label: 'Geocoded address sensor (optional)',
                  value: panel.addAddress,
                  items: itemsFor(panel.addMemberDiscovery, 'address'),
                  emptyLabel: 'Not mapped',
                  disabled: panel.addMemberSaving,
                  onChange: (value) => (panel.addAddress = value),
                })}
              </div>
              <p class="mt-2 text-[11px] leading-relaxed text-zinc-500">
                Sensors are auto-filled from the selected Companion device. You may override them above.
                Address names come from the Companion <strong>Geocoded Location</strong> sensor; xLab performs no reverse geocoding.
                If it is missing, enable <strong>Geocoded Location</strong> in the Companion app:
                Settings → Companion app → Manage Sensors (Android) or Sensors (iOS) → Geocoded Location.
                <a class="mt-0.5 block text-cyan-400 hover:text-cyan-300" href="https://companion.home-assistant.io/docs/core/sensors/#geocoded-location-sensor" target="_blank" rel="noreferrer">Companion Geocoded Location documentation</a>
              </p>

              <div class="mt-3 border-t border-white/[0.06] pt-3">
                ${toggleSwitch({
                  label: 'Share location immediately',
                  description: 'You can pause sharing at any time without removing the member.',
                  checked: panel.addSharing,
                  disabled: panel.addMemberSaving,
                  onChange: (value) => (panel.addSharing = value),
                })}
                <label class="mt-2 flex items-start gap-2.5 rounded-xl border border-amber-500/25 bg-amber-950/20 p-3 text-xs text-amber-100">
                  <input
                    type="checkbox"
                    class="mt-0.5 h-4 w-4 shrink-0 accent-cyan-500"
                    .checked=${panel.addConsent}
                    @change=${(event: Event) => (panel.addConsent = (event.target as HTMLInputElement).checked)}
                  />
                  <span>
                    I confirm that this participant has been informed and explicitly consents to
                    location sharing in this Home Assistant instance. Enrollment is not automatic.
                  </span>
                </label>
              </div>

              <div class="mt-3 flex items-center justify-end gap-2">
                <button
                  type="button"
                  class="min-h-[38px] rounded-lg border border-white/10 px-3 py-1.5 text-xs text-zinc-300"
                  @click=${() => (panel.addMemberOpen = false)}
                >Cancel</button>
                <button
                  type="button"
                  ?disabled=${panel.addMemberSaving}
                  class="min-h-[38px] rounded-lg bg-cyan-500 px-4 py-1.5 text-xs font-semibold text-black disabled:opacity-50"
                  @click=${() => void panel.submitAddMember()}
                >${panel.addMemberSaving ? 'Enrolling…' : 'Enroll member'}</button>
              </div>
            </div>`
          : nothing}

        ${discovery && !panel.addMemberOpen
          ? html`<div class="flex flex-wrap items-center justify-between gap-2 text-[11px] text-zinc-500">
              <span>${discovery.persons.length} person · ${discovery.deviceTrackers.length} tracker · ${discovery.batteries.length} battery · ${discovery.charging.length} charging · ${discovery.activity.length} activity · ${discovery.speed.length} speed entities discovered.</span>
              <button type="button" class="inline-flex items-center gap-1 text-cyan-400 hover:text-cyan-300" @click=${() => void panel.loadDiscovery(true)}>
                ${icon('RefreshCw', { size: 12 })}<span>Refresh discovery</span>
              </button>
            </div>`
          : nothing}
        ${errorBanner(panel.discoveryError)}

        <div class="divide-y divide-white/[0.06]">
          ${snapshot.members.length === 0
            ? html`<div class="rounded-xl border border-dashed border-white/10 bg-black/40 px-4 py-6 text-center text-xs text-zinc-500">
                No family members enrolled. Add a participant to begin.
              </div>`
            : snapshot.members.map((member) => {
                const isEditing = panel.editingMemberId === member.id;
                const warning = warningText(member);
                const diagnostics = panel.memberDiagnostics[member.id];
                return html`
                  <div class="space-y-3 py-3.5">
                    <div class="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                      <div class="flex min-w-0 items-center gap-3">
                        ${memberAvatar(member, 'md')}
                        <div class="min-w-0">
                          <div class="flex flex-wrap items-center gap-2">
                            <span class="truncate text-sm font-semibold text-zinc-100">${member.name}</span>
                            ${privacyNotice()}
                            <span class="rounded-full border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[10px] capitalize text-zinc-400">${member.role}</span>
                          </div>
                          <div class="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-zinc-400">
                            ${icon('Smartphone', { size: 12, className: 'shrink-0' })}
                            <span>${member.deviceModel || member.platform}</span>
                            <span aria-hidden="true">·</span>
                            <span class="font-mono text-[11px] text-zinc-500">${member.trackerEntityId}</span>
                            <span aria-hidden="true">·</span>
                            <span>Last sync ${formatRelativeTime(member.lastUpdatedIso)}</span>
                          </div>
                          ${warning ? html`<div class="mt-1 text-[11px] text-amber-400">${warning}</div>` : nothing}
                        </div>
                      </div>

                      <div class="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          ?disabled=${!canConfigure}
                          @click=${() => void panel.updateMemberSharing(member.id, !member.sharingEnabled)}
                          class="min-h-[36px] whitespace-nowrap rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${member.sharingEnabled
                            ? 'border-emerald-400/40 bg-emerald-500/15 text-emerald-300'
                            : 'border-white/10 bg-zinc-900 text-zinc-400'}"
                        >${member.sharingEnabled ? 'Sharing On' : 'Sharing Paused'}</button>

                        <button
                          type="button"
                          ?disabled=${!canConfigure}
                          @click=${() => (isEditing ? (panel.editingMemberId = null) : panel.startEditMember(member.id))}
                          class="min-h-[36px] whitespace-nowrap rounded-lg border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-white/[0.08] disabled:cursor-not-allowed disabled:opacity-40"
                        >${isEditing ? 'Close' : 'Map Sensors'}</button>

                        <button
                          type="button"
                          ?disabled=${!canConfigure}
                          @click=${() => (panel.pendingRemoveMemberId = member.id)}
                          aria-label=${`Remove ${member.name}`}
                          class="flex min-h-[36px] min-w-[36px] items-center justify-center rounded-lg border border-rose-500/20 bg-rose-500/10 px-2.5 text-rose-300 hover:bg-rose-500/20 disabled:cursor-not-allowed disabled:opacity-40"
                        >${icon('UserMinus', { size: 14 })}</button>
                      </div>
                    </div>

                    <div class="text-[11px] text-zinc-500">
                      Consent recorded ${formatRelativeTime(member.consentAt)} · ${member.batteryEntityId ? 'battery mapped' : 'no battery sensor'} · ${member.activityEntityId ? 'activity mapped' : 'no activity sensor'} · ${member.speedEntityId ? 'speed mapped' : 'no speed sensor'}${member.addressEntityId ? ' · address mapped' : ''}
                    </div>
                    ${canConfigure
                      ? html`<div class="space-y-2.5 rounded-xl border border-white/10 bg-black/40 p-3">
                          <div class="flex flex-wrap items-start justify-between gap-2">
                            <div class="min-w-0">
                              <div class="text-xs font-medium text-zinc-200">Trip history sharing</div>
                              <div class="mt-0.5 text-[11px] leading-relaxed text-zinc-500">
                                Detected trip summaries and recorded routes. ${snapshot.settings.tripHistoryVisibility === 'viewers'
                                  ? 'Authorized viewers with sharing enabled can read this member’s history.'
                                  : 'Only administrators can read trip history while visibility is set to administrators.'}
                                ${snapshot.settings.tripAutoLocationRefresh
                                  ? ' Optional automatic native location requests are enabled for active trips (max 5/hour, 15-minute spacing).'
                                  : ' Automatic native refresh is off; Request location update remains available manually.'}
                              </div>
                            </div>
                            <button
                              type="button"
                              role="switch"
                              aria-checked=${member.historyShared !== false ? 'true' : 'false'}
                              aria-label=${`History sharing for ${member.name}`}
                              @click=${() => void panel.updateMemberHistory(member.id, { history_shared: member.historyShared === false })}
                              class="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border px-3 text-xs font-medium ${member.historyShared !== false
                                ? 'border-emerald-400/40 bg-emerald-500/15 text-emerald-300'
                                : 'border-white/10 bg-zinc-900 text-zinc-400'}"
                            >${icon(member.historyShared !== false ? 'History' : 'Lock', { size: 13 })}<span>${member.historyShared !== false ? 'Shared' : 'Paused'}</span></button>
                          </div>
                          <label class="block text-[11px] text-zinc-400">
                            Restrict this member’s history to one optional Home Assistant user
                            <select
                              class="mt-1 w-full rounded-lg border border-white/15 bg-[#0b0e12] px-2.5 py-1.5 text-xs text-zinc-100"
                              @change=${(event: Event) => {
                                const value = (event.target as HTMLSelectElement).value;
                                void panel.updateMemberHistory(member.id, {
                                  history_user_id: value === '' ? null : value,
                                });
                              }}
                            >
                              <option value="" ?selected=${!member.historyUserId}>
                                ${snapshot.settings.tripHistoryVisibility === 'viewers' ? 'All authorized viewers' : 'Administrators only'}
                              </option>
                              ${panel.haUsers.map(
                                (user) => html`<option value=${user.id} ?selected=${member.historyUserId === user.id}>
                                  ${user.name}${user.isAdmin ? ' (admin)' : ''}
                                </option>`
                              )}
                            </select>
                          </label>
                          <div class="flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.06] pt-2">
                            <span class="text-[11px] text-zinc-500">Deleting these records does not purge Home Assistant Recorder history.</span>
                            ${panel.pendingPurgeMemberId === member.id
                              ? html`<span class="flex items-center gap-2">
                                  <button type="button" class="min-h-[32px] rounded-lg border border-white/10 px-2.5 text-[11px] text-zinc-300" @click=${() => (panel.pendingPurgeMemberId = null)}>Cancel</button>
                                  <button type="button" class="min-h-[32px] rounded-lg bg-rose-600 px-2.5 text-[11px] font-semibold text-white" @click=${() => void panel.purgeMemberTrips(member.id)}>Delete trip records</button>
                                </span>`
                              : html`<button type="button" class="min-h-[32px] rounded-lg border border-rose-500/25 bg-rose-500/10 px-2.5 text-[11px] text-rose-200 hover:bg-rose-500/20" @click=${() => (panel.pendingPurgeMemberId = member.id)}>Delete trip records</button>`}
                          </div>
                        </div>`
                      : nothing}
                    ${canConfigure
                      ? html`<div class="space-y-2.5 rounded-xl border border-white/10 bg-black/40 p-3">
                          <div class="flex flex-wrap items-start justify-between gap-2">
                            <div class="min-w-0">
                              <div class="text-xs font-medium text-zinc-200">Tracking diagnostics</div>
                              <div class="mt-0.5 text-[11px] leading-relaxed text-zinc-500">
                                Privacy-safe Recorder and sensor health for this device. No coordinates or addresses are included.
                              </div>
                            </div>
                            <button
                              type="button"
                              class="inline-flex min-h-[32px] items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.04] px-2.5 text-[11px] text-zinc-200 hover:bg-white/[0.08] disabled:opacity-50"
                              ?disabled=${panel.diagnosticsLoading[member.id]}
                              @click=${() => void panel.loadMemberDiagnostics(member.id)}
                            >${icon('Radio', { size: 12, className: panel.diagnosticsLoading[member.id] ? 'animate-pulse' : '' })}<span>${panel.diagnosticsLoading[member.id] ? 'Checking…' : 'Check device'}</span></button>
                          </div>
                          ${diagnostics
                            ? html`<div class="grid grid-cols-2 gap-2 text-[11px] sm:grid-cols-3">
                                <div class="rounded-lg border border-white/[0.06] bg-black/50 p-2">
                                  <div class="text-zinc-500">Last GPS update</div>
                                  <div class="mt-0.5 text-zinc-200">${diagnostics.lastGpsUpdateIso ? formatRelativeTime(diagnostics.lastGpsUpdateIso) : 'None in last hour'}</div>
                                </div>
                                <div class="rounded-lg border border-white/[0.06] bg-black/50 p-2">
                                  <div class="text-zinc-500">GPS accuracy</div>
                                  <div class="mt-0.5 text-zinc-200">${formatAccuracy(diagnostics.accuracyMeters, snapshot.settings.unitSystem)}</div>
                                </div>
                                <div class="rounded-lg border border-white/[0.06] bg-black/50 p-2">
                                  <div class="text-zinc-500">Updates last hour</div>
                                  <div class="mt-0.5 text-zinc-200">${diagnostics.gpsUpdatesLastHour} accepted · ${diagnostics.rawGpsUpdatesLastHour} raw</div>
                                </div>
                                <div class="rounded-lg border border-white/[0.06] bg-black/50 p-2">
                                  <div class="text-zinc-500">Average interval</div>
                                  <div class="mt-0.5 text-zinc-200">${diagnostics.averageIntervalSeconds !== null ? `${Math.round(diagnostics.averageIntervalSeconds / 60)} min` : 'Unavailable'}</div>
                                </div>
                                <div class="rounded-lg border border-white/[0.06] bg-black/50 p-2">
                                  <div class="text-zinc-500">Accepted / rejected</div>
                                  <div class="mt-0.5 text-zinc-200">${diagnostics.acceptedSamples} / ${diagnostics.rejectedSamples}</div>
                                </div>
                                <div class="rounded-lg border border-white/[0.06] bg-black/50 p-2">
                                  <div class="text-zinc-500">Recorder</div>
                                  <div class="mt-0.5 ${diagnostics.recorderAvailable ? 'text-emerald-300' : 'text-amber-300'}">${diagnostics.recorderAvailable ? 'Available' : 'Unavailable'}</div>
                                </div>
                              </div>
                              <div class="flex flex-wrap gap-2 text-[11px]">
                                <span class="rounded-full border px-2 py-0.5 ${diagnostics.nativeSpeedAvailable ? 'border-emerald-400/30 text-emerald-300' : 'border-white/10 text-zinc-500'}">Speed sensor ${diagnostics.nativeSpeedAvailable ? 'available' : 'missing'}</span>
                                <span class="rounded-full border px-2 py-0.5 ${diagnostics.activityAvailable ? 'border-emerald-400/30 text-emerald-300' : 'border-white/10 text-zinc-500'}">Activity sensor ${diagnostics.activityAvailable ? 'available' : 'missing'}</span>
                                <span class="rounded-full border px-2 py-0.5 ${diagnostics.geocodedLocationAvailable ? 'border-emerald-400/30 text-emerald-300' : 'border-white/10 text-zinc-500'}">Geocoded address ${diagnostics.geocodedLocationAvailable ? 'available' : 'missing'}</span>
                                <span class="rounded-full border px-2 py-0.5 ${diagnostics.notificationAvailable ? 'border-emerald-400/30 text-emerald-300' : 'border-amber-400/30 text-amber-300'}">Notifications ${diagnostics.notificationAvailable ? 'available' : 'unavailable'}</span>
                                <span class="rounded-full border border-white/10 px-2 py-0.5 text-zinc-400">${diagnostics.platform} · ${diagnostics.freshness}</span>
                              </div>
                              <div class="grid grid-cols-2 gap-1 text-[11px] text-zinc-400 sm:grid-cols-3">
                                ${diagnostics.capabilities.map((capability) => html`<span class="${capability.available ? 'text-emerald-300' : 'text-zinc-500'}">${capability.available ? '✓' : '×'} ${capability.label}</span>`)}
                              </div>
                              ${diagnostics.notificationTargetReason
                                ? html`<div class="rounded-lg border border-amber-400/20 bg-amber-500/[0.06] px-2.5 py-2 text-[11px] text-amber-200">${diagnostics.notificationTargetReason}</div>`
                                : nothing}
                              ${diagnostics.recommendedSettings.length > 0
                                ? html`<ul class="list-disc space-y-1 pl-4 text-[11px] leading-relaxed text-zinc-400">${diagnostics.recommendedSettings.map((item) => html`<li>${item}</li>`)}</ul>`
                                : nothing}
                              ${Object.keys(diagnostics.rejectionReasons).length > 0
                                ? html`<div class="text-[11px] text-zinc-400">
                                    Rejected samples: ${Object.entries(diagnostics.rejectionReasons).map(([reason, count]) => `${reason.replaceAll('_', ' ')} (${count})`).join(' · ')}
                                  </div>`
                                : nothing}
                              <div class="rounded-lg border border-white/[0.06] bg-black/50 p-2 text-[11px] leading-relaxed text-zinc-400">
                                ${!diagnostics.recorderAvailable
                                  ? 'Recorder is unavailable or the tracker is excluded. Enable Recorder and include this tracker entity for trip history.'
                                  : diagnostics.gpsUpdatesLastHour < 4
                                    ? 'Sparse updates. On Android, enable high-accuracy location and allow background location for the Companion app. iOS may throttle background updates; this is an operating-system limitation.'
                                    : 'GPS updates are arriving. If routes remain sparse, check accuracy thresholds and device battery optimisation.'}
                                ${diagnostics.rejectionReasons.low_accuracy
                                  ? ' Some fixes exceeded the maximum accuracy threshold; increase the threshold or improve GPS reception.'
                                  : ''}
                                ${diagnostics.rejectionReasons.impossible_speed
                                  ? ' Some fixes looked like impossible jumps and were rejected as drift.'
                                  : ''}
                                ${!diagnostics.activityAvailable
                                  ? ' The Companion activity sensor is not mapped; movement type may be estimated.'
                                  : ''}
                              </div>
                            </div>`
                            : html`<p class="text-[11px] text-zinc-500">Run a privacy-safe check to see Recorder availability, GPS update cadence and rejection reasons.</p>`}
                        </div>`
                      : nothing}
                    ${!member.addressEntityId
                      ? html`<div class="text-[11px] leading-relaxed text-amber-400/90">
                          No Geocoded Location sensor found. Enable it in the Companion app: Settings → Companion app → Manage Sensors (Android) or Sensors (iOS) → Geocoded Location.
                        </div>`
                      : nothing}
                    ${member.addressStale
                      ? html`<div class="text-[11px] text-amber-400/90">Geocoded address is stale and is not shown as current.</div>`
                      : nothing}

                    ${panel.pendingRemoveMemberId === member.id
                      ? html`<div class="rounded-xl border border-rose-500/35 bg-rose-950/30 p-3">
                          <p class="text-xs text-rose-100">
                            Remove <strong>${member.name}</strong> from this integration? The stored
                            mapping and consent record will be deleted. Underlying Home Assistant
                            entities are not modified.
                          </p>
                          <div class="mt-2 flex items-center justify-end gap-2">
                            <button type="button" class="min-h-[34px] rounded-lg border border-white/10 px-3 text-xs text-zinc-300" @click=${() => (panel.pendingRemoveMemberId = null)}>Cancel</button>
                            <button type="button" class="min-h-[34px] rounded-lg bg-rose-600 px-3 text-xs font-semibold text-white" @click=${() => void panel.removeMember(member.id)}>Remove member</button>
                          </div>
                        </div>`
                      : nothing}

                    ${isEditing
                      ? html`<div class="rounded-xl border border-white/10 bg-black p-3">
                          ${errorBanner(panel.editError)}
                          <div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                            <label class="block text-[11px] text-zinc-400">
                              Display name
                              <input
                                type="text"
                                .value=${panel.editName}
                                @input=${(event: Event) => (panel.editName = (event.target as HTMLInputElement).value)}
                                class="mt-1 w-full rounded-lg border border-white/15 bg-[#0b0e12] px-2.5 py-1.5 text-xs text-zinc-100"
                              />
                            </label>
                            <label class="block text-[11px] text-zinc-400">
                              Device model
                              <input
                                type="text"
                                .value=${panel.editModel}
                                @input=${(event: Event) => (panel.editModel = (event.target as HTMLInputElement).value)}
                                class="mt-1 w-full rounded-lg border border-white/15 bg-[#0b0e12] px-2.5 py-1.5 text-xs text-zinc-100"
                              />
                            </label>
                            <label class="block text-[11px] text-zinc-400">
                              Platform
                              <select
                                class="mt-1 w-full rounded-lg border border-white/15 bg-[#0b0e12] px-2.5 py-1.5 text-xs text-zinc-100"
                                @change=${(event: Event) => (panel.editPlatform = (event.target as HTMLSelectElement).value as 'android' | 'ios' | 'other')}
                              >
                                <option value="android" ?selected=${panel.editPlatform === 'android'}>Android</option>
                                <option value="ios" ?selected=${panel.editPlatform === 'ios'}>iOS</option>
                                <option value="other" ?selected=${panel.editPlatform === 'other'}>Other</option>
                              </select>
                            </label>
                            ${entitySelect({
                              label: 'Tracker entity',
                              value: panel.editTracker,
                              items: itemsFor(discovery, 'tracker'),
                              disabled: panel.editSaving,
                              onChange: (value) => (panel.editTracker = value),
                            })}
                            ${entitySelect({
                              label: 'Battery entity',
                              value: panel.editBattery,
                              items: itemsFor(discovery, 'battery'),
                              emptyLabel: 'Not mapped',
                              disabled: panel.editSaving,
                              onChange: (value) => (panel.editBattery = value),
                            })}
                            ${entitySelect({
                              label: 'Charging entity',
                              value: panel.editCharging,
                              items: itemsFor(discovery, 'charging'),
                              emptyLabel: 'Not mapped',
                              disabled: panel.editSaving,
                              onChange: (value) => (panel.editCharging = value),
                            })}
                            ${entitySelect({
                              label: 'Activity entity',
                              value: panel.editActivity,
                              items: itemsFor(discovery, 'activity'),
                              emptyLabel: 'Not mapped',
                              disabled: panel.editSaving,
                              onChange: (value) => (panel.editActivity = value),
                            })}
                            ${entitySelect({
                              label: 'Speed entity',
                              value: panel.editSpeed,
                              items: itemsFor(discovery, 'speed'),
                              emptyLabel: 'Not mapped',
                              disabled: panel.editSaving,
                              onChange: (value) => (panel.editSpeed = value),
                            })}
                            ${entitySelect({
                              label: 'Geocoded address entity',
                              value: panel.editAddress,
                              items: itemsFor(discovery, 'address'),
                              emptyLabel: 'Not mapped',
                              disabled: panel.editSaving,
                              onChange: (value) => (panel.editAddress = value),
                            })}
                          </div>
                          <div class="mt-3 flex justify-end">
                            <button
                              type="button"
                              ?disabled=${panel.editSaving}
                              @click=${() => void panel.saveMemberMapping()}
                              class="min-h-[36px] rounded-lg bg-cyan-500 px-4 py-1.5 text-xs font-semibold text-black disabled:opacity-50"
                            >${panel.editSaving ? 'Saving…' : 'Save entity mapping'}</button>
                          </div>
                        </div>`
                      : nothing}
                  </div>
                `;
              })}
        </div>
      </div>

      <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div class="space-y-4 rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5">
          <div class="flex items-center gap-2 text-sm font-semibold text-zinc-100">
            ${icon('Database', { size: 16, className: 'text-cyan-400' })}<span>Units, map & data</span>
          </div>

          <div class="flex items-center justify-between gap-3">
            <div>
              <div class="text-sm font-medium text-zinc-100">Distance & speed units</div>
              <div class="text-xs text-zinc-400">Applies across the live map and telemetry</div>
            </div>
            <div class="flex flex-wrap items-center justify-end gap-1 rounded-xl border border-white/10 bg-black p-1">
              ${([
                ['home_assistant', 'HA default'],
                ['imperial', 'Miles / mph'],
                ['metric', 'Kilometers'],
              ] as const).map(
                ([unit, label]) => html`<button
                  type="button"
                  ?disabled=${!canConfigure}
                  @click=${() => void panel.updateSettings({ unit_system: unit })}
                  class="min-h-[34px] whitespace-nowrap rounded-lg px-2.5 text-xs font-medium transition-colors disabled:opacity-40 ${snapshot
                    .settings.unitSystemSource === unit
                    ? 'bg-cyan-500 font-semibold text-black'
                    : 'text-zinc-400 hover:text-zinc-200'}"
                >${label}</button>`
              )}
            </div>
          </div>

          <div class="space-y-2.5 border-t border-white/[0.06] pt-2">
            <div class="flex items-start justify-between gap-3">
              <div>
                <div class="text-sm font-medium text-zinc-100">Map source</div>
                <div class="text-xs text-zinc-400">${mapSourceLabel(snapshot.settings.mapSourceConfigured)}</div>
              </div>
              <span class="shrink-0 rounded-full border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[10px] text-zinc-400">
                ${snapshot.settings.externalTilesConsent ? 'Network tiles allowed' : 'Offline only'}
              </span>
            </div>
            <div class="grid grid-cols-2 gap-1.5">
              <button
                type="button"
                ?disabled=${!canConfigure}
                @click=${() => void panel.updateMapSource('amoled', false, '', '')}
                class="min-h-[42px] rounded-lg border px-2.5 text-xs font-medium transition-colors disabled:opacity-40 ${snapshot
                  .settings.mapSourceConfigured === 'amoled'
                  ? 'border-cyan-400/50 bg-cyan-500/15 text-cyan-200'
                  : 'border-white/10 bg-black text-zinc-300 hover:border-white/20'}"
              >Offline AMOLED</button>
              <button
                type="button"
                ?disabled=${!canConfigure}
                @click=${() => void panel.updateMapSource('openfreemap_dark', true, '', '')}
                class="min-h-[42px] rounded-lg border px-2.5 text-xs font-medium transition-colors disabled:opacity-40 ${snapshot
                  .settings.mapSourceConfigured === 'openfreemap_dark' && snapshot.settings.externalTilesConsent
                  ? 'border-cyan-400/50 bg-cyan-500/15 text-cyan-200'
                  : 'border-white/10 bg-black text-zinc-300 hover:border-white/20'}"
              >${snapshot.settings.mapSourceConfigured === 'openfreemap_dark' && snapshot.settings.externalTilesConsent ? 'OpenFreeMap Dark' : 'Enable Dark (network)'}</button>
              <button
                type="button"
                ?disabled=${!canConfigure}
                @click=${() => void panel.updateMapSource('openfreemap_light', true, '', '')}
                class="min-h-[42px] rounded-lg border px-2.5 text-xs font-medium transition-colors disabled:opacity-40 ${snapshot
                  .settings.mapSourceConfigured === 'openfreemap_light' && snapshot.settings.externalTilesConsent
                  ? 'border-cyan-400/50 bg-cyan-500/15 text-cyan-200'
                  : 'border-white/10 bg-black text-zinc-300 hover:border-white/20'}"
              >${snapshot.settings.mapSourceConfigured === 'openfreemap_light' && snapshot.settings.externalTilesConsent ? 'OpenFreeMap Light' : 'Enable Light (network)'}</button>
              <a
                href="/config/integrations/integration/xlab_family_locator"
                class="flex min-h-[42px] items-center justify-center rounded-lg border border-white/10 bg-black px-2.5 text-center text-xs font-medium text-zinc-300 hover:border-white/20"
              >Self-hosted tiles</a>
            </div>
            ${snapshot.settings.mapSourceConfigured.startsWith('openfreemap_') && !snapshot.settings.externalTilesConsent
              ? html`<div class="rounded-lg border border-amber-500/30 bg-amber-950/25 p-3 text-[11px] leading-relaxed text-amber-100">
                  OpenFreeMap is selected but external tiles are disabled until you explicitly allow network tile requests.
                  The OpenFreeMap buttons above record consent and enable the real street map.
                </div>`
              : snapshot.settings.mapSourceConfigured === 'amoled'
                ? html`<div class="text-[11px] leading-relaxed text-zinc-500">
                    Offline AMOLED is the default: no basemap requests. Enable OpenFreeMap Dark for real
                    roads, labels, buildings and parks. The tile provider sees the viewed map area.
                  </div>`
                : html`<div class="text-[11px] leading-relaxed text-amber-400/80">
                    Network tiles are enabled. No family names, device IDs or GPS history are sent to the
                    map provider. © OpenStreetMap contributors · OpenMapTiles · OpenFreeMap attribution is displayed.
                  </div>`}
          </div>

          <div class="border-t border-white/[0.06] pt-2">
            ${toggleSwitch({
              label: 'Show place geofences',
              description: 'Uses real Home Assistant zones and integration-owned custom place centers/radii. No fictional geography is drawn.',
              checked: snapshot.settings.showPlaceGeofences,
              disabled: !canConfigure,
              onChange: (value) => void panel.updateSettings({ show_place_geofences: value }),
            })}
            ${toggleSwitch({
              label: 'Show GPS accuracy circles',
              description: 'Draws the accuracy radius reported by the mapped tracker.',
              checked: snapshot.settings.showAccuracy,
              disabled: !canConfigure,
              onChange: (value) => void panel.updateSettings({ show_accuracy: value }),
            })}
          </div>

          <div class="flex items-center justify-between gap-3 border-t border-white/[0.06] pt-2">
            <div>
              <div class="text-sm font-medium text-zinc-100">History retention</div>
              <div class="text-xs text-zinc-400">No location history is stored by v0.1.0</div>
            </div>
            <span class="whitespace-nowrap rounded-lg border border-white/10 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-500">Planned v0.2.0</span>
          </div>
        </div>

        <div class="space-y-3 rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5">
          <h3 class="text-sm font-semibold text-zinc-100">Notification preferences</h3>
          <p class="text-xs text-zinc-400">
            Push alerts, quiet hours and SOS bypass are not implemented in v0.1.0. Existing Home
            Assistant automations can notify you from the underlying entities today.
          </p>
          <div class="space-y-2 opacity-55">
            ${toggleSwitch({
              label: 'Home Assistant push alerts',
              description: 'Planned for v0.3.0',
              checked: false,
              disabled: true,
              onChange: () => undefined,
            })}
            ${toggleSwitch({
              label: 'Critical SOS bypasses quiet hours',
              description: 'Planned for v0.4.0',
              checked: false,
              disabled: true,
              onChange: () => undefined,
            })}
            ${toggleSwitch({
              label: 'Quiet hours',
              description: 'Planned for v0.3.0',
              checked: false,
              disabled: true,
              onChange: () => undefined,
            })}
          </div>
          <div class="rounded-xl border border-white/[0.08] bg-black/40 p-3 text-[11px] leading-relaxed text-zinc-500">
            No notification, emergency dispatch, crash detection or history purge is simulated.
            Unsupported actions are disabled rather than queued.
          </div>
        </div>
      </div>
    </div>
  `;
}
