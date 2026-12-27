# Protected Knowledge quickstart demo

Use a separate quickstart project for this synthetic check. The pilot uses the authenticated direct ReAct worker. The execution orchestrator and Phase 3 execution preparation must be disabled for this project.

```sh
NEXUSDESK_PORT=45833 \
NEXUSDESK_SEED_KNOWLEDGE_RUNTIME_DEMO=true \
AGENT_EXECUTION_ORCHESTRATOR_ENABLED=false \
AGENT_EXECUTION_PHASE3_ENABLED=false \
docker compose -p nexusdesk-knowledge-demo -f deploy/quickstart/compose.yaml \
  up -d --build --wait postgres app
```

1. Sign in using the quickstart administrator. Select **Authorization demo: protected knowledge** and start an employee conversation. The corresponding API creates a workspace conversation with `POST /api/v1/conversations` and sends turns to `POST /api/v1/conversations/{id}/messages`.
2. Ask for the **Demo policy**. The demo model returns the permitted 14-day standard returns excerpt. The restricted `RED-SAMPLE-5000` excerpt must be absent. The Run's `knowledge.retrieved` event contains source IDs and the published version.
3. Find the seeded KB's administrator SEARCH binding and revoke it through `DELETE /api/v1/knowledge-workspace/acl/bindings/{id}`. On the disposable demo project, the following query locates the binding without modifying the database.

   ```sh
   docker compose -p nexusdesk-knowledge-demo -f deploy/quickstart/compose.yaml \
     exec -T postgres psql -U nexusdesk -d nexusdesk -Atc \
     "SELECT b.id FROM knowledge_acl_bindings b JOIN knowledge_bases k ON k.id=b.target_id
      WHERE CAST(k.spec AS jsonb)->>'seed'='quickstart-protected-knowledge-v1'
        AND b.target_kind='KB' AND b.subject_type='ROLE' AND b.subject_id='admin'
        AND b.action='SEARCH' AND b.effect='ALLOW' AND b.status='ACTIVE'"
   ```

4. Send another message in the same conversation. The Tool denies the search and the next answer contains neither seeded policy excerpt. Reloading the previous visible transcript can still show the answer delivered before withdrawal. The stored transcript and the model's replay history have separate behavior.
5. Restart the same project with the same opt-in settings. The example and its scope are reused. The removed authorization stays revoked.

## Vector and hybrid ACL fixture

The same opt-in also seeds **Authorization demo: vector policy** on the standard pgvector Quickstart database. It publishes local demo embedding and reranking profiles. The existing **returns policy** library remains available for the separate Runtime replay scenario.

Resolve the vector library ID in the disposable project:

```sh
docker compose -p nexusdesk-knowledge-demo -f deploy/quickstart/compose.yaml \
  exec -T postgres psql -U nexusdesk -d nexusdesk -Atc \
  "SELECT id FROM knowledge_bases WHERE tenant_id='local'
   AND CAST(spec AS jsonb)->>'seed'='quickstart-protected-knowledge-vector-v1'"
```

With an authenticated administrator or operator session and `X-Workspace-ID: default`, call `POST /api/v1/knowledge-workspace/search` with the resolved ID:

```json
{
  "kb_ids": ["<vector library ID>"],
  "query": "Demo vector policy VECTOR-RESTRICTED",
  "mode": "hybrid",
  "top_k": 1
}
```

Run the same request with `"mode": "vector"`. The query exactly matches the explicitly denied document. Both modes return the permitted 15-day standard policy with a rerank score and no `VECTOR-RESTRICTED` excerpt. A viewer can send the same request and receives no items. Existing Quickstart volumes acquire this separate library on their next opted-in startup. Re-running the installer preserves customized or revoked ACLs on enrolled fixtures.

For browser-based configuration of business roles, Knowledge ACLs and reviewed Tool and Skill grants, use the [workspace authorization walkthrough](../phase-5-console-lifecycle/quickstart.md) on the same Quickstart deployment.

On the integration test server, repeat the scenario against the deployed candidate SHA using a dedicated demo instance. Keep production authorization modes and real workspaces outside this check.
