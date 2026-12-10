import React, { useState } from 'react';
import {
  AlertOctagon,
  CheckCircle2,
  Phone,
  ShieldAlert,
  ShieldOff,
  Siren,
} from 'lucide-react';
import type {
  FamilyMember,
  SafetyConfig,
} from '@/src/types/familyLocator';
import { SectionCard } from '@/src/components/ui/Primitives';
import { formatDayAndTime } from '@/src/utils/formatters';

interface SafetyScreenProps {
  safety: SafetyConfig;
  members: FamilyMember[];
  onTriggerSos: (memberId: string, note?: string) => Promise<void>;
  onResolveIncident: (incidentId: string, status: 'resolved' | 'cancelled') => Promise<void>;
  onUpdateSafety: (patch: Partial<SafetyConfig>) => Promise<void>;
}

export const SafetyScreen: React.FC<SafetyScreenProps> = ({
  safety,
  members,
  onTriggerSos,
  onResolveIncident,
  onUpdateSafety,
}) => {
  const [senderId, setSenderId] = useState(members[0]?.id ?? '');
  const [sosNote, setSosNote] = useState('');
  const [confirmOpen, setConfirmOpen] = useState(false);

  const activeIncidents = safety.incidents.filter((i) => i.status === 'active');

  const toggleContact = async (contactId: string) => {
    const nextContacts = safety.emergencyContacts.map((c) =>
      c.id === contactId ? { ...c, enabled: !c.enabled } : c
    );
    await onUpdateSafety({ emergencyContacts: nextContacts });
  };

  const handleDispatchSos = async () => {
    await onTriggerSos(senderId, sosNote);
    setSosNote('');
    setConfirmOpen(false);
  };

  return (
    <div className="h-full overflow-y-auto p-4 lg:p-6 max-w-5xl mx-auto space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-zinc-100">Safety & Emergency</h2>
        <p className="text-xs text-zinc-400 mt-0.5">
          Manual family SOS dispatch via Home Assistant notifications and honest hardware capability reporting.
        </p>
      </div>

      {/* Active SOS Alert Banner */}
      {activeIncidents.map((inc) => {
        const member = members.find((m) => m.id === inc.memberId);
        return (
          <SectionCard
            key={inc.id}
            className="p-4 border-rose-500/60 bg-rose-950/30 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
          >
            <div className="flex items-start gap-3">
              <Siren className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" aria-hidden="true" />
              <div>
                <div className="text-sm font-semibold text-rose-200">
                  Active Manual SOS · {member?.name ?? 'Family Member'}
                </div>
                <div className="text-xs text-rose-300/90 mt-0.5">
                  {inc.locationLabel} · Triggered {formatDayAndTime(inc.triggeredAtIso)}
                </div>
                <p className="text-xs text-rose-200/80 mt-1">{inc.note}</p>
              </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => onResolveIncident(inc.id, 'cancelled')}
                className="min-h-[38px] px-3 py-1.5 rounded-xl border border-rose-400/30 text-xs font-medium text-rose-200 hover:bg-rose-500/10"
              >
                False Alarm
              </button>
              <button
                type="button"
                onClick={() => onResolveIncident(inc.id, 'resolved')}
                className="min-h-[38px] px-3.5 py-1.5 rounded-xl bg-emerald-500 text-black text-xs font-semibold hover:bg-emerald-400"
              >
                Mark Safe
              </button>
            </div>
          </SectionCard>
        );
      })}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Manual SOS Interface */}
        <SectionCard className="p-5 space-y-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-zinc-100">Manual SOS Dispatch</h3>
              <p className="text-xs text-zinc-400 mt-1">
                Sends immediate location coordinates to enabled Home Assistant emergency contacts.
              </p>
            </div>
            <AlertOctagon className="w-5 h-5 text-rose-400 shrink-0" aria-hidden="true" />
          </div>

          <label className="block text-xs text-zinc-400">
            Send SOS on behalf of
            <select
              value={senderId}
              onChange={(e) => setSenderId(e.target.value)}
              className="mt-1.5 w-full rounded-xl bg-black border border-white/15 px-3 py-2.5 text-sm text-zinc-100"
            >
              {members.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </label>

          <label className="block text-xs text-zinc-400">
            Optional note for family
            <input
              type="text"
              placeholder="e.g. Flat tire on Highway 26, need pickup"
              value={sosNote}
              onChange={(e) => setSosNote(e.target.value)}
              className="mt-1.5 w-full rounded-xl bg-black border border-white/15 px-3 py-2 text-sm text-zinc-100 placeholder:text-zinc-600"
            />
          </label>

          {!confirmOpen ? (
            <button
              type="button"
              onClick={() => setConfirmOpen(true)}
              className="w-full min-h-[48px] rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-sm font-semibold transition-colors flex items-center justify-center gap-2"
            >
              <ShieldAlert className="w-4 h-4" aria-hidden="true" />
              <span>Send Manual SOS Alert</span>
            </button>
          ) : (
            <div className="rounded-xl bg-rose-950/40 border border-rose-500/40 p-3.5 space-y-3">
              <p className="text-xs text-rose-200">
                Confirm dispatching a demonstration SOS notification to{' '}
                {safety.emergencyContacts.filter((c) => c.enabled).length} enabled contacts?
                (Does not contact emergency services 911/112.)
              </p>
              <div className="flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setConfirmOpen(false)}
                  className="min-h-[38px] px-3 py-1.5 rounded-lg border border-white/10 text-xs text-zinc-300"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleDispatchSos}
                  className="min-h-[38px] px-4 py-1.5 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-500"
                >
                  Confirm SOS
                </button>
              </div>
            </div>
          )}
        </SectionCard>

        {/* Experimental Crash Detection (Honestly Labeled Unavailable) */}
        <SectionCard className="p-5 space-y-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-zinc-100">
                Experimental Crash Detection
              </h3>
              <p className="text-xs text-amber-400 mt-1 font-medium">
                Unavailable in this integration
              </p>
            </div>
            <ShieldOff className="w-5 h-5 text-amber-400 shrink-0" aria-hidden="true" />
          </div>

          <div className="rounded-xl bg-black/70 border border-amber-500/25 p-3.5 text-xs text-zinc-300 space-y-2 leading-relaxed">
            <p>
              Automatic vehicle crash detection is <strong>not supported</strong> in the
              Home Assistant sidebar panel or standard OwnTracks / Companion GPS payloads.
            </p>
            <p className="text-zinc-400">
              High-frequency IMU accelerometer fusion and OS-level impact detection cannot
              run reliably inside a browser WebView. xLab Family Locator does not simulate
              automatic crash detection to avoid false confidence.
            </p>
          </div>

          <div className="flex items-center justify-between gap-4 opacity-55">
            <div>
              <div className="text-sm font-medium text-zinc-200">
                Automatic Crash Check
              </div>
              <div className="text-xs text-zinc-400">
                Requires native mobile hardware telemetry (not installed)
              </div>
            </div>
            <button
              type="button"
              disabled
              aria-disabled="true"
              className="px-3 py-1.5 rounded-lg bg-zinc-900 border border-white/10 text-xs text-zinc-500 cursor-not-allowed whitespace-nowrap"
            >
              Unsupported
            </button>
          </div>
        </SectionCard>
      </div>

      {/* Emergency Contacts */}
      <SectionCard className="p-5 space-y-3">
        <div>
          <h3 className="text-sm font-semibold text-zinc-100">Emergency Contacts</h3>
          <p className="text-xs text-zinc-400 mt-0.5">
            Select which Home Assistant <span className="font-mono">notify.*</span> targets receive manual SOS dispatches.
          </p>
        </div>

        <div className="divide-y divide-white/[0.06]">
          {safety.emergencyContacts.map((contact) => (
            <div
              key={contact.id}
              className="py-3 flex items-center justify-between gap-3"
            >
              <div className="min-w-0">
                <div className="text-sm font-medium text-zinc-100">
                  {contact.name} ·{' '}
                  <span className="text-zinc-400 font-normal">{contact.relation}</span>
                </div>
                <div className="text-xs text-zinc-400 mt-0.5 flex flex-wrap items-center gap-2 font-mono">
                  <span className="inline-flex items-center gap-1">
                    <Phone className="w-3 h-3" aria-hidden="true" />
                    {contact.phone}
                  </span>
                  <span aria-hidden="true">·</span>
                  <span className="text-zinc-500">{contact.notifyService}</span>
                </div>
              </div>

              <button
                type="button"
                onClick={() => toggleContact(contact.id)}
                aria-pressed={contact.enabled}
                className={`min-h-[38px] px-3.5 py-1.5 rounded-xl border text-xs font-semibold transition-colors whitespace-nowrap ${
                  contact.enabled
                    ? 'bg-emerald-500/15 border-emerald-400/50 text-emerald-300'
                    : 'bg-black border-white/10 text-zinc-400 hover:text-zinc-200'
                }`}
              >
                {contact.enabled ? 'Enabled' : 'Disabled'}
              </button>
            </div>
          ))}
        </div>
      </SectionCard>

      {/* Emergency Alert History */}
      <SectionCard className="p-5 space-y-3">
        <h3 className="text-sm font-semibold text-zinc-100">Emergency Alert History</h3>
        {safety.incidents.length === 0 ? (
          <p className="text-xs text-zinc-400">No SOS alerts recorded.</p>
        ) : (
          <div className="divide-y divide-white/[0.06]">
            {safety.incidents.map((inc) => {
              const member = members.find((m) => m.id === inc.memberId);
              return (
                <div
                  key={inc.id}
                  className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                >
                  <div>
                    <div className="flex items-center gap-2 text-sm font-medium text-zinc-100">
                      <CheckCircle2
                        className={`w-4 h-4 shrink-0 ${
                          inc.status === 'active'
                            ? 'text-rose-400'
                            : inc.status === 'resolved'
                              ? 'text-emerald-400'
                              : 'text-zinc-500'
                        }`}
                        aria-hidden="true"
                      />
                      <span>
                        {inc.type === 'test_drill' ? 'Verification Drill' : 'Manual SOS'} ·{' '}
                        {member?.name ?? 'Unknown'}
                      </span>
                    </div>
                    <div className="text-xs text-zinc-400 mt-0.5">
                      {inc.locationLabel} · {formatDayAndTime(inc.triggeredAtIso)}
                    </div>
                    <div className="text-xs text-zinc-500 mt-0.5">{inc.note}</div>
                  </div>
                  <span
                    className={`text-xs font-medium capitalize shrink-0 ${
                      inc.status === 'active'
                        ? 'text-rose-400'
                        : inc.status === 'resolved'
                          ? 'text-emerald-400'
                          : 'text-zinc-400'
                    }`}
                  >
                    {inc.status}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </SectionCard>
    </div>
  );
};
