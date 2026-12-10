import React, { useEffect, useState } from 'react';
import {
  Bell,
  Map as MapIcon,
  MapPin,
  Navigation,
  Route,
  Settings,
  ShieldAlert,
} from 'lucide-react';
import type {
  FamilyLocatorSnapshot,
  ScreenId,
} from '@/src/types/familyLocator';
import { defaultLocatorAdapter } from '@/src/adapters/mockAdapter';
import { OverviewScreen } from '@/src/screens/OverviewScreen';
import { LiveDrivingScreen } from '@/src/screens/LiveDrivingScreen';
import { TripHistoryScreen } from '@/src/screens/TripHistoryScreen';
import { SmartAlertsScreen } from '@/src/screens/SmartAlertsScreen';
import { SavedPlacesScreen } from '@/src/screens/SavedPlacesScreen';
import { SafetyScreen } from '@/src/screens/SafetyScreen';
import { SettingsScreen } from '@/src/screens/SettingsScreen';

const DESKTOP_TABS: Array<{ id: ScreenId; label: string }> = [
  { id: 'overview', label: 'Overview' },
  { id: 'live_driving', label: 'Live Drive' },
  { id: 'trips', label: 'Trips' },
  { id: 'alerts', label: 'Alerts' },
  { id: 'places', label: 'Places' },
  { id: 'safety', label: 'Safety' },
  { id: 'settings', label: 'Settings' },
];

const MOBILE_NAV: Array<{
  id: ScreenId;
  label: string;
  Icon: React.FC<{ className?: string }>;
}> = [
  { id: 'overview', label: 'Map', Icon: MapIcon },
  { id: 'trips', label: 'Trips', Icon: Route },
  { id: 'alerts', label: 'Alerts', Icon: Bell },
  { id: 'places', label: 'Places', Icon: MapPin },
  { id: 'settings', label: 'Settings', Icon: Settings },
];

function XLabBrandMark() {
  return (
    <svg
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <rect
        x="1.5"
        y="1.5"
        width="21"
        height="21"
        rx="6"
        fill="#0B0E12"
        stroke="url(#xlabGrad)"
        strokeWidth="1.5"
      />
      <circle cx="12" cy="11" r="3.2" stroke="#22D3EE" strokeWidth="1.8" />
      <path
        d="M12 14.2V18.5M7.5 11H5M19 11H16.5"
        stroke="#10B981"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      <defs>
        <linearGradient id="xlabGrad" x1="2" y1="2" x2="22" y2="22" gradientUnits="userSpaceOnUse">
          <stop stopColor="#22D3EE" />
          <stop offset="1" stopColor="#10B981" />
        </linearGradient>
      </defs>
    </svg>
  );
}

