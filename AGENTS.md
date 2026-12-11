# AGENTS.md — Permanent project rules for xLab Family Locator

This file is the authoritative engineering contract for every contributor and coding agent. Read it before changing code. If a request conflicts with these rules, stop and ask the maintainer.

---

## 1. Mission

Build a **free, open-source, privacy-first family location integration for Home Assistant** as a self-hosted alternative to Life360.

The deliverable is a **native Home Assistant custom integration** distributed through **HACS**. It is not a standalone application, not a PWA, not a separate mobile app, and not a cloud service.

### Non-negotiable product constraints

- Native Home Assistant custom integration under `custom_components/xlab_family_locator/`.
- HACS-compatible repository layout.
- GPL-3.0-or-later.
- Original implementation. Do not copy proprietary Life360 code, assets or branding.
- No standalone app, PWA, Electron wrapper or separate mobile application.
- No mandatory Docker deployment.
- No subscriptions, premium tiers, advertisements, telemetry or analytics.
- No mandatory external account or cloud service.
- Android and iOS are supported **only** through the official Home Assistant Companion app and its entities.
- Sensitive data is stored locally by default.
- Everything must be configurable through the Home Assistant graphical interface. YAML is never required for installation or normal operation.
- Never modify Home Assistant core files. Custom integration only.
- Never claim official HACS default-catalog acceptance, Life360 affiliation, end-to-end encryption, reliable crash detection, or physical-device testing that did not happen.

---

## 2. Repository map

```text
custom_components/xlab_family_locator/
  __init__.py              Integration setup/unload, entry lifecycle
  manifest.json            Home Assistant manifest
  const.py                 Domain constants, defaults, WS command names
  models.py                Stored member/settings models + validation
  store.py                 Local Store persistence (no live telemetry)
  state.py                 Real HA state -> snapshot derivation
  coordinator.py           Debounced state listener + connection-scoped fan-out
  auth.py                  Server-side authorization helpers
  companion.py             Native mobile_app grouping + notify target resolution
  discovery.py             Coordinate-free entity discovery
  alerts.py                Alert/place models + schedule validation
  alert_store.py           Alert rules, places, runtime state and history
  alert_manager.py         Geofence, schedule, battery, health and notification engine
  safety.py                Manual safety event models
  safety_manager.py        SOS/check-in, acknowledgment and safety history
  routing.py               Optional OSRM/Valhalla routing client
  trip_export.py           Authorized CSV/GPX trip export
  websocket_api.py         Authenticated WebSocket commands
  config_flow.py           Graphical setup + options flow
  panel.py                 Static assets + sidebar panel registration
  translations/en.json     English strings
  translations/es.json     Spanish strings
  brand/icon.png           HACS brand asset
  frontend/                Committed production bundle + MapLibre worker
frontend/src/              Lit + TypeScript source
  panel.ts                 Panel shell, navigation, state orchestration
  adapters/wsAdapter.ts    Production authenticated WebSocket adapter
  components/map/          MapLibre wrapper + AMOLED style
  components/ui/           Icons and shared Lit primitives
  screens/                 Seven preserved screen layouts
  types/                   TypeScript data contracts + HA structural types
  utils/                   Framework-free formatters
  dev/                     Development-only mock adapter (never bundled)
  tests/                   Vitest tests
tests/                     pytest + HA test harness
scripts/                   Build/release verification helpers
docs/                      Handoff spec + development documentation
.github/workflows/         CI: hassfest, HACS, Python, frontend, release
```


---

## 3. Architecture rules

### 3.1 Backend

- `async_setup` registers the static panel asset path and the WebSocket commands exactly once.
- `async_setup_entry` loads the store, starts the state listener, registers the sidebar panel and registers the options update listener.
- `async_unload_entry` stops listeners, flushes storage, removes the panel and releases the data object.
- `async_remove_entry` deletes the local integration store.
- Exactly **one** config entry is allowed (`single_config_entry: true`).
- The integration has no Python package requirements.
- The integration does not create its own HTTP application server. It uses the existing Home Assistant HTTP server only to serve static panel assets.
- The integration does not create a `www/` directory outside the integration. Panel assets live inside the integration folder.

### 3.2 Snapshot contract

`state.py` builds a fresh snapshot from the current Home Assistant state machine on demand. Snapshot fields are camelCase to match the TypeScript contract.

