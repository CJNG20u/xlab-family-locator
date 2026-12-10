# Changelog

All notable changes to xLab Family Locator are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project follows [Semantic Versioning](https://semver.org/).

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
- Automated backend tests (32) and frontend tests (17), plus production bundle checks for mock-data isolation and local assets.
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

## [0.0.0] - Preserved prototype

- AI Studio React + Tailwind + MapLibre frontend prototype preserved in Git history under the `ai-studio-prototype` tag.
- Prototype data was fictional demonstration data and is not part of the production integration.
