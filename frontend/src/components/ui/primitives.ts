import { html, nothing, type TemplateResult } from 'lit';

import { icon } from '@/components/ui/icons';
import { getMinutesSince, getSignalLabel } from '@/utils/formatters';
import type { FamilyMember, MovementState } from '@/types/familyLocator';

type AvatarSize = 'sm' | 'md' | 'lg';

const AVATAR_SIZE: Record<AvatarSize, { box: string; text: string }> = {
  sm: { box: 'w-9 h-9', text: 'text-xs' },
  md: { box: 'w-10 h-10', text: 'text-xs' },
  lg: { box: 'w-12 h-12', text: 'text-sm' },
};

function safeAvatar(url: string | null | undefined): boolean {
  return Boolean(url) && (url!.startsWith('data:image/') || url!.startsWith('/'));
}

export function memberAvatar(
  member: Pick<FamilyMember, 'name' | 'initials' | 'avatarUrl' | 'accentColor' | 'sharingEnabled'>,
  size: AvatarSize = 'md'
): TemplateResult {
  const dims = AVATAR_SIZE[size];
  const borderColor = member.sharingEnabled ? member.accentColor : '#475569';
  return html`
    <div
      class="relative shrink-0 rounded-full p-[2px] ${dims.box}"
      style=${`background-color:${borderColor}`}
      title=${member.sharingEnabled ? member.name : `${member.name} — sharing paused`}
    >
      ${safeAvatar(member.avatarUrl)
        ? html`<img
            src=${member.avatarUrl!}
            alt=${member.name}
            referrerpolicy="no-referrer"
            class="w-full h-full rounded-full object-cover border border-black"
          />`
        : html`<div
            class="w-full h-full rounded-full bg-[#12161c] border border-black flex items-center justify-center font-semibold text-zinc-100 ${dims.text}"
          >
            ${member.initials}
          </div>`}
    </div>
  `;
}

export function movementBadge(state: MovementState): TemplateResult | typeof nothing {
  if (state === 'unknown') return nothing;
  const meta =
    state === 'driving'
      ? { name: 'Car' as const, color: 'text-cyan-400', label: 'Driving' }
      : state === 'walking'
        ? { name: 'Footprints' as const, color: 'text-emerald-400', label: 'Walking' }
        : state === 'cycling'
          ? { name: 'Bike' as const, color: 'text-emerald-400', label: 'Cycling' }
          : state === 'stationary'
            ? { name: 'MapPin' as const, color: 'text-zinc-300', label: 'Stationary' }
            : { name: 'HelpCircle' as const, color: 'text-amber-400', label: 'Unknown' };
  return html`<span class="inline-flex items-center gap-1.5 text-xs font-medium ${meta.color}">
    ${icon(meta.name, { size: 14, className: 'shrink-0' })}<span>${meta.label}</span>
  </span>`;
}

export function signalStatusText(member: FamilyMember): TemplateResult {
  if (!member.sharingEnabled) {
    return html`<span class="inline-flex items-center gap-1 text-xs text-zinc-400">
      ${icon('WifiOff', { size: 14, className: 'shrink-0' })}<span>Sharing paused</span>
    </span>`;
  }
  if (member.signalQuality === 'unavailable') {
    return html`<span class="inline-flex items-center gap-1 text-xs text-rose-400">
      ${icon('CloudOff', { size: 14, className: 'shrink-0' })}<span>Unavailable</span>
    </span>`;
  }
  if (member.signalQuality === 'unknown') {
    return html`<span class="inline-flex items-center gap-1 text-xs text-amber-400">
      ${icon('HelpCircle', { size: 14, className: 'shrink-0' })}<span>Unknown location</span>
    </span>`;
  }
  if (member.signalQuality === 'stale') {
    const minutes = getMinutesSince(member.lastUpdatedIso);
    return html`<span class="inline-flex items-center gap-1 text-xs text-amber-400">
      ${icon('AlertTriangle', { size: 14, className: 'shrink-0' })}
      <span>Stale location${minutes !== null ? ` · ${minutes}m` : ''}</span>
    </span>`;
  }
  return html`<span class="inline-flex items-center gap-1 text-xs text-emerald-400">
    ${icon('Radio', { size: 14, className: 'shrink-0' })}<span>${getSignalLabel(member.signalQuality, member)}</span>
  </span>`;
}

