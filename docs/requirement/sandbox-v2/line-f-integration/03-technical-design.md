# Line F · Technical Design

## Changes
Assemble Codex independently of the generic resource provider. The SDK uses one HTTPS management origin. Model and tool listeners stay private.

## Data and flow
Reuse 0123, 0123a and 0124. Reserve a specific attempt before creation. Verify the selected instance before binding. Stream bounded events, revoke grants on terminal publication and recover against the original endpoint.

## Configuration and rollout
Require explicit remote enablement, pinned workload, policy and private ingress. Close admission on rollback. Retain cleanup access and previous records. Do not restore a local fallback.
