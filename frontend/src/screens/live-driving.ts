import { html, nothing, type TemplateResult } from 'lit';

import { icon } from '@/components/ui/icons';
import {
  batteryInline,
  emptyState,
  memberAvatar,
  movementBadge,
} from '@/components/ui/primitives';
import type { XlabFamilyLocatorPanel } from '@/panel';
import type { FamilyMember } from '@/types/familyLocator';
import {
  formatAccuracy,
  formatDistance,
  formatDuration,
  formatRelativeTime,
  formatSpeedValue,
  getEntityStatusLabel,
  getMinutesSince,
  getMovementSourceLabel,
} from '@/utils/formatters';

function staleReason(member: FamilyMember): string | null {
  if (!member.sharingEnabled) return 'Location sharing paused in xLab Family Locator';
  if (member.signalQuality === 'unavailable') return 'Mapped tracker entity is unavailable';
  if (member.signalQuality === 'unknown') return 'Location is currently unknown';
  if (member.signalQuality === 'stale') return 'Stale location signal';
  return null;
}

function sensorRow(label: string, entityId: string | null, status: string): TemplateResult {
  return html`
    <div class="flex items-start justify-between gap-3 text-xs">
      <span class="text-zinc-400">${label}</span>
      <span class="max-w-[62%] text-right">
        ${entityId
          ? html`<span class="block truncate font-mono text-[11px] text-zinc-200">${entityId}</span>`
          : html`<span class="text-zinc-500">Not mapped</span>`}
        <span class="block text-[11px] ${status === 'available' ? 'text-emerald-400' : 'text-amber-400'}">
          ${getEntityStatusLabel(status)}
        </span>
      </span>
    </div>
  `;
}

