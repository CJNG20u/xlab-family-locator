import React, { useMemo, useState } from 'react';
import {
  ChevronDown,
  ChevronUp,
  Clock,
  Gauge,
  MapPin,
  Route,
  Waypoints,
} from 'lucide-react';
import type {
  FamilyMember,
  LocatorSettings,
  SavedPlace,
  TripRecord,
} from '@/src/types/familyLocator';
import { LocatorMap } from '@/src/components/map/LocatorMap';
import { MemberAvatar, SectionCard } from '@/src/components/ui/Primitives';
import {
  formatClockTime,
  formatDayAndTime,
  formatDistance,
  formatDuration,
  formatSpeed,
} from '@/src/utils/formatters';

type DateRangeFilter = 'today' | '24h' | '3d' | '7d' | 'custom';

interface TripHistoryScreenProps {
  members: FamilyMember[];
  places: SavedPlace[];
  trips: TripRecord[];
  settings: LocatorSettings;
  initialMemberFilter?: string | null;
}

export const TripHistoryScreen: React.FC<TripHistoryScreenProps> = ({
  members,
  places,
  trips,
  settings,
  initialMemberFilter = null,
}) => {
  const [dateFilter, setDateFilter] = useState<DateRangeFilter>('7d');
  const [customStart, setCustomStart] = useState<string>(() => {
    const d = new Date(Date.now() - 7 * 86_400_000);
    return d.toISOString().slice(0, 10);
  });
  const [customEnd, setCustomEnd] = useState<string>(() =>
    new Date().toISOString().slice(0, 10)
  );
  const [memberFilter, setMemberFilter] = useState<string>(
    initialMemberFilter || 'all'
  );
  const [selectedTripId, setSelectedTripId] = useState<string | null>(
    trips[0]?.id ?? null
  );
  const [expandedTripId, setExpandedTripId] = useState<string | null>(
    trips[0]?.id ?? null
  );
  const [focusNonce, setFocusNonce] = useState(1);

  const filteredTrips = useMemo(() => {
    const now = Date.now();
    const startOfToday = new Date();
    startOfToday.setHours(0, 0, 0, 0);

    return trips.filter((trip) => {
      if (memberFilter !== 'all' && trip.memberId !== memberFilter) {
        return false;
      }
      const ts = new Date(trip.startedAtIso).getTime();
      if (dateFilter === 'today') return ts >= startOfToday.getTime();
      if (dateFilter === '24h') return ts >= now - 24 * 3_600_000;
      if (dateFilter === '3d') return ts >= now - 3 * 86_400_000;
      if (dateFilter === '7d') return ts >= now - 7 * 86_400_000;
      if (dateFilter === 'custom') {
        const startMs = new Date(`${customStart}T00:00:00`).getTime();
        const endMs = new Date(`${customEnd}T23:59:59`).getTime();
        return ts >= startMs && ts <= endMs;
      }
      return true;
    });
  }, [trips, memberFilter, dateFilter, customStart, customEnd]);

  const activeTrip =
    filteredTrips.find((t) => t.id === selectedTripId) ?? filteredTrips[0] ?? null;

  const displayedTripsOnMap = activeTrip ? [activeTrip] : filteredTrips;

  const totalDistance = useMemo(
    () => filteredTrips.reduce((acc, t) => acc + t.distanceMiles, 0),
    [filteredTrips]
  );

  const handleSelectTrip = (tripId: string) => {
    setSelectedTripId(tripId);
    setExpandedTripId((prev) => (prev === tripId ? null : tripId));
    setFocusNonce((n) => n + 1);
  };

  return (
    <div className="flex flex-col lg:flex-row h-full w-full overflow-hidden">
      {/* Historical Route Map */}
      <div className="relative flex-1 min-h-[40vh] lg:min-h-0 lg:h-full bg-black">
        <LocatorMap
          members={members}
          places={places}
          trips={displayedTripsOnMap}
          showGeofences={settings.showPlaceGeofences}
          mapStyle={settings.mapStyle}
          focusNonce={focusNonce}
        />

        {/* Route Source Legend (Recorded GPS vs Estimated Gap) */}
        <div className="absolute bottom-3 left-3 z-10 rounded-xl bg-[#0b0e12]/90 backdrop-blur-md border border-white/10 px-3 py-2 flex flex-wrap items-center gap-4 text-xs text-zinc-200">
          <div className="flex items-center gap-2">
            <span className="inline-block w-5 h-0.5 bg-emerald-400 rounded-full" />
            <span>Recorded GPS</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="inline-block w-5 border-t-2 border-dashed border-amber-400" />
            <span>Estimated gap (no signal)</span>
          </div>
        </div>
      </div>

      {/* Trip Timeline & Filters Side Panel */}
      <aside className="w-full lg:w-[420px] xl:w-[460px] shrink-0 bg-black border-t lg:border-t-0 lg:border-l border-white/[0.08] flex flex-col max-h-[52vh] lg:max-h-none lg:h-full overflow-y-auto">
        <div className="sticky top-0 z-10 bg-black/95 backdrop-blur-md p-4 border-b border-white/[0.06] space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-zinc-100">Trip History</h2>
              <p className="text-xs text-zinc-400 mt-0.5 tabular-nums">
                {filteredTrips.length} trips · {formatDistance(totalDistance, settings.unitSystem)} total
              </p>
            </div>
          </div>

          {/* Date Range Segmented Filter */}
          <div
            role="group"
            aria-label="Date range filter"
            className="grid grid-cols-5 gap-1 p-1 rounded-xl bg-[#0b0e12] border border-white/[0.08]"
          >
            {(
              [
                ['today', 'Today'],
                ['24h', '24h'],
                ['3d', '3d'],
                ['7d', '7d'],
                ['custom', 'Custom'],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setDateFilter(key)}
                className={`min-h-[34px] rounded-lg text-xs font-medium transition-colors whitespace-nowrap ${
                  dateFilter === key
                    ? 'bg-cyan-500 text-black font-semibold'
                    : 'text-zinc-400 hover:text-zinc-200'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {dateFilter === 'custom' ? (
            <div className="grid grid-cols-2 gap-2">
              <label className="block text-[11px] text-zinc-400">
                From
                <input
                  type="date"
                  value={customStart}
                  onChange={(e) => setCustomStart(e.target.value)}
                  className="mt-1 w-full rounded-lg bg-[#0b0e12] border border-white/10 px-2.5 py-1.5 text-xs text-zinc-100 font-mono"
                />
              </label>
              <label className="block text-[11px] text-zinc-400">
                To
                <input
                  type="date"
                  value={customEnd}
                  onChange={(e) => setCustomEnd(e.target.value)}
                  className="mt-1 w-full rounded-lg bg-[#0b0e12] border border-white/10 px-2.5 py-1.5 text-xs text-zinc-100 font-mono"
                />
              </label>
            </div>
          ) : null}

          {/* Member Filter */}
          <div className="flex items-center gap-1.5 overflow-x-auto pb-0.5">
            <button
              type="button"
              onClick={() => setMemberFilter('all')}
              className={`min-h-[34px] px-3 py-1 rounded-lg border text-xs font-medium shrink-0 transition-colors whitespace-nowrap ${
                memberFilter === 'all'
                  ? 'bg-zinc-100 text-black border-zinc-100 font-semibold'
                  : 'bg-[#0b0e12] border-white/[0.08] text-zinc-400 hover:text-zinc-200'
              }`}
            >
              Everyone
            </button>
            {members.map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setMemberFilter(m.id)}
                className={`min-h-[34px] px-3 py-1 rounded-lg border text-xs font-medium shrink-0 transition-colors whitespace-nowrap ${
                  memberFilter === m.id
                    ? 'bg-cyan-500/20 border-cyan-400/50 text-cyan-200'
                    : 'bg-[#0b0e12] border-white/[0.08] text-zinc-400 hover:text-zinc-200'
                }`}
              >
                {m.name.split(' ')[0]}
              </button>
            ))}
          </div>
        </div>

        {/* Timeline Cards */}
        <div className="p-3 space-y-2.5">
          {filteredTrips.length === 0 ? (
            <SectionCard className="p-6 text-center">
              <p className="text-sm font-medium text-zinc-200">No trips in this range</p>
              <p className="text-xs text-zinc-400 mt-1">
                Try expanding the date window or selecting Everyone.
              </p>
            </SectionCard>
          ) : (
            filteredTrips.map((trip) => {
              const member = members.find((m) => m.id === trip.memberId);
              const isSelected = activeTrip?.id === trip.id;
              const isExpanded = expandedTripId === trip.id;

              return (
                <SectionCard
                  key={trip.id}
                  className={`p-3.5 transition-colors ${
                    isSelected ? 'border-cyan-400/50 bg-[#10161e]' : 'hover:border-white/15'
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => handleSelectTrip(trip.id)}
                    aria-expanded={isExpanded}
                    className="w-full text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 rounded-xl"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-center gap-2.5 min-w-0">
                        {member ? <MemberAvatar member={member} size="sm" /> : null}
                        <div className="min-w-0">
                          <div className="text-xs text-zinc-400 tabular-nums">
                            {member?.name ?? 'Unknown'} · {formatDayAndTime(trip.startedAtIso)}
                            {trip.endedAtIso ? ` – ${formatClockTime(trip.endedAtIso)}` : ' – Live'}
                          </div>
                          <div className="text-sm font-semibold text-zinc-100 truncate mt-0.5">
                            {trip.startLabel} → {trip.endLabel}
                          </div>
                        </div>
                      </div>
                      <span className="text-zinc-400 shrink-0 mt-1">
                        {isExpanded ? (
                          <ChevronUp className="w-4 h-4" aria-hidden="true" />
                        ) : (
                          <ChevronDown className="w-4 h-4" aria-hidden="true" />
                        )}
                      </span>
                    </div>

                    <div className="mt-2.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-zinc-400 tabular-nums">
                      <span className="text-zinc-200 font-mono">
                        {formatDistance(trip.distanceMiles, settings.unitSystem)}
                      </span>
                      <span aria-hidden="true">·</span>
                      <span className="font-mono">{formatDuration(trip.durationMinutes)}</span>
                      <span aria-hidden="true">·</span>
                      <span>
                        {trip.hasEstimatedSegments ? (
                          <span className="text-amber-400">Includes estimated gap</span>
                        ) : (
                          <span className="text-emerald-400">Full GPS recorded</span>
                        )}
                      </span>
                    </div>
                  </button>

                  {isExpanded ? (
                    <div className="mt-3 pt-3 border-t border-white/[0.06] space-y-2.5">
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                        <div className="rounded-xl bg-black/50 border border-white/[0.06] p-2.5">
                          <div className="flex items-center gap-1 text-zinc-400 text-[11px]">
                            <Route className="w-3 h-3" aria-hidden="true" />
                            <span>Distance</span>
                          </div>
                          <div className="mt-1 font-mono font-semibold text-zinc-100 tabular-nums">
                            {formatDistance(trip.distanceMiles, settings.unitSystem)}
                          </div>
                        </div>
                        <div className="rounded-xl bg-black/50 border border-white/[0.06] p-2.5">
                          <div className="flex items-center gap-1 text-zinc-400 text-[11px]">
                            <Clock className="w-3 h-3" aria-hidden="true" />
                            <span>Duration</span>
                          </div>
                          <div className="mt-1 font-mono font-semibold text-zinc-100 tabular-nums">
                            {formatDuration(trip.durationMinutes)}
                          </div>
                        </div>
                        <div className="rounded-xl bg-black/50 border border-white/[0.06] p-2.5">
                          <div className="flex items-center gap-1 text-zinc-400 text-[11px]">
                            <Gauge className="w-3 h-3" aria-hidden="true" />
                            <span>Avg Speed</span>
                          </div>
                          <div className="mt-1 font-mono font-semibold text-zinc-100 tabular-nums">
                            {formatSpeed(trip.avgSpeedMph, settings.unitSystem)}
                          </div>
                        </div>
                        <div className="rounded-xl bg-black/50 border border-white/[0.06] p-2.5">
                          <div className="flex items-center gap-1 text-zinc-400 text-[11px]">
                            <Gauge className="w-3 h-3 text-cyan-400" aria-hidden="true" />
                            <span>Max Speed</span>
                          </div>
                          <div className="mt-1 font-mono font-semibold text-cyan-300 tabular-nums">
                            {formatSpeed(trip.maxSpeedMph, settings.unitSystem)}
                          </div>
                        </div>
                      </div>

                      <div className="text-xs text-zinc-400 space-y-1">
                        <div className="flex items-center gap-2">
                          <MapPin className="w-3.5 h-3.5 text-emerald-400 shrink-0" aria-hidden="true" />
                          <span>Start: {trip.startLabel}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <Waypoints className="w-3.5 h-3.5 text-rose-400 shrink-0" aria-hidden="true" />
                          <span>End: {trip.endLabel}</span>
                        </div>
                      </div>

                      <div className="text-[11px] text-zinc-400">
                        Segments:{' '}
                        {trip.segments.map((s) =>
                          s.source === 'recorded_gps' ? 'GPS' : 'Estimated Gap'
                        ).join(' → ')}
                      </div>
                    </div>
                  ) : null}
                </SectionCard>
              );
            })
          )}
        </div>
      </aside>
    </div>
  );
};
