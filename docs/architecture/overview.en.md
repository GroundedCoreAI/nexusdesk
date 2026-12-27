# NexusDesk Architecture and Capability Planning Index

NexusDesk is a Python modular monolith with an asynchronous LangGraph Runtime, PostgreSQL, and a React console. The code is organized into four layers: Core Platform, Extension Contracts, Business Capabilities, and Applications. See [Agent Execution Platform v2](agent-execution-platform-v2.en.md) for the target architecture; the refactor decisions and acceptance evidence are documented in [Architecture Refactor Requirements](../requirement/architecture-refactor/README.md).

## Four-layer architecture

```text
agent_platform/
├── core_platform/
│   ├── agent_runtime/
│   ├── tool_gateway/
│   ├── policy_harness/
│   ├── extension_platform/
│   └── platform_services/
├── extension_contracts/
├── business_capabilities/
│   └── sample_operations/  # sample capability implementation
└── applications/
```

- **Core Platform**: Runtime, Tool Gateway, Policy, plugin lifecycle, and shared platform services.
- **Extension Contracts**: Tool, capability, policy, event, UI Extension, and Runtime Binding contracts.
- **Business Capabilities**: Customer service, approval, knowledge, memory, and other domains.
- **Applications**: API, workers, seeders, and dependency composition roots. Platform-runtime endpoints live in `applications/platform_runtime/api/` (`routes` for the HTTP surface, `schemas` for request/response models, `deps` for service-group accessors, `authorization` for platform-surface ownership checks, `execution_credentials` for the execution credential lifecycle) and business endpoints live under `applications/<business>/`. `application_factory` mounts the platform surface once before the business surfaces, including the notification centre and execution credentials; `BusinessRegistry` only mounts business surfaces, so every platform endpoint appears exactly once in both single-business and multi-business entrypoints.

## Capability and platform-service index

| Area | Architecture baseline |
|---|---|
| Authorization | [Unified Authorization Architecture](authorization/authorization-architecture.en.md) (English summary) · [Chinese full baseline](authorization/authorization-architecture.md) |
| AI Assistant | [Overall architecture](ai-assistant/nexusdesk-ai-assistant-v2.en.md) · [Permission and capability](ai-assistant/assistant-permission-and-capability-v2.en.md) · [Platform observability](ai-assistant/platform-observability-v2.en.md) |
| Agent Execution | [Agent Execution Platform v2](agent-execution-platform-v2.en.md) |

The English summaries are the required English documentation entry points. The Chinese files remain synchronized working versions; when either language changes, update the corresponding summary in the same pull request.

See the linked README files in the Chinese source document for the current detailed planning index. The planning documents cover current status, ownership, contracts, boundaries, constraints, UI, implementation stages, and acceptance criteria.

The shared development and extension rules are documented in [Capability Development and Platform Extension Rules](../development/module-development.en.md). Operational documentation is available in the [Platform Guide](../guides/platform.md) and [Runtime](runtime.md). Current implementation status comes from the code and section 1 of each module README; early delivery and validation snapshots are kept in the [historical archive](../archive/README.en.md).

## Architecture rules

The diagram and planning tables describe collaboration responsibilities, not direct imports. Models and tools are injected through composition roots. Applications compose the system but do not own platform or domain implementations. The system remains a modular monolith; no immediate microservice split is required.

## Baseline capabilities are standard equipment, not gated

Baseline platform capabilities are the minimum bar for a running system, not options. Authorization decisions, execution orchestration, memory loops, knowledge retrieval, Skill execution, streaming delivery, observability and event persistence are wired at process start and always in effect. **No environment variable, configuration field, or operator switch may turn one off, degrade it, or reduce it to record-only.**

- **Failures must surface, never be masked.** An unavailable baseline capability is a severe system defect: startup must fail, or the Run must fail with a stable error code, and a human fixes it. A switch that skips the broken path so the system "looks like it works" is not allowed.
- **No admission gates.** There is no `off / shadow / enforce` staging mode, and no readiness, kill-switch or rollback flag that can return an already-effective capability to a non-effective state. Rollout and rollback happen through releases and migrations, not configuration.
- **Settings describe deployment shape and tuning only.** Endpoints, credentials, scopes, limits, timeouts, retention windows and provider selection belong here, as do the `seed_*` switches that separate business data from demonstration data. They decide how a capability is wired and how much it may use, never whether it exists. The authoritative statement is the `Settings` class docstring.
- **Retired keys are guarded.** `backend/tests/test_platform_settings.py` pins the deleted `AGENT_*` keys. Because `Settings` uses `extra="ignore"`, a leftover template line is swallowed silently, so a new field must never reintroduce a deleted switch in any form.

A proposed configuration field has exactly one review question: **can it make a baseline capability stop working, start working later, or only record instead of apply?** If the answer is yes, the field is not allowed.
