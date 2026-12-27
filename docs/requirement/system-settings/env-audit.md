# 环境配置入口复核

以 1f8d43b 的模板及精简前本地备份为基线。按变量名去重，包含注释示例。仅记录键名与状态，不记录凭据或实际值。

已补齐 Codex、沙箱、身份与网络安全、记忆告警、Worker 和生产部署配置示例。原有本地配置与当前配置在排除进程变量后加载，210 个 Settings 字段完全一致。两种初始化脚本都生成 67 个唯一配置项，其中 16 个启用。模板差异按文本统计，示例消失不等于后端停止支持。

## backend/.env

原有 173 项，当前 59 项，其中启用 24 项。移除 117 项，新增 3 项。

|变量|用途|原状态|现状态|读取入口|文本比较|
|---|---|---|---|---|---|
|AGENT_API_TOKEN|管理令牌|注释|注释|后端环境变量|值有变化|
|AGENT_APPLICATION_TAB_ID|应用页签标识|注释|未列出|后端环境变量|—|
|AGENT_APPLICATION_TAB_SCOPE|应用页签范围|注释|未列出|后端环境变量|—|
|AGENT_ASSISTANT_PROFILE_SCOPE|助手配置范围|注释|未列出|后端环境变量|—|
|AGENT_AUTHORIZATION_CONTEXT_TTL_SECONDS|授权上下文有效期|注释|未列出|后端环境变量|—|
|AGENT_CS_ROUTING_HANDOFF_RULES|—|注释|未列出|部署或扩展|—|
|AGENT_CS_ROUTING_TRACE_ENABLED|—|注释|未列出|部署或扩展|—|
|AGENT_DATABASE_POOL_SIZE|数据库连接池大小|未列出|注释|后端环境变量|—|
|AGENT_EMBEDDED_CHANNEL_WORKER|内嵌渠道进程|未列出|注释|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_CACHE_CAPACITY|能力缓存容量|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_CACHE_RETRY_SECONDS|能力缓存重试间隔|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_DEPLOYMENT_IDENTITY|能力部署标识|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_POLICY_CACHE_SECONDS|策略缓存时间|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_POLICY_TIMEOUT_SECONDS|策略评估超时|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_POLICY_VERSION|能力策略版本|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_PROBE_CACHE_SECONDS|探测缓存时间|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_PROBE_MAX_CONCURRENCY|探测并发上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_PROBE_TIMEOUT_SECONDS|能力探测超时|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_WARM_REFRESH_SECONDS|能力预热刷新间隔|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CREDENTIAL_GRANT_TTL_SECONDS|凭据授权有效期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_EVENT_CLEANUP_INTERVAL_SECONDS|事件清理周期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_EVENT_RETENTION_DAYS|执行事件保留天数|启用|未列出|系统设置|—|
|AGENT_EXECUTION_OUTBOX_BATCH_SIZE|发件箱批量大小|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_OUTBOX_POLL_SECONDS|发件箱轮询间隔|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PARSER_MAX_DIAGNOSTICS_PER_MINUTE|解析器每分钟诊断上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PARSER_SAMPLE_MAX_BYTES|解析器样本字节上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_CANCEL_GRACE_SECONDS|进程取消宽限期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_KILL_TIMEOUT_SECONDS|进程终止超时|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_OUTPUT_MAX_BYTES|进程输出上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_RECONCILE_INTERVAL_SECONDS|进程对账间隔|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_WALL_TIMEOUT_SECONDS|进程总超时|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_RESOURCE_CPU_SECONDS|CPU时间配额|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_RESOURCE_MAX_PROCESSES|进程数上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_RESOURCE_SAMPLE_INTERVAL_SECONDS|资源采样周期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_SANDBOX_DOCKER_ALLOWLIST|沙箱网络白名单|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_SANDBOX_DOCKER_IMAGE|沙箱镜像|注释|注释|后端环境变量|值有变化|
|AGENT_EXECUTION_SANDBOX_DOCKER_PROXY_ENDPOINT|沙箱代理地址|注释|注释|后端环境变量|值有变化|
|AGENT_EXECUTION_SNAPSHOT_MAX_BYTES|快照字节上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_WORKDIR_CLEANUP_INTERVAL_SECONDS|工作目录清理周期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_WORKDIR_FAILED_RETENTION_SECONDS|失败任务工作目录保留时间（秒）|启用|未列出|系统设置|—|
|AGENT_EXECUTION_WORKDIR_MAX_BYTES|工作目录容量|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_WORKDIR_MAX_FILE_BYTES|单文件大小上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_WORKDIR_RETENTION_SECONDS|成功任务工作目录保留时间（秒）|启用|未列出|系统设置|—|
|AGENT_EXECUTION_WORKDIR_ROOT|工作目录根路径|启用|未列出|后端环境变量|—|
|AGENT_EXTENSION_LIFECYCLE_TIMEOUT_SECONDS|插件生命周期超时|注释|未列出|后端环境变量|—|
|AGENT_EXTERNAL_PLUGIN_DIRECTORY|外部插件目录|注释|未列出|后端环境变量|—|
|AGENT_KNOWLEDGE_DIRECTORY_SCOPE|知识目录范围|注释|未列出|后端环境变量|—|
|AGENT_KNOWLEDGE_EXTRACTED_CHARS|知识提取字符限制|启用|未列出|后端环境变量|—|
|AGENT_KNOWLEDGE_PGVECTOR_HNSW|向量索引|注释|未列出|后端环境变量|—|
|AGENT_KNOWLEDGE_UPLOAD_BYTES|知识文件大小限制|启用|未列出|后端环境变量|—|
|AGENT_KNOWLEDGE_VECTOR_BACKEND|向量后端|注释|注释|后端环境变量|值有变化|
|AGENT_MAX_MODEL_ROUNDS|模型轮次上限|启用|未列出|系统设置|—|
|AGENT_MAX_TOOL_CALLS|每次运行最多调用工具次数|启用|未列出|系统设置|—|
|AGENT_MEMORY_ALERT_COOLDOWN_MINUTES|告警冷却时间（分钟）|注释|未列出|系统设置|—|
|AGENT_MEMORY_ALERT_PENDING_BACKLOG_THRESHOLD|待处理任务积压阈值|注释|未列出|系统设置|—|
|AGENT_MEMORY_ALERT_PENDING_TASK_MAX_AGE_MINUTES|待处理任务最长等待（分钟）|注释|未列出|系统设置|—|
|AGENT_MEMORY_ALERT_VECTOR_FALLBACK_RATE|向量检索回退比例|注释|未列出|系统设置|—|
|AGENT_MEMORY_ALERT_WEBHOOK_URL|告警回调地址|注释|注释|后端环境变量|值有变化|
|AGENT_METRIC_RUN_COUNT_DAY|运行统计日期|注释|未列出|后端环境变量|—|
|AGENT_METRIC_RUN_COUNT_SCOPE|运行统计范围|注释|未列出|后端环境变量|—|
|AGENT_MODEL_API_KEY|模型密钥|注释|未列出|后端环境变量|—|
|AGENT_MODEL_BACKEND|模型后端|启用|未列出|后端环境变量|—|
|AGENT_MODEL_BASE_URL|模型地址|注释|未列出|后端环境变量|—|
|AGENT_MODEL_CREDENTIAL_KEY_FILE|模型凭据主密钥文件|未列出|注释|后端环境变量|—|
|AGENT_MODEL_GATEWAY_ALLOWED_HOSTS|模型网关允许主机|注释|注释|后端环境变量|值有变化|
|AGENT_MODEL_GATEWAY_CONCURRENCY|模型网关并发|启用|未列出|后端环境变量|—|
|AGENT_MODEL_GATEWAY_MEDIA_BYTES|网关媒体大小限制|启用|未列出|后端环境变量|—|
|AGENT_MODEL_GATEWAY_RESPONSE_BYTES|网关响应大小限制|启用|未列出|后端环境变量|—|
|AGENT_MODEL_NAME|默认模型|注释|未列出|后端环境变量|—|
|AGENT_MODEL_TIMEOUT_SECONDS|模型请求超时|启用|未列出|后端环境变量|—|
|AGENT_MODEL_USE_RESPONSES_API|Responses接口|启用|未列出|后端环境变量|—|
|AGENT_MONITOR_BUSINESS_INTERVAL_SECONDS|业务检查间隔（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_CPU_FAIL_RATIO|CPU 使用率严重|注释|未列出|系统设置|—|
|AGENT_MONITOR_CPU_WARN_RATIO|CPU 使用率预警|注释|未列出|系统设置|—|
|AGENT_MONITOR_DAILY_INTERVAL_SECONDS|每日检查间隔（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_FAST_INTERVAL_SECONDS|快速检查间隔（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_HANDOFF_FAIL_AGE_SECONDS|转人工等待严重（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_HANDOFF_WARN_AGE_SECONDS|转人工等待预警（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_INTEGRATION_INTERVAL_SECONDS|集成检查间隔（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_MEMORY_FAIL_RATIO|内存使用率严重|注释|未列出|系统设置|—|
|AGENT_MONITOR_MEMORY_WARN_RATIO|内存使用率预警|注释|未列出|系统设置|—|
|AGENT_MONITOR_MODEL_ERROR_WARN_RATIO|模型错误率预警|注释|未列出|系统设置|—|
|AGENT_MONITOR_MODEL_LATENCY_FAIL_RATIO|模型延迟增幅严重|注释|未列出|系统设置|—|
|AGENT_MONITOR_MODEL_LATENCY_WARN_RATIO|模型延迟增幅预警|注释|未列出|系统设置|—|
|AGENT_MONITOR_MODEL_PROBE_INTERVAL_SECONDS|模型探测间隔（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_MODEL_SUCCESS_FAIL_RATIO|模型成功率严重下限|注释|未列出|系统设置|—|
|AGENT_MONITOR_MODEL_SUCCESS_WARN_RATIO|模型成功率预警下限|注释|未列出|系统设置|—|
|AGENT_MONITOR_NOTIFICATION_RETENTION_DAYS|已关闭告警保留天数|注释|未列出|系统设置|—|
|AGENT_MONITOR_P0_CONFIRM_ROUNDS|P0 告警确认轮数|注释|未列出|系统设置|—|
|AGENT_MONITOR_P1_CONFIRM_ROUNDS|P1 告警确认轮数|注释|未列出|系统设置|—|
|AGENT_MONITOR_P2_CONFIRM_ROUNDS|P2 告警确认轮数|注释|未列出|系统设置|—|
|AGENT_MONITOR_PG_LATENCY_WARN_MS|数据库延迟预警（毫秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_POOL_FAIL_RATIO|连接池占用严重比例|注释|未列出|系统设置|—|
|AGENT_MONITOR_POOL_WARN_RATIO|连接池占用预警比例|注释|未列出|系统设置|—|
|AGENT_MONITOR_PROBE_FAIL_AGE_MINUTES|探测过期严重（分钟）|注释|未列出|系统设置|—|
|AGENT_MONITOR_PROBE_WARN_AGE_MINUTES|探测过期预警（分钟）|注释|未列出|系统设置|—|
|AGENT_MONITOR_PRUNE_INTERVAL_SECONDS|监控数据清理间隔（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_QUEUE_FAIL_AGE_SECONDS|队列等待严重（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_QUEUE_WARN_AGE_SECONDS|队列等待预警（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_QUOTA_FAIL_RATIO|配额消耗严重比例|注释|未列出|系统设置|—|
|AGENT_MONITOR_QUOTA_WARN_RATIO|配额消耗预警比例|注释|未列出|系统设置|—|
|AGENT_MONITOR_RECOVER_ROUNDS|恢复确认轮数|注释|未列出|系统设置|—|
|AGENT_MONITOR_REMINDER_MINUTES|重复提醒间隔（分钟）|注释|未列出|系统设置|—|
|AGENT_MONITOR_RUN_FAILURE_FAIL_RATIO|运行失败率严重|注释|未列出|系统设置|—|
|AGENT_MONITOR_RUN_FAILURE_WARN_RATIO|运行失败率预警|注释|未列出|系统设置|—|
|AGENT_MONITOR_SCAN_RETENTION_DAYS|监控扫描记录保留天数|注释|未列出|系统设置|—|
|AGENT_MONITOR_STALE_AFTER_SECONDS|监控数据过期时间|注释|未列出|后端环境变量|—|
|AGENT_MONITOR_TOOL_FAILURE_FAIL_RATIO|工具失败率严重|注释|未列出|系统设置|—|
|AGENT_MONITOR_TOOL_FAILURE_WARN_RATIO|工具失败率预警|注释|未列出|系统设置|—|
|AGENT_MONITOR_WORKER_HEARTBEAT_TIMEOUT_SECONDS|Worker 心跳超时（秒）|注释|未列出|系统设置|—|
|AGENT_OPERATOR_API_TOKEN|操作员令牌|注释|注释|后端环境变量|值有变化|
|AGENT_QUEUE_CAPACITY|排队容量|启用|注释|后端环境变量|—|
|AGENT_RUN_TIMEOUT_SECONDS|运行超时（秒）|启用|未列出|系统设置|—|
|AGENT_SEED_EXECUTION_GOVERNANCE_DEMO|初始化执行治理演示|注释|未列出|后端环境变量|—|
|AGENT_SEED_INDUSTRIES|初始化行业数据|注释|未列出|后端环境变量|—|
|AGENT_SEED_LOCALE|初始化语言|注释|未列出|后端环境变量|—|
|AGENT_SEED_SAMPLE_SKILLS|初始化示例技能|启用|未列出|后端环境变量|—|
|AGENT_SERVICE_APP_CONNECTION_TIMEOUT_MAX|应用连接超时上限|启用|未列出|后端环境变量|—|
|AGENT_SERVICE_APP_CONNECTION_TIMEOUT_SECONDS|应用连接超时|启用|未列出|后端环境变量|—|
|AGENT_SERVICE_APP_CREDENTIAL_KEY_FILE|业务凭据主密钥文件|注释|注释|后端环境变量|值有变化|
|AGENT_SERVICE_APP_DEFAULT_PAGE_SIZE|应用默认分页大小|启用|未列出|后端环境变量|—|
|AGENT_SERVICE_APP_EXAMPLES_ENABLED|业务应用示例|启用|未列出|后端环境变量|—|
|AGENT_SKILL_AI_PROFILE_ID|技能模型方案|注释|未列出|后端环境变量|—|
|AGENT_SKILL_AI_PROFILE_VERSION|技能模型版本|启用|未列出|后端环境变量|—|
|AGENT_SKILL_QUERY_CONTRACT_SCOPE|技能查询契约范围|注释|未列出|后端环境变量|—|
|AGENT_SKILL_TEST_MAX_INPUT_CHARS|测试输入字符上限|启用|未列出|系统设置|—|
|AGENT_SKILL_TEST_MAX_OUTPUT_CHARS|测试输出字符上限|启用|未列出|系统设置|—|
|AGENT_SKILL_TEST_TIMEOUT_SECONDS|测试超时（秒）|启用|未列出|系统设置|—|
|AGENT_TENANT_CAPACITY|租户容量|启用|注释|后端环境变量|—|
|AGENT_TOOL_CONCURRENCY|每个 Worker 的 HTTP 工具并发上限|启用|未列出|系统设置|—|
|AGENT_TOOL_SECRET_CRM|—|注释|未列出|部署或扩展|—|
|AGENT_VIEWER_API_TOKEN|只读令牌|注释|注释|后端环境变量|值有变化|

