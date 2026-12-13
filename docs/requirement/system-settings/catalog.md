# 系统参数清单

统计范围为 Settings 的 210 个字段。引用位置相对 backend/src/agent_platform，列出首个静态匹配，动态读取需单独核对。默认值来自代码，密钥和长文本不展示。未开放项保留兼容配置。

|环境变量|含义|默认值|管理入口|生效|引用示例|
|---|---|---|---|---|---|
|AGENT_APP_NAME|应用名称|nexusdesk|部署|重启加载|applications/application_factory.py:348|
|AGENT_QUICKSTART_MODE|快速启动模式|False|部署|重启加载|applications/seed_knowledge_runtime_demo.py:331|
|AGENT_ENVIRONMENT|部署环境|development|部署|重启加载|applications/platform_runtime/runtime_composition.py:225|
|AGENT_AUTHORIZATION_GOVERNANCE_SCOPE|授权治理范围|None|部署|重启加载|applications/application_factory.py:201|
|AGENT_AUTHORIZATION_CONTEXT_TTL_SECONDS|授权上下文有效期|None|部署|重启加载|applications/platform_runtime/knowledge_run_guard.py:96|
|AGENT_ASSISTANT_PROFILE_SCOPE|助手配置范围|None|部署 / 模型网关|重启加载|applications/platform_runtime/runtime_composition.py:454|
|AGENT_DATABASE_URL|数据库连接|省略|部署|重启加载|applications/init_local_admin.py:15|
|AGENT_DATABASE_POOL_SIZE|数据库连接池大小|10|部署|重启加载|applications/platform_runtime/runtime_composition.py:460|
|AGENT_API_TOKEN|管理令牌|省略|部署|重启加载|applications/platform_runtime/runtime_composition.py:447|
|AGENT_OPERATOR_API_TOKEN|操作员令牌|省略|部署|重启加载|applications/platform_runtime/runtime_composition.py:448|
|AGENT_VIEWER_API_TOKEN|只读令牌|省略|部署|重启加载|applications/platform_runtime/runtime_composition.py:449|
|AGENT_TOOL_ALLOWED_HOSTS|工具出站主机列表|['127.0.0.1', 'localhost', '::1']|部署|重启加载|applications/platform_runtime/api/routes.py:1965|
|AGENT_TOOL_ALLOW_PRIVATE_NETWORKS|工具内网访问|False|部署|重启加载|core_platform/tool_gateway/egress.py:95|
|AGENT_TENANT_ID|租户标识|local|部署|重启加载|applications/application_factory.py:138|
|AGENT_EMBEDDED_WORKER|内嵌运行进程|True|部署|重启加载|applications/application_factory.py:243|
|AGENT_EMBEDDED_CHANNEL_WORKER|内嵌渠道进程|None|部署|重启加载|需核对|
|AGENT_REQUIRE_PASSWORD_CHANGE|强制修改密码|True|部署|重启加载|core_platform/platform_services/identity/access.py:94|
|AGENT_SEED_INDUSTRIES|初始化行业数据|False|初始化|初始化时|需核对|
|AGENT_SEED_SAMPLE_SKILLS|初始化示例技能|True|初始化|初始化时|applications/seed_sample_skills.py:5|
|AGENT_SEED_EXECUTION_GOVERNANCE_DEMO|初始化执行治理演示|False|初始化|初始化时|需核对|
|AGENT_SERVICE_APP_EXAMPLES_ENABLED|业务应用示例|True|部署|重启加载|applications/seed_service_apps.py:20|
|AGENT_SERVICE_APP_CONNECTION_TIMEOUT_SECONDS|应用连接超时|10|部署|重启加载|需核对|
|AGENT_SERVICE_APP_CONNECTION_TIMEOUT_MAX|应用连接超时上限|60|部署|重启加载|business_capabilities/customer_service/service_apps/connections.py:254|
|AGENT_SERVICE_APP_DEFAULT_PAGE_SIZE|应用默认分页大小|10|部署|重启加载|需核对|
|AGENT_SKILL_AI_PROFILE_ID|技能模型方案|None|部署 / 模型网关|重启加载|business_capabilities/skill_library/assistant.py:62|
|AGENT_SKILL_AI_PROFILE_VERSION|技能模型版本|1|部署 / 模型网关|重启加载|business_capabilities/skill_library/assistant.py:69|
|AGENT_SKILL_TEST_TIMEOUT_SECONDS|测试超时（秒）|30|Skill 管理|下次测试|business_capabilities/skill_library/testing.py:63|
|AGENT_SKILL_TEST_MAX_INPUT_CHARS|测试输入字符上限|20000|Skill 管理|下次测试|business_capabilities/skill_library/service.py:638|
|AGENT_SKILL_TEST_MAX_OUTPUT_CHARS|测试输出字符上限|20000|Skill 管理|下次测试|business_capabilities/skill_library/testing.py:100|
|AGENT_SKILL_QUERY_CONTRACT_SCOPE|技能查询契约范围|None|部署 / 技能|重启加载|applications/platform_runtime/runtime_composition.py:455|
|AGENT_METRIC_RUN_COUNT_SCOPE|运行统计范围|None|部署|重启加载|applications/platform_runtime/runtime_composition.py:456|
|AGENT_METRIC_RUN_COUNT_DAY|运行统计日期|None|部署|重启加载|applications/platform_runtime/runtime_composition.py:457|
|AGENT_APPLICATION_TAB_SCOPE|应用页签范围|None|部署|重启加载|applications/platform_runtime/runtime_composition.py:458|
|AGENT_APPLICATION_TAB_ID|应用页签标识|None|部署|重启加载|applications/platform_runtime/runtime_composition.py:459|
|AGENT_SERVICE_APP_PREVIEW_WAIT_SECONDS|应用预览等待时间|60|部署|重启加载|business_capabilities/customer_service/service_apps/service.py:3249|
|AGENT_SERVICE_APP_CREDENTIAL_KEY_FILE|业务凭据主密钥文件|省略|部署|重启加载|business_capabilities/customer_service/service_apps/connections.py:90|
|AGENT_SEED_LOCALE|初始化语言|zh-CN|初始化|初始化时|applications/seed_execution_platform.py:153|
|AGENT_TLS_HOSTS|TLS主机|[]|部署|重启加载|需核对|
|AGENT_WORKER_CONCURRENCY|运行并发|8|部署|重启加载|applications/platform_runtime/runtime_composition.py:452|
|AGENT_CHANNEL_WORKER_CONCURRENCY|渠道并发|4|部署|重启加载|business_capabilities/channel/service.py:103|
|AGENT_CHANNEL_WORKER_POLL_SECONDS|渠道轮询周期|5.0|部署|重启加载|business_capabilities/channel/service.py:102|
|AGENT_QUEUE_CAPACITY|排队容量|200|部署|重启加载|business_capabilities/customer_service/service.py:343|
|AGENT_TENANT_CAPACITY|租户容量|50|部署|重启加载|business_capabilities/customer_service/service.py:344|
|AGENT_QUEUE_TIMEOUT_SECONDS|排队超时（秒）|120|对话与运行|下次入队|business_capabilities/customer_service/service.py:345|
|AGENT_RUN_TIMEOUT_SECONDS|运行超时（秒）|90|对话与运行|下次任务|core_platform/agent_runtime/engine.py:351|
|AGENT_EXECUTION_CAPABILITY_POLICY_VERSION|能力策略版本|v1|内部调优|重启加载|applications/platform_runtime/runtime_composition.py:381|
|AGENT_EXECUTION_CAPABILITY_PROBE_TIMEOUT_SECONDS|能力探测超时|2.0|内部调优|重启加载|applications/platform_runtime/runtime_composition.py:910|
|AGENT_EXECUTION_CAPABILITY_POLICY_TIMEOUT_SECONDS|策略评估超时|2.0|内部调优|重启加载|applications/platform_runtime/runtime_composition.py:911|
|AGENT_EXECUTION_CAPABILITY_PROBE_CACHE_SECONDS|探测缓存时间|30|内部调优|重启加载|applications/platform_runtime/runtime_composition.py:891|
|AGENT_EXECUTION_CAPABILITY_POLICY_CACHE_SECONDS|策略缓存时间|30|内部调优|重启加载|applications/platform_runtime/runtime_composition.py:897|
|AGENT_EXECUTION_CAPABILITY_PROBE_MAX_CONCURRENCY|探测并发上限|4|内部调优|重启加载|applications/platform_runtime/runtime_composition.py:912|
|AGENT_EXECUTION_CAPABILITY_CACHE_CAPACITY|能力缓存容量|512|内部调优|重启加载|applications/platform_runtime/runtime_composition.py:892|
|AGENT_EXECUTION_CAPABILITY_CACHE_RETRY_SECONDS|能力缓存重试间隔|5.0|内部调优|重启加载|applications/platform_runtime/runtime_composition.py:894|
|AGENT_EXECUTION_CAPABILITY_WARM_REFRESH_SECONDS|能力预热刷新间隔|10.0|内部调优|重启加载|applications/platform_runtime/runtime_composition.py:918|
|AGENT_EXECUTION_CAPABILITY_DEPLOYMENT_IDENTITY|能力部署标识|default|内部调优|重启加载|applications/platform_runtime/runtime_composition.py:909|
|AGENT_EXECUTION_SNAPSHOT_MAX_BYTES|快照字节上限|65536|部署|重启加载|applications/platform_runtime/runtime_composition.py:422|
|AGENT_EXECUTION_RUNTIME_HOST_ID|执行主机标识|空|部署|重启加载|applications/platform_runtime/runtime_composition.py:582|
|AGENT_EXECUTION_WORKDIR_ROOT|工作目录根路径|data\execution|部署|重启加载|applications/platform_runtime/runtime_composition.py:729|
|AGENT_EXECUTION_SANDBOX_PROVIDER|沙箱提供方|local|部署|重启加载|applications/platform_runtime/runtime_composition.py:432|
|AGENT_EXECUTION_SANDBOX_DOCKER_IMAGE|沙箱镜像|空|部署|重启加载|applications/platform_runtime/runtime_composition.py:1225|
|AGENT_EXECUTION_SANDBOX_DOCKER_ALLOWLIST|沙箱网络白名单|()|部署|重启加载|applications/platform_runtime/runtime_composition.py:1222|
|AGENT_EXECUTION_SANDBOX_DOCKER_PROXY_ENDPOINT|沙箱代理地址|空|部署|重启加载|applications/platform_runtime/runtime_composition.py:1228|
|AGENT_EXECUTION_RESOURCE_ENFORCEMENT_REQUIRED|强制资源限制|True|部署|重启加载|applications/platform_runtime/runtime_composition.py:1226|
|AGENT_EXECUTION_PROCESS_CANCEL_GRACE_SECONDS|进程取消宽限期|5.0|部署|重启加载|applications/platform_runtime/runtime_composition.py:1271|
|AGENT_EXECUTION_PROCESS_KILL_TIMEOUT_SECONDS|进程终止超时|5.0|部署|重启加载|applications/platform_runtime/runtime_composition.py:1272|
|AGENT_EXECUTION_PROCESS_RECONCILE_INTERVAL_SECONDS|进程对账间隔|5.0|部署|重启加载|applications/platform_runtime/runtime_composition.py:1313|
|AGENT_EXECUTION_PROCESS_WALL_TIMEOUT_SECONDS|进程总超时|900|部署|重启加载|applications/platform_runtime/runtime_composition.py:770|
|AGENT_EXECUTION_PROCESS_OUTPUT_MAX_BYTES|进程输出上限|1048576|部署|重启加载|applications/platform_runtime/runtime_composition.py:771|
|AGENT_EXECUTION_RESOURCE_CPU_SECONDS|CPU时间配额|600|部署|重启加载|applications/platform_runtime/runtime_composition.py:765|
|AGENT_EXECUTION_RESOURCE_MEMORY_BYTES|内存配额|536870912|部署|重启加载|applications/platform_runtime/runtime_composition.py:766|
|AGENT_EXECUTION_RESOURCE_MAX_PROCESSES|进程数上限|64|部署|重启加载|applications/platform_runtime/runtime_composition.py:767|
|AGENT_EXECUTION_WORKDIR_MAX_BYTES|工作目录容量|1073741824|部署|重启加载|applications/platform_runtime/runtime_composition.py:768|
|AGENT_EXECUTION_WORKDIR_MAX_FILE_BYTES|单文件大小上限|134217728|部署|重启加载|applications/platform_runtime/runtime_composition.py:769|
|AGENT_EXECUTION_RESOURCE_SAMPLE_INTERVAL_SECONDS|资源采样周期|1.0|部署|重启加载|applications/platform_runtime/runtime_composition.py:1236|
|AGENT_EXECUTION_WORKDIR_RETENTION_SECONDS|成功任务工作目录保留时间（秒）|86400|数据管理|任务结束时|applications/platform_runtime/runtime_composition.py:1257|
|AGENT_EXECUTION_WORKDIR_FAILED_RETENTION_SECONDS|失败任务工作目录保留时间（秒）|604800|数据管理|任务结束时|applications/platform_runtime/runtime_composition.py:1258|
|AGENT_EXECUTION_WORKDIR_CLEANUP_INTERVAL_SECONDS|工作目录清理周期|60.0|部署|重启加载|applications/platform_runtime/runtime_composition.py:1314|
|AGENT_EXECUTION_UNTRUSTED_TENANTS_ENABLED|非可信租户执行|False|部署|重启加载|applications/platform_runtime/runtime_composition.py:480|
|AGENT_EXECUTION_SANDBOX_REQUIRED|强制沙箱|True|部署|重启加载|applications/platform_runtime/runtime_composition.py:481|
|AGENT_EXECUTION_CREDENTIAL_GRANT_TTL_SECONDS|凭据授权有效期|300|部署|重启加载|applications/platform_runtime/runtime_composition.py:1560|
|AGENT_EXECUTION_CREDENTIAL_KEY_FILE|执行凭据密钥文件|省略|部署|重启加载|applications/platform_runtime/runtime_composition.py:1450|
|AGENT_EXECUTION_OUTBOX_BATCH_SIZE|发件箱批量大小|100|内部调优|重启加载|applications/platform_runtime/runtime_composition.py:1291|
|AGENT_EXECUTION_OUTBOX_POLL_SECONDS|发件箱轮询间隔|1.0|内部调优|重启加载|applications/platform_runtime/runtime_composition.py:1292|
|AGENT_EXECUTION_EVENT_RETENTION_DAYS|执行事件保留天数|30|数据管理|下次清理|applications/platform_runtime/runtime_composition.py:1320|
|AGENT_EXECUTION_EVENT_CLEANUP_INTERVAL_SECONDS|事件清理周期|60.0|部署|重启加载|applications/platform_runtime/runtime_composition.py:1322|
|AGENT_EXECUTION_PARSER_SAMPLE_MAX_BYTES|解析器样本字节上限|1024|部署|重启加载|applications/platform_runtime/runtime_composition.py:1305|
|AGENT_EXECUTION_PARSER_MAX_DIAGNOSTICS_PER_MINUTE|解析器每分钟诊断上限|10|部署|重启加载|applications/platform_runtime/runtime_composition.py:1306|
|AGENT_CODEX_ALLOWED_VERSIONS|Codex版本白名单|()|部署 / 执行引擎|重启加载|applications/platform_runtime/runtime_composition.py:568|
|AGENT_CODEX_TRUSTED_TENANTS|Codex可信租户|()|部署 / 执行引擎|重启加载|applications/platform_runtime/runtime_composition.py:569|
|AGENT_CODEX_PATH_ENV|Codex进程搜索路径|/usr/local/bin:/usr/bin:/bin|部署 / 执行引擎|重启加载|applications/platform_runtime/runtime_composition.py:736|
|AGENT_CODEX_CREDENTIAL_REF|Codex凭据引用|None|部署 / 执行引擎|重启加载|applications/platform_runtime/runtime_composition.py:737|
|AGENT_CODEX_CLI_EXECUTABLE_PATH|Codex可执行文件|空|部署 / 执行引擎|重启加载|applications/platform_runtime/runtime_composition.py:582|
|AGENT_CODEX_MODEL|Codex默认模型|deepseek-flash|部署 / 执行引擎|重启加载|applications/platform_runtime/runtime_composition.py:615|
|AGENT_CODEX_MODEL_PROVIDER|Codex供应商|deepseek|部署 / 执行引擎|重启加载|applications/platform_runtime/runtime_composition.py:616|
|AGENT_CODEX_MODEL_BASE_URL|Codex模型地址|https://api.deepseek.com/v1|部署 / 执行引擎|重启加载|applications/platform_runtime/runtime_composition.py:617|
|AGENT_CODEX_CREDENTIAL_ENV_KEY|Codex凭据环境变量名|省略|部署 / 执行引擎|重启加载|applications/platform_runtime/runtime_composition.py:618|
|AGENT_MODEL_TIMEOUT_SECONDS|模型请求超时|30|部署 / 模型网关|重启加载|applications/platform_runtime/runtime_composition.py:1426|
|AGENT_MAX_MODEL_ROUNDS|模型轮次上限|6|对话与运行|下次任务|applications/platform_runtime/runtime_factory.py:201|
|AGENT_MAX_TOOL_CALLS|每次运行最多调用工具次数|12|对话与运行|下次任务|applications/platform_runtime/api/routes.py:1963|
|AGENT_TOOL_CONCURRENCY|每个 Worker 的 HTTP 工具并发上限|8|对话与运行|下次任务|applications/platform_runtime/runtime_composition.py:1418|
|AGENT_LEASE_SECONDS|租约时长|30|部署|重启加载|business_capabilities/memory/worker.py:75|
|AGENT_HISTORY_TURNS|历史对话轮数|10|对话与运行|下次任务|applications/platform_runtime/platform_services.py:126|
|AGENT_SUMMARY_MAX_INPUT_MESSAGES|摘要输入消息上限|40|记忆管理|下次任务|business_capabilities/memory/injection.py:116|
|AGENT_SUMMARY_MAX_OUTPUT_CHARS|摘要输出字符上限|1000|记忆管理|下次任务|business_capabilities/memory/summary.py:221|
|AGENT_MEMORY_EXTRACT_RECENT_MESSAGES|提取最近消息数|20|记忆管理|下次任务|business_capabilities/memory/extraction.py:248|
|AGENT_MEMORY_EXTRACT_DEBOUNCE_SECONDS|提取防抖时间（秒）|300|记忆管理|下次任务|business_capabilities/memory/injection.py:119|
|AGENT_MEMORY_CONFIDENCE_AUTO|自动采纳置信度|0.8|记忆管理|下次任务|business_capabilities/memory/extraction.py:299|
|AGENT_MEMORY_CONFIDENCE_PENDING|待审核置信度|0.5|记忆管理|下次任务|business_capabilities/memory/extraction.py:300|
|AGENT_MEMORY_INJECT_MAX_ITEMS|最多注入记忆数|20|记忆管理|下次任务|applications/seed_memory_phase5.py:18|
|AGENT_MEMORY_EVENT_TTL_DAYS|事件记忆保留天数|180|部署|重启加载|applications/seed_memory_phase3.py:57|
|AGENT_MEMORY_SEARCH_LIMIT_MAX|记忆检索硬上限|10|部署|重启加载|applications/platform_runtime/api/routes.py:778|
|AGENT_MEMORY_SEARCH_LIMIT|记忆检索默认上限|5|部署|重启加载|applications/platform_runtime/api/routes.py:780|
|AGENT_MEMORY_EVENT_INJECT_MAX|最多注入事件数|5|记忆管理|下次任务|business_capabilities/memory/injection.py:58|
|AGENT_MEMORY_SEARCH_HALF_LIFE_DAYS|检索半衰期|30|部署|重启加载|business_capabilities/memory/store.py:177|
|AGENT_MEMORY_EMBEDDING_PROFILE_ID|向量模型方案|None|部署 / 模型网关|重启加载|business_capabilities/memory/store.py:208|
|AGENT_MEMORY_EMBEDDING_PROFILE_VERSION|向量模型版本|None|部署 / 模型网关|重启加载|business_capabilities/memory/store.py:209|
|AGENT_MEMORY_PII_MASKING_ENABLED|隐私脱敏|True|部署|重启加载|business_capabilities/memory/governance.py:53|
|AGENT_MEMORY_RULE_SCAN_INTERVAL_MINUTES|规则扫描周期|15|部署|重启加载|business_capabilities/memory/alerting.py:189|
|AGENT_MEMORY_FLAG_INJECT_MAX|最多注入标记数|3|记忆管理|下次任务|business_capabilities/memory/injection.py:77|
|AGENT_MEMORY_BLACKLIST_AUTO_HANDOFF|黑名单转人工|False|部署|重启加载|applications/platform_runtime/api/routes.py:781|
|AGENT_MEMORY_DECAY_HALF_LIFE_DAYS_PROFILE|档案衰减半衰期|365|部署|重启加载|business_capabilities/memory/decay.py:51|
|AGENT_MEMORY_DECAY_HALF_LIFE_DAYS_PREFERENCE|偏好衰减半衰期|90|部署|重启加载|business_capabilities/memory/decay.py:52|
|AGENT_MEMORY_DECAY_HALF_LIFE_DAYS_EVENT|事件衰减半衰期|30|部署|重启加载|business_capabilities/memory/decay.py:53|
|AGENT_MEMORY_DECAY_MIN_CONFIDENCE|最低衰减置信度|0.3|部署|重启加载|applications/seed_memory_phase7.py:646|
|AGENT_MEMORY_MAX_ITEMS_PER_CUSTOMER|单客户记忆容量|200|部署|重启加载|business_capabilities/memory/decay.py:15|
|AGENT_MEMORY_REINFORCE_SAMPLE_RATE|记忆强化采样率|1.0|记忆管理|下次任务|business_capabilities/memory/injection.py:123|
|AGENT_MEMORY_INJECTION_LOG_RETENTION_DAYS|记忆注入日志保留天数|90|数据管理|下次清理|business_capabilities/memory/worker.py:397|
|AGENT_MEMORY_ALERT_SCAN_INTERVAL_MINUTES|记忆告警扫描周期|15|部署|下次扫描|business_capabilities/memory/alerting.py:412|
|AGENT_MEMORY_ALERT_COOLDOWN_MINUTES|告警冷却时间（分钟）|60|记忆管理|下次扫描|business_capabilities/memory/alerting.py:350|
|AGENT_MEMORY_ALERT_PENDING_TASK_MAX_AGE_MINUTES|待处理任务最长等待（分钟）|60|记忆管理|下次扫描|applications/seed_memory_phase7.py:95|
|AGENT_MEMORY_ALERT_PENDING_BACKLOG_THRESHOLD|待处理任务积压阈值|500|记忆管理|下次扫描|business_capabilities/memory/alerting.py:204|
|AGENT_MEMORY_ALERT_VECTOR_FALLBACK_RATE|向量检索回退比例|0.2|记忆管理|下次扫描|business_capabilities/memory/alerting.py:149|
|AGENT_MEMORY_ALERT_WEBHOOK_URL|告警回调地址|空|部署|下次扫描|business_capabilities/memory/alerting.py:450|
|AGENT_MEMORY_ALERT_WEBHOOK_TIMEOUT_SECONDS|告警回调超时|5|部署|下次扫描|business_capabilities/memory/alerting.py:462|
|AGENT_MODEL_BACKEND|模型后端|demo|部署 / 模型网关|重启加载|applications/seed_execution_platform.py:427|
|AGENT_MODEL_NAME|默认模型|空|部署 / 模型网关|重启加载|applications/seed.py:73|
|AGENT_MODEL_API_KEY|模型密钥|省略|部署 / 模型网关|重启加载|applications/platform_runtime/runtime_composition.py:450|
|AGENT_MODEL_BASE_URL|模型地址|None|部署 / 模型网关|重启加载|core_platform/platform_services/model_gateway/service.py:116|
|AGENT_MODEL_USE_RESPONSES_API|Responses接口|True|部署 / 模型网关|重启加载|core_platform/platform_services/model_gateway/service.py:117|
|AGENT_MODEL_MAX_OUTPUT_TOKENS|模型输出上限|省略|部署 / 模型网关|重启加载|core_platform/platform_services/model_gateway/service.py:120|
|AGENT_MODEL_GATEWAY_ALLOWED_HOSTS|模型网关允许主机|省略|部署 / 模型网关|重启加载|applications/platform_runtime/runtime_composition.py:1587|
|AGENT_MODEL_GATEWAY_UI_ALLOWED_HOSTS|网关界面允许主机|False|部署 / 模型网关|重启加载|core_platform/platform_services/model_gateway/host_allowlist.py:150|
|AGENT_MODEL_GATEWAY_CONCURRENCY|模型网关并发|8|部署 / 模型网关|重启加载|applications/platform_runtime/runtime_composition.py:1427|
|AGENT_MODEL_CREDENTIAL_KEY_FILE|模型凭据主密钥文件|省略|部署 / 模型网关|重启加载|business_capabilities/channel/service.py:95|
|AGENT_MODEL_GATEWAY_MEDIA_BYTES|网关媒体大小限制|5000000|部署 / 模型网关|重启加载|core_platform/platform_services/model_gateway/gateway.py:138|
|AGENT_MODEL_GATEWAY_RESPONSE_BYTES|网关响应大小限制|10000000|部署 / 模型网关|重启加载|core_platform/platform_services/model_gateway/discovery.py:36|
|AGENT_KNOWLEDGE_UPLOAD_BYTES|知识文件大小限制|20000000|部署 / 知识库|重启加载|applications/platform_runtime/api/routes.py:1539|
|AGENT_KNOWLEDGE_EXTRACTED_CHARS|知识提取字符限制|2000000|部署 / 知识库|重启加载|business_capabilities/knowledge/parsers.py:153|
|AGENT_EXTERNAL_PLUGIN_DIRECTORY|外部插件目录|None|部署|重启加载|applications/platform_runtime/runtime_composition.py:1465|
|AGENT_EXTENSION_LIFECYCLE_TIMEOUT_SECONDS|插件生命周期超时|30.0|部署|重启加载|applications/platform_runtime/runtime_composition.py:1395|
|AGENT_MONITOR_FAST_INTERVAL_SECONDS|快速检查间隔（秒）|60|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:310|
|AGENT_MONITOR_BUSINESS_INTERVAL_SECONDS|业务检查间隔（秒）|300|监控与告警|下次扫描|core_platform/platform_services/monitoring/service.py:157|
|AGENT_MONITOR_INTEGRATION_INTERVAL_SECONDS|集成检查间隔（秒）|300|监控与告警|下次扫描|core_platform/platform_services/monitoring/service.py:158|
|AGENT_MONITOR_MODEL_PROBE_INTERVAL_SECONDS|模型探测间隔（秒）|300|监控与告警|下次扫描|core_platform/platform_services/monitoring/service.py:159|
|AGENT_MONITOR_DAILY_INTERVAL_SECONDS|每日检查间隔（秒）|86400|监控与告警|下次扫描|core_platform/platform_services/monitoring/service.py:160|
|AGENT_MONITOR_STALE_AFTER_SECONDS|监控数据过期时间|180|部署|重启加载|core_platform/platform_services/monitoring/service.py:499|
|AGENT_MONITOR_P0_CONFIRM_ROUNDS|P0 告警确认轮数|1|监控与告警|下次扫描|core_platform/platform_services/monitoring/service.py:319|
|AGENT_MONITOR_P1_CONFIRM_ROUNDS|P1 告警确认轮数|2|监控与告警|下次扫描|core_platform/platform_services/monitoring/service.py:320|
|AGENT_MONITOR_P2_CONFIRM_ROUNDS|P2 告警确认轮数|3|监控与告警|下次扫描|core_platform/platform_services/monitoring/service.py:321|
|AGENT_MONITOR_RECOVER_ROUNDS|恢复确认轮数|3|监控与告警|下次扫描|core_platform/platform_services/monitoring/service.py:332|
|AGENT_MONITOR_REMINDER_MINUTES|重复提醒间隔（分钟）|120|监控与告警|下次扫描|core_platform/platform_services/monitoring/service.py:448|
|AGENT_MONITOR_PG_LATENCY_WARN_MS|数据库延迟预警（毫秒）|500|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:25|
|AGENT_MONITOR_POOL_WARN_RATIO|连接池占用预警比例|0.8|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:55|
|AGENT_MONITOR_POOL_FAIL_RATIO|连接池占用严重比例|0.95|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:53|
|AGENT_MONITOR_CPU_WARN_RATIO|CPU 使用率预警|0.75|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:81|
|AGENT_MONITOR_CPU_FAIL_RATIO|CPU 使用率严重|0.9|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:82|
|AGENT_MONITOR_MEMORY_WARN_RATIO|内存使用率预警|0.75|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:90|
|AGENT_MONITOR_MEMORY_FAIL_RATIO|内存使用率严重|0.9|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:91|
|AGENT_MONITOR_QUEUE_WARN_AGE_SECONDS|队列等待预警（秒）|300|监控与告警|下次扫描|applications/platform_runtime/monitoring_checks.py:201|
|AGENT_MONITOR_QUEUE_FAIL_AGE_SECONDS|队列等待严重（秒）|900|监控与告警|下次扫描|applications/platform_runtime/monitoring_checks.py:199|
|AGENT_MONITOR_WORKER_HEARTBEAT_TIMEOUT_SECONDS|Worker 心跳超时（秒）|60|监控与告警|下次扫描|applications/platform_runtime/monitoring_checks.py:218|
|AGENT_MONITOR_PROBE_WARN_AGE_MINUTES|探测过期预警（分钟）|15|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:262|
|AGENT_MONITOR_PROBE_FAIL_AGE_MINUTES|探测过期严重（分钟）|30|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:257|
|AGENT_MONITOR_MODEL_SUCCESS_WARN_RATIO|模型成功率预警下限|0.95|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:199|
|AGENT_MONITOR_MODEL_SUCCESS_FAIL_RATIO|模型成功率严重下限|0.8|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:197|
|AGENT_MONITOR_MODEL_ERROR_WARN_RATIO|模型错误率预警|0.1|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:211|
|AGENT_MONITOR_MODEL_LATENCY_WARN_RATIO|模型延迟增幅预警|0.5|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:230|
|AGENT_MONITOR_MODEL_LATENCY_FAIL_RATIO|模型延迟增幅严重|1.0|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:228|
|AGENT_MONITOR_QUOTA_WARN_RATIO|配额消耗预警比例|0.7|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:242|
|AGENT_MONITOR_QUOTA_FAIL_RATIO|配额消耗严重比例|0.9|监控与告警|下次扫描|core_platform/platform_services/monitoring/rules.py:240|
|AGENT_MONITOR_RUN_FAILURE_WARN_RATIO|运行失败率预警|0.05|监控与告警|下次扫描|applications/platform_runtime/monitoring_checks.py:252|
|AGENT_MONITOR_RUN_FAILURE_FAIL_RATIO|运行失败率严重|0.1|监控与告警|下次扫描|applications/platform_runtime/monitoring_checks.py:253|
|AGENT_MONITOR_TOOL_FAILURE_WARN_RATIO|工具失败率预警|0.02|监控与告警|下次扫描|applications/platform_runtime/monitoring_checks.py:263|
|AGENT_MONITOR_TOOL_FAILURE_FAIL_RATIO|工具失败率严重|0.05|监控与告警|下次扫描|applications/platform_runtime/monitoring_checks.py:264|
|AGENT_MONITOR_HANDOFF_WARN_AGE_SECONDS|转人工等待预警（秒）|900|监控与告警|下次扫描|applications/platform_runtime/monitoring_checks.py:277|
|AGENT_MONITOR_HANDOFF_FAIL_AGE_SECONDS|转人工等待严重（秒）|1800|监控与告警|下次扫描|applications/platform_runtime/monitoring_checks.py:275|
|AGENT_MONITOR_PRUNE_INTERVAL_SECONDS|监控数据清理间隔（秒）|86400|数据管理|下次清理|core_platform/platform_services/monitoring/service.py:292|
|AGENT_MONITOR_NOTIFICATION_RETENTION_DAYS|已关闭告警保留天数|90|数据管理|下次清理|core_platform/platform_services/monitoring/service.py:302|
|AGENT_MONITOR_SCAN_RETENTION_DAYS|监控扫描记录保留天数|7|数据管理|下次清理|core_platform/platform_services/monitoring/service.py:311|
|AGENT_KNOWLEDGE_PARSER_URL|知识解析地址|None|部署 / 知识库|重启加载|business_capabilities/knowledge/ingestion.py:112|
|AGENT_KNOWLEDGE_MINERU_API_TOKEN|MinerU令牌|省略|部署 / 知识库|重启加载|business_capabilities/knowledge/parsers.py:158|
|AGENT_KNOWLEDGE_DIRECTORY_SCOPE|知识目录范围|None|部署 / 知识库|重启加载|applications/seed_knowledge_runtime_demo.py:333|
|AGENT_KNOWLEDGE_PARSER_MODE|解析模式|None|部署 / 知识库|重启加载|business_capabilities/knowledge/parsers.py:134|
|AGENT_KNOWLEDGE_INTERNAL_PARSER_FORMATS|内部解析格式|PydanticUndefined|部署 / 知识库|重启加载|business_capabilities/knowledge/parsers.py:136|
|AGENT_KNOWLEDGE_EXTERNAL_PARSER_FORMATS|外部解析格式|PydanticUndefined|部署 / 知识库|重启加载|business_capabilities/knowledge/parsers.py:135|
|AGENT_KNOWLEDGE_VECTOR_BACKEND|向量后端|pgvector|部署 / 知识库|重启加载|business_capabilities/knowledge/vector_backends.py:185|
|AGENT_KNOWLEDGE_PGVECTOR_HNSW|向量索引|True|部署 / 知识库|重启加载|business_capabilities/knowledge/vector_backends.py:230|
|AGENT_MILVUS_URL|Milvus地址|None|部署 / 知识库|重启加载|business_capabilities/knowledge/routes.py:139|
|AGENT_MILVUS_TOKEN|Milvus令牌|省略|部署 / 知识库|重启加载|applications/platform_runtime/runtime_composition.py:445|
|AGENT_KNOWLEDGE_S3_ENDPOINT|知识对象存储地址|None|部署 / 知识库|重启加载|core_platform/platform_services/monitoring/collectors.py:203|
|AGENT_KNOWLEDGE_S3_BUCKET|知识存储桶|None|部署 / 知识库|重启加载|business_capabilities/knowledge/ingestion.py:223|
|AGENT_KNOWLEDGE_S3_ACCESS_KEY|知识存储访问标识|省略|部署 / 知识库|重启加载|applications/platform_runtime/runtime_composition.py:443|
|AGENT_KNOWLEDGE_S3_SECRET_KEY|知识存储密钥|省略|部署 / 知识库|重启加载|applications/platform_runtime/runtime_composition.py:444|
|AGENT_SKILL_S3_ENDPOINT|技能对象存储地址|None|部署 / 技能|重启加载|core_platform/platform_services/storage/objects.py:93|
|AGENT_SKILL_S3_BUCKET|技能存储桶|None|部署 / 技能|重启加载|core_platform/platform_services/storage/objects.py:94|
|AGENT_SKILL_S3_ACCESS_KEY|技能存储访问标识|省略|部署 / 技能|重启加载|core_platform/platform_services/storage/objects.py:95|
|AGENT_SKILL_S3_SECRET_KEY|技能存储密钥|省略|部署 / 技能|重启加载|core_platform/platform_services/storage/objects.py:96|
|AGENT_SKILL_PACKAGE_BYTES|技能包大小上限|52428800|部署 / 技能|重启加载|business_capabilities/skill_library/routes.py:104|
|AGENT_TOOLS_FILE|工具配置文件|None|部署|重启加载|applications/platform_runtime/runtime_composition.py:1378|
|AGENT_SYSTEM_PROMPT|系统提示词|省略|部署|重启加载|applications/seed.py:98|