- `origin` is always `home_assistant` in production.
- `members` contains only explicitly enrolled participants.
- `places` contains real `zone.*` entities, read-only.
- `members` may include native Companion device IDs and geocoded-address sensor mappings. Old stored members remain valid without these fields.
- `trips` contains only currently active detected trips in v0.3.x. Completed and historical trips are queried separately through the authorized `trips/query` command. `alerts` contains locally stored alert rules for administrators; viewers receive no rules and no demonstration data is ever used.
- `capabilities` flags truthfully describe implemented features. Unsupported features must be `false`.
- `viewer` describes the authenticated user’s server-authoritative permissions.
- `settings` reflects local configuration; it does not claim features that do not exist.

### 3.3 WebSocket commands

All commands are namespaced `xlab_family_locator/*`.

| Command | Authorization | Purpose |
| :--- | :--- | :--- |
| `get_snapshot` | viewer | Authorized initial snapshot |
| `subscribe` | viewer | Connection-scoped live snapshots |
| `discover_entities` | admin | Coordinate-free entity candidates |
| `members/add` | admin | Enroll with explicit consent |
| `members/update` | admin | Update mapping/display fields |
| `members/remove` | admin | Remove enrollment |
| `members/set_sharing` | admin | Pause/resume integration sharing |
| `members/request_location` | admin | Rate-limited native Companion location request |
| `map/set_source` | admin | Change map source with explicit tile consent |
| `settings/update` | admin | Unit/geofence/accuracy settings |
| `trips/query` | viewer + per-member history | Bounded, paginated trip history |
| `trips/purge` | admin | Delete integration-owned trip records |
| `users/list` | admin | List HA users for optional self-history mapping |
| `members/diagnostics` | admin | Privacy-safe per-device tracking diagnostics |
| `places/add`, `places/update`, `places/remove` | admin | Manage integration-owned custom places |
| `alerts/add`, `alerts/update`, `alerts/remove`, `alerts/set_paused` | admin | Manage alert rules |
| `alerts/history`, `alerts/history/clear` | admin | View or clear bounded alert history |
| `alerts/test` | admin | Best-effort notification test |
| `notifications/targets` | admin | List enrolled Companion recipients |
| `safety/*` | admin | SOS/check-ins, acknowledgments, resolution and safety history |
| `routing/route` | viewer | Explicitly enabled optional road routing |
| `trips/remove`, `trips/export` | admin | Delete or locally export trip history |

- Commands are registered in `async_setup`.
- Every handler resolves the loaded data object and fails closed with `not_found` after unload.
- Admin commands use `@websocket_api.require_admin` **and** re-check the user in the handler.
- Viewer commands check `allow_non_admin_viewers` on every call.
- Trip-history commands additionally check per-member server-side authorization: administrator, or authorized viewer with member history sharing enabled and either the configured viewer visibility or an explicit user mapping. An explicit per-member user restriction always overrides general viewer visibility. Re-check before and after every asynchronous Recorder query, and re-check cached results. Cache entries must be isolated by authorization scope.
- Subscriptions are stored in `connection.subscriptions[msg_id]` and cleaned up on disconnect.
- Subscription forwards re-check authorization before every send. Revocation sends an `unauthorized` error and removes the subscription.
- Never broadcast location snapshots via `hass.bus.async_fire`, global dispatcher signals, MQTT, or any shared event that unauthorized users could subscribe to.

### 3.4 Frontend

- Lit + TypeScript only. No React, Preact, Vue, Angular, PWA service worker, iframe app or standalone SPA.
- The single production entry is `frontend/src/panel.ts`, built to `custom_components/xlab_family_locator/frontend/xlab-family-locator-panel.js`.
- MapLibre GL JS and its worker must be bundled locally. No runtime CDN imports.
- CSS, fonts and all production assets are bundled locally.
- Shadow DOM encapsulates the panel styles. The map element uses light DOM inside the panel shadow root so MapLibre CSS applies.
- Panel properties: `hass`, `narrow`, `route`, `panel`. Preserve the Home Assistant native sidebar: render a menu button in narrow mode that dispatches `hass-toggle-menu`.
- Never call `window.alert`, `window.confirm` or `window.open`. Use in-DOM dialogs and inline confirmations.
- Never put secrets or GPS coordinates in URLs.
- The panel must degrade gracefully if WebGL is unavailable. Show a non-fatal tile warning when a real basemap fails.
- The mobile map/overview split must leave the family deck scrollable without overflowing the viewport; preserve the bottom navigation and safe areas.

