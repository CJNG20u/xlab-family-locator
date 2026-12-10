import React, { useState } from 'react';
import {
  Check,
  Database,
  Lock,
  Plus,
  RotateCcw,
  Server,
  ShieldCheck,
  Smartphone,
  Trash2,
  UserMinus,
} from 'lucide-react';
import type {
  DataOrigin,
  FamilyMember,
  LocatorSettings,
} from '@/src/types/familyLocator';
import {
  EncryptedNotice,
  MemberAvatar,
  SectionCard,
  ToggleSwitch,
} from '@/src/components/ui/Primitives';
import { formatRelativeTime } from '@/src/utils/formatters';

interface SettingsScreenProps {
  origin: DataOrigin;
  members: FamilyMember[];
  settings: LocatorSettings;
  onUpdateSettings: (patch: Partial<LocatorSettings>) => Promise<void>;
  onUpdateMemberSharing: (memberId: string, sharing: boolean) => Promise<void>;
  onUpdateMemberMapping: (
    memberId: string,
    mapping: { deviceTrackerEntityId: string; batteryEntityId: string; deviceModel: string }
  ) => Promise<void>;
  onAddMember: (input: {
    name: string;
    role: FamilyMember['role'];
    platform: FamilyMember['platform'];
    deviceModel: string;
    deviceTrackerEntityId: string;
    batteryEntityId: string;
  }) => Promise<void>;
  onRemoveMember: (memberId: string) => Promise<void>;
  onPurgeMemberHistory: (memberId: string) => Promise<void>;
  onResetDemoData: () => Promise<void>;
}

