import { html, nothing, type TemplateResult } from 'lit';

import { icon } from '@/components/ui/icons';
import { emptyState, memberAvatar, plannedNotice } from '@/components/ui/primitives';
import type { XlabFamilyLocatorPanel } from '@/panel';
import type { SavedPlace } from '@/types/familyLocator';
import { formatRadius } from '@/utils/formatters';

const CATEGORY_META: Record<
  SavedPlace['category'],
  { label: string; icon: 'Home' | 'Briefcase' | 'GraduationCap' | 'MapPin' }
> = {
  home: { label: 'Home', icon: 'Home' },
  work: { label: 'Work', icon: 'Briefcase' },
  school: { label: 'School', icon: 'GraduationCap' },
  custom: { label: 'Zone', icon: 'MapPin' },
};

export function renderPlaces(panel: XlabFamilyLocatorPanel): TemplateResult {
  const snapshot = panel.snapshot!;
  const selected =
    snapshot.places.find((place) => place.id === panel.placesSelectedId) ??
    snapshot.places[0] ??
    null;

  return html`
    <div class="flex h-full w-full flex-col overflow-hidden lg:flex-row">
      <div class="relative h-[38dvh] min-h-[230px] shrink-0 bg-black lg:h-full lg:min-h-0 lg:flex-1">
        <xlab-locator-map
          .members=${snapshot.members}
          .places=${snapshot.places}
          .settings=${snapshot.settings}
          .selectedPlaceId=${selected?.id ?? null}
          .showGeofences=${snapshot.settings.showPlaceGeofences}
          .showAccuracy=${snapshot.settings.showAccuracy}
          .focusNonce=${panel.placesFocusNonce}
          .onSelectPlace=${(placeId: string) => {
            panel.placesSelectedId = placeId;
            panel.placesFocusNonce += 1;
          }}
          .onUseOfflineMap=${snapshot.viewer.canConfigure
            ? () => void panel.updateMapSource('amoled', false, '', '')
            : undefined}
        ></xlab-locator-map>
        <div class="absolute left-3 top-3 z-10 rounded-xl border border-white/10 bg-[#0b0e12]/90 px-3.5 py-2 text-xs text-zinc-300 backdrop-blur-md">
          Real Home Assistant <span class="font-mono">zone.*</span> entities · read only
        </div>
      </div>

      <aside class="flex min-h-0 w-full flex-1 flex-col overflow-y-auto border-t border-white/[0.08] bg-black lg:h-full lg:w-[420px] lg:flex-none lg:border-l lg:border-t-0 xl:w-[450px]">
        <div class="sticky top-0 z-10 flex items-center justify-between gap-2 border-b border-white/[0.06] bg-black/95 px-4 py-3 backdrop-blur-md">
          <div>
            <h2 class="text-sm font-semibold text-zinc-100">Saved Places</h2>
            <p class="mt-0.5 text-xs text-zinc-400">Synced read-only from Home Assistant zones</p>
          </div>
          <button
            type="button"
            disabled
            aria-disabled="true"
            class="inline-flex min-h-[38px] cursor-not-allowed items-center gap-1.5 whitespace-nowrap rounded-xl border border-white/10 bg-zinc-900 px-3 py-1.5 text-xs font-semibold text-zinc-500"
          >${icon('Plus', { size: 14 })}<span>Add Place (planned)</span></button>
        </div>

        <div class="space-y-3 p-3.5">
          ${plannedNotice({
            feature: 'Editing saved places',
            version: 'v0.3.0',
            description:
              'Creating custom places, editing geofence radius and deleting places is planned. v0.1.0 displays your real Home Assistant zones without modifying them.',
          })}

          ${snapshot.places.length === 0
            ? emptyState({
                iconName: 'MapPinned',
                title: 'No Home Assistant zones found',
                description:
                  'Create zones in Home Assistant (Settings → Areas & zones → Zones) and they will appear here automatically.',
              })
            : snapshot.places.map((place) => {
                const meta = CATEGORY_META[place.category];
                const selectedPlace = selected?.id === place.id;
                const present = snapshot.members.filter(
                  (member) => member.sharingEnabled && member.zoneId === place.id
                );
                return html`
                  <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-4 transition-colors ${selectedPlace
                    ? 'border-cyan-400/50 bg-[#10161e]'
                    : 'hover:border-white/15'}">
                    <div
                      role="button"
                      tabindex="0"
                      class="cursor-pointer rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                      @click=${() => {
                        panel.placesSelectedId = place.id;
                        panel.placesFocusNonce += 1;
                      }}
                      @keydown=${(event: KeyboardEvent) => {
                        if (event.key === 'Enter' || event.key === ' ') {
                          event.preventDefault();
                          panel.placesSelectedId = place.id;
                          panel.placesFocusNonce += 1;
                        }
                      }}
                    >
                      <div class="flex items-start justify-between gap-3">
                        <div class="flex min-w-0 items-start gap-3">
                          <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-white/[0.08] bg-white/[0.05] text-cyan-400">
                            ${icon(meta.icon, { size: 16 })}
                          </div>
                          <div class="min-w-0">
                            <h3 class="truncate text-sm font-semibold text-zinc-100">${place.name}</h3>
                            <p class="mt-0.5 truncate text-xs text-zinc-400">
                              ${meta.label} · ${place.id}
                              ${place.passive ? ' · passive' : ''}
                            </p>
                          </div>
                        </div>
                        <span class="shrink-0 rounded-full border border-white/10 px-2 py-0.5 text-[10px] font-medium text-zinc-500">HA zone</span>
                      </div>

                      <div class="mt-3 flex items-center justify-between gap-2 text-xs">
                        ${present.length > 0
                          ? html`<div class="flex items-center gap-2">
                              <div class="flex -space-x-2">
                                ${present.map((member) => memberAvatar(member, 'sm'))}
                              </div>
                              <span class="font-medium text-emerald-400">
                                ${present.map((member) => member.name.split(' ')[0]).join(', ')} here
                              </span>
                            </div>`
                          : html`<span class="text-zinc-500">Nobody currently inside this zone</span>`}
                        <span class="shrink-0 font-mono tabular-nums text-zinc-400">
                          ${formatRadius(place.radiusMeters, snapshot.settings.unitSystem)}
                        </span>
                      </div>
                    </div>

                    ${selectedPlace
                      ? html`<div class="mt-3 border-t border-white/[0.06] pt-3">
                          <div class="mb-1.5 flex items-center justify-between text-xs text-zinc-400">
                            <span>Geofence radius</span>
                            <span class="font-mono tabular-nums text-cyan-300">
                              ${place.radiusMeters} m (${formatRadius(place.radiusMeters, snapshot.settings.unitSystem)})
                            </span>
                          </div>
                          <input
                            type="range"
                            aria-label="Geofence radius (read only)"
                            min="60"
                            max="800"
                            step="20"
                            .value=${String(place.radiusMeters)}
                            disabled
                            class="w-full accent-cyan-400 opacity-50"
                          />
                          <p class="mt-1.5 text-[11px] text-zinc-500">
                            Radius editing is planned for v0.3.0. Change the zone in Home Assistant
                            settings for now.
                          </p>
                        </div>`
                      : nothing}
                  </div>
                `;
              })}
        </div>
      </aside>
    </div>
  `;
}
