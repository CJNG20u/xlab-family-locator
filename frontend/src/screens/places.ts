import { html, nothing, type TemplateResult } from 'lit';

import { icon } from '@/components/ui/icons';
import { emptyState, memberAvatar } from '@/components/ui/primitives';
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
  custom: { label: 'Custom place', icon: 'MapPin' },
};

const RADIUS_PRESETS = [50, 100, 200, 500];

function placeIcon(place: SavedPlace): 'Home' | 'Briefcase' | 'GraduationCap' | 'MapPin' {
  if (place.icon?.includes('home')) return 'Home';
  if (place.icon?.includes('briefcase') || place.icon?.includes('work')) return 'Briefcase';
  if (place.icon?.includes('school') || place.icon?.includes('graduation')) return 'GraduationCap';
  return CATEGORY_META[place.category]?.icon ?? 'MapPin';
}

export function renderPlaces(panel: XlabFamilyLocatorPanel): TemplateResult {
  const snapshot = panel.snapshot!;
  const selected =
    snapshot.places.find((place) => place.id === panel.placesSelectedId) ??
    snapshot.places[0] ??
    null;
  const selectedAlerts = selected
    ? snapshot.alerts.filter((alert) => alert.placeId === selected.id)
    : [];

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
          .pickLocationMode=${panel.placeEditorOpen}
          .onPickLocation=${(lng: number, lat: number) => panel.pickPlaceOnMap(lng, lat)}
          .onSelectPlace=${(placeId: string) => {
            panel.placesSelectedId = placeId;
            panel.placesFocusNonce += 1;
          }}
          .onUseOfflineMap=${snapshot.viewer.canConfigure
            ? () => void panel.updateMapSource('amoled', false, '', '')
            : undefined}
        ></xlab-locator-map>
        ${panel.placeEditorOpen
          ? html`<div class="absolute left-3 top-3 z-10 rounded-xl border border-cyan-400/30 bg-[#0b0e12]/92 px-3.5 py-2 text-xs text-cyan-200 backdrop-blur-md">
              Tap the map to place the pin, then save the custom place.
            </div>`
          : html`<div class="absolute left-3 top-3 z-10 rounded-xl border border-white/10 bg-[#0b0e12]/90 px-3.5 py-2 text-xs text-zinc-300 backdrop-blur-md">
              Native HA zones are read-only · custom places are integration-owned
            </div>`}
      </div>

      <aside class="flex min-h-0 w-full flex-1 flex-col overflow-y-auto border-t border-white/[0.08] bg-black lg:h-full lg:w-[420px] lg:flex-none lg:border-l lg:border-t-0 xl:w-[450px]">
        <div class="sticky top-0 z-10 flex items-center justify-between gap-2 border-b border-white/[0.06] bg-black/95 px-4 py-3 backdrop-blur-md">
          <div>
            <h2 class="text-sm font-semibold text-zinc-100">Saved Places</h2>
            <p class="mt-0.5 text-xs text-zinc-400">HA zones plus integration-owned places</p>
          </div>
          <button
            type="button"
            ?disabled=${!snapshot.viewer.canConfigure}
            class="inline-flex min-h-[38px] items-center gap-1.5 whitespace-nowrap rounded-xl bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-black disabled:opacity-40"
            @click=${() => panel.openPlaceEditor()}
          >${icon('Plus', { size: 14 })}<span>Add Place</span></button>
        </div>

        <div class="space-y-3 p-3.5">
          ${!snapshot.viewer.canConfigure
            ? html`<div class="rounded-xl border border-amber-500/35 bg-amber-950/25 p-3 text-xs leading-relaxed text-amber-100/85">
                Native zones are displayed read-only. Creating or editing integration-owned custom places requires an active Home Assistant administrator.
              </div>`
            : nothing}

          ${panel.placeEditorOpen
            ? html`<section class="rounded-2xl border border-cyan-400/25 bg-[#0b0e12] p-4">
                <div class="flex items-start justify-between gap-2">
                  <h3 class="text-sm font-semibold text-zinc-100">${panel.editingPlaceId ? 'Edit custom place' : 'New custom place'}</h3>
                  <button type="button" class="text-zinc-400 hover:text-white" aria-label="Close place editor" @click=${() => panel.closePlaceEditor()}>${icon('X', { size: 16 })}</button>
                </div>
                ${panel.placeError ? html`<p class="mt-2 rounded-lg border border-rose-500/30 bg-rose-950/25 px-2.5 py-2 text-[11px] text-rose-200">${panel.placeError}</p>` : nothing}
                <div class="mt-3 space-y-2.5">
                  <label class="block text-[11px] text-zinc-400">Name
                    <input type="text" .value=${panel.placeName} @input=${(event: Event) => (panel.placeName = (event.target as HTMLInputElement).value)} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" placeholder="School, Gym, Grandparents" />
                  </label>
                  <div class="grid grid-cols-2 gap-2">
                    <label class="block text-[11px] text-zinc-400">Latitude
                      <input type="number" step="0.000001" .value=${String(panel.placeLat)} @input=${(event: Event) => (panel.placeLat = Number((event.target as HTMLInputElement).value))} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 font-mono text-xs text-zinc-100" />
                    </label>
                    <label class="block text-[11px] text-zinc-400">Longitude
                      <input type="number" step="0.000001" .value=${String(panel.placeLng)} @input=${(event: Event) => (panel.placeLng = Number((event.target as HTMLInputElement).value))} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 font-mono text-xs text-zinc-100" />
                    </label>
                  </div>
                  <div>
                    <div class="text-[11px] text-zinc-400">Radius</div>
                    <div class="mt-1 flex flex-wrap gap-1.5">
                      ${RADIUS_PRESETS.map((radius) => html`<button type="button" class="min-h-[32px] rounded-lg border px-2.5 text-[11px] ${panel.placeRadius === radius ? 'border-cyan-400/50 bg-cyan-500/15 text-cyan-200' : 'border-white/10 text-zinc-400'}" @click=${() => (panel.placeRadius = radius)}>${radius} m</button>`)}
                    </div>
                    <label class="mt-2 block text-[11px] text-zinc-400">Custom radius (meters)
                      <input type="number" min="20" max="10000" .value=${String(panel.placeRadius)} @input=${(event: Event) => (panel.placeRadius = Number((event.target as HTMLInputElement).value))} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" />
                    </label>
                  </div>
                  <label class="block text-[11px] text-zinc-400">Icon
                    <select .value=${panel.placeIcon} @change=${(event: Event) => (panel.placeIcon = (event.target as HTMLSelectElement).value)} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100">
                      <option value="mdi:map-marker">Map marker</option>
                      <option value="mdi:home">Home</option>
                      <option value="mdi:briefcase">Work</option>
                      <option value="mdi:school">School</option>
                      <option value="mdi:account-group">Family</option>
                    </select>
                  </label>
                  <label class="block text-[11px] text-zinc-400">Description (optional)
                    <textarea .value=${panel.placeDescription} @input=${(event: Event) => (panel.placeDescription = (event.target as HTMLTextAreaElement).value)} rows="2" class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100"></textarea>
                  </label>
                </div>
                <div class="mt-3 flex justify-end gap-2">
                  <button type="button" class="min-h-[34px] rounded-lg border border-white/10 px-2.5 text-xs text-zinc-300" @click=${() => panel.closePlaceEditor()}>Cancel</button>
                  <button type="button" ?disabled=${panel.placeSaving} class="min-h-[34px] rounded-lg bg-cyan-500 px-3 text-xs font-semibold text-black disabled:opacity-50" @click=${() => void panel.savePlace()}>${panel.placeSaving ? 'Saving…' : 'Save place'}</button>
                </div>
              </section>`
            : nothing}

          ${snapshot.places.length === 0
            ? emptyState({
                iconName: 'MapPinned',
                title: 'No places found',
                description:
                  'Create zones in Home Assistant or add an integration-owned custom place here.',
              })
            : snapshot.places.map((place) => {
                const meta = CATEGORY_META[place.category];
                const selectedPlace = selected?.id === place.id;
                const custom = place.source === 'custom';
                const present = snapshot.members.filter(
                  (member) => member.sharingEnabled && member.zoneId === place.id
                );
                return html`
                  <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-4 transition-colors ${selectedPlace ? 'border-cyan-400/50 bg-[#10161e]' : 'hover:border-white/15'}">
                    <div role="button" tabindex="0" class="cursor-pointer rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400" @click=${() => { panel.placesSelectedId = place.id; panel.placesFocusNonce += 1; }} @keydown=${(event: KeyboardEvent) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); panel.placesSelectedId = place.id; panel.placesFocusNonce += 1; } }}>
                      <div class="flex items-start justify-between gap-3">
                        <div class="flex min-w-0 items-start gap-3">
                          <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-white/[0.08] bg-white/[0.05] text-cyan-400">${icon(placeIcon(place), { size: 16 })}</div>
                          <div class="min-w-0">
                            <h3 class="truncate text-sm font-semibold text-zinc-100">${place.name}</h3>
                            <p class="mt-0.5 truncate text-xs text-zinc-400">${meta?.label ?? 'Place'} · ${custom ? 'integration-owned' : place.id}${place.passive ? ' · passive' : ''}</p>
                          </div>
                        </div>
                        <span class="shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-medium ${custom ? 'border-cyan-400/30 text-cyan-300' : 'border-white/10 text-zinc-500'}">${custom ? 'Custom' : 'HA zone'}</span>
                      </div>
                      <div class="mt-3 flex items-center justify-between gap-2 text-xs">
                        ${present.length > 0
                          ? html`<div class="flex items-center gap-2"><div class="flex -space-x-2">${present.map((member) => memberAvatar(member, 'sm'))}</div><span class="font-medium text-emerald-400">${present.map((member) => member.name.split(' ')[0]).join(', ')} here</span></div>`
                          : html`<span class="text-zinc-500">Nobody currently inside this zone</span>`}
                        <span class="shrink-0 font-mono tabular-nums text-zinc-400">${formatRadius(place.radiusMeters, snapshot.settings.unitSystem)}</span>
                      </div>
                    </div>

                    ${selectedPlace
                      ? html`<div class="mt-3 space-y-2 border-t border-white/[0.06] pt-3 text-xs text-zinc-400">
                          ${place.description ? html`<div>${place.description}</div>` : nothing}
                          <div class="flex items-center justify-between gap-2">
                            <span>Radius</span>
                            <span class="font-mono tabular-nums text-cyan-300">${place.radiusMeters} m (${formatRadius(place.radiusMeters, snapshot.settings.unitSystem)})</span>
                          </div>
                          <div class="flex items-center justify-between gap-2">
                            <span>Associated alerts</span>
                            <span class="text-zinc-200">${selectedAlerts.length}</span>
                          </div>
                          <div class="flex flex-wrap justify-end gap-1.5 pt-1">
                            <button type="button" class="min-h-[34px] rounded-lg border border-white/10 px-2.5 text-[11px] text-zinc-200 hover:bg-white/5" @click=${() => panel.openAlertEditor(undefined, place.id)}>${icon('Bell', { size: 12 })}<span class="ml-1">Create alert</span></button>
                            ${custom
                              ? html`<button type="button" class="min-h-[34px] rounded-lg border border-white/10 px-2.5 text-[11px] text-zinc-200 hover:bg-white/5" @click=${() => panel.openPlaceEditor(place)}>Edit</button>
                                  <button type="button" class="flex min-h-[34px] min-w-[34px] items-center justify-center rounded-lg border border-rose-500/20 bg-rose-500/10 text-rose-300" aria-label=${`Delete ${place.name}`} @click=${() => (panel.pendingRemovePlaceId = place.id)}>${icon('Trash2', { size: 13 })}</button>`
                              : html`<span class="rounded-lg border border-white/10 px-2 py-1 text-[10px] text-zinc-500">Managed in Home Assistant</span>`}
                          </div>
                          ${panel.pendingRemovePlaceId === place.id
                            ? html`<div class="rounded-xl border border-rose-500/30 bg-rose-950/25 p-2.5 text-[11px] text-rose-100">
                                Delete <strong>${place.name}</strong> and any alerts that reference it?
                                <div class="mt-2 flex justify-end gap-2">
                                  <button type="button" class="min-h-[30px] rounded-lg border border-white/10 px-2" @click=${() => (panel.pendingRemovePlaceId = null)}>Cancel</button>
                                  <button type="button" class="min-h-[30px] rounded-lg bg-rose-600 px-2 font-semibold text-white" @click=${() => void panel.removePlace(place.id)}>Delete place</button>
                                </div>
                              </div>`
                            : nothing}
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
