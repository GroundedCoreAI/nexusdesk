# Design

Store sparse overrides by group. A PostgreSQL transaction checks the revision and records history. Each run reads a stable snapshot. Secrets stay outside the settings tables.

Queue deadlines are fixed at admission. The lower of the agent and platform round limits applies. The deployment semaphore caps concurrent HTTP tools per worker.

Skill tests read all input, output and timeout limits at the start. Workspace expiry is fixed when the task ends. Event cleanup applies the retention policy of the tenant that owns each run. Monitoring prunes the current tenant’s records and applies deployment defaults to global alerts.

Removing overrides restores deployment defaults. Rolling back settings cannot recover deleted data.