## backend/.env.example

原有 174 项，当前 58 项，其中启用 4 项。移除 119 项，新增 3 项。

|变量|用途|原状态|现状态|读取入口|文本比较|
|---|---|---|---|---|---|
|AGENT_API_TOKEN|管理令牌|注释|注释|后端环境变量|值有变化|
|AGENT_APPLICATION_TAB_ID|应用页签标识|注释|未列出|后端环境变量|—|
|AGENT_APPLICATION_TAB_SCOPE|应用页签范围|注释|未列出|后端环境变量|—|
|AGENT_APP_NAME|应用名称|启用|未列出|后端环境变量|—|
|AGENT_ASSISTANT_PROFILE_SCOPE|助手配置范围|注释|未列出|后端环境变量|—|
|AGENT_AUTHORIZATION_CONTEXT_TTL_SECONDS|授权上下文有效期|注释|未列出|后端环境变量|—|
|AGENT_AUTHORIZATION_GOVERNANCE_SCOPE|授权治理范围|注释|未列出|后端环境变量|—|
|AGENT_CODEX_ALLOWED_VERSIONS|Codex版本白名单|注释|注释|后端环境变量|值有变化|
|AGENT_CODEX_CLI_EXECUTABLE_PATH|Codex可执行文件|注释|注释|后端环境变量|值有变化|
|AGENT_CODEX_TRUSTED_TENANTS|Codex可信租户|注释|注释|后端环境变量|值有变化|
|AGENT_CS_ROUTING_HANDOFF_RULES|—|注释|未列出|部署或扩展|—|
|AGENT_CS_ROUTING_TRACE_ENABLED|—|注释|未列出|部署或扩展|—|
|AGENT_DATABASE_POOL_SIZE|数据库连接池大小|未列出|注释|后端环境变量|—|
|AGENT_EMBEDDED_CHANNEL_WORKER|内嵌渠道进程|未列出|注释|后端环境变量|—|
|AGENT_EMBEDDED_WORKER|内嵌运行进程|启用|注释|后端环境变量|—|
|AGENT_ENVIRONMENT|部署环境|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_CACHE_CAPACITY|能力缓存容量|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_CACHE_RETRY_SECONDS|能力缓存重试间隔|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_DEPLOYMENT_IDENTITY|能力部署标识|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_POLICY_CACHE_SECONDS|策略缓存时间|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_POLICY_TIMEOUT_SECONDS|策略评估超时|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_POLICY_VERSION|能力策略版本|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_PROBE_CACHE_SECONDS|探测缓存时间|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_PROBE_MAX_CONCURRENCY|探测并发上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_PROBE_TIMEOUT_SECONDS|能力探测超时|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CAPABILITY_WARM_REFRESH_SECONDS|能力预热刷新间隔|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CREDENTIAL_GRANT_TTL_SECONDS|凭据授权有效期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_CREDENTIAL_KEY_FILE|执行凭据密钥文件|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_EVENT_CLEANUP_INTERVAL_SECONDS|事件清理周期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_EVENT_RETENTION_DAYS|执行事件保留天数|启用|未列出|系统设置|—|
|AGENT_EXECUTION_OUTBOX_BATCH_SIZE|发件箱批量大小|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_OUTBOX_POLL_SECONDS|发件箱轮询间隔|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PARSER_MAX_DIAGNOSTICS_PER_MINUTE|解析器每分钟诊断上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PARSER_SAMPLE_MAX_BYTES|解析器样本字节上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_CANCEL_GRACE_SECONDS|进程取消宽限期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_KILL_TIMEOUT_SECONDS|进程终止超时|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_OUTPUT_MAX_BYTES|进程输出上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_RECONCILE_INTERVAL_SECONDS|进程对账间隔|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_WALL_TIMEOUT_SECONDS|进程总超时|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_RESOURCE_CPU_SECONDS|CPU时间配额|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_RESOURCE_ENFORCEMENT_REQUIRED|强制资源限制|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_RESOURCE_MAX_PROCESSES|进程数上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_RESOURCE_MEMORY_BYTES|内存配额|启用|注释|后端环境变量|值有变化|
|AGENT_EXECUTION_RESOURCE_SAMPLE_INTERVAL_SECONDS|资源采样周期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_RUNTIME_HOST_ID|执行主机标识|注释|注释|后端环境变量|值有变化|
|AGENT_EXECUTION_SANDBOX_DOCKER_ALLOWLIST|沙箱网络白名单|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_SANDBOX_DOCKER_IMAGE|沙箱镜像|注释|注释|后端环境变量|值有变化|
|AGENT_EXECUTION_SANDBOX_DOCKER_PROXY_ENDPOINT|沙箱代理地址|注释|注释|后端环境变量|值有变化|
|AGENT_EXECUTION_SANDBOX_PROVIDER|沙箱提供方|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_SANDBOX_REQUIRED|强制沙箱|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_SNAPSHOT_MAX_BYTES|快照字节上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_UNTRUSTED_TENANTS_ENABLED|非可信租户执行|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_WORKDIR_CLEANUP_INTERVAL_SECONDS|工作目录清理周期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_WORKDIR_FAILED_RETENTION_SECONDS|失败任务工作目录保留时间（秒）|启用|未列出|系统设置|—|
|AGENT_EXECUTION_WORKDIR_MAX_BYTES|工作目录容量|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_WORKDIR_MAX_FILE_BYTES|单文件大小上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_WORKDIR_RETENTION_SECONDS|成功任务工作目录保留时间（秒）|启用|未列出|系统设置|—|
|AGENT_EXECUTION_WORKDIR_ROOT|工作目录根路径|启用|未列出|后端环境变量|—|
|AGENT_EXTENSION_LIFECYCLE_TIMEOUT_SECONDS|插件生命周期超时|注释|未列出|后端环境变量|—|
|AGENT_EXTERNAL_PLUGIN_DIRECTORY|外部插件目录|注释|未列出|后端环境变量|—|
|AGENT_KNOWLEDGE_DIRECTORY_SCOPE|知识目录范围|注释|未列出|后端环境变量|—|
|AGENT_KNOWLEDGE_EXTERNAL_PARSER_FORMATS|外部解析格式|启用|注释|后端环境变量|—|
|AGENT_KNOWLEDGE_EXTRACTED_CHARS|知识提取字符限制|启用|未列出|后端环境变量|—|
|AGENT_KNOWLEDGE_INTERNAL_PARSER_FORMATS|内部解析格式|启用|注释|后端环境变量|—|
|AGENT_KNOWLEDGE_PARSER_MODE|解析模式|启用|注释|后端环境变量|—|
|AGENT_KNOWLEDGE_PGVECTOR_HNSW|向量索引|注释|未列出|后端环境变量|—|
|AGENT_KNOWLEDGE_S3_BUCKET|知识存储桶|注释|注释|后端环境变量|值有变化|
|AGENT_KNOWLEDGE_UPLOAD_BYTES|知识文件大小限制|启用|未列出|后端环境变量|—|
|AGENT_KNOWLEDGE_VECTOR_BACKEND|向量后端|注释|注释|后端环境变量|值有变化|
|AGENT_MAX_MODEL_ROUNDS|模型轮次上限|启用|未列出|系统设置|—|
|AGENT_MAX_TOOL_CALLS|每次运行最多调用工具次数|启用|未列出|系统设置|—|
|AGENT_MEMORY_ALERT_COOLDOWN_MINUTES|告警冷却时间（分钟）|注释|未列出|系统设置|—|
|AGENT_MEMORY_ALERT_PENDING_BACKLOG_THRESHOLD|待处理任务积压阈值|注释|未列出|系统设置|—|
|AGENT_MEMORY_ALERT_PENDING_TASK_MAX_AGE_MINUTES|待处理任务最长等待（分钟）|注释|未列出|系统设置|—|
|AGENT_MEMORY_ALERT_VECTOR_FALLBACK_RATE|向量检索回退比例|注释|未列出|系统设置|—|
|AGENT_MEMORY_ALERT_WEBHOOK_URL|告警回调地址|注释|注释|后端环境变量|值有变化|
|AGENT_METRIC_RUN_COUNT_DAY|运行统计日期|注释|未列出|后端环境变量|—|
|AGENT_METRIC_RUN_COUNT_SCOPE|运行统计范围|注释|未列出|后端环境变量|—|
|AGENT_MODEL_API_KEY|模型密钥|注释|未列出|后端环境变量|—|
|AGENT_MODEL_BACKEND|模型后端|启用|未列出|后端环境变量|—|
|AGENT_MODEL_BASE_URL|模型地址|注释|未列出|后端环境变量|—|
|AGENT_MODEL_CREDENTIAL_KEY_FILE|模型凭据主密钥文件|未列出|注释|后端环境变量|—|
|AGENT_MODEL_GATEWAY_ALLOWED_HOSTS|模型网关允许主机|注释|注释|后端环境变量|值有变化|
|AGENT_MODEL_GATEWAY_CONCURRENCY|模型网关并发|启用|未列出|后端环境变量|—|
|AGENT_MODEL_GATEWAY_MEDIA_BYTES|网关媒体大小限制|启用|未列出|后端环境变量|—|
|AGENT_MODEL_GATEWAY_RESPONSE_BYTES|网关响应大小限制|启用|未列出|后端环境变量|—|
|AGENT_MODEL_NAME|默认模型|注释|未列出|后端环境变量|—|
|AGENT_MODEL_TIMEOUT_SECONDS|模型请求超时|启用|未列出|后端环境变量|—|
|AGENT_MODEL_USE_RESPONSES_API|Responses接口|启用|未列出|后端环境变量|—|
|AGENT_MONITOR_BUSINESS_INTERVAL_SECONDS|业务检查间隔（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_CPU_FAIL_RATIO|CPU 使用率严重|注释|未列出|系统设置|—|
|AGENT_MONITOR_CPU_WARN_RATIO|CPU 使用率预警|注释|未列出|系统设置|—|
|AGENT_MONITOR_DAILY_INTERVAL_SECONDS|每日检查间隔（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_FAST_INTERVAL_SECONDS|快速检查间隔（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_HANDOFF_FAIL_AGE_SECONDS|转人工等待严重（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_HANDOFF_WARN_AGE_SECONDS|转人工等待预警（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_INTEGRATION_INTERVAL_SECONDS|集成检查间隔（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_MEMORY_FAIL_RATIO|内存使用率严重|注释|未列出|系统设置|—|
|AGENT_MONITOR_MEMORY_WARN_RATIO|内存使用率预警|注释|未列出|系统设置|—|
|AGENT_MONITOR_MODEL_ERROR_WARN_RATIO|模型错误率预警|注释|未列出|系统设置|—|
|AGENT_MONITOR_MODEL_LATENCY_FAIL_RATIO|模型延迟增幅严重|注释|未列出|系统设置|—|
|AGENT_MONITOR_MODEL_LATENCY_WARN_RATIO|模型延迟增幅预警|注释|未列出|系统设置|—|
|AGENT_MONITOR_MODEL_PROBE_INTERVAL_SECONDS|模型探测间隔（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_MODEL_SUCCESS_FAIL_RATIO|模型成功率严重下限|注释|未列出|系统设置|—|
|AGENT_MONITOR_MODEL_SUCCESS_WARN_RATIO|模型成功率预警下限|注释|未列出|系统设置|—|
|AGENT_MONITOR_NOTIFICATION_RETENTION_DAYS|已关闭告警保留天数|注释|未列出|系统设置|—|
|AGENT_MONITOR_P0_CONFIRM_ROUNDS|P0 告警确认轮数|注释|未列出|系统设置|—|
|AGENT_MONITOR_P1_CONFIRM_ROUNDS|P1 告警确认轮数|注释|未列出|系统设置|—|
|AGENT_MONITOR_P2_CONFIRM_ROUNDS|P2 告警确认轮数|注释|未列出|系统设置|—|
|AGENT_MONITOR_PG_LATENCY_WARN_MS|数据库延迟预警（毫秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_POOL_FAIL_RATIO|连接池占用严重比例|注释|未列出|系统设置|—|
|AGENT_MONITOR_POOL_WARN_RATIO|连接池占用预警比例|注释|未列出|系统设置|—|
|AGENT_MONITOR_PROBE_FAIL_AGE_MINUTES|探测过期严重（分钟）|注释|未列出|系统设置|—|
|AGENT_MONITOR_PROBE_WARN_AGE_MINUTES|探测过期预警（分钟）|注释|未列出|系统设置|—|
|AGENT_MONITOR_PRUNE_INTERVAL_SECONDS|监控数据清理间隔（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_QUEUE_FAIL_AGE_SECONDS|队列等待严重（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_QUEUE_WARN_AGE_SECONDS|队列等待预警（秒）|注释|未列出|系统设置|—|
|AGENT_MONITOR_QUOTA_FAIL_RATIO|配额消耗严重比例|注释|未列出|系统设置|—|
|AGENT_MONITOR_QUOTA_WARN_RATIO|配额消耗预警比例|注释|未列出|系统设置|—|
|AGENT_MONITOR_RECOVER_ROUNDS|恢复确认轮数|注释|未列出|系统设置|—|
|AGENT_MONITOR_REMINDER_MINUTES|重复提醒间隔（分钟）|注释|未列出|系统设置|—|
|AGENT_MONITOR_RUN_FAILURE_FAIL_RATIO|运行失败率严重|注释|未列出|系统设置|—|
|AGENT_MONITOR_RUN_FAILURE_WARN_RATIO|运行失败率预警|注释|未列出|系统设置|—|
|AGENT_MONITOR_SCAN_RETENTION_DAYS|监控扫描记录保留天数|注释|未列出|系统设置|—|
|AGENT_MONITOR_STALE_AFTER_SECONDS|监控数据过期时间|注释|未列出|后端环境变量|—|
|AGENT_MONITOR_TOOL_FAILURE_FAIL_RATIO|工具失败率严重|注释|未列出|系统设置|—|
|AGENT_MONITOR_TOOL_FAILURE_WARN_RATIO|工具失败率预警|注释|未列出|系统设置|—|
|AGENT_MONITOR_WORKER_HEARTBEAT_TIMEOUT_SECONDS|Worker 心跳超时（秒）|注释|未列出|系统设置|—|
|AGENT_OPERATOR_API_TOKEN|操作员令牌|注释|注释|后端环境变量|值有变化|
|AGENT_QUEUE_CAPACITY|排队容量|启用|注释|后端环境变量|—|
|AGENT_RUN_TIMEOUT_SECONDS|运行超时（秒）|启用|未列出|系统设置|—|
|AGENT_SEED_EXECUTION_GOVERNANCE_DEMO|初始化执行治理演示|注释|未列出|后端环境变量|—|
|AGENT_SEED_INDUSTRIES|初始化行业数据|注释|未列出|后端环境变量|—|
|AGENT_SEED_LOCALE|初始化语言|注释|未列出|后端环境变量|—|
|AGENT_SEED_SAMPLE_SKILLS|初始化示例技能|启用|未列出|后端环境变量|—|
|AGENT_SERVICE_APP_CONNECTION_TIMEOUT_MAX|应用连接超时上限|启用|未列出|后端环境变量|—|
|AGENT_SERVICE_APP_CONNECTION_TIMEOUT_SECONDS|应用连接超时|启用|未列出|后端环境变量|—|
|AGENT_SERVICE_APP_CREDENTIAL_KEY_FILE|业务凭据主密钥文件|注释|注释|后端环境变量|值有变化|
|AGENT_SERVICE_APP_DEFAULT_PAGE_SIZE|应用默认分页大小|启用|未列出|后端环境变量|—|
|AGENT_SERVICE_APP_EXAMPLES_ENABLED|业务应用示例|启用|未列出|后端环境变量|—|
|AGENT_SKILL_AI_PROFILE_ID|技能模型方案|注释|未列出|后端环境变量|—|
|AGENT_SKILL_AI_PROFILE_VERSION|技能模型版本|启用|未列出|后端环境变量|—|
|AGENT_SKILL_QUERY_CONTRACT_SCOPE|技能查询契约范围|注释|未列出|后端环境变量|—|
|AGENT_SKILL_TEST_MAX_INPUT_CHARS|测试输入字符上限|启用|未列出|系统设置|—|
|AGENT_SKILL_TEST_MAX_OUTPUT_CHARS|测试输出字符上限|启用|未列出|系统设置|—|
|AGENT_SKILL_TEST_TIMEOUT_SECONDS|测试超时（秒）|启用|未列出|系统设置|—|
|AGENT_TENANT_CAPACITY|租户容量|启用|注释|后端环境变量|—|
|AGENT_TENANT_ID|租户标识|启用|注释|后端环境变量|—|
|AGENT_TOOL_ALLOWED_HOSTS|工具出站主机列表|启用|注释|后端环境变量|值有变化|
|AGENT_TOOL_ALLOW_PRIVATE_NETWORKS|工具内网访问|启用|注释|后端环境变量|—|
|AGENT_TOOL_CONCURRENCY|每个 Worker 的 HTTP 工具并发上限|启用|未列出|系统设置|—|
|AGENT_TOOL_SECRET_CRM|—|注释|未列出|部署或扩展|—|
|AGENT_VIEWER_API_TOKEN|只读令牌|注释|注释|后端环境变量|值有变化|
|AGENT_WORKER_CONCURRENCY|运行并发|启用|注释|后端环境变量|—|

