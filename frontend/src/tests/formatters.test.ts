import { beforeEach, describe, expect, it, vi } from 'vitest';

import {
  formatAccuracy,
  formatDistance,
  formatRelativeTime,
  formatSpeed,
  formatSpeedValue,
  getMinutesSince,
  getMovementLabel,
  getSignalLabel,
} from '@/utils/formatters';
import type { FamilyMember } from '@/types/familyLocator';

const member = {
  sharingEnabled: true,
  signalQuality: 'stale',
} as FamilyMember;

describe('format utilities', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-12-10T12:00:00Z'));
  });

  it('formats metric and imperial distances', () => {
    expect(formatDistance(10, 'imperial')).toBe('10 mi');
    expect(formatDistance(10, 'metric')).toBe('16 km');
    expect(formatDistance(1.4, 'imperial')).toBe('1.4 mi');
    expect(formatDistance(null, 'metric')).toBe('—');
  });

  it('formats speed and handles missing sensors', () => {
    expect(formatSpeed(30, 'imperial')).toBe('30 mph');
    expect(formatSpeed(30, 'metric')).toBe('48 km/h');
    expect(formatSpeed(null, 'metric')).toBe('—');
    expect(formatSpeedValue(30, 'metric')).toEqual({ value: '48', unit: 'km/h' });
  });

  it('formats relative times and handles never-updated members', () => {
    expect(formatRelativeTime('2026-12-10T11:59:30Z')).toBe('Just now');
    expect(formatRelativeTime('2026-12-10T11:55:00Z')).toBe('5m ago');
    expect(formatRelativeTime('2026-12-10T10:00:00Z')).toBe('2h ago');
    expect(formatRelativeTime(null)).toBe('Never');
    expect(getMinutesSince(null)).toBeNull();
  });

  it('formats accuracy and labels states honestly', () => {
    expect(formatAccuracy(12, 'metric')).toBe('±12 m');
    expect(formatAccuracy(null, 'metric')).toBe('—');
    expect(getMovementLabel('cycling')).toBe('Cycling');
    expect(getSignalLabel('stale', member)).toBe('Stale location');
    expect(getSignalLabel('paused')).toBe('Sharing paused');
    expect(getSignalLabel('unknown')).toBe('Unknown');
  });
});
