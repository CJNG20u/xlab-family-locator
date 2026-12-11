# Changelog

All notable changes to xLab Family Locator are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project follows [Semantic Versioning](https://semver.org/).

## [0.6.2] - 2026-12-10

### Removed

- Removed the unauthorized private reference image set from repository documentation.
- Removed all README image embeds and the misleading claim that the images were an xLab prototype.
- Removed the README pointer to the historical prototype tag.

### Changed

- README is now text-only and documents only implemented features, including optional routing and manual SOS limitations.
- Corrected stale statements about routing, ETA, reverse geocoding, crash detection and emergency-services contact.
- Added a permanent AGENTS.md rule prohibiting publication of private design references, third-party screenshots and personal information.
- Extended contributor and security guidance for screenshot approval and redaction.
- Version bumped to 0.6.2.

### Security

- Added automated release validation that rejects known reference-image SHA-256 hashes, source filenames and publication paths.
- Release workflow now validates the packaged ZIP and rejects any image outside the original integration brand assets.

### Tests

- Existing backend and frontend suites remain green.

## [0.6.1] - 2026-12-10

### Added

- Screen-space collision management for map markers with reusable placement scoring.
- Place and member labels automatically reposition above, below, left or right of overlapping avatars.
- Subtle connector lines link displaced labels and visually offset avatars back to their true GPS anchor.
- Shared-location family members receive deterministic radial offsets with tether lines while geographic anchors remain unchanged.
- Marker labels avoid map controls, trip endpoints and playback markers.

### Fixed

- Place labels are no longer hidden underneath member avatars inside zones and saved places.
- Labels remain inside the viewport near screen edges on narrow mobile widths.
- Marker DOM is updated in place instead of being rebuilt on every location update, removing flicker.
- Label positions recompute on pan, zoom, rotate, resize, idle and live location updates.

### Tests

- Collision layout tests cover overlapping member/place labels, four members sharing one coordinate, 320px viewport edge clamping and dynamic zoom changes.

## [0.6.0] - 2026-12-10

### Added

- Server-side SOS cancellation countdown with pending-event persistence and preserved remaining time after restart.
- Pending-event recovery notes when the cancellation window expired while Home Assistant was offline.
- Compact Safety contact cards with avatars, availability and explicit selection state.
- Safety test notification action with service acceptance/failure reporting.
- Diagnostics export containing version/platform/capability/health data only.
- Trip playback sticky bar with play/pause, timeline, speed and exit controls.
- Compact Trips Export selector and overflow deletion menu.
- Trip summary recorded/estimated/unavailable distance breakdown.
- Optional routing result units-aware parsing for OSRM and Valhalla.

### Fixed

- Sender consent and recipient authorization are rechecked before every safety notification invocation.
- Delivery stops after sender/recipient revocation or contact removal.
- Safety acknowledgments require the original recipient device and current authorization; replay and closed events are rejected.
- SOS cancellation/dispatch races are serialized; cancellation stops remaining sends.
- Duplicate pending/active SOS submissions are rejected.
- Pending SOS dispatch tasks and dispatch locks are cleaned up on completion/unload.
- Valhalla distance now respects the provider-declared miles/kilometers output instead of applying an incorrect fixed conversion.
- Valhalla geometry uses the encoded shape, rejects malformed polylines and validates all coordinates.
- Routing cache is bounded/expired and concurrent requests are capped.
- Geofence dwell counts only distinct GPS timestamps.
- Scheduled alerts use independent place membership and deadline evidence.
- Trip summary no longer shows "Distance unavailable" when available estimated distances exist.
- Data quality distinguishes temporal coverage, sample interval, route confidence and GPS gaps.

### Changed

- Safety Center mobile layout is more compact; detailed limitations are expandable.
- Red is reserved for emergency/critical actions.
- Trips header controls are compact and export/delete actions are consolidated.
- Version bumped to 0.6.0 public beta.

### Security

- SOS dispatch revalidates live sender/recipient consent and current safety-contact membership.
- Notification actions are bound to the original event recipient device.
- Routing validates URLs, response units, geometry and measurements; SSRF-sensitive credentials are rejected.
- Diagnostics exports exclude coordinates, addresses, tokens, credentials and notification content.
- Participant-specific authorization remains administrator-only and is not exposed as an insecure partial feature.

### Tests

- Backend: 160 tests, including SOS pending/cancel/restart expiry, recipient and sender revocation during dispatch, unauthorized/replayed acknowledgments, Valhalla miles/kilometers fixtures, malformed routing values, bounded cache behavior, distinct GPS dwell and trip aggregation.
- Frontend: 33 tests, including compact Safety/Trips controls, alert/place flows, playback and map rendering.

## [0.5.1] - 2026-12-10

### Fixed

- Safety Center now rechecks sender consent, current contact authorization and recipient membership immediately before dispatch.
- Contacts removed during dispatch are skipped; pending deliveries stop on authorization changes.
- Safety acknowledgment requires an authorized original recipient device for the specific event, preventing cross-member and replay acknowledgment.
- SOS has a server-side cancellation window, duplicate active/pending SOS prevention and restart recovery for pending events.
- Safety status distinguishes pending, cancelled, service-accepted, failed, acknowledged and resolved states.
- Safety test notifications are supported with service acceptance/ failure feedback.
- Safety contacts cannot be the participating sender; self-contact selection is prevented in the UI and sender is excluded server-side.
- Geofence dwell requires distinct GPS timestamps; timers, battery and unrelated updates cannot count as fresh samples.
- Missing accuracy is handled conservatively and stale GPS resets dwell candidates.
- Scheduled alerts use per-place membership and deadline evidence rather than a single zone ID.
- Trip summary aggregates recorded, estimated and unavailable-distance counts and labels estimated totals with `~`.
- Trip data-quality display separates temporal coverage, sample count, average interval, route confidence and GPS gaps.
- Valhalla route geometry now decodes the actual encoded shape; distance units and coordinate validity are checked.
- Routing caches are bounded/expired and routing requests are concurrency-limited and validated.
- Map marker labels are width-limited to reduce collisions.

### Changed

- Safety Center is more compact on mobile, with collapsible safety details, compact contact cards and red reserved for emergency/critical actions.
- Emergency contacts show avatar, availability and explicit checkmark selection.
- Trips header uses a single Export selector and overflow menu; playback controls are available in a compact sticky bar.
- Diagnostics export added for administrators containing version/platform/capability/health data only.
- Version bumped to 0.5.1.

### Security

- Safety Center, diagnostics export and safety history remain administrator-only.
- Safety notification actions require a valid open event and an authorized original recipient device.
- Routing endpoints reject credentialed/invalid URLs and malformed response geometry.
- No raw coordinates or detailed addresses are included in safety notifications by default.
- Existing authentication and AMOLED frontend are preserved.

### Tests

- Backend: 156 tests, including SOS cancellation, duplicate SOS, restart recovery, recipient removal during dispatch, consent revocation, acknowledgment replay/authorization, routing geometry/cache validation, trip aggregation, distinct GPS dwell samples and scheduled evidence.
- Frontend: 33 tests, including compact Safety Center, alert/place flows, trip playback/selection and map rendering.

## [0.5.0] - 2026-12-10

### Added

- Safety Center with manual SOS, voluntary check-ins, acknowledgment, cancellation, resolution and bounded local safety history.
- Actionable Companion notification actions for safety acknowledgments, validated against authorized safety-contact devices and event IDs.
- Trip playback with speed controls and timeline scrubber using recorded points only.
- Individual and visible-trip deletion.
- Local CSV and GPX trip exports with authorization checks; no automatic uploads.
- Optional OSRM and Valhalla routing providers with explicit consent, caching, rate limiting, timeouts and distinct estimated-route map styling.
- Companion capability diagnostics: platform, sensors, missing capabilities, notification availability, freshness and actionable Android/iOS guidance.
- Movement direction arrows, fullscreen map overlay and compact family summary cards.
- Additional alert types: battery recovered, charging started/stopped, speed threshold, extended stay, trip started and trip completed.
- Safety and crash-detection limitations documented in-app.

### Fixed

- Geofence dwell samples now require distinct GPS timestamps; timer, battery and unrelated updates cannot count as new fixes.
- Missing GPS accuracy is handled conservatively.
- Geofence membership remains independent per overlapping place, including scheduled alerts.
- Scheduled alerts use per-place membership, actual deadline evidence and reload/downtime safeguards.
- Alert sends re-read the current rule, current recipients, current consent and current sharing immediately before delivery.
- Concurrent rule evaluation is serialized to prevent duplicate notifications.
- Safety Center opt-in, contacts, consent and administrator-only authorization are enforced server-side.

### Changed

- Version bumped to 0.5.0.
- Production frontend retains the AMOLED design and existing navigation.
- Settings continue to use the integration options flow for privacy, map, routing, alert and history configuration.
- Existing members, settings, trips, places and alerts remain compatible.

### Security

- Safety Center, exports, trip deletion and configuration remain administrator-only.
- Routing requires explicit administrator consent before coordinates leave Home Assistant.
- Safety notification actions require an authorized contact device and valid event.
- Safety history stores labels/ages/battery but not raw coordinates.

### Tests

- Backend: 151 tests, including geofence distinct-fix deduplication, overlapping membership, stale dwell reset, scheduled evidence and reload safety, mid-delivery authorization changes, concurrent rule serialization, safety SOS/check-ins/ack replay, safety authorization, exports and routing/provider failures.
- Frontend: 33 tests, including safety and alert flows, trip playback/selection, map rendering and existing screen behavior.

## [0.3.1] - 2026-12-10

### Fixed

- Location-unavailable rules now reset their per-rule active state after recovery, so a later loss can trigger again.
- Stale-location duration is calculated from the actual last GPS update rather than the first moment staleness was observed.
- Location-restored rules now arm and fire independently of location-unavailable rules.
- Paused rules and cooldowns no longer leave threshold state permanently stuck.
- Geofence membership is tracked independently for every native zone and custom place. Entering a smaller overlapping place no longer produces a false departure from a larger place.
- Boundary hysteresis now uses separate inside/outside thresholds with a place-radius exit buffer.
- Geofence transitions require at least two fresh fixes plus dwell time; stale GPS during a dwell period resets the candidate.
- Confirmed geofence membership is baselined after restart/reload to prevent false arrival storms.
- Notification delivery re-reads live member and recipient consent/sharing immediately before every send, including test notifications.
- Pending recipient deliveries stop when participant consent or sharing is revoked mid-delivery.
- Notification target discovery returns a clear troubleshooting reason when no official Companion notify target is available.
- Server-side validation rejects NaN, infinity, invalid coordinates, out-of-range radius, non-integer battery thresholds, invalid cooldowns/grace periods and malformed schedule times.
- Scheduled alerts wait briefly for a fresh fix before declaring an unconfirmed stale result.
- Scheduled alerts reloaded after the scheduled time report that the event could not be confirmed instead of claiming a missed arrival/departure.
- Alert UI now reports test-notification failures with reasons, keeps status per rule and asks for confirmation before clearing history.

### Changed

- Version bumped to 0.3.1.
- Alert documents and security notes now describe per-place membership, recovery rearming and immediate pre-delivery checks.

### Tests

- Backend: 136 tests, including repeated location loss/recovery, independent restored rules, true stale thresholds, overlapping geofences, stale GPS during dwell, mid-delivery consent revocation, unauthorized recipients, invalid numeric inputs, scheduled deduplication, reload-after-schedule safety and restart baselining.
- Frontend: 33 tests, including the functional alert/place screens and existing trip/map behavior.

## [0.3.0] - 2026-12-10

### Added

- Event-driven smart alert engine with arrival, departure, scheduled arrival, scheduled departure, low battery, stale/unavailable location and location-restored alert types.
- Alert rules with names, member, place, weekdays, optional active time windows, grace periods, cooldown, exception dates, recipients, pause state and last-triggered timestamps.
- Native Companion notification delivery through official enrolled notify targets only.
- Best-effort notification test action with requested/sent-to-service/partial/failed history results.
- Local bounded alert history with retention, clear action and administrator-only access.
- Integration-owned custom saved places with map pin, radius presets/custom radius, icon, description, edit and delete.
- Native HA zones displayed read-only with members currently inside and associated alert counts.
- Alert creation directly from a saved place.
- Geofence hysteresis with dwell time, accuracy checks, overlapping-zone smallest-match handling, duplicate-event protection and restart baselining.
- Scheduled alerts using the Home Assistant timezone, weekdays, exceptions, grace periods and midnight-crossing windows.
- Low-battery threshold crossing with charging awareness and recovery reset.
- Location-health alerts that distinguish stale updates from unavailable trackers and never claim a phone is powered off or offline.
- Notification privacy option to hide place names while never exposing coordinates or full addresses.
- Alert/place options for dwell time, accuracy, history retention and notification place names.

### Changed

- Alerts and Places tabs are now functional and preserve the existing AMOLED layout.
- Map now displays native zones and custom places together, with custom place icons and distinct cards.
- Custom place editing uses map pin selection.
- Trip summary now aggregates recorded, estimated and partial total distances instead of showing “Distance unavailable” when individual trips have estimates.
- Speed readings are sanitized for negative, impossible or stale values before movement classification.
- Mobile map attribution is larger, wraps instead of truncating and remains separated from the route legend.
- Version bumped to 0.3.0.

### Security

- Alert configuration, places, history, tests and recipient selection are administrator-only and deny-by-default.
- Alert creation validates participant existence, consent, place ownership and enrolled recipients server-side.
- Consent and sharing are rechecked immediately before each notification; revoked participants do not receive alerts.
- Notification recipients are resolved server-side to official Companion targets; arbitrary notify service names are rejected.
- Notification messages never include GPS coordinates or full street addresses.
- Removing a member removes their rules and recipient references. Removing a custom place removes dependent rules.
- Alert history is local, bounded and cleared without touching Home Assistant Recorder.

### Tests

- Backend: 126 tests, including arrival/departure hysteresis, boundary drift, stale/unavailable handling, overlapping zones, battery crossing/recovery/charging, cooldowns, notification failures, consent revocation, restart baselining, scheduled weekly/timezone/midnight behavior, custom place persistence, alert validation, authorization, history and trip distance aggregation.
- Frontend: 33 tests, including functional Alerts and Places screens, editor opening, notification test feedback, map pick mode, trip route selection, sparse warnings and map rendering.

## [0.2.4] - 2026-12-10

### Root cause

A confirmed car trip was labelled cycling because movement classification checked activity values first and immediately returned the dominant activity. The activity sensor reported cycling (a known slow-traffic misclassification), and the classifier never considered the conflicting native speed evidence. Average speed also looked bicycle-like in traffic, and one 38 mph peak alone was not used safely.

Separately, “100% completeness” was temporal coverage only: four points over fifteen minutes can cover the elapsed interval while still being far too sparse to describe the route accurately. The legend also lived inside the map overlay, where it could collide with provider attribution on narrow screens.

### Fixed

- Movement classification is now evidence-weighted:
  - Fresh, confident automotive activity is driving, including slow traffic.
  - Cycling/walking activity that conflicts with a sustained car-like native speed profile becomes **Estimated driving**, not cycling.
  - Low-confidence or stale activity is down-weighted.
  - Moderate speed without reliable activity stays **Unknown** instead of defaulting to cycling.
  - A single maximum speed value cannot classify driving on its own.
- Added conflict sources (`speed_activity_conflict`, `conflicting_evidence`) and UI wording so estimated driving is explicit rather than presented as a measured activity label.
- Added temporal coverage, average sample interval, sampling density, route confidence percentage, route confidence level and sparse-GPS flags.
- Four points over fifteen minutes now produce a **Sparse GPS** warning and low route confidence even at 100% temporal coverage.
- Trip cards display route confidence and explain that distance/movement between sparse points is estimated.
- Verified historical trip selection sends the selected route to the map and refits bounds. Active snapshot trips are merged into the open history list for ongoing updates.
- Moved the route legend out of the map overlay into the trip panel, separating it from MapLibre/provider attribution on mobile.

### Tests

- Backend: 101 tests, including slow-traffic car activity, sparse car trips without activity, conflicting cycling activity versus 38 mph speed, cycling/driving differentiation, missing activity, low-confidence activity, route-confidence thresholds and sparse warnings.
- Frontend: 31 tests, including historical trip selection, map route rendering, sparse route points/gaps and diagnostics.

## [0.2.3] - 2026-12-10

### Root cause

Real-world trips showed 15 minutes, four GPS points, zero distance, missing average speed, zero completeness and no route. The primary cause was **not** just sparse Companion updates:

1. Tracker history used `state_changes_during_period`, which excludes attribute-only state updates. Companion `device_tracker` entities commonly keep the same `home`/`not_home` state while latitude/longitude attributes change, so most GPS fixes were never retrieved.
2. The trip engine built distance only from route segments requiring at least two points inside a five-minute visual gap window. Sparse but valid points were split into singleton groups, then discarded, producing zero distance, zero completeness and no route.
3. A single reported speed sample could create a trip even when measured displacement was zero, while average speed was rendered as `0` instead of unavailable.
4. Historical addresses were only searched backwards from a GPS timestamp. Companion Geocoded Location updates that arrived shortly after the tracker fix were ignored, leaving “Recorded location”.

### Fixed

- Tracker history now uses the supported all-state Recorder API (`get_significant_states` with significant-changes-only disabled), so attribute-only latitude/longitude updates are retained.
- Histories are chunked into bounded seven-day windows, capped at the maximum sample count and executed through the Recorder executor.
- Sparse GPS points are preserved. Continuous recorded distance is separated from uncertain distance across GPS gaps; estimated totals are labelled partial instead of being reported as recorded roads.
- Route points are retained independently of solid segments, so individual GPS points remain visible when a continuous line cannot be drawn.
- GPS gap bridges are emitted explicitly and rendered as dashed connections.
- Sample coverage now measures intervals within the configured maximum sample gap, not the narrower visual route-gap threshold.
- Distance and average speed become unavailable when fewer than two distinct points exist. A zero-distance trip is no longer created by one speed sample.
- Movement classification requires corroborating speed samples or activity; a single speed value never classifies a trip as driving.
- Historical geocoded addresses are matched in either direction around each GPS timestamp, with location-proximity validation. Current addresses are still never substituted for past trips.
- Map shows recorded segments, individual GPS points, dashed gap bridges and start/end markers; start/end fitting uses the full route point set.
- Map legend moved clear of provider attribution and now documents GPS points.
- Trip cards show **Distance unavailable**, **Speed unavailable**, **Insufficient GPS data** and **Partial route** instead of misleading zeros.

### Security

- An explicit per-member history user restriction now always overrides general viewer history visibility.
- History authorization is re-checked after every asynchronous Recorder query and after cache retrieval before results are returned.
- All-member history results are re-checked after the full query loop.
- History cache entries are isolated by authorization context and invalidated on member, sharing, options or purge changes.
- Diagnostics are administrator-only and contain no coordinates, addresses or raw history.

### Added

- Admin-only `members/diagnostics` WebSocket command and Settings diagnostics UI showing last GPS update, accuracy, accepted/raw updates in the last hour, average interval, sensor availability, Recorder availability, accepted/rejected counts and rejection reasons.
- Optional active-trip native location refresh, off by default, using the existing Companion request channel at most every 15 minutes and within the existing 5/hour limit.
- English and Spanish option label for active-trip refresh.
- Android high-accuracy/background guidance and iOS background-location limitations in the documentation.

### Tests

- Backend: 93 tests, including sparse four-point trips, all-state Recorder retrieval, partial distance, unavailable distance/speed, coverage, historical address timing, attribute-only tracker updates, explicit permission precedence, query-time revocation, cache isolation, diagnostics privacy and existing discovery/map behavior.
- Frontend: 30 tests, including diagnostics rendering, WS diagnostics commands, trip history with new statistics, map route points and single attribution.

## [0.2.2] - 2026-12-10

### Fixed

- Sorted manifest keys for Hassfest validation.
- Version bumped to 0.2.2. No runtime behavior changed.

## [0.2.1] - 2026-12-10

### Fixed

- Declared the optional `recorder` component in `after_dependencies` so Hassfest validates the integration correctly.
- Version bumped to 0.2.1. No runtime trip behavior changed from 0.2.0.

## [0.2.0] - 2026-12-10

### Added

- Recorder-based **Trip Intelligence**: automatic trip detection with configurable minimum distance, minimum movement duration, stationary duration, maximum GPS accuracy and maximum sample gap.
- Trip statistics: start/end time and place, duration, recorded distance, average/max speed with source labels, recorded GPS point count and data-completeness percentage.
- Historical recorded routes on the map, using only real Recorder GPS points. Recorder gaps split segments and are bridged with a labelled dashed line that never counts as recorded distance.
- Live **Trips** screen with date-range and member filters, pagination, trip detail expansion, route focus and honest Recorder availability messages.
- Live **Live Drive** active-trip card and recorded route, including active-trip duration, distance and GPS completeness.
- Per-member trip-history permissions: administrator-only by default, optional viewer visibility, per-member sharing pause and optional restriction to one Home Assistant user.
- Integration-owned trip record store with configurable retention (30/90/180/365 days), member purge and configuration-entry removal cleanup.
- `trips/query`, `trips/purge` and `users/list` authenticated WebSocket commands.
- English and Spanish option labels for trip thresholds, retention and visibility.

### Changed

- Trip history reads history exclusively through supported Home Assistant Recorder APIs. No SQL is executed and no continuous GPS history database is created.
- Historical queries are bounded to 365 days and a maximum sample count, executed in the Recorder executor, briefly cached and paginated.
- Historical start/end labels use historical zone or historical Companion Geocoded Location states; current addresses are never applied to past trips.
- Trip movement type prefers a real activity sensor and labels GPS-speed estimates explicitly. Live activity badges remain sensor-only.
- Deleting integration-owned trip records explicitly does not purge Home Assistant Recorder history.
- Trips and Live Drive are now functional screens; Alerts, Places editing, Safety/SOS and routing/ETA remain visibly planned and disabled.
- Duplicate OpenFreeMap credits were removed by relying on one compact MapLibre attribution control fed by TileJSON/source attribution.
- Version bumped to 0.2.0.

### Security

- Trip-history queries enforce server-side per-member authorization and fail closed after unload.
- Trip history is never exposed before a member’s enrollment timestamp.
- Viewers cannot purge trip records, change permissions or query members whose history sharing is paused.
- GPS samples are validated and clamped; invalid coordinates, impossible speeds and inaccurate fixes are rejected.
- Historical route gaps are never presented as recorded paths.
- No new external services, telemetry, analytics or tracking were added.

### Tests

- Backend: 82 tests, including trip detection thresholds, active/completed trips, GPS gaps, invalid samples, historical address handling, Recorder unavailability, trip-store retention and purge, and history authorization/revocation.
- Frontend: 28 tests, including trip history rendering, WS history commands, route-gap map lifecycle and single-attribution behavior.

## [0.1.3] - 2026-12-10

### Added

- Structured Companion **Geocoded Location** parsing for street, city, state/region and country.
- Automatic Geocoded Location sensor discovery for existing enrolled native devices, including members enrolled before the sensor was enabled.
- Location label priority: named HA zone first, then city/state/country, then street as secondary text, otherwise “Location name unavailable”.
- Stale-address protection: old addresses or addresses whose `Location` coordinates no longer match the tracker are hidden.
- In-app instructions for enabling the Companion Geocoded Location sensor.
- Higher-contrast map labels for OpenFreeMap Dark and Light.
- Single combined OpenStreetMap + OpenMapTiles + OpenFreeMap attribution line.
- Dynamic overview map expansion and closer fit-family zoom for one or two members.

### Changed

- Activity badges now render only from a real Companion activity sensor. Speed is never used to infer driving/walking/stationary.
- Unknown activity no longer produces a prominent yellow “Unknown” label.
- Existing auto-discovered Geocoded Location sensors are included in the state subscription, so address changes update the panel immediately.
- Version bumped to 0.1.3.

### Security

- Address data stays inside Home Assistant; no external geocoding API is used.
- No addresses are sent to OpenFreeMap.
- A stale or coordinate-mismatched address is never presented as current.
- Existing map consent, authorization controls and native device discovery are preserved.

## [0.1.2] - 2026-12-10

### Added

- OpenFreeMap Dark (`https://tiles.openfreemap.org/styles/dark`) and OpenFreeMap Light (`https://tiles.openfreemap.org/styles/liberty`) vector map styles for MapLibre GL JS.
- Explicit OpenStreetMap, OpenMapTiles and OpenFreeMap attribution.
- Clear map-load failure overlay with **Retry** and **Use Offline AMOLED** actions.
- Provider verification script (`scripts/verify_openfreemap.py`) for both styles, TileJSON and a real vector tile.
- Map source selection for OpenFreeMap Dark, OpenFreeMap Light, self-hosted XYZ tiles and Offline AMOLED.

### Changed

- Retired the CARTO raster provider because real-world v0.1.1 testing returned “API KEY REQUIRED”.
- Existing `carto_dark` configurations migrate to `openfreemap_dark` automatically. Their old tile consent is revoked and must be renewed explicitly.
- Map source labels, setup flow, options flow, settings screen, translations and documentation now use OpenFreeMap.
- Version bumped to 0.1.2.

### Security

- OpenFreeMap requires no API key, account, subscription or paid plan.
- External map tiles still require explicit consent.
- No family names, device IDs, GPS coordinates or GPS history are sent to the map provider; only viewport/tile requests are made.
- Map source changes remain administrator-only.
- A failed map provider never silently leaves a broken map; the user can retry or switch to offline AMOLED.

## [0.1.1] - 2026-12-10

### Added

- Optional **CARTO Dark Matter** real street map with roads, street names, buildings, parks, highways and landmarks.
- Explicit `external_tiles_consent` gate before any external or self-hosted map tile request. Offline AMOLED remains the default.
- Self-hosted XYZ raster tile support with provider attribution.
- Map tile failure notice that keeps real markers visible.
- Native Home Assistant `mobile_app` device discovery grouped by device registry ID.
- Automatic discovery and auto-mapping of GPS, battery, charging, activity, speed and Companion geocoded-location sensors.
- Compact native Companion device picker in the enrollment workflow; third-party trackers are not required.
- Optional **Request Location Update** action using the Companion `request_location_update` notification command.
- Server-side location-request rate limiting (60-second minimum, maximum 5 per hour).
- Readable address labels from the Companion geocoded-location sensor.
- Home Assistant unit-system default with manual metric/imperial override.
- Improved map fit-family/zoom behavior and mobile map/overview proportions.
- Request-update controls on stale member cards and the Live Drive screen.
- Header emergency entry renamed to **Safety** to avoid implying SOS is implemented.

### Changed

- State-change subscription debounce reduced from 750 ms to 250 ms for faster marker updates.
- Existing v0.1.0 members and settings remain compatible. Old members without `device_id`/`address_entity_id` load unchanged.
- Prior explicit non-AMOLED map selection is migrated as consent during upgrade.
- Frontend and backend test suites expanded for native device grouping, consent enforcement, rate limiting, unit defaults and address labels.

### Security

- Map source changes require administrator access.
- Map tile requests never occur before explicit consent.
- Location update requests require administrator access and are rate-limited.
- No GPS coordinates are sent to geocoding/routing providers.
- No simulated location request result or fresh GPS fix is generated.

## [0.1.0] - 2026-12-10

### Added

- Native Home Assistant custom integration `xlab_family_locator` for HACS custom-repository installation.
- Graphical config flow and options flow with English and Spanish translations.
- Native sidebar panel built with Lit + TypeScript, registered through `panel_custom`.
- Preserved AMOLED interface and all seven screen layouts: Overview, Live Drive, Trips, Alerts, Places, Safety and Settings.
- Consent-based participant enrollment; no automatic device enrollment.
- Person / device tracker entity mapping plus optional battery, charging, activity and speed sensors.
- Real-time family map with MapLibre GL JS, locally bundled worker, real HA zones, GPS accuracy circles, stale indicators, fit-family and follow-person modes.
- Real battery, charging, activity and speed display with explicit “not mapped” states.
- Honest freshness model: live, stale, unavailable, unknown and sharing paused are distinct states.
- Sharing pause/resume and member removal with stored mapping deletion.
- Server-side authorization on every WebSocket command.
- Connection-scoped WebSocket subscriptions with permission re-checks and revocation.
- Local `Store` persistence for enrollment, consent and display settings only; no live GPS persistence.
- Local map sources: AMOLED canvas, optional CARTO dark raster, optional self-hosted raster tiles.
- Mobile bottom navigation with safe-area support and a narrow-mode Home Assistant sidebar button.
- Hassfest, HACS, Python, frontend and release-artifact GitHub Actions workflows.
- Automated backend tests (34) and frontend tests (17), plus production bundle checks for mock-data isolation and local assets.
- Brand icon, SECURITY.md, CONTRIBUTING.md, AGENTS.md and release verification script.

### Security

- Location snapshots are administrator-only by default.
- Non-admin viewing requires an explicit administrator opt-in.
- No unrestricted event-bus broadcast of GPS data.
- No unauthenticated location endpoint.
- No GPS coordinates or credentials in logs.
- No end-to-end encryption claim.
- Documentation of Home Assistant administrator and Recorder limitations.
- Pausing sharing is documented as integration-level, not as disabling Companion collection.

### Known limitations

- Trip history, routes, statistics, geofencing, alerts, notifications, saved-place editing and SOS are **not implemented** in 0.1.0 and are marked planned in the UI.
- No routing, ETA, traffic or reverse geocoding.
- No crash detection.
- No physical Android/iOS device testing was performed for this release.
- Non-admin viewer access is all-or-nothing for the whole family snapshot.
- No per-member viewer permissions.

## [0.0.0] - Preserved historical prototype

- Early React + Tailwind + MapLibre frontend prototype retained in repository history only and not shipped.
- Prototype data was fictional demonstration data and is not part of the production integration.
