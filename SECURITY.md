# Security Policy

xLab Family Locator handles sensitive family location data. Security reports are taken seriously.

## Supported versions

| Version | Supported |
| :--- | :--- |
| 0.6.x | ✅ Security fixes |
| 0.5.x | ✅ Security fixes |
| 0.3.x | ✅ Security fixes |
| 0.2.x | ✅ Security fixes |
| 0.1.x | ✅ Security fixes |
| < 0.1.0 | ❌ Prototype only, not supported |

The project is pre-1.0. Security fixes may be released as patch versions.

## Reporting a vulnerability

**Do not open a public issue for a security vulnerability.**

Use GitHub private vulnerability reporting:

<https://github.com/CJNG20u/xlab-family-locator/security/advisories/new>

Please include:

- Affected version and Home Assistant version.
- A clear description of the vulnerability and impact.
- Reproduction steps or a minimal proof of concept.
- Whether the issue requires admin access, a specific HA user role, or a particular configuration.
- Any suggested mitigation.

Do not include real family locations, phone numbers, access tokens or screenshots containing personal data. Use synthetic data. Never submit private design references or third-party screenshots; they are not project assets and must not be published.

Reports are acknowledged on a best-effort basis. The maintainer will coordinate disclosure and credit reporters who wish to be named.

## Threat model

### Assets

- Live and last-known family GPS coordinates.
- GPS accuracy, battery, charging, activity and speed telemetry.
- Member names, device mappings, consent records and trip-history permissions.
- Integration-owned detected trip summaries and recorded route points.
- Alert rules, custom places, notification recipients and bounded alert history.
- Safety events, acknowledgments and safety history.
- Optional routing configuration and cached estimated routes.
- Home Assistant administrator credentials and session tokens.
- Home Assistant entity state and Recorder history.

### Trust boundaries

1. **Browser / Companion WebView** → authenticated Home Assistant WebSocket API.
2. **Home Assistant backend** → integration WebSocket handlers → snapshot builder.
3. **Integration store** → local `.storage` JSON files containing configuration, trip summaries and alert/place/history data; Recorder remains the only continuous history source.
4. **Home Assistant state machine / Recorder** → existing HA data, shared with other authorized HA features. xLab reads bounded history only through supported Recorder APIs.
5. **Optional external tile provider** → receives map viewport tile requests only when the administrator opts in.

### In-scope threats

- Unauthorized HA users reading location snapshots.
- Non-admin users changing enrollment, mappings, sharing, settings or history permissions.
- Unauthorized trip-history access, including queries before enrollment or after history sharing is paused.
- Viewers purging trip records or reading another member’s restricted history.
- Unauthorized alert/place creation, recipient selection or alert-history access.
- Arbitrary notification service invocation or notifications for revoked consent.
- Subscription data continuing after permission revocation.
- GPS data broadcast over unrestricted Home Assistant events.
- Unauthenticated location endpoints.
- GPS coordinates, tokens or phone numbers in logs.
- Fabricated telemetry or safety behavior.
- Dependency or build-chain compromise of the local frontend bundle.
- Malicious or malformed entity mappings.

### Explicitly out of scope

- Home Assistant core vulnerabilities. Report those to the Home Assistant project.
- A compromised Home Assistant administrator account. Administrators can read all entity state and backups by design.
- A compromised Home Assistant host, database, proxy or TLS termination.
- A compromised or rooted phone, malicious Companion app build, or OS-level spyware.
- Location data exposed by unrelated Home Assistant dashboards, templates, MQTT bridges, exports or the Recorder.
- Physical access to an unlocked device.

## Security controls in 0.3.x

