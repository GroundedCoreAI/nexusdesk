# NexusDesk architecture · Running Codex in OpenSandbox

> Design proposal · 2026-12-27 · Baseline `64e507ad` · [简体中文](codex-opensandbox.md)

**Each NexusDesk installation connects to one independently managed OpenSandbox service. Each Codex execution attempt gets a private, temporary sandbox.** The service survives across tasks. Instances are reclaimed after execution. Authorized files and project results persist separately.

Digital employees can analyze spreadsheets, prepare documents, develop software and operate browsers. NexusDesk governs data access, external actions and delivery. OpenSandbox isolates execution. Codex plans tasks, invokes tools and checks results inside the instance.

## 1. System boundaries

~~~mermaid
flowchart LR
    subgraph ND[NexusDesk]
        O[Orchestrator] --> A[Codex Adapter]
        R[ReAct / Skill test] --> C[Approved calculation]
        A --> S[OpenSandbox SDK]
        C --> S
        A --> F[Attachments / Artifacts]
        A --> E[Run events / Audit]
        P[Scoped inference proxy]
        T[MCP gateway] --> G[Tool Gateway / Approval]
    end
    P --> M[Model provider]
    S -->|Authenticated HTTPS| H[OpenSandbox Server]
    H --> X[Codex sandbox]
    H --> Y[Offline Python sandbox]
    X -->|Run identity| P
    X -->|Scoped requests| T
~~~

| Component | Responsibility | Authority boundary |
|---|---|---|
| NexusDesk | Reuse the Agent Execution Platform for orchestration, identity, approvals, model routing, files and audit | Enforce authorization and hold long-lived secrets |
| OpenSandbox Server | Receive platform calls through the official async SDK and manage instances, limits, file transfer and destruction | Only trusted dispatchers reach the management API |
| Codex instance | Run CLI or App Server, shell, children, Skill scripts, compilers, browsers and document tools | Access only current task data and approved network destinations |

Integrate OpenSandbox through the existing Codex adapter. Docker operates beneath OpenSandbox. **Exclude a generic execution environment interface and any parallel local or direct Docker path for Codex.** The in-sandbox `/workspace` is simply a directory for task files.

ReAct orchestration stays on the platform. Reviewed calculations and Codex share OpenSandbox but use separate instances, images, grants and network policies. Simulations use mocks and replay reads stored evidence. Neither dispatches real sandbox work.

## 2. Independent deployment and images

Keep `sh nexusdesk quickstart`, `sh nexusdesk deploy` and the matching PowerShell commands. Both installation modes share the deployment package and SDK integration.

| Scenario | Installation | Upgrade behavior |
|---|---|---|
| Quickstart and single-host production | Default to `bundled`. The launcher manages a separate `<project>-opensandbox` Compose project with dedicated management network, keys, certificates and state volume | Create once and verify on subsequent deployments. Routine app updates leave the service running |
| Enterprise production | Prefer `external`. Run the same service on a dedicated host and connect over HTTPS | App deployment checks connectivity and compatibility. The external operator owns service lifecycle and upgrades |

**One deployment bundle contains images with distinct roles.** Office tools can change independently of the management service, and OpenSandbox upgrades can leave the NexusDesk image intact.

| Image | Contents and ownership |
|---|---|
| Official Server, execd and egress | Pin compatible versions and digests for distribution through a private registry. Server persists and manages the helper components |
| `nexusdesk/sandbox-codex` | Build the system base, common tools and Codex as layers. Publish the final task image initially |
| Existing offline image | Preserve the approved Python entry point, amount validation and offline policy. Never inherit Codex permissions |

Service health, qualification of images and isolation policy, and task authorization are independent conditions. Installation alone grants no production access. Shared hosts retain common risks. Verify stronger isolation and network compatibility before admitting untrusted tenants.

### 2.1 Startup latency and user experience

**Keep image downloads off the user request path by default.** Pre-pull pinned workload and helper images on execution nodes and check cache readiness before admission. External operators own pre-pulling. The app checks readiness only. Report missing images as preparing or unavailable. Start heavy applications such as browsers and LibreOffice on demand.

