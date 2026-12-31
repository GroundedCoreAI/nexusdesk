# NexusDesk sandbox delivery plan

> Status · Architecture approved on 2026-12-19. Phase 0–3 A/B/C controlled integration acceptance signed off as **Pass** by JackChow on 2026-12-26 (A 20/20, B `b2412.3` 28/28, C `c1226b / c1226.5` 5/5 worksheet & 23/23 evidence). Production execution stays disabled pending separate production release approval.<br>
> Final reports · [A/B](server-integration-retest-report-20261225-b2412.3.zh-CN.md) · [C](server-integration-retest-report-C-20261226-c1226b.zh-CN.md) · [Operations closeout](C-20261226-c1226b-closeout.md) · [中文结案](C-20261226-c1226b-closeout.zh-CN.md) · [Final evidence](C-20261226-c1226b-final.csv). Both temporary QA windows are closed.<br>
> Created · 2026-12-19<br>
> Basis · Owner priority of execution isolation before business simulation, checkout `618862e`, [execution safety](../agent-execution-platform-v2/phase-6-security-reliability-events/05-acceptance-plan.md), [Skill packaging](../skill-capability-library/phase-3-skill-packaging/03-technical-design.md) and [Codex package staging](../employee-skill-engines/phase-5-codex/03-technical-design.md)<br>
> Revised · 2026-12-19 · Owner requested a single open-source sandbox. OpenSandbox replaces the proposed custom runner.<br>
> Revised · 2026-12-19 · Compared CubeSandbox with OpenSandbox for the current development host and a future Linux production deployment.<br>
> Revised · 2026-12-19 · Preserve a future CubeSandbox integration behind one application interface. Only OpenSandbox is planned for the first release.<br>
> Revised · 2026-12-19 · Align with the sandbox architecture and baseline platform rules. Scope access by grants and roll back through releases.<br>
> Revised · 2026-12-19 · Incorporate the [architecture review](../../architecture/sandbox/sandbox-architecture-review.md) and align recovery and verification requirements.<br>
> Revised · 2026-12-19 · Add durable ReAct steps, sandbox diagnostics and historical replay.<br>
> Revised · 2026-12-19 · Split out SDK qualification and trace the signed review to implementation, test and acceptance tasks.
>
> Revised · 2026-12-20 · [Test report](phase-0-opensandbox-compatibility/06-test-report.md) · [Acceptance decision](phase-0-opensandbox-compatibility/07-acceptance-report.md) · [Linux retest matrix](phase-0-opensandbox-compatibility/retest.md). Phase 0 remains pending_env. Live Phase 1B dispatch remains blocked.

> Revised · 2026-12-20 · [Local verification across phases](local-verification.md)

> Revised · 2026-12-22 · [Server business integration plan](server-integration-test-plan.md) · [中文测试计划](server-integration-test-plan.zh-CN.md) · [Retest worksheet](server-integration-test-record.csv). The [controlled F6 trial](f6-controlled-trial.md) used an isolated application and real execution. Production dispatch remains disabled. Report production regression, controlled execution and dedicated qualification separately.

> Revised · 2026-12-24 · [Business retest](server-integration-retest.md) · [中文复测手册](server-integration-retest.zh-CN.md) · Isolated application checks available. Remote execution and dedicated qualification pending.

See the [overall architecture](../../architecture/sandbox/sandbox-architecture.en.md) for the platform boundary and deployment decisions.

## Roadmap

Execution isolation is the first product priority. Start with the SDK trial and the shared diagnostics work. The simulation team can prepare fixtures and probes in parallel. Each phase has its own decision. In case IDs the prefix identifies the phase. In the review table P0 and P1 findings denote severity.

