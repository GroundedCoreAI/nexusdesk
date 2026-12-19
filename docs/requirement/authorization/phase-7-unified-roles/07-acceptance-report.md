# Phase 7 · Local acceptance record

[Open the console](https://127.0.0.1:46437/#/workspace-authorization?section=roles) · [Test evidence](06-test-report.md) · [Acceptance criteria](05-acceptance-plan.md)

The retained project `nexusdesk-qa-retain-quickstart-authz-20261212` runs image `phase7-scope-1797687424473` at `0112_roles_service_merge`. Only app was recreated. App `46db2bcfbe13`, PostgreSQL `ddfb497cc10e` and mock-business `57cd7eb3e90e` are healthy. All volumes were retained.

## Customer service integration follow-up

The first update enabled the bundled catalog using the existing Quickstart demo setting. The final replacement had no environment drift. The authenticated readiness check, customer summary, analytics, tickets, handoffs, enterprise overview and workspace menu requests succeeded. The unauthenticated readiness endpoint returned HTTP 401 as expected.

Database comparisons before and after the updates matched for 12 roles, 31 assignments, 8 action mappings, 16 resource rules, 9 knowledge ACL bindings and the non-activity account fields of 17 users. The three existing employees and the existing model profile also matched. The catalog contributed 25 employees, 10 real-time service teams, 18 published Skills, 16 knowledge libraries and 6 application examples. The second startup created no additional employees or applications.

Two existing accounts with handoff management but no conversation read access remain unable to read or operate the queue. No extra permissions were granted. Review the intended duties before assigning conversation read access. The retained database had no tickets or handoffs before this update. Write isolation was tested on isolated PostgreSQL fixtures.

## Earlier 0111 verification

| Area | Result |
|---|---|
| Local deployment | Compose environment matched the retained app. The replacement targets only app; PostgreSQL, mock-business and volumes remain in place. |
| Historical equivalence | 66 available authorization/member/bootstrap events were replayed over 65 transaction-time boundaries from a read-only copy downgraded to 0110 and compared with 0111. 34,299 original action checks, 39,861 fine-grained mapped action checks, 1,696 resource decisions and 18,656 menu decisions were evaluated. All action and object decisions matched. The 938 legacy-default menu entries hidden for missing required actions were each reviewed as an intentional restriction. |
| Async revocation | Parameterized coverage exercised all five persisted worker action types at resume and completion, including retried work. Denied actions did not launch tools or publish completion. Local and SSO sessions, knowledge disclosure, Skill execution, team dispatch/control/review and approval routes also have revocation or independent-action checks. |
| Conflict and atomicity | X was denied by the matching rule while Y stayed available, and the menu deny was honored. Batch preview identified the deny source; confirmation, idempotency and rollback after simulated audit failure passed. |
| Localization and interaction | The four authorization views were exercised with zh-CN, zh-TW, en and hi. 22 authorization-console browser cases and 26 workspace browser cases passed. Nine live Quickstart regression cases passed, including the four localized page workflows in one authenticated session. After final deployment, the multilingual console smoke case passed again. Keyboard operation, focus return, dirty drafts, workspace switching, audit retry/pagination and narrow/compact layouts passed. |
| Other regression | The broad authorization PostgreSQL run produced 270 passes and one test-harness failure because a settings preference request omitted its workspace header. The test was corrected and the affected settings/identity/worker/role suites then passed 33/33. Architecture, Ruff, TypeScript, 5,152 locale keys and production build passed. |

## Limits for formal sign-off

The historical replay compares only what the retained installation can prove. It contained no authorization-decision records, runtime runs, staff identities or knowledge ACL bindings, so actual historical request outcomes and those absent policy sources cannot be replayed. The replay script refuses unrecognized or unsupported source rows. Its X/Y resource and menu cases are deterministic decision checks rather than recovered historical requests. Expired, scheduled, disabled and revoked assignment windows are covered by isolated migration and live authorization tests.

The retained instance contains one workspace. Cross-workspace, concurrency and rollback cases ran in isolated databases. Admin remains a tenant-wide protected assignment. The live browser verifies four locales against this instance. Compact viewport testing uses the CSS-equivalent 200% layout because browser-level operating-system zoom was not available in the automated runner. Local acceptance does not certify a production cutover.
