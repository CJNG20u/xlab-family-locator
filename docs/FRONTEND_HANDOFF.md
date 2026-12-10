> **Historical specification.** This handoff document describes the AI Studio prototype and the planned Lit conversion. The production implementation now lives in `frontend/src/` and the compiled panel in `custom_components/xlab_family_locator/frontend/`. Prototype paths referenced below are preserved only in Git history under the `ai-studio-prototype` tag.

# xLab Family Locator — Frontend Handoff & Lit Conversion Specification

This document prepares **xLab Family Locator** for integration into a native Home Assistant custom sidebar panel (distributed via HACS) using **Lit Web Components**, **TypeScript**, **MapLibre GL JS**, and Home Assistant's authenticated **WebSocket API**.

---

## 1. Purpose & Prototype Scope

- **Current State**: Interactive visual & functional prototype built in React + TypeScript + Tailwind CSS + MapLibre GL JS inside the AI Studio preview environment.
- **Target Production Stack**: Native Home Assistant custom sidebar panel built with **Lit (`lit` / `LitElement`)**, bundled locally as a single ES module (`xlab-family-locator-panel.js`) inside `custom_components/xlab_family_locator/frontend/` and registered via `panel_custom.async_register_panel`.
- **Zero External Services**: No Firebase, Supabase, Gemini APIs, external auth, or third-party cloud relays. All location storage, route history, geofencing, and notifications execute inside the user's Home Assistant instance.
- **Demo vs. Live Data Separation**: `src/types/familyLocator.ts` marks snapshots with `origin: 'demo' | 'home_assistant'`. The production Lit adapter sets `origin: 'home_assistant'`, removing the `Demo Data` indicator automatically.

---

## 2. File & Architecture Inventory

| Prototype Path | Responsibility | Target Lit Equivalent |
| :--- | :--- | :--- |
| `src/types/familyLocator.ts` | Backend-agnostic TypeScript contracts & `FamilyLocatorAdapter` interface | Shared `types.ts` |
| `src/adapters/mockAdapter.ts` | Replaceable demonstration adapter with live driving simulation | Replaced by `HomeAssistantWsAdapter` (`hass.callWS`) |
| `src/utils/formatters.ts` | Imperial/metric formatting, relative times, durations, status labels | Reused directly (pure TS) |
| `src/components/map/amoledMapStyle.ts` | Self-hosted offline-capable AMOLED MapLibre `StyleSpecification` + geodesic geofence circles | Reused directly (pure TS) |
| `src/components/map/LocatorMap.tsx` | MapLibre GL JS wrapper (markers, solid/dashed route layers, geofences, follow-person camera) | `<xlab-locator-map>` (`LitElement` with `firstUpdated` + `ResizeObserver`) |
| `src/components/ui/Primitives.tsx` | Avatar, movement text, signal indicator, battery display, cards, switches | Lit sub-components or shared template helpers |
| `src/screens/OverviewScreen.tsx` | Screen 1: Family Overview (map + compact member deck + focus actions) | `<xlab-overview-view>` |
| `src/screens/LiveDrivingScreen.tsx` | Screen 2: Live Driving (speedometer, street, ETA, follow mode, stale signal banner) | `<xlab-live-driving-view>` |
| `src/screens/TripHistoryScreen.tsx` | Screen 3: Trip History (`Today/24h/3d/7d/Custom`, recorded vs estimated routes) | `<xlab-trip-history-view>` |
| `src/screens/SmartAlertsScreen.tsx` | Screen 4: Smart Alerts (arrival, departure, scheduled, battery, unavailable, pause/edit/delete) | `<xlab-smart-alerts-view>` |
| `src/screens/SavedPlacesScreen.tsx` | Screen 5: Saved Places (Home/Work/School/Custom, interactive radius slider, present members) | `<xlab-saved-places-view>` |
| `src/screens/SafetyScreen.tsx` | Screen 6: Safety (Manual SOS, HA notify contact selection, history, honest unsupported crash check) | `<xlab-safety-view>` |
| `src/screens/SettingsScreen.tsx` | Screen 7: Settings & Privacy (member CRUD, entity mapping, sharing, retention, units, purge) | `<xlab-settings-view>` |
| `src/App.tsx` | Home Assistant panel shell (never duplicates HA left sidebar; 5-tab mobile bottom nav + desktop header tabs) | `<xlab-family-locator-panel>` |

---

## 3. Home Assistant Panel Registration & `hass` Integration

Home Assistant passes two properties directly to custom panel elements:

```ts
@customElement('xlab-family-locator-panel')
export class XLabFamilyLocatorPanel extends LitElement {
  @property({ attribute: false }) public hass!: HomeAssistant;
  @property({ type: Boolean }) public narrow = false;
  @property({ attribute: false }) public route?: Route;
  @property({ attribute: false }) public panel?: PanelInfo;
```

### Theme Inheritance
The panel respects Home Assistant's theme variables while defaulting to pure AMOLED `#000000`:
- `--ha-panel-bg: var(--primary-background-color, #000000)`
- `--ha-card-bg: var(--card-background-color, #0b0e12)`
- `--ha-text-primary: var(--primary-text-color, #f4f6f8)`
- `--ha-text-secondary: var(--secondary-text-color, #94a3b8)`

