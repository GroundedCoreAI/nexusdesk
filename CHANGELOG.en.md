# Changelog

[简体中文](CHANGELOG.md) · English

Versions map to `v`-prefixed Git tags and follow [Semantic Versioning](https://semver.org/). During `0.x`, releases follow feature batches: `x` is the batch and `y` is a fix.

## v0.4.0 — 2026-12-27

This fourth feature release expands NexusDesk from customer support to AI workforce and team collaboration. Users can assign work, follow handoffs and collect deliverables in a personal workspace. Administrators configure engines, skills and data access for each role.

### Added

**AI employees, teams and personal workspace**

- Assign employee numbers automatically, draft profiles with a model, set work status and upload or reset employee and team avatars. Load official employees, teams, skills and knowledge bases, and bind the bundled system assistant automatically.
- Select an employee or team for dispatch, review and document delivery. Export results as DOCX, XLSX or PPTX. Follow run timing, delegation, resource use and live Codex subagent activity in the conversation.
- Browse deliverables and private attachments in one library. Convert long text to attachments and reuse conversation materials across turns and delegated tasks. Document reading enforces size and content limits.

**Execution engines and controls**

- Run employees with native ReAct or Codex CLI according to their published configuration. Bind published instruction skills or install Codex skill packages per engine. Resume Codex threads by conversation.
- Added Codex App Server support for streaming events, interactive controls, follow-up instructions and session recovery under controlled validation.
- Added managed execution credentials, isolated working directories, Docker sandboxing and network egress controls. Run leases, durable events, replay gap indicators and usage records help operators recover and diagnose interrupted work.

**Knowledge, memory and access control**

- Added MinerU parsing, draft vector indexing and an optional Wiki workspace. Compile pages asynchronously, edit drafts, review and publish revisions, inspect history, diagnose health and evaluate retrieval.
- Choose RAG, Wiki or combined retrieval per employee and knowledge base. Protected knowledge checks access before retrieval and ranking. Directory scope and tool grants constrain runtime access.
- Browse local departments and synchronized directories in one tree. Manage resource scopes, page access and workspace roles in the permissions console. Assistant bindings and connector grants receive additional checks.

**Business applications and self-hosting**

- Redesigned the Connector Center. Open Platform applications support unique names, archival and purging. Service applications show which exits still reference each published version.
- Added team routing, outcome analytics, industry scenario packs and business context for human support agents. Quickstart includes the Star Mall support example.
- Added a single-image demo, production deployment archives and a common command interface (`demo`, `init`, `doctor`, `quickstart`, `deploy`). Added image and documentation publishing workflows, sharded PostgreSQL tests and expanded daily checks.

### Changed

- The console manages configuration and governance. The personal workspace brings recent chats, pending work and run history together. Customer Memory is now Customer Management. Memory search falls back to keywords without an embedding profile.
- Manage model gateway egress hosts in the console. `AGENT_MODEL_GATEWAY_ALLOWED_HOSTS` extends the built-in allowlist. Administrator initialization and first-login password changes now follow a common flow.
- OpenAPI and health responses report application version `0.4.0`. Plugin compatibility is versioned separately.

### Fixed

- Restored persistent session binding after failures or timeouts. Prevented early event stream closure from cancelling runs and peer recovery from reclaiming live processes.
- Fixed execution credential ciphertext length limits, demo credential paths and Codex sandbox user namespace creation in Quickstart.
- Fixed duplicate recent chats, missing avatar editor translations and partial Open Platform updates clearing the delivery target.

### Breaking changes and upgrade notes

1. Before upgrading from v0.3.0, back up PostgreSQL, persistent files and credential encryption keys. Test migration from `0052_memory_tasks_tenant_index` to `0121_wiki_governance` and restoration in isolation. Rolling back the image leaves the database schema unchanged.
2. Compare your configuration with the [backend example](backend/.env.example). Remove obsolete switches including `AGENT_AUTHORIZATION_MODE`, `AGENT_KNOWLEDGE_ACL_MODE`, `AGENT_MONITOR_ENABLED` and `AGENT_CODEX_CLI_PERSISTENT_SESSIONS_ENABLED`. Clients of `/agents/execution-config-flags` should consume Codex version metadata.
3. Check `AGENT_CODEX_ALLOWED_VERSIONS`, `AGENT_CODEX_TRUSTED_TENANTS` and credential grants. After migration, verify existing sessions, employee publishing, knowledge access, connectors and business applications.

### Known limitations

- Codex defaults to CLI. App Server validation tenants must also be trusted. Wiki is disabled by default and existing RAG retrieval remains available.
- Quickstart relaxes seccomp restrictions for the Codex sandbox. Keep these settings out of production. Demo data is for evaluation only.

## v0.3.0 — 2026-11-01

Third feature batch: the plugin platform architecture V2 refactor (four root directories, runtime namespace, business scope isolation, and architecture gates), agent memory system phase 7 (observability and alerting), and moving the full test suite and architecture gates into CI.

### Added

**Plugin platform architecture V2**

- The backend is consolidated into four root directories: `core_platform/` (platform capabilities), `business_capabilities/` (business capabilities), `applications/` (business application assembly), and `extension_contracts/` (plugin contracts); the previous `apps/`, `modules/`, `platform/`, and `integrations/` directories are gone.
- The application entry point moved to `agent_platform.applications.customer_service.main:app`; the Dockerfile, `deploy/`, and documentation were updated in step.
- Business resource scope isolation is in place: tenant / business / resource scope columns were added across resources, conversations, tickets, approvals, knowledge, memory, and audit data (migrations 0042–0050).
- New tables for plugin configuration versions and plugin runtime state (migrations 0043–0044) provide a configuration baseline and runtime state for plugin extensions.
- Added the architecture gate `scripts/check_architecture.py`: it verifies the four root directories exist, legacy directories are gone, and Core does not depend on business or application code; CI enforces it.
- Memory injection now goes through a port, closing the Core boundary so platform capabilities no longer depend on business modules.

**Agent memory system phase 7 (observability and alerting)**

- Memory observability: task duration columns, maintenance completion audits, and retrieval-mode events; new `memory_summary` health sections and alert list API (migrations 0051–0052).
- Added a memory alert rule engine and a periodic worker alert scan; the console observability page gained grouped memory metric cards and an alert list.
- Observability and alert aggregation now have tenant indexes, activity probing is split into a dedicated EXISTS, and performance and execution-plan tests pass on ten-thousand-item datasets.
- The quickstart now seeds observability and alert demo data.

**Engineering and process**

- New requirement-lifecycle documentation skill: business goals, requirements, technical design, test plan, acceptance plan, and test/acceptance reports.
- Dependency updates: langgraph 1.2.14 and langgraph-sdk 0.4.6.
- Added phase 7 test and acceptance reports (bilingual) and synchronized the post-refactor startup, worker, and directory-migration docs.

### Changed

- The full test suite moved to CI: backend unit and postgres groups run in parallel (pytest-split), and local pre-commit checks stay fast.
- The AI PR review pipeline was adjusted: automatic triggering and the policy check run are paused and related configuration is cleaned up.
- Commit standard: any automatically appended Claude/Anthropic co-author attribution is rejected.

### Known limitations

- The plugin platform directory refactor is a breaking internal change: custom scripts, images, or deployment configs that reference the old module paths must be updated.
- Demo mode still uses a simulated model and **does not represent real answer quality**; it is not connected to real order systems and offers no real OCR or GPU inference.
- The production topology does not terminate TLS itself; a host or ingress proxy must do it.
- Real Parser / Milvus / S3 integration is not complete yet; see [module delivery](docs/modules-delivery.md).
- The project is under active development and is not production ready.

### Upgrade notes

Database migrations run automatically when the container starts (52 migrations cumulative in this release) and **cannot be rolled back** — reverting the image does not revert the schema. This release adds 11 migrations (0042–0052); back up the database before upgrading. For the module path changes see the four-root directory notes under Added; custom start commands must switch to `agent_platform.applications.customer_service.main:app`. See [database migrations](docs/database-migrations.md).

## v0.2.0 — 2026-10-26

Second feature batch: streamed answers, the agent memory system (phases 1–6), native channel integrations, member and access management, an evaluation workbench, AI-assisted PR review, and a CI/CD pipeline that separates test deployments from formal releases.

### Added

**Streamed answers**

- Model deltas stream in real time to the console over LISTEN/NOTIFY, and to the public API and embedded chat widget as well.
- Run traces are organised as rounds rather than raw events and can be opened directly from an answer; time-to-first-character is recorded.

**Agent memory system (phases 1–6)**

- Rolling summaries: conversation summary storage plus a memory task queue, with summaries updated as the conversation progresses.
- Customer profiles: customer identity resolution and profile/preference memory; repeated memory-item decisions return 409.
- Event memory: a MemoryStore (pgvector / TSVECTOR implementations), event writing and routing, a built-in `memory_search` tool, and idle-cycle maintenance.
- Memory governance: PII masking, protection flags, delete/merge, rule scanning and confidence decay, plus a governance console UI.
- Switches and visualisation: memory feature toggles, injection explainability (injection logs), and optional demo datasets seeded at server startup.
- The memory worker is split into a standalone container topology; the console surfaces event memory and commitments.

**Channels and access**

- Native channel integrations with channel workers; the channel tab is named for what it carries and its translations are complete.

**Members and permissions (P0)**

- Member management and session management; audit records capture the real client IP (including behind proxies), with paginated tables.

**Evaluation workbench**

- Agent evaluation panel, case workbook import, and a cross-agent quality board, rendered with antd Table.

**Conversation workbench**

- An agent entry page with per-agent stats and a scoped workbench; the conversation list can be filtered by agent.

**Engineering and release**

- Branch governance: `integration` is the default branch, rulesets protect `main`/`integration`, and CODEOWNERS enforces review of sensitive paths.
- Added the AI PR review pipeline (phases 1–3): policy-driven risk checks, PR context collection, LLM review, bilingual review comments, and configurable model timeouts.
- CI/CD V2 separates test deployments from formal releases: pushes to `integration` deploy to the test server after CI succeeds and identify images by commit SHA, while `main`, formal tags, and GitHub Releases never trigger a server deployment.
- Dependency update: pypdf was upgraded to 6.21.2, with the release and deployment tests updated accordingly.
- The quickstart defaults to the pgvector image; new AGENTS.md entry point and team-standard skills (commit standard, dev workflow, and more).
- New brand mark (orbit logo with gradient wordmark); the quickstart pre-fills the demo sign-in form.

### Changed

- **The quickstart no longer injects an admin token for identity-less requests**: unauthenticated API calls are rejected. The demo account password is still the public default, so put real authentication (basic auth or an IP allowlist) in front when binding beyond the loopback address.

### Known limitations

- The demo uses a mock model and **does not represent real answer quality**; it does not connect to real order systems and provides no real OCR or GPU inference.
- The production topology does not terminate TLS itself; the host or an ingress proxy is expected to.
- Real parser, Milvus, and S3 integrations have not been validated end to end. See [module delivery notes](docs/modules-delivery.md).
- The project is under active development and is not production ready.

### Upgrade notes

Database migrations run automatically when the container starts (41 migrations cumulative in this release) and **cannot be rolled back** — reverting the image does not revert the schema. Upgrading from v0.1.0 is a straight image pull and restart; on a self-hosted PostgreSQL, vector retrieval uses pgvector by default with no extra middleware. See [database migrations](docs/database-migrations.md).

## v0.1.0 — 2026-10-09

First runnable release. The core customer-service flow is complete and usable.

### Added

**Platform capabilities**

- Agent configuration and execution: configure and publish agents, then run reasoning and tool calls through an asynchronous LangGraph ReAct loop.
- Knowledge base and retrieval: ingest documents, configure chunking, preview content, build vector indexes, and test retrieval quality.
- Unified model access: manage connections, catalogs, and versioned profiles for Chat, Embedding, Rerank, OCR, and speech models.
- Business tool integration: connect business APIs and manage call credentials, parameters, and execution permissions.
- Human collaboration and tickets: conversation takeover plus ticket drafting and confirmation.
- Channels and application access: connect through channel endpoints and application APIs, including the embedded chat widget and enterprise identity login (OIDC, WeCom, DingTalk, Feishu).
- Observability and evaluation: review execution records, tool calls, and evaluation results.

13 domain modules and 29 database migrations. The console ships in Simplified Chinese, Traditional Chinese, English, and Hindi.

**Deployment topologies**

- `quickstart`: two containers (app plus PostgreSQL), no model key required, ships with a mock model.
- `production`: four long-running services (web, API, runtime worker, knowledge worker) plus a one-shot migration task. Middleware is reused from an existing PostgreSQL, Milvus, and MinIO rather than started again.

**Seeded data**

- Sample support setup: knowledge base, model profile (published), agent (published v1), and a `sample-support` conversation, ready to chat with out of the box.
- Nine industry case sets: 9 knowledge bases, 18 agent drafts, and 36 documents, each marked as fictional and prefixed with `[案例]`.
- Case agent prompts are organised in three layers: conduct rules, writing style, and per-industry voice. Behaviour constraints stay separate from phrasing, so the model does not recite its own guardrails back to the user.

**HTTPS for the quickstart demo**

- The quickstart bundle ships its own private CA and server certificate, generated when the container starts. Reaching the demo over a LAN IP or an internal hostname is therefore still a secure context, so secure-only APIs such as `crypto.randomUUID` and `navigator.clipboard` behave normally.
- The leaf certificate is re-issued automatically when the host list changes or it nears expiry, while the CA stays the same, so an already imported `ca.crt` never needs to be imported again.

### Known limitations

- The demo uses a mock model and **does not represent real answer quality**. It does not connect to real order systems and provides no real OCR, vector search, or GPU inference.
- The demo injects an admin-role token for requests that carry no identity. **Do not expose it to the public internet**; if you must widen the bind address, restrict the source with a firewall.
- The production topology does not terminate TLS itself; the host or an ingress proxy is expected to.
- Real parser, Milvus, and S3 integrations have not been validated end to end. See [module delivery notes](docs/modules-delivery.md).
- The project is under active development and is not production ready.

### Upgrade notes

This is the first release, so there is no upgrade path. Database migrations run automatically when the container starts and **cannot be rolled back** — reverting the image does not revert the schema, so migrations must stay forward compatible (new columns nullable or defaulted, dropped columns removed over two releases). See [database migrations](docs/database-migrations.md).
