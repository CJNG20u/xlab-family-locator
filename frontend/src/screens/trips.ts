import { html, nothing, type TemplateResult } from 'lit';

import { icon } from '@/components/ui/icons';
import { errorBanner, memberAvatar } from '@/components/ui/primitives';
import type { XlabFamilyLocatorPanel } from '@/panel';
import type { TripMovementType, TripRecord, UnitSystem } from '@/types/familyLocator';
import {
  formatClockTime,
  formatDayAndTime,
  formatDistance,
  formatDuration,
  formatRelativeTime,
  formatSpeed,
} from '@/utils/formatters';

const DATE_FILTERS = [
  ['today', 'Today'],
  ['24h', '24h'],
  ['3d', '3d'],
  ['7d', '7d'],
  ['custom', 'Custom'],
] as const;

function movementLabel(type: TripMovementType, source: string): string {
  if (type === 'driving' && (source === 'estimated_speed' || source === 'speed_activity_conflict')) {
    return 'Estimated driving';
  }
  switch (type) {
    case 'driving':
      return 'Driving';
    case 'walking':
      return 'Walking';
    case 'cycling':
      return 'Cycling';
    case 'running':
      return 'Running';
    case 'stationary':
      return 'Stationary';
    default:
      return 'Movement unknown';
  }
}

function tripDistanceLabel(trip: TripRecord, unitSystem: UnitSystem): string {
  if (!trip.distanceAvailable || trip.distanceMiles === null) return 'Distance unavailable';
  return `${trip.distanceEstimated ? '~' : ''}${formatDistance(trip.distanceMiles, unitSystem)}`;
}

function tripSpeedLabel(speed: number | null, unitSystem: UnitSystem): string {
  return speed === null ? 'Speed unavailable' : formatSpeed(speed, unitSystem);
}


function movementIcon(type: TripMovementType): 'Car' | 'Footprints' | 'Bike' | 'HelpCircle' | 'MapPin' {
  switch (type) {
    case 'driving':
      return 'Car';
    case 'walking':
    case 'running':
      return 'Footprints';
    case 'cycling':
      return 'Bike';
    case 'stationary':
      return 'MapPin';
    default:
      return 'HelpCircle';
  }
}


