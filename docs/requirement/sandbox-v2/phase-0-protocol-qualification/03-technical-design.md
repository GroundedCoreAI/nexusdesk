# Sandbox v2 · Phase 0 · Qualify the remote protocols — Design

> Proposed · 2026-12-27 · P0 · [Requirements](02-requirements.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 1, 5, 6 · [Roadmap](../README.md)

## Change surface

| Repository path | Responsibility |
| --- | --- |
| [`qa/opensandbox/qualification.py`](../../../../qa/opensandbox/qualification.py) | Keep the offline candidate untouched |
| [`qa/opensandbox/test_compatibility.py`](../../../../qa/opensandbox/test_compatibility.py) | Add synthetic CLI and duplex probes |
| [`backend/src/agent_platform/core_platform/agent_execution/adapters/codex/app_server_transport.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/adapters/codex/app_server_transport.py) | Check protocol framing and interruption |

## Data and migration

No schema change. Store redacted evidence per endpoint, host isolation, policy and image digest tuple outside the existing offline qualification. Record supported, blocked or untested per protocol.

## Control flow

Keep qa/opensandbox/candidate.json dedicated to python-offline-v1. Use a distinct Codex candidate with synthetic credentials. Compare control-plane receipts with network and host observations. Prove input delivery without argv or prompt logging and test streaming before exit. Capture CLI and duplex results independently. A blocked duplex probe is a valid feasibility finding but blocks Phase 6. No working CLI path blocks Phase 1 qualification.

| Decision | Required behavior | Failure response |
| --- | --- | --- |
| FR-1 | Verify image, restricted egress, limits, expiry and authenticated management before transfer. | Reject unknown ownership and deny an unqualified tuple. |
| FR-2 | Feed synthetic input through stdin or an in-image fixed launcher and consume bounded JSON events. | Never put prompt or key in argv. Interrupt on deadline. |
| FR-3 | Probe a private authenticated stdio relay for initialize, turn, approval and interrupt. | Record a reproducible blocker and disable the protocol on unsupported transport. |

## Configuration and evidence

Test harness only, explicit disposable endpoint required. Use the [shared trust rules](../README.md#shared-rules) for identity, models, tools and storage.

## Verification

| Layer | Focus |
| --- | --- |
| Unit | Isolation, CLI transport, Duplex feasibility |
| Integration | Dedicated Linux Docker host, isolated gateway, synthetic model, SDK 1.3.1 and CLI 0.177.0 as trial inputs |
| Regression | Separate CLI and duplex verdicts with capability gaps and the [test matrix](04-test-plan.md) |

## Rollout and rollback

Entry: Independent fixture. Use isolated fixtures first. Remove only owned trial instances after verification. Invalidate the candidate evidence on any pin change. Keep unsupported protocols closed.
