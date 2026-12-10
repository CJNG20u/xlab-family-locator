import { html, type TemplateResult } from 'lit';

import { icon } from '@/components/ui/icons';
import { plannedNotice } from '@/components/ui/primitives';
import type { XlabFamilyLocatorPanel } from '@/panel';

export function renderSafety(panel: XlabFamilyLocatorPanel): TemplateResult {
  const snapshot = panel.snapshot!;
  return html`
    <div class="mx-auto h-full max-w-5xl space-y-5 overflow-y-auto p-4 lg:p-6">
      <div>
        <h2 class="text-lg font-semibold text-zinc-100">Safety & Emergency</h2>
        <p class="mt-0.5 text-xs text-zinc-400">
          Manual SOS, emergency contacts and honest hardware capability reporting.
        </p>
      </div>

      ${plannedNotice({
        feature: 'Manual SOS and emergency contacts',
        version: 'v0.4.0',
        description:
          'SOS dispatch, emergency contact management and incident history require an audited notification flow. v0.1.0 does not dispatch, queue or simulate emergency notifications, and never contacts 911/112.',
      })}

      <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div class="space-y-4 rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5">
          <div class="flex items-start justify-between gap-3">
            <div>
              <h3 class="text-base font-semibold text-zinc-100">Manual SOS Dispatch</h3>
              <p class="mt-1 text-xs text-zinc-400">
                Planned: send an explicit alert with location to selected Home Assistant notify
                targets.
              </p>
            </div>
            ${icon('AlertOctagon', { size: 20, className: 'shrink-0 text-rose-400' })}
          </div>

          <label class="block text-xs text-zinc-400">
            Send SOS on behalf of
            <select
              class="mt-1.5 w-full rounded-xl border border-white/15 bg-black px-3 py-2.5 text-sm text-zinc-100 opacity-55"
              disabled
            >
              ${snapshot.members.length === 0
                ? html`<option>No enrolled members</option>`
                : snapshot.members.map(
                    (member) => html`<option>${member.name}</option>`
                  )}
            </select>
          </label>

          <label class="block text-xs text-zinc-400">
            Optional note for family
            <input
              type="text"
              disabled
              placeholder="Planned for v0.4.0"
              class="mt-1.5 w-full rounded-xl border border-white/15 bg-black px-3 py-2 text-sm text-zinc-100 opacity-55 placeholder:text-zinc-600"
            />
          </label>

          <button
            type="button"
            disabled
            aria-disabled="true"
            class="flex min-h-[48px] w-full cursor-not-allowed items-center justify-center gap-2 rounded-xl border border-rose-500/30 bg-rose-950/30 text-sm font-semibold text-rose-300/60"
          >${icon('ShieldAlert', { size: 16 })}<span>Send Manual SOS (unavailable)</span></button>

          <p class="text-[11px] leading-relaxed text-zinc-500">
            No emergency service is contacted. In a real emergency, call your local emergency
            number directly.
          </p>
        </div>

        <div class="space-y-4 rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5">
          <div class="flex items-start justify-between gap-3">
            <div>
              <h3 class="text-base font-semibold text-zinc-100">Experimental Crash Detection</h3>
              <p class="mt-1 text-xs font-medium text-amber-400">Unavailable in this integration</p>
            </div>
            ${icon('ShieldOff', { size: 20, className: 'shrink-0 text-amber-400' })}
          </div>

          <div class="space-y-2 rounded-xl border border-amber-500/25 bg-black/70 p-3.5 text-xs leading-relaxed text-zinc-300">
            <p>
              Automatic vehicle crash detection is <strong>not supported</strong> by the Home
              Assistant sidebar panel or standard Companion GPS payloads.
            </p>
            <p class="text-zinc-400">
              High-frequency IMU accelerometer fusion and OS-level impact detection cannot run
              reliably inside a browser WebView. xLab Family Locator does not simulate crash
              detection to avoid false confidence.
            </p>
          </div>

          <div class="flex items-center justify-between gap-4 opacity-55">
            <div>
              <div class="text-sm font-medium text-zinc-200">Automatic Crash Check</div>
              <div class="text-xs text-zinc-400">Requires verified native sensor capability</div>
            </div>
            <span class="whitespace-nowrap rounded-lg border border-white/10 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-500">Unsupported</span>
          </div>
        </div>
      </div>

      <div class="space-y-3 rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5">
        <div>
          <h3 class="text-sm font-semibold text-zinc-100">Emergency Contacts</h3>
          <p class="mt-0.5 text-xs text-zinc-400">
            Contact management is planned for v0.4.0. No phone number or notify service is stored
            by v0.1.0.
          </p>
        </div>
        <div class="rounded-xl border border-dashed border-white/10 bg-black/40 px-4 py-5 text-center text-xs text-zinc-500">
          No emergency contacts configured.
        </div>
      </div>

      <div class="space-y-3 rounded-2xl border border-white/[0.08] bg-[#0b0e12] p-5">
        <h3 class="text-sm font-semibold text-zinc-100">Emergency Alert History</h3>
        <p class="text-xs text-zinc-400">No SOS alerts recorded. Alert history is not simulated.</p>
      </div>
    </div>
  `;
}
