# Phase 5 · Authorization console lifecycle — Business goals

> Status: Scope agreed. Created 2026-12-12. Basis: authorization architecture §14 Phase 4 and the request for UI acceptance in standard Quickstart.

## Current gaps

Members can receive one fixed platform role. The Knowledge permission tab only displays workspace inheritance text. Tool and Skill grant provisioning relies on API calls and exact-release contracts.

## Goals

| ID | Goal | Success measure |
|---|---|---|
| G1 | Configure a new business audience in an existing workspace | An administrator creates a business role and assigns newly invited members in the browser. |
| G2 | Configure resource access in the browser | The administrator protects a new library and configures document, Tool, and Skill access with visible rules and revocation. |
| G3 | Verify real enforcement | Separate member sessions demonstrate default denial, access after grant, explicit denial, and removal in the next operation. |

Resource roles are workspace-scoped. Platform role management remains governed by the built-in permission matrix. Emergency authorization and production rollout remain under their existing contracts.

> Revision: 2026-12-12, registered workspace selector and independent Connector grants.

## Workspace and connector refinement

G4. Help administrators identify the workspace that owns a policy and manage resource rules from four dedicated tabs. A Connector rule controls all reviewed Tool calls routed through that connector within the selected workspace.