### 3.5 Production vs development data

- Production must **never** fall back to simulated members, coordinates, routes, alerts, battery values, trips or SOS events.
- `frontend/src/dev/mockAdapter.ts` may contain clearly labelled demonstration data, but it is imported only by `frontend/src/dev/dev.ts` and must not appear in the production bundle.
- `tests/bundle` asserts the production bundle contains no mock identifiers or demo members.
- Unsupported screens must show an explicit “Planned for vX.Y.Z” notice and disabled actions. Do not queue fake work.

---

## 4. Security requirements (mandatory)

These are release blockers, not suggestions.

1. **Server-side authorization on every command.** Never trust the frontend for access control.
2. **Location access is restricted by default** to active Home Assistant administrators. Non-admin viewing requires an explicit administrator opt-in.
3. **Configuration changes require administrator access.** Members, mappings, sharing and settings cannot be changed by viewers.
4. **Connection-specific subscriptions.** Do not use unrestricted Home Assistant events for GPS data.
5. **Re-check permission on every subscription update.** Revocation must stop delivery immediately.
6. **Never expose unauthenticated location endpoints.** Static assets may be public; data may not.
7. **Never log GPS coordinates, tokens, phone numbers or credentials.** Log entity IDs only when necessary for diagnosis.
8. **Never commit real location data, member names, phone numbers or screenshots of a real family.**
9. **Validate all incoming entity mappings.** Enforce domains, entity ID syntax, uniqueness and existence at enrollment/update time.
10. **Validate all incoming snapshot data.** Treat Home Assistant state as untrusted input; clamp, coerce and reject invalid values.
11. **Do not duplicate Recorder data.** Configuration lives in the config store. Detected trip summaries and recorded route points live in a separate integration-owned trip store. This is not a continuous GPS database and never replaces Recorder. Use only supported Recorder APIs; never execute SQL.
12. **Document the limits of Home Assistant permissions.** Administrators can read entity state, backups and Recorder. Integration permissions cannot protect unrelated APIs.
13. **Never claim end-to-end encryption.** The UI says “Local HA”, not E2EE.
14. **Pausing sharing is integration-level only.** The UI and docs must state that it does not disable Companion app collection.
15. **No fabricated safety data.** No simulated SOS, crash detection, notifications, trips or emergency services.
16. **No external routing or reverse geocoding without explicit opt-in.** v0.6.x routing is disabled by default, requires administrator consent and a configured provider, and never reverse-geocodes addresses.
17. **External map tiles are opt-in and documented.** Default is no basemap requests.
18. **No telemetry, analytics, ads or phone-home behaviour.**
19. **Keep dependencies minimal.** Remove unused packages (React, Google GenAI, Express, dotenv, etc.).
20. **Stop background dev servers and temporary test containers after work.** Never run destructive global Docker cleanup.
21. **Trip-history authorization is server-side and per member.** Do not expose history before enrollment. Viewers can never query, purge or change another member’s history unless explicitly allowed.
22. **Alert configuration and history are administrator-only.** Validate member consent, recipient enrollment and place existence server-side. Recheck consent and sharing immediately before every notification.
23. **Never accept arbitrary notification service names from clients.** Resolve only official Companion notify targets for enrolled recipients.
24. **Do not claim confirmed delivery.** Record service acceptance, partial failure or failure. Never call it delivered without device evidence.
25. **Never include GPS coordinates or full street addresses in notifications.** Place names are optional through the privacy setting.
26. **Safety Center is administrator-only and opt-in.** Validate contact recipients, consent and event state. Manual SOS never contacts emergency services automatically.
27. **Safety notification actions require a valid event and an authorized contact device.** Reject replay and closed events.
28. **External routing requires explicit administrator consent.** Never send coordinates silently. Reject credentialed URLs, rate-limit, cache and time out.
29. **Never claim crash detection** unless validated native sensor support and testing exist. Keep it visibly unsupported.
30. **Never publish private design references, third-party screenshots or personal information.** Reference images supplied privately during development are not project assets, have no publication licence and must never be committed, linked, packaged or attributed as xLab screenshots. Only original xLab assets, or screenshots explicitly approved by the maintainer with personal information redacted, may be published. Automated release validation must reject known reference images and their hashes. If unauthorized material is found in history, stop and obtain maintainer approval before deleting releases, moving tags or rewriting history.

