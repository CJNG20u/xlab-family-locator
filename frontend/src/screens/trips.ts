import { html, type TemplateResult } from 'lit';

import { icon } from '@/components/ui/icons';
import { plannedNotice } from '@/components/ui/primitives';
import type { XlabFamilyLocatorPanel } from '@/panel';

const DATE_FILTERS = [
  ['today', 'Today'],
  ['24h', '24h'],
  ['3d', '3d'],
  ['7d', '7d'],
  ['custom', 'Custom'],
] as const;

export function renderTrips(panel: XlabFamilyLocatorPanel): TemplateResult {
  const snapshot = panel.snapshot!;
  return html`
    <div class="flex h-full w-full flex-col overflow-hidden lg:flex-row">
      <div class="relative h-[38dvh] min-h-[230px] shrink-0 bg-black lg:h-full lg:min-h-0 lg:flex-1">
        <xlab-locator-map
          .members=${snapshot.members}
          .places=${snapshot.places}
          .settings=${snapshot.settings}
          .showGeofences=${snapshot.settings.showPlaceGeofences}
          .showAccuracy=${snapshot.settings.showAccuracy}
          .focusNonce=${panel.tripsFocusNonce}
          .onUseOfflineMap=${snapshot.viewer.canConfigure
            ? () => void panel.updateMapSource('amoled', false, '', '')
            : undefined}
        ></xlab-locator-map>
        <div class="absolute bottom-3 left-3 z-10 rounded-xl border border-white/10 bg-[#0b0e12]/90 px-3 py-2 backdrop-blur-md">
          <div class="flex flex-wrap items-center gap-4 text-xs text-zinc-300">
            <span class="inline-flex items-center gap-2 text-cyan-300">
              ${icon('MapPinned', { size: 13 })} Current live positions
            </span>
            <span class="inline-flex items-center gap-2 text-zinc-400">
              ${icon('Route', { size: 13 })} No historical route loaded
            </span>
          </div>
        </div>
      </div>

      <aside class="flex min-h-0 w-full flex-1 flex-col overflow-y-auto border-t border-white/[0.08] bg-black lg:h-full lg:w-[420px] lg:flex-none lg:border-l lg:border-t-0 xl:w-[460px]">
        <div class="sticky top-0 z-10 space-y-3 border-b border-white/[0.06] bg-black/95 p-4 backdrop-blur-md">
          <div>
            <h2 class="text-sm font-semibold text-zinc-100">Trip History</h2>
            <p class="mt-0.5 text-xs tabular-nums text-zinc-400">0 trips · no history stored</p>
          </div>
          <div role="group" aria-label="Date range filter (planned)" class="grid grid-cols-5 gap-1 rounded-xl border border-white/[0.08] bg-[#0b0e12] p-1 opacity-55">
            ${DATE_FILTERS.map(
              ([key, label]) => html`<button
                type="button"
                disabled
                aria-disabled="true"
                class="min-h-[34px] whitespace-nowrap rounded-lg text-xs font-medium ${panel.tripsDateFilter ===
                key
                  ? 'bg-cyan-500 font-semibold text-black'
                  : 'text-zinc-400'}"
              >${label}</button>`
            )}
          </div>
          <div class="flex items-center gap-1.5 overflow-x-auto pb-0.5 opacity-55">
            <button type="button" disabled class="min-h-[34px] shrink-0 whitespace-nowrap rounded-lg border border-white/[0.08] bg-[#0b0e12] px-3 py-1 text-xs font-medium text-zinc-400">Everyone</button>
            ${snapshot.members.map(
              (member) => html`<button
                type="button"
                disabled
                class="min-h-[34px] shrink-0 whitespace-nowrap rounded-lg border border-white/[0.08] bg-[#0b0e12] px-3 py-1 text-xs font-medium text-zinc-400"
              >${member.name.split(' ')[0]}</button>`
            )}
          </div>
        </div>

        <div class="space-y-3 p-3">
          ${plannedNotice({
            feature: 'Trip history and recorded routes',
            version: 'v0.2.0',
            description:
              'Trip detection, recorded GPS geometry, distance statistics and route playback require a dedicated history engine. They are not generated from mock data in v0.1.0.',
          })}
          <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-6 text-center">
            <div class="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl border border-white/10 bg-white/[0.04] text-cyan-400">
              ${icon('Route', { size: 20 })}
            </div>
            <p class="text-sm font-medium text-zinc-200">No trips recorded</p>
            <p class="mx-auto mt-1 max-w-sm text-xs leading-relaxed text-zinc-400">
              xLab Family Locator v0.1.0 intentionally does not write location history or duplicate
              Home Assistant Recorder data. Existing Recorder history remains available through
              Home Assistant’s own tools.
            </p>
          </div>
        </div>
      </aside>
    </div>
  `;
}
