# Phase 4 emergency authorization runbook

> Status — Synthetic drill procedure, 2026-12-08 (Asia/Shanghai). Production use requires the separate release record described below.
> Basis — [FR-4 and AC-4](02-requirements.md), [P4-D5](03-technical-design.md#approved-t0-policies-2026-12-08), [A4](05-acceptance-plan.md).

## Rehearse the lifecycle

Use a dedicated synthetic tenant and three human identities. Give the incident requester, approver and reviewer the exact workspace permissions for their roles. Bind the fixture verifier to fresh step-up evidence for the requester and approver. Select one exact resource version and action and use an incident reason code that contains no customer data.

1. Create the request and record its reference. Attempt approval using the requester and check that approval is absent. Approve with the second identity and record the deadline, which must be 15 minutes after approval.
2. Attempt use with a different version or scope. Then use the exact request through the protected host adapter with the mandatory boundary check. Inspect the use event, matching durable alert and decision/audit correlation ID. A failed decision or alert write must roll back the use. An attempted repeat after a committed use returns `EMERGENCY_ALREADY_USED`.
3. Attempt review by the approver. Record the use review using the third identity. The incident owner assigns outstanding review with a deadline of one business day under the operational schedule.
4. Advance the fixture clock to the deadline and confirm use denies. Approve a separate synthetic request, revoke it and confirm the next use denies. Verify that PostgreSQL rejects an update to prior emergency events. Close the lane using the feature flag and retain the records.

The local fixture invokes the internal use hook with injected identity and resource checks. It exercises state and transaction behavior without calling a Tool or using production credentials.

## Production release and rollback

The release record must bind the candidate SHA, exact tenant/business/workspace, resource and action, approved phishing-resistant assertion issuer and assertion mapping, protected host adapter, approval pool, independent reviewer, alert destination and rollback operator. Verify that the database writer role cannot administer emergency tables or disable their immutability triggers. Authenticate users and verify step-up claims server-side. The protected host must recheck expiry and revocation under the same effect boundary. The returned use reference is only a correlation ID. The authorization maintainer wires the approved verifier and protected-use boundary through the application factory's `emergency_adapters=EmergencyAdapters(verifier, boundaries)` parameter. The deployment owner configures the exact approved workspace and checks startup before admitting traffic. Enforce mode without adapters fails startup with `EMERGENCY_GOVERNANCE_NOT_READY`; the default entrypoint supplies no adapters. The ingress exposes request, approval, revocation and review only. The approved protected host calls the internal use hook.

Leave `AGENT_AUTHORIZATION_EMERGENCY_MODE=off` until the separate release is authorized. If a recovery is stopped, revoke the request and close the lane for all application replicas. Preserve the emergency and decision evidence for review. Disabling the lane is the operational rollback. A downgrade refuses to remove recorded emergency evidence.