---

## 5. Entity semantics — never fabricate data

| State | Required representation |
| :--- | :--- |
| Live | Fresh tracker state with coordinates; `signalQuality: live` |
| Stale | Coordinates older than configured threshold; `signalQuality: stale`; show age |
| Unavailable | Entity state `unavailable`; `signalQuality: unavailable` |
| Unknown | Entity state `unknown` or no usable coordinates; `signalQuality: unknown` |
| Sharing paused | `sharingEnabled: false`, `signalQuality: paused`, location/speed/zone omitted |
| Driving / walking / cycling / stationary | Only from a real activity sensor; never inferred from speed |
| Missing sensor | `null` value and “not mapped” / “unavailable” label |
| Missing battery | `null`, never `0` |
| Missing accuracy | `null`, never a guessed number |
| Missing speed | `null`, never `0` unless a real sensor reports zero |

- Never infer “phone offline” or “phone powered off” solely from stale GPS.
- Never infer a street name without an explicit geocoding provider.
- Never infer ETA without an explicit routing provider.
- `device_tracker.speed` is meters per second per Companion docs; convert to mph for the UI. Speed sensors use their declared unit; unknown units are not guessed.
- Native enrollment must use only `mobile_app` devices from the device registry. Group sensors by `device_id`. Do not auto-enroll all devices or require third-party trackers.
- Location labels follow this priority: named HA zone, then Companion geocoded city/state/country, then street as secondary text, otherwise “Location name unavailable”.
- Structured address fields come only from the native Companion Geocoded Location sensor. Never reverse-geocode coordinates without explicit opt-in. Never send addresses or GPS history to a geocoding provider.
- A stale geocoded address, an address whose `Location` attribute no longer matches the current tracker position, or an address older than the stale threshold must be hidden, not shown as current.
- Automatically resolve the Geocoded Location sensor for existing enrolled native devices even when the member was enrolled before the sensor was enabled.
- Movement labels (driving/walking/cycling/stationary) may only come from a real activity sensor. Never infer movement from speed. Hide the activity badge when the sensor is missing or reports unknown.
- Default units follow the Home Assistant unit system. Manual metric/imperial selection is allowed and persisted.
- Request Location Update uses the native Companion `request_location_update` notification command. It is best-effort, rate-limited server-side (minimum 60 s, max 5/hour), and must never be represented as a guaranteed fresh fix.

### Trip semantics

- Trip detection may run over live samples and bounded historical Recorder samples using the same pure engine.
- Trips are only exposed from the member’s enrollment timestamp onward.
- Never query or display a member’s trip history without server-side authorization.
- Store only detected trip summaries and recorded route points. Never persist a continuous rolling GPS stream.
- Historical tracker provenance must use the supported all-state Recorder API (`get_significant_states` with significant-changes-only disabled). `state_changes_during_period` drops attribute-only GPS updates and must not be used for tracker history.
- Preserve sparse samples. Compute continuous recorded distance separately from uncertain displacement across GPS gaps, and label estimated distance as partial. Never show a misleading zero when distance cannot be calculated.
- Sample coverage measures the share of trip duration covered by intervals within the configured maximum sample gap. Route-gap segmentation is a separate visual threshold.
- Recorded route gaps split segments. A dashed bridge may show the gap, but it must never be counted as recorded distance, speed or a recorded path.
- Historical start/end labels use historical zone or historical Geocoded Location states only. Match addresses in either direction around each GPS timestamp within a bounded tolerance and validate location proximity. Never apply the current address to a past trip.
- Trip movement classification prioritizes fresh, confident native activity. Automotive activity means driving even in slow traffic. Conflict between cycling/walking activity and a sustained car-like speed profile must resolve to estimated driving or unknown, never confident cycling. A single speed sample alone must not classify driving. Moderate speed with no reliable activity stays unknown rather than defaulting to cycling.
- Temporal coverage, sampling density and route confidence are distinct. Four points over fifteen minutes may be 100% temporally covered but must still be marked sparse with low route confidence. Distances across sparse gaps are estimates.
- Historical GPS sample validation must reject invalid coordinates, impossible speeds, inaccurate fixes and oversized gaps.
- Recorder unavailability, exclusions, purge and truncation must be reported honestly; never fabricate missing history.
- Deleting integration records must not claim to purge Recorder.

