# M6 · Local test report

The Linux run with isolated PostgreSQL passed 62 tests across test_pa_delegation, test_trace_resources, test_trace_diagnostics and test_runtime_engine. A projection query originally collided with the runtime event source column. Explicitly qualifying the JSON element fixed the six errors. The full targeted rerun passed.

The workspace production build passed. Chromium passed 39 tests from assistant.spec.ts and dispatch.spec.ts, including 390 px and 1440 px trace scenarios with mocked responses. Ruff checks, changed Python formatting, architecture checks and diff whitespace checks passed.