export function renderTrips(panel: XlabFamilyLocatorPanel): TemplateResult {
  const snapshot = panel.snapshot!;
  const selectedTrip =
    panel.tripsData.find((trip) => trip.id === panel.tripsSelectedId) ??
    panel.tripsData[0] ??
    null;
  const activeTrips = panel.tripsData.filter((trip) => trip.status === 'active');
  const mapTrips = selectedTrip
    ? [selectedTrip]
    : activeTrips.length > 0
      ? activeTrips
      : panel.tripsData.slice(0, 5);
  const totalDistance = formatDistance(
    panel.tripsTotalDistance,
    snapshot.settings.unitSystem
  );
  const totalDuration = formatDuration(Math.round(panel.tripsTotalDuration));
  const playbackTrip = panel.tripsData.find((trip) => trip.id === panel.tripPlaybackId) ?? null;
  const playbackElapsed = playbackTrip && playbackTrip.routePoints.length > 1
    ? Math.round(playbackTrip.durationMinutes * panel.tripPlaybackIndex / (playbackTrip.routePoints.length - 1))
    : 0;
  const totalRecordedDistance = formatDistance(
    panel.tripsTotalRecordedDistance,
    snapshot.settings.unitSystem
  );
  const totalEstimatedDistance = formatDistance(
    panel.tripsTotalEstimatedDistance,
    snapshot.settings.unitSystem
  );
  const summaryDistance = panel.tripsTotalDistanceAvailable
    ? `${panel.tripsTotalEstimatedDistance > 0 ? '~' : ''}${totalDistance}${panel.tripsTotalEstimatedDistance > 0 ? ' estimated' : ''}`
    : 'Distance unavailable';

  return html`
    <div class="flex h-full w-full flex-col overflow-hidden lg:flex-row">
      <div class="relative h-[40dvh] min-h-[240px] shrink-0 bg-black lg:h-full lg:min-h-0 lg:flex-1">
        <xlab-locator-map
          .members=${snapshot.members}
          .places=${snapshot.places}
          .trips=${mapTrips}
          .playbackPosition=${panel.tripPlaybackPosition}
          .settings=${snapshot.settings}
          .selectedMemberId=${selectedTrip?.status === 'active' ? selectedTrip.memberId : null}
          .showGeofences=${snapshot.settings.showPlaceGeofences}
          .showAccuracy=${snapshot.settings.showAccuracy}
          .focusNonce=${panel.tripsFocusNonce}
          .onUseOfflineMap=${snapshot.viewer.canConfigure
            ? () => void panel.updateMapSource('amoled', false, '', '')
            : undefined}
        ></xlab-locator-map>
      </div>

      <aside class="flex min-h-0 w-full flex-1 flex-col overflow-y-auto border-t border-white/[0.08] bg-black lg:h-full lg:w-[420px] lg:flex-none lg:border-l lg:border-t-0 xl:w-[460px]">
        <div class="sticky top-0 z-10 space-y-3 border-b border-white/[0.06] bg-black/95 p-4 backdrop-blur-md">
          <div class="flex items-start justify-between gap-2">
            <div>
              <h2 class="text-sm font-semibold text-zinc-100">Trip History</h2>
              <p class="mt-0.5 text-xs tabular-nums text-zinc-400">
                ${panel.tripsTotal} trip${panel.tripsTotal === 1 ? '' : 's'} · ${summaryDistance} · ${totalDuration}${panel.tripsTotalDistancePartial ? ' · partial total' : ''}
              </p>
              ${panel.tripsTotalDistanceAvailable && (panel.tripsTotalEstimatedDistance > 0 || panel.tripsDistanceUnavailableCount > 0)
                ? html`<p class="mt-0.5 text-[10px] text-zinc-500">Recorded ${totalRecordedDistance} · Estimated across gaps ${totalEstimatedDistance}${panel.tripsDistanceUnavailableCount > 0 ? ` · ${panel.tripsDistanceUnavailableCount} trip(s) lack distance` : ''}</p>`
                : nothing}
            </div>
            <div class="flex flex-wrap items-center justify-end gap-1.5">
              <button type="button" class="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-white/10 px-2.5 text-xs text-zinc-300 hover:bg-white/5 disabled:opacity-50" ?disabled=${panel.tripsLoading} @click=${() => void panel.loadTrips()}>${icon('RefreshCw', { size: 13, className: panel.tripsLoading ? 'animate-spin' : '' })}<span>Refresh</span></button>
              <select aria-label="Export trip history" class="min-h-[34px] rounded-lg border border-white/10 bg-[#0b0e12] px-2 text-xs text-zinc-300" @change=${(event: Event) => { const value = (event.target as HTMLSelectElement).value as 'csv' | 'gpx' | ''; if (value) void panel.exportTrips(value); (event.target as HTMLSelectElement).value = ''; }}>
                <option value="">Export…</option>
                <option value="csv">Export CSV</option>
                <option value="gpx">Export GPX</option>
              </select>
              <div class="relative">
                <button type="button" class="flex min-h-[34px] min-w-[34px] items-center justify-center rounded-lg border border-white/10 text-zinc-300 hover:bg-white/5" aria-label="Trip actions" @click=${() => (panel.tripsMenuOpen = !panel.tripsMenuOpen)}>${icon('ListFilter', { size: 14 })}</button>
                ${panel.tripsMenuOpen
                  ? html`<div class="absolute right-0 top-full z-20 mt-1 w-44 rounded-xl border border-white/10 bg-[#0b0e12] p-1 shadow-2xl">
                      <button type="button" class="w-full rounded-lg px-2.5 py-2 text-left text-[11px] text-rose-300 hover:bg-white/5" @click=${() => { panel.tripsMenuOpen = false; panel.pendingDeleteVisibleTrips = true; }}>Delete visible trips</button>
                    </div>`
                  : nothing}
              </div>
            </div>
          </div>

          <div role="group" aria-label="Date range filter" class="grid grid-cols-5 gap-1 rounded-xl border border-white/[0.08] bg-[#0b0e12] p-1">
            ${DATE_FILTERS.map(
              ([key, label]) => html`<button
                type="button"
                @click=${() => {
                  panel.tripsDateFilter = key;
                  void panel.loadTrips();
                }}
                class="min-h-[34px] whitespace-nowrap rounded-lg text-xs font-medium transition-colors ${panel
                  .tripsDateFilter === key
                  ? 'bg-cyan-500 font-semibold text-black'
                  : 'text-zinc-400 hover:text-zinc-200'}"
              >${label}</button>`
            )}
          </div>

          ${panel.tripsDateFilter === 'custom'
            ? html`<div class="grid grid-cols-2 gap-2">
                <label class="block text-[11px] text-zinc-400">
                  From
                  <input
                    type="date"
                    .value=${panel.tripsCustomStart}
                    @change=${(event: Event) => {
                      panel.tripsCustomStart = (event.target as HTMLInputElement).value;
                      void panel.loadTrips();
                    }}
                    class="mt-1 w-full rounded-lg border border-white/10 bg-[#0b0e12] px-2.5 py-1.5 font-mono text-xs text-zinc-100"
                  />
                </label>
                <label class="block text-[11px] text-zinc-400">
                  To
                  <input
                    type="date"
                    .value=${panel.tripsCustomEnd}
                    @change=${(event: Event) => {
                      panel.tripsCustomEnd = (event.target as HTMLInputElement).value;
                      void panel.loadTrips();
                    }}
                    class="mt-1 w-full rounded-lg border border-white/10 bg-[#0b0e12] px-2.5 py-1.5 font-mono text-xs text-zinc-100"
                  />
                </label>
              </div>`
            : nothing}

          <div class="flex items-center gap-1.5 overflow-x-auto pb-0.5">
            <button
              type="button"
              @click=${() => {
                panel.tripsMemberFilter = 'all';
                void panel.loadTrips();
              }}
              class="min-h-[34px] shrink-0 whitespace-nowrap rounded-lg border px-3 py-1 text-xs font-medium transition-colors ${panel
                .tripsMemberFilter === 'all'
                ? 'border-zinc-100 bg-zinc-100 font-semibold text-black'
                : 'border-white/[0.08] bg-[#0b0e12] text-zinc-400 hover:text-zinc-200'}"
            >Everyone</button>
            ${snapshot.members.map(
              (member) => html`<button
                type="button"
                @click=${() => {
                  panel.tripsMemberFilter = member.id;
                  void panel.loadTrips();
                }}
                class="min-h-[34px] shrink-0 whitespace-nowrap rounded-lg border px-3 py-1 text-xs font-medium transition-colors ${panel
                  .tripsMemberFilter === member.id
                  ? 'border-cyan-400/50 bg-cyan-500/20 text-cyan-200'
                  : 'border-white/[0.08] bg-[#0b0e12] text-zinc-400 hover:text-zinc-200'}"
              >${member.name.split(' ')[0]}</button>`
            )}
          </div>
          ${panel.pendingDeleteVisibleTrips
            ? html`<div class="flex flex-wrap items-center justify-end gap-2 border-t border-rose-500/20 pt-2 text-[11px] text-rose-200">
                Delete ${panel.tripsData.length} visible trip records?
                <button type="button" class="rounded-md border border-white/10 px-2 py-1 text-zinc-300" @click=${() => (panel.pendingDeleteVisibleTrips = false)}>Cancel</button>
                <button type="button" class="rounded-md bg-rose-600 px-2 py-1 font-semibold text-white" @click=${() => void panel.removeVisibleTrips()}>Delete visible</button>
              </div>`
            : nothing}
          <div class="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-white/[0.06] pt-2 text-[11px] text-zinc-300" aria-label="Route legend">
            <span class="inline-flex items-center gap-1.5 text-emerald-300">
              <span class="inline-block h-0.5 w-5 rounded-full bg-emerald-400"></span>
              Recorded segment
            </span>
            <span class="inline-flex items-center gap-1.5 text-amber-300">
              <span class="inline-block w-5 border-t-2 border-dashed border-amber-400"></span>
              Estimated GPS gap
            </span>
            <span class="inline-flex items-center gap-1.5 text-zinc-300">
              <span class="inline-block h-1.5 w-1.5 rounded-full bg-zinc-200"></span>
              Recorded point
            </span>
            <span class="inline-flex items-center gap-1.5 text-zinc-400">
              ${icon('MapPinned', { size: 12 })} Start / end
            </span>
          </div>
        </div>

        ${playbackTrip
          ? html`<div class="sticky top-[var(--trips-header-height,0px)] z-10 border-b border-cyan-400/20 bg-[#081018]/95 px-3 py-2 backdrop-blur-md">
              <div class="flex flex-wrap items-center justify-between gap-2 text-[11px] text-zinc-300">
                <div class="flex items-center gap-2">
                  <button type="button" class="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-500 text-black" aria-label=${panel.tripPlaybackPlaying ? 'Pause playback' : 'Play playback'} @click=${() => panel.toggleTripPlayback()}>${icon(panel.tripPlaybackPlaying ? 'Pause' : 'Play', { size: 14 })}</button>
                  <span><strong>Playback</strong> · started ${formatClockTime(playbackTrip.startedAtIso)} · point ${panel.tripPlaybackIndex + 1}/${playbackTrip.routePoints.length} · ~${playbackElapsed} min</span>
                </div>
                <div class="flex items-center gap-1.5">
                  ${[1, 2, 4].map((speed) => html`<button type="button" class="rounded border px-1.5 py-0.5 ${panel.tripPlaybackSpeed === speed ? 'border-cyan-400/50 text-cyan-200' : 'border-white/10 text-zinc-500'}" @click=${() => panel.setTripPlaybackSpeed(speed)}>${speed}×</button>`)}
                  <button type="button" class="rounded border border-white/10 px-1.5 py-0.5 text-zinc-400" @click=${() => panel.stopTripPlayback()}>Exit</button>
                </div>
              </div>
              <input type="range" min="0" max=${Math.max(0, playbackTrip.routePoints.length - 1)} .value=${String(panel.tripPlaybackIndex)} @input=${(event: Event) => panel.seekTripPlayback(Number((event.target as HTMLInputElement).value))} class="mt-1.5 w-full accent-cyan-400" aria-label="Trip playback timeline" />
            </div>`
          : nothing}

        <div class="space-y-3 p-3">
          ${panel.tripsError ? errorBanner(panel.tripsError) : nothing}
          ${!panel.tripsRecorderAvailable
            ? html`<div class="rounded-xl border border-amber-500/35 bg-amber-950/25 px-4 py-3 text-xs leading-relaxed text-amber-100">
                Home Assistant Recorder is unavailable. Showing only integration-owned trip records that are still stored.
                Underlying Recorder history is not accessed or modified.
              </div>`
            : nothing}
          ${panel.tripsSource === 'integration_store' && panel.tripsRecorderAvailable
            ? html`<div class="rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2 text-[11px] text-zinc-400">
                Some results come from integration-owned trip records; Recorder history may be excluded or purged.
              </div>`
            : nothing}
          ${panel.tripsTruncated
            ? html`<div class="rounded-xl border border-amber-500/30 bg-amber-950/20 px-3 py-2 text-[11px] text-amber-200">
                Historical results were truncated at the maximum sample count. Reduce the date range for complete data.
              </div>`
            : nothing}
          ${panel.tripsMessage
            ? html`<div class="rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2 text-xs text-zinc-400">${panel.tripsMessage}</div>`
            : nothing}

          ${panel.tripsLoading && panel.tripsData.length === 0
            ? html`<div class="flex items-center justify-center gap-2 rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-8 text-xs text-zinc-400">
                ${icon('LoaderCircle', { size: 16, className: 'animate-spin text-cyan-400' })}<span>Reading bounded Recorder history…</span>
              </div>`
            : panel.tripsData.length === 0
              ? html`<div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-6 text-center">
                  <div class="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl border border-white/10 bg-white/[0.04] text-cyan-400">
                    ${icon('Route', { size: 20 })}
                  </div>
                  <p class="text-sm font-medium text-zinc-200">No trips in this range</p>
                  <p class="mx-auto mt-1 max-w-sm text-xs leading-relaxed text-zinc-400">
                    ${panel.tripsMessage ??
                    'Try expanding the date window, selecting Everyone, or verify that your Recorder includes the mapped tracker.'}
                  </p>
                </div>`
              : panel.tripsData.map((trip) => {
                  const member = snapshot.members.find((item) => item.id === trip.memberId);
                  const selected = trip.id === panel.tripsSelectedId;
                  const expanded = trip.id === panel.tripsExpandedId;
                  return html`<div
                    class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-3.5 transition-colors ${selected
                      ? 'border-cyan-400/50 bg-[#10161e]'
                      : 'hover:border-white/15'}"
                  >
                    <button
                      type="button"
                      @click=${() => panel.selectTrip(trip.id)}
                      aria-expanded=${expanded ? 'true' : 'false'}
                      class="w-full rounded-xl text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                    >
                      <div class="flex items-start justify-between gap-3">
                        <div class="flex min-w-0 items-start gap-2.5">
                          ${member ? memberAvatar(member, 'sm') : nothing}
                          <div class="min-w-0">
                            <div class="flex flex-wrap items-center gap-2 text-xs text-zinc-400">
                              <span class="tabular-nums">${member?.name ?? 'Unknown'} · ${formatDayAndTime(trip.startedAtIso)}</span>
                              ${trip.status === 'active'
                                ? html`<span class="rounded-full border border-cyan-400/40 bg-cyan-400/10 px-1.5 py-0.5 text-[10px] font-semibold text-cyan-300">Ongoing</span>`
                                : nothing}
                            </div>
                            <div class="mt-0.5 truncate text-sm font-semibold text-zinc-100">
                              ${trip.startLabel} → ${trip.endLabel}
                            </div>
                            <div class="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-zinc-400">
                              <span class="inline-flex items-center gap-1 text-zinc-200">
                                ${icon(movementIcon(trip.movementType), { size: 12 })}
                                ${movementLabel(trip.movementType, trip.movementSource)}
                              </span>
                              <span aria-hidden="true">·</span>
                              <span class="font-mono tabular-nums ${trip.distanceAvailable ? '' : 'text-amber-300'}">${tripDistanceLabel(trip, snapshot.settings.unitSystem)}</span>
                              <span aria-hidden="true">·</span>
                              <span class="font-mono tabular-nums">${formatDuration(Math.round(trip.durationMinutes))}</span>
                              <span aria-hidden="true">·</span>
                              <span>${trip.recordedPoints} GPS points</span>
                              ${trip.stopMinutes > 0 ? html`<span aria-hidden="true">·</span><span>${Math.round(trip.stopMinutes)}m stopped</span>` : nothing}
                              ${trip.interrupted ? html`<span aria-hidden="true">·</span><span class="text-rose-300">Interrupted</span>` : nothing}
                              ${trip.distanceEstimated
                                ? html`<span aria-hidden="true">·</span><span class="text-amber-400">Partial route</span>`
                                : nothing}
                              ${trip.sparseGps
                                ? html`<span aria-hidden="true">·</span><span class="text-amber-300">Sparse GPS</span>`
                                : nothing}
                            </div>
                          </div>
                        </div>
                        <span class="shrink-0 text-zinc-500">
                          ${icon(expanded ? 'ChevronUp' : 'ChevronDown', { size: 15 })}
                        </span>
                      </div>

                      <div class="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-zinc-500">
                        <span>${trip.status === 'active' ? `Updated ${formatRelativeTime(trip.lastUpdatedIso)}` : `Ended ${formatClockTime(trip.endedAtIso ?? trip.lastUpdatedIso)}`}</span>
                        <span aria-hidden="true">·</span>
                        <span>${trip.recordedPoints >= 2 ? `Temporal coverage ${trip.dataCompletenessPercent.toFixed(0)}% · ${trip.recordedPoints} samples · ${trip.averageSampleIntervalSeconds !== null ? `${Math.round(trip.averageSampleIntervalSeconds)}s avg interval` : 'interval unknown'}` : 'Insufficient GPS data'}</span>
                        <span aria-hidden="true">·</span>
                        <span class="${trip.routeConfidence === 'low' || trip.routeConfidence === 'unavailable' ? 'text-amber-300' : 'text-zinc-400'}">
                          ${trip.routeConfidence === 'unavailable' ? 'Route unavailable' : `${trip.routeConfidence[0]?.toUpperCase()}${trip.routeConfidence.slice(1)} route confidence`}
                        </span>
                        ${trip.status === 'completed' && (trip.hasEstimatedSegments || trip.hasGpsGaps)
                          ? html`<span aria-hidden="true">·</span><span class="text-amber-400">Includes GPS gap (dashed bridge)</span>`
                          : nothing}
                      </div>
                    </button>

                    ${expanded
                      ? html`<div class="mt-3 space-y-3 border-t border-white/[0.06] pt-3">
                          <div class="grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
                            <div class="rounded-xl border border-white/[0.06] bg-black/50 p-2.5">
                              <div class="text-[11px] text-zinc-400">Distance</div>
                              <div class="mt-1 font-mono font-semibold tabular-nums ${trip.distanceAvailable ? 'text-zinc-100' : 'text-amber-300'}">${tripDistanceLabel(trip, snapshot.settings.unitSystem)}</div>
                              ${trip.distanceEstimated
                                ? html`<div class="mt-0.5 text-[10px] text-amber-400">Estimated across GPS gap</div>`
                                : nothing}
                            </div>
                            <div class="rounded-xl border border-white/[0.06] bg-black/50 p-2.5">
                              <div class="text-[11px] text-zinc-400">Duration</div>
                              <div class="mt-1 font-mono font-semibold tabular-nums text-zinc-100">${formatDuration(Math.round(trip.durationMinutes))}</div>
                            </div>
                            <div class="rounded-xl border border-white/[0.06] bg-black/50 p-2.5">
                              <div class="text-[11px] text-zinc-400">Avg speed</div>
                              <div class="mt-1 font-mono font-semibold tabular-nums text-zinc-100">${tripSpeedLabel(trip.avgSpeedMph, snapshot.settings.unitSystem)}</div>
                            </div>
                            <div class="rounded-xl border border-white/[0.06] bg-black/50 p-2.5">
                              <div class="text-[11px] text-zinc-400">Max speed</div>
                              <div class="mt-1 font-mono font-semibold tabular-nums text-cyan-300">${tripSpeedLabel(trip.maxSpeedMph, snapshot.settings.unitSystem)}</div>
                            </div>
                          </div>

                          <div class="rounded-xl border border-white/[0.08] bg-black/50 p-3">
                            <div class="flex flex-wrap items-center justify-between gap-2">
                              <div class="text-[11px] text-zinc-400">Trip playback · ${trip.routePoints.length} recorded points</div>
                              <div class="flex items-center gap-1.5">
                                <button type="button" class="min-h-[32px] rounded-lg border border-cyan-400/30 bg-cyan-500/10 px-2.5 text-[11px] text-cyan-200" @click=${() => panel.startTripPlayback(trip.id)}>${icon('Play', { size: 12 })}<span class="ml-1">Play</span></button>
                                ${panel.tripPlaybackId === trip.id
                                  ? html`<button type="button" class="min-h-[32px] rounded-lg border border-white/10 px-2.5 text-[11px] text-zinc-300" @click=${() => panel.toggleTripPlayback()}>${panel.tripPlaybackPlaying ? 'Pause' : 'Resume'}</button>
                                      <button type="button" class="min-h-[32px] rounded-lg border border-white/10 px-2.5 text-[11px] text-zinc-300" @click=${() => panel.stopTripPlayback()}>Stop</button>`
                                  : nothing}
                              </div>
                            </div>
                            ${panel.tripPlaybackId === trip.id
                              ? html`<div class="mt-2 space-y-2">
                                  <input type="range" min="0" max=${Math.max(0, trip.routePoints.length - 1)} .value=${String(panel.tripPlaybackIndex)} @input=${(event: Event) => panel.seekTripPlayback(Number((event.target as HTMLInputElement).value))} class="w-full accent-cyan-400" aria-label="Trip playback timeline" />
                                  <div class="flex items-center justify-between text-[11px] text-zinc-500">
                                    <span>Point ${panel.tripPlaybackIndex + 1} / ${trip.routePoints.length}</span>
                                    <span class="flex gap-1">${[1, 2, 4].map((speed) => html`<button type="button" class="rounded border px-1.5 py-0.5 ${panel.tripPlaybackSpeed === speed ? 'border-cyan-400/40 text-cyan-200' : 'border-white/10 text-zinc-500'}" @click=${() => panel.setTripPlaybackSpeed(speed)}>${speed}×</button>`)}</span>
                                  </div>
                                </div>`
                              : nothing}
                          </div>

                          <div class="space-y-1 text-xs text-zinc-400">
                            ${trip.sparseGps
                              ? html`<div class="rounded-lg border border-amber-400/25 bg-amber-500/[0.07] px-2.5 py-2 text-[11px] leading-relaxed text-amber-100">
                                  <strong>Sparse GPS:</strong> ${trip.recordedPoints} samples over ${formatDuration(Math.round(trip.durationMinutes))}.
                                  Temporal coverage is ${trip.dataCompletenessPercent.toFixed(0)}%, but route confidence is ${trip.routeConfidence} (${trip.routeConfidencePercent}%).
                                  Recorded points are real; distance and movement between them are estimates.
                                </div>`
                              : nothing}
                            ${trip.distanceEstimated
                              ? html`<div class="rounded-lg border border-amber-400/20 bg-amber-500/[0.06] px-2.5 py-2 text-[11px] leading-relaxed text-amber-200">
                                  Partial route: ${trip.recordedDistanceMiles !== null ? formatDistance(trip.recordedDistanceMiles, snapshot.settings.unitSystem) : 'some distance'} was recorded continuously. The remaining distance is a GPS-gap estimate between recorded points, not a road route.
                                </div>`
                              : nothing}
                            <div class="flex items-start gap-2">
                              ${icon('MapPin', { size: 13, className: 'mt-0.5 shrink-0 text-emerald-400' })}
                              <span>Start: ${trip.startLabel}${trip.startAddress && trip.startAddress !== trip.startLabel ? ` · ${trip.startAddress}` : ''}</span>
                            </div>
                            <div class="flex items-start gap-2">
                              ${icon('Waypoints', { size: 13, className: 'mt-0.5 shrink-0 text-rose-400' })}
                              <span>End: ${trip.endLabel}${trip.endAddress && trip.endAddress !== trip.endLabel ? ` · ${trip.endAddress}` : ''}</span>
                            </div>
                            <div class="space-y-1 text-[11px] text-zinc-500">
                              <div>
                                ${trip.movementSource === 'activity_sensor'
                                  ? 'Movement type from Companion activity sensor.'
                                  : trip.movementSource === 'speed_sensor'
                                    ? 'Movement type corroborated by multiple native speed samples.'
                                    : trip.movementSource === 'estimated_speed'
                                      ? 'Movement type estimated from recorded GPS distance and speed profile.'
                                      : trip.movementSource === 'speed_activity_conflict'
                                        ? 'Activity sensor conflicted with a car-like native speed profile; estimated driving shown.'
                                        : trip.movementSource === 'conflicting_evidence'
                                          ? 'Activity and speed evidence conflict; movement left unknown.'
                                          : 'Movement type unavailable.'}
                              </div>
                              <div>
                                ${trip.avgSpeedMph === null
                                  ? 'Average speed unavailable.'
                                  : trip.avgSpeedSource === 'estimated_gap_distance'
                                    ? 'Average speed includes the GPS-gap distance estimate.'
                                    : 'Average speed uses continuously recorded distance.'}
                                ${trip.maxSpeedSource === 'native'
                                  ? ' Max speed measured by native speed sensor/attribute.'
                                  : trip.maxSpeedSource === 'estimated_gps'
                                    ? ' Max speed estimated from sufficiently spaced GPS fixes.'
                                    : ''}
                              </div>
                            </div>
                          </div>
                          <div class="flex flex-wrap justify-end gap-2 border-t border-white/[0.06] pt-2">
                            ${panel.pendingDeleteTripId === trip.id
                              ? html`<span class="text-[11px] text-rose-200">Delete this integration-owned trip record?</span>
                                  <button type="button" class="min-h-[32px] rounded-lg border border-white/10 px-2.5 text-[11px] text-zinc-300" @click=${() => (panel.pendingDeleteTripId = null)}>Cancel</button>
                                  <button type="button" class="min-h-[32px] rounded-lg bg-rose-600 px-2.5 text-[11px] font-semibold text-white" @click=${() => void panel.removeTrip(trip.id)}>Delete trip</button>`
                              : html`<button type="button" class="min-h-[32px] rounded-lg border border-rose-500/25 bg-rose-500/10 px-2.5 text-[11px] text-rose-200" @click=${() => (panel.pendingDeleteTripId = trip.id)}>Delete trip</button>`}
                          </div>
                        </div>`
                      : nothing}
                  </div>`;
                })}

          ${panel.tripsData.length > 0 && panel.tripsData.length < panel.tripsTotal
            ? html`<button
                type="button"
                ?disabled=${panel.tripsLoading}
                @click=${() => void panel.loadTrips(true)}
                class="w-full rounded-xl border border-white/10 bg-white/[0.04] px-4 py-2.5 text-xs font-medium text-zinc-200 hover:bg-white/[0.08] disabled:opacity-50"
              >${panel.tripsLoading ? 'Loading…' : `Load more (${panel.tripsTotal - panel.tripsData.length} remaining)`}</button>`
            : nothing}
        </div>
      </aside>
    </div>
  `;
}
