import React, { useState } from 'react';
import {
  BatteryLow,
  Bell,
  Clock,
  Edit3,
  MapPin,
  Pause,
  Play,
  Plus,
  Trash2,
  WifiOff,
  X,
} from 'lucide-react';
import type {
  AlertTriggerType,
  FamilyMember,
  SavedPlace,
  SmartAlert,
  Weekday,
} from '@/src/types/familyLocator';
import { SectionCard } from '@/src/components/ui/Primitives';
import { formatRelativeTime } from '@/src/utils/formatters';

interface SmartAlertsScreenProps {
  alerts: SmartAlert[];
  members: FamilyMember[];
  places: SavedPlace[];
  onCreateAlert: (alert: Omit<SmartAlert, 'id'>) => Promise<void>;
  onUpdateAlert: (alert: SmartAlert) => Promise<void>;
  onTogglePaused: (alertId: string) => Promise<void>;
  onDeleteAlert: (alertId: string) => Promise<void>;
}

const WEEKDAYS: Array<{ key: Weekday; label: string }> = [
  { key: 'mon', label: 'Mon' },
  { key: 'tue', label: 'Tue' },
  { key: 'wed', label: 'Wed' },
  { key: 'thu', label: 'Thu' },
  { key: 'fri', label: 'Fri' },
  { key: 'sat', label: 'Sat' },
  { key: 'sun', label: 'Sun' },
];

const TRIGGER_LABELS: Record<AlertTriggerType, string> = {
  arrival: 'Arrives at place',
  departure: 'Leaves place',
  scheduled_arrival: 'Not at place by time',
  scheduled_departure: 'Has not left place by time',
  low_battery: 'Low battery threshold',
  location_unavailable: 'Location unavailable',
};

function TriggerIcon({ type }: { type: AlertTriggerType }) {
  switch (type) {
    case 'low_battery':
      return <BatteryLow className="w-4 h-4 text-amber-400 shrink-0" aria-hidden="true" />;
    case 'location_unavailable':
      return <WifiOff className="w-4 h-4 text-rose-400 shrink-0" aria-hidden="true" />;
    case 'scheduled_arrival':
    case 'scheduled_departure':
      return <Clock className="w-4 h-4 text-cyan-400 shrink-0" aria-hidden="true" />;
    default:
      return <MapPin className="w-4 h-4 text-emerald-400 shrink-0" aria-hidden="true" />;
  }
}