### Companion App (Android & iOS) Notes
- Use `h-dvh` (`100dvh`) and `env(safe-area-inset-bottom)` for the 5-button mobile bottom bar inside Android/iOS Companion WebViews.
- Never call `window.alert`, `window.confirm`, or `window.open`. All confirmations (SOS, purge, delete) use inline or dialog components inside the DOM.
- Keep MapLibre CSS (`maplibre-gl/dist/maplibre-gl.css`), the MapLibre v6 worker (`setWorkerUrl` pointing to the locally bundled `maplibre-gl-worker.mjs`), and font assets bundled locally in the Vite/Rollup output so the panel works inside air-gapped or Nabu Casa remote sessions without external CDN dependencies.

---

## 4. Home Assistant WebSocket API Contracts

Replace `MockFamilyLocatorAdapter` (`src/adapters/mockAdapter.ts`) with a `HomeAssistantWsAdapter` implementing `FamilyLocatorAdapter` (`src/types/familyLocator.ts`):

| Adapter Method | Suggested HA WebSocket Command (`hass.callWS`) |
| :--- | :--- |
| `getSnapshot()` | `{ type: 'xlab_family_locator/get_snapshot' }` |
| `subscribe(cb)` | `hass.connection.subscribeEvents(cb, 'xlab_family_locator_updated')` |
| `createAlert(alert)` | `{ type: 'xlab_family_locator/alerts/create', ...alert }` |
| `updateAlert(alert)` | `{ type: 'xlab_family_locator/alerts/update', ...alert }` |
| `toggleAlertPaused(id)` | `{ type: 'xlab_family_locator/alerts/toggle', alert_id: id }` |
| `deleteAlert(id)` | `{ type: 'xlab_family_locator/alerts/delete', alert_id: id }` |
| `savePlace(place)` | `{ type: 'xlab_family_locator/places/save', ...place }` |
| `deletePlace(id)` | `{ type: 'xlab_family_locator/places/delete', place_id: id }` |
| `updateMemberSharing(id, enabled)` | `{ type: 'xlab_family_locator/members/set_sharing', member_id: id, sharing_enabled: enabled }` |
| `updateMemberEntityMapping(id, map)` | `{ type: 'xlab_family_locator/members/map_entities', member_id: id, ...map }` |
| `addFamilyMember(input)` | `{ type: 'xlab_family_locator/members/add', ...input }` |
| `removeFamilyMember(id)` | `{ type: 'xlab_family_locator/members/remove', member_id: id }` |
| `triggerManualSos(id, note)` | `{ type: 'xlab_family_locator/safety/trigger_sos', member_id: id, note }` |
| `resolveIncident(id, status)` | `{ type: 'xlab_family_locator/safety/resolve_incident', incident_id: id, status }` |
| `updateSafetyConfig(patch)` | `{ type: 'xlab_family_locator/safety/update_config', ...patch }` |
| `updateSettings(patch)` | `{ type: 'xlab_family_locator/settings/update', ...patch }` |
| `purgeMemberHistory(id)` | `{ type: 'xlab_family_locator/history/purge', member_id: id }` |

### Trip Route Data Contract (`TripRecord.segments`)
Each trip contains `segments: RouteSegment[]` where `source` is strictly `'recorded_gps' | 'estimated_gap'`.
- `recorded_gps` renders as solid glowing cyan/emerald lines in MapLibre (`xlab-routes-recorded-line`).
- `estimated_gap` renders as dashed amber lines (`xlab-routes-estimated-line`) when devices pass through cellular dead zones or offline buffers.

### Safety & Crash Detection Guardrail
- `SafetyConfig.crashDetectionSupported` must remain `false` unless an authenticated native Companion telemetry provider explicitly reports verified IMU crash-check capability. The UI intentionally disables the toggle and displays an explicit availability notice instead of simulating crash detection.

---

## 5. Lit Component Conversion Checklist for OpenCode / DeepSeek

1. Scaffold a Lit workspace (e.g. `lit`, `maplibre-gl`, `@fontsource/*`) targeting `build.lib` single-bundle output (`formats: ['es']`) for HACS `www/` / `frontend/` serving.
2. Port `src/types/familyLocator.ts`, `src/utils/formatters.ts`, and `src/components/map/amoledMapStyle.ts` verbatim (100% framework-free TypeScript).
3. Implement `<xlab-locator-map>` using Shadow DOM (`createRenderRoot() { return this; }` or inline `maplibre-gl.css` inside `static styles`) — note that MapLibre GL JS markers and controls require `maplibre-gl.css` inside the ShadowRoot if Shadow DOM is enabled.
4. Wire `HomeAssistantWsAdapter` to `this.hass.callWS` and `this.hass.connection.subscribeEvents`, keeping `MockFamilyLocatorAdapter` behind a `?demo=1` dev flag for standalone Storybook/Vite testing.
5. Register the panel in Python (`custom_components/xlab_family_locator/__init__.py`) with `frontend.async_register_built_in_panel(..., frontend_url_path="xlab-family-locator", module_url="/xlab_family_locator_static/xlab-family-locator-panel.js")`.