| Scenario | Recommended policy | Trade-off |
|---|---|---|
| Quickstart or light use | Cache images, keep zero idle instances and create on demand | Saves idle resources but still requires creation and health checks |
| Busy production | If creation still dominates cached starts, evaluate the SDK’s `SandboxPoolAsync`. Trial one blank standby for the most common configuration | Trade idle resources for faster allocation. Bound capacity using hit rate, wait time and idle cost |
| Bursts | On a confirmed pool miss, create on demand via OpenSandbox within quota. Queue excess work with cancellation | Resolve uncertain claims before allocating another instance |

**Only prewarm clean instances that have never processed user work.** Partition by deployment, image digest, resources and isolation policy. Exclude files, sessions, private Skills and task credentials. Record claim intent, bind one attempt exclusively and recheck health, ownership and remaining lifetime before staging. Destroy after use and drain obsolete versions or policies. Workers share claim state and a capacity budget. Disable pooling if exclusive claims cannot be guaranteed.

After admission, prepare the authorized file list in parallel with allocation. Display queue, allocation, file preparation and Codex startup from actual events. Time queueing, allocation to healthy, input transfer, Codex initialization and first model response separately. Report P50/P95 by cache state, warm hit and file size. **Initial optimization target** is P95 within 10 seconds from allocation start until inputs are staged and Codex can accept work for cached images, no queue and inputs totaling at most 1 MiB. Measure first model response and total user wait separately. This is an unmeasured target and carries no release gate.

## 3. Tools and Skills

The common image covers four types of work. Use measured demand, image size and resource use to decide whether heavy tools deserve separate images under the same service.

| Work | Representative tools | Deliverable |
|---|---|---|
| Development | Git, Python, Node.js, build and test tools | Reusable project snapshots, changes and test results |
| Office and analytics | LibreOffice, CJK fonts, openpyxl, pandas, DuckDB, PDF tools | Documents, spreadsheets and slides checked for rendering, formulas and content |
| Browsing and research | Playwright, Chromium and authorized search | Screenshots, test reports and research with sources |
| Images and media | OCR, image tools and FFmpeg | Extracted text and converted media |

The image manifest records tools and versions. The Skill library supplies methods and quality rules. Stage approved Skill versions read-only. Effective capabilities intersect engine support, verified tools, platform policy, agent configuration and current grants. Installed tools confer no business authority. Disable dynamic installation by default. When authorized, require approved sources, pinned dependencies and task-private directories.

## 4. Delivering and reusing results

Consider a request to analyze a sales CSV, deliver an editable workbook and revise it later.

1. **Authorize and allocate.** Check user, tenant, agent version, attachment and Skill access. Select the image, model and limits. Record intent and correlation ID before claiming a standby or creating on demand. Verify the instance before use.
2. **Process in isolation.** Upload the selected CSV and approved Skills. Codex builds the workbook, recalculates formulas and checks totals. The platform receives progress, approval requests and redacted events.
3. **Deliver and reclaim.** Collect only declared regular files. Reject path escapes, links and excess data. Verify type, hash and access before publishing a download reference to private storage. Revoke temporary identity, destroy the instance and verify cleanup.
4. **Continue later.** To add a chart, reauthorize the previous workbook and load it into a fresh instance. Restore software projects from approved snapshots in the same way. Keep conversation history separate from file versions. Never restore entire home directories or credentials.

### 4.1 User data and S3

**Keep buckets and user directories unmounted by default.** NexusDesk owns durable files and versions. Codex works on local copies. Selecting two attachments should expose just those two inputs. Query knowledge and profile data through authorized tools without copying the user's entire data set.

[Attachment binding](../../../backend/src/agent_platform/business_capabilities/attachments/service.py) currently permits up to 10 files and 100 MiB total per Run, subject to type limits. [Original retrieval](../../../backend/src/agent_platform/business_capabilities/attachments/ingestion.py) already checks digests for database and S3 sources. Quickstart needs no extra object store for sandbox inputs. Production can persist originals, snapshots and artifacts in private S3 or compatible storage such as MinIO.

