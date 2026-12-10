import { html, nothing, type TemplateResult } from 'lit';

import { icon } from '@/components/ui/icons';
import { errorBanner, memberAvatar } from '@/components/ui/primitives';
import type { XlabFamilyLocatorPanel } from '@/panel';
import type { AlertTriggerType, Weekday } from '@/types/familyLocator';
import { formatDayAndTime, formatRelativeTime } from '@/utils/formatters';

const DAYS: Array<[Weekday, string]> = [
  ['mon', 'Mon'],
  ['tue', 'Tue'],
  ['wed', 'Wed'],
  ['thu', 'Thu'],
  ['fri', 'Fri'],
  ['sat', 'Sat'],
  ['sun', 'Sun'],
];

const ALERT_TYPES: Array<[AlertTriggerType, string]> = [
  ['arrival', 'Arrives at a place'],
  ['departure', 'Leaves a place'],
  ['scheduled_arrival', 'Has not arrived by a time'],
  ['scheduled_departure', 'Has not left by a time'],
  ['low_battery', 'Low battery'],
  ['location_unavailable', 'Location unavailable or stale'],
  ['location_restored', 'Location updates restored'],
  ['battery_recovered', 'Battery recovered'],
  ['charging_started', 'Charging started'],
  ['charging_stopped', 'Charging stopped'],
  ['speed_threshold', 'Speed threshold'],
  ['extended_stay', 'Extended stay at a place'],
  ['trip_started', 'Trip started'],
  ['trip_completed', 'Trip completed'],
];

const PLACE_TYPES: AlertTriggerType[] = [
  'arrival',
  'departure',
  'scheduled_arrival',
  'scheduled_departure',
  'extended_stay',
];
const SCHEDULED_TYPES: AlertTriggerType[] = ['scheduled_arrival', 'scheduled_departure'];
const LOCATION_TYPES: AlertTriggerType[] = ['location_unavailable', 'location_restored'];

function typeLabel(type: AlertTriggerType): string {
  return ALERT_TYPES.find(([value]) => value === type)?.[1] ?? type;
}

function typeIcon(type: AlertTriggerType): 'MapPin' | 'CalendarClock' | 'BatteryLow' | 'WifiOff' | 'RadioTower' | 'Gauge' | 'BatteryCharging' | 'Route' {
  if (type === 'scheduled_arrival' || type === 'scheduled_departure') return 'CalendarClock';
  if (type === 'low_battery') return 'BatteryLow';
  if (type === 'location_unavailable') return 'WifiOff';
  if (type === 'location_restored') return 'RadioTower';
  if (type === 'speed_threshold') return 'Gauge';
  if (type === 'trip_started' || type === 'trip_completed') return 'Route';
  if (type === 'battery_recovered' || type === 'charging_started' || type === 'charging_stopped') return 'BatteryCharging';
  return 'MapPin';
}

function resultLabel(result: string): string {
  switch (result) {
    case 'sent':
      return 'Sent to service';
    case 'partial':
      return 'Partial';
    case 'failed':
      return 'Failed';
    case 'skipped':
      return 'Skipped';
    default:
      return 'Requested';
  }
}

