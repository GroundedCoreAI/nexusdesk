# Phase 4 · Skill Deletion (v1) — Business Goals

> Status: Implementation complete; verification executed; pending user acceptance (v1 hard delete only).
> Created: 2026-11-30
> Basis: the Phase 2 authoring/release lifecycle and the Phase 3 packaging surface.
> Dependency: Phase 2 (persisted catalog) and Phase 3 (package binding).

## Problems

### P1: The catalog has no exit path

The Phase 1–3 surfaces let a user discover, create, edit, test, publish, roll back, and package a Skill,
but nothing can ever leave the library. The card action menu (`frontend/src/features/skills/SkillsPage.tsx`)
renders only **Edit**. Demo or abandoned Skills therefore accumulate forever, and the only cleanup today is
a manual SQL statement against the database.

### P2: Unsafe deletion would silently break service applications

Service applications bind library Skills through `service_application_skills` (a cross-domain text reference
on `skill_key`, with no foreign key). A naive `DELETE` on `skills` would leave those bindings dangling.

### P3: Deletion must not compromise the release history contract

Published Skills own immutable `skill_versions` rows. A deletion path that half-removes a Skill (definition
gone, versions left behind) would break both the detail page and future audit trails.

## Goals

| # | Goal | Measure |
|---|---|---|
| G1 | A user with `skill.manage` can delete a Skill from the catalog card menu | Card disappears after confirmation; row and children are gone |
| G2 | A referenced Skill can never be deleted by accident | `DELETE` returns `409 skill_in_use`; UI lists the referencing applications and does not call the API |
| G3 | Deletion is auditable | One `audit_records` row with `action='skill.delete'` per deleted Skill |
| G4 | No orphaned package artefacts | The S3 package object is removed (best effort) after the row is deleted |
| G5 | No archive/offline concept in this phase | No `archived` status write, no restore, no unpublish endpoint |

## Non-goals (explicitly deferred)

- Archiving, unpublishing/offline, restore, trash bin, retention windows.
- Deleting a Skill on behalf of another tenant or scope.
- Bulk deletion, scheduled cleanup, or automatic expiry.
- Runtime unmounting semantics — the Phase 3 runtime mounting work is still pending; v1 only removes
  library records and bindings are guarded instead of cascaded.

## Success evidence

- A backend API test proves the 204 + cascade + audit + S3 cleanup path and the 409 reference guard.
- A Playwright test proves the card menu flow, the cancel path, the referenced-skill warning, and
  permission gating.
- The Phase 1–3 test suites remain green.
