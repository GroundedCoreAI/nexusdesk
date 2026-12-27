# P0 Technical Design

- T-1. Keep team jobs and diagnostics out of customer traffic while retaining transactional execution and authorization. (G-1, FR-1, AC-1)
- T-2. Display scoped workload, trends and empty states in the support dashboard. (G-2, FR-2, AC-2)
- T-3. Claim a waiting conversation, reply and resume automated service. (G-3, FR-3, AC-3)
- T-4. Link tickets and application records to the appropriate conversation. (G-4, FR-4, AC-4)

Keep existing routes, menu permissions, tenant scope and single-agent release compatibility.

Use customer_only=true for /conversations and /agents/counts. Reuse conversation/customer_scope.py for workspace and owner restrictions. Exclude historical ai-team- traffic and console runs. Team submission shares conversation/execution.py in the caller transaction.

GET /conversations/overview accepts days and offset in minutes. Trends count creation dates, while totals reflect current states. The current offset also applies over DST changes. Pending approvals open the earliest unexpired item.

GET /handoffs accepts cid and waiting_first. GET /tickets accepts cid, tid and open_only. Both lists keep the 100-row limit. Only show authorized links. Application records use the first available runtime_conversation_id. Roll back both UI and backend together without changing history.
