# After-sales business integration report

[Execution plan](business-integration-plan.md) · [Detailed run ledger in Chinese](business-integration-report.zh-CN.md)

On 2026-12-19, the initial Default workspace run recorded 14 passes, 9 partial passes and 11 environment blocks among 34 in-scope cases. Nine other cases were deferred. The twelve menu checks are included in their parent cases. The retained UAT-1219-A fixtures remain available for investigation.

| Finding | Follow-up |
|---|---|
| F1 and F5 | Pending accounts need an active role before sign-in. Reauthenticate after session invalidation and verify the current permissions. |
| F2 | Default Quickstart scopes enabled library enrollment. The authorized operator saw standard and FAQ documents, the denied exception was absent and the control operator got no hits. Organization rules still require trusted synchronization. |
| F3 | Governance capabilities, decision search and redacted JSON export returned 200. |
| F4 | The reviewed ticket query passed offline verification and published v1. A separate Quickstart fix populated the empty model and assistant catalogs. |
| F6 | Connector debugging remains simulation-only. Exercise live calls through the authorized employee runtime. |

The retained Quickstart deployment published one local chat profile and two ReAct assistants at version 1. Browser discovery confirmed both. The existing UAT employee remained a draft. No member or role received automatic grants. Fifty isolated tests passed, including publication rollback, repeated startup, viewer denial, authorized knowledge retrieval and same-conversation withdrawal.

For S3, X2, X3a and G5a select the ticket assistant with the current reviewed release and a conversation-owned ticket. For X1 and X4 use the separate policy assistant with explicit tool and library permissions. Record the synthetic QS-14 result separately from UAT policy content. The full operator comparison, ticket ownership and version-change trials remain open. Preserve the original run counts until those trials and fixture reconciliation are complete. Acceptance remains unsigned.
