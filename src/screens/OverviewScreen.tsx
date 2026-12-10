import React, { useState } from 'react';
import {
  ChevronRight,
  Compass,
  Crosshair,
  Eye,
  EyeOff,
  History,
  Navigation,
  ShieldAlert,
} from 'lucide-react';
import type {
  FamilyMember,
  LocatorSettings,
  SavedPlace,
  TripRecord,
} from '@/src/types/familyLocator';
import { LocatorMap } from '@/src/components/map/LocatorMap';
import {
  BatteryInline,
  EncryptedNotice,
  MemberAvatar,
  MovementBadgeText,
  SectionCard,
  SignalStatusText,
} from '@/src/components/ui/Primitives';
import {
  formatDistance,
  formatRelativeTime,
  formatSpeed,
} from '@/src/utils/formatters';

interface OverviewScreenProps {
  members: FamilyMember[];
  places: SavedPlace[];
  trips: TripRecord[];
  settings: LocatorSettings;
  selectedMemberId: string | null;
  onSelectMember: (memberId: string) => void;
  onOpenLiveDriving: (memberId: string) => void;
  onOpenMemberTrips: (memberId: string) => void;
}

export const OverviewScreen: React.FC<OverviewScreenProps> = ({
  members,
  places,
  trips,
  settings,
  selectedMemberId,
  onSelectMember,
  onOpenLiveDriving,
  onOpenMemberTrips,
}) => {
  const [focusNonce, setFocusNonce] = useState(0);
  const [showGeofences, setShowGeofences] = useState(settings.showPlaceGeofences);

  const activeRoutes = trips.filter((t) => t.status === 'active');
  const selectedMember =
    members.find((m) => m.id === selectedMemberId) ?? members[0] ?? null;

  const handleFocusMember = (memberId: string) => {
    onSelectMember(memberId);
    setFocusNonce((n) => n + 1);
  };

  const handleFitAll = () => {
    onSelectMember('');
    setFocusNonce((n) => n + 1);
  };

  return (
    <div className="flex flex-col lg:flex-row h-full w-full overflow-hidden">
      {/* Primary Interactive Map Viewport */}
      <div className="relative flex-1 min-h-[44vh] lg:min-h-0 lg:h-full bg-black">
        <LocatorMap
          members={members}
          places={places}
          trips={activeRoutes}
          selectedMemberId={selectedMemberId}
          showGeofences={showGeofences}
          mapStyle={settings.mapStyle}
          focusNonce={focusNonce}
          onSelectMember={handleFocusMember}
        />

        {/* Map Overlay Controls (Top-Left inside map) */}
        <div className="absolute top-3 left-3 z-10 flex items-center gap-2">
          <button
            type="button"
            onClick={handleFitAll}
            className="inline-flex items-center gap-1.5 min-h-[40px] px-3 py-2 rounded-xl bg-[#0b0e12]/90 backdrop-blur-md border border-white/10 text-xs font-medium text-zinc-100 hover:bg-zinc-900 transition-colors whitespace-nowrap focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          >
            <Crosshair className="w-3.5 h-3.5 text-cyan-400" aria-hidden="true" />
            <span>Fit Family</span>
          </button>

          <button
            type="button"
            onClick={() => setShowGeofences((v) => !v)}
            aria-pressed={showGeofences}
            className={`inline-flex items-center gap-1.5 min-h-[40px] px-3 py-2 rounded-xl backdrop-blur-md border text-xs font-medium transition-colors whitespace-nowrap focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 ${
              showGeofences
                ? 'bg-cyan-500/15 border-cyan-400/40 text-cyan-200'
                : 'bg-[#0b0e12]/90 border-white/10 text-zinc-400 hover:text-zinc-200'
            }`}
          >
            {showGeofences ? (
              <Eye className="w-3.5 h-3.5" aria-hidden="true" />
            ) : (
              <EyeOff className="w-3.5 h-3.5" aria-hidden="true" />
            )}
            <span>Zones</span>
          </button>
        </div>

        {/* Floating Live Drive Quick Banner when someone is driving */}
        {selectedMember && selectedMember.movementState === 'driving' ? (
          <div className="hidden sm:flex absolute bottom-4 left-4 right-4 lg:right-auto lg:w-[380px] z-10 items-center justify-between gap-3 rounded-2xl bg-[#0b0e12]/92 backdrop-blur-md border border-cyan-500/30 px-4 py-3 shadow-2xl">
            <div className="min-w-0">
              <div className="flex items-center gap-2 text-xs text-cyan-400 font-medium">
                <Navigation className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span className="truncate">
                  {selectedMember.name} · {formatSpeed(selectedMember.speedMph, settings.unitSystem)}
                </span>
              </div>
              <div className="text-xs text-zinc-300 truncate mt-0.5">
                {selectedMember.currentStreet}
                {selectedMember.etaMinutes !== null
                  ? ` · ETA ${selectedMember.etaMinutes} min`
                  : ''}
              </div>
            </div>
            <button
              type="button"
              onClick={() => onOpenLiveDriving(selectedMember.id)}
              className="shrink-0 min-h-[38px] px-3 py-1.5 rounded-xl bg-cyan-500 text-black text-xs font-semibold hover:bg-cyan-400 transition-colors whitespace-nowrap"
            >
              Follow Drive
            </button>
          </div>
        ) : null}
      </div>

      {/* Family Members Side Panel (Desktop) / Bottom Deck (Mobile) */}
      <aside
        aria-label="Family members"
        className="w-full lg:w-[390px] xl:w-[420px] shrink-0 bg-black border-t lg:border-t-0 lg:border-l border-white/[0.08] flex flex-col max-h-[48vh] lg:max-h-none lg:h-full overflow-y-auto"
      >
        <div className="sticky top-0 z-10 bg-black/95 backdrop-blur-md px-4 py-3 border-b border-white/[0.06] flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-zinc-100">Family Overview</h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              {members.filter((m) => m.sharingEnabled).length} of {members.length} sharing
              location
            </p>
          </div>
          <span className="text-xs text-zinc-400 tabular-nums">
            {places.length} places
          </span>
        </div>

        <div className="p-3 space-y-2.5">
          {members.map((member) => {
            const isSelected = member.id === selectedMemberId;
            const hasEta = member.etaMinutes !== null && member.etaDestination;
            const speedText =
              member.movementState === 'driving' || (member.speedMph ?? 0) > 0
                ? formatSpeed(member.speedMph, settings.unitSystem)
                : null;

            return (
              <SectionCard
                key={member.id}
                className={`p-3.5 transition-colors duration-150 ${
                  isSelected
                    ? 'border-cyan-400/50 bg-[#10161e]'
                    : 'hover:border-white/15'
                }`}
              >
                <div
                  role="button"
                  tabIndex={0}
                  onClick={() => handleFocusMember(member.id)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      handleFocusMember(member.id);
                    }
                  }}
                  className="cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 rounded-xl"
                >
                  {/* Top Row: Avatar + Name + Location/Place + Chevron */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <MemberAvatar member={member} size="md" />
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-semibold text-zinc-100 truncate">
                            {member.name}
                          </span>
                          <EncryptedNotice encrypted={member.encrypted} />
                        </div>
                        <div className="text-xs text-zinc-300 truncate mt-0.5">
                          {member.sharingEnabled
                            ? member.savedPlaceName ?? member.currentStreet
                            : 'Location sharing paused'}
                        </div>
                      </div>
                    </div>

                    <div className="text-right shrink-0">
                      <BatteryInline
                        percent={member.batteryPercent}
                        isCharging={member.isCharging}
                      />
                      <div className="text-[11px] text-zinc-500 mt-0.5 tabular-nums">
                        {formatRelativeTime(member.lastUpdatedIso)}
                      </div>
                    </div>
                  </div>

                  {/* Unboxed Metadata Line (Zero-Pill Rule) */}
                  <div className="mt-2.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-zinc-400">
                    <MovementBadgeText state={member.movementState} />
                    <span aria-hidden="true">·</span>
                    <SignalStatusText member={member} />
                    {speedText ? (
                      <>
                        <span aria-hidden="true">·</span>
                        <span className="text-cyan-300 font-mono tabular-nums">
                          {speedText}
                        </span>
                      </>
                    ) : null}
                    <span aria-hidden="true">·</span>
                    <span className="tabular-nums">
                      {formatDistance(member.distanceFromHomeMiles, settings.unitSystem)} from home
                    </span>
                  </div>

                  {hasEta ? (
                    <div className="mt-1.5 text-xs text-cyan-300 font-medium tabular-nums">
                      ETA {member.etaMinutes} min to {member.etaDestination}
                    </div>
                  ) : null}

                  {member.batteryPercent <= 20 ? (
                    <div className="mt-1.5 inline-flex items-center gap-1.5 text-xs text-amber-400">
                      <ShieldAlert className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                      <span>Low battery warning ({member.batteryPercent}%)</span>
                    </div>
                  ) : null}
                </div>

                {/* Contextual Actions Row */}
                <div className="mt-3 pt-2.5 border-t border-white/[0.06] flex items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => onOpenMemberTrips(member.id)}
                    className="inline-flex items-center gap-1.5 min-h-[36px] px-2.5 py-1.5 rounded-lg text-xs font-medium text-zinc-300 hover:text-white hover:bg-white/[0.06] transition-colors whitespace-nowrap"
                  >
                    <History className="w-3.5 h-3.5 text-zinc-400" aria-hidden="true" />
                    <span>Trip History</span>
                  </button>

                  {member.movementState === 'driving' ? (
                    <button
                      type="button"
                      onClick={() => onOpenLiveDriving(member.id)}
                      className="inline-flex items-center gap-1.5 min-h-[36px] px-3 py-1.5 rounded-lg bg-cyan-500/15 border border-cyan-400/35 text-xs font-semibold text-cyan-300 hover:bg-cyan-500/25 transition-colors whitespace-nowrap"
                    >
                      <Compass className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>Follow Live</span>
                      <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => handleFocusMember(member.id)}
                      className="inline-flex items-center gap-1 min-h-[36px] px-2.5 py-1.5 rounded-lg text-xs font-medium text-zinc-400 hover:text-zinc-100 hover:bg-white/[0.06] transition-colors whitespace-nowrap"
                    >
                      <span>Focus Map</span>
                      <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                    </button>
                  )}
                </div>
              </SectionCard>
            );
          })}
        </div>
      </aside>
    </div>
  );
};
