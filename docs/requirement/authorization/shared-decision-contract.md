# Proposed shared authorization decision contract

> Status: Draft application profile; owner approval pending. Architecture is authoritative.
> Proposed document owner: JackChow, to confirm. Approval date: pending.
> Revised: 2026-12-05 (Asia/Shanghai). Baseline integration `c2adbd3`; architecture §§6.3, 10.3, 12.1–12.3, 13.

| Mode | Existing boundary L0/L1/L3 | New L2 decision | Failure and readiness |
|---|---|---|---|
| off | Apply existing authorized path only; a protected-only lane stays closed | No new grants or subjects affect runtime | Never undo existing protection. On rollback preserve data and stop serving any already protected lane that cannot be served safely. |
| shadow | Preserve existing result; evaluate only with trusted principal and scope | Compare decision/reason and exact revision; record MATCH, EXPLAINABLE_EXTRA_DENY, UNEXPLAINED_NEW_ALLOW, PRINCIPAL_SCOPE_MIXUP, or BYPASS | Missing identity/scope cannot authorize. Candidate lookup outage is recorded as unavailable; required baseline or candidate ledger failure denies protected dispatch. |
| enforce | All existing boundaries still apply | Require ready scope and current L2 ALLOW | Missing binding, scope, current revision, evaluator or required ledger denies; use ENFORCE_NOT_READY for invalid startup/control-plane transition. |

Readiness is server-owned per lane, scope and rollout reference. The authoritative startup/activation validator rejects an unprepared lane; runtime rechecks readiness and live revisions before dispatch or content disclosure. Never widen existing baseline access to obtain shadow samples. A named fixture compares parity with same principal, binding and scope, and injects unsafe allow, mix-up, bypass, ledger and lookup failure. Unexplained unsafe outcomes block cutover. Production approval is separate.

Use decision records with explicit schema, even for nullable fields. Required keys: principal ID/type, tenant/business/workspace, assistant/publish version, conversation/run IDs, resource type/key/version, action, ALLOW/DENY, reason, matched grant/ACL IDs, live/baseline revisions, policy/config version, mode, correlation ID, timestamp, latency and cache-hit. For non-applicable fields use explicit null or empty list with documented semantics; never pad eligible matches with empty IDs. Reuse `authorization_decision_records` for decisions, `audit_records` for mutations. Correlate through a server-generated operation/correlation ID where a causal relationship exists. Do not infer links from timestamps. Existing ledger records are legacy schema; backfill only known values and never invent scope or match evidence. Keep prompts, excerpts, credentials, raw query and provider payload out.

Default to live revision checks without an allow cache. If a cache is later justified, key it on tenant/business/workspace, principal/current roles or membership revision, action, exact resource/version, policy/config and relevant resource/ACL revisions. Invalidate affected keys on grant, role, membership, policy, Agent Config, resource lifecycle or ACL mutations, and repeat live validation before a protected call even if a cache entry exists.