- Native Home Assistant authentication for every WebSocket command.
- Server-side authorization on every command.
- Administrator-only configuration.
- Location snapshots administrator-only by default; explicit opt-in for other authenticated users.
- Connection-scoped subscriptions with authorization re-check before every update.
- Revocation stops the subscription and sends `unauthorized`.
- Every command fails closed after integration unload.
- Entity mapping validation: domain, syntax, uniqueness and existence.
- Snapshot value clamping and null handling for unavailable sensors.
- No global event-bus broadcast of location data.
- No unauthenticated location HTTP endpoint.
- No GPS coordinates, tokens or phone numbers in logs.
- No live GPS persistence in the integration store.
- No telemetry, analytics or ads.
- Production bundle contains no mock data and no external JavaScript CDN.
- MapLibre worker, fonts, CSS and JavaScript are bundled locally.
- OpenFreeMap Dark/Light and self-hosted tile URLs are opt-in and documented. No tile request is made until explicit consent is recorded. OpenFreeMap requires no account or API key.
- Legacy CARTO configurations migrate to OpenFreeMap Dark with consent revoked; the user must explicitly approve the new provider.
- Only viewport/tile requests are sent to OpenFreeMap. Family names, device IDs, GPS coordinates, addresses and location history are never sent to the map provider.
- Geocoded addresses come from the native Companion sensor and stay inside Home Assistant. No external geocoding API is called by xLab.
- A stale or coordinate-mismatched geocoded address is hidden rather than shown as current.
- Activity labels are only rendered from real activity sensor states; unknown activity is hidden.
- Request Location Update is administrator-only, rate-limited server-side (60 s minimum, 5/hour), and uses the native Companion notification channel.
- Native enrollment is restricted to devices registered by the official Home Assistant `mobile_app` integration.
- Readable addresses come from the Companion geocoded-location sensor; xLab does not reverse-geocode GPS itself.
- Trip history uses only supported Home Assistant Recorder APIs; the integration executes no SQL and does not create a continuous duplicate GPS database.
- Trip-history queries are server-side authorized per member. Visibility is administrator-only by default, with optional viewer visibility, per-member sharing pause and optional single-user restriction. An explicit single-user restriction always overrides general viewer visibility.
- Trip history is never exposed before a member’s enrollment timestamp. Revoked viewer history returns `unauthorized` on the next query.
- Authorization is re-checked after asynchronous Recorder queries and before cached results are served. History caches are isolated by authorization scope and invalidated when member or option permissions change.
- Only detected trip summaries and recorded route points are stored locally. Historical queries are bounded, paginated and executed through the Recorder executor.
- Invalid/out-of-range coordinates, impossible speeds, inaccurate fixes and oversized gaps are rejected. Recorded gaps are never filled as recorded paths.
- Historical addresses come only from historical Companion Geocoded Location states; current addresses are never applied to past trips.
- Viewers cannot purge integration-owned trip records. Deleting those records does not purge Home Assistant Recorder history.
- Tracking diagnostics are administrator-only and return only timestamps, accuracy, counts, availability and rejection reasons. Coordinates and addresses are never included.
- Optional active-trip location refresh uses the existing native Companion notification channel, respects sharing state and server-side rate limits, and never bypasses operating-system permissions.

## Known limitations

- **No end-to-end encryption.** Data is protected by Home Assistant authentication and transport security (HTTPS). Home Assistant administrators can read entity state, backups and Recorder data.
- Home Assistant’s existing entity and Recorder permissions are broader than this integration. Integration-level controls cannot protect data exposed through other APIs.
- Pausing sharing is integration-level only. It does not disable the Companion app’s location collection or reporting.
- Non-admin viewer access is all-or-nothing for live snapshots. Trip history adds a separate per-member permission layer, but there are no per-screen viewer permissions.
- Viewers with history access can read the member’s full retained trip range; per-user retention or per-trip redaction is not implemented.
- Partial routes may show dashed estimated connections between recorded points. They are not recorded GPS and are never used as evidence of a road path.
- Tracking diagnostics cannot explain OS-level location suppression beyond reporting sparse updates and rejection reasons.
- Safety notification delivery cannot be confirmed and is not a substitute for emergency services.
- Native Companion actionable notifications and deep links are platform/version dependent.
- Route quality depends on the administrator-provided OSRM/Valhalla server.
- Native Companion push delivery cannot be confirmed by the integration. A successful service call only means Home Assistant accepted the request.
- Android/iOS push infrastructure, OS notification permissions, do-not-disturb and battery settings can delay or suppress notifications.
- Deep-link behaviour is platform-dependent and has not been physically validated for every Android/iOS release.
- Scheduled alerts require Home Assistant to be running. After a reload after the scheduled time, the integration reports that the event could not be confirmed rather than claiming a missed arrival or departure.
- Deleting integration-owned trip records does not delete Home Assistant Recorder history.
- Request Location Update may be delayed or ignored by the Android/iOS Companion app, especially in the background.
- Optional external map tiles reveal the viewed map area and requesting IP to OpenFreeMap or a self-hosted tile provider.
- No security audit has been completed. v0.9.0 is reserved for an independent security audit.
- No physical Android/iOS device testing has been performed for 0.3.x.

## Deployment hardening recommendations

1. Serve Home Assistant over HTTPS only.
2. Enable multi-factor authentication for administrator accounts.
3. Keep the number of Home Assistant administrators minimal.
4. Review HA user permissions and dashboards that expose `device_tracker`, `person` or battery entities.
5. Configure Recorder retention and purge sensitive history if required. Purging integration-owned trip records does not purge Recorder.
6. Protect Home Assistant backups, which include entity history and integration configuration.
7. Use the default AMOLED map source if you do not want any external tile requests.
8. If using external tiles, review the provider’s privacy policy and attribution requirements. Keep the default AMOLED source if no network tile requests are desired. Self-hosted tiles still require explicit consent in options.
9. Keep Home Assistant, the Companion app, HACS and this integration updated.
10. Do not expose Home Assistant directly to the public internet without a hardened reverse proxy, TLS and access controls.

## Disclosure policy

- Please allow reasonable time to investigate and release a fix before public disclosure.
- The maintainer will publish a GitHub Security Advisory for confirmed vulnerabilities when appropriate.
- The project does not operate a bug bounty program.
