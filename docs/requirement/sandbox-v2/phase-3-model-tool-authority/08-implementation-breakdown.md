# Phase 3 · Implementation breakdown

> In development · 2026-12-27 · 01–05 and checkout 64e507ad with Lines A/B · private use only

## 1. Dependency order

| ID | Task | Files | Depends on | Trace |
|---|---|---|---|---|
| T1 | Persist authority and receipts | migrations/versions/0123a_codex_gateway.py | 0123 | FR-1–3 |
| T2 | Validate active attempt, membership and expiry | credentials/sandbox.py, authorization/sandbox.py | T1 | FR-1,3 |
| T3 | Resolve provider and stream bounded Responses | model_gateway/sandbox.py | T2 | FR-1 |
| T4 | Mediate schemas, approvals and dispatch | tool_gateway/sandbox.py | T2 | FR-2 |
| T5 | Separate private listeners and verify | api/sandbox_gateway.py, tests/test_sandbox_gateway.py | T3–4 | 04 |

## 2. Decisions

R1. The one-use execution broker cannot represent a multi-request budget. ToolOperationLedger.record stores completed calls without an argument digest or pre-dispatch reservation. Add 0123a after 0123, keeping 0124 available. Do not change legacy readers.

R2. Phase 2 provides a command callback and synthetic client. Keep private applications separate from the public router. A qualified launcher supplies the verified policy and endpoints. Leave local WorkspaceBridge untouched. Phase 4 owns CLI launch.
