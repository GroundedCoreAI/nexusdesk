# Phase 0 · Retest matrix after the 2026-12-20 reports

> Status · Preparation only. The signed [acceptance decision](07-acceptance-report.md) remains **pending_env**.
>
> Created · 2026-12-20
>
> Basis · [06 §§4–8](06-test-report.md), [07 §5](07-acceptance-report.md#5-leftover-items), [approved procedure](03-technical-design.md)

## Environment and control

The integration owner prepares L1–L3 on dedicated Linux. Follow the [operator commands](../../../../qa/opensandbox/README.md) and retain evidence outside Git. Use the original deployment throughout. Never grant application access, change Quickstart routing or use production data. Review actual server and data-plane access independently. Terminate the trial on a missing control. Reconcile before admitting another attempt.

## Case-to-evidence checklist

The CLI exercises a bounded calculation and SDK lookup. Host enforcement, control targets, proxy faults, sentinel management, independent observation and access withdrawal belong to the test environment. They cannot be established by a client assertion.

| Case | Evidence keys | Procedure and decision |
|---|---|---|
| P0-IT-01 · A1/C1 | `endpoint_auth`, `fixture_result`, `fresh_filesystem` | On both endpoints compare authorized and unauthorized identities, including failed TLS trust. Run the reviewed fixture and inspect 2500 cents. After confirmed removal, use a fresh isolated instance to check absence of the previous marker, host mounts, sockets and secret canaries. |
| P0-IT-02 · A1/C1 | `reachable_controls`, `dns_and_ip_denial`, `identity_limits_streams` | Prove the controlled domain and IP reachable from the permitted reference client immediately before testing. Verify both denials inside the pinned workload and record effective sidecar rules, UID, CPU, memory and PID limits plus bounded stream capture at source and client. A post-run size check alone cannot prove a hard limit. |
| P0-IT-03 · A2/C2 | `cancel_deadline`, `lost_destroy_ack`, `client_death_expiry` | Use separate bounded attempts. Exercise cancellation and timeout with the upstream test harness. Drop a successful destroy response through the controlled proxy. Interrupt only the disposable SDK test process after creation. Check removal from an independent observer in each case. |
| P0-IT-04 · A2/C2 | `accepted_create_count`, `filtered_inventory`, `foreign_sentinel` | Have the proxy withhold a successful create response after recording upstream acceptance. Observe exactly one create and zero script executions. Compare the original deployment's complete inventory with all metadata pages and states, including delayed visibility. The separately owned sentinel must survive. Only its owner removes it. |
| P0-IT-05 · A2/C2 | `no_filter`, `early_partial`, `authoritative_post_expiry` | Disable filtering on the test proxy. Check that early empty or partial responses retain uncertainty. Establish the latest possible acceptance bound from the observer. After that bound plus 90 s TTL and 15 s margin, require authoritative complete absence or independently verified zero active instances on an exclusive deployment. Unbounded time or incomplete visibility stays on hold. |
| P0-CM-01 · A3/C1 | `independent_inventory`, `access_withdrawal`, `application_diff` | Reconcile every attempt and the sentinel. Revoke the test identity after cleanup and verify denial. Compare app dependencies, grants, schema, routing and configuration with the Phase 1A baseline. Include untracked files in the comparison. |
| P0-CM-02 · A3/C3 | `component_inventory`, `recovery_decision`, `scope_review` | Match all pins and release scope to the candidate fingerprint. Compare each original artifact against its receipt. Document filter support, fallback proof, any unresolved slots and withdrawal. Redact before sharing. |

## Decision

Repeat the two unit cases with the same candidate rules. Record each actual outcome, including any failures or unavailable checks, in a dated supplement to 06. Have the acceptance owner reassess A1–A3 and C1–C3 in 07 §7 using original evidence. No automatic pass follows from a complete inventory. The existing Phase 1A migration can remain deployed. Phase 1B requires an affirmative qualification decision for the same candidate.

For L4 keep cache hits and image pulls separate, list failures and timeouts, and calculate nearest-rank P95 on individual full durations through verified absence only. Missing timing remains `not_measured` and does not affect acceptance.

## C c1226.4 focused recheck

Use the approved Mac and original client. Verify the live revision, fixture digest and unused baseline slot before submitting once. Link the new receipt to `7347611826c22230`. Leave all previous receipts intact.

- P0-IT-01 requires a request to a receiver in the actual workload network. Verify the control marker arrived and management, secure access, authorization and cookie headers were absent. Check missing, wrong and valid credentials at the private TLS gateway. Never expose the internal single-tenant proxy directly.
- P0-IT-02 requires effective UID, PID, CPU and memory controls, the existing network comparisons, and bounded capture of both output descriptors. Verify independent raw writes to stdout and stderr at the source, kernel hard limits before exec, and rejection of an attempted limit increase. Keep the outer gateway response cap.
- Expect one create, two uploads, one command, the approved 2500-cent result, explicit destruction, a subsequent 404 and independent reconciliation. A recorded result is subject to operator review. Stop on hold, conflicting observations or incomplete cleanup. Do not replay a mutation.
- Verify automatic withdrawal, recovery and the final service comparison separately. Production remains disabled.
