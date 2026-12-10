import React from 'react';
import {
  AlertTriangle,
  Battery,
  BatteryCharging,
  BatteryLow,
  Car,
  Footprints,
  HelpCircle,
  Lock,
  MapPin,
  Radio,
  WifiOff,
} from 'lucide-react';
import type { FamilyMember, MovementState } from '@/src/types/familyLocator';
import { getMinutesSince, getMovementLabel, getSignalLabel } from '@/src/utils/formatters';

export const MemberAvatar: React.FC<{
  member: Pick<FamilyMember, 'name' | 'initials' | 'avatarUrl' | 'accentColor' | 'sharingEnabled'>;
  size?: 'sm' | 'md' | 'lg';
}> = ({ member, size = 'md' }) => {
  const dim =
    size === 'sm' ? 'w-9 h-9 text-xs' : size === 'lg' ? 'w-12 h-12 text-sm' : 'w-10 h-10 text-xs';

  return (
    <div
      className={`relative shrink-0 rounded-full p-[2px] ${dim}`}
      style={{
        backgroundColor: member.sharingEnabled ? member.accentColor : '#475569',
      }}
    >
      {member.avatarUrl ? (
        <img
          src={member.avatarUrl}
          alt={member.name}
          referrerPolicy="no-referrer"
          className="w-full h-full rounded-full object-cover border border-black"
        />
      ) : (
        <div className="w-full h-full rounded-full bg-[#12161c] border border-black flex items-center justify-center font-semibold text-zinc-100">
          {member.initials}
        </div>
      )}
    </div>
  );
};

export const MovementBadgeText: React.FC<{ state: MovementState }> = ({ state }) => {
  const Icon =
    state === 'driving'
      ? Car
      : state === 'walking'
        ? Footprints
        : state === 'stationary'
          ? MapPin
          : HelpCircle;
  const color =
    state === 'driving'
      ? 'text-cyan-400'
      : state === 'walking'
        ? 'text-emerald-400'
        : state === 'stationary'
          ? 'text-zinc-300'
          : 'text-amber-400';

  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-medium ${color}`}>
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{getMovementLabel(state)}</span>
    </span>
  );
};

export const SignalStatusText: React.FC<{ member: FamilyMember }> = ({ member }) => {
  const mins = getMinutesSince(member.lastUpdatedIso);
  const isStale = !member.sharingEnabled || member.signalQuality === 'stale' || mins > 20;

  if (!member.sharingEnabled) {
    return (
      <span className="inline-flex items-center gap-1 text-xs text-zinc-400">
        <WifiOff className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
        <span>Sharing paused</span>
      </span>
    );
  }

  if (isStale) {
    return (
      <span className="inline-flex items-center gap-1 text-xs text-amber-400">
        <AlertTriangle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
        <span>{getSignalLabel(member.signalQuality, member)}</span>
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1 text-xs text-emerald-400">
      <Radio className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>Live</span>
    </span>
  );
};

export const BatteryInline: React.FC<{ percent: number; isCharging: boolean }> = ({
  percent,
  isCharging,
}) => {
  const isLow = percent <= 20;
  const Icon = isCharging ? BatteryCharging : isLow ? BatteryLow : Battery;
  const color = isCharging
    ? 'text-emerald-400'
    : isLow
      ? 'text-amber-400'
      : 'text-zinc-300';

  return (
    <span className={`inline-flex items-center gap-1 text-xs tabular-nums ${color}`}>
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{percent}%</span>
    </span>
  );
};

export const EncryptedNotice: React.FC<{ encrypted: boolean }> = ({ encrypted }) => (
  <span
    className={`inline-flex items-center gap-1 text-xs ${
      encrypted ? 'text-emerald-400/90' : 'text-amber-400'
    }`}
  >
    <Lock className="w-3 h-3 shrink-0" aria-hidden="true" />
    <span>{encrypted ? 'E2EE' : 'Unencrypted'}</span>
  </span>
);

export const SectionCard: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = '' }) => (
  <div
    className={`rounded-2xl bg-[#0b0e12] border border-white/[0.08] ${className}`}
  >
    {children}
  </div>
);

export const ToggleSwitch: React.FC<{
  checked: boolean;
  onChange: (next: boolean) => void;
  label: string;
  description?: string;
  disabled?: boolean;
}> = ({ checked, onChange, label, description, disabled = false }) => (
  <div className="flex items-center justify-between gap-4 py-2">
    <div className="min-w-0">
      <div className="text-sm font-medium text-zinc-100">{label}</div>
      {description ? (
        <div className="text-xs text-zinc-400 mt-0.5">{description}</div>
      ) : null}
    </div>
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`relative inline-flex h-7 w-12 shrink-0 cursor-pointer items-center rounded-full border transition-colors duration-150 focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 disabled:opacity-40 disabled:cursor-not-allowed ${
        checked
          ? 'bg-emerald-500/90 border-emerald-400/50'
          : 'bg-zinc-800 border-white/10'
      }`}
    >
      <span
        className={`inline-block h-5 w-5 transform rounded-full bg-white shadow-sm transition-transform duration-150 ${
          checked ? 'translate-x-6' : 'translate-x-1'
        }`}
      />
    </button>
  </div>
);
