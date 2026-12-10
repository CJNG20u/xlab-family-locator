import { html, type TemplateResult } from 'lit';

import { icon } from '@/components/ui/icons';
import { plannedNotice } from '@/components/ui/primitives';
import type { XlabFamilyLocatorPanel } from '@/panel';

export function renderAlerts(_panel: XlabFamilyLocatorPanel): TemplateResult {
  return html`
    <div class="mx-auto h-full max-w-5xl space-y-5 overflow-y-auto p-4 lg:p-6">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-lg font-semibold text-zinc-100">Smart Alerts</h2>
          <p class="mt-0.5 text-xs text-zinc-400">
            Local arrival, departure, schedule and device-health automations.
          </p>
        </div>
        <button
          type="button"
          disabled
          aria-disabled="true"
          class="inline-flex min-h-[42px] cursor-not-allowed items-center gap-2 whitespace-nowrap rounded-xl border border-white/10 bg-zinc-900 px-4 py-2 text-xs font-semibold text-zinc-500"
        >${icon('Plus', { size: 15 })}<span>New Alert (planned)</span></button>
      </div>

      ${plannedNotice({
        feature: 'Smart alerts and notifications',
        version: 'v0.3.0',
        description:
          'Arrival, departure, scheduled and low-battery rules need a notification engine plus geofence evaluation. No alert is simulated or silently discarded in v0.1.0.',
      })}

      <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-8 text-center">
        <div class="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl border border-white/10 bg-white/[0.04] text-cyan-400">
          ${icon('BellOff', { size: 20 })}
        </div>
        <p class="text-sm font-medium text-zinc-200">No smart alerts configured</p>
        <p class="mx-auto mt-1 max-w-md text-xs leading-relaxed text-zinc-400">
          The existing Home Assistant automation engine can already send notifications from
          <span class="font-mono">zone</span>, <span class="font-mono">device_tracker</span> and
          battery entities. Native xLab alert rules will be added in v0.3.0.
        </p>
      </div>

      <div class="grid grid-cols-1 gap-3 md:grid-cols-2">
        ${[
          ['Arrival & departure', 'Planned v0.3.0', 'MapPin'],
          ['Scheduled check-ins', 'Planned v0.3.0', 'CalendarClock'],
          ['Low battery', 'Planned v0.3.0', 'BatteryLow'],
          ['Location unavailable', 'Planned v0.3.0', 'WifiOff'],
        ].map(
          ([title, status, iconName]) => html`
            <div class="rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-4 opacity-65">
              <div class="flex items-start gap-3">
                <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-white/[0.08] bg-white/[0.04] text-zinc-400">
                  ${icon(iconName as 'MapPin' | 'CalendarClock' | 'BatteryLow' | 'WifiOff', { size: 17 })}
                </div>
                <div>
                  <h3 class="text-sm font-semibold text-zinc-200">${title}</h3>
                  <p class="mt-0.5 text-xs text-zinc-500">${status}</p>
                </div>
              </div>
            </div>
          `
        )}
      </div>

      <p class="text-center text-[11px] text-zinc-600">
        Paused and unavailable states on the live map are real. Notification delivery is not
        simulated.
      </p>
    </div>
  `;
}
