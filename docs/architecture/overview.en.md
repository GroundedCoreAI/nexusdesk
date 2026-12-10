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