### Alert and geofence semantics

- Alerts are local, event-driven and persisted in a separate integration-owned store.
- Native HA zones are read-only. Custom places are integration-owned and must be labelled distinctly.
- Geofence membership is tracked independently per place. Overlapping places must not produce false departures. Transitions require multiple fresh fixes, acceptable accuracy, a separate exit buffer and dwell-time persistence. Stale GPS gaps reset candidates. GPS drift must not fire arrivals or departures.
- Unavailable/unknown/stale locations never imply departure. Baseline confirmed zone state after restart to avoid false alerts.
- Scheduled alerts use the Home Assistant timezone, support weekdays, exceptions, grace periods, midnight-crossing windows and fire at most once per occurrence.
- Battery alerts trigger on threshold crossings and reset after recovery or charging.
- Location-health stale duration is measured from the actual last GPS update. Unavailable-rule active state resets on recovery so later losses can alert again. Restored rules arm independently of unavailable rules. Cooldowns and paused rules are respected.
- Location-health alerts distinguish stale updates from unavailable trackers and never claim a phone is powered off.
- Notification recipients are enrolled members with official Companion targets. Current member/recipient consent and sharing are re-read immediately before every send, including test notifications; pending sends stop on revocation. Notification history records requested/sent-to-service/partial/failed/skipped, never confirmed delivery.
- Reject NaN/infinite values, invalid coordinates, radius, thresholds, cooldowns, grace periods and schedule formats server-side.
- Alert history is bounded, local and never modifies Recorder.
- Safety history is local, bounded and stores labels/ages/battery, not raw coordinates.
- SOS has a server-side cancellation countdown, duplicate prevention, preserved remaining time and pending-event recovery. Acknowledgment actions require the authorized original recipient device and current contact authorization; replay/closed events are rejected.
- Safety status distinguishes pending, cancelled, service-accepted, failed, acknowledged and resolved.
- Routing is optional; estimated road routes must be visually distinct from recorded GPS. Resolve Valhalla units from the response, validate encoded geometry/measurements, bound caches, cap concurrency and reject credentialed URLs.

---

## 6. Map rules

- Preserve the AMOLED black visual language, cyan/emerald accents, marker style, animations and navigation.
- Do **not** re-add fictional road/water/park geometry. The production map must not display invented geography.
- The default AMOLED source is a black canvas with real markers, real HA zones and real accuracy circles.
- Optional map sources:
  - OpenFreeMap Dark vector style: https://tiles.openfreemap.org/styles/dark
  - OpenFreeMap Light vector style: https://tiles.openfreemap.org/styles/liberty
  - Self-hosted/local XYZ raster tiles (explicit opt-in).
- OpenFreeMap requires no API key, registration, subscription or paid plan. Never reintroduce CARTO or other API-key map providers.
- A legacy `carto_dark` map source must be migrated to `openfreemap_dark` with tile consent revoked. Do not silently carry old consent to the new provider.
- Never request external/self-hosted map tiles unless `external_tiles_consent` is true. If consent is missing, fall back to the offline AMOLED style server-side and in the client.
- Do not re-add fictional roads, parks, water or routes. OpenFreeMap/self-hosted tiles must be real provider data.
- Maintain OpenStreetMap, OpenMapTiles and OpenFreeMap attribution on OpenFreeMap maps. Render one compact attribution control; do not duplicate credits through both TileJSON/source attribution and `customAttribution`.
- On map style/tile failure, show a clear error with Retry and an administrator action to switch to Offline AMOLED. Never leave a silent broken map.
- Respect provider attribution and tile usage policies.
- Do not send coordinates to routing or geocoding services in v0.3.x.
- Historical trip routes must use the same map component, never fictional geometry, and must show recorded segments, individual GPS points and labelled GPS gaps separately. Selecting or expanding a trip must send that route to the map and refit bounds.
- Place circles, labels and icons must remain distinguishable from live member markers. Native zones and custom places must be visually distinct.
- Provider attribution must remain readable on narrow screens; do not truncate or remove legal credits.
- Route legends must not overlay MapLibre/provider attribution. Render the legend outside the map overlay while keeping all required credits visible.
- Marker labels must be collision-managed in screen space: keep avatars anchored to real GPS coordinates, relocate place/member labels around overlapping avatars, connector-line displaced labels and offset co-located members. Labels must avoid map controls, trip markers and each other, stay inside the viewport and recompute on pan/zoom/resize/updates without rebuilding marker DOM.
- Fit-family, follow-person, selected member/zone focus and stale indicators must work.
- Clean up MapLibre, DOM markers, event handlers and ResizeObserver on disconnect.

