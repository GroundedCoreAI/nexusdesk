# Phase 4 · Skill Deletion (v1) — Technical Design

> Decision: a single hard-delete operation guarded by cross-domain references. Archive/offline was
> considered and rejected for v1 by product direction; `archived` stays unreachable.

## Backend

### Service layer (`business_capabilities/skill_library/service.py`)

`references(tenant, skill_key, scope)`

- Read-only query on `service_application_skills` (`j`) with `_scope_sql(scope, "j")` and `j.skill_key=:key`.
- `LEFT JOIN service_applications a ON a.id=j.application_id` to surface `a.name`.
- Returns `{items:[{application_id, application_name, enabled}]}`; unknown Skill → existing lookup 404 path.

`delete(tenant, actor, skill_key, scope)`

```
async with engine.begin() as connection:
    row = await _fetch_skill(..., lock=True)          # 404 when absent; row already carries package_s3_key/budget
    refs = await _application_references(...)         # same query as references()
    if refs: raise DomainError("skill_in_use", 409)   # no audit, no delete
    await audit(connection, tenant, actor, "skill.delete", skill_key,
                name=..., status_before=..., published_version=..., had_package=bool(package_s3_key))
    await execute(connection, "DELETE FROM skills WHERE tenant_id=:tenant AND id=:id AND <scope>")
# after commit
if package_s3_key: S3Archive(settings, profile="skill").delete(package_s3_key)  # best effort, log on failure
```

Rationale:

- Locking the row makes the reference check and the delete atomic with respect to a concurrent
  `service_application_skills` insert that is itself tied to the Skill row.
- Child tables already cascade, so no manual ordering is needed (`0076/0078/0080` migrations).
- S3 deletion is outside the transaction because object storage is not transactional; an orphan object is
  an accepted, loggable outcome and digest-addressed keys keep it harmless.

### Routes (`business_capabilities/skill_library/routes.py`)

- `GET /{skill_key}/references` with `SkillRead`.
- `DELETE /{skill_key}` with `SkillManage`, `status_code=204`, returning no body.
- Keywords stay declared ahead of `/{skill_key}` where required, matching the file's existing convention.

No new permission: `skill.manage` covers deletion, consistent with the phase-2 permission mapping.

No migration.

## Frontend

### API (`features/skills/api.ts`, `contracts.ts`)

- `getSkillReferences(key, signal?) → SkillReference[]` — `GET ${ROOT}/${key}/references`, unwrapped and normalized.
- `deleteSkill(key) → Promise<void>` — `DELETE ${ROOT}/${key}` (204).
- `SkillReference = {application_id, application_name, enabled}` with a tolerant normalizer, mirroring the
  file's existing `normalize*` style.

### Card menu (`features/skills/SkillsPage.tsx`)

- Second dropdown item: `key:'delete'`, `danger:true`, `DeleteOutlined`, `disabled: !canManage`.
- Click handler (does not navigate):

```
onClick → getSkillReferences(key)
  refs.length > 0 → modal.info(无法删除 + refs.map(application_name))  // no DELETE
  else            → modal.confirm(删除 skill.name? 不可恢复/版本历史一并删除)
                     → deleteSkill(key) → message.success → refresh (page>1 & empty → page-1)
                     → on error: message.error(skillErrorMessage)
```

- Uses `App.useApp()` (`message`, `modal`) like `SkillEditor.tsx`, so the theme context is respected.

### i18n (en, zh-CN, zh-TW, hi)

`skill.action.delete`, `skill.delete.confirmTitle`, `skill.delete.confirmBody`, `skill.delete.inUse`,
`skill.delete.success`, `skill.delete.failed` — real copy in every locale; `npm run check:i18n` must pass.

### Out of scope

- Detail-page delete entry (same API, one button; deferred to keep v1 small).
- Archived filters/views (no archived status is produced).

## Alternatives rejected

| Alternative | Why rejected |
|---|---|
| Soft delete via `status='archived'` + unpublish | Product direction for v1 is a simple delete; archived is already unreachable and unpublish does not exist. |
| Cascade `service_application_skills` bindings | Would silently break service applications; the guard is safer and cheaper. |
| Client-only pre-check without server guard | A race or direct API call would corrupt bindings; the guard is authoritative. |
| Physical S3 deletion inside the DB transaction | Object storage is not transactional; best-effort after commit is the honest contract. |
