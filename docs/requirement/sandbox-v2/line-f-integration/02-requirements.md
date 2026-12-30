# Line F · Requirements

## User stories
Operators need observable remote readiness. Authors need a private, cancellable run with verifiable outputs.

## Requirements
FR1 (G1) Retire CLI packaging, detection, mounts and targets. A disabled or failed gateway cannot fall back.
FR2 (G2) Match the execution ID, lease, principal, policy, digest, limits and expiry before staging. Issue only scoped gateway tickets.
FR3 (G2–3) Reject ambiguous ownership, unsupported sessions or untrusted file transfers. Interrupt a command before destroying its owned instance.

## Acceptance
AC1 No CLI in the rebuilt app. AC2 Exercise the official SDK lifecycle and private gateway with a scoped caller. AC3 Verify cancellation, unknown outcomes and unchanged non-Codex services.
