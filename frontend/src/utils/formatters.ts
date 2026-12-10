import type {
  FamilyMember,
  MovementState,
  SignalQuality,
  UnitSystem,
} from '@/types/familyLocator';

const MILES_TO_KM = 1.60934;

export function formatDistance(miles: number | null, unitSystem: UnitSystem): string {
  if (miles === null || miles === undefined || Number.isNaN(miles)) return '—';
  if (unitSystem === 'metric') {
    const km = miles * MILES_TO_KM;
    return `${km < 10 ? km.toFixed(1) : Math.round(km)} km`;
  }
  return `${miles < 10 ? miles.toFixed(1) : Math.round(miles)} mi`;
}

export function formatSpeed(mph: number | null, unitSystem: UnitSystem): string {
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

export function formatRelativeTime(iso: string | null): string {
  if (!iso) return 'Never';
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
  return `${Math.round(meters)} m`;
}

export function formatAccuracy(meters: number | null, unitSystem: UnitSystem): string {
  if (meters === null || meters === undefined) return '—';
  if (unitSystem === 'imperial') {
    return `±${Math.round(meters * 3.28084)} ft`;
  }
  return `±${Math.round(meters)} m`;
}

export function getMovementLabel(state: MovementState): string {
  switch (state) {
    case 'driving':
      return 'Driving';
    case 'walking':
      return 'Walking';
    case 'cycling':
      return 'Cycling';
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
    case 'stale':
      return 'Stale location';
    case 'unavailable':
      return 'Unavailable';
    case 'paused':
      return 'Sharing paused';
    case 'unknown':
    default:
      return 'Unknown';
  }
}

export function getMinutesSince(iso: string | null): number | null {
  if (!iso) return null;
  return Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 60_000));
}

export function getMovementSourceLabel(member: FamilyMember): string | null {
  switch (member.movementSource) {
    case 'activity_sensor':
      return member.activityLabel ? `Activity: ${member.activityLabel}` : 'Activity sensor';
    case 'speed_sensor':
    case 'device_tracker':
    case 'speed':
      return 'Derived from speed';
    case 'paused':
      return null;
    default:
      return null;
  }
}

export function getEntityStatusLabel(status: string): string {
  switch (status) {
    case 'available':
      return 'Available';
    case 'unavailable':
      return 'Unavailable';
    case 'unknown':
      return 'Unknown';
    case 'missing':
      return 'Entity missing';
    case 'not_mapped':
      return 'Not mapped';
    default:
      return status;
  }
}
