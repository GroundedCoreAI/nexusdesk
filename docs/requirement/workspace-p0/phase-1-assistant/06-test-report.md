# Test report

## Environment and results
Windows, Chromium, local Vite server with intercepted API responses. On 2026-12-15 the workspace suite passed 23/23 with npm test. TypeScript and Vite production build passed using a project-local TEMP directory. Large optional document bundles trigger a size warning.

| Case | Result | Evidence |
| --- | --- | --- |
| UT1 | Passed | test_ephemeral_prompt_includes_employee_instructions |
| IT1 | Passed | stream.spec.ts checks transient deltas before terminal events |
| IT2 | Passed | assistant.spec.ts verifies recommendation, disabled profile exclusion, mobile drawer and manual selection |
| IT3 | Passed | assistant.spec.ts reads text PDF and PNG, round-trips DOCX and XLSX |
| IT4 | Passed | assistant.spec.ts verifies explicit ticket confirmation and run cancellation requests |
| CM1 | Passed | dispatch.spec.ts exercises permissions, team submission, retries, history and delivery |

## Findings
The initial OCR data binding failed. Serving the model files under local stable names fixed initialization. The manual selection test originally selected a disabled employee. The dialog and card now have distinct action labels and the test targets the enabled employee.

## Residual risk
The existing Codex registration closed-loop test failed with workspace_error on Windows and also failed with baseline modules. Live workers, actual ticket creation, PDF print output and production deployment were not tested.