---

## 7. UI/UX rules

- Preserve all seven screen layouts: Overview, Live Drive, Trips, Alerts, Places, Safety, Settings.
- Alerts and Places are functional. Alert rules, custom places and history remain administrator-only and deny-by-default.
- Preserve the compact panel header, desktop tab navigation, mobile five-tab bottom navigation, SOS button and brand mark.
- The Home Assistant native sidebar must remain accessible. On narrow screens, show the sidebar menu button.
- Respect safe areas with `env(safe-area-inset-bottom)` and dynamic viewport units.
- Touch targets should remain at least ~34–40 px tall.
- Respect `prefers-reduced-motion`.
- Use semantic buttons, `aria-current`, `aria-pressed`, `role="switch"`, labels and keyboard handlers.
- Never hide important state behind color alone.
- Unsupported actions are disabled with an explanation, not silently ignored.
- Settings must expose the real privacy boundaries in plain language.

---

## 8. Development standards

### TypeScript / Lit

- Strict TypeScript. No implicit `any`; explicit escape hatches need justification.
- Use Lit decorators consistently.
- Reuse framework-independent utilities and types.
- Keep production code free of `console.*` (ESLint blocks it).
- No external CDN imports or runtime script injection.
- Keep `?inline` CSS and local assets compatible with the Vite library build.
- Run `npm run typecheck`, `npm run lint`, `npm run build`, `npm test`.

### Python

- Target Home Assistant 2026.10+ running on Python 3.14.
- Use `voluptuous as vol` (aliased to Probatio by Home Assistant). Do not import `probatio` directly in a way that breaks older supported versions.
- Type annotations everywhere.
- Ruff formatting and linting are mandatory.
- Async I/O only; do not block the event loop.
- Use Home Assistant helpers (`Store`, `async_call_later`, `panel_custom`, `websocket_api`) rather than custom infrastructure.
- No `time.sleep`, blocking requests, or ad-hoc HTTP servers.
- No sensitive data in logs or diagnostics.

### Commit and PR discipline

- Do not overwrite unrelated user changes.
- Keep changes within the requested version scope.
- Add or update tests for behavior changes.
- Update `CHANGELOG.md` for user-visible changes.
- Do not weaken security to make a test pass.

---

## 9. Testing gates

Every release candidate must pass:

