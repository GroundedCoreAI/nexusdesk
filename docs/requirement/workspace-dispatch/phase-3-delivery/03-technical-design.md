# Technical Design

Apply Alembic through 0107_workspace_delivery before deploying the API and frontend-workspace. The migration stores materials, review history, the first reviewed output snapshot and the revision link on ai_team_tasks. Existing tasks start with a pending delivery state, displayed only on completion. A downgrade drops these columns. Back up data before rollback.

GET /conversations?workspace_history=true restricts workspace channel rows by creation actor, authorization and scope. Employee thread selection is local per user and agent. GET /team-tasks adds q and delivery plus active and exception status groups. Managed summaries omit personal file data and output previews.

POST /ai-teams/{team_id}/tasks accepts up to three materials as name and text. Supported extensions are txt, md, csv and json. Serialized references count against 8000 characters for a single executor or 5000 for collaboration. Input stays separate from the original instruction. Every step receives the references as untrusted data. The browser previews escaped text and saves the authorized task payload as a file.

The control endpoint accepts approve, accept, return and revise. The submitting operator performs both approval and acceptance. Review history records actor, request ID, note and timestamp. Revision reuses the dispatch gate, original materials and assignments and creates a new task in the same transaction as the source link. Normal retry and rerun retain their previous meaning. Notifications compare the six latest task states to a browser-local read marker. No email or external message is sent.