export function renderLiveDriving(panel: XlabFamilyLocatorPanel): TemplateResult {
  const snapshot = panel.snapshot!;
  if (snapshot.members.length === 0) {
    return html`<div class="h-full p-4 lg:p-6">
      ${emptyState({
        iconName: 'UserPlus',
        title: 'No family members enrolled',
        description: 'Live drive telemetry becomes available after a participant is enrolled with consent.',
        action: html`<button
          type="button"
          class="inline-flex min-h-[42px] items-center gap-2 rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-black"
          @click=${() => panel.navigate('settings')}
        >${icon('Plus', { size: 15 })}<span>Open settings</span></button>`,
      })}
    </div>`;
  }

  const activeMember =
    snapshot.members.find((member) => member.id === panel.selectedMemberId) ??
    snapshot.members.find((member) => member.movementState === 'driving') ??
    snapshot.members[0]!;
  const speedInfo = formatSpeedValue(activeMember.speedMph, snapshot.settings.unitSystem);
  const stale = staleReason(activeMember);
  const minutesSince = getMinutesSince(activeMember.lastUpdatedIso);
  const sourceLabel = getMovementSourceLabel(activeMember);
  const activeTrip =
    snapshot.trips.find(
      (trip) => trip.memberId === activeMember.id && trip.status === 'active'
    ) ?? null;
  const homePlace = snapshot.places.find((place) => place.category === 'home') ?? null;
  const route =
    panel.routingResult && panel.routingResult.memberId === activeMember.id
      ? panel.routingResult
      : null;

  return html`
    <div class="flex h-full w-full flex-col overflow-hidden lg:flex-row">
      <div class="relative h-[38dvh] min-h-[230px] shrink-0 bg-black lg:h-full lg:min-h-0 lg:flex-1">
        <xlab-locator-map
          .members=${snapshot.members}
          .places=${snapshot.places}
          .trips=${activeTrip ? [activeTrip] : []}
          .estimatedRoute=${route?.coordinates ?? []}
          .settings=${snapshot.settings}
          .selectedMemberId=${activeMember.id}
          .followMemberId=${panel.liveFollowEnabled ? activeMember.id : null}
          .showGeofences=${snapshot.settings.showPlaceGeofences}
          .showAccuracy=${snapshot.settings.showAccuracy}
          .focusNonce=${panel.liveFocusNonce}
          .onSelectMember=${(memberId: string) => {
            panel.selectedMemberId = memberId;
            panel.liveFocusNonce += 1;
          }}
          .onUseOfflineMap=${snapshot.viewer.canConfigure
            ? () => void panel.updateMapSource('amoled', false, '', '')
            : undefined}
        ></xlab-locator-map>

        <div class="absolute left-3 right-14 top-3 z-10 flex flex-wrap items-center gap-2">
          <button
            type="button"
            @click=${() => panel.navigate('overview')}
            class="inline-flex min-h-[40px] items-center gap-1.5 whitespace-nowrap rounded-xl border border-white/10 bg-[#0b0e12]/90 px-3 py-2 text-xs font-medium text-zinc-100 backdrop-blur-md transition-colors hover:bg-zinc-900"
          >${icon('ArrowLeft', { size: 14 })}<span>Overview</span></button>
          <button
            type="button"
            @click=${() => (panel.liveFollowEnabled = !panel.liveFollowEnabled)}
            aria-pressed=${panel.liveFollowEnabled ? 'true' : 'false'}
            class="inline-flex min-h-[40px] items-center gap-1.5 whitespace-nowrap rounded-xl border px-3 py-2 text-xs font-semibold backdrop-blur-md transition-colors ${panel
              .liveFollowEnabled
              ? 'border-cyan-400/50 bg-cyan-500/20 text-cyan-200'
              : 'border-white/10 bg-[#0b0e12]/90 text-zinc-300 hover:text-white'}"
          >${icon('Compass', { size: 14 })}<span>${panel.liveFollowEnabled ? 'Following Person' : 'Follow Paused'}</span></button>
          <button
            type="button"
            @click=${() => panel.toggleMapFullscreen()}
            class="inline-flex min-h-[40px] items-center gap-1.5 whitespace-nowrap rounded-xl border border-white/10 bg-[#0b0e12]/90 px-3 py-2 text-xs font-medium text-zinc-100 backdrop-blur-md transition-colors hover:bg-zinc-900"
          >${icon('Map', { size: 14 })}<span>Fullscreen</span></button>
        </div>

        ${stale
          ? html`<div class="absolute bottom-4 left-4 right-4 z-10 flex items-center gap-3 rounded-xl border border-amber-500/45 bg-amber-950/90 px-4 py-2.5 text-amber-200 backdrop-blur-md lg:right-auto lg:max-w-md">
              ${icon('AlertTriangle', { size: 16, className: 'shrink-0 text-amber-400' })}
              <div class="text-xs">
                <span class="font-semibold">${stale}</span>
                <span class="text-amber-300/90">
                  ${activeMember.lastUpdatedIso
                    ? ` · Last update ${formatRelativeTime(activeMember.lastUpdatedIso)}.`
                    : ''}
                  ${activeMember.sharingEnabled
                    ? ' Speed and movement may be outdated.'
                    : ' The Companion app may still report location to Home Assistant.'}
                </span>
              </div>
            </div>`
          : nothing}
      </div>

      <aside class="min-h-0 w-full flex-1 space-y-4 overflow-y-auto border-t border-white/[0.08] bg-black p-4 lg:h-full lg:w-[400px] lg:flex-none lg:border-l lg:border-t-0 xl:w-[430px]">
        <div class="flex items-center gap-2 overflow-x-auto pb-1">
          ${snapshot.members.map((member) => {
            const active = member.id === activeMember.id;
            return html`<button
              type="button"
              @click=${() => {
                panel.selectedMemberId = member.id;
                panel.liveFocusNonce += 1;
              }}
              class="inline-flex min-h-[40px] shrink-0 items-center gap-2 whitespace-nowrap rounded-xl border px-3 py-1.5 text-xs font-medium transition-colors ${active
                ? 'border-cyan-400/50 bg-cyan-500/15 text-cyan-200'
                : 'border-white/[0.08] bg-[#0b0e12] text-zinc-400 hover:text-zinc-200'}"
            >
              <span class="h-2 w-2 shrink-0 rounded-full" style=${`background-color:${member.movementState === 'driving' ? '#06B6D4' : '#64748B'}`}></span>
              <span>${member.name.split(' ')[0]}</span>
            </button>`;
          })}
        </div>

        <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-4">
          <div class="flex items-center justify-between gap-3">
            <div class="flex min-w-0 items-center gap-3">
              ${memberAvatar(activeMember, 'lg')}
              <div class="min-w-0">
                <h2 class="truncate text-base font-semibold text-zinc-100">${activeMember.name}</h2>
                <div class="mt-0.5 flex flex-wrap items-center gap-2">
                  ${activeMember.movementState !== 'unknown'
                    ? html`${movementBadge(activeMember.movementState)}<span class="text-zinc-600" aria-hidden="true">·</span>`
                    : nothing}
                  ${batteryInline(activeMember.batteryPercent, activeMember.isCharging)}
                </div>
              </div>
            </div>
            <div class="shrink-0 border-l border-white/[0.08] pl-3 text-right">
              <div class="font-mono text-3xl font-bold leading-none tabular-nums text-cyan-400">${speedInfo.value}</div>
              <div class="mt-1 font-mono text-[11px] text-zinc-400">${speedInfo.unit}</div>
            </div>
          </div>

          <div class="mt-4 space-y-2 border-t border-white/[0.06] pt-3">
            <div class="flex items-start justify-between gap-3 text-xs">
              <span class="text-zinc-400">Location</span>
              <span class="text-right font-medium text-zinc-100">
                ${activeMember.sharingEnabled
                  ? activeMember.zoneName ?? activeMember.addressLabel ?? activeMember.locationLabel ?? 'Location name unavailable'
                  : 'Sharing paused'}
              </span>
            </div>
            ${activeMember.sharingEnabled && activeMember.addressStreet
              ? html`<div class="flex items-start justify-between gap-3 text-xs">
                  <span class="text-zinc-400">Street</span>
                  <span class="text-right text-zinc-200">${activeMember.addressStreet}</span>
                </div>`
              : nothing}
            ${activeMember.sharingEnabled && activeMember.addressStale
              ? html`<div class="text-[11px] text-amber-400">Address sensor is stale; the address label is hidden until it updates.</div>`
              : nothing}
            <div class="flex items-center justify-between gap-3 text-xs">
              <span class="text-zinc-400">GPS accuracy</span>
              <span class="font-mono tabular-nums text-zinc-200">
                ${formatAccuracy(activeMember.location?.accuracyMeters ?? null, snapshot.settings.unitSystem)}
              </span>
            </div>
            <div class="flex items-center justify-between gap-3 text-xs">
              <span class="text-zinc-400">Last ping</span>
              <span class="font-mono tabular-nums ${stale ? 'font-semibold text-amber-400' : 'text-emerald-400'}">
                ${formatRelativeTime(activeMember.lastUpdatedIso)}
              </span>
            </div>
            <div class="flex items-center justify-between gap-3 text-xs">
              <span class="text-zinc-400">Device state</span>
              <span class="font-mono text-zinc-200">${activeMember.deviceState ?? '—'}</span>
            </div>
            ${activeMember.sharingEnabled &&
            activeMember.signalQuality !== 'live' &&
            snapshot.viewer.canConfigure &&
            snapshot.capabilities.locationUpdateRequest
              ? html`<div class="flex justify-end pt-1">
                  <button
                    type="button"
                    ?disabled=${panel.requestCooldownRemaining(activeMember.id) > 0}
                    @click=${() => void panel.requestLocationUpdate(activeMember.id)}
                    class="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-amber-400/35 bg-amber-500/10 px-3 py-1.5 text-xs font-medium text-amber-200 transition-colors hover:bg-amber-500/20 disabled:cursor-not-allowed disabled:opacity-50"
                  >${icon('RefreshCw', { size: 13 })}<span>${panel.requestCooldownRemaining(activeMember.id) > 0 ? `Try again in ${panel.requestCooldownRemaining(activeMember.id)}s` : 'Request location update'}</span></button>
                </div>`
              : nothing}
            ${sourceLabel
              ? html`<div class="flex items-center justify-between gap-3 text-xs">
                  <span class="text-zinc-400">Movement source</span>
                  <span class="text-right text-zinc-200">${sourceLabel}</span>
                </div>`
              : nothing}
            ${activeMember.speedSource
              ? html`<div class="flex items-center justify-between gap-3 text-xs">
                  <span class="text-zinc-400">Speed source</span>
                  <span class="font-mono text-[11px] text-zinc-200">${activeMember.speedSource === 'speed_sensor' ? 'Dedicated speed sensor' : 'device_tracker attribute (m/s)'}</span>
                </div>`
              : nothing}
          </div>
        </div>

        ${activeTrip
          ? html`<div class="rounded-2xl border border-cyan-400/30 bg-cyan-500/[0.06] p-4">
              <div class="flex items-center justify-between gap-2">
                <div class="flex items-center gap-1.5 text-xs font-semibold text-cyan-200">
                  ${icon('Route', { size: 14 })}<span>Active trip</span>
                </div>
                <button
                  type="button"
                  class="inline-flex min-h-[34px] items-center gap-1 rounded-lg border border-cyan-400/30 px-2.5 text-xs text-cyan-200 hover:bg-cyan-500/15"
                  @click=${() => panel.openMemberTrips(activeMember.id)}
                >${icon('History', { size: 13 })}<span>History</span></button>
              </div>
              <div class="mt-2 truncate text-sm font-medium text-zinc-100">
                ${activeTrip.startLabel} → ${activeTrip.endLabel}
              </div>
              <div class="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-zinc-400">
                <span>${activeTrip.recordedPoints} GPS points</span>
                <span aria-hidden="true">·</span>
                <span>${activeTrip.recordedPoints >= 2 ? `${activeTrip.dataCompletenessPercent.toFixed(0)}% sample coverage` : 'Insufficient GPS data'}</span>
                ${activeTrip.distanceEstimated
                  ? html`<span aria-hidden="true">·</span><span class="text-amber-300">Partial route</span>`
                  : nothing}
                ${activeTrip.sparseGps
                  ? html`<span aria-hidden="true">·</span><span class="text-amber-300">Sparse GPS</span>`
                  : nothing}
                <span aria-hidden="true">·</span>
                <span>Updated ${formatRelativeTime(activeTrip.lastUpdatedIso)}</span>
              </div>
              ${(activeTrip.hasEstimatedSegments || activeTrip.hasGpsGaps)
                ? html`<div class="mt-1 text-[11px] text-amber-300">Route includes a recorded GPS gap shown as a dashed line.</div>`
                : nothing}
              ${activeTrip.sparseGps
                ? html`<div class="mt-1 text-[11px] text-amber-200">Sparse GPS: route confidence is ${activeTrip.routeConfidence}; distance between recorded points is estimated.</div>`
                : nothing}
            </div>`
          : nothing}

        <div class="grid grid-cols-3 gap-2.5">
          <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-3">
            <div class="flex items-center gap-1.5 text-[11px] text-zinc-400">
              ${icon('Clock', { size: 14, className: 'text-cyan-400' })}<span>ETA home</span>
            </div>
            <div class="mt-1.5 font-mono text-lg font-semibold tabular-nums text-zinc-100">${route ? `${Math.round(route.durationMinutes)} min` : '—'}</div>
            <div class="truncate text-[11px] text-zinc-500">${route ? `${formatDistance(route.distanceMiles, snapshot.settings.unitSystem)} · estimated road` : snapshot.settings.routingAvailable ? 'Calculate optional route' : 'Routing disabled'}</div>
            ${snapshot.settings.routingAvailable && homePlace
              ? html`<button type="button" ?disabled=${panel.routingLoading} class="mt-1.5 min-h-[28px] rounded-md border border-violet-400/30 px-2 text-[10px] text-violet-200 disabled:opacity-50" @click=${() => (route ? panel.clearRoute() : void panel.routeToPlace(activeMember.id, homePlace.id))}>${route ? 'Hide route' : panel.routingLoading ? 'Routing…' : 'Route home'}</button>`
              : nothing}
          </div>
          <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-3">
            <div class="flex items-center gap-1.5 text-[11px] text-zinc-400">
              ${icon('Route', { size: 14, className: 'text-emerald-400' })}<span>Home</span>
            </div>
            <div class="mt-1.5 font-mono text-lg font-semibold tabular-nums text-zinc-100">
              ${activeTrip
                ? activeTrip.distanceAvailable && activeTrip.distanceMiles !== null
                  ? `${activeTrip.distanceEstimated ? '~' : ''}${formatDistance(activeTrip.distanceMiles, snapshot.settings.unitSystem)}`
                  : 'Unavailable'
                : formatDistance(activeMember.distanceFromHomeMiles, snapshot.settings.unitSystem)}
            </div>
            <div class="truncate text-[11px] text-zinc-500">${activeTrip ? 'Trip distance' : 'From home · straight-line'}</div>
          </div>
          <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-3">
            <div class="flex items-center gap-1.5 text-[11px] text-zinc-400">
              ${icon('Timer', { size: 14, className: 'text-zinc-300' })}<span>Duration</span>
            </div>
            <div class="mt-1.5 font-mono text-lg font-semibold tabular-nums text-zinc-100">
              ${activeTrip ? formatDuration(Math.round(activeTrip.durationMinutes)) : '—'}
            </div>
            <div class="truncate text-[11px] text-zinc-500">
              ${activeTrip ? 'Active trip' : 'No active trip'}
            </div>
          </div>
        </div>

        <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-4">
          <div class="mb-3 flex items-center justify-between">
            <h3 class="text-xs font-semibold text-zinc-300">Live sensor provenance</h3>
            <span class="inline-flex items-center gap-1 text-[11px] text-cyan-400">
              ${icon('Radio', { size: 12 })}<span>Home Assistant state</span>
            </span>
          </div>
          <div class="space-y-2.5">
            ${sensorRow('Tracker', activeMember.trackerEntityId, activeMember.sensors.tracker.status)}
            ${sensorRow('Battery', activeMember.batteryEntityId, activeMember.sensors.battery.status)}
            ${sensorRow('Charging', activeMember.chargingEntityId, activeMember.sensors.charging.status)}
            ${sensorRow('Activity', activeMember.activityEntityId, activeMember.sensors.activity.status)}
            ${sensorRow('Speed', activeMember.speedEntityId, activeMember.sensors.speed.status)}
            ${sensorRow('Address', activeMember.addressEntityId, activeMember.sensors.address.status)}
          </div>
          <p class="mt-3 border-t border-white/[0.06] pt-3 text-[11px] leading-relaxed text-zinc-500">
            ${minutesSince !== null
              ? `The tracker last updated ${minutesSince} minute${minutesSince === 1 ? '' : 's'} ago. A missing update does not prove the phone is offline or powered off.`
              : 'No tracker update timestamp is available.'}
            Street names and ETA are not inferred without explicit routing/geocoding consent.
          </p>
        </div>
      </aside>
    </div>
  `;
}