export function batteryInline(
  percent: number | null,
  isCharging: boolean | null
): TemplateResult {
  if (percent === null) {
    return html`<span class="inline-flex items-center gap-1 text-xs text-zinc-500" title="No battery sensor mapped">
      ${icon('HelpCircle', { size: 14, className: 'shrink-0' })}<span>—</span>
    </span>`;
  }
  const low = percent <= 20;
  const name = isCharging ? 'BatteryCharging' : low ? 'BatteryLow' : 'Battery';
  const color = isCharging ? 'text-emerald-400' : low ? 'text-amber-400' : 'text-zinc-300';
  return html`<span class="inline-flex items-center gap-1 text-xs tabular-nums ${color}">
    ${icon(name, { size: 14, className: 'shrink-0' })}<span>${percent}%</span>
  </span>`;
}

export function privacyNotice(): TemplateResult {
  return html`<span
    class="inline-flex items-center gap-1 text-xs text-emerald-400/90"
    title="Location data is served by your Home Assistant instance. This is not end-to-end encryption."
  >
    ${icon('ShieldCheck', { size: 12, className: 'shrink-0' })}<span>Local HA</span>
  </span>`;
}

export function toggleSwitch(options: {
  checked: boolean;
  label: string;
  description?: string;
  disabled?: boolean;
  onChange: (next: boolean) => void;
}): TemplateResult {
  const { checked, label, description, disabled = false, onChange } = options;
  return html`
    <div class="flex items-center justify-between gap-4 py-2">
      <div class="min-w-0">
        <div class="text-sm font-medium text-zinc-100">${label}</div>
        ${description ? html`<div class="text-xs text-zinc-400 mt-0.5">${description}</div>` : nothing}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked=${checked ? 'true' : 'false'}
        aria-label=${label}
        ?disabled=${disabled}
        @click=${() => onChange(!checked)}
        class="relative inline-flex h-7 w-12 shrink-0 cursor-pointer items-center rounded-full border transition-colors duration-150 focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 disabled:opacity-40 disabled:cursor-not-allowed ${checked
          ? 'bg-emerald-500/90 border-emerald-400/50'
          : 'bg-zinc-800 border-white/10'}"
      >
        <span
          class="inline-block h-5 w-5 transform rounded-full bg-white shadow-sm transition-transform duration-150 ${checked
            ? 'translate-x-6'
            : 'translate-x-1'}"
        ></span>
      </button>
    </div>
  `;
}

export function plannedNotice(options: {
  feature: string;
  version: string;
  description: string;
}): TemplateResult {
  return html`
    <div class="rounded-2xl border border-amber-500/35 bg-amber-950/25 p-4">
      <div class="flex items-start gap-3">
        <span class="text-amber-400 shrink-0">${icon('Info', { size: 18 })}</span>
        <div class="min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <span class="text-sm font-semibold text-amber-100">${options.feature}</span>
            <span class="rounded-full border border-amber-400/40 bg-amber-400/10 px-2 py-0.5 text-[11px] font-semibold text-amber-200">
              Planned for ${options.version}
            </span>
          </div>
          <p class="mt-1 text-xs leading-relaxed text-amber-100/80">${options.description}</p>
          <p class="mt-1.5 text-[11px] text-amber-200/60">
            This screen is intentionally disabled in v0.1.0. No simulated notifications, trips,
            SOS dispatches or crash detection are generated.
          </p>
        </div>
      </div>
    </div>
  `;
}

export function errorBanner(message: string | null): TemplateResult | typeof nothing {
  if (!message) return nothing;
  return html`
    <div class="rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-3 text-xs text-rose-100">
      <div class="flex items-start gap-2">
        ${icon('AlertTriangle', { size: 15, className: 'shrink-0 text-rose-400' })}
        <span>${message}</span>
      </div>
    </div>
  `;
}

export function emptyState(options: {
  iconName: 'UserPlus' | 'MapPinned' | 'BellOff' | 'Route';
  title: string;
  description: string;
  action?: TemplateResult;
}): TemplateResult {
  return html`
    <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-8 text-center">
      <div class="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl border border-white/10 bg-white/[0.04] text-cyan-400">
        ${icon(options.iconName, { size: 20 })}
      </div>
      <p class="text-sm font-semibold text-zinc-100">${options.title}</p>
      <p class="mx-auto mt-1 max-w-md text-xs leading-relaxed text-zinc-400">${options.description}</p>
      ${options.action ? html`<div class="mt-4">${options.action}</div>` : nothing}
    </div>
  `;
}

export function connectionBadge(status: string): TemplateResult {
  const connected = status === 'connected';
  const reconnecting = status === 'reconnecting';
  return html`
    <span class="inline-flex items-center gap-1.5 text-xs font-medium ${connected
      ? 'text-emerald-400'
      : reconnecting
        ? 'text-amber-400'
        : 'text-rose-400'}">
      ${icon(connected ? 'Wifi' : reconnecting ? 'RefreshCw' : 'CloudOff', { size: 14 })}
      <span>${connected ? 'Connected' : reconnecting ? 'Reconnecting' : 'Offline'}</span>
    </span>
  `;
}
