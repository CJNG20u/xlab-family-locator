# xLab Family Locator

Privacy-first, self-hosted family location tracking for **Home Assistant**, distributed as a **HACS custom integration**.

xLab Family Locator adds a native Home Assistant sidebar panel that reads the location, battery, activity and speed entities your family already reports through the official [Home Assistant Companion app](https://companion.home-assistant.io/) on Android and iOS. There is no separate app, no PWA, no subscription, no advertising, no telemetry and no mandatory cloud account.

> **Project status: v0.6.2 Public Beta.** The live family map, native Companion device enrollment, entity mapping, battery/activity/speed display, readable addresses, location freshness, optional rate-limited location requests, sharing controls, basic settings, **Recorder-based trip detection, sparse/partial route statistics, historical recorded routes, per-member trip-history permissions, privacy-safe diagnostics, optional active-trip refresh, smart alerts, geofencing, custom saved places, native Companion notifications, Safety Center, trip playback/exports and optional routing** are functional. Automatic crash detection and OwnTracks remain intentionally unsupported/planned. xLab Family Locator is **not** in the HACS default catalog; install it as a custom repository.

---

## What works in v0.6.2

| Capability | Status | Notes |
| :--- | :--- | :--- |
| HACS custom integration | ✅ | `custom_components/xlab_family_locator` |
| Native Home Assistant sidebar panel | ✅ | Lit + TypeScript, registered with `panel_custom` |
| Graphical setup and options | ✅ | No YAML required |
| Member enrollment with consent | ✅ | Explicit consent checkbox and stored consent timestamp |
| Native `mobile_app` device discovery | ✅ | Groups GPS, battery, charging, activity, speed and Geocoded Location sensors by HA device ID |
| Person / device tracker mapping | ✅ | Native `device_tracker.*`; advanced `person.*` mapping retained |
| Battery, charging, activity, speed mapping | ✅ | Optional; missing sensors stay `null` / “not mapped” |
| Real-time family map | ✅ | MapLibre GL JS, bundled locally |
| AMOLED design | ✅ | Original black/cyan/emerald visual language preserved |
| Real dark street map | ✅ | OpenFreeMap Dark/Light via explicit opt-in; self-hosted raster tiles supported |
| Readable location labels | ✅ | HA zone first, then Companion geocoded city/state/country, with street secondary; no reverse geocoding by xLab |
| Request Location Update | ✅ | Rate-limited Companion notification command; may be delayed by Android/iOS |
| Optional active-trip refresh | ✅ | Off by default; best-effort native location request at most every 15 minutes (max 5/hour) |
| Activity labels | ✅ | Driving/walking/cycling/stationary only from a real activity sensor; no speed inference; unknown is hidden |
| Stale address protection | ✅ | Old or coordinate-mismatched addresses are hidden, never shown as current |
| Map readability | ✅ | Higher-contrast labels, single attribution line, and a larger map for small families |
| GPS accuracy circles | ✅ | Uses the tracker’s reported `gps_accuracy` |
| Stale location detection | ✅ | Configurable threshold; never labels a phone “offline” from stale GPS alone |
| Pausing / resuming sharing | ✅ | Integration-level only; see privacy limitations below |
| Member removal | ✅ | Removes stored mapping and consent record |
| Units, zone overlays, accuracy toggle | ✅ | Stored locally |
| HA zone display | ✅ | Read-only from real `zone.*` entities |
| Mobile bottom navigation / safe areas | ✅ | Android & iOS Companion WebViews |
| Map source consent | ✅ | External/self-hosted tile requests require explicit opt-in; offline AMOLED is default |
| Local map source / optional external tiles | ✅ | Offline AMOLED by default; OpenFreeMap or local raster tiles supported |
| Trip detection and statistics | ✅ | Recorder-based; distance, duration, average/max speed, temporal coverage, sampling density and route confidence |
| Historical recorded routes | ✅ | Real recorded GPS points and segments; Recorder gaps are disconnected, bridged with a labelled dashed line, and individual points remain visible |
| Live driving route and active trip | ✅ | Active trip distance, duration and recorded route on the map |
| Trip history permissions | ✅ | Administrators by default; optional per-member viewer sharing and optional single-user restriction |
| Bounded Recorder history queries | ✅ | All-state Recorder API so attribute-only GPS updates are not lost; no SQL, no duplicate continuous GPS database |
| Privacy-safe tracking diagnostics | ✅ | Admin-only per-device Recorder, accuracy, cadence, sensor and rejection-reason report; no coordinates or addresses |
| Trip record retention and purge | ✅ | Integration-owned summaries only; deleting them does not purge Recorder |
| Smart alerts | ✅ | Arrival, departure, scheduled check-in, low battery, stale/unavailable location and restoration notifications |
| Geofencing and saved places | ✅ | Native HA zones read-only; integration-owned custom places with radius, icon, map pin and associated alerts |
| Native Companion notifications | ✅ | Official Companion notify targets only; service acceptance is reported, not confirmed delivery |
| Alert history | ✅ | Local bounded history with clear/purge and no Recorder changes |
| Safety Center | ✅ | Compact opt-in SOS/check-in interface, contact selection cards, test notifications, cancellation window, acknowledgments and local history |
| Trip playback and exports | ✅ | Recorded-point playback, speed controls, timeline scrubbing, CSV/GPX export, individual/bulk delete and compact mobile controls |
| Optional road routing | ✅ | Disabled by default; administrator-configured OSRM/Valhalla with explicit consent, units-aware parsing and bounded caches |
| Marker collision avoidance | ✅ | Screen-space label placement with connector lines, co-located member offsets, edge clamping and in-place marker updates |
| Companion diagnostics | ✅ | Capability matrix, missing sensors, notification availability and platform guidance |
| Automatic crash detection | ❌ | Not implemented and never claimed |
| Automatic emergency-services contact | ❌ | SOS is manual; xLab never calls emergency services |
| ETA and traffic | ❌ | No traffic provider; ETA remains unavailable unless a future provider is explicitly added |
| Reverse geocoding | ❌ | Addresses come only from the Companion Geocoded Location sensor |
| Recorder history duplication | ❌ | Not implemented by design |

The panel provides seven screens: Overview, Live Drive, Trips, Alerts, Places, Safety and Settings. Trips and Live Drive now use real detected trips. Unfinished screens display an explicit “Planned for vX.Y.Z” notice and disabled actions.

---

## Installation (HACS custom repository)

1. Install [HACS](https://hacs.xyz/) if you have not already.
2. In Home Assistant, open **HACS → Integrations**.
3. Open the three-dot menu → **Custom repositories**.
4. Add `https://github.com/CJNG20u/xlab-family-locator` with category **Integration**.
5. Download **xLab Family Locator** from HACS.
6. Restart Home Assistant.
7. Go to **Settings → Devices & services → Add integration → xLab Family Locator**.
8. Complete the graphical setup.
9. Open **xLab Family Locator** in the Home Assistant sidebar.
10. Add each participant in **Settings → Add Member**, choose their Companion entities, and confirm consent.

The released integration includes the compiled frontend and MapLibre worker. Users do **not** need Node.js, npm or any build tool.

### Manual installation

Copy `custom_components/xlab_family_locator/` into your Home Assistant `config/custom_components/` directory, restart, then add the integration from the UI. Do not copy the repository root into `custom_components`.

### Updating

Update through HACS and restart Home Assistant. Your locally stored enrollment and consent data is preserved.

---

## First-time setup

1. **Add the integration** with **Settings → Devices & services**. Choose a stale threshold and whether non-admin HA users may view locations (default: administrators only).
2. **Open the sidebar panel.** The panel appears after the integration is configured.
3. **Add a family member.** Select one native Companion device from the grouped `mobile_app` device list. GPS, battery, charging, activity, speed and geocoded-address sensors are auto-filled when available. Advanced overrides remain available for existing mappings.
4. **Confirm consent.** Enrollment is never automatic. xLab Family Locator does not enroll every discovered device.
5. **Choose a map source** in integration options:
   - **AMOLED** (default): no basemap requests at all; real markers, HA zones and accuracy circles on a black canvas.
   - **OpenFreeMap Dark** (recommended): real dark roads, labels, buildings, parks and highways. You must explicitly allow network tile requests the first time. Street labels are boosted for contrast.
   - **OpenFreeMap Light**: the same real vector map in a light style.
   - **Local tiles**: your own XYZ raster tile URL (for example a self-hosted map server). Network tile consent is also required.
6. **Pause sharing** at any time from the member card in Settings.

### Recommended Companion entities

The official Companion app creates entities whose names depend on the device. Typical mappings:

| Data | Entity examples |
| :--- | :--- |
| Location / presence | `device_tracker.alex_phone` (native mobile_app) |
| Battery | `sensor.alex_phone_battery_level` |
| Charging | `binary_sensor.alex_phone_is_charging` |
| Activity | `sensor.alex_phone_activity` |
| Speed | `sensor.alex_phone_speed` or the `speed` attribute on `device_tracker` |
| Address | `sensor.alex_phone_geocoded_location` (optional Companion sensor) |

Android and iOS expose different sensors. Missing sensors are shown as “not mapped” — the integration never invents a value.

---

## Privacy and security

xLab Family Locator handles sensitive family location data. Read this section before deploying it.

### What the integration stores

- Participant display name, role, platform, device model and entity mappings.
- Consent timestamp.
- Sharing state, trip-history sharing state and display preferences (units, zone overlays, accuracy circles).
- Map source and trip-threshold configuration in the Home Assistant config entry.
- Detected trip summaries and their recorded route points, bounded by the configured retention period.

It does **not** store a continuous live GPS stream, speed or battery history. Live values are derived from the Home Assistant state machine each time an authorized client requests a snapshot. Detected trip records are a separate, bounded summary store and are not a replacement for, or a duplicate of, Home Assistant Recorder history.

### Authentication and authorization

- All panel traffic uses Home Assistant’s authenticated WebSocket API.
- Every command checks the connected HA user server-side.
- Configuration commands require an active Home Assistant administrator.
- Location snapshots are administrator-only by default.
- An administrator may explicitly allow other authenticated, active HA users to view locations in the integration options.
- Subscription updates are connection-specific and re-check authorization before every send. Revoking viewer access stops the subscription.
- Trip history is administrator-only by default. Viewer access requires an administrator to enable it globally and per member; trip history is re-checked server-side on every query.
- No global Home Assistant event broadcasts location data.
- No unauthenticated location HTTP endpoint exists.

### Important limitations

- **This is not end-to-end encryption.** Home Assistant administrators can read entity state, backups and the Recorder database.
- Integration-level permissions cannot protect location data exposed through unrelated Home Assistant APIs, dashboards, exports, MQTT bridges, templates or the Recorder.
- Home Assistant’s entity and Recorder permission model is broader than this integration. Review who has administrator access to your instance.
- Pausing sharing in xLab Family Locator hides the member from this panel. It **does not** disable the Companion app’s underlying location collection or stop the Companion app from reporting location to Home Assistant.
- The integration does not log GPS coordinates or credentials.
- External raster tiles are optional. When enabled, the tile provider sees the map area you view. Optional routing is disabled by default; when explicitly enabled, trip coordinates are sent only to the administrator-configured OSRM/Valhalla server. xLab Family Locator never performs reverse geocoding.
- The default AMOLED map source makes no basemap requests. All production JavaScript, CSS, fonts and the MapLibre worker are bundled locally; no external JavaScript CDN is used.
- OpenFreeMap Dark/Light and self-hosted raster tiles require an explicit opt-in. Once enabled, the tile provider sees the map area you view. OpenStreetMap/OpenMapTiles/OpenFreeMap attribution is displayed on the map.
- OpenFreeMap requires no API key, registration, subscription or paid plan.

### Android and iOS background GPS limitations

Location freshness depends on the Companion app and the operating system, not on this integration.

- **Android:** background location updates typically arrive every 1–3 minutes depending on Google’s fused location provider, battery optimisation and sensor settings. High-accuracy mode can update every few seconds but drains battery. See the [Companion location documentation](https://companion.home-assistant.io/docs/core/location/).
- **iOS:** updates may be driven by significant-location changes, geofence transitions, background fetch and app opens. iOS may deliver updates much less frequently, sometimes only every 15 minutes or after a cell-tower change. See the same Companion documentation.
- A stale marker means “no recent update”, **not** “the phone is powered off”. xLab Family Locator deliberately avoids that inference.
- If the Companion app is set to “Zone Name Only” or location is disabled, GPS coordinates will not be available. The panel shows the resulting unknown/unavailable state.

---

## Security model summary

| Actor | Permission |
| :--- | :--- |
| Unauthenticated visitor | No panel data; no location endpoint |
| Authenticated non-admin HA user | Denied by default; may be allowed read-only snapshots in options. Trip history additionally requires an administrator to select viewer visibility and per-member sharing. |
| Home Assistant administrator | View + configure members, mappings, history permissions and settings |
| Integration unloaded | Commands fail closed with `not_found` |
| Sharing paused member | Location, speed and zone omitted from snapshots |

See [SECURITY.md](SECURITY.md) for vulnerability reporting and the full threat model.

---

## Location labels and activity

Location labels follow this order:

1. The real named Home Assistant zone, if the member is inside one.
2. `City, State/Region, Country` from the Companion **Geocoded Location** sensor when outside a zone.
3. The street address as secondary text when available.
4. `Location name unavailable` when no current address is available.

Address labels come only from the Companion Geocoded Location sensor. xLab performs **no reverse geocoding** and uses no external geocoding API. A stale address, or an address whose coordinates no longer match the current tracker location, is hidden rather than shown as current.

Activity labels are shown only when an actual Companion activity sensor reports driving, walking, cycling or stationary. Speed alone is never used to infer movement, and an unavailable/unknown activity sensor produces no prominent “Unknown” label.

### Enabling Geocoded Location

If the sensor is missing:

- **Android:** Companion app → Settings → Companion app → Manage Sensors → **Geocoded Location**
- **iOS:** Companion app → Settings → Companion app → Sensors → **Geocoded Location**
- Ensure location permission is granted and the sensor is enabled for your Home Assistant server.
- Documentation: <https://companion.home-assistant.io/docs/core/sensors/#geocoded-location-sensor>

The integration automatically discovers the sensor for native `mobile_app` devices, including existing enrolled members. When the sensor changes, the address label updates through the normal tracker/sensor subscription.

---

## Request Location Update

When a member is stale, an administrator can use **Request update** on the family card or Live Drive screen. The integration sends the native Companion `request_location_update` notification command through the device's registered notify entity or legacy `mobile_app_*` notify service.

- Server-side rate limit: minimum 60 seconds between requests and at most 5 requests per hour per member.
- Best-effort only: Android and iOS may delay or ignore the request, especially in the background. The UI does not invent a fresh GPS fix.
- Sharing must be enabled for the member.
- No request is sent if no native Companion notify target is connected.
- An optional **Request a native location update during active trips** setting is available in the integration options. It is off by default, uses the same native channel and rate limits, and requests at most once every 15 minutes while a trip is active. It cannot bypass Android/iOS permissions or battery optimisation.

### Android and iOS tracking guidance

- **Android:** enable high-accuracy location and allow background location for the Companion app. Aggressive battery optimisation can delay or suspend trip sampling. The integration cannot override operating-system permissions.
- **iOS:** background location is controlled by iOS and the Companion app. Updates may be infrequent, especially while stationary or when significant-location changes are used.
- Native location requests are best effort and may be delayed or ignored in the background. They are never presented as a guaranteed fresh fix.

---

## Safety Center

Safety features are administrator-only and opt-in.

- Manual SOS with explicit confirmation, server-side cancellation countdown, duplicate-SOS prevention, preserved remaining countdown and restart recovery.
- Voluntary check-ins: I'm OK, arrived safely, need assistance, please contact me.
- Authorized safety contacts receive official Companion notifications.
- Last known place, location age, accuracy and battery may be included when consent permits; raw coordinates are not included.
- Recipients can acknowledge through actionable Companion notification actions where supported, or through the Safety Center. Actions require the original recipient device and are revalidated against current contact authorization; replay and closed events are rejected.
- Events can be cancelled or resolved, with acknowledgment and notification results recorded locally.
- Safety history is bounded and local.
- xLab never contacts emergency services automatically and is not a certified emergency response system.
- Automatic crash detection is explicitly unsupported because official Companion sensors do not provide validated collision detection.

---

## Optional road routing

Road routing is disabled by default and never required for live tracking or trip history.

- Supported providers: OSRM and Valhalla endpoints configured by an administrator.
- Coordinates are sent to the configured routing server only after explicit consent in integration options.
- Results are cached briefly with bounded/expired entries, rate-limited and concurrency-limited. Valhalla output units are respected, malformed polylines are rejected and invalid measurements are refused.
- The map shows estimated road routes separately from recorded GPS segments.
- Estimated road distance/time is labelled and never presented as the actual route driven.
- Failure, timeout or disabled routing falls back to local GPS functionality.
- No API keys or credentials are embedded in URLs.

### Estimated road route display

- Recorded GPS remains the source of truth.
- Estimated road routing uses a violet dashed overlay and is clearly labelled.
- No road snapping modifies the stored trip.

---

## Smart alerts and geofencing

Alerts are evaluated locally and event-driven. Rules are persisted in the integration's own storage, restored after restart and cleaned up on unload/removal.

Supported rules:

- Arrives at a place.
- Leaves a place.
- Has not arrived by a specified time.
- Has not left by a specified time.
- Low battery threshold crossing.
- Location stale or unavailable.
- Location updates restored.

Each rule supports weekdays, an optional active time window (including midnight-crossing windows), grace period, cooldown, exceptions, pause/resume, recipients and a last-triggered timestamp.

Geofence membership is tracked independently for every native zone and custom place. Overlapping places do not cause false departures, boundary hysteresis uses a separate exit buffer, and transitions require multiple fresh fixes plus dwell time. A single GPS drift sample or a stale GPS gap does not confirm a transition. Stale, unavailable or unknown locations never count as leaving a place. Confirmed membership is baselined on restart so Home Assistant does not send a false arrival storm after downtime.

Scheduled alerts use the Home Assistant local timezone and are evaluated once per applicable occurrence. If location data is unavailable, the notification says that arrival or departure could not be confirmed rather than claiming the person is absent.

Low-battery alerts fire when crossing below the threshold, reset after recovery or charging, and do not repeat on every battery update. Location-health alerts distinguish stale updates from an unavailable tracker and never claim a phone is powered off or offline. Stale duration is measured from the actual last GPS update, unavailable rules reset after recovery and can fire again on the next loss, and restored alerts work independently of unavailable rules.

### Notification delivery

- Recipients must be enrolled family members with an official Companion notify target. Current consent and sharing are re-read immediately before every send, including test notifications, and pending sends stop when authorization is revoked.
- Clients cannot submit arbitrary notification service names.
- Notifications are sent through Home Assistant's `notify` service/entity APIs.
- History distinguishes **requested**, **sent to service**, **partial**, **failed** and **skipped**. A successful service call is not proof that the device displayed the notification.
- Android/iOS push may use platform or Home Assistant push infrastructure and can be delayed or suppressed by OS settings.
- Deep links use the panel URL on a best-effort basis; platform behaviour must be verified on real devices.
- Notifications never include GPS coordinates or full street addresses. Place names can be hidden through the integration option for stricter lock-screen privacy.
- When no notify target is found, recipient discovery reports a troubleshooting reason instead of silently failing.

### Alert history

Alert history is stored locally, bounded by retention and a maximum entry count. It records the rule, member, timestamp, place name, result, recipient count and failure reason. It never stores raw GPS coordinates. Clearing integration-owned alert history does not modify Home Assistant Recorder history.

---

## Saved places and geofencing

- Native Home Assistant `zone.*` entities are displayed read-only and are never modified or deleted by xLab.
- Integration-owned custom places support name, map pin, radius presets/custom radius, icon, optional description, edit and delete.
- Custom places are clearly labelled as integration-owned; native zones show their real entity ID.
- Radius is displayed in the configured metric/imperial unit system.
- Members currently inside a place are calculated from authorized live locations.
- Alerts can be created directly from a place.
- Deleting a custom place removes rules that reference it. Native HA zones must be changed in Home Assistant configuration.

---

## Trip history and Recorder

Trip Intelligence reads history through Home Assistant's supported Recorder history API. The integration never executes SQL and never builds a second continuous GPS database.

- Trip detection uses configurable minimum distance, minimum movement duration, stationary duration, maximum GPS accuracy and maximum sample gap.
- Historical GPS is read with Home Assistant's all-state Recorder API (`get_significant_states` with significant-changes-only disabled). The previous state-changes-only API omitted attribute-only updates, which is why a moving device could lose most of its GPS points.
- Sparse samples are preserved. Distance is split into continuous recorded distance and uncertain distance across GPS gaps. Estimated distance is shown with a tilde and a **Partial route** label; it is never presented as a road route.
- Trips with fewer than two distinct points show **Distance unavailable** instead of a misleading zero.
- Sample coverage is the percentage of trip duration covered by intervals within the configured maximum sample gap. It measures temporal sampling, not positional accuracy. The separate GPS-gap threshold controls where the route line becomes dashed.
- Sampling density and route confidence are separate from temporal coverage. Four points over fifteen minutes can have 100% temporal coverage but still be marked **Sparse GPS** with low route confidence.
- Route confidence is high only with dense samples, short intervals, no gaps and high coverage. Low confidence means distances and movement between points are estimates, even when the points themselves are real.
- The integration stores only detected trip summaries and their recorded route points in its own local store. This is not a rolling GPS log.
- Historical queries are bounded (maximum 365 days per request and a maximum sample count), chunked, paginated, cached briefly in memory and executed through the Recorder executor so the event loop is not blocked.
- If Recorder is unavailable, the tracker is excluded, or history was purged, the panel reports that condition and does not fabricate past trips.
- Trips are never exposed before a member's enrollment timestamp.
- Trip-history visibility is administrator-only by default. An administrator may allow authorized viewers and can pause history sharing per member or restrict a member's history to one Home Assistant user.
- Membership history is re-checked server-side on every query, just like live snapshots. Viewers cannot purge records or change permissions.
- Recorded routes preserve Recorder gaps. Segments are disconnected, and a dashed amber bridge marks the missing interval without contributing to distance or speed statistics.
- Historical start/end labels use historical zone or Geocoded Location states, matched in either direction around the GPS timestamp with a location-proximity check. The current address is never applied to a past trip.
- Movement type prioritizes fresh, confident native activity. Automotive activity is driving even in slow traffic. A cycling/walking activity value that conflicts with a sustained car-like native speed profile (for example 2.4 miles in 15 minutes with a 38 mph peak) is shown as **Estimated driving**, not cycling.
- Without reliable activity, moderate-speed trips remain **Unknown** rather than being guessed as cycling. A single maximum speed reading alone cannot classify driving.
- Low-confidence or stale activity is weighted down and can be superseded by corroborated speed evidence. Live activity badges still never infer movement from speed.
- A trip with no displacement and only one speed sample is not created.
- Deleting a member removes their integration-owned trip records. Deleting trip records does not purge Home Assistant Recorder history.

### Trip history retention

The retention option controls how long the integration keeps its own detected trip summaries and recorded route points (30, 90, 180 or 365 days). Home Assistant Recorder retention is separate and remains under the administrator's control in the Recorder configuration.

---

## Tracking diagnostics

Administrators can open **Settings → Tracking diagnostics** for an enrolled device. The check reports:

- Last GPS update and current accuracy.
- Accepted GPS updates in the last hour and average sample interval.
- Native speed, activity and Geocoded Location sensor availability.
- Recorder availability.
- Accepted and rejected sample counts, with aggregate rejection reasons.
- Actionable guidance for sparse updates, inaccurate fixes, impossible jumps and missing sensors.

Diagnostics never include latitude, longitude, addresses, member names in logs or raw GPS history. The report is generated on demand and is administrator-only.

Recorder loss is usually caused by the tracker being excluded from Recorder, Recorder retention/purge, or Recorder not being loaded. The diagnostics explain which condition applies rather than inventing a route.

---

## Map behaviour

- The map never draws invented roads or routes. Historical trip lines are recorded GPS points only.
- The default AMOLED style is a true black canvas. Real member markers, real Home Assistant zone polygons and GPS accuracy circles are rendered.
- OpenFreeMap Dark and Light are optional real vector street basemaps with roads, street names, buildings, parks, highways and landmarks. They are never enabled silently.
- Street labels are rendered with increased text/halo contrast for readability on the AMOLED panel. Attribution is a single combined OpenStreetMap + OpenMapTiles + OpenFreeMap line.
- The map canvas expands automatically when only one or two family members are enrolled, and fit-family zooms closer for small families.
- The CARTO provider was retired because it required an API key. Existing CARTO configurations migrate to OpenFreeMap Dark and require renewed consent.
- Self-hosted XYZ raster tiles are supported for offline or private deployments.
- If street tiles fail to load, the map shows a non-fatal “Street tiles unavailable” notice and keeps real markers visible.
- Recorded trip routes are split at Recorder gaps. A dashed amber bridge marks the gap and is never counted as recorded distance or presented as a recorded path.
- The route legend is rendered outside the map overlay in the trip panel, so it cannot overlap OpenFreeMap/provider attribution on mobile screens.
- Zones are read from real `zone.*` entities and are read-only in v0.6.2.
- Address labels come from the Companion geocoded-location sensor when enabled. xLab does not perform reverse geocoding.
- “Follow person” mode centers the map on the selected member.
- “Fit Family” fits all members with a location.
- Stale markers use an amber ring and reduced opacity.
- Accuracy circles use the tracker’s reported `gps_accuracy`; if it is missing, no accuracy value is fabricated.

---

## Requirements

- Home Assistant **2026.10.0** or newer (automated test suite runs against Home Assistant 2026.10.4).
- The official Home Assistant Companion app on Android and/or iOS.
- A Home Assistant user account with administrator access for configuration.
- No Python `requirements` and no external service.

HACS installs the integration; the compiled panel is already present in the repository.

### Upgrading from earlier releases

Existing enrolled members, settings, trips, places, alerts, routing/alert options and map configuration are preserved. Recent releases add only additive fields. No data reset or manual migration is required. Safety Center starts disabled until an administrator selects contacts and enables it. Extra optional history is capped and can be purged in the UI.

---

## Development

### Frontend

```bash
npm ci
npm run typecheck
npm run lint
npm run build
npm test
```

- `npm run dev` starts a standalone Lit development preview with an isolated mock adapter.
- Production source lives in `frontend/src/`.
- Build output is written to `custom_components/xlab_family_locator/frontend/` and **must be committed** for HACS releases.
- The mock adapter is imported only by the development entry and is verified absent from the production bundle.

### Backend

```bash
python -m venv .venv   # or: uv venv .venv --python 3.14
pip install -r requirements-test.txt
ruff check custom_components tests
ruff format --check custom_components tests
pytest
```

### Release artifact validation

```bash
npm run build
python scripts/verify_release.py
# Release workflow also runs, after packaging:
python scripts/verify_release.py --archive xlab_family_locator.zip
python scripts/verify_openfreemap.py
```

`verify_openfreemap.py` validates both style documents, vector TileJSON, attribution, sprites/glyphs and a real vector tile. The styles were also rendered with MapLibre GL JS in headless Chromium during the 0.1.2 release verification.

This checks the manifest, HACS metadata, translations, brand icon, compiled panel, local MapLibre worker, mobile safe-area CSS, the absence of demo data or external JavaScript CDNs, and the absence of known private reference images in the repository and release ZIP. The README intentionally contains no screenshots. Future screenshots require explicit maintainer approval and redaction of personal information.

### Reference material

- [Frontend handoff and Lit conversion specification](docs/FRONTEND_HANDOFF.md)
- [AGENTS.md](AGENTS.md) — permanent project rules and architecture
- [CONTRIBUTING.md](CONTRIBUTING.md)
- [CHANGELOG.md](CHANGELOG.md)

---

## Roadmap

| Version | Scope |
| :--- | :--- |
| **0.1.0** | Installable HACS integration, native panel, enrollment, mapping, live map, battery/activity/speed, freshness, sharing controls, settings, secure live updates |
| **0.1.1** | Real dark street map with explicit consent, native `mobile_app` device grouping, address labels, HA unit defaults, rate-limited Request Location Update, mobile layout refinements |
| **0.1.2** | OpenFreeMap Dark/Light vector maps, safe CARTO consent migration, map failure retry/offline recovery, provider verification |
| **0.1.3** | Structured Companion address labels, stale-address protection, activity-only movement labels, map label contrast, single attribution, dynamic small-family map |
| **0.2.0** | Recorder-based trip detection, historical recorded routes, distance/driving statistics, live active-trip interface, per-member history permissions, retention and purge |
| **0.2.3** | All-state Recorder retrieval, sparse-trip statistics, partial routes and GPS points, historical address matching, history authorization hardening, privacy-safe diagnostics, optional active-trip refresh |
| **0.2.4** | Movement-classification conflict handling, slow-traffic driving, route-confidence and sparse-GPS warnings, historical route selection fitting, non-overlapping map legend |
| **0.3.0** | Smart alerts, native Companion notifications, geofencing, custom saved places, alert history, trip distance aggregation, speed validation and mobile attribution readability |
| **0.3.1** | Location-health recovery fixes, independent per-place geofence membership, stronger immediate pre-delivery authorization, numeric validation, scheduled-alert downtime safeguards and alert UI polish |
| **0.5.0** | Safety Center, manual SOS/check-ins, trip playback and exports, optional OSRM/Valhalla routing, Companion diagnostics, trip alerts, map direction/fullscreen and dashboard summaries |
| **0.5.1** | Compact Safety and Trips mobile UI, server-side SOS cancellation/duplicate protection, stronger safety recipient authorization, routing geometry/cache validation, diagnostics export and data-quality polish |
| **0.6.0** | Public beta hardening: SOS countdown/restart consistency, recipient revalidation, Valhalla units/geometry fixes, routing SSRF/cache controls, compact Safety/Trips controls and diagnostics export |
| **0.6.1** | Intelligent map marker collision avoidance: rank-based label placement, connector lines to true GPS anchors, co-located member offsets, edge clamping and in-place marker updates |
| **0.6.2** | Documentation and publication hygiene: unauthorized reference images removed, text-only README, historical audit and automated release guards |
| 0.4.0 | Superseded by the v0.5.0 Family Intelligence & Safety update |
| 0.6.x | Optional OwnTracks integration, offline recovery where supported, further analytics/performance work |
| 0.9.0 | Security audit, performance, accessibility, physical Android/iOS testing |
| 1.0.0 | Stable release, complete docs, HACS default catalog submission |

---

## Known limitations (v0.6.2)

- SOS and voluntary check-ins are implemented for enrolled safety contacts. Automatic crash detection and automatic emergency-services contact are not implemented.
- Notification “sent” means Home Assistant accepted the service call. It does not prove lock-screen display or device delivery.
- Native Companion push reliability depends on Android/iOS settings, Home Assistant push infrastructure and device connectivity.
- Deep-link behaviour is platform- and version-dependent and has not been physically validated for every Android/iOS release.
- Optional OSRM/Valhalla road routing exists but is disabled by default and depends on an administrator-provided server. ETA, traffic and reverse geocoding are not implemented; address labels come only from the Companion Geocoded Location sensor.
- Trip history depends on Home Assistant Recorder. If the tracker is excluded from Recorder, history was purged, or Recorder is unavailable, the panel says so and only shows integration-owned trip summaries that still exist.
- Detected trips depend on GPS cadence and the configured thresholds. Short trips below the minimum distance/duration are ignored, and long GPS gaps split or end trips rather than being filled in.
- Partial routes intentionally show dashed bridges between recorded points. Those bridges are estimates, not recorded coordinates or road-snapped paths.
- Tracking diagnostics depend on Recorder for the last-hour cadence and rejection counts. Without Recorder they report availability and current sensor state only.
- Historical addresses come only from historical Companion Geocoded Location states. Current addresses are never applied to past trips.
- Deleting integration-owned trip records does not delete Home Assistant Recorder history.
- Non-admin viewer access is still all-or-nothing for live snapshots; trip history adds a separate per-member permission layer.
- Structured city/region/country fields depend on the attributes provided by the Companion app and the device OS.
- If the Geocoded Location sensor is disabled or lacks structured attributes, xLab falls back to the sensor state or shows “Location name unavailable”.
- Request Location Update is best-effort: Android/iOS may delay or ignore it, especially in the background.
- Scheduled alerts are evaluated in the Home Assistant timezone. A device that is offline during the scheduled check may receive the notification after reconnecting only if the rule is still within its lateness/window limits.
- Alert, place, Safety Center and export configuration are administrator-only. Viewers remain deny-by-default for alert history, safety history, recipient selection and exports.
- Actionable Companion notification support depends on platform/version and has not been physically validated on every Android/iOS release.
- Safety acknowledgments from notification actions require the acting device to belong to an authorized safety contact.
- Automatic crash detection is unsupported and disabled.
- Routing quality depends entirely on the administrator-provided OSRM/Valhalla server.
- Trip playback interpolates no coordinates: it steps through recorded route points only.
- Schedules are evaluated in the Home Assistant timezone; timezone-daylight-saving changes are handled through Home Assistant utilities but have not been exhaustively validated on every platform.
- External OpenFreeMap or self-hosted tile requests require explicit consent and may reveal the viewed map area to the provider. OpenFreeMap sees the requested vector tiles/viewport, but xLab never sends family names, device IDs or GPS history to the provider.
- No crash detection; the UI explicitly marks it unsupported.
- No physical Android or iOS device testing has been performed for this release. Automated layout and build tests run, but real-device WebView behaviour should be validated by users.
- Movement classification cannot be perfect when the Companion activity sensor is missing or wrong. Conflicting or sparse evidence produces **Unknown** or **Estimated driving** rather than a confident label.
- No end-to-end encryption.
- Home Assistant’s Recorder may already retain device tracker history outside this integration’s control.
- External map tiles are optional and subject to the provider’s terms and attribution requirements.

---

## License

GNU General Public License v3.0 or later. See [LICENSE](LICENSE).

xLab Family Locator is an independent open-source project. It is not affiliated with, endorsed by, or sponsored by Life360, Google, MapLibre, OpenFreeMap, OpenMapTiles, OpenStreetMap, or the Home Assistant project.