## deploy/production/.env.example

原有 115 项，当前 67 项，其中启用 13 项。移除 59 项，新增 11 项。

|变量|用途|原状态|现状态|读取入口|文本比较|
|---|---|---|---|---|---|
|AGENT_APP_NAME|应用名称|启用|未列出|后端环境变量|—|
|AGENT_DATABASE_URL|数据库连接|启用|启用|后端环境变量|值有变化|
|AGENT_EMBEDDED_CHANNEL_WORKER|内嵌渠道进程|注释|注释|后端环境变量|值有变化|
|AGENT_EXAMPLE_MOCK_BASE_URL|—|注释|未列出|部署或扩展|—|
|AGENT_EXECUTION_CREDENTIAL_GRANT_TTL_SECONDS|凭据授权有效期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_EVENT_CLEANUP_INTERVAL_SECONDS|事件清理周期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_EVENT_RETENTION_DAYS|执行事件保留天数|启用|未列出|系统设置|—|
|AGENT_EXECUTION_OUTBOX_BATCH_SIZE|发件箱批量大小|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_OUTBOX_POLL_SECONDS|发件箱轮询间隔|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PARSER_MAX_DIAGNOSTICS_PER_MINUTE|解析器每分钟诊断上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PARSER_SAMPLE_MAX_BYTES|解析器样本字节上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_CANCEL_GRACE_SECONDS|进程取消宽限期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_KILL_TIMEOUT_SECONDS|进程终止超时|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_OUTPUT_MAX_BYTES|进程输出上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_RECONCILE_INTERVAL_SECONDS|进程对账间隔|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_PROCESS_WALL_TIMEOUT_SECONDS|进程总超时|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_RESOURCE_CPU_SECONDS|CPU时间配额|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_RESOURCE_ENFORCEMENT_REQUIRED|强制资源限制|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_RESOURCE_MAX_PROCESSES|进程数上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_RESOURCE_SAMPLE_INTERVAL_SECONDS|资源采样周期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_SANDBOX_DOCKER_ALLOWLIST|沙箱网络白名单|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_SANDBOX_DOCKER_IMAGE|沙箱镜像|注释|注释|后端环境变量|值有变化|
|AGENT_EXECUTION_SANDBOX_DOCKER_PROXY_ENDPOINT|沙箱代理地址|注释|注释|后端环境变量|值有变化|
|AGENT_EXECUTION_SANDBOX_PROVIDER|沙箱提供方|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_SANDBOX_REQUIRED|强制沙箱|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_UNTRUSTED_TENANTS_ENABLED|非可信租户执行|启用|注释|后端环境变量|—|
|AGENT_EXECUTION_WORKDIR_CLEANUP_INTERVAL_SECONDS|工作目录清理周期|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_WORKDIR_FAILED_RETENTION_SECONDS|失败任务工作目录保留时间（秒）|启用|未列出|系统设置|—|
|AGENT_EXECUTION_WORKDIR_MAX_BYTES|工作目录容量|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_WORKDIR_MAX_FILE_BYTES|单文件大小上限|启用|未列出|后端环境变量|—|
|AGENT_EXECUTION_WORKDIR_RETENTION_SECONDS|成功任务工作目录保留时间（秒）|启用|未列出|系统设置|—|
|AGENT_EXECUTION_WORKDIR_ROOT|工作目录根路径|启用|未列出|后端环境变量|—|
|AGENT_INITIAL_ADMIN_PASSWORD|—|注释|启用|部署或扩展|值有变化|
|AGENT_KNOWLEDGE_EXTERNAL_PARSER_FORMATS|外部解析格式|启用|注释|后端环境变量|—|
|AGENT_KNOWLEDGE_INTERNAL_PARSER_FORMATS|内部解析格式|启用|注释|后端环境变量|—|
|AGENT_KNOWLEDGE_PARSER_MODE|解析模式|启用|注释|后端环境变量|—|
|AGENT_KNOWLEDGE_PARSER_URL|知识解析地址|注释|注释|后端环境变量|值有变化|
|AGENT_KNOWLEDGE_S3_ACCESS_KEY|知识存储访问标识|启用|注释|后端环境变量|值有变化|
|AGENT_KNOWLEDGE_S3_BUCKET|知识存储桶|启用|注释|后端环境变量|—|
|AGENT_KNOWLEDGE_S3_ENDPOINT|知识对象存储地址|启用|注释|后端环境变量|值有变化|
|AGENT_KNOWLEDGE_S3_SECRET_KEY|知识存储密钥|启用|注释|后端环境变量|值有变化|
|AGENT_KNOWLEDGE_VECTOR_BACKEND|向量后端|未列出|注释|后端环境变量|—|
|AGENT_MEMORY_ALERT_SCAN_INTERVAL_MINUTES|记忆告警扫描周期|未列出|注释|后端环境变量|—|
|AGENT_MEMORY_ALERT_WEBHOOK_TIMEOUT_SECONDS|告警回调超时|未列出|注释|后端环境变量|—|
|AGENT_MEMORY_ALERT_WEBHOOK_URL|告警回调地址|未列出|注释|后端环境变量|—|
|AGENT_MILVUS_TOKEN|Milvus令牌|启用|注释|后端环境变量|值有变化|
|AGENT_MILVUS_URL|Milvus地址|启用|注释|后端环境变量|值有变化|
|AGENT_MODEL_API_KEY|模型密钥|注释|未列出|后端环境变量|—|
|AGENT_MODEL_BACKEND|模型后端|注释|启用|后端环境变量|值有变化|
|AGENT_MODEL_BASE_URL|模型地址|注释|未列出|后端环境变量|—|
|AGENT_MODEL_GATEWAY_ALLOWED_HOSTS|模型网关允许主机|注释|注释|后端环境变量|值有变化|
|AGENT_MODEL_NAME|默认模型|注释|未列出|后端环境变量|—|
|AGENT_MODEL_USE_RESPONSES_API|Responses接口|注释|未列出|后端环境变量|—|
|AGENT_OPERATOR_API_TOKEN|操作员令牌|启用|注释|后端环境变量|值有变化|
|AGENT_QUEUE_CAPACITY|排队容量|未列出|注释|后端环境变量|—|
|AGENT_SEED_EXECUTION_GOVERNANCE_DEMO|初始化执行治理演示|启用|未列出|后端环境变量|—|
|AGENT_SEED_INDUSTRIES|初始化行业数据|启用|未列出|后端环境变量|—|
|AGENT_SEED_MEMORY_DEMO|—|注释|未列出|部署或扩展|—|
|AGENT_SERVICE_APP_CREDENTIAL_KEY_FILE|业务凭据主密钥文件|未列出|注释|后端环境变量|—|
|AGENT_SERVICE_APP_EXAMPLES_ENABLED|业务应用示例|启用|未列出|后端环境变量|—|
|AGENT_SKILL_S3_ACCESS_KEY|技能存储访问标识|未列出|注释|后端环境变量|—|
|AGENT_SKILL_S3_BUCKET|技能存储桶|未列出|注释|后端环境变量|—|
|AGENT_SKILL_S3_ENDPOINT|技能对象存储地址|未列出|注释|后端环境变量|—|
|AGENT_SKILL_S3_SECRET_KEY|技能存储密钥|未列出|注释|后端环境变量|—|
|AGENT_TENANT_CAPACITY|租户容量|未列出|注释|后端环境变量|—|
|AGENT_TOOL_ALLOWED_HOSTS|工具出站主机列表|启用|注释|后端环境变量|值有变化|
|AGENT_TOOL_ALLOW_PRIVATE_NETWORKS|工具内网访问|启用|注释|后端环境变量|值有变化|
|AGENT_VIEWER_API_TOKEN|只读令牌|启用|注释|后端环境变量|值有变化|
|AGENT_WORKER_CONCURRENCY|运行并发|启用|注释|后端环境变量|—|
|BUNDLED_MILVUS_CPUS|—|注释|未列出|部署或扩展|—|
|BUNDLED_MILVUS_MEM_LIMIT|—|注释|未列出|部署或扩展|—|
|BUNDLED_MINIO_MEM_LIMIT|—|注释|未列出|部署或扩展|—|
|BUNDLED_POSTGRES_MEM_LIMIT|—|注释|未列出|部署或扩展|—|
|MILVUS_IMAGE|—|注释|未列出|部署或扩展|—|
|MINIO_IMAGE|—|注释|未列出|部署或扩展|—|
|MINIO_ROOT_PASSWORD|—|注释|注释|部署或扩展|值有变化|
|MINIO_ROOT_USER|—|注释|注释|部署或扩展|值有变化|
|MOCK_AUTH_TOKEN|—|注释|未列出|部署或扩展|—|
|MOCK_LATENCY_MS|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_API_CPUS|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_API_MEM_LIMIT|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_BIND|—|启用|注释|部署或扩展|—|
|NEXUSDESK_BUILD_NETWORK|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_IMAGE_REGISTRY|—|注释|注释|部署或扩展|值有变化|
|NEXUSDESK_LOG_MAX_FILES|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_LOG_MAX_SIZE|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_MOCK_IMAGE|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_MOCK_MEM_LIMIT|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_MOCK_PIDS_LIMIT|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_PORT|—|启用|注释|部署或扩展|—|
|NEXUSDESK_RUNTIME_WORKER_CPUS|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_RUNTIME_WORKER_MEM_LIMIT|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_RUNTIME_WORKER_PIDS_LIMIT|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_VERSION|—|启用|注释|部署或扩展|—|
|NEXUSDESK_WEB_MEM_LIMIT|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_WEB_PIDS_LIMIT|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_WORKER_CPUS|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_WORKER_MEM_LIMIT|—|注释|未列出|部署或扩展|—|
|NEXUSDESK_WORKER_PIDS_LIMIT|—|注释|未列出|部署或扩展|—|
|NGINX_IMAGE|—|注释|未列出|部署或扩展|—|
|NODE_IMAGE|—|注释|未列出|部署或扩展|—|
|POSTGRES_IMAGE|—|注释|未列出|部署或扩展|—|
|POSTGRES_PASSWORD|—|注释|注释|部署或扩展|值有变化|
|PYTHON_IMAGE|—|注释|未列出|部署或扩展|—|

## deploy/quickstart/.env.example

原有 1 项，当前 1 项，其中启用 0 项。移除 0 项，新增 0 项。

|变量|用途|原状态|现状态|读取入口|文本比较|
|---|---|---|---|---|---|
|NEXUSDESK_SEED_KNOWLEDGE_RUNTIME_DEMO|—|启用|注释|部署或扩展|—|

## frontend/.env.example

原有 3 项，当前 3 项，其中启用 3 项。移除 0 项，新增 0 项。
