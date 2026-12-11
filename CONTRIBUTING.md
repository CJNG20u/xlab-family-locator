# Contributing to xLab Family Locator

Thanks for helping build a privacy-first family locator for Home Assistant.

Read [AGENTS.md](AGENTS.md) first. It contains the permanent architecture, security and scope rules. Contributions that weaken security or expand beyond the current milestone will not be merged.

## Ways to contribute

- Bug reports with synthetic reproduction data.
- Fixes and tests.
- Accessibility improvements.
- English/Spanish translation corrections.
- Documentation and privacy clarifications.
- Performance improvements within the current scope.
- Design feedback that preserves the AMOLED visual language.

## Before you start

- Check existing issues and pull requests.
- For security issues, follow [SECURITY.md](SECURITY.md). Do not open a public issue.
- For large features, open a discussion or issue first. Keep v0.1.x focused on correctness, security and documentation.
- Never include real family locations, names, phone numbers, tokens or personal screenshots.
- Never include private design references, third-party screenshots or images supplied without publication permission.

## Development setup

### Requirements

- Node.js 22+ and npm.
- Python 3.14 for Home Assistant 2026.10+.
- `uv` or a Python virtual environment with `pip`.
- No Docker is required for normal development.

### Frontend

```bash
npm ci
npm run typecheck
npm run lint
npm run build
npm test
```

- `npm run dev` starts a standalone development preview using the isolated mock adapter.
- The production build writes to `custom_components/xlab_family_locator/frontend/`.
- Commit the compiled bundle and worker when preparing a release.
- The mock adapter is development-only and must never be imported by the production entry.

### Backend

```bash
uv venv .venv --python 3.14
uv pip install --python .venv/bin/python -r requirements-test.txt
.venv/bin/ruff check custom_components tests
.venv/bin/ruff format --check custom_components tests
.venv/bin/python -m pytest
```

The Home Assistant test harness requires the `home-assistant-frontend` package because the integration registers a native panel. It is listed in `requirements-test.txt`.

### Release validation

```bash
npm run build
.venv/bin/python scripts/verify_release.py
```

## Coding standards

### Python

- Type annotations on public functions.
- Async I/O only.
- Use Home Assistant helpers (`Store`, `panel_custom`, `websocket_api`, `async_call_later`).
- Use `voluptuous as vol` for schemas.
- Validate all external input.
- No blocking calls, ad-hoc servers or `time.sleep`.
- Never log coordinates, tokens or phone numbers.
- Run Ruff.

### TypeScript / Lit

- Strict TypeScript.
- Lit + TypeScript only; no React/Vue/Angular/PWA.
- Preserve the AMOLED design and seven screen layouts.
- Use in-DOM dialogs, never `window.alert`, `window.confirm` or `window.open`.
- No external CDN imports.
- Bundle fonts, CSS, JS and the MapLibre worker locally.
- Run typecheck, ESLint, build and Vitest.

### Security review checklist

- Does this change expose location data to a new user or endpoint?
- Is authorization checked on the server?
- Does a subscription re-check permissions after revocation?
- Are missing sensors represented as `null` rather than fabricated values?
- Are we claiming a feature or guarantee that does not exist?
- Did we add any logging of sensitive data?
- Did we add any external network request? If so, is it opt-in, consent-gated and documented?
- Does native enrollment still group sensors by `device_id` and avoid third-party trackers?
- Is Request Location Update rate-limited and clearly best-effort?
- Does pausing sharing remain clearly labeled as integration-level?

## Tests

Add tests for behavior changes. At minimum:

- Backend: state derivation, native `mobile_app` grouping/auto-mapping, unit defaults, map-source consent, legacy CARTO-to-OpenFreeMap migration, mapping validation, enrollment, sharing, authorization, subscription revocation, location-request rate limiting.
- Frontend: formatter/adapter logic, map cleanup, OpenFreeMap/self-hosted map sources, map source consent, map error/retry/offline fallback, native device selection, responsive shell, planned/disabled screens, production bundle isolation.

Do not claim physical Android/iOS testing unless it happened.

## Translations

- English source strings live in `custom_components/xlab_family_locator/translations/en.json`.
- Spanish strings live in `translations/es.json`.
- Keep keys synchronized.
- Do not put HTML in translation strings.
- Keep privacy/security wording accurate and non-alarmist.

## Commit messages

Use clear, imperative messages:

```text
feat: add consent-based member enrollment
fix: recheck subscription permission after revocation
docs: clarify Companion background GPS limits
test: cover missing battery sensors
```

## Pull requests

Include:

- What changed and why.
- Security impact.
- Test commands and results.
- Screenshots only with explicit maintainer approval, synthetic data and personal information redacted.
- Any limitations or follow-up work.

Keep pull requests focused. Do not mix refactors, features and formatting-only changes without need.

## Scope

v0.1.x is a security and correctness line. Trip history, geofencing, alerts, SOS, routing, crash detection and history retention belong to later milestones. Do not simulate unfinished features. Disable unsupported actions and label them as planned.

## License

By contributing, you agree that your contribution is licensed under GPL-3.0-or-later.