### Backend
- Integration setup and unload.
- Config flow and options flow.
- Entity discovery and mapping validation.
- Missing/unavailable sensors.
- Stale GPS.
- Member enrollment, update and removal.
- Sharing pause/resume.
- Unauthorized WebSocket commands.
- Unauthorized subscriptions.
- Permission revocation.
- Failure after unload.
- Store contains no coordinates.
- Native mobile_app device grouping and auto-mapping.
- Map-source consent enforcement.
- Request Location Update rate limiting and target resolution.
- OpenFreeMap Dark/Light style URLs, consent gating and legacy CARTO migration.
- Map load failure, retry and offline fallback.
- Structured address parsing, address auto-discovery, stale-address hiding and zone priority.
- Activity-only movement labels and hidden unknown badges.
- Map label contrast, single attribution and small-family map expansion.
- Trip detection thresholds, active/completed trips, GPS-gap segmentation and validation.
- Recorder history adapter availability, historical address handling and bounded ranges.
- Trip store merge, retention, purge and reload recovery.
- Per-member trip-history authorization, explicit-restriction precedence, viewer revocation, query-time revocation, cache isolation and admin purge restrictions.
- All-state Recorder retrieval, sparse four-point trips, partial distance, unavailable distance/speed, sample coverage, route confidence and historical address matching.
- Slow-traffic driving, missing activity, conflicting activity/speed, cycling/driving differentiation and route-confidence thresholds.
- Historical trip selection propagates the selected route to the map and refits bounds.
- Privacy-safe diagnostics contain no coordinates or addresses.
- Alert/place CRUD authorization, validation and custom-place persistence.
- Safety SOS/check-ins, acknowledgment replay prevention, contact authorization and history.
- Routing disabled/consent/URL validation and provider failure handling.
- Trip playback, deletion, CSV/GPX exports and duplicate-fix dwell protection.
- Companion capability diagnostics and missing-sensor handling.
- SOS pending/cancellation/restart recovery, duplicate prevention, recipient removal and replay-safe acknowledgments.
- Valhalla shape decoding and miles/kilometers fixtures, invalid routing responses, bounded routing cache and diagnostics export.
- SOS pending countdown preservation, expired-event recovery notes and sender/recipient revocation during dispatch.
- Arrival/departure hysteresis, drift, overlapping zones, stale/unavailable handling and restart baselining.
- Scheduled weekday/timezone/midnight-window evaluation and once-per-occurrence behavior.
- Battery threshold crossing/recovery/charging, notification cooldown and service failure history.
- Consent revocation before and during delivery, unauthorized recipients, test-notification authorization and viewer denial for alert creation/history.
- Repeated location loss/recovery, independent restored rules, actual stale-duration thresholds and invalid numeric inputs.
- Independent overlapping-geofence membership, boundary drift and stale GPS during dwell.
- Trip distance aggregation, partial totals and impossible speed sanitization.
- HA unit-system default resolution.
- Geocoded address label handling.
- Old member config without new device/address fields.

### Frontend
- Type checking.
- ESLint.
- Production build.
- Formatter utilities.
- WS adapter commands.
- Map lifecycle cleanup.
- Mobile/desktop navigation rendering.
- Unfinished screens remain disabled; Trips and Live Drive use real data.
- Production bundle contains no mock/demo data, no external JS CDN and no E2EE claim.
- Local MapLibre worker present.

### CI
- Hassfest.
- HACS integration validation.
- Python lint + tests.
- Frontend lint + typecheck + build + tests.
- Release artifact validation.

Do not claim physical Android/iOS testing unless it actually happened. Automated jsdom tests are not physical-device tests.

---

## 10. Release and HACS rules

- `manifest.json` version, `package.json` version and release tag must agree.
- The compiled panel and `maplibre-gl-worker.mjs` must be committed inside the integration.
- Users must not need Node/npm to install.
- `hacs.json` must remain valid.
- Brand assets must exist (`brand/icon.png`).
- README must explain HACS custom-repository installation and must not claim default-catalog inclusion.
- Do not publish a stable `v1.0.0` until the roadmap's security audit, accessibility work, performance work and physical-device testing are complete.
- Tagged releases may be pre-releases until then.
- Never rewrite published release artifacts.

---

## 11. Development environment rules (this Proxmox CT)

- 4 CPU cores, 6 GB RAM, ~40 GB disk. Avoid waste.
- Prefer the repository-local `.venv` and `node_modules`.
- If Docker is required: use temporary containers, no restart policies, stop containers after testing, remove temporary containers, preserve volumes, never run global destructive cleanup.
- Do not leave dev servers (`npm run dev`, pytest servers, etc.) running after work.
- Do not touch unrelated repositories or Docker resources.
- Use `/tmp/opencode` for scratch files when possible.

---

## 12. Version 0.6.x scope discipline

**Implemented:** installation, graphical config/options, sidebar panel, consent-based native `mobile_app` enrollment, mapping, live map, battery, activity, speed, structured Companion address labels with stale-address hiding, activity-only movement labels, freshness, focus/follow/fullscreen, sharing controls, basic settings, secure live updates, English/Spanish translations, explicit map-source consent, rate-limited Request Location Update, Recorder-based trip detection, trip statistics, historical recorded routes, playback, deletion and CSV/GPX exports, live active-trip interface, per-member trip-history permissions, trip retention and integration-owned trip record purge, optional active-trip native refresh, all-state Recorder history retrieval, sparse/partial route handling, privacy-safe tracking diagnostics, Companion capability diagnostics, evidence-weighted movement classification and route-confidence reporting, smart alerts, native Companion notifications, geofencing, custom saved places, alert history, trip distance aggregation, speed sanitization, safety SOS/check-ins, local safety history, optional OSRM/Valhalla routing, dashboard summaries and mobile map improvements.

