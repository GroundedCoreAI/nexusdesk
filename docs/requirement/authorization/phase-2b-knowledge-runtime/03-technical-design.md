# Knowledge Phase 2B — Technical design

> Status: Scoped HTTP retrieval merged. Protected Runtime and Tool implementation in progress.
> Created: 2026-12-09 (Asia/Shanghai).
> Basis: [Requirements](02-requirements.md), [Phase 2 design](../phase-2-knowledge-acl/03-technical-design.md) and integration `4003ac3`.

## Delivery choice

Use a pgvector-only protected lane for first delivery. Quickstart and PostgreSQL CI already use pgvector. A PostgreSQL query can constrain the live authorized published set before distance ranking without maintaining a separate ACL projection in another service. Protected Milvus remains unavailable until its authorized filter, projection freshness and recall have independent evidence. Implementing both backends in the same release would additionally require the Milvus projection and reconciliation contract. A keyword-only Runtime would defer the approved vector requirement.

## Integration points

| Responsibility | Repository path |
|---|---|
| Retrieval and guarded hydration | `backend/src/agent_platform/business_capabilities/knowledge/{acl_reads,retrieval,vector_store,vector_backends}.py` |
| Tool mapping and dispatch | `backend/src/agent_platform/core_platform/authorization/resources.py`, existing reviewed Tool manifest and `backend/src/agent_platform/business_capabilities/knowledge/tools.py` |
| Worker and model replay boundary | `backend/src/agent_platform/applications/platform_runtime/{knowledge_run_guard,runtime_composition}.py` and `backend/src/agent_platform/core_platform/agent_runtime/{worker,engine,repository}.py` |
| Scope and rollout | `backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py` |
| Accepted-stage examples | `backend/src/agent_platform/applications/` seeder, `deploy/container/bootstrap.py` and `deploy/quickstart/compose.yaml` |

## Retrieval

Reuse `AclReads` and `ReadPermit` for current KB/document decisions and revision locks. Resolve an explicit trusted scope and an exact set of enrolled published KB paths. Reuse the existing protected path and retrieval budgets. Intersect scoped vectors with chunk IDs for enabled, permitted, currently published links before ordering by distance. Resolve and validate the active index snapshot before embedding and verify it again before hydrating results. Unsupported backend, unbounded path set or changed snapshot returns a typed refusal. Fuse permitted keyword and vector candidates. Revalidate permits before reranker handoff and final assembly, and treat the reranker response as ordering over the authorized candidate IDs. ACL changes affect live SQL immediately and do not trigger re-embedding.

## Tool and replay

Bind `tool:knowledge.search` to the exact reviewed built-in definition and `knowledge.read`. Keep the ticket seeder and existing readiness reference specific to the ticket rollout. Enroll the new Tool through its reviewed pilot scope; use the existing dispatch decision and grant store. Resolve KBs from the pinned server-side Agent Config. Use Knowledge decisions for the effective Run actor and emit safe trace metadata.

Preserve source identifiers and versions using a server-owned provenance representation. Capture provenance for the complete protected turn, including assistant derivatives. Strip unverifiable or revoked protected turns from replay and omit affected summaries. Apply the same validation before the next model call inside a Run and on worker recovery. Treat memory and provider checkpoints as separate consumers; close unsupported pathways before admitting a protected Run. Legacy history associated with the pilot conversation requires conservative omission when its provenance cannot be established. Keep foreign and unprotected paths on their existing handler contract.

### Runtime design revision, 2026-12-11

Use the existing conversation history JSON for server-owned source references. Attach the union of inherited and newly disclosed sources to the complete user and assistant pair. Reuse the durable, fenced Run event ledger for protected Tool provenance and replay omission signals. Keep summaries and customer-memory processing out of the pilot. Filter old unmarked history and omit revoked pairs before native ReAct instruction assembly. Keep the protected adapter limited to authenticated direct ReAct with the exact pilot scope and enrolled libraries. For other consumers strip marked pairs and suppress summary and memory for that transition.

Bind the ReAct model invocation to a fresh Knowledge disclosure permit and the exact published version of each source. If a permission changes between Tool completion and model handoff, refuse that model call. Keep protected Tool audit events limited to source identifiers and versions. Suppress protected-turn Tool argument traces and streaming deltas. Persist the final answer through the existing owned conversation path.

The current migration head is `0098_runtime_worker_probes`. The existing JSON and event records support the additive provenance fields without a schema migration.

## Rollout and examples

Use an explicit Runtime enablement setting defaulting off, independently of existing protected HTTP search. Refuse readiness when no exact scope or supported Runtime is available. After acceptance, seed stable synthetic records only in the explicitly configured quickstart scope and verify a restart against the same volume. Verify the CI-published SHA on the integration test server using a dedicated synthetic scope and the existing deployment access path. Preserve deployment-level authorization settings and production data.
