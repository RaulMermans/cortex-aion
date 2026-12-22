# Sprint 12B evidence

All provider answers are simulated or synthetic. Nothing here is live Azure data.

| File | Shows |
|---|---|
| `ui-observed-runs.png` | Runs reported by the synthetic provider, apart from documented evidence |
| `ui-live-metric-simulated.png` | How a live result is labelled. The value and source are test fixtures |

Reproduce: `npm run test:e2e -- enterprise-integration` in `apps/web`, and `python -m pytest tests/test_enterprise_integration.py`.