export const SmartAlertsScreen: React.FC<SmartAlertsScreenProps> = ({
  alerts,
  members,
  places,
  onCreateAlert,
  onUpdateAlert,
  onTogglePaused,
  onDeleteAlert,
}) => {
  const [editorOpen, setEditorOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);

  const [memberId, setMemberId] = useState(members[0]?.id ?? '');
  const [triggerType, setTriggerType] = useState<AlertTriggerType>('arrival');
  const [placeId, setPlaceId] = useState(places[0]?.id ?? '');
  const [scheduledTime, setScheduledTime] = useState('08:15');
  const [batteryThreshold, setBatteryThreshold] = useState(20);
  const [unavailableMinutes, setUnavailableMinutes] = useState(45);
  const [days, setDays] = useState<Weekday[]>(['mon', 'tue', 'wed', 'thu', 'fri']);
  const [recipientIds, setRecipientIds] = useState<string[]>(
    members.slice(0, 2).map((m) => m.id)
  );
  const [customName, setCustomName] = useState('');

  const needsPlace =
    triggerType === 'arrival' ||
    triggerType === 'departure' ||
    triggerType === 'scheduled_arrival' ||
    triggerType === 'scheduled_departure';

  const needsTime =
    triggerType === 'scheduled_arrival' || triggerType === 'scheduled_departure';

  const openCreateModal = () => {
    setEditingId(null);
    setMemberId(members[0]?.id ?? '');
    setTriggerType('arrival');
    setPlaceId(places[0]?.id ?? '');
    setScheduledTime('08:15');
    setBatteryThreshold(20);
    setUnavailableMinutes(45);
    setDays(['mon', 'tue', 'wed', 'thu', 'fri']);
    setRecipientIds(members.slice(0, 1).map((m) => m.id));
    setCustomName('');
    setEditorOpen(true);
  };

  const openEditModal = (alert: SmartAlert) => {
    setEditingId(alert.id);
    setMemberId(alert.memberId);
    setTriggerType(alert.triggerType);
    setPlaceId(alert.placeId ?? places[0]?.id ?? '');
    setScheduledTime(alert.scheduledTime ?? '08:15');
    setBatteryThreshold(alert.batteryThreshold ?? 20);
    setUnavailableMinutes(alert.unavailableMinutes ?? 45);
    setDays(alert.days);
    setRecipientIds(alert.recipientMemberIds);
    setCustomName(alert.name);
    setEditorOpen(true);
  };

  const toggleDay = (day: Weekday) => {
    setDays((prev) =>
      prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day]
    );
  };

  const toggleRecipient = (id: string) => {
    setRecipientIds((prev) =>
      prev.includes(id) ? prev.filter((r) => r !== id) : [...prev, id]
    );
  };

  const buildSummaryName = (): string => {
    if (customName.trim()) return customName.trim();
    const mName = members.find((m) => m.id === memberId)?.name.split(' ')[0] ?? 'Member';
    const pName = places.find((p) => p.id === placeId)?.name ?? 'Place';
    switch (triggerType) {
      case 'arrival':
        return `${mName} arrives at ${pName}`;
      case 'departure':
        return `${mName} leaves ${pName}`;
      case 'scheduled_arrival':
        return `${mName} arrives at ${pName} by ${scheduledTime}`;
      case 'scheduled_departure':
        return `${mName} leaves ${pName} by ${scheduledTime}`;
      case 'low_battery':
        return `${mName} battery below ${batteryThreshold}%`;
      case 'location_unavailable':
        return `${mName} unavailable for ${unavailableMinutes} min`;
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload: Omit<SmartAlert, 'id'> = {
      name: buildSummaryName(),
      memberId,
      triggerType,
      placeId: needsPlace ? placeId : undefined,
      scheduledTime: needsTime ? scheduledTime : undefined,
      batteryThreshold: triggerType === 'low_battery' ? batteryThreshold : undefined,
      unavailableMinutes:
        triggerType === 'location_unavailable' ? unavailableMinutes : undefined,
      days: days.length > 0 ? days : ['mon', 'tue', 'wed', 'thu', 'fri'],
      recipientMemberIds: recipientIds,
      paused: false,
    };

    if (editingId) {
      const existing = alerts.find((a) => a.id === editingId);
      await onUpdateAlert({
        ...payload,
        id: editingId,
        paused: existing?.paused ?? false,
        lastTriggeredIso: existing?.lastTriggeredIso,
      });
    } else {
      await onCreateAlert(payload);
    }
    setEditorOpen(false);
  };

  return (
    <div className="h-full overflow-y-auto p-4 lg:p-6 max-w-5xl mx-auto space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-zinc-100">Smart Alerts</h2>
          <p className="text-xs text-zinc-400 mt-0.5">
            Local Home Assistant automation rules for arrivals, departures, schedules, and device health.
          </p>
        </div>
        <button
          type="button"
          onClick={openCreateModal}
          className="inline-flex items-center gap-2 min-h-[42px] px-4 py-2 rounded-xl bg-cyan-500 text-black text-xs font-semibold hover:bg-cyan-400 transition-colors whitespace-nowrap"
        >
          <Plus className="w-4 h-4" aria-hidden="true" />
          <span>New Alert</span>
        </button>
      </div>

      {/* Alert List */}
      {alerts.length === 0 ? (
        <SectionCard className="p-8 text-center">
          <Bell className="w-6 h-6 text-zinc-500 mx-auto mb-2" aria-hidden="true" />
          <p className="text-sm font-medium text-zinc-200">No smart alerts configured</p>
          <p className="text-xs text-zinc-400 mt-1">
            Create an arrival, departure, schedule, or battery rule to notify selected family members.
          </p>
          <button
            type="button"
            onClick={openCreateModal}
            className="mt-4 inline-flex items-center gap-2 min-h-[40px] px-4 py-2 rounded-xl bg-cyan-500 text-black text-xs font-semibold"
          >
            Create First Alert
          </button>
        </SectionCard>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {alerts.map((alert) => {
            const targetMember = members.find((m) => m.id === alert.memberId);
            const targetPlace = places.find((p) => p.id === alert.placeId);
            const recipients = alert.recipientMemberIds
              .map((id) => members.find((m) => m.id === id)?.name.split(' ')[0])
              .filter(Boolean);

            return (
              <SectionCard
                key={alert.id}
                className={`p-4 flex flex-col justify-between gap-3 ${
                  alert.paused ? 'opacity-65' : ''
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-2.5 min-w-0">
                      <div className="mt-0.5">
                        <TriggerIcon type={alert.triggerType} />
                      </div>
                      <div className="min-w-0">
                        <h3 className="text-sm font-semibold text-zinc-100 leading-snug">
                          {alert.name}
                        </h3>
                        <p className="text-xs text-zinc-400 mt-1">
                          {TRIGGER_LABELS[alert.triggerType]}
                          {targetPlace ? ` · ${targetPlace.name}` : ''}
                          {alert.scheduledTime ? ` · ${alert.scheduledTime}` : ''}
                        </p>
                      </div>
                    </div>

                    <span
                      className={`text-xs font-medium shrink-0 ${
                        alert.paused ? 'text-amber-400' : 'text-emerald-400'
                      }`}
                    >
                      {alert.paused ? 'Paused' : 'Active'}
                    </span>
                  </div>

                  {/* Unboxed Schedule & Recipient Metadata */}
                  <div className="mt-3 text-xs text-zinc-400 space-y-1">
                    <div>
                      Person:{' '}
                      <span className="text-zinc-200">
                        {targetMember?.name ?? 'Unknown'}
                      </span>
                      <span className="mx-1.5" aria-hidden="true">·</span>
                      Days:{' '}
                      <span className="text-zinc-200">
                        {alert.days.length === 7
                          ? 'Every day'
                          : alert.days.map((d) => d.slice(0, 3)).join(', ')}
                      </span>
                    </div>
                    <div>
                      Notify:{' '}
                      <span className="text-zinc-200">
                        {recipients.length > 0 ? recipients.join(', ') : 'No recipients'}
                      </span>
                      {alert.lastTriggeredIso ? (
                        <>
                          <span className="mx-1.5" aria-hidden="true">·</span>
                          <span>Last triggered {formatRelativeTime(alert.lastTriggeredIso)}</span>
                        </>
                      ) : null}
                    </div>
                  </div>
                </div>

                {/* Actions */}
                <div className="pt-3 border-t border-white/[0.06] flex items-center justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => onTogglePaused(alert.id)}
                    className="inline-flex items-center gap-1.5 min-h-[36px] px-3 py-1.5 rounded-lg bg-white/[0.04] border border-white/[0.08] text-xs font-medium text-zinc-200 hover:bg-white/[0.08] transition-colors whitespace-nowrap"
                  >
                    {alert.paused ? (
                      <>
                        <Play className="w-3.5 h-3.5 text-emerald-400" aria-hidden="true" />
                        <span>Resume</span>
                      </>
                    ) : (
                      <>
                        <Pause className="w-3.5 h-3.5 text-amber-400" aria-hidden="true" />
                        <span>Pause</span>
                      </>
                    )}
                  </button>

                  <button
                    type="button"
                    onClick={() => openEditModal(alert)}
                    className="inline-flex items-center gap-1.5 min-h-[36px] px-3 py-1.5 rounded-lg bg-white/[0.04] border border-white/[0.08] text-xs font-medium text-zinc-200 hover:bg-white/[0.08] transition-colors whitespace-nowrap"
                  >
                    <Edit3 className="w-3.5 h-3.5 text-cyan-400" aria-hidden="true" />
                    <span>Edit</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => onDeleteAlert(alert.id)}
                    className="inline-flex items-center gap-1.5 min-h-[36px] px-3 py-1.5 rounded-lg bg-rose-500/10 border border-rose-500/25 text-xs font-medium text-rose-300 hover:bg-rose-500/20 transition-colors whitespace-nowrap"
                  >
                    <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Delete</span>
                  </button>
                </div>
              </SectionCard>
            );
          })}
        </div>
      )}

      {/* Create / Edit Modal */}
      {editorOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={editingId ? 'Edit Smart Alert' : 'Create Smart Alert'}
          className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-end sm:items-center justify-center p-0 sm:p-4"
        >
          <form
            onSubmit={handleSave}
            className="w-full sm:max-w-lg rounded-t-3xl sm:rounded-2xl bg-[#0b0e12] border border-white/15 p-5 max-h-[90vh] overflow-y-auto space-y-4"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-zinc-100">
                {editingId ? 'Edit Alert Rule' : 'New Smart Alert'}
              </h3>
              <button
                type="button"
                onClick={() => setEditorOpen(false)}
                aria-label="Close modal"
                className="min-w-[40px] min-h-[40px] flex items-center justify-center rounded-xl text-zinc-400 hover:text-white hover:bg-white/10"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <label className="block text-xs text-zinc-400">
              Family member
              <select
                value={memberId}
                onChange={(e) => setMemberId(e.target.value)}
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
              Alert condition
              <select
                value={triggerType}
                onChange={(e) => setTriggerType(e.target.value as AlertTriggerType)}
                className="mt-1.5 w-full rounded-xl bg-black border border-white/15 px-3 py-2.5 text-sm text-zinc-100"
              >
                {(Object.keys(TRIGGER_LABELS) as AlertTriggerType[]).map((key) => (
                  <option key={key} value={key}>
                    {TRIGGER_LABELS[key]}
                  </option>
                ))}
              </select>
            </label>

            {needsPlace ? (
              <label className="block text-xs text-zinc-400">
                Saved place
                <select
                  value={placeId}
                  onChange={(e) => setPlaceId(e.target.value)}
                  className="mt-1.5 w-full rounded-xl bg-black border border-white/15 px-3 py-2.5 text-sm text-zinc-100"
                >
                  {places.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}

            {needsTime ? (
              <label className="block text-xs text-zinc-400">
                Check time
                <input
                  type="time"
                  value={scheduledTime}
                  onChange={(e) => setScheduledTime(e.target.value)}
                  className="mt-1.5 w-full rounded-xl bg-black border border-white/15 px-3 py-2.5 text-sm text-zinc-100 font-mono"
                />
              </label>
            ) : null}

            {triggerType === 'low_battery' ? (
              <label className="block text-xs text-zinc-400">
                Battery threshold ({batteryThreshold}%)
                <input
                  type="range"
                  min={5}
                  max={40}
                  step={5}
                  value={batteryThreshold}
                  onChange={(e) => setBatteryThreshold(Number(e.target.value))}
                  className="mt-2 w-full accent-amber-400"
                />
              </label>
            ) : null}

            {triggerType === 'location_unavailable' ? (
              <label className="block text-xs text-zinc-400">
                Offline threshold ({unavailableMinutes} minutes)
                <input
                  type="range"
                  min={15}
                  max={180}
                  step={15}
                  value={unavailableMinutes}
                  onChange={(e) => setUnavailableMinutes(Number(e.target.value))}
                  className="mt-2 w-full accent-rose-400"
                />
              </label>
            ) : null}

            <div>
              <div className="text-xs text-zinc-400 mb-2">Active days</div>
              <div className="grid grid-cols-7 gap-1.5">
                {WEEKDAYS.map((d) => {
                  const selected = days.includes(d.key);
                  return (
                    <button
                      key={d.key}
                      type="button"
                      onClick={() => toggleDay(d.key)}
                      aria-pressed={selected}
                      className={`min-h-[38px] rounded-lg text-xs font-medium border transition-colors ${
                        selected
                          ? 'bg-cyan-500/20 border-cyan-400/60 text-cyan-200'
                          : 'bg-black border-white/10 text-zinc-400 hover:text-zinc-200'
                      }`}
                    >
                      {d.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <div className="text-xs text-zinc-400 mb-2">Notify recipients</div>
              <div className="grid grid-cols-2 gap-2">
                {members.map((m) => {
                  const checked = recipientIds.includes(m.id);
                  return (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => toggleRecipient(m.id)}
                      aria-pressed={checked}
                      className={`min-h-[40px] px-3 py-2 rounded-xl border text-left text-xs font-medium transition-colors ${
                        checked
                          ? 'bg-emerald-500/15 border-emerald-400/50 text-emerald-200'
                          : 'bg-black border-white/10 text-zinc-400 hover:text-zinc-200'
                      }`}
                    >
                      {m.name}
                    </button>
                  );
                })}
              </div>
            </div>

            <label className="block text-xs text-zinc-400">
              Label (optional)
              <input
                type="text"
                placeholder={buildSummaryName()}
                value={customName}
                onChange={(e) => setCustomName(e.target.value)}
                className="mt-1.5 w-full rounded-xl bg-black border border-white/15 px-3 py-2 text-sm text-zinc-100 placeholder:text-zinc-600"
              />
            </label>

            <div className="pt-2 flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={() => setEditorOpen(false)}
                className="min-h-[42px] px-4 py-2 rounded-xl border border-white/10 text-xs font-medium text-zinc-300 hover:bg-white/5"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="min-h-[42px] px-5 py-2 rounded-xl bg-cyan-500 text-black text-xs font-semibold hover:bg-cyan-400"
              >
                {editingId ? 'Save Changes' : 'Save Alert'}
              </button>
            </div>
          </form>
        </div>
      ) : null}
    </div>
  );
};
