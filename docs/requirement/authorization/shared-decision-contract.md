# Proposed shared authorization decision contract

> Status: Draft application profile; owner approval pending. Architecture is authoritative.
> Proposed document owner: JackChow, to confirm. Approval date: pending.
> Revised: 2026-12-05 (Asia/Shanghai). Baseline integration `c2adbd3`; architecture §§6.3, 10.3, 12.1–12.3, 13.

| Mode | Existing boundary L0/L1/L3 | New L2 decision | Failure |
|---|---|---|---|
| enforce (always on) | All existing boundaries still apply | Require a current L2 ALLOW in the exact scope | Missing binding, scope, current revision, evaluator or required ledger denies protected dispatch. |

L2 authorization is always enforced: there is no `off` or `shadow` staging, and no separate readiness reference gates dispatch. The reviewed grant set is the only input, so a deployment serves a protected call once its grants are seeded. Production approval of the allowlist is separate from runtime enforcement.

Use decision records with explicit schema, even for nullable fields. Required keys: principal ID/type, tenant/business/workspace, assistant/publish version, conversation/run IDs, resource type/key/version, action, ALLOW/DENY, reason, matched grant/ACL IDs, live/baseline revisions, policy/config version, mode, correlation ID, timestamp, latency and cache-hit. For non-applicable fields use explicit null or empty list with documented semantics; never pad eligible matches with empty IDs. Reuse `authorization_decision_records` for decisions, `audit_records` for mutations. Correlate through a server-generated operation/correlation ID where a causal relationship exists. Do not infer links from timestamps. Existing ledger records are legacy schema; backfill only known values and never invent scope or match evidence. Keep prompts, excerpts, credentials, raw query and provider payload out.

Default to live revision checks without an allow cache. If a cache is later justified, key it on tenant/business/workspace, principal/current roles or membership revision, action, exact resource/version, policy/config and relevant resource/ACL revisions. Invalidate affected keys on grant, role, membership, policy, Agent Config, resource lifecycle or ACL mutations, and repeat live validation before a protected call even if a cache entry exists.
