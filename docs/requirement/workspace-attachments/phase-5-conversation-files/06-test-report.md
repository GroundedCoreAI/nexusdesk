# M5 · test report

> Local verification · 2026-12-23 · Workspace attachments · See the preceding phase documents

## Environment and evidence

Base e137679, local isolated PostgreSQL database, Linux backend and Windows Chromium. Migration 0116 upgraded, downgraded to 0115 and upgraded again. Ruff and the architecture gate passed.

| Case | Evidence | Result |
| --- | --- | --- |
| P5-IT-01 | test_pa_delegation.py and workspace attachment suites, history recovery, clear, removal and owner checks | Passed |
| P5-IT-02 | Employee and team delegation, explicit empty selection, Linux input bytes, permissions and cleanup | Passed |
| P5-IT-03 | Workspace production build and 41 Playwright tests including 390 and 1440 pixel viewports | Passed |
| P5-IT-04 | Two browser downloads parsed by python-pptx. Each had three slides with the expected title, plan and budget in text shapes | Local export passed, live run pending |

The first browser run matched a hidden file picker in the work details test. Scoping the assertion to the named dialog resolved it. Vite reported a chunk size advisory. Browser responses were simulated. The exported files were parsed programmatically without a desktop Office rendering check.
