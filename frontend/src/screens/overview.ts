import { html, nothing, type TemplateResult } from 'lit';

import { icon } from '@/components/ui/icons';
import {
  batteryInline,
  emptyState,
  memberAvatar,
  movementBadge,
  privacyNotice,
  signalStatusText,
} from '@/components/ui/primitives';
import type { XlabFamilyLocatorPanel } from '@/panel';
import type { FamilyMember } from '@/types/familyLocator';
import { formatDistance, formatRelativeTime, formatSpeed } from '@/utils/formatters';

function locationText(member: FamilyMember): string {
  if (!member.sharingEnabled) return 'Location sharing paused';
  if (member.zoneName) return member.zoneName;
  if (member.addressLabel) return member.addressLabel;
  if (member.locationLabel) return member.locationLabel;
  if (member.signalQuality === 'unavailable') return 'Device unavailable';
  if (member.signalQuality === 'unknown') return 'Location unknown';
  if (member.location) return 'Location name unavailable';
  return 'No location available';
}

function fitMap(event: Event): void {
  const root = (event.currentTarget as HTMLElement).closest('.xlab-overview');
  const map = root?.querySelector('xlab-locator-map') as
    | (HTMLElement & { fitFamily?: () => void })
    | null;
  map?.fitFamily?.();
}

