# Technical Design

Use the workspace session client, VITE_WORKSPACE_ID with default fallback and the verified profile. Reuse console team types at compile time. Read /ai-teams and /team-tasks. POST a UUID and revision, then poll owner-only detail by hash until terminal. No schema change. Deploy the workspace bundle with the matching team backend. Restore the previous bundle for rollback.