| Phase | Goals | Requirements | Design | Tests | Acceptance | Tasks |
|---|---|---|---|---|---|---|
| 0 · OpenSandbox compatibility | [01 Goals](phase-0-opensandbox-compatibility/01-business-goals.md) | [02 Scope](phase-0-opensandbox-compatibility/02-requirements.md) | [03 Design](phase-0-opensandbox-compatibility/03-technical-design.md) | [04 Cases](phase-0-opensandbox-compatibility/04-test-plan.md) | [05 Gates](phase-0-opensandbox-compatibility/05-acceptance-plan.md) | [08 Tasks](phase-0-opensandbox-compatibility/08-implementation-breakdown.md) |
| 1 · Execution isolation | [01 Goals](phase-1-execution-isolation/01-business-goals.md) | [02 Scope](phase-1-execution-isolation/02-requirements.md) | [03 Design](phase-1-execution-isolation/03-technical-design.md) | [04 Cases](phase-1-execution-isolation/04-test-plan.md) | [05 Gates](phase-1-execution-isolation/05-acceptance-plan.md) | [08 Tasks](phase-1-execution-isolation/08-implementation-breakdown.md) |
| 2 · Business simulation | [01 Goals](phase-2-business-simulation/01-business-goals.md) | [02 Scope](phase-2-business-simulation/02-requirements.md) | [03 Design](phase-2-business-simulation/03-technical-design.md) | [04 Cases](phase-2-business-simulation/04-test-plan.md) | [05 Gates](phase-2-business-simulation/05-acceptance-plan.md) | [08 Tasks](phase-2-business-simulation/08-implementation-breakdown.md) |

### Delivery sequence

| Work | Entry | Deliverable and handoff |
|---|---|---|
| 0 · T1–T7 | Dedicated Linux and synthetic fixture | Qualify one pinned combination. Block 1B on unresolved isolation, ownership or expiry. |
| 1A · T1–T5 | Approved architecture, current migration head | Ship private steps, authorized paging and Run Inspector compatibility. Hand the store to 2B after T4 and renderer after T5. |
| 1B · T6–T12 | Phase 0 control evidence, 1A storage and reader | Verify asynchronous Skill testing, cancellation, recovery and separate diagnostics before agent use. |
| 1C–1D · T13–T16 | Proven 1B and sufficient synchronous deadline | Bind one calculation, prove database-only replay, revoke grants, rehearse rollback and decide Phase 1. |
| 2A · T1–T5 | Synthetic scenarios and read-only selectors | Prepare tripwires, mock tools and scripted or explicitly authorized gateway mode. |
| 2B–2C · T6–T11 | 2A and shared 1A contracts | Reopen simulations and prove zero business effects without OpenSandbox, job tables or Phase 1 rollout. |

### Evidence and release

