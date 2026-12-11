# Knowledge Phase 2B — Requirements

> Status: Proposed for design review.
> Created: 2026-12-09 (Asia/Shanghai).
> Basis: [Goals](01-business-goals.md), [Phase 2 requirements](../phase-2-knowledge-acl/02-requirements.md) and [AUTH-06](../phase-2-knowledge-acl/adr-auth-06-collection-boundary.md).

## User stories

- **US-1** — A Knowledge reader can retrieve the published fragments they may currently see.
- **US-2** — A Knowledge administrator can revoke access and prevent replay of earlier disclosures.
- **US-3** — An authorized assistant user can call the reviewed Knowledge query in a bound Run.
- **US-4** — A maintainer can reproduce permitted and denied flows using synthetic quickstart data.

## Functional requirements

| ID | Requirement | Trace |
|---|---|---|
| FR-1 | Apply trusted tenant, business, workspace, KB and live document ACL constraints before ranking candidates. Scope the vector query to permitted published chunk IDs. Revalidate before releasing excerpts to each consumer. Reject missing, unsupported or stale vector snapshots. | G1, US-1 |
| FR-2 | Associate protected disclosures and derived model history with authoritative KB, document and published version provenance. Recheck it before the next model request and after resume or retry. Omit stale or unverifiable material and its derivatives. | G2, US-2 |
| FR-3 | Route the exact reviewed Knowledge query Tool through authenticated Run binding, IAM, policy, Profile, exact resource grant and a durable pre-dispatch ledger. Then apply independent Knowledge ACL. Persist only safe metadata in audit and trace channels. | G3, US-3 |
| FR-4 | Keep protected Runtime opt-in for the explicit pilot scope. Missing authorization, unavailable persistence, and unsupported consumers fail closed. Preserve existing protected HTTP and unprotected behavior when the Runtime lane is off. | G1–G3 |
| FR-5 | After functional acceptance, provide repeatable quickstart examples with stable identities and positive, negative and revocation scenarios. Exercise those scenarios against the immutable version deployed to the integration test server. | G4, US-4 |

## Acceptance criteria

| ID | Scenario | Required result |
|---|---|---|
| AC-1 | Search an enrolled KB with an allowed document and denied documents ranked more highly by similarity. | In keyword, pgvector and hybrid flows, only permitted excerpts enter the reranker and result. Unknown or stale index state makes no protected vector call. |
| AC-2 | Revoke a source after an allowed first turn, then send a new message and resume or retry. | Captured model requests omit the source, derived answers and summary material. ACL-only refresh makes zero embedding calls. |
| AC-3 | Exercise an allowed Tool invocation, then vary exact Tool grant, Document ACL, required ledger and Run scope independently. | Only the cumulative positive case discloses content. Ledger failure and invalid scope make zero handler calls. |
| AC-4 | Exercise default-off, pilot enablement, missing scope and rollback with existing runs and libraries. | Protected Runtime stays closed outside the allowed boundary. Existing HTTP and unprotected consumers preserve baseline behavior. |
| AC-5 | Start quickstart twice and verify the same scenarios on the test-server artifact. | Stable records, no duplicates or overwrites, explicit synthetic scope, and per-scenario API/UI evidence for the deployed SHA. |
