# Sandbox v2 · Phase 7 · Extend tools under scoped policies — Design

> Proposed · 2026-12-27 · P1 · [Requirements](02-requirements.md) · [Architecture](../../../architecture/sandbox/codex-opensandbox.en.md) §§ 2, 3, 5 · [Roadmap](../README.md)

## Change surface

| Repository path | Responsibility |
| --- | --- |
| [`backend/src/agent_platform/core_platform/agent_execution/host/network_policy.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/host/network_policy.py) | Reuse destination decision logic |
| [`backend/src/agent_platform/core_platform/agent_execution/capability/resolver.py`](../../../../backend/src/agent_platform/core_platform/agent_execution/capability/resolver.py) | Intersect image and task permissions |
| [`backend/src/agent_platform/business_capabilities/skill_library/importing.py`](../../../../backend/src/agent_platform/business_capabilities/skill_library/importing.py) | Validate package declarations |
| `sandbox/images/codex/Dockerfile` (proposed) | Add separately qualified tool layers |

## Data and migration

Use manifest versions and 0124 output references, no new tables. Reuse destination rules as policy inputs only. Enforce them at the remote network boundary. Pin the search source and capture provenance in private Run metadata.

## Control flow

Select a signed-off tool manifest before admission. Keep search discovery separate from page navigation. Start browsers only on demand. Apply controls to redirects, subresources, downloads and DNS changes. Register tools only when the matching grant and binary are both present. Use distinct permissions for the registry, public web and enterprise sites. Preserve image digests and reviewed Skill dependencies in receipts.

| Decision | Required behavior | Failure response |
| --- | --- | --- |
| FR-1 | Start Chromium only when required. Authorize search, navigation, each redirect, download and private site independently. | Deny unauthorized hosts, metadata and private destinations even after DNS changes. |
| FR-2 | Load verified OCR and FFmpeg tools on demand under a bounded resource policy. Record tool versions. | Stop excess work and withhold incomplete exports. |
| FR-3 | Check the published dependency lock and approved source before any install. Keep system packages in the build pipeline. | Reject unlocked packages, public fallback and writes outside the task. |

## Configuration and evidence

AGENT_OPENSANDBOX_BROWSER_ENABLED = false, AGENT_OPENSANDBOX_PACKAGE_INSTALL_ENABLED = false. Declare runtime controls in [`backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py`](../../../../backend/src/agent_platform/core_platform/platform_services/platform_settings/settings.py) and mirror non-secret examples in [`backend/.env.example`](../../../../backend/.env.example). Use the [shared trust rules](../README.md#shared-rules) for identity, models, tools and storage.

## Verification

| Layer | Focus |
| --- | --- |
| Unit | Browser and research, Media, Dependencies |
| Integration | Controlled HTTPS site with redirects, authorized search fixture, private package mirror, synthetic image and short media clip |
| Regression | Reproducible research, media and package policy evidence and the [test matrix](04-test-plan.md) |

## Rollout and rollback

Entry: [Phase 5](../phase-5-files-office/05-acceptance-plan.md). Use isolated fixtures first. Disable the affected grant, drain that image and restore its qualified predecessor. Remove transient dependencies with each instance.
