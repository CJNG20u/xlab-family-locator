import { html, nothing, type TemplateResult } from 'lit';

import { icon } from '@/components/ui/icons';
import { errorBanner, memberAvatar } from '@/components/ui/primitives';
import type { XlabFamilyLocatorPanel } from '@/panel';
import type { SafetyEvent, SafetyEventType } from '@/types/familyLocator';
import { formatDayAndTime, formatRelativeTime } from '@/utils/formatters';

const CHECK_INS: Array<{
  type: SafetyEventType;
  label: string;
  icon: 'CheckCircle2' | 'MapPin' | 'AlertTriangle' | 'Phone';
  tone: string;
}> = [
  { type: 'checkin_ok', label: "I'm OK", icon: 'CheckCircle2', tone: 'emerald' },
  { type: 'checkin_arrived', label: 'Arrived safely', icon: 'MapPin', tone: 'cyan' },
  { type: 'checkin_help', label: 'Need assistance', icon: 'AlertTriangle', tone: 'amber' },
  { type: 'checkin_contact', label: 'Please contact me', icon: 'Phone', tone: 'cyan' },
];

function statusLabel(status: SafetyEvent['status']): string {
  switch (status) {
    case 'pending':
      return 'Pending cancellation window';
    case 'active':
      return 'Active';
    case 'acknowledged':
      return 'Acknowledged';
    case 'resolved':
      return 'Resolved';
    default:
      return 'Cancelled';
  }
}

function eventLabel(event: SafetyEvent): string {
  switch (event.eventType) {
    case 'sos':
      return 'SOS';
    case 'checkin_ok':
      return "I'm OK";
    case 'checkin_arrived':
      return 'Arrived safely';
    case 'checkin_help':
      return 'Needs assistance';
    default:
      return 'Please contact me';
  }
}