**Explicitly not implemented:** automatic crash detection, continuous GPS recording, Recorder purge, per-screen viewer permissions, OwnTracks, offline recovery, participant-user-linked safety authorization.

Do not expand beyond v0.6.x in this release line. Do not simulate unfinished features.

---

## 13. Roadmap

### v0.6.2 — implemented
- Unauthorized reference images removed from current documentation.
- Text-only README and historical publication audit.
- Automated release guard against known reference-image hashes.

### v0.6.1 — implemented
- Intelligent map marker collision avoidance, label relocation and connector lines.
- Co-located member visual offsets with unchanged geographic anchors.

### v0.6.0 — implemented
- Public beta safety countdown/restart consistency.
- Original-recipient acknowledgment revalidation.
- Valhalla units/geometry fixes and routing SSRF/cache controls.
- Compact Safety/Trips mobile polish and diagnostics export.
- Participant-specific authorization remains administrator-only and documented.

### v0.5.1 — implemented
- Compact mobile Safety Center and trip playback/export controls.
- Server-side SOS cancellation, duplicates and restart recovery.
- Original-recipient actionable acknowledgment validation.
- Routing geometry/cache/response validation.
- Trip summary/data-quality and diagnostics export polish.

### v0.5.0 — implemented
- Safety Center with manual SOS and voluntary check-ins.
- Actionable safety acknowledgments and local safety history.
- Trip playback, deletion and CSV/GPX export.
- Optional OSRM/Valhalla routing with explicit consent.
- Companion capability diagnostics and map fullscreen/direction.
- Expanded alert types and dashboard summaries.
- Crash detection remains unsupported and documented.

### v0.3.1 — implemented
- Location-health rearming, per-rule recovery state and true last-GPS stale duration.
- Independent per-place geofence membership with overlapping-place and dwell fixes.
- Immediate pre-delivery consent/recipient checks and target troubleshooting reasons.
- Server-side NaN/infinite/integer validation.
- Scheduled-alert reload/downtime evidence safeguards and UI confirmation/test feedback polish.

### v0.3.0 — implemented
- Smart alerts and native Companion notifications.
- Geofencing with dwell/hysteresis and restart baselining.
- Custom saved places distinct from native HA zones.
- Bounded local alert history and privacy controls.
- Trip distance aggregation and speed validation.

### v0.2.4 — implemented
- Evidence-weighted movement classification with slow-traffic and conflict handling.
- Route confidence, sampling density and sparse-GPS warnings.
- Historical trip selection fitting and non-overlapping route legend.

### v0.2.3 — implemented
- All-state Recorder retrieval for attribute-only GPS updates.
- Sparse and irregular trip distance, coverage and partial-route handling.
- Historical address matching in either timestamp direction.
- History authorization hardening and cache isolation.
- Privacy-safe tracking diagnostics.
- Optional active-trip native location refresh.

### v0.2.0 — implemented
- Trip detection.
- Historical GPS routes with disconnected recorded segments and labelled gap bridges.
- Distance, duration and driving statistics.
- Live active-trip interface.
- Per-member trip-history permissions.
- Integration-owned trip retention and purge.

### v0.6.x
- Optional OwnTracks integration where explicitly enabled.
- Offline location recovery where platform support exists.
- Advanced participant-user-linked authorization and personal history deletion.

### v0.9.0
- Security audit.
- Performance optimization.
- Accessibility audit.
- Physical Android and iOS testing.

### v1.0.0
- Stable public release.
- Complete documentation.
- HACS default catalog submission.

---

## 14. Definition of done for every change

A change is done only when:

1. The code is implemented, not scaffolded.
2. Security invariants are preserved.
3. Tests are added/updated and pass.
4. Frontend builds with local assets.
5. `python scripts/verify_release.py` passes when packaging changes.
6. Docs/AGENTS/CHANGELOG are updated when rules or behavior change.
7. No dev servers, containers or temporary processes are left running.
8. The change is committed with a clear message.
9. Existing enrolled members and settings still load.
