import React, { useMemo, useState } from 'react';
import {
  Briefcase,
  GraduationCap,
  Home,
  MapPin,
  Plus,
  Trash2,
} from 'lucide-react';
import type {
  FamilyMember,
  LocatorSettings,
  PlaceCategory,
  SavedPlace,
} from '@/src/types/familyLocator';
import { LocatorMap } from '@/src/components/map/LocatorMap';
import { MemberAvatar, SectionCard } from '@/src/components/ui/Primitives';
import { formatRadius } from '@/src/utils/formatters';

interface SavedPlacesScreenProps {
  places: SavedPlace[];
  members: FamilyMember[];
  settings: LocatorSettings;
  onSavePlace: (place: Omit<SavedPlace, 'id'> & { id?: string }) => Promise<SavedPlace>;
  onDeletePlace: (placeId: string) => Promise<void>;
}

const CATEGORY_OPTIONS: Array<{
  key: PlaceCategory;
  label: string;
  Icon: React.FC<{ className?: string }>;
}> = [
  { key: 'home', label: 'Home', Icon: Home },
  { key: 'work', label: 'Work', Icon: Briefcase },
  { key: 'school', label: 'School', Icon: GraduationCap },
  { key: 'custom', label: 'Custom', Icon: MapPin },
];

function haversineMeters(
  lat1: number,
  lng1: number,
  lat2: number,
  lng2: number
): number {
  const R = 6371000;
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLng = ((lng2 - lng1) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos((lat1 * Math.PI) / 180) *
      Math.cos((lat2 * Math.PI) / 180) *
      Math.sin(dLng / 2) *
      Math.sin(dLng / 2);
  return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

export const SavedPlacesScreen: React.FC<SavedPlacesScreenProps> = ({
  places,
  members,
  settings,
  onSavePlace,
  onDeletePlace,
}) => {
  const [selectedPlaceId, setSelectedPlaceId] = useState<string | null>(
    places[0]?.id ?? null
  );
  const [focusNonce, setFocusNonce] = useState(1);
  const [creatingNew, setCreatingNew] = useState(false);

  const selectedPlace =
    places.find((p) => p.id === selectedPlaceId) ?? places[0] ?? null;

  const [draftName, setDraftName] = useState('');
  const [draftAddress, setDraftAddress] = useState('');
  const [draftCategory, setDraftCategory] = useState<PlaceCategory>('custom');
  const [draftLat, setDraftLat] = useState(45.522);
  const [draftLng, setDraftLng] = useState(-122.677);
  const [draftRadius, setDraftRadius] = useState(160);

  const previewPlaces = useMemo(() => {
    if (!creatingNew) return places;
    return [
      ...places,
      {
        id: 'draft_new_place',
        name: draftName.trim() || 'New Place',
        category: draftCategory,
        address: draftAddress.trim() || 'Tap map to set pin',
        lat: draftLat,
        lng: draftLng,
        radiusMeters: draftRadius,
      },
    ];
  }, [
    places,
    creatingNew,
    draftName,
    draftCategory,
    draftAddress,
    draftLat,
    draftLng,
    draftRadius,
  ]);

  const handleSelectPlace = (placeId: string) => {
    setCreatingNew(false);
    setSelectedPlaceId(placeId);
    setFocusNonce((n) => n + 1);
  };

  const handleRadiusChange = async (place: SavedPlace, nextRadius: number) => {
    await onSavePlace({ ...place, radiusMeters: nextRadius });
  };

  const startNewPlace = () => {
    setCreatingNew(true);
    setSelectedPlaceId('draft_new_place');
    setDraftName('');
    setDraftAddress('');
    setDraftCategory('custom');
    setDraftLat(45.522);
    setDraftLng(-122.677);
    setDraftRadius(160);
  };

  const handleCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!draftName.trim()) return;
    const saved = await onSavePlace({
      name: draftName.trim(),
      category: draftCategory,
      address: draftAddress.trim() || `${draftLat}, ${draftLng}`,
      lat: draftLat,
      lng: draftLng,
      radiusMeters: draftRadius,
    });
    setCreatingNew(false);
    setSelectedPlaceId(saved.id);
    setFocusNonce((n) => n + 1);
  };

  return (
    <div className="flex flex-col lg:flex-row h-full w-full overflow-hidden">
      {/* Interactive Geofence Map Preview */}
      <div className="relative flex-1 min-h-[40vh] lg:min-h-0 lg:h-full bg-black">
        <LocatorMap
          members={members}
          places={previewPlaces}
          selectedPlaceId={creatingNew ? 'draft_new_place' : selectedPlace?.id ?? null}
          showGeofences={true}
          mapStyle={settings.mapStyle}
          focusNonce={focusNonce}
          onSelectPlace={(id) => {
            if (id !== 'draft_new_place') {
              handleSelectPlace(id);
            }
          }}
          onMapClickCoordinate={(coord) => {
            if (creatingNew) {
              setDraftLat(coord.lat);
              setDraftLng(coord.lng);
            }
          }}
        />

        {creatingNew ? (
          <div className="absolute top-3 left-3 z-10 rounded-xl bg-cyan-950/90 backdrop-blur-md border border-cyan-400/40 px-3.5 py-2 text-xs text-cyan-200">
            Click anywhere on the map to position the new place geofence.
          </div>
        ) : null}
      </div>

      {/* Places List & Radius Editor */}
      <aside className="w-full lg:w-[420px] xl:w-[450px] shrink-0 bg-black border-t lg:border-t-0 lg:border-l border-white/[0.08] flex flex-col max-h-[52vh] lg:max-h-none lg:h-full overflow-y-auto">
        <div className="sticky top-0 z-10 bg-black/95 backdrop-blur-md px-4 py-3 border-b border-white/[0.06] flex items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-zinc-100">Saved Places</h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Synced with Home Assistant <span className="font-mono">zone.*</span> entities
            </p>
          </div>
          <button
            type="button"
            onClick={startNewPlace}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3 py-1.5 rounded-xl bg-cyan-500 text-black text-xs font-semibold hover:bg-cyan-400 transition-colors whitespace-nowrap"
          >
            <Plus className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Add Place</span>
          </button>
        </div>

        <div className="p-3.5 space-y-3">
          {/* New Place Form */}
          {creatingNew ? (
            <SectionCard className="p-4 border-cyan-400/45 space-y-3">
              <form onSubmit={handleCreateSubmit} className="space-y-3">
                <div className="text-sm font-semibold text-zinc-100">New Saved Place</div>

                <div className="grid grid-cols-4 gap-1.5">
                  {CATEGORY_OPTIONS.map(({ key, label, Icon }) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setDraftCategory(key)}
                      className={`min-h-[38px] flex flex-col items-center justify-center gap-1 rounded-xl border text-[11px] font-medium transition-colors ${
                        draftCategory === key
                          ? 'bg-cyan-500/20 border-cyan-400/50 text-cyan-200'
                          : 'bg-black border-white/10 text-zinc-400'
                      }`}
                    >
                      <Icon className="w-3.5 h-3.5" />
                      <span>{label}</span>
                    </button>
                  ))}
                </div>

                <label className="block text-xs text-zinc-400">
                  Place name
                  <input
                    type="text"
                    required
                    placeholder="e.g. Oakridge Gym"
                    value={draftName}
                    onChange={(e) => setDraftName(e.target.value)}
                    className="mt-1 w-full rounded-xl bg-black border border-white/15 px-3 py-2 text-sm text-zinc-100"
                  />
                </label>

                <label className="block text-xs text-zinc-400">
                  Street address (optional)
                  <input
                    type="text"
                    placeholder="e.g. 520 NW Market St"
                    value={draftAddress}
                    onChange={(e) => setDraftAddress(e.target.value)}
                    className="mt-1 w-full rounded-xl bg-black border border-white/15 px-3 py-2 text-sm text-zinc-100"
                  />
                </label>

                <div>
                  <div className="flex items-center justify-between text-xs text-zinc-400 mb-1">
                    <span>Geofence radius</span>
                    <span className="font-mono text-cyan-300 tabular-nums">
                      {formatRadius(draftRadius, settings.unitSystem)} ({draftRadius} m)
                    </span>
                  </div>
                  <input
                    type="range"
                    min={60}
                    max={800}
                    step={20}
                    value={draftRadius}
                    onChange={(e) => setDraftRadius(Number(e.target.value))}
                    className="w-full accent-cyan-400"
                  />
                </div>

                <div className="text-[11px] text-zinc-500 font-mono tabular-nums">
                  Pin: {draftLat}, {draftLng}
                </div>

                <div className="flex items-center justify-end gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setCreatingNew(false)}
                    className="min-h-[38px] px-3 py-1.5 rounded-xl border border-white/10 text-xs text-zinc-300"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="min-h-[38px] px-4 py-1.5 rounded-xl bg-cyan-500 text-black text-xs font-semibold"
                  >
                    Save Place
                  </button>
                </div>
              </form>
            </SectionCard>
          ) : null}

          {/* Existing Places */}
          {places.map((place) => {
            const isSelected = !creatingNew && selectedPlace?.id === place.id;
            const CategoryMeta =
              CATEGORY_OPTIONS.find((c) => c.key === place.category) ??
              CATEGORY_OPTIONS[3];
            const Icon = CategoryMeta.Icon;

            const presentMembers = members.filter((m) => {
              if (!m.sharingEnabled) return false;
              const dist = haversineMeters(
                m.location.lat,
                m.location.lng,
                place.lat,
                place.lng
              );
              return m.savedPlaceId === place.id || dist <= place.radiusMeters;
            });

            return (
              <SectionCard
                key={place.id}
                className={`p-4 transition-colors ${
                  isSelected ? 'border-cyan-400/50 bg-[#10161e]' : 'hover:border-white/15'
                }`}
              >
                <div
                  role="button"
                  tabIndex={0}
                  onClick={() => handleSelectPlace(place.id)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      handleSelectPlace(place.id);
                    }
                  }}
                  className="cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 rounded-xl"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-3 min-w-0">
                      <div className="w-9 h-9 rounded-xl bg-white/[0.05] border border-white/[0.08] flex items-center justify-center shrink-0 text-cyan-400">
                        <Icon className="w-4 h-4" />
                      </div>
                      <div className="min-w-0">
                        <h3 className="text-sm font-semibold text-zinc-100 truncate">
                          {place.name}
                        </h3>
                        <p className="text-xs text-zinc-400 truncate mt-0.5">
                          {CategoryMeta.label} · {place.address}
                        </p>
                      </div>
                    </div>

                    {place.category !== 'home' ? (
                      <button
                        type="button"
                        aria-label={`Remove ${place.name}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          onDeletePlace(place.id);
                        }}
                        className="min-w-[34px] min-h-[34px] flex items-center justify-center rounded-lg text-zinc-400 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    ) : null}
                  </div>

                  {/* Family Members Currently Here */}
                  <div className="mt-3 flex items-center justify-between gap-2 text-xs">
                    {presentMembers.length > 0 ? (
                      <div className="flex items-center gap-2">
                        <div className="flex -space-x-2">
                          {presentMembers.map((m) => (
                            <MemberAvatar key={m.id} member={m} size="sm" />
                          ))}
                        </div>
                        <span className="text-emerald-400 font-medium">
                          {presentMembers.map((m) => m.name.split(' ')[0]).join(', ')} here
                        </span>
                      </div>
                    ) : (
                      <span className="text-zinc-500">Nobody currently inside geofence</span>
                    )}

                    <span className="font-mono text-zinc-400 tabular-nums">
                      {formatRadius(place.radiusMeters, settings.unitSystem)}
                    </span>
                  </div>
                </div>

                {/* Live Geofence Radius Slider */}
                {isSelected ? (
                  <div className="mt-3 pt-3 border-t border-white/[0.06]">
                    <div className="flex items-center justify-between text-xs text-zinc-400 mb-1.5">
                      <span>Interactive geofence radius</span>
                      <span className="font-mono text-cyan-300 tabular-nums">
                        {place.radiusMeters} m ({formatRadius(place.radiusMeters, settings.unitSystem)})
                      </span>
                    </div>
                    <input
                      type="range"
                      aria-label={`Geofence radius for ${place.name}`}
                      min={60}
                      max={800}
                      step={20}
                      value={place.radiusMeters}
                      onChange={(e) =>
                        handleRadiusChange(place, Number(e.target.value))
                      }
                      className="w-full accent-cyan-400"
                    />
                  </div>
                ) : null}
              </SectionCard>
            );
          })}
        </div>
      </aside>
    </div>
  );
};