export function renderSafety(panel: XlabFamilyLocatorPanel): TemplateResult {
  const snapshot = panel.snapshot!;
  if (!snapshot.viewer.canConfigure) {
    return html`<div class="mx-auto h-full max-w-3xl p-4 lg:p-6">
      <div class="rounded-2xl border border-amber-500/35 bg-amber-950/25 p-4">
        <div class="flex items-start gap-3">
          <span class="text-amber-400">${icon('ShieldAlert', { size: 18 })}</span>
          <div>
            <div class="text-sm font-semibold text-amber-100">Safety Center requires administrator access</div>
            <p class="mt-1 text-xs leading-relaxed text-amber-100/80">
              Manual SOS, safety check-ins, acknowledgments and safety history are administrator-only. xLab never contacts emergency services automatically.
            </p>
          </div>
        </div>
      </div>
    </div>`;
  }

  const status = panel.safetyStatus;
  const membersById = new Map(snapshot.members.map((member) => [member.id, member]));
  const selectedMember = membersById.get(panel.safetyMemberId) ?? snapshot.members[0];
  const active = status?.activeEvents ?? [];
  const history = panel.safetyHistory?.events ?? [];

  return html`
    <div class="mx-auto h-full max-w-5xl space-y-3 overflow-y-auto p-3 pb-24 lg:p-6">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 class="text-lg font-semibold text-zinc-100">Safety Center</h2>
          <p class="mt-0.5 text-xs text-zinc-400">
            Manual SOS, voluntary check-ins and acknowledgment history. Not a certified emergency service.
          </p>
        </div>
        <button type="button" class="inline-flex min-h-[40px] items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-3.5 text-xs text-zinc-200 hover:bg-white/[0.08]" @click=${() => void panel.loadSafety()}>
          ${icon('RefreshCw', { size: 14, className: panel.safetyLoading ? 'animate-spin' : '' })}<span>Refresh</span>
        </button>
      </div>

      ${panel.safetyError ? errorBanner(panel.safetyError) : nothing}

      <div class="rounded-xl border border-rose-500/20 bg-rose-950/10 px-3 py-2 text-[11px] leading-relaxed text-rose-100/80">
        <strong>Not an emergency service.</strong> Use a phone call for emergencies. Delivery is not guaranteed and emergency services are never contacted automatically.
        <details class="mt-1 text-rose-200/70">
          <summary class="cursor-pointer select-none">Safety limitations and crash detection</summary>
          <p class="mt-1">Automatic crash detection is unsupported because official Companion sensors do not provide validated collision detection. Safety events are manual and depend on Home Assistant, the Companion app and OS notification settings.</p>
        </details>
      </div>

      ${!status?.enabled
        ? html`<section class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5">
            <h3 class="text-sm font-semibold text-zinc-100">Enable Safety Center</h3>
            <p class="mt-1 text-xs leading-relaxed text-zinc-400">Safety Center is opt-in. Choose authorized family-member contacts before enabling SOS and check-ins.</p>
            <div class="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
              ${snapshot.members.map((member) => {
                const selected = (status?.settings.contactMemberIds ?? []).includes(member.id);
                const self = member.id === panel.safetyMemberId;
                const target = status?.contacts.find((item) => item.memberId === member.id);
                return html`<button type="button" role="checkbox" aria-checked=${selected ? 'true' : 'false'} ?disabled=${self} class="flex min-h-[44px] items-center gap-2 rounded-xl border px-2.5 py-2 text-left disabled:cursor-not-allowed disabled:opacity-40 ${selected ? 'border-emerald-400/40 bg-emerald-500/10' : 'border-white/10 bg-black/30'}" @click=${() => panel.toggleSafetyContact(member.id)}>
                  <span class="flex h-4 w-4 shrink-0 items-center justify-center rounded border ${selected ? 'border-emerald-400 bg-emerald-500 text-black' : 'border-white/20 text-transparent'}">${icon('Check', { size: 11 })}</span>
                  ${memberAvatar(member, 'sm')}
                  <span class="min-w-0 flex-1">
                    <span class="block truncate text-xs font-medium text-zinc-100">${member.name}</span>
                    <span class="block truncate text-[10px] ${target?.available === false ? 'text-amber-300' : 'text-zinc-500'}">${self ? 'Current participant — not eligible' : target?.available === false ? target.reason ?? 'No Companion target' : 'Companion notifications available'}</span>
                  </span>
                </button>`;
              })}
            </div>
            <div class="mt-3 flex flex-wrap gap-2">
              <button type="button" ?disabled=${!(status?.settings.contactMemberIds ?? []).length} class="inline-flex min-h-[38px] items-center gap-2 rounded-xl bg-cyan-500 px-4 text-xs font-semibold text-black disabled:opacity-40" @click=${() => void panel.updateSafetySettings({ enabled: true })}>
                ${icon('ShieldCheck', { size: 15 })}<span>Enable Safety Center</span>
              </button>
              <button type="button" ?disabled=${!(status?.settings.contactMemberIds ?? []).length} class="inline-flex min-h-[38px] items-center gap-2 rounded-xl border border-white/10 px-3 text-xs text-zinc-300 disabled:opacity-40" @click=${() => void panel.testSafetyNotification()}>${icon('RadioTower', { size: 14 })}<span>Test notification</span></button>
            </div>
            ${!(status?.settings.contactMemberIds ?? []).length
              ? html`<p class="mt-2 text-[11px] text-amber-300">Select at least one other participant with Companion notifications to enable Safety Center.</p>`
              : nothing}
          </section>`
        : html`
            <section class="grid grid-cols-1 gap-3 lg:grid-cols-2">
              <div class="rounded-2xl border border-rose-500/25 bg-[#0b0e12] p-4">
                <div class="flex items-center justify-between gap-2">
                  <h3 class="text-sm font-semibold text-zinc-100">Manual SOS</h3>
                  ${icon('Siren', { size: 18, className: 'text-rose-400' })}
                </div>
                <label class="mt-3 block text-[11px] text-zinc-400">Person
                  <select .value=${panel.safetyMemberId} @change=${(event: Event) => (panel.safetyMemberId = (event.target as HTMLSelectElement).value)} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100">
                    ${snapshot.members.map((member) => html`<option value=${member.id} ?selected=${member.id === panel.safetyMemberId}>${member.name}</option>`)}
                  </select>
                </label>
                ${panel.safetyPendingSos
                  ? html`<div class="mt-3 rounded-xl border border-rose-500/35 bg-rose-950/30 p-3 text-xs text-rose-100">
                      Send an SOS for <strong>${selectedMember?.name ?? 'this member'}</strong>? Authorized contacts will be notified. This does not contact emergency services.
                      <div class="mt-2 flex justify-end gap-2">
                        <button type="button" class="min-h-[34px] rounded-lg border border-white/10 px-2.5" @click=${() => (panel.safetyPendingSos = false)}>Cancel</button>
                        <button type="button" class="min-h-[34px] rounded-lg bg-rose-600 px-2.5 font-semibold text-white" @click=${() => void panel.triggerSafety('sos')}>Send SOS</button>
                      </div>
                    </div>`
                  : html`<button type="button" ?disabled=${!selectedMember} class="mt-3 inline-flex min-h-[48px] w-full items-center justify-center gap-2 rounded-xl bg-rose-600 px-4 text-sm font-bold text-white hover:bg-rose-500 disabled:opacity-40" @click=${() => (panel.safetyPendingSos = true)}>${icon('Siren', { size: 18 })}<span>Send SOS</span></button>`}
              </div>

              <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-4">
                <h3 class="text-sm font-semibold text-zinc-100">Safety check-ins</h3>
                <p class="mt-0.5 text-[11px] text-zinc-500">Voluntary messages sent to authorized safety contacts.</p>
                <div class="mt-3 grid grid-cols-2 gap-2">
                  ${CHECK_INS.map((item) => html`<button type="button" ?disabled=${!selectedMember} class="inline-flex min-h-[42px] items-center justify-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.04] px-2 text-[11px] font-medium text-zinc-200 hover:bg-white/[0.08] disabled:opacity-40" @click=${() => void panel.triggerSafety(item.type)}>${icon(item.icon, { size: 14 })}<span>${item.label}</span></button>`)}
                </div>
                <div class="mt-3 flex items-center justify-between gap-2 text-[11px] text-zinc-500">
                  <span>${status.settings.includeLocation ? 'Last known place may be included.' : 'Location excluded by privacy setting.'}</span>
                  <button type="button" class="text-cyan-400 hover:text-cyan-300" @click=${() => void panel.updateSafetySettings({ include_location: !status.settings.includeLocation })}>${status.settings.includeLocation ? 'Hide location' : 'Include location'}</button>
                </div>
              </div>
            </section>

            <section class="space-y-3">
              <h3 class="text-sm font-semibold text-zinc-200">Active safety events</h3>
              ${active.length === 0
                ? html`<div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5 text-center text-xs text-zinc-500">No active safety events.</div>`
                : active.map((event) => {
                    const member = membersById.get(event.memberId);
                    return html`<div class="rounded-2xl border border-rose-500/25 bg-[#0b0e12] p-4">
                      <div class="flex flex-wrap items-start justify-between gap-3">
                        <div class="flex items-start gap-3">
                          ${member ? memberAvatar(member, 'md') : nothing}
                          <div>
                            <div class="flex flex-wrap items-center gap-2">
                              <h4 class="text-sm font-semibold text-zinc-100">${eventLabel(event)} · ${member?.name ?? 'Unknown member'}</h4>
                              <span class="rounded-full border border-amber-400/30 bg-amber-500/10 px-2 py-0.5 text-[10px] text-amber-200">${statusLabel(event.status)}</span>
                            </div>
                            <p class="mt-1 text-xs text-zinc-400">${formatDayAndTime(event.createdAtIso)} · ${event.notificationResult}${event.status === 'pending' && event.dispatchAtIso ? ` · dispatch scheduled ${formatDayAndTime(event.dispatchAtIso)}` : ''}${event.locationLabel ? ` · ${event.locationLabel}` : ''}${event.locationAgeMinutes !== null ? ` (${event.locationAgeMinutes} min old)` : ''}${event.batteryPercent !== null ? ` · battery ${event.batteryPercent}%` : ''}</p>
                            ${event.failureReason ? html`<p class="mt-1 text-[11px] text-rose-300">${event.failureReason}</p>` : nothing}
                            ${event.acknowledgedBy.length > 0 ? html`<p class="mt-1 text-[11px] text-emerald-300">Acknowledged by ${event.acknowledgedBy.join(', ')}</p>` : nothing}
                          </div>
                        </div>
                        <div class="flex flex-wrap gap-1.5">
                          <button type="button" class="min-h-[34px] rounded-lg border border-emerald-400/30 bg-emerald-500/10 px-2.5 text-[11px] text-emerald-200" @click=${() => void panel.acknowledgeSafety(event.id)}>Acknowledge</button>
                          <button type="button" class="min-h-[34px] rounded-lg border border-white/10 px-2.5 text-[11px] text-zinc-300" @click=${() => void panel.cancelSafety(event.id)}>Cancel</button>
                          <button type="button" class="min-h-[34px] rounded-lg border border-cyan-400/30 px-2.5 text-[11px] text-cyan-200" @click=${() => void panel.resolveSafety(event.id)}>Resolve</button>
                        </div>
                      </div>
                    </div>`;
                  })}
            </section>

            <section class="space-y-3">
              <h3 class="text-sm font-semibold text-zinc-200">Safety history</h3>
              ${history.length === 0
                ? html`<div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5 text-center text-xs text-zinc-500">No safety history recorded.</div>`
                : html`<div class="divide-y divide-white/[0.06] rounded-2xl border border-white/[0.08] bg-[#0b0e12]">
                    ${history.map((event) => {
                      const member = membersById.get(event.memberId);
                      return html`<div class="flex flex-wrap items-start justify-between gap-2 p-3.5 text-xs">
                        <div>
                          <div class="font-medium text-zinc-200">${eventLabel(event)} · ${member?.name ?? 'Unknown'}</div>
                          <div class="mt-0.5 text-[11px] text-zinc-500">${formatRelativeTime(event.createdAtIso)} · ${event.notificationResult}${event.locationLabel ? ` · ${event.locationLabel}` : ''}${event.acknowledgedBy.length ? ` · acknowledged by ${event.acknowledgedBy.join(', ')}` : ''}</div>
                        </div>
                        <span class="rounded-full border px-2 py-0.5 text-[10px] ${event.status === 'resolved' ? 'border-emerald-400/30 text-emerald-300' : event.status === 'cancelled' ? 'border-white/10 text-zinc-500' : 'border-amber-400/30 text-amber-300'}">${statusLabel(event.status)}</span>
                      </div>`;
                    })}
                  </div>`}
            </section>

            <section class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-4">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 class="text-sm font-semibold text-zinc-100">Safety contacts</h3>
                  <p class="mt-0.5 text-[11px] text-zinc-500">Only these enrolled Companion targets receive safety notifications.</p>
                </div>
                <button type="button" class="text-[11px] text-zinc-400 hover:text-zinc-200" @click=${() => void panel.updateSafetySettings({ enabled: false })}>Disable Safety Center</button>
              </div>
              <div class="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
                ${snapshot.members.map((member) => {
                  const selected = status.settings.contactMemberIds.includes(member.id);
                  const self = member.id === panel.safetyMemberId;
                  const target = status.contacts.find((item) => item.memberId === member.id);
                  return html`<button type="button" role="checkbox" aria-checked=${selected ? 'true' : 'false'} ?disabled=${self} class="flex min-h-[42px] items-center gap-2 rounded-xl border px-2.5 py-1.5 text-left disabled:opacity-40 ${selected ? 'border-emerald-400/40 bg-emerald-500/10' : 'border-white/10 bg-black/30'}" @click=${() => panel.toggleSafetyContact(member.id)}>
                    <span class="flex h-4 w-4 shrink-0 items-center justify-center rounded border ${selected ? 'border-emerald-400 bg-emerald-500 text-black' : 'border-white/20 text-transparent'}">${icon('Check', { size: 11 })}</span>
                    ${memberAvatar(member, 'sm')}
                    <span class="min-w-0 flex-1">
                      <span class="block truncate text-[11px] font-medium text-zinc-100">${member.name}</span>
                      <span class="block truncate text-[10px] ${target?.available === false ? 'text-amber-300' : 'text-zinc-500'}">${self ? 'Current participant' : target?.available === false ? target.reason ?? 'No Companion target' : 'Notifications available'}</span>
                    </span>
                  </button>`;
                })}
              </div>
              <div class="mt-2 flex justify-end">
                <button type="button" class="inline-flex min-h-[32px] items-center gap-1.5 rounded-lg border border-white/10 px-2.5 text-[11px] text-zinc-300" @click=${() => void panel.testSafetyNotification()}>${icon('RadioTower', { size: 12 })}<span>Test notification</span></button>
              </div>
            </section>`}
    </div>
  `;
}
