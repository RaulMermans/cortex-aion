# Testing

## Layers

| Layer | Location | Sprint 01 |
|---|---|---|
| Domain | `tests/test_investigation.py` | Existing NYC 311 rules |
| API | `tests/test_platform.py` | Health, status, capabilities, no fallback |
| Frontend static | `apps/web` npm scripts | lint, typecheck, production build |
| Smoke | `apps/web/e2e` | Shell, investigation, status, API down |

## Acceptance (Sprint 01)

- Existing investigation tests pass.
- `/api/v1/health` returns ok.
- Demo capabilities list NYC 311 as `demo`/`available` and agent as `unavailable`.
- Azure-mode failure never returns demo provenance.
- Overview, investigation and settings routes render.
- Investigation can load demo cases from the local API.
- Settings shows backend unreachable when the API is down.
- CI workflow exists and is valid YAML.

## Not tested here

Live Azure blobs, Foundry, RetailSur serving, visual regression of every empty state.