export function renderAlerts(panel: XlabFamilyLocatorPanel): TemplateResult {
  const snapshot = panel.snapshot!;
  if (!snapshot.viewer.canConfigure) {
    return html`<div class="mx-auto h-full max-w-3xl p-4 lg:p-6">
      <div class="rounded-2xl border border-amber-500/35 bg-amber-950/25 p-4">
        <div class="flex items-start gap-3">
          <span class="text-amber-400 shrink-0">${icon('Info', { size: 18 })}</span>
          <div>
            <div class="text-sm font-semibold text-amber-100">Alert administration requires administrator access</div>
            <p class="mt-1 text-xs leading-relaxed text-amber-100/80">
              Viewing and changing alert rules, custom places, recipients and history requires an active Home Assistant administrator. Viewer access remains read-only and deny-by-default.
            </p>
          </div>
        </div>
      </div>
    </div>`;
  }

  const alerts = snapshot.alerts;
  const activeCount = panel.alertHistory?.stats.activeAlerts ?? alerts.filter((alert) => !alert.paused).length;
  const pausedCount = panel.alertHistory?.stats.pausedAlerts ?? alerts.filter((alert) => alert.paused).length;
  const triggeredToday = panel.alertHistory?.stats.triggeredToday ?? 0;
  const placesById = new Map(snapshot.places.map((place) => [place.id, place]));
  const membersById = new Map(snapshot.members.map((member) => [member.id, member]));

  return html`
    <div class="mx-auto h-full max-w-6xl space-y-5 overflow-y-auto p-4 lg:p-6">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 class="text-lg font-semibold text-zinc-100">Smart Alerts</h2>
          <p class="mt-0.5 text-xs text-zinc-400">
            Local arrival, departure, schedule and device-health notifications through official Companion services.
          </p>
        </div>
        <div class="flex flex-wrap gap-2">
          <button
            type="button"
            class="inline-flex min-h-[42px] items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-3.5 py-2 text-xs font-medium text-zinc-200 hover:bg-white/[0.08]"
            @click=${() => void panel.loadAlertHistory()}
          >${icon('RefreshCw', { size: 14, className: panel.alertHistoryLoading ? 'animate-spin' : '' })}<span>Refresh</span></button>
          <button
            type="button"
            class="inline-flex min-h-[42px] items-center gap-2 rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-black hover:bg-cyan-400"
            @click=${() => panel.openAlertEditor()}
          >${icon('Plus', { size: 15 })}<span>New Alert</span></button>
        </div>
      </div>

      <div class="grid grid-cols-3 gap-2.5">
        <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-3">
          <div class="flex items-center gap-1.5 text-[11px] text-zinc-400">${icon('Bell', { size: 14, className: 'text-emerald-400' })}<span>Active</span></div>
          <div class="mt-1 font-mono text-xl font-semibold tabular-nums text-zinc-100">${activeCount}</div>
        </div>
        <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-3">
          <div class="flex items-center gap-1.5 text-[11px] text-zinc-400">${icon('History', { size: 14, className: 'text-cyan-400' })}<span>Triggered today</span></div>
          <div class="mt-1 font-mono text-xl font-semibold tabular-nums text-zinc-100">${triggeredToday}</div>
        </div>
        <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-3">
          <div class="flex items-center gap-1.5 text-[11px] text-zinc-400">${icon('Pause', { size: 14, className: 'text-amber-400' })}<span>Paused</span></div>
          <div class="mt-1 font-mono text-xl font-semibold tabular-nums text-zinc-100">${pausedCount}</div>
        </div>
      </div>

      ${panel.alertHistoryError ? errorBanner(panel.alertHistoryError) : nothing}

      ${panel.alertEditorOpen
        ? html`<section class="rounded-2xl border border-cyan-400/25 bg-[#0b0e12] p-4">
            <div class="flex items-start justify-between gap-3">
              <div>
                <h3 class="text-sm font-semibold text-zinc-100">${panel.editingAlertId ? 'Edit alert' : 'Create alert'}</h3>
                <p class="mt-0.5 text-[11px] text-zinc-500">Rules are stored locally and evaluated server-side.</p>
              </div>
              <button type="button" class="text-zinc-400 hover:text-white" aria-label="Close alert editor" @click=${() => panel.closeAlertEditor()}>${icon('X', { size: 16 })}</button>
            </div>
            ${panel.alertError ? html`<div class="mt-3">${errorBanner(panel.alertError)}</div>` : nothing}

            <div class="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              <label class="block text-[11px] text-zinc-400">Alert name
                <input type="text" .value=${panel.alertName} @input=${(event: Event) => (panel.alertName = (event.target as HTMLInputElement).value)} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" placeholder="Arrival home" />
              </label>
              <label class="block text-[11px] text-zinc-400">Family member
                <select .value=${panel.alertMemberId} @change=${(event: Event) => (panel.alertMemberId = (event.target as HTMLSelectElement).value)} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100">
                  ${snapshot.members.map((member) => html`<option value=${member.id} ?selected=${member.id === panel.alertMemberId}>${member.name}</option>`)}
                </select>
              </label>
              <label class="block text-[11px] text-zinc-400">Alert type
                <select .value=${panel.alertType} @change=${(event: Event) => (panel.alertType = (event.target as HTMLSelectElement).value as AlertTriggerType)} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100">
                  ${ALERT_TYPES.map(([value, label]) => html`<option value=${value} ?selected=${value === panel.alertType}>${label}</option>`)}
                </select>
              </label>

              ${PLACE_TYPES.includes(panel.alertType)
                ? html`<label class="block text-[11px] text-zinc-400">Place
                    <select .value=${panel.alertPlaceId} @change=${(event: Event) => (panel.alertPlaceId = (event.target as HTMLSelectElement).value)} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100">
                      ${snapshot.places.map((place) => html`<option value=${place.id} ?selected=${place.id === panel.alertPlaceId}>${place.name}${place.source === 'custom' ? ' (custom)' : ''}</option>`)}
                    </select>
                  </label>`
                : nothing}

              ${SCHEDULED_TYPES.includes(panel.alertType)
                ? html`<label class="block text-[11px] text-zinc-400">By time
                    <input type="time" .value=${panel.alertScheduledTime} @input=${(event: Event) => (panel.alertScheduledTime = (event.target as HTMLInputElement).value)} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" />
                  </label>
                  <label class="block text-[11px] text-zinc-400">Grace period (minutes)
                    <input type="number" min="0" max="240" .value=${String(panel.alertGraceMinutes)} @input=${(event: Event) => (panel.alertGraceMinutes = Number((event.target as HTMLInputElement).value))} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" />
                  </label>`
                : nothing}

              ${['low_battery', 'battery_recovered'].includes(panel.alertType)
                ? html`<div class="text-[11px] text-zinc-400">Battery threshold (%)
                    <input type="number" min="1" max="100" .value=${String(panel.alertBatteryThreshold)} @input=${(event: Event) => (panel.alertBatteryThreshold = Number((event.target as HTMLInputElement).value))} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" />
                    <div class="mt-1 flex flex-wrap gap-1">${[5, 10, 15, 20].map((value) => html`<button type="button" class="min-h-[28px] rounded-md border border-white/10 px-2 text-[10px] ${panel.alertBatteryThreshold === value ? 'border-amber-400/40 bg-amber-500/15 text-amber-200' : 'text-zinc-400'}" @click=${() => (panel.alertBatteryThreshold = value)}>${value}%</button>`)}</div>
                  </div>`
                : nothing}

              ${panel.alertType === 'speed_threshold'
                ? html`<label class="block text-[11px] text-zinc-400">Speed threshold (mph)
                    <input type="number" min="1" max="140" .value=${String(panel.alertSpeedThreshold)} @input=${(event: Event) => (panel.alertSpeedThreshold = Number((event.target as HTMLInputElement).value))} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" />
                  </label>`
                : nothing}

              ${panel.alertType === 'extended_stay'
                ? html`<label class="block text-[11px] text-zinc-400">Stay duration (minutes)
                    <input type="number" min="5" max="1440" .value=${String(panel.alertStayMinutes)} @input=${(event: Event) => (panel.alertStayMinutes = Number((event.target as HTMLInputElement).value))} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" />
                  </label>`
                : nothing}

              ${LOCATION_TYPES.includes(panel.alertType)
                ? html`<div class="text-[11px] text-zinc-400">Stale threshold (minutes)
                    <input type="number" min="5" max="1440" .value=${String(panel.alertUnavailableMinutes)} @input=${(event: Event) => (panel.alertUnavailableMinutes = Number((event.target as HTMLInputElement).value))} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" />
                    <div class="mt-1 flex flex-wrap gap-1">${[15, 30, 60, 120].map((value) => html`<button type="button" class="min-h-[28px] rounded-md border border-white/10 px-2 text-[10px] ${panel.alertUnavailableMinutes === value ? 'border-amber-400/40 bg-amber-500/15 text-amber-200' : 'text-zinc-400'}" @click=${() => (panel.alertUnavailableMinutes = value)}>${value}m</button>`)}</div>
                  </div>`
                : nothing}

              <label class="block text-[11px] text-zinc-400">Active from (optional)
                <input type="time" .value=${panel.alertActiveStart} @input=${(event: Event) => (panel.alertActiveStart = (event.target as HTMLInputElement).value)} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" />
              </label>
              <label class="block text-[11px] text-zinc-400">Active until (optional)
                <input type="time" .value=${panel.alertActiveEnd} @input=${(event: Event) => (panel.alertActiveEnd = (event.target as HTMLInputElement).value)} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" />
              </label>
              <label class="block text-[11px] text-zinc-400">Cooldown (minutes)
                <input type="number" min="0" max="1440" .value=${String(panel.alertCooldownMinutes)} @input=${(event: Event) => (panel.alertCooldownMinutes = Number((event.target as HTMLInputElement).value))} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" />
              </label>
              <label class="block text-[11px] text-zinc-400">Exception dates (comma-separated YYYY-MM-DD)
                <input type="text" .value=${panel.alertExceptionDates.join(', ')} @change=${(event: Event) => (panel.alertExceptionDates = (event.target as HTMLInputElement).value.split(',').map((item) => item.trim()).filter(Boolean))} class="mt-1 w-full rounded-lg border border-white/15 bg-black px-2.5 py-1.5 text-xs text-zinc-100" placeholder="2026-12-25" />
              </label>
            </div>

            <div class="mt-3 space-y-2">
              <div class="text-[11px] text-zinc-400">Days</div>
              <div class="flex flex-wrap gap-1.5">
                ${DAYS.map(([day, label]) => html`<button type="button" role="switch" aria-checked=${panel.alertDays.includes(day) ? 'true' : 'false'} @click=${() => panel.toggleAlertDay(day)} class="min-h-[32px] rounded-lg border px-2.5 text-[11px] ${panel.alertDays.includes(day) ? 'border-cyan-400/40 bg-cyan-500/15 text-cyan-200' : 'border-white/10 text-zinc-400'}">${label}</button>`)}
              </div>
            </div>

            <div class="mt-3 space-y-2">
              <div class="text-[11px] text-zinc-400">Notification recipients</div>
              <div class="flex flex-wrap gap-1.5">
                ${panel.notificationTargets.length > 0
                  ? panel.notificationTargets.map((target) => html`<button type="button" role="switch" aria-checked=${panel.alertRecipientIds.includes(target.memberId) ? 'true' : 'false'} ?disabled=${!target.available || !target.consentGiven} @click=${() => panel.toggleAlertRecipient(target.memberId)} class="min-h-[32px] rounded-lg border px-2.5 text-[11px] ${panel.alertRecipientIds.includes(target.memberId) ? 'border-emerald-400/40 bg-emerald-500/15 text-emerald-200' : 'border-white/10 text-zinc-400'} ${!target.available || !target.consentGiven ? 'opacity-40' : ''}">${target.name} · ${target.available ? target.platform : target.reason ?? 'no Companion target'}</button>`)
                  : panel.snapshot!.members.map((member) => html`<button type="button" role="switch" aria-checked=${panel.alertRecipientIds.includes(member.id) ? 'true' : 'false'} @click=${() => panel.toggleAlertRecipient(member.id)} class="min-h-[32px] rounded-lg border px-2.5 text-[11px] ${panel.alertRecipientIds.includes(member.id) ? 'border-emerald-400/40 bg-emerald-500/15 text-emerald-200' : 'border-white/10 text-zinc-400'}">${member.name}</button>`)}
              </div>
              ${panel.notificationTargetsLoading ? html`<p class="text-[11px] text-zinc-500">Discovering Companion notification targets…</p>` : nothing}
              <p class="text-[11px] text-zinc-500">Only enrolled Companion targets can be selected. No arbitrary notify service names are accepted.</p>
            </div>

            <div class="mt-4 flex justify-end gap-2">
              <button type="button" class="min-h-[36px] rounded-lg border border-white/10 px-3 text-xs text-zinc-300" @click=${() => panel.closeAlertEditor()}>Cancel</button>
              <button type="button" ?disabled=${panel.alertSaving} class="min-h-[36px] rounded-lg bg-cyan-500 px-4 text-xs font-semibold text-black disabled:opacity-50" @click=${() => void panel.saveAlert()}>${panel.alertSaving ? 'Saving…' : 'Save alert'}</button>
            </div>
          </section>`
        : nothing}

      <section class="space-y-3">
        <div class="flex items-center justify-between gap-2">
          <h3 class="text-sm font-semibold text-zinc-200">Alert rules</h3>
          <button type="button" class="text-[11px] text-zinc-500 hover:text-zinc-300" @click=${() => void panel.clearAlertHistory()}>Clear history</button>
        </div>
        ${alerts.length === 0
          ? html`<div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-8 text-center">
              <div class="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl border border-white/10 bg-white/[0.04] text-cyan-400">${icon('BellOff', { size: 20 })}</div>
              <p class="text-sm font-medium text-zinc-200">No smart alerts configured</p>
              <p class="mx-auto mt-1 max-w-md text-xs leading-relaxed text-zinc-400">Create an arrival, departure, scheduled check-in, low-battery or location-health rule. Notifications use the official Home Assistant Companion targets.</p>
            </div>`
          : alerts.map((alert) => {
              const member = membersById.get(alert.memberId);
              const place = alert.placeId ? placesById.get(alert.placeId) : null;
              return html`<div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-4 ${alert.paused ? 'opacity-65' : ''}">
                <div class="flex flex-wrap items-start justify-between gap-3">
                  <div class="flex min-w-0 items-start gap-3">
                    ${member ? memberAvatar(member, 'md') : html`<div class="flex h-9 w-9 items-center justify-center rounded-xl border border-white/10 text-zinc-400">${icon(typeIcon(alert.triggerType), { size: 16 })}</div>`}
                    <div class="min-w-0">
                      <div class="flex flex-wrap items-center gap-2">
                        <h4 class="truncate text-sm font-semibold text-zinc-100">${alert.name}</h4>
                        ${alert.paused ? html`<span class="rounded-full border border-amber-400/30 bg-amber-500/10 px-2 py-0.5 text-[10px] text-amber-300">Paused</span>` : html`<span class="rounded-full border border-emerald-400/25 bg-emerald-500/10 px-2 py-0.5 text-[10px] text-emerald-300">Active</span>`}
                      </div>
                      <p class="mt-0.5 text-xs text-zinc-400">${member?.name ?? 'Unknown member'} · ${typeLabel(alert.triggerType)}${place ? ` · ${place.name}` : ''}</p>
                      <div class="mt-1 flex flex-wrap gap-x-2 gap-y-1 text-[11px] text-zinc-500">
                        ${alert.scheduledTime ? html`<span>By ${alert.scheduledTime}</span><span aria-hidden="true">·</span>` : nothing}
                        <span>${alert.days.join(', ')}</span>
                        <span aria-hidden="true">·</span>
                        <span>Cooldown ${alert.cooldownMinutes}m</span>
                        <span aria-hidden="true">·</span>
                        <span>Recipients ${alert.recipientMemberIds.length}</span>
                        ${alert.lastTriggeredIso ? html`<span aria-hidden="true">·</span><span>Last ${formatRelativeTime(alert.lastTriggeredIso)}</span>` : nothing}
                      </div>
                    </div>
                  </div>
                  <div class="flex flex-wrap gap-1.5">
                    <button type="button" class="min-h-[34px] rounded-lg border border-white/10 px-2.5 text-[11px] text-zinc-200 hover:bg-white/5" @click=${() => panel.openAlertEditor(alert)}>Edit</button>
                    <button type="button" class="min-h-[34px] rounded-lg border border-white/10 px-2.5 text-[11px] text-zinc-200 hover:bg-white/5" @click=${() => void panel.testAlert(alert.id)}>Test</button>
                    <button type="button" class="min-h-[34px] rounded-lg border border-white/10 px-2.5 text-[11px] text-zinc-200 hover:bg-white/5" @click=${() => void panel.toggleAlertPaused(alert)}>${alert.paused ? 'Resume' : 'Pause'}</button>
                    <button type="button" class="flex min-h-[34px] min-w-[34px] items-center justify-center rounded-lg border border-rose-500/20 bg-rose-500/10 text-rose-300" aria-label=${`Delete ${alert.name}`} @click=${() => (panel.pendingRemoveAlertId = alert.id)}>${icon('Trash2', { size: 13 })}</button>
                  </div>
                </div>
                ${panel.pendingRemoveAlertId === alert.id
                  ? html`<div class="mt-3 rounded-xl border border-rose-500/30 bg-rose-950/25 p-3 text-xs text-rose-100">
                      Delete <strong>${alert.name}</strong>? Its configuration is removed; existing history remains until cleared.
                      <div class="mt-2 flex justify-end gap-2">
                        <button type="button" class="min-h-[32px] rounded-lg border border-white/10 px-2.5" @click=${() => (panel.pendingRemoveAlertId = null)}>Cancel</button>
                        <button type="button" class="min-h-[32px] rounded-lg bg-rose-600 px-2.5 font-semibold text-white" @click=${() => void panel.removeAlert(alert.id)}>Delete</button>
                      </div>
                    </div>`
                  : nothing}
                ${panel.alertTestStatus[alert.id]
                  ? html`<p class="mt-2 rounded-lg border ${(panel.alertTestStatus[alert.id] ?? '').startsWith('failed') ? 'border-rose-500/25 bg-rose-950/20 text-rose-200' : 'border-white/[0.06] bg-black/40 text-zinc-400'} px-2 py-1.5 text-[11px]">${panel.alertTestStatus[alert.id]}</p>`
                  : nothing}
              </div>`;
            })}
      </section>

      <section class="space-y-3">
        <h3 class="text-sm font-semibold text-zinc-200">Alert history</h3>
        ${panel.alertHistoryLoading && !panel.alertHistory
          ? html`<div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-6 text-center text-xs text-zinc-400">Loading alert history…</div>`
          : !panel.alertHistory || panel.alertHistory.events.length === 0
            ? html`<div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-6 text-center text-xs text-zinc-500">No alert events recorded yet.</div>`
            : html`<div class="divide-y divide-white/[0.06] rounded-2xl border border-white/[0.08] bg-[#0b0e12]">
                ${panel.alertHistory.events.map((event) => {
                  const member = membersById.get(event.memberId);
                  return html`<div class="flex flex-wrap items-start justify-between gap-2 p-3.5 text-xs">
                    <div class="min-w-0">
                      <div class="font-medium text-zinc-200">${event.alertType.replaceAll('_', ' ')} · ${member?.name ?? 'Unknown'}</div>
                      <div class="mt-0.5 text-[11px] text-zinc-500">${formatDayAndTime(event.occurredAtIso)}${event.placeName ? ` · ${event.placeName}` : ''}${event.failureReason ? ` · ${event.failureReason}` : ''}</div>
                    </div>
                    <span class="rounded-full border px-2 py-0.5 text-[10px] ${event.result === 'sent' ? 'border-emerald-400/30 text-emerald-300' : event.result === 'failed' ? 'border-rose-400/30 text-rose-300' : 'border-white/10 text-zinc-400'}">${resultLabel(event.result)}</span>
                  </div>`;
                })}
                ${panel.alertHistory && panel.alertHistory.events.length < panel.alertHistory.total
                  ? html`<button type="button" ?disabled=${panel.alertHistoryLoading} class="w-full rounded-b-2xl border-t border-white/[0.06] px-3 py-2 text-[11px] text-zinc-400 hover:bg-white/[0.03] disabled:opacity-50" @click=${() => void panel.loadAlertHistory(true)}>${panel.alertHistoryLoading ? 'Loading…' : `Load more (${panel.alertHistory.total - panel.alertHistory.events.length} remaining)`}</button>`
                  : nothing}
              </div>`}
      </section>
    </div>
  `;
}