export default function App() {
  const [snapshot, setSnapshot] = useState<FamilyLocatorSnapshot | null>(null);
  const [screen, setScreen] = useState<ScreenId>('overview');
  const [selectedMemberId, setSelectedMemberId] = useState<string | null>('member_jordan');
  const [tripMemberFilter, setTripMemberFilter] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    defaultLocatorAdapter.getSnapshot().then((initial) => {
      if (mounted) {
        setSnapshot(initial);
      }
    });
    const unsubscribe = defaultLocatorAdapter.subscribe((next) => {
      if (mounted) {
        setSnapshot(next);
      }
    });
    return () => {
      mounted = false;
      unsubscribe();
    };
  }, []);

  if (!snapshot) {
    return (
      <div className="h-dvh w-full bg-black text-zinc-400 flex items-center justify-center text-sm">
        Loading xLab Family Locator…
      </div>
    );
  }

  const activeSosCount = snapshot.safety.incidents.filter(
    (i) => i.status === 'active'
  ).length;

  const someoneDriving = snapshot.members.some(
    (m) => m.sharingEnabled && m.movementState === 'driving'
  );

  const openLiveDriving = (memberId: string) => {
    setSelectedMemberId(memberId);
    setScreen('live_driving');
  };

  const openMemberTrips = (memberId: string) => {
    setTripMemberFilter(memberId);
    setScreen('trips');
  };

  return (
    <div className="h-dvh w-full bg-black text-zinc-100 flex flex-col overflow-hidden">
      {/* Compact Home Assistant Panel Header (Does NOT duplicate HA main sidebar) */}
      <header className="h-12 md:h-14 shrink-0 px-3 md:px-5 bg-black border-b border-white/[0.08] flex items-center justify-between gap-4">
        <div className="flex items-center gap-2.5 min-w-0">
          <XLabBrandMark />
          <div className="flex items-baseline gap-2.5 min-w-0">
            <h1 className="font-display text-sm md:text-base font-bold tracking-tight text-zinc-100 whitespace-nowrap shrink-0">
              xLab Family Locator
            </h1>
            {snapshot.origin === 'demo' ? (
              <span className="hidden sm:inline text-xs text-amber-400/90 whitespace-nowrap shrink-0">
                Demo Data
              </span>
            ) : null}
          </div>
        </div>

        {/* Desktop Panel Navigation */}
        <nav
          aria-label="Panel sections"
          className="hidden md:flex items-center gap-1 lg:gap-2 overflow-x-auto"
        >
          {DESKTOP_TABS.map((tab) => {
            const active = screen === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  if (tab.id === 'trips') setTripMemberFilter(null);
                  setScreen(tab.id);
                }}
                aria-current={active ? 'page' : undefined}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                  active
                    ? 'bg-white/[0.09] text-cyan-300'
                    : 'text-zinc-400 hover:text-zinc-100 hover:bg-white/[0.04]'
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>

        {/* Right Primary Action: Live Drive quick button (if active) + SOS/Safety trigger */}
        <div className="flex items-center gap-2 shrink-0">
          {someoneDriving && screen === 'overview' ? (
            <button
              type="button"
              onClick={() => {
                const driver = snapshot.members.find(
                  (m) => m.sharingEnabled && m.movementState === 'driving'
                );
                if (driver) openLiveDriving(driver.id);
              }}
              className="md:hidden inline-flex items-center gap-1.5 min-h-[36px] px-2.5 py-1 rounded-lg bg-cyan-500/15 border border-cyan-400/40 text-xs font-medium text-cyan-300 whitespace-nowrap shrink-0"
            >
              <Navigation className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Live</span>
            </button>
          ) : null}

          <button
            type="button"
            onClick={() => setScreen('safety')}
            className={`inline-flex items-center gap-1.5 min-h-[36px] px-3 py-1.5 rounded-xl border text-xs font-semibold transition-colors whitespace-nowrap shrink-0 ${
              activeSosCount > 0
                ? 'bg-rose-600 border-rose-400 text-white'
                : screen === 'safety'
                  ? 'bg-rose-500/20 border-rose-400/50 text-rose-200'
                  : 'bg-[#0b0e12] border-white/10 text-zinc-200 hover:border-rose-400/40 hover:text-rose-300'
            }`}
          >
            <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{activeSosCount > 0 ? `SOS (${activeSosCount})` : 'SOS'}</span>
          </button>
        </div>
      </header>

      {/* Active Screen Viewport */}
      <main className="flex-1 min-h-0 overflow-hidden bg-black">
        {screen === 'overview' ? (
          <OverviewScreen
            members={snapshot.members}
            places={snapshot.places}
            trips={snapshot.trips}
            settings={snapshot.settings}
            selectedMemberId={selectedMemberId}
            onSelectMember={(id) => setSelectedMemberId(id || null)}
            onOpenLiveDriving={openLiveDriving}
            onOpenMemberTrips={openMemberTrips}
          />
        ) : null}

        {screen === 'live_driving' ? (
          <LiveDrivingScreen
            members={snapshot.members}
            places={snapshot.places}
            trips={snapshot.trips}
            settings={snapshot.settings}
            selectedMemberId={selectedMemberId}
            onSelectMember={(id) => setSelectedMemberId(id)}
            onBackToOverview={() => setScreen('overview')}
          />
        ) : null}

        {screen === 'trips' ? (
          <TripHistoryScreen
            members={snapshot.members}
            places={snapshot.places}
            trips={snapshot.trips}
            settings={snapshot.settings}
            initialMemberFilter={tripMemberFilter}
          />
        ) : null}

        {screen === 'alerts' ? (
          <SmartAlertsScreen
            alerts={snapshot.alerts}
            members={snapshot.members}
            places={snapshot.places}
            onCreateAlert={async (alert) => {
              await defaultLocatorAdapter.createAlert(alert);
            }}
            onUpdateAlert={async (alert) => {
              await defaultLocatorAdapter.updateAlert(alert);
            }}
            onTogglePaused={async (id) => {
              await defaultLocatorAdapter.toggleAlertPaused(id);
            }}
            onDeleteAlert={async (id) => {
              await defaultLocatorAdapter.deleteAlert(id);
            }}
          />
        ) : null}

        {screen === 'places' ? (
          <SavedPlacesScreen
            places={snapshot.places}
            members={snapshot.members}
            settings={snapshot.settings}
            onSavePlace={(place) => defaultLocatorAdapter.savePlace(place)}
            onDeletePlace={(id) => defaultLocatorAdapter.deletePlace(id)}
          />
        ) : null}

        {screen === 'safety' ? (
          <SafetyScreen
            safety={snapshot.safety}
            members={snapshot.members}
            onTriggerSos={async (memberId, note) => {
              await defaultLocatorAdapter.triggerManualSos(memberId, note);
            }}
            onResolveIncident={async (id, status) => {
              await defaultLocatorAdapter.resolveIncident(id, status);
            }}
            onUpdateSafety={async (patch) => {
              await defaultLocatorAdapter.updateSafetyConfig(patch);
            }}
          />
        ) : null}

        {screen === 'settings' ? (
          <SettingsScreen
            origin={snapshot.origin}
            members={snapshot.members}
            settings={snapshot.settings}
            onUpdateSettings={(patch) => defaultLocatorAdapter.updateSettings(patch)}
            onUpdateMemberSharing={(id, sharing) =>
              defaultLocatorAdapter.updateMemberSharing(id, sharing)
            }
            onUpdateMemberMapping={(id, mapping) =>
              defaultLocatorAdapter.updateMemberEntityMapping(id, mapping)
            }
            onAddMember={async (input) => {
              await defaultLocatorAdapter.addFamilyMember(input);
            }}
            onRemoveMember={(id) => defaultLocatorAdapter.removeFamilyMember(id)}
            onPurgeMemberHistory={(id) => defaultLocatorAdapter.purgeMemberHistory(id)}
            onResetDemoData={() => defaultLocatorAdapter.resetDemoData()}
          />
        ) : null}
      </main>

      {/* Mobile Compact Bottom Navigation (Map, Trips, Alerts, Places, Settings) */}
      <nav
        aria-label="Mobile navigation"
        className="md:hidden h-14 shrink-0 bg-[#07090c]/95 backdrop-blur-md border-t border-white/[0.08] grid grid-cols-5 items-center"
      >
        {MOBILE_NAV.map(({ id, label, Icon }) => {
          const isActive =
            screen === id || (id === 'overview' && screen === 'live_driving');
          return (
            <button
              key={id}
              type="button"
              onClick={() => {
                if (id === 'trips') setTripMemberFilter(null);
                setScreen(id);
              }}
              aria-current={isActive ? 'page' : undefined}
              className={`h-full flex flex-col items-center justify-center gap-0.5 text-[11px] font-medium transition-colors ${
                isActive ? 'text-cyan-400' : 'text-zinc-400 hover:text-zinc-200'
              }`}
            >
              <Icon className="w-[19px] h-[19px]" aria-hidden="true" />
              <span className="leading-none">{label}</span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}
