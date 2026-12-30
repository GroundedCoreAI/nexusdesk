# Sandbox v2 · Phase 5 · Deliver private files and office outputs — Design

> Proposed · 2026-12-27 · P0 · [Requirements](02-requirements.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 3, 4, 4.1 · [Roadmap](../README.md)

## Change surface

| Repository path | Responsibility |
| --- | --- |
| [`backend/src/agent_platform/business_capabilities/attachments/ingestion.py`](../../../../backend/src/agent_platform/business_capabilities/attachments/ingestion.py) | Verify original digest and S3 ownership |
| [`backend/src/agent_platform/business_capabilities/attachments/service.py`](../../../../backend/src/agent_platform/business_capabilities/attachments/service.py) | Retain limits and scoped checks |
| [`backend/src/agent_platform/applications/platform_runtime/attachment_inputs.py`](../../../../backend/src/agent_platform/applications/platform_runtime/attachment_inputs.py) | Stage remote read-only inputs |
| [`backend/src/agent_platform/applications/platform_runtime/api/attachment_routes.py`](../../../../backend/src/agent_platform/applications/platform_runtime/api/attachment_routes.py) | Reuse authenticated preview and download patterns |
| [`backend/src/agent_platform/core_platform/agent_execution/contracts/result.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/contracts/result.py) | Return artifact references |
| `backend/migrations/versions/0124_codex_artifacts.py` (proposed) | Record version ownership and retention |
| [`frontend/src/features/conversations/components/MessageList.tsx`](../../../../frontend/src/features/conversations/components/MessageList.tsx) | Display localized artifact version, download and reuse actions from authorized references |

## Data and migration

Proposed 0124_codex_artifacts after 0123. Store scope, owner, attempt, logical name, version, private content reference, MIME, size, digest, validation and retention. Unique attempt and logical name for idempotent delivery. Use bounded database-backed files for Quickstart without S3 and private object storage when configured. Publish metadata only after content verification. Sweep abandoned uploads.

## Control flow

Pin LibreOffice, CJK fonts, openpyxl, python-docx, presentation, PDF and data analysis tools in the qualified task image. Update its manifest and verify Skill compatibility. Prepare the input list alongside allocation. Copy only after binding. Preserve per-type limits and read-only ownership. Use authorized retrieval for search-only tasks. For output, validate file descriptors, sizes and digests, upload privately, then recheck authority before committing a reference. Preview, download and follow-up requests recheck owner and retention. Missing S3 configuration permits the explicit database mode only. A failing configured store must not silently change storage. Future larger limits require bounded streaming.

| Decision | Required behavior | Failure response |
| --- | --- | --- |
| FR-1 | Recheck ownership, readiness, ID set, digest, disk and type limits. Enforce 10 files and 100 MiB total. Transfer with bounded concurrency to read-only /workspace/input after binding. Prefer authorized queries for summaries. | Reject excess, deleted or changed files before execution. Stop and destroy on revocation. |
| FR-2 | Work in /workspace/project and /workspace/tmp. Extract only declared regular files from /workspace/output. Recalculate formulas and verify rendering, format, digest and size. | Reject links, traversal, malformed or excessive output. Keep partial files private. |
| FR-3 | Return authorized artifact IDs through Run results. Reauthorize preview, download and reuse. Persist a new version on edits and expire content under retention policy. | Deny foreign, expired or late publish requests. Clean orphan objects on failure. |

## Configuration and evidence

AGENT_OPENSANDBOX_ARTIFACTS_ENABLED = false, use existing attachment storage configuration. Declare runtime controls in [`backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py`](../../../../backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py) and mirror non-secret examples in [`backend/.env.example`](../../../../backend/.env.example). Use the [shared trust rules](../README.md#shared-rules) for identity, models, tools and storage.

## Verification

| Layer | Focus |
| --- | --- |
| Unit | Scoped inputs, Output quality, Versioned delivery |
| Integration | PostgreSQL-only Quickstart fixture and private S3 or MinIO fixture, two principals and a CSV with values 10 and 15 |
| Regression | CSV to verified workbook to authorized next-Run edit on both stores and the [test matrix](04-test-plan.md) |

## Rollout and rollback

Entry: [Phase 4](../phase-4-remote-cli/05-acceptance-plan.md). Use isolated fixtures first. Stop publication, preserve authorized reads and historical versions, and quarantine incomplete uploads. Keep both storage locations readable. Do not drop artifact rows on downgrade.

## Line E revision · 2026-12-27

The live head is 0123a_codex_gateway. Chain 0124_codex_artifacts after it and reference B's correlation_id. Reserve private attachments with deferred cleanup before object I/O. Commit verified content, lineage and success together through the worker's completion callback. Keep tombstones to prevent retry resurrection. Use the existing workspace chat and picker in frontend-workspace, which consume scoped history. The admin trace is not a file grant. Phase 4 transport remains a separate dependency.

### 2026-12-29 · Private staging and continuation

Support the verified QA tmpfs profile using exclusive input creation by the
node bridge. Keep user-supplied bytes out of command arguments. Restore the prior
successful project only for its original principal and conversation. Revalidate
source references, budget and ownership before staging in the fresh instance.
