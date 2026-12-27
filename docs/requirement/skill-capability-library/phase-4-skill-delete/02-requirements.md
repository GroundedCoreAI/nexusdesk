# Phase 4 · Skill Deletion (v1) — Requirements

> Scope: one destructive operation (hard delete) plus its reference guard. No archive, no offline, no restore.

## Functional requirements

| ID | Requirement |
|---|---|
| FR-1 | A user holding `skill.manage` can delete any Skill (draft or published) by `skill_key`. |
| FR-2 | Deletion removes the `skills` row; child rows (`skill_versions`, `skill_packages`, `skill_ratings`, `skill_test_runs`, `skill_usage_daily`) disappear through the existing `ON DELETE CASCADE` constraints. |
| FR-3 | Before deletion the server checks `service_application_skills` within the caller's tenant/business/workspace scope. Any reference blocks the deletion with `409 skill_in_use`. |
| FR-4 | A read-only endpoint exposes the referencing applications so the UI can explain the block: `GET /api/v1/skills/{skill_key}/references`. |
| FR-5 | The S3 package object referenced by `skill_packages.s3_bucket/s3_key` is deleted best-effort after the database transaction commits. Failure is logged and never blocks the deletion. |
| FR-6 | Each successful deletion writes one audit record: `action='skill.delete'`, `resource=skill_key`, details `{name, status_before, published_version, had_package}`. |
| FR-7 | The catalog card action menu gains a `delete` item, visible and enabled only for `skill.manage`. |
| FR-8 | Clicking delete first queries references. With references, the UI shows the application names and does not call `DELETE`. Without references, it shows a destructive confirmation, then deletes, toasts success, and refreshes the list (falling back one page when the current page becomes empty). |
| FR-9 | Cancelling the confirmation sends no request. |
| FR-10 | Unknown keys return `404 skill_not_found`; callers without `skill.manage` get `403`; cross-scope keys are not visible (`404`). |

## API contract

| Method | Path | Permission | Success | Errors |
|---|---|---|---|---|
| GET | `/api/v1/skills/{skill_key}/references` | `skill.read` | `200 {items:[{application_id, application_name, enabled}]}` | `404` |
| DELETE | `/api/v1/skills/{skill_key}` | `skill.manage` | `204` | `404 skill_not_found`, `409 skill_in_use`, `403` |

No request body is required. The client-side confirmation replaces optimistic locking for v1.

## Data rules

- No migration: `skills_status` already permits `draft/published/archived`, and every child table cascades.
- `service_application_skills` rows are never modified by the Skill module; references block deletion instead.
- `archived` must not be written by this phase. The status remains unreachable.

## Non-functional requirements

- The reference guard runs inside the same transaction that locks the Skill row (`SELECT … FOR UPDATE`), so a
  concurrent binding cannot slip between the check and the delete.
- Long-running S3 calls happen after commit and are best-effort.
- All new user-facing copy ships in en, zh-CN, zh-TW, and hi.

## Acceptance criteria

| ID | Criterion |
|---|---|
| AC-1 | Deleting an unreferenced draft returns 204 and leaves no row in `skills` or any child table. |
| AC-2 | Deleting an unreferenced published Skill returns 204 and cascades its versions away. |
| AC-3 | Deleting a referenced Skill returns 409 and leaves the row untouched. |
| AC-4 | The references endpoint lists the referencing application names. |
| AC-5 | A packaged Skill's object is removed from storage after deletion. |
| AC-6 | The audit row exists with `skill.delete`. |
| AC-7 | The card menu hides/disables the delete action without `skill.manage`; cancel sends no request; the referenced warning lists names. |
| AC-8 | Existing Phase 1–3 Skills tests still pass. |