1. Follow 08 in dependency order. Keep 02, 03 and 04 aligned when resolving a discrepancy. Record each executed case in `06-test-report.md` with location, environment, outcome and evidence. Create `07-acceptance-report.md` only after evaluating the 05 scenarios and hard gates. One owner may execute and record the decision.
2. Treat [production and rollback](../../architecture/sandbox/sandbox-architecture.en.md#8-delivery-and-acceptance) as a release checklist for each applicable phase. Match the tested SHA, component pins, target scope and grant set. Release only the verified capability. Keep untrusted multi-tenant execution disabled pending independent security and operations approval bound to SHA, tenants, batch, evidence and revocation criteria.
3. On an isolation, scope or cleanup failure, stop new admissions, revoke affected grants and reconcile on the original deployment. Verify removal or quarantine unresolved slots. For simulation, cancel in-flight work and clear the client state. Preserve scoped evidence, roll back the application and verify existing Skill tests, preview and Run detail. Never switch execution backends as a recovery shortcut.

## Background

Two operations require different guarantees. A support agent may calculate a refund amount from supplied line items. The script needs CPU and scratch space. It has no reason to hold a payment credential. An operator may then rehearse issuing the refund. A simulated tool can describe the intended change without contacting the payment system, even when no script runs.

The existing application provides the authorization, evaluation and Skill layers. Paths below are relative to `backend/src/agent_platform/`.

| Existing path | What it does | Missing guarantee |
|---|---|---|
| `core_platform/agent_execution/host/runtime_host.py`, `resource_manager.py`, `docker_sandbox_provider.py` | Supervises trusted targets, builds container plans and tracks cleanup | Host admission currently passes the run ID and spec without classifying uploads. The Docker probe checks daemon availability. Disk accounting is approximate. |
| `business_capabilities/skill_library/importing.py`, `classification.py`, `codex_packages.py` | Inspects archives, derives weight from files, rechecks published pins and stages native Codex packages | Staging files for a read-only CLI and explicitly executing a script have different contracts. Business risk labels are advisory. |
| `business_capabilities/skill_library/testing.py`, `service.py` | Tests Skill definitions, blocks write actions and supplies release evidence | A passing definition test does not demonstrate that the packaged program ran. |
| `business_capabilities/customer_service/service_apps/service.py` | Preview uses actual sessions, queue and ledger. Write availability depends on request and release rules. | Suppressing write skills still leaves live dependencies and persisted debug traffic. |
| `applications/platform_runtime/runtime_factory.py`, `business_capabilities/evaluation/service.py` | Evaluation injects MockTools into RuntimeEngine | The model is still bound. Evaluation schemas need narrowing to the selected application and actor. |

## Principles

1. Keep model calls, permissions and business effects in NexusDesk. Give a program bounded data and receive untrusted data back.
2. Adopt [OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) as the single external sandbox service. Use its official Python SDK. No NexusDesk runner, container control, scheduler or new sandbox implementation.
3. Keep the existing trusted runtime unchanged. Neither LocalSandboxProvider nor DockerSandboxProvider is a fallback for this integration. No Docker socket in NexusDesk.
4. Reuse evaluation MockTools for all Phase 2 tools, including calculations. Any later real calculation in a simulation requires a separate scope decision and the same qualified execution path.
5. Scope every call by tenant, business, workspace, actor and immutable version. Separate controlled testing from approval for untrusted workloads.

## Selection record

The target is the existing Python backend and Docker Compose deployment. The local development machine uses Apple Silicon and Docker Desktop. Verify each pinned component and the full network policy on the target platform. Only offline SDK probes have run. Linux qualification remains open.

| Candidate | Deployment consideration | Decision |
|---|---|---|
| [OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) | Apache-2.0, Docker and Kubernetes, asynchronous Python SDK, lifecycle, command, file and egress APIs | Select for a controlled pilot. |
| [E2B Runtime](https://github.com/e2b-dev/runtime) | Embed offers single-host Firecracker on Linux with KVM | Revisit only if mandatory VM isolation changes the host requirements. |
| [Kubernetes Agent Sandbox](https://github.com/kubernetes-sigs/agent-sandbox) | Kubernetes custom resources and controllers | No existing cluster requirement. |
| [CubeSandbox](https://github.com/TencentCloud/CubeSandbox) and [AgentENV](https://github.com/kvcache-ai/AgentENV) | Linux virtualization and snapshot-oriented workloads | Additional host requirements for the current pilot. |
| [microsandbox](https://github.com/superradcompany/microsandbox) | Local microVM runtime, including Apple Silicon | Attractive for desktop-first workloads. Prefer a shared server with existing Docker integration here. |
| [Agent Substrate](https://github.com/agent-substrate/substrate) | Identity, networking and stateful agent hosting | Broader platform than the isolated calculation requirement. The source screenshot does not uniquely identify this project. |

Do not combine multiple platforms. Treat cold start, image pull, execution and destruction times as separate observations during the pilot. Defer pools, snapshots, fork and cross-job reuse until measured demand and verified tenant separation justify them.

### CubeSandbox or OpenSandbox

Select OpenSandbox for the reviewed Skill pilot. The decision depends on the first workload and available infrastructure. The pilot needs short disposable sessions, bounded files and no workload egress. There is no requirement to clone a running machine.

| Decision factor | CubeSandbox | OpenSandbox |
|---|---|---|
| Isolation | [Each sandbox has its own guest kernel](https://github.com/TencentCloud/CubeSandbox/blob/master/docs/architecture/overview.md). | [Standard Docker shares a host kernel. Kata provides a guest VM](https://github.com/opensandbox-group/OpenSandbox/blob/main/docs/guides/secure-container.md) using the same SDK. |
| Host | [Linux with KVM](https://github.com/TencentCloud/CubeSandbox/blob/master/docs/guide/bare-metal-deploy.md), including ARM64 Linux. The [PVM route](https://github.com/TencentCloud/CubeSandbox/blob/master/docs/guide/pvm-deploy.md) involves a host kernel change and reboot on x86_64. | [Docker quick start](https://open-sandbox.ai/getting-started/) for development. Verify ARM64 images, endpoint routing and egress on Docker Desktop. Kata needs its own compatible host configuration. |
| Integration | [E2B-compatible commands and files](https://github.com/TencentCloud/CubeSandbox/blob/master/docs/guide/tutorials/examples.md). [Snapshot, rollback and clone](https://github.com/TencentCloud/CubeSandbox/blob/master/docs/guide/snapshot-rollback-clone.md) use the Cube SDK. | [Official async Python client](https://open-sandbox.ai/sdks/python) fits FastAPI. Use explicit destruction and a finite TTL. |
| Operations | Review [management endpoint hardening](https://github.com/TencentCloud/CubeSandbox/blob/master/docs/guide/network-hardening.md) and explicitly configure [timeouts](https://github.com/TencentCloud/CubeSandbox#quick-start). | Authenticate the server, isolate execution endpoints and require [DNS and IP controls](https://open-sandbox.ai/guides/network-security). The built-in egress sidecar supports Kata and excludes gVisor. |

Reopen the decision before implementation if arbitrary tenant code requires per-job VMs from day one and a dedicated Linux virtualization fleet is available. Compare CubeSandbox against OpenSandbox with Kata on equivalent hosts. Measure the same Skill from submission through verified teardown, separating image pull, creation, file transfer, execution and cleanup. No published startup figure establishes end-to-end NexusDesk performance. Use one runtime service per deployment. Keep the [application interface](phase-1-execution-isolation/03-technical-design.md#application-interface) independent of either SDK. A future CubeSandbox implementation requires its own adapter and acceptance evidence. Changing the server URL alone is insufficient. Keep all business writes simulated through existing MockTools.

## Review decisions and evidence

The [team review](../../architecture/sandbox/sandbox-architecture-review.md) approved the architecture for task breakdown and development. Its three follow-up items are included below. The evidence column names planned cases. See the [local verification record](local-verification.md) for the subset exercised.

| Finding | Decision | Planned evidence |
|---|---|---|
| P0-1 | Persist intent before create, verify metadata lookup, hold uncertain capacity through expiry and require evidence of absence. | P0-IT-04, P0-IT-05, P1-IT-06, P1-UT-06 |
| P0-2 | Retry read-only verification, isolate the affected job first, pause only its workspace Skill after repeated failures and recheck on demand. | P1-IT-07, P1-UT-06 |
| P1-1 | Require Linux network evidence. Requalify on Kata before adopting it. | P0-IT-02, P1-IT-02, P1-CM-04 |
| P1-2 | Pin a standard-library profile. Separate asynchronous testing from synchronous tools. Record full lifecycle P95 for calibration. | P0-CM-02, P1-IT-08, P1-UT-07 |
| P1-3 | Instrument from snapshot resolution through final asynchronous work. Require zero forbidden calls and database changes. | P2-IT-05, P2-CM-01 |
| Follow-up 1 | Phase 1 T1–T4 own the shared steps migration, writer and reader. Phase 2 T6 consumes them without a new revision. | P1-CM-01, P2-CM-03 |
| Follow-up 2 | Phase 1 T10–T11 serialize due checks across status polls after process loss. | P1-UT-06, P1-IT-07 |
| Follow-up 3 | Phase 1 T4/T11 and Phase 2 T7 expose resource-specific, read-only step pages. | P1-IT-11, P2-IT-06 |

## Shared observability contract

[Section 9 of the architecture](../../architecture/sandbox/sandbox-architecture.en.md#9-run-details-and-durable-react-replay) defines the shared, private step store and the Run Inspector contract. Phase 1 covers live ReAct calls and standalone Skill tests. Phase 2 stores simulation-only diagnostics under its own authorization boundary. Both use one additive migration independent of the OpenSandbox service. P1-IT-09 through P1-IT-11 and P2-IT-06 require replay from PostgreSQL without repeating any execution.

## Exclusions

No arbitrary terminal, on-demand dependency installation, live refund path, browser automation, general Codex isolation claim or new Kubernetes dependency. Require separate approval and verified stronger isolation before accepting untrusted multi-tenant workloads. No change to existing production routing is implied.

## Review guide

Use the [SDK acceptance plan](phase-0-opensandbox-compatibility/05-acceptance-plan.md) to qualify the environment. Check [execution acceptance](phase-1-execution-isolation/05-acceptance-plan.md) C4 for integration evidence and C5 for database-only replay. Check [simulation acceptance](phase-2-business-simulation/05-acceptance-plan.md) C1 for zero effects and C2 for independent access and rollback.

## Development sequence update · 2026-12-20

The owner requested implementation across phases before joint testing. Phase 0 qualification now gates real execution and release. Develop 1B–1D and 2 with synthetic fixtures, inert defaults and no production credentials. The original acceptance findings remain in force. Run focused checks during development and defer the combined environment exercise until the Linux candidate exists.

[Application retest after the server review](phase-3-application-retest/01-business-goals.md)

> Revised · 2026-12-25 (b2412.3, final A/B) · [A/B retest report](server-integration-retest-report-20261225-b2412.3.zh-CN.md) · [Filled record](server-integration-test-record-20261225-b2412.3.csv) · A 20/20 pass; B 28/28 pass (IT-2-06, IT-1B-04, F6-11, F6-16, O-6, O-7 closed); C pending at this stage.

> Revised · 2026-12-26 (c1226b / c1226.5, final C) · [C c1226b QA report](server-integration-retest-report-C-20261226-c1226b.zh-CN.md) · Operations completed [exit-code review and early recovery](C-20261226-c1226b-closeout.md) · [中文结案](C-20261226-c1226b-closeout.zh-CN.md) · [Final checklist](C-20261226-c1226b-final.csv) · All 8 items recorded without hold; 5/5 worksheet pass, `proxy_credentials_absent=true` and `child_fd_limit_bytes=1024` confirmed; 23/23 evidence items reviewed within the fixed-fixture scope. Production execution remains disabled.

> Archived · 2026-12-26 · Superseded intermediate iteration reports and process sheets (2026-12-24, 2026-12-25, C initial `hold`, c1226.2, c1226.3, c1226.4, and c1226b worksheet/evidence) were moved to Trash after sign-off; the original 22 evidence JSON exports under `~/nd-qa-evidence/` remain intact.

> Signed off · 2026-12-26 · A/B/C controlled integration acceptance **Passed** (Acceptance Owner: **JackChow**). Updated [Phase 0](phase-0-opensandbox-compatibility/07-acceptance-report.md), [Phase 1](phase-1-execution-isolation/07-acceptance-report.md), [Phase 2](phase-2-business-simulation/07-acceptance-report.md), and [Phase 3](phase-3-application-retest/07-acceptance-report.md) acceptance reports. Production sandbox execution stays disabled pending separate release authorization.
