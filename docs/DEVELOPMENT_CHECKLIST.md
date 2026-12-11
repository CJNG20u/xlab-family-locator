# v0.5.0 Development Checklist

## Phase 1 — v0.3.1 bug fixes
- [x] Distinct GPS fixes required for geofence dwell samples.
- [x] Timer/battery/unrelated updates cannot count as new fixes.
- [x] Missing GPS accuracy handled conservatively.
- [x] Independent per-place geofence membership.
- [x] Scheduled alerts use per-place membership and deadline evidence.
- [x] Live rule, recipient, consent and sharing rechecks before delivery.
- [x] Concurrent rule evaluation serialized.
- [x] Regression tests for recovery, overlap, dwell, scheduled evidence and authorization.

## Phase 2 — Companion and live tracking
- [x] Companion capability matrix and missing-sensor diagnostics.
- [x] Platform-specific Android/iOS guidance.
- [x] Notification target troubleshooting reasons.
- [x] Direction arrows and fullscreen map.
- [x] Existing follow/fit/focus behavior preserved.

## Phase 3 — Trips and routing
- [x] Stop duration and interrupted-trip indicators.
- [x] Trip playback with recorded points only.
- [x] Playback speed and timeline scrubbing.
- [x] Individual and visible-trip deletion.
- [x] Authorized CSV and GPX exports.
- [x] Optional OSRM/Valhalla provider with explicit consent, cache, rate limit and timeout.
- [x] Estimated road route rendered distinctly from recorded GPS.
- [x] Speed and impossible-value sanitization.
- [ ] Full map matching for sparse GPS points (not implemented).

## Phase 4 — Places and alerts 2.0
- [x] Existing native zones/custom places preserved.
- [x] Map pin editing, radius/icon/description and deletion.
- [x] Occupants and associated alerts in Places.
- [x] Additional alert types: battery recovered, charging, speed, extended stay, trip start/end.
- [x] Quiet hours not implemented as a separate rule field; active time windows cover this behavior.
- [x] Notification templates are fixed/localized strings, not user-authored templates.
- [ ] Per-rule dwell/quiet-hours fields (global/active-window equivalents implemented).

## Phase 5 — Safety
- [x] Opt-in Safety Center.
- [x] Manual SOS with explicit confirmation.
- [x] Voluntary check-ins.
- [x] Authorized contact notifications.
- [x] Actionable acknowledgment with event/device validation.
- [x] Cancel/resolve and local bounded history.
- [x] No automatic emergency-service contact.
- [x] Crash detection explicitly unsupported.

## Phase 6 — Dashboard, settings and localization
- [x] Overview summary cards.
- [x] Existing member cards retained.
- [x] Existing settings retained; routing/alert controls in the options flow.
- [x] English/Spanish configuration strings.
- [ ] Full panel UI string extraction for additional languages.
- [ ] Reorganized settings section headings.

## Phase 7 — Security and release
- [x] Server-side authorization for new commands.
- [x] Safety/action replay prevention.
- [x] Numeric, coordinate, radius and schedule validation.
- [x] Routing consent and URL validation.
- [x] Bounded safety/alert/trip data and cache.
- [x] Existing data compatibility; additive stores/schema.
- [x] Backend/frontend tests, HACS, Hassfest and artifact validation.
- [x] Version 0.5.0 release.
- [x] v0.5.1 SOS cancellation window, duplicate protection and restart recovery.
- [x] v0.5.1 recipient-device acknowledgment validation.
- [x] v0.5.1 routing decoder/cache/response validation.
- [x] v0.5.1 compact Safety/Trips mobile polish and diagnostics export.
- [x] v0.6.0 SOS countdown preservation, sender/recipient revalidation during dispatch and expired-event recovery.
- [x] v0.6.0 Valhalla units/geometry fixtures and routing cache/SSRF hardening.
- [x] v0.6.1 map marker collision avoidance, connector lines and co-located member offsets.
- [x] v0.6.2 unauthorized reference-image removal, text-only README and automated release guard.
- [ ] Participant-user-linked authorization (deferred; administrator-only in public beta).
