# Test report

- Ruff checks passed. Two pytest cases passed, covering empty and weighted metrics, measured zero, production channel selection, workspace isolation, the previous period cutoff and terminal usage precedence. PostgreSQL fixtures used temporary tables.
- FastAPI router smoke test with dependency overrides and a local database returned HTTP 200 for admin and viewer. Only admin received operational queues in this comparison.
- Chromium with simulated API responses verified seven-day rendering, channel filtering, ticket navigation, hidden shortcuts, refresh and unavailable metrics. All four locales and the production build passed.