export function renderOverview(panel: XlabFamilyLocatorPanel): TemplateResult {
  const snapshot = panel.snapshot!;
  const selected =
    snapshot.members.find((member) => member.id === panel.selectedMemberId) ??
    snapshot.members[0] ??
    null;
  const sharingCount = snapshot.members.filter((member) => member.sharingEnabled).length;
  const fewMembers = snapshot.members.length <= 2;

  if (snapshot.members.length === 0) {
    return html`
      <div class="h-full overflow-y-auto p-4 lg:p-6">
        <div class="mx-auto max-w-3xl space-y-4">
          ${emptyState({
            iconName: 'UserPlus',
            title: 'Enroll your first family member',
            description:
              'xLab Family Locator never auto-enrolls devices. Choose a person or device tracker entity, map optional sensors, and confirm that the participant consents.',
            action: html`<button
              type="button"
              class="inline-flex min-h-[42px] items-center gap-2 rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-black hover:bg-cyan-400"
              @click=${() => {
                panel.navigate('settings');
                void panel.loadAddMemberDiscovery();
              }}
            >${icon('Plus', { size: 15 })}<span>Add family member</span></button>`,
          })}
          <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5">
            <h3 class="font-display text-sm font-semibold text-zinc-100">Where is my data?</h3>
            <p class="mt-1.5 text-xs leading-relaxed text-zinc-400">
              This integration reads entity state from your local Home Assistant instance. It does
              not create a standalone app, cloud account, subscription or external location relay.
              Location data is protected by Home Assistant authentication, not end-to-end
              encryption.
            </p>
          </div>
        </div>
      </div>
    `;
  }

  return html`
    <div class="xlab-overview flex h-full w-full flex-col overflow-hidden lg:flex-row">
      <div class="relative ${fewMembers ? 'h-[50dvh]' : 'h-[40dvh]'} min-h-[260px] shrink-0 bg-black lg:h-full lg:min-h-0 lg:flex-1">
        <xlab-locator-map
          .members=${snapshot.members}
          .places=${snapshot.places}
          .settings=${snapshot.settings}
          .selectedMemberId=${panel.selectedMemberId}
          .showGeofences=${snapshot.settings.showPlaceGeofences}
          .showAccuracy=${snapshot.settings.showAccuracy}
          .focusNonce=${panel.overviewFocusNonce}
          .onSelectMember=${(memberId: string) => panel.focusOverview(memberId)}
          .onUseOfflineMap=${snapshot.viewer.canConfigure
            ? () => void panel.updateMapSource('amoled', false, '', '')
            : undefined}
        ></xlab-locator-map>

        <div class="absolute left-3 top-3 z-10 flex flex-wrap items-center gap-2">
          <button
            type="button"
            @click=${fitMap}
            class="inline-flex min-h-[40px] items-center gap-1.5 whitespace-nowrap rounded-xl border border-white/10 bg-[#0b0e12]/90 px-3 py-2 text-xs font-medium text-zinc-100 backdrop-blur-md transition-colors hover:bg-zinc-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          >${icon('Crosshair', { size: 14, className: 'text-cyan-400' })}<span>Fit Family</span></button>
          <button
            type="button"
            ?disabled=${!snapshot.viewer.canConfigure}
            @click=${() =>
              void panel.updateSettings({
                show_place_geofences: !snapshot.settings.showPlaceGeofences,
              })}
            aria-pressed=${snapshot.settings.showPlaceGeofences ? 'true' : 'false'}
            class="inline-flex min-h-[40px] items-center gap-1.5 whitespace-nowrap rounded-xl border px-3 py-2 text-xs font-medium backdrop-blur-md transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 disabled:cursor-not-allowed disabled:opacity-40 ${snapshot
              .settings.showPlaceGeofences
              ? 'border-cyan-400/40 bg-cyan-500/15 text-cyan-200'
              : 'border-white/10 bg-[#0b0e12]/90 text-zinc-400 hover:text-zinc-200'}"
          >${icon(snapshot.settings.showPlaceGeofences ? 'Eye' : 'EyeOff', { size: 14 })}<span>HA Zones</span></button>
          ${snapshot.settings.mapSource === 'amoled' && snapshot.viewer.canConfigure
            ? html`<button
                type="button"
                @click=${() => panel.navigate('settings')}
                class="inline-flex min-h-[40px] items-center gap-1.5 whitespace-nowrap rounded-xl border border-white/10 bg-[#0b0e12]/90 px-3 py-2 text-xs font-medium text-zinc-300 backdrop-blur-md transition-colors hover:text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                title="Enable a real dark street basemap in Settings"
              >${icon('Map', { size: 14 })}<span>Streets</span></button>`
            : nothing}
        </div>

        ${selected && selected.sharingEnabled && selected.movementState === 'driving'
          ? html`<div class="absolute bottom-4 left-4 right-4 z-10 hidden items-center justify-between gap-3 rounded-2xl border border-cyan-500/30 bg-[#0b0e12]/92 px-4 py-3 shadow-2xl backdrop-blur-md sm:flex lg:right-auto lg:w-[390px]">
              <div class="min-w-0">
                <div class="flex items-center gap-2 text-xs font-medium text-cyan-400">
                  ${icon('Navigation', { size: 14, className: 'shrink-0' })}
                  <span class="truncate">${selected.name} · ${formatSpeed(selected.speedMph, snapshot.settings.unitSystem)}</span>
                </div>
                <div class="mt-0.5 truncate text-xs text-zinc-300">
                  ${selected.zoneName ?? 'Outside known zones'} · live position
                </div>
              </div>
              <button
                type="button"
                @click=${() => panel.openLiveDriving(selected.id)}
                class="min-h-[38px] shrink-0 whitespace-nowrap rounded-xl bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-black transition-colors hover:bg-cyan-400"
              >Follow Drive</button>
            </div>`
          : nothing}
      </div>

      <aside
        aria-label="Family members"
        class="flex min-h-0 w-full flex-1 flex-col overflow-y-auto border-t border-white/[0.08] bg-black lg:h-full lg:w-[390px] lg:flex-none lg:border-l lg:border-t-0 xl:w-[420px]"
      >
        <div class="sticky top-0 z-10 flex items-center justify-between border-b border-white/[0.06] bg-black/95 px-4 py-3 backdrop-blur-md">
          <div>
            <h2 class="text-sm font-semibold text-zinc-100">Family Overview</h2>
            <p class="mt-0.5 text-xs text-zinc-400">
              ${sharingCount} of ${snapshot.members.length} sharing location
            </p>
          </div>
          <span class="text-xs tabular-nums text-zinc-400">${snapshot.places.length} HA zones</span>
        </div>

        <div class="space-y-2.5 p-3">
          <div class="grid grid-cols-3 gap-2">
            ${[
              ['Sharing', snapshot.members.filter((m) => m.sharingEnabled).length, 'Share2'],
              ['Fresh', snapshot.members.filter((m) => m.signalQuality === 'live').length, 'Radio'],
              ['Traveling', snapshot.members.filter((m) => ['driving', 'walking', 'cycling'].includes(m.movementState)).length, 'Navigation'],
              ['At places', snapshot.members.filter((m) => Boolean(m.zoneName)).length, 'MapPin'],
              ['Low battery', snapshot.members.filter((m) => m.batteryPercent !== null && m.batteryPercent <= 20).length, 'BatteryLow'],
              ['Stale', snapshot.members.filter((m) => ['stale', 'unavailable', 'unknown'].includes(m.signalQuality)).length, 'AlertTriangle'],
            ].map(([label, count]) => html`<div class="rounded-xl border border-white/[0.08] bg-[#0b0e12] p-2.5">
              <div class="text-[10px] uppercase tracking-wide text-zinc-500">${label}</div>
              <div class="mt-0.5 font-mono text-lg font-semibold tabular-nums text-zinc-100">${count}</div>
            </div>`)}
          </div>
          ${snapshot.members.map((member) => {
            const isSelected = member.id === panel.selectedMemberId;
            const speedText =
              member.speedMph !== null && (member.movementState !== 'unknown' || member.speedMph > 0)
                ? formatSpeed(member.speedMph, snapshot.settings.unitSystem)
                : null;
            return html`
              <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-3.5 transition-colors duration-150 ${isSelected
                ? 'border-cyan-400/50 bg-[#10161e]'
                : 'hover:border-white/15'}">
                <div
                  role="button"
                  tabindex="0"
                  class="cursor-pointer rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                  @click=${() => panel.focusOverview(member.id)}
                  @keydown=${(event: KeyboardEvent) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault();
                      panel.focusOverview(member.id);
                    }
                  }}
                >
                  <div class="flex items-start justify-between gap-3">
                    <div class="flex min-w-0 items-center gap-3">
                      ${memberAvatar(member, 'md')}
                      <div class="min-w-0">
                        <div class="flex items-center gap-2">
                          <span class="truncate text-sm font-semibold text-zinc-100">${member.name}</span>
                          ${privacyNotice()}
                        </div>
                        <div class="mt-0.5 truncate text-xs text-zinc-300">${locationText(member)}</div>
                        ${member.sharingEnabled &&
                        member.addressStreet &&
                        member.addressStreet !== locationText(member)
                          ? html`<div class="mt-0.5 truncate text-[11px] text-zinc-500">${member.addressStreet}</div>`
                          : nothing}
                        ${member.sharingEnabled && member.addressStale
                          ? html`<div class="mt-0.5 text-[11px] text-amber-400">Address sensor is stale; address hidden</div>`
                          : nothing}
                      </div>
                    </div>
                    <div class="shrink-0 text-right">
                      ${batteryInline(member.batteryPercent, member.isCharging)}
                      <div class="mt-0.5 text-[11px] tabular-nums text-zinc-500">
                        ${formatRelativeTime(member.lastUpdatedIso)}
                      </div>
                    </div>
                  </div>

                  <div class="mt-2.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-zinc-400">
                    ${member.movementState !== 'unknown'
                      ? html`${movementBadge(member.movementState)}<span aria-hidden="true">·</span>`
                      : nothing}
                    ${signalStatusText(member)}
                    ${speedText
                      ? html`<span aria-hidden="true">·</span><span class="font-mono tabular-nums text-cyan-300">${speedText}</span>`
                      : nothing}
                    ${member.distanceFromHomeMiles !== null
                      ? html`<span aria-hidden="true">·</span><span class="tabular-nums">${formatDistance(member.distanceFromHomeMiles, snapshot.settings.unitSystem)} from home</span>`
                      : nothing}
                  </div>

                  ${member.batteryPercent !== null && member.batteryPercent <= 20
                    ? html`<div class="mt-1.5 inline-flex items-center gap-1.5 text-xs text-amber-400">
                        ${icon('ShieldAlert', { size: 14, className: 'shrink-0' })}
                        <span>Low battery (${member.batteryPercent}%)</span>
                      </div>`
                    : nothing}
                  ${member.warnings.includes('tracker_missing')
                    ? html`<div class="mt-1.5 text-xs text-rose-400">Mapped tracker entity is missing.</div>`
                    : nothing}
                </div>

                <div class="mt-3 flex items-center justify-between gap-2 border-t border-white/[0.06] pt-2.5">
                  <div class="flex min-w-0 flex-wrap items-center gap-1.5">
                    <button
                      type="button"
                      @click=${() => panel.openMemberTrips(member.id)}
                      class="inline-flex min-h-[36px] items-center gap-1.5 whitespace-nowrap rounded-lg px-2.5 py-1.5 text-xs font-medium text-zinc-300 transition-colors hover:bg-white/[0.06] hover:text-white"
                    >${icon('History', { size: 14, className: 'text-zinc-400' })}<span>Trip History</span></button>
                    ${member.sharingEnabled &&
                    member.signalQuality !== 'live' &&
                    snapshot.viewer.canConfigure &&
                    snapshot.capabilities.locationUpdateRequest
                      ? html`<button
                          type="button"
                          ?disabled=${panel.requestCooldownRemaining(member.id) > 0}
                          @click=${() => void panel.requestLocationUpdate(member.id)}
                          class="inline-flex min-h-[36px] items-center gap-1.5 whitespace-nowrap rounded-lg px-2.5 py-1.5 text-xs font-medium text-amber-300 transition-colors hover:bg-amber-500/10 disabled:cursor-not-allowed disabled:opacity-50"
                          title="Ask the Companion app for a location update"
                        >${icon('RefreshCw', { size: 14 })}<span>${panel.requestCooldownRemaining(member.id) > 0 ? `Wait ${panel.requestCooldownRemaining(member.id)}s` : 'Request update'}</span></button>`
                      : nothing}
                  </div>
                  ${member.movementState === 'driving' && member.sharingEnabled
                    ? html`<button
                        type="button"
                        @click=${() => panel.openLiveDriving(member.id)}
                        class="inline-flex min-h-[36px] items-center gap-1.5 whitespace-nowrap rounded-lg border border-cyan-400/35 bg-cyan-500/15 px-3 py-1.5 text-xs font-semibold text-cyan-300 transition-colors hover:bg-cyan-500/25"
                      >${icon('Compass', { size: 14 })}<span>Follow Live</span>${icon('ChevronRight', { size: 14 })}</button>`
                    : html`<button
                        type="button"
                        @click=${() => panel.focusOverview(member.id)}
                        class="inline-flex min-h-[36px] items-center gap-1 whitespace-nowrap rounded-lg px-2.5 py-1.5 text-xs font-medium text-zinc-400 transition-colors hover:bg-white/[0.06] hover:text-zinc-100"
                      ><span>Focus Map</span>${icon('ChevronRight', { size: 14 })}</button>`}
                </div>
              </div>
            `;
          })}
        </div>
      </aside>
    </div>
  `;
}
