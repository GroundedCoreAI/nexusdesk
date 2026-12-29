# Runtime Worker

运行：`uv run python -m agent_platform.applications.worker`。

从 PostgreSQL 领取任务，执行异步 Runtime，续租并检查取消。支持多个进程消费；单会话活跃运行受数据库唯一索引保护。配置与 API 共用环境变量。

# Memory Worker

运行：`uv run python -m agent_platform.applications.worker.memory`。

生产拓扑的独立常驻进程：认领 `memory_tasks` 异步记忆任务（会话摘要等），SKIP LOCKED + 120 秒租约 + 心跳续约 + reaper，多副本安全、可独立伸缩。quickstart/开发不经过此入口——`AGENT_EMBEDDED_WORKER=true` 时同一认领循环内嵌于 API 进程。摘要、抽取、事件、衰退与告警恒执行，没有部署级开关能让本进程空转，因此容器只会因自身故障而非配置而闲置。
# Channel Worker

独立运行：`uv run python -m agent_platform.applications.worker.channel`。

消费入站 outbox（`channel_inbound_events`）与出站投递队列（`channel_deliveries`），把外部聊天渠道的收发从 API 进程里拆出来，便于独立扩缩容与隔离第三方故障。两个循环都用 `FOR UPDATE SKIP LOCKED` 加租约领取，多副本安全。

quickstart/开发版保持嵌入：`AGENT_EMBEDDED_CHANNEL_WORKER` 未设置时跟随 `AGENT_EMBEDDED_WORKER`（默认 true，循环嵌在 API 进程）；生产设置 `AGENT_EMBEDDED_WORKER=false`（或显式 `AGENT_EMBEDDED_CHANNEL_WORKER=false`）后由本容器接管，API 不再启动这两个循环。

唤醒与并发：入站落库、出站入队与人工重放都在同一事务里 `pg_notify('channel_work')`，两个循环用共享 `LISTEN` 连接即时唤醒；`AGENT_CHANNEL_WORKER_POLL_SECONDS`（默认 5）是未收到通知或回收过期租约时的兜底轮询。每进程并发领取循环数由 `AGENT_CHANNEL_WORKER_CONCURRENCY`（默认 4）控制，`FOR UPDATE SKIP LOCKED` 保证同一行只被处理一次。

共享 token：各 provider 的 access token 走 `channel_access_tokens` 二级缓存（scope 用密钥哈希，不落明文），避免多副本各自向 provider 取 token。

# Scheduler Worker

Run `uv run python -m agent_platform.applications.worker.scheduler` with `AGENT_EMBEDDED_WORKER=false` after migrations. The production service uses the same image as the API and shares deployment settings. It does not need an execution volume or a listener port. With automation disabled the process waits in standby without connecting to PostgreSQL or reporting a scheduler role. A configuration change requires restarting the affected processes.

The API captures the acceptance event in the review transaction. The scheduler processes durable manual, calendar and acceptance occurrences through the automation dispatcher. Direct employee work enters a fresh, existing or plan-dedicated Workspace conversation. Team work enters the ordinary team task flow. Runtime workers execute admitted tasks. Existing team lifecycle handling stays in the API.

The scheduler subscribes to `task_plan_work` on the shared runtime Listener. Each committed plan change or new manual or acceptance occurrence can wake the current wait. The next due time, retry time and maximum fallback wait determine the timer. Both deployment modes detach the handler at shutdown without closing the shared listener. The runtime owns its connection.

The role heartbeat updates every 15 seconds. The latest successful poll is in `worker_heartbeats.detail.last_scan_at`. Role-level monitoring reports stale progress beyond the greater of three maximum fallback waits and the heartbeat timeout. The local `--healthcheck` uses a container-local progress marker so another replica cannot make a stuck container appear ready. Standby also refreshes its local marker. With multiple replicas, the role record describes aggregate availability.

See the [plan API](../../business_capabilities/task_automation/README.md) for schedule definitions, retry behavior and permissions.