| Data | Local path | Access and retention |
|---|---|---|
| Authorized originals or earlier artifacts | `/workspace/input/` | Resolve by resource ID, version and digest. Stage via SDK, read-only to the execution user |
| Editable copies, source and temporary files | `/workspace/project/`, `/workspace/tmp/` | Local writes, builds and file locking. Reclaim caches, dependencies and scratch files with the instance |
| Deliverables and project snapshots | `/workspace/output/` | Collect, verify and publish new versions. Never sync back entire directories or overwrite originals |

**Large files and continued work.** Transfer only required versions after checking total bytes and disk budget. Bound concurrent transfers. If limits increase, prefer on-demand, digest-checked chunking through the platform to avoid buffering entire batches. Use attachment tools for summaries or search. Revocation stops new transfers and publication. Terminate and destroy the instance because copied bytes cannot be recalled.

**Consider read-only mounts only for large read-heavy datasets where repeated transfer dominates measured latency.** Trusted infrastructure must expose just the authorized objects, keep credentials outside the workload and verify access denial, revocation and unmount. Otherwise continue file transfer. Python SDK `1.3.1` Volume lists host, PVC and OSSFS, which does not establish native generic S3 mounting. [AWS Mountpoint](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mountpoint.html), for example, limits locking and in-place updates. Keep Office editing, Git and builds on local disk.

## 5. Security and failure handling

Treat generated code, uploads and third-party dependencies as untrusted. Assume code can read temporary identity inside the instance. Limit what that identity can request to the current grant and budget.

| Boundary | Rule |
|---|---|
| Identity and models | Use a private `CODEX_HOME` per attempt. A platform inference endpoint checks short-lived identity, model, budget and expiry and supplies provider credentials. No arbitrary upstreams or long-term keys inside the instance |
| External actions | Expose authorized tools through MCP. Tool Gateway checks resources and grants on every call. Bind risk-based approval to target and arguments. Deduplicate by operation ID |
| Network and host | Deny egress by default. Authorize inference, business tools, registries and browsing separately. Block management APIs, Docker socket, sensitive host directories, peers and databases. Bound CPU, memory, disk, processes, runtime and concurrency |
| Revocation or cancellation | Block calls, revoke temporary identity, interrupt execution and suppress late results. Check receipts for external actions already taken |
| Lost communication | Reconcile by correlation ID and ownership. Never blindly recreate, retry commands or delete unidentified instances. Track cleanup separately from task outcome. Keep uncertain reservations and alert |
| Upgrades and rollback | Drain new work, reconcile active attempts and preserve audit and cleanup. Restore only qualified remote versions. Otherwise keep Codex disabled while independent services continue |

## 6. Fit with the current checkout

[Existing acceptance](../../requirement/sandbox/README.md) covers offline calculations and simulation in a specific deployment. Codex currently depends on local RuntimeHost, read-only policies and loopback MCP. Three technical conditions determine readiness.

- **Transport.** CLI needs protected input and streaming output. App Server also needs authenticated bidirectional communication for approvals, interruption and resume. A single SDK command does not establish these capabilities. Keep unverified protocols disabled.
- **Models and tools.** The [current model route](../../../backend/src/agent_platform/core_platform/platform_services/model_gateway/codex_route.py) resolves an upstream and credential reference. A controlled inference endpoint and remote MCP channel are still needed. Never pass application loopback addresses or real credentials into sandboxes.
- **Isolation and recovery.** Existing calculations allow one outstanding reservation per deployment. Preserve this constraint and track Codex ownership, quotas, cleanup and deliverables separately. Verify network enforcement, accountable cleanup and tenant isolation on the target host.

Deployment references: [Official Compose example](https://github.com/opensandbox-group/OpenSandbox/blob/main/server/docker-compose.example.yaml) · [Configuration](https://open-sandbox.ai/getting-started/configuration) · [Runtime compatibility](https://open-sandbox.ai/guides/secure-container).
