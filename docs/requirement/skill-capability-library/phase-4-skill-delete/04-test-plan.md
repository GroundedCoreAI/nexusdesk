# Phase 4 · Skill Deletion (v1) — Test Plan

## Backend API tests (`backend/tests/test_skill_library_api_postgres.py`)

All cases use the existing `skill_platform` / `package_storage` fixtures and the disposable
`TEST_DATABASE_URL` database (`agent_platform_test`, migrated to head).

| ID | Case | Assertion |
|---|---|---|
| B-1 | Delete an unreferenced draft | `204`; `skills`, `skill_versions` rows for the tenant are gone |
| B-2 | Delete an unreferenced published Skill | `204`; cascaded `skill_versions` count returns to 0 |
| B-3 | Reference guard | Insert a `service_application_skills` row; `DELETE` → `409 skill_in_use`; Skill still present in DB and catalog |
| B-4 | References endpoint | `GET /references` lists `application_id`, application name, `enabled` |
| B-5 | Packaged Skill | With a package attached: `204`; `skill_packages` row gone and the fake storage object is deleted |
| B-6 | Unknown key | `404 skill_not_found` |
| B-7 | Permission | A client without `skill.manage` gets `403` |
| B-8 | Audit | One `audit_records` row `action='skill.delete'`, `resource=skill_key` |
| B-9 | Scope isolation | A Skill in another tenant/workspace is not visible (`404`) |

Commands:

```powershell
cd backend
$env:TEST_DATABASE_URL='postgresql+asyncpg://agent:agent_dev@127.0.0.1:5432/agent_platform_test'
.venv\Scripts\python.exe -m pytest tests/test_skill_library_api_postgres.py -q
.venv\Scripts\python.exe -m ruff check src tests
```

## Frontend Playwright tests (`frontend/tests/skills.spec.ts`)

| ID | Case | Assertion |
|---|---|---|
| F-1 | Delete a draft from the card menu | Confirmation shown; `DELETE` request captured; card disappears |
| F-2 | Cancel confirmation | Modal closed, no `DELETE` request |
| F-3 | Referenced Skill | Modal lists the application name; no `DELETE` request |
| F-4 | No `skill.manage` | Delete menu item disabled/hidden |

Regression: the existing 23 `skills.spec.ts` cases must stay green.

Commands:

```powershell
cd frontend
cmd /c "npm run typecheck"
cmd /c "npm run check:i18n"
npx playwright test tests/skills.spec.ts
```

## Acceptance mapping

B-1..B-3, B-7, F-1..F-4 cover AC-1/AC-3/AC-7; B-4 covers AC-4; B-5 covers AC-5; B-8 covers AC-6;
the regression suites cover AC-8.

## Residual risks

- S3 deletion failure leaves a digest-addressed orphan object (logged; not user visible).
- Deleting a published Skill removes its version history; this is the accepted v1 semantics and is stated
  in the confirmation copy.
- Re-running `seed_sample_skills` recreates deleted sample Skills — expected for demo environments.
