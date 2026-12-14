# Desktop P3–P5 test report

2026-12-14. The isolated PostgreSQL test database was migrated to 0107_workspace_delivery. The final backend run covered test_agent_workspace.py, test_workspace_demo.py, test_deployment.py and test_runtime_availability.py. All 38 tests passed with six Alembic deprecation warnings. The workspace build, TypeScript, Ruff and architecture checks passed. Vite ignored icon package client directives.

IT1–IT3 passed. The backend test verified the stored conversation message contains the attachment data. It simulated worker readiness and output. UI1 passed with 18 Chromium cases using intercepted HTTP responses. No live model was called.
