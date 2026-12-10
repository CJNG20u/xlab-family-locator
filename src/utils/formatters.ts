import type {
  FamilyMember,
  MovementState,
  SignalQuality,
  UnitSystem,
} from '@/src/types/familyLocator';

const MILES_TO_KM = 1.60934;

export function formatDistance(miles: number, unitSystem: UnitSystem): string {
  if (unitSystem === 'metric') {
    const km = miles * MILES_TO_KM;
    return `${km < 10 ? km.toFixed(1) : Math.round(km)} km`;
  }
  return `${miles < 10 ? miles.toFixed(1) : Math.round(miles)} mi`;
}

export function formatSpeed(
  mph: number | null,
  unitSystem: UnitSystem
): string {
  if (mph === null || mph === undefined) return '—';
  if (unitSystem === 'metric') {
    return `${Math.round(mph * MILES_TO_KM)} km/h`;
  }
  return `${Math.round(mph)} mph`;
}

export function formatSpeedValue(
  mph: number | null,
  unitSystem: UnitSystem
): { value: string; unit: string } {
  if (mph === null || mph === undefined) {
    return { value: '—', unit: unitSystem === 'metric' ? 'km/h' : 'mph' };
  }
  if (unitSystem === 'metric') {
    return { value: String(Math.round(mph * MILES_TO_KM)), unit: 'km/h' };
  }
  return { value: String(Math.round(mph)), unit: 'mph' };
}

export function formatRelativeTime(iso: string): string {
  const diffSec = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (diffSec < 45) return 'Just now';
  const mins = Math.floor(diffSec / 60);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

export function formatClockTime(iso: string): string {
  return new Date(iso).toLocaleTimeString([], {
    hour: 'numeric',
    minute: '2-digit',
  });
}

export function formatDayAndTime(iso: string): string {
  return new Date(iso).toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

export function formatDuration(minutes: number): string {
  if (minutes < 60) return `${minutes} min`;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return m === 0 ? `${h}h` : `${h}h ${m}m`;
}

export function formatRadius(meters: number, unitSystem: UnitSystem): string {
  if (unitSystem === 'imperial') {
    const feet = Math.round(meters * 3.28084);
    if (feet >= 1320) {
      return `${(meters / 1609.34).toFixed(2)} mi`;
    }
    return `${feet} ft`;
  }
  return `${meters} m`;
}

export function getMovementLabel(state: MovementState): string {
  switch (state) {
    case 'driving':
      return 'Driving';
    case 'walking':
      return 'Walking';
    case 'stationary':
      return 'Stationary';
    case 'unknown':
    default:
      return 'Unknown';
  }
}

export function getSignalLabel(signal: SignalQuality, member?: FamilyMember): string {
  if (member && !member.sharingEnabled) return 'Sharing paused';
  switch (signal) {
    case 'live':
      return 'Live';
    case 'low_battery':
      return 'Low battery';
    case 'stale':
      return 'Stale signal';
    case 'offline':
    default:
      return 'Unavailable';
  }
}

export function getMinutesSince(iso: string): number {
  return Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 60_000));
}
