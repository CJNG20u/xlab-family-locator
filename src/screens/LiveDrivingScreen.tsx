import React, { useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  Clock,
  Compass,
  Navigation,
  Route,
  Timer,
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
  MemberAvatar,
  MovementBadgeText,
  SectionCard,
} from '@/src/components/ui/Primitives';
import {
  formatDistance,
  formatDuration,
  formatRelativeTime,
  formatSpeedValue,
  getMinutesSince,
} from '@/src/utils/formatters';

interface LiveDrivingScreenProps {
  members: FamilyMember[];
  places: SavedPlace[];
  trips: TripRecord[];
  settings: LocatorSettings;
  selectedMemberId: string | null;
  onSelectMember: (memberId: string) => void;
  onBackToOverview: () => void;
}

export const LiveDrivingScreen: React.FC<LiveDrivingScreenProps> = ({
  members,
  places,
  trips,
  settings,
  selectedMemberId,
  onSelectMember,
  onBackToOverview,
}) => {
  const [followEnabled, setFollowEnabled] = useState(true);
  const [focusNonce, setFocusNonce] = useState(1);

  const activeMember =
    members.find((m) => m.id === selectedMemberId) ??
    members.find((m) => m.movementState === 'driving') ??
    members[0];

  const activeTrip =
    trips.find((t) => t.id === activeMember?.activeTripId) ??
    trips.find((t) => t.memberId === activeMember?.id);

  if (!activeMember) {
    return (
      <div className="p-6 text-sm text-zinc-400">
        No family members configured.
      </div>
    );
  }

  const speedInfo = formatSpeedValue(activeMember.speedMph, settings.unitSystem);
  const minutesSinceUpdate = getMinutesSince(activeMember.lastUpdatedIso);
  const isStale =
    !activeMember.sharingEnabled ||
    activeMember.signalQuality === 'stale' ||
    minutesSinceUpdate >= 10;

  return (
    <div className="flex flex-col lg:flex-row h-full w-full overflow-hidden">
      {/* Live Route Map */}
      <div className="relative flex-1 min-h-[45vh] lg:min-h-0 lg:h-full bg-black">
        <LocatorMap
          members={members}
          places={places}
          trips={activeTrip ? [activeTrip] : []}
          selectedMemberId={activeMember.id}
          followMemberId={followEnabled ? activeMember.id : null}
          showGeofences={settings.showPlaceGeofences}
          mapStyle={settings.mapStyle}
          focusNonce={focusNonce}
          onSelectMember={(id) => {
            onSelectMember(id);
            setFocusNonce((n) => n + 1);
          }}
        />

        {/* Top Map Controls */}
        <div className="absolute top-3 left-3 right-14 z-10 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onBackToOverview}
            className="inline-flex items-center gap-1.5 min-h-[40px] px-3 py-2 rounded-xl bg-[#0b0e12]/90 backdrop-blur-md border border-white/10 text-xs font-medium text-zinc-100 hover:bg-zinc-900 transition-colors whitespace-nowrap"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Overview</span>
          </button>

          <button
            type="button"
            onClick={() => {
              setFollowEnabled((prev) => !prev);
              setFocusNonce((n) => n + 1);
            }}
            aria-pressed={followEnabled}
            className={`inline-flex items-center gap-1.5 min-h-[40px] px-3 py-2 rounded-xl backdrop-blur-md border text-xs font-semibold transition-colors whitespace-nowrap ${
              followEnabled
                ? 'bg-cyan-500/20 border-cyan-400/50 text-cyan-200'
                : 'bg-[#0b0e12]/90 border-white/10 text-zinc-300 hover:text-white'
            }`}
          >
            <Compass className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{followEnabled ? 'Following Person' : 'Follow Paused'}</span>
          </button>
        </div>

        {/* Stale Location Indicator Banner */}
        {isStale ? (
          <div className="absolute bottom-4 left-4 right-4 lg:right-auto lg:max-w-md z-10 rounded-xl bg-amber-950/90 backdrop-blur-md border border-amber-500/45 px-4 py-2.5 flex items-center gap-3 text-amber-200">
            <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" aria-hidden="true" />
            <div className="text-xs">
              <span className="font-semibold">
                {activeMember.sharingEnabled ? 'Stale location signal' : 'Location sharing paused'}
              </span>
              <span className="text-amber-300/90">
                {' '}
                · Last update {formatRelativeTime(activeMember.lastUpdatedIso)}. Speed and ETA may be outdated.
              </span>
            </div>
          </div>
        ) : null}
      </div>

      {/* Live Telemetry & Member Switcher Panel */}
      <aside className="w-full lg:w-[400px] xl:w-[430px] shrink-0 bg-black border-t lg:border-t-0 lg:border-l border-white/[0.08] overflow-y-auto p-4 space-y-4">
        {/* Member Switcher */}
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          {members.map((m) => {
            const active = m.id === activeMember.id;
            return (
              <button
                key={m.id}
                type="button"
                onClick={() => {
                  onSelectMember(m.id);
                  setFocusNonce((n) => n + 1);
                }}
                className={`inline-flex items-center gap-2 min-h-[40px] px-3 py-1.5 rounded-xl border text-xs font-medium shrink-0 transition-colors whitespace-nowrap ${
                  active
                    ? 'bg-cyan-500/15 border-cyan-400/50 text-cyan-200'
                    : 'bg-[#0b0e12] border-white/[0.08] text-zinc-400 hover:text-zinc-200'
                }`}
              >
                <span
                  className="w-2 h-2 rounded-full shrink-0"
                  style={{
                    backgroundColor:
                      m.movementState === 'driving' ? '#06B6D4' : '#64748B',
                  }}
                />
                <span>{m.name.split(' ')[0]}</span>
              </button>
            );
          })}
        </div>

        {/* Highlighted Member Header & Speedometer */}
        <SectionCard className="p-4">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <MemberAvatar member={activeMember} size="lg" />
              <div className="min-w-0">
                <h2 className="text-base font-semibold text-zinc-100 truncate">
                  {activeMember.name}
                </h2>
                <div className="flex items-center gap-2 mt-0.5">
                  <MovementBadgeText state={activeMember.movementState} />
                  <span className="text-zinc-600" aria-hidden="true">·</span>
                  <BatteryInline
                    percent={activeMember.batteryPercent}
                    isCharging={activeMember.isCharging}
                  />
                </div>
              </div>
            </div>

            {/* Digital Speed Indicator */}
            <div className="shrink-0 text-right pl-3 border-l border-white/[0.08]">
              <div className="text-3xl font-bold font-mono tabular-nums text-cyan-400 leading-none">
                {speedInfo.value}
              </div>
              <div className="text-[11px] font-mono text-zinc-400 mt-1">
                {speedInfo.unit}
              </div>
            </div>
          </div>

          <div className="mt-4 pt-3 border-t border-white/[0.06] space-y-2">
            <div className="flex items-start justify-between gap-3 text-xs">
              <span className="text-zinc-400">Current street</span>
              <span className="text-zinc-100 font-medium text-right">
                {activeMember.currentStreet}
              </span>
            </div>
            <div className="flex items-center justify-between gap-3 text-xs">
              <span className="text-zinc-400">GPS accuracy</span>
              <span className="text-zinc-200 font-mono tabular-nums">
                ±{activeMember.location.accuracyMeters} m
              </span>
            </div>
            <div className="flex items-center justify-between gap-3 text-xs">
              <span className="text-zinc-400">Last ping</span>
              <span
                className={`font-mono tabular-nums ${
                  isStale ? 'text-amber-400 font-semibold' : 'text-emerald-400'
                }`}
              >
                {formatRelativeTime(activeMember.lastUpdatedIso)}
              </span>
            </div>
          </div>
        </SectionCard>

        {/* Live Route Stats */}
        <div className="grid grid-cols-3 gap-2.5">
          <SectionCard className="p-3">
            <div className="flex items-center gap-1.5 text-[11px] text-zinc-400">
              <Clock className="w-3.5 h-3.5 text-cyan-400" aria-hidden="true" />
              <span>ETA</span>
            </div>
            <div className="mt-1.5 text-lg font-semibold font-mono tabular-nums text-zinc-100">
              {activeMember.etaMinutes !== null ? `${activeMember.etaMinutes}m` : '—'}
            </div>
            <div className="text-[11px] text-zinc-500 truncate">
              {activeMember.etaDestination ?? 'No destination'}
            </div>
          </SectionCard>

          <SectionCard className="p-3">
            <div className="flex items-center gap-1.5 text-[11px] text-zinc-400">
              <Route className="w-3.5 h-3.5 text-emerald-400" aria-hidden="true" />
              <span>Traveled</span>
            </div>
            <div className="mt-1.5 text-lg font-semibold font-mono tabular-nums text-zinc-100">
              {activeTrip
                ? formatDistance(activeTrip.distanceMiles, settings.unitSystem)
                : '—'}
            </div>
            <div className="text-[11px] text-zinc-500 truncate">
              {formatDistance(activeMember.distanceFromHomeMiles, settings.unitSystem)} home
            </div>
          </SectionCard>

          <SectionCard className="p-3">
            <div className="flex items-center gap-1.5 text-[11px] text-zinc-400">
              <Timer className="w-3.5 h-3.5 text-zinc-300" aria-hidden="true" />
              <span>Duration</span>
            </div>
            <div className="mt-1.5 text-lg font-semibold font-mono tabular-nums text-zinc-100">
              {activeTrip ? formatDuration(activeTrip.durationMinutes) : '—'}
            </div>
            <div className="text-[11px] text-zinc-500 truncate">
              {activeTrip?.status === 'active' ? 'In progress' : 'Last trip'}
            </div>
          </SectionCard>
        </div>

        {/* Route Origin / Destination */}
        {activeTrip ? (
          <SectionCard className="p-4">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-xs font-semibold text-zinc-300">Active Route Telemetry</h3>
              <span className="inline-flex items-center gap-1 text-[11px] text-cyan-400">
                <Navigation className="w-3 h-3" aria-hidden="true" />
                <span>Recorded GPS</span>
              </span>
            </div>
            <div className="space-y-2.5 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="text-zinc-400">Departed</span>
                <span className="text-zinc-100 font-medium">{activeTrip.startLabel}</span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-zinc-400">Heading</span>
                <span className="text-zinc-100 font-medium">{activeTrip.endLabel}</span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-zinc-400">Peak speed</span>
                <span className="text-zinc-200 font-mono tabular-nums">
                  {formatSpeedValue(activeTrip.maxSpeedMph, settings.unitSystem).value}{' '}
                  {speedInfo.unit}
                </span>
              </div>
            </div>
          </SectionCard>
        ) : null}
      </aside>
    </div>
  );
};