export const SettingsScreen: React.FC<SettingsScreenProps> = ({
  origin,
  members,
  settings,
  onUpdateSettings,
  onUpdateMemberSharing,
  onUpdateMemberMapping,
  onAddMember,
  onRemoveMember,
  onPurgeMemberHistory,
  onResetDemoData,
}) => {
  const [addOpen, setAddOpen] = useState(false);
  const [newName, setNewName] = useState('');
  const [newRole, setNewRole] = useState<FamilyMember['role']>('member');
  const [newPlatform, setNewPlatform] = useState<FamilyMember['platform']>('android');
  const [newModel, setNewModel] = useState('Pixel 8a');
  const [newTracker, setNewTracker] = useState('device_tracker.new_phone');
  const [newBattery, setNewBattery] = useState('sensor.new_phone_battery_level');

  const [editingMemberId, setEditingMemberId] = useState<string | null>(null);
  const [mapTracker, setMapTracker] = useState('');
  const [mapBattery, setMapBattery] = useState('');
  const [mapModel, setMapModel] = useState('');

  const [purgedMemberId, setPurgedMemberId] = useState<string | null>(null);

  const handleAddSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    await onAddMember({
      name: newName.trim(),
      role: newRole,
      platform: newPlatform,
      deviceModel: newModel.trim() || 'Mobile Device',
      deviceTrackerEntityId: newTracker.trim() || 'device_tracker.mobile',
      batteryEntityId: newBattery.trim() || 'sensor.mobile_battery_level',
    });
    setNewName('');
    setAddOpen(false);
  };

  const openMappingEditor = (member: FamilyMember) => {
    setEditingMemberId(member.id);
    setMapTracker(member.deviceTrackerEntityId);
    setMapBattery(member.batteryEntityId);
    setMapModel(member.deviceModel);
  };

  const saveMapping = async (memberId: string) => {
    await onUpdateMemberMapping(memberId, {
      deviceTrackerEntityId: mapTracker,
      batteryEntityId: mapBattery,
      deviceModel: mapModel,
    });
    setEditingMemberId(null);
  };

  const handlePurge = async (memberId: string) => {
    await onPurgeMemberHistory(memberId);
    setPurgedMemberId(memberId);
    window.setTimeout(() => setPurgedMemberId(null), 2500);
  };

  return (
    <div className="h-full overflow-y-auto p-4 lg:p-6 max-w-5xl mx-auto space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-zinc-100">Settings & Privacy</h2>
          <p className="text-xs text-zinc-400 mt-0.5">
            Self-hosted Home Assistant entity mapping, retention controls, and unit preferences.
          </p>
        </div>

        {origin === 'demo' ? (
          <button
            type="button"
            onClick={onResetDemoData}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3 py-1.5 rounded-xl bg-white/[0.05] border border-white/10 text-xs font-medium text-zinc-200 hover:bg-white/10 whitespace-nowrap"
          >
            <RotateCcw className="w-3.5 h-3.5 text-cyan-400" aria-hidden="true" />
            <span>Reset Demo Data</span>
          </button>
        ) : null}
      </div>

      {/* Connection Status & Privacy Architecture */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <SectionCard className="p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-semibold text-zinc-100">
              <Server className="w-4 h-4 text-cyan-400" aria-hidden="true" />
              <span>Home Assistant Connection</span>
            </div>
            <span className="text-xs font-medium text-amber-400">
              {origin === 'demo' ? 'Demonstration Adapter' : 'WebSocket Connected'}
            </span>
          </div>
          <p className="text-xs text-zinc-400 leading-relaxed">
            {origin === 'demo'
              ? 'This preview runs against MockFamilyLocatorAdapter with simulated coordinates. In production, the HACS custom panel binds directly to Home Assistant WebSocket API (hass.callWS).'
              : 'Connected directly to your Home Assistant WebSocket session with automatic theme inheritance.'}
          </p>
          <div className="pt-2 border-t border-white/[0.06]">
            <ToggleSwitch
              label="Respect Home Assistant theme tokens"
              description="Inherit --primary-background-color and --primary-text-color when mounted inside HA."
              checked={settings.respectHaTheme}
              onChange={(v) => onUpdateSettings({ respectHaTheme: v })}
            />
          </div>
        </SectionCard>

        <SectionCard className="p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-zinc-100">
            <ShieldCheck className="w-4 h-4 text-emerald-400" aria-hidden="true" />
            <span>Zero-Cloud Privacy Architecture</span>
          </div>
          <ul className="text-xs text-zinc-400 space-y-1.5 leading-relaxed">
            <li className="flex items-start gap-2">
              <Lock className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" aria-hidden="true" />
              <span>Locations are stored exclusively in your Home Assistant recorder & SQLite/PostgreSQL instance.</span>
            </li>
            <li className="flex items-start gap-2">
              <Lock className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" aria-hidden="true" />
              <span>No external accounts, no third-party telemetry, and no cloud location brokers.</span>
            </li>
            <li className="flex items-start gap-2">
              <Lock className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" aria-hidden="true" />
              <span>Works inside official Home Assistant Companion apps on Android & iOS.</span>
            </li>
          </ul>
        </SectionCard>
      </div>

      {/* Participating Family Members, Entity Mapping & Sharing Controls */}
      <SectionCard className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold text-zinc-100">
              Family Members & Device Mapping
            </h3>
            <p className="text-xs text-zinc-400 mt-0.5">
              Control live sharing, map Home Assistant entities, or purge personal route history.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setAddOpen((v) => !v)}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3.5 py-1.5 rounded-xl bg-cyan-500 text-black text-xs font-semibold hover:bg-cyan-400 whitespace-nowrap"
          >
            <Plus className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Add Member</span>
          </button>
        </div>

        {addOpen ? (
          <form
            onSubmit={handleAddSubmit}
            className="rounded-xl bg-black border border-cyan-400/35 p-4 grid grid-cols-1 sm:grid-cols-2 gap-3"
          >
            <label className="block text-xs text-zinc-400">
              Full name
              <input
                type="text"
                required
                placeholder="e.g. Elena Vance"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                className="mt-1 w-full rounded-lg bg-[#0b0e12] border border-white/15 px-3 py-2 text-sm text-zinc-100"
              />
            </label>
            <label className="block text-xs text-zinc-400">
              Device model
              <input
                type="text"
                value={newModel}
                onChange={(e) => setNewModel(e.target.value)}
                className="mt-1 w-full rounded-lg bg-[#0b0e12] border border-white/15 px-3 py-2 text-sm text-zinc-100"
              />
            </label>
            <label className="block text-xs text-zinc-400">
              Platform
              <select
                value={newPlatform}
                onChange={(e) => setNewPlatform(e.target.value as FamilyMember['platform'])}
                className="mt-1 w-full rounded-lg bg-[#0b0e12] border border-white/15 px-3 py-2 text-sm text-zinc-100"
              >
                <option value="android">Android (Companion / OwnTracks)</option>
                <option value="ios">iOS (Companion / OwnTracks)</option>
              </select>
            </label>
            <label className="block text-xs text-zinc-400">
              Role
              <select
                value={newRole}
                onChange={(e) => setNewRole(e.target.value as FamilyMember['role'])}
                className="mt-1 w-full rounded-lg bg-[#0b0e12] border border-white/15 px-3 py-2 text-sm text-zinc-100"
              >
                <option value="member">Member</option>
                <option value="admin">Admin</option>
                <option value="dependent">Dependent</option>
              </select>
            </label>
            <label className="block text-xs text-zinc-400">
              Tracker entity ID
              <input
                type="text"
                value={newTracker}
                onChange={(e) => setNewTracker(e.target.value)}
                className="mt-1 w-full rounded-lg bg-[#0b0e12] border border-white/15 px-3 py-2 text-xs font-mono text-zinc-100"
              />
            </label>
            <label className="block text-xs text-zinc-400">
              Battery sensor entity ID
              <input
                type="text"
                value={newBattery}
                onChange={(e) => setNewBattery(e.target.value)}
                className="mt-1 w-full rounded-lg bg-[#0b0e12] border border-white/15 px-3 py-2 text-xs font-mono text-zinc-100"
              />
            </label>
            <div className="sm:col-span-2 flex items-center justify-end gap-2 pt-1">
              <button
                type="button"
                onClick={() => setAddOpen(false)}
                className="min-h-[38px] px-3 py-1.5 rounded-lg border border-white/10 text-xs text-zinc-300"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="min-h-[38px] px-4 py-1.5 rounded-lg bg-cyan-500 text-black text-xs font-semibold"
              >
                Add to Family
              </button>
            </div>
          </form>
        ) : null}

        <div className="divide-y divide-white/[0.06]">
          {members.map((member) => {
            const isEditing = editingMemberId === member.id;
            return (
              <div key={member.id} className="py-3.5 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <MemberAvatar member={member} size="md" />
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-semibold text-zinc-100 truncate">
                          {member.name}
                        </span>
                        <EncryptedNotice encrypted={member.encrypted} />
                      </div>
                      <div className="text-xs text-zinc-400 mt-0.5 flex flex-wrap items-center gap-1.5">
                        <Smartphone className="w-3 h-3 shrink-0" aria-hidden="true" />
                        <span>{member.deviceModel}</span>
                        <span aria-hidden="true">·</span>
                        <span className="font-mono text-[11px] text-zinc-500">
                          {member.deviceTrackerEntityId}
                        </span>
                        <span aria-hidden="true">·</span>
                        <span>Last sync {formatRelativeTime(member.lastUpdatedIso)}</span>
                      </div>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        onUpdateMemberSharing(member.id, !member.sharingEnabled)
                      }
                      className={`min-h-[36px] px-3 py-1.5 rounded-lg border text-xs font-medium transition-colors whitespace-nowrap ${
                        member.sharingEnabled
                          ? 'bg-emerald-500/15 border-emerald-400/40 text-emerald-300'
                          : 'bg-zinc-900 border-white/10 text-zinc-400'
                      }`}
                    >
                      {member.sharingEnabled ? 'Sharing On' : 'Sharing Paused'}
                    </button>

                    <button
                      type="button"
                      onClick={() =>
                        isEditing ? setEditingMemberId(null) : openMappingEditor(member)
                      }
                      className="min-h-[36px] px-3 py-1.5 rounded-lg bg-white/[0.04] border border-white/10 text-xs font-medium text-zinc-200 hover:bg-white/[0.08] whitespace-nowrap"
                    >
                      {isEditing ? 'Close' : 'Map Sensors'}
                    </button>

                    <button
                      type="button"
                      onClick={() => handlePurge(member.id)}
                      className="inline-flex items-center gap-1 min-h-[36px] px-2.5 py-1.5 rounded-lg bg-white/[0.04] border border-white/10 text-xs text-zinc-300 hover:text-amber-300 whitespace-nowrap"
                    >
                      {purgedMemberId === member.id ? (
                        <>
                          <Check className="w-3.5 h-3.5 text-emerald-400" />
                          <span className="text-emerald-400">History Cleared</span>
                        </>
                      ) : (
                        <>
                          <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                          <span>Clear History</span>
                        </>
                      )}
                    </button>

                    {members.length > 1 ? (
                      <button
                        type="button"
                        aria-label={`Remove ${member.name}`}
                        onClick={() => onRemoveMember(member.id)}
                        className="min-h-[36px] min-w-[36px] flex items-center justify-center rounded-lg bg-rose-500/10 border border-rose-500/20 text-rose-300 hover:bg-rose-500/20"
                      >
                        <UserMinus className="w-3.5 h-3.5" />
                      </button>
                    ) : null}
                  </div>
                </div>

                {isEditing ? (
                  <div className="rounded-xl bg-black border border-white/10 p-3 grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                    <label className="block text-[11px] text-zinc-400">
                      Device model
                      <input
                        type="text"
                        value={mapModel}
                        onChange={(e) => setMapModel(e.target.value)}
                        className="mt-1 w-full rounded-lg bg-[#0b0e12] border border-white/15 px-2.5 py-1.5 text-xs text-zinc-100"
                      />
                    </label>
                    <label className="block text-[11px] text-zinc-400">
                      Tracker entity
                      <input
                        type="text"
                        value={mapTracker}
                        onChange={(e) => setMapTracker(e.target.value)}
                        className="mt-1 w-full rounded-lg bg-[#0b0e12] border border-white/15 px-2.5 py-1.5 text-xs font-mono text-zinc-100"
                      />
                    </label>
                    <label className="block text-[11px] text-zinc-400">
                      Battery entity
                      <input
                        type="text"
                        value={mapBattery}
                        onChange={(e) => setMapBattery(e.target.value)}
                        className="mt-1 w-full rounded-lg bg-[#0b0e12] border border-white/15 px-2.5 py-1.5 text-xs font-mono text-zinc-100"
                      />
                    </label>
                    <div className="sm:col-span-3 flex justify-end">
                      <button
                        type="button"
                        onClick={() => saveMapping(member.id)}
                        className="min-h-[36px] px-4 py-1.5 rounded-lg bg-cyan-500 text-black text-xs font-semibold"
                      >
                        Save Entity Mapping
                      </button>
                    </div>
                  </div>
                ) : null}
              </div>
            );
          })}
        </div>
      </SectionCard>

      {/* Units, Map, History Retention & Notifications */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <SectionCard className="p-5 space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-zinc-100">
            <Database className="w-4 h-4 text-cyan-400" aria-hidden="true" />
            <span>Units, Map & Retention</span>
          </div>

          <div className="flex items-center justify-between gap-3">
            <div>
              <div className="text-sm font-medium text-zinc-100">Distance & Speed Units</div>
              <div className="text-xs text-zinc-400">Applies across maps, drives, and trips</div>
            </div>
            <div className="flex items-center gap-1 p-1 rounded-xl bg-black border border-white/10">
              {(['imperial', 'metric'] as const).map((unit) => (
                <button
                  key={unit}
                  type="button"
                  onClick={() => onUpdateSettings({ unitSystem: unit })}
                  className={`min-h-[34px] px-3 rounded-lg text-xs font-medium transition-colors whitespace-nowrap ${
                    settings.unitSystem === unit
                      ? 'bg-cyan-500 text-black font-semibold'
                      : 'text-zinc-400 hover:text-zinc-200'
                  }`}
                >
                  {unit === 'imperial' ? 'Miles / mph' : 'Kilometers'}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center justify-between gap-3 pt-2 border-t border-white/[0.06]">
            <div>
              <div className="text-sm font-medium text-zinc-100">Map Basemap Source</div>
              <div className="text-xs text-zinc-400">Local offline vector or online dark raster</div>
            </div>
            <select
              value={settings.mapStyle}
              onChange={(e) =>
                onUpdateSettings({
                  mapStyle: e.target.value as LocatorSettings['mapStyle'],
                })
              }
              className="rounded-xl bg-black border border-white/15 px-3 py-2 text-xs text-zinc-100"
            >
              <option value="amoled_vector">AMOLED Vector (Offline)</option>
              <option value="carto_dark">CARTO Dark Matter</option>
            </select>
          </div>

          <div className="flex items-center justify-between gap-3 pt-2 border-t border-white/[0.06]">
            <div>
              <div className="text-sm font-medium text-zinc-100">History Retention</div>
              <div className="text-xs text-zinc-400">Auto-purge local trip points older than</div>
            </div>
            <select
              value={settings.historyRetentionDays}
              onChange={(e) =>
                onUpdateSettings({
                  historyRetentionDays: Number(e.target.value) as 7 | 30 | 90 | 365,
                })
              }
              className="rounded-xl bg-black border border-white/15 px-3 py-2 text-xs text-zinc-100 font-mono"
            >
              <option value={7}>7 days</option>
              <option value={30}>30 days</option>
              <option value={90}>90 days</option>
              <option value={365}>365 days</option>
            </select>
          </div>

          <div className="pt-2 border-t border-white/[0.06]">
            <ToggleSwitch
              label="Show saved place geofences on map"
              checked={settings.showPlaceGeofences}
              onChange={(v) => onUpdateSettings({ showPlaceGeofences: v })}
            />
          </div>
        </SectionCard>

        <SectionCard className="p-5 space-y-3">
          <h3 className="text-sm font-semibold text-zinc-100">Notification Preferences</h3>

          <ToggleSwitch
            label="Enable Home Assistant push alerts"
            description="Deliver arrival, departure, and battery triggers to selected phones."
            checked={settings.notifications.pushEnabled}
            onChange={(v) =>
              onUpdateSettings({
                notifications: { ...settings.notifications, pushEnabled: v },
              })
            }
          />

          <div className="pt-2 border-t border-white/[0.06]">
            <ToggleSwitch
              label="Critical SOS bypasses quiet hours"
              description="Manual SOS dispatches remain loud even during quiet windows."
              checked={settings.notifications.criticalSosBypassMute}
              onChange={(v) =>
                onUpdateSettings({
                  notifications: { ...settings.notifications, criticalSosBypassMute: v },
                })
              }
            />
          </div>

          <div className="pt-2 border-t border-white/[0.06]">
            <ToggleSwitch
              label="Quiet hours"
              description="Suppress routine arrival alerts overnight."
              checked={settings.notifications.quietHoursEnabled}
              onChange={(v) =>
                onUpdateSettings({
                  notifications: { ...settings.notifications, quietHoursEnabled: v },
                })
              }
            />

            {settings.notifications.quietHoursEnabled ? (
              <div className="grid grid-cols-2 gap-2.5 mt-2">
                <label className="block text-[11px] text-zinc-400">
                  Start
                  <input
                    type="time"
                    value={settings.notifications.quietHoursStart}
                    onChange={(e) =>
                      onUpdateSettings({
                        notifications: {
                          ...settings.notifications,
                          quietHoursStart: e.target.value,
                        },
                      })
                    }
                    className="mt-1 w-full rounded-lg bg-black border border-white/15 px-2.5 py-1.5 text-xs font-mono text-zinc-100"
                  />
                </label>
                <label className="block text-[11px] text-zinc-400">
                  End
                  <input
                    type="time"
                    value={settings.notifications.quietHoursEnd}
                    onChange={(e) =>
                      onUpdateSettings({
                        notifications: {
                          ...settings.notifications,
                          quietHoursEnd: e.target.value,
                        },
                      })
                    }
                    className="mt-1 w-full rounded-lg bg-black border border-white/15 px-2.5 py-1.5 text-xs font-mono text-zinc-100"
                  />
                </label>
              </div>
            ) : null}
          </div>
        </SectionCard>
      </div>
    </div>
  );
};
