# Settings catalog

All 210 Settings fields. Paths are relative to backend/src/agent_platform and show the first static reference. Check dynamic reads separately. Defaults come from code. Secrets and long values are omitted. Existing deployment overrides remain supported.

|Variable|Purpose|Default|Management|Activation|Example reference|
|---|---|---|---|---|---|
|AGENT_APP_NAME|App name|nexusdesk|Deployment|Restart|applications/application_factory.py:348|
|AGENT_QUICKSTART_MODE|Quickstart mode|False|Deployment|Restart|applications/seed_knowledge_runtime_demo.py:331|
|AGENT_ENVIRONMENT|Environment|development|Deployment|Restart|applications/platform_runtime/runtime_composition.py:225|
|AGENT_AUTHORIZATION_GOVERNANCE_SCOPE|Authorization governance scope|None|Deployment|Restart|applications/application_factory.py:201|
|AGENT_AUTHORIZATION_CONTEXT_TTL_SECONDS|Authorization context ttl seconds|None|Deployment|Restart|applications/platform_runtime/knowledge_run_guard.py:96|
|AGENT_ASSISTANT_PROFILE_SCOPE|Assistant profile scope|None|Deployment / Model gateway|Restart|applications/platform_runtime/runtime_composition.py:454|
|AGENT_DATABASE_URL|Database url|Omitted|Deployment|Restart|applications/init_local_admin.py:15|
|AGENT_DATABASE_POOL_SIZE|Database pool size|10|Deployment|Restart|applications/platform_runtime/runtime_composition.py:460|
|AGENT_API_TOKEN|Api token|Omitted|Deployment|Restart|applications/platform_runtime/runtime_composition.py:447|
|AGENT_OPERATOR_API_TOKEN|Operator api token|Omitted|Deployment|Restart|applications/platform_runtime/runtime_composition.py:448|
|AGENT_VIEWER_API_TOKEN|Viewer api token|Omitted|Deployment|Restart|applications/platform_runtime/runtime_composition.py:449|
|AGENT_TOOL_ALLOWED_HOSTS|Tool allowed hosts|['127.0.0.1', 'localhost', '::1']|Deployment|Restart|applications/platform_runtime/api/routes.py:1965|
|AGENT_TOOL_ALLOW_PRIVATE_NETWORKS|Tool allow private networks|False|Deployment|Restart|core_platform/tool_gateway/egress.py:95|
|AGENT_TENANT_ID|Tenant id|local|Deployment|Restart|applications/application_factory.py:138|
|AGENT_EMBEDDED_WORKER|Embedded worker|True|Deployment|Restart|applications/application_factory.py:243|
|AGENT_EMBEDDED_CHANNEL_WORKER|Embedded channel worker|None|Deployment|Restart|Review required|
|AGENT_REQUIRE_PASSWORD_CHANGE|Require password change|True|Deployment|Restart|core_platform/platform_services/identity/access.py:94|
|AGENT_SEED_INDUSTRIES|Seed industries|False|Seeding|Initialization|Review required|
|AGENT_SEED_SAMPLE_SKILLS|Seed sample skills|True|Seeding|Initialization|applications/seed_sample_skills.py:5|
|AGENT_SEED_EXECUTION_GOVERNANCE_DEMO|Seed execution governance demo|False|Seeding|Initialization|Review required|
|AGENT_SERVICE_APP_EXAMPLES_ENABLED|Service app examples enabled|True|Deployment|Restart|applications/seed_service_apps.py:20|
|AGENT_SERVICE_APP_CONNECTION_TIMEOUT_SECONDS|Service app connection timeout seconds|10|Deployment|Restart|Review required|
|AGENT_SERVICE_APP_CONNECTION_TIMEOUT_MAX|Service app connection timeout max|60|Deployment|Restart|business_capabilities/customer_service/service_apps/connections.py:254|
|AGENT_SERVICE_APP_DEFAULT_PAGE_SIZE|Service app default page size|10|Deployment|Restart|Review required|
|AGENT_SKILL_AI_PROFILE_ID|Skill ai profile id|None|Deployment / Model gateway|Restart|business_capabilities/skill_library/assistant.py:62|
|AGENT_SKILL_AI_PROFILE_VERSION|Skill ai profile version|1|Deployment / Model gateway|Restart|business_capabilities/skill_library/assistant.py:69|
|AGENT_SKILL_TEST_TIMEOUT_SECONDS|Test timeout (s)|30|Skills|Next test|business_capabilities/skill_library/testing.py:63|
|AGENT_SKILL_TEST_MAX_INPUT_CHARS|Maximum test input characters|20000|Skills|Next test|business_capabilities/skill_library/service.py:638|
|AGENT_SKILL_TEST_MAX_OUTPUT_CHARS|Maximum test output characters|20000|Skills|Next test|business_capabilities/skill_library/testing.py:100|
|AGENT_SKILL_QUERY_CONTRACT_SCOPE|Skill query contract scope|None|Deployment / Skills|Restart|applications/platform_runtime/runtime_composition.py:455|
|AGENT_METRIC_RUN_COUNT_SCOPE|Metric run count scope|None|Deployment|Restart|applications/platform_runtime/runtime_composition.py:456|
|AGENT_METRIC_RUN_COUNT_DAY|Metric run count day|None|Deployment|Restart|applications/platform_runtime/runtime_composition.py:457|
|AGENT_APPLICATION_TAB_SCOPE|Application tab scope|None|Deployment|Restart|applications/platform_runtime/runtime_composition.py:458|
|AGENT_APPLICATION_TAB_ID|Application tab id|None|Deployment|Restart|applications/platform_runtime/runtime_composition.py:459|
|AGENT_SERVICE_APP_PREVIEW_WAIT_SECONDS|Service app preview wait seconds|60|Deployment|Restart|business_capabilities/customer_service/service_apps/service.py:3249|
|AGENT_SERVICE_APP_CREDENTIAL_KEY_FILE|Service app credential key file|Omitted|Deployment|Restart|business_capabilities/customer_service/service_apps/connections.py:90|
|AGENT_SEED_LOCALE|Seed locale|zh-CN|Seeding|Initialization|applications/seed_execution_platform.py:153|
|AGENT_TLS_HOSTS|Tls hosts|[]|Deployment|Restart|Review required|
|AGENT_WORKER_CONCURRENCY|Worker concurrency|8|Deployment|Restart|applications/platform_runtime/runtime_composition.py:452|
|AGENT_CHANNEL_WORKER_CONCURRENCY|Channel worker concurrency|4|Deployment|Restart|business_capabilities/channel/service.py:103|
|AGENT_CHANNEL_WORKER_POLL_SECONDS|Channel worker poll seconds|5.0|Deployment|Restart|business_capabilities/channel/service.py:102|
|AGENT_QUEUE_CAPACITY|Queue capacity|200|Deployment|Restart|business_capabilities/customer_service/service.py:343|
|AGENT_TENANT_CAPACITY|Tenant capacity|50|Deployment|Restart|business_capabilities/customer_service/service.py:344|
|AGENT_QUEUE_TIMEOUT_SECONDS|Queue timeout (s)|120|Conversation and runtime|Next admission|business_capabilities/customer_service/service.py:345|
|AGENT_RUN_TIMEOUT_SECONDS|Run timeout seconds|90|Conversation and runtime|Next task|core_platform/agent_runtime/engine.py:351|
|AGENT_EXECUTION_CAPABILITY_POLICY_VERSION|Execution capability policy version|v1|Internal tuning|Restart|applications/platform_runtime/runtime_composition.py:381|
|AGENT_EXECUTION_CAPABILITY_PROBE_TIMEOUT_SECONDS|Execution capability probe timeout seconds|2.0|Internal tuning|Restart|applications/platform_runtime/runtime_composition.py:910|
|AGENT_EXECUTION_CAPABILITY_POLICY_TIMEOUT_SECONDS|Execution capability policy timeout seconds|2.0|Internal tuning|Restart|applications/platform_runtime/runtime_composition.py:911|
|AGENT_EXECUTION_CAPABILITY_PROBE_CACHE_SECONDS|Execution capability probe cache seconds|30|Internal tuning|Restart|applications/platform_runtime/runtime_composition.py:891|
|AGENT_EXECUTION_CAPABILITY_POLICY_CACHE_SECONDS|Execution capability policy cache seconds|30|Internal tuning|Restart|applications/platform_runtime/runtime_composition.py:897|
|AGENT_EXECUTION_CAPABILITY_PROBE_MAX_CONCURRENCY|Execution capability probe max concurrency|4|Internal tuning|Restart|applications/platform_runtime/runtime_composition.py:912|
|AGENT_EXECUTION_CAPABILITY_CACHE_CAPACITY|Execution capability cache capacity|512|Internal tuning|Restart|applications/platform_runtime/runtime_composition.py:892|
|AGENT_EXECUTION_CAPABILITY_CACHE_RETRY_SECONDS|Execution capability cache retry seconds|5.0|Internal tuning|Restart|applications/platform_runtime/runtime_composition.py:894|
|AGENT_EXECUTION_CAPABILITY_WARM_REFRESH_SECONDS|Execution capability warm refresh seconds|10.0|Internal tuning|Restart|applications/platform_runtime/runtime_composition.py:918|
|AGENT_EXECUTION_CAPABILITY_DEPLOYMENT_IDENTITY|Execution capability deployment identity|default|Internal tuning|Restart|applications/platform_runtime/runtime_composition.py:909|
|AGENT_EXECUTION_SNAPSHOT_MAX_BYTES|Execution snapshot max bytes|65536|Deployment|Restart|applications/platform_runtime/runtime_composition.py:422|
|AGENT_EXECUTION_RUNTIME_HOST_ID|Execution runtime host id|Empty|Deployment|Restart|applications/platform_runtime/runtime_composition.py:582|
|AGENT_EXECUTION_WORKDIR_ROOT|Execution workdir root|data\execution|Deployment|Restart|applications/platform_runtime/runtime_composition.py:729|
|AGENT_EXECUTION_SANDBOX_PROVIDER|Execution sandbox provider|local|Deployment|Restart|applications/platform_runtime/runtime_composition.py:432|
|AGENT_EXECUTION_SANDBOX_DOCKER_IMAGE|Execution sandbox docker image|Empty|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1225|
|AGENT_EXECUTION_SANDBOX_DOCKER_ALLOWLIST|Execution sandbox docker allowlist|()|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1222|
|AGENT_EXECUTION_SANDBOX_DOCKER_PROXY_ENDPOINT|Execution sandbox docker proxy endpoint|Empty|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1228|
|AGENT_EXECUTION_RESOURCE_ENFORCEMENT_REQUIRED|Execution resource enforcement required|True|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1226|
|AGENT_EXECUTION_PROCESS_CANCEL_GRACE_SECONDS|Execution process cancel grace seconds|5.0|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1271|
|AGENT_EXECUTION_PROCESS_KILL_TIMEOUT_SECONDS|Execution process kill timeout seconds|5.0|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1272|
|AGENT_EXECUTION_PROCESS_RECONCILE_INTERVAL_SECONDS|Execution process reconcile interval seconds|5.0|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1313|
|AGENT_EXECUTION_PROCESS_WALL_TIMEOUT_SECONDS|Execution process wall timeout seconds|900|Deployment|Restart|applications/platform_runtime/runtime_composition.py:770|
|AGENT_EXECUTION_PROCESS_OUTPUT_MAX_BYTES|Execution process output max bytes|1048576|Deployment|Restart|applications/platform_runtime/runtime_composition.py:771|
|AGENT_EXECUTION_RESOURCE_CPU_SECONDS|Execution resource cpu seconds|600|Deployment|Restart|applications/platform_runtime/runtime_composition.py:765|
|AGENT_EXECUTION_RESOURCE_MEMORY_BYTES|Execution resource memory bytes|536870912|Deployment|Restart|applications/platform_runtime/runtime_composition.py:766|
|AGENT_EXECUTION_RESOURCE_MAX_PROCESSES|Execution resource max processes|64|Deployment|Restart|applications/platform_runtime/runtime_composition.py:767|
|AGENT_EXECUTION_WORKDIR_MAX_BYTES|Execution workdir max bytes|1073741824|Deployment|Restart|applications/platform_runtime/runtime_composition.py:768|
|AGENT_EXECUTION_WORKDIR_MAX_FILE_BYTES|Execution workdir max file bytes|134217728|Deployment|Restart|applications/platform_runtime/runtime_composition.py:769|
|AGENT_EXECUTION_RESOURCE_SAMPLE_INTERVAL_SECONDS|Execution resource sample interval seconds|1.0|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1236|
|AGENT_EXECUTION_WORKDIR_RETENTION_SECONDS|Successful workspaces (s)|86400|Retention|Task completion|applications/platform_runtime/runtime_composition.py:1257|
|AGENT_EXECUTION_WORKDIR_FAILED_RETENTION_SECONDS|Failed workspaces (s)|604800|Retention|Task completion|applications/platform_runtime/runtime_composition.py:1258|
|AGENT_EXECUTION_WORKDIR_CLEANUP_INTERVAL_SECONDS|Execution workdir cleanup interval seconds|60.0|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1314|
|AGENT_EXECUTION_UNTRUSTED_TENANTS_ENABLED|Execution untrusted tenants enabled|False|Deployment|Restart|applications/platform_runtime/runtime_composition.py:480|
|AGENT_EXECUTION_SANDBOX_REQUIRED|Execution sandbox required|True|Deployment|Restart|applications/platform_runtime/runtime_composition.py:481|
|AGENT_EXECUTION_CREDENTIAL_GRANT_TTL_SECONDS|Execution credential grant ttl seconds|300|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1560|
|AGENT_EXECUTION_CREDENTIAL_KEY_FILE|Execution credential key file|Omitted|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1450|
|AGENT_EXECUTION_OUTBOX_BATCH_SIZE|Execution outbox batch size|100|Internal tuning|Restart|applications/platform_runtime/runtime_composition.py:1291|
|AGENT_EXECUTION_OUTBOX_POLL_SECONDS|Execution outbox poll seconds|1.0|Internal tuning|Restart|applications/platform_runtime/runtime_composition.py:1292|
|AGENT_EXECUTION_EVENT_RETENTION_DAYS|Execution events (days)|30|Retention|Next cleanup|applications/platform_runtime/runtime_composition.py:1320|
|AGENT_EXECUTION_EVENT_CLEANUP_INTERVAL_SECONDS|Execution event cleanup interval seconds|60.0|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1322|
|AGENT_EXECUTION_PARSER_SAMPLE_MAX_BYTES|Execution parser sample max bytes|1024|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1305|
|AGENT_EXECUTION_PARSER_MAX_DIAGNOSTICS_PER_MINUTE|Execution parser max diagnostics per minute|10|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1306|
|AGENT_CODEX_ALLOWED_VERSIONS|Codex allowed versions|()|Deployment / Execution engine|Restart|applications/platform_runtime/runtime_composition.py:568|
|AGENT_CODEX_TRUSTED_TENANTS|Codex trusted tenants|()|Deployment / Execution engine|Restart|applications/platform_runtime/runtime_composition.py:569|
|AGENT_CODEX_PATH_ENV|Codex path env|/usr/local/bin:/usr/bin:/bin|Deployment / Execution engine|Restart|applications/platform_runtime/runtime_composition.py:736|
|AGENT_CODEX_CREDENTIAL_REF|Codex credential ref|None|Deployment / Execution engine|Restart|applications/platform_runtime/runtime_composition.py:737|
|AGENT_CODEX_CLI_EXECUTABLE_PATH|Codex cli executable path|Empty|Deployment / Execution engine|Restart|applications/platform_runtime/runtime_composition.py:582|
|AGENT_CODEX_MODEL|Codex model|deepseek-flash|Deployment / Execution engine|Restart|applications/platform_runtime/runtime_composition.py:615|
|AGENT_CODEX_MODEL_PROVIDER|Codex model provider|deepseek|Deployment / Execution engine|Restart|applications/platform_runtime/runtime_composition.py:616|
|AGENT_CODEX_MODEL_BASE_URL|Codex model base url|https://api.deepseek.com/v1|Deployment / Execution engine|Restart|applications/platform_runtime/runtime_composition.py:617|
|AGENT_CODEX_CREDENTIAL_ENV_KEY|Codex credential env key|Omitted|Deployment / Execution engine|Restart|applications/platform_runtime/runtime_composition.py:618|
|AGENT_MODEL_TIMEOUT_SECONDS|Model timeout seconds|30|Deployment / Model gateway|Restart|applications/platform_runtime/runtime_composition.py:1426|
|AGENT_MAX_MODEL_ROUNDS|Model round limit|6|Conversation and runtime|Next task|applications/platform_runtime/runtime_factory.py:201|
|AGENT_MAX_TOOL_CALLS|Max tool calls|12|Conversation and runtime|Next task|applications/platform_runtime/api/routes.py:1963|
|AGENT_TOOL_CONCURRENCY|Concurrent HTTP tools per worker|8|Conversation and runtime|Next task|applications/platform_runtime/runtime_composition.py:1418|
|AGENT_LEASE_SECONDS|Lease seconds|30|Deployment|Restart|business_capabilities/memory/worker.py:75|
|AGENT_HISTORY_TURNS|History turns|10|Conversation and runtime|Next task|applications/platform_runtime/platform_services.py:126|
|AGENT_SUMMARY_MAX_INPUT_MESSAGES|Summary max input messages|40|Memory|Next task|business_capabilities/memory/injection.py:116|
|AGENT_SUMMARY_MAX_OUTPUT_CHARS|Summary max output chars|1000|Memory|Next task|business_capabilities/memory/summary.py:221|
|AGENT_MEMORY_EXTRACT_RECENT_MESSAGES|Memory extract recent messages|20|Memory|Next task|business_capabilities/memory/extraction.py:248|
|AGENT_MEMORY_EXTRACT_DEBOUNCE_SECONDS|Memory extract debounce seconds|300|Memory|Next task|business_capabilities/memory/injection.py:119|
|AGENT_MEMORY_CONFIDENCE_AUTO|Memory confidence auto|0.8|Memory|Next task|business_capabilities/memory/extraction.py:299|
|AGENT_MEMORY_CONFIDENCE_PENDING|Memory confidence pending|0.5|Memory|Next task|business_capabilities/memory/extraction.py:300|
|AGENT_MEMORY_INJECT_MAX_ITEMS|Memory inject max items|20|Memory|Next task|applications/seed_memory_phase5.py:18|
|AGENT_MEMORY_EVENT_TTL_DAYS|Memory event ttl days|180|Deployment|Restart|applications/seed_memory_phase3.py:57|
|AGENT_MEMORY_SEARCH_LIMIT_MAX|Memory search limit max|10|Deployment|Restart|applications/platform_runtime/api/routes.py:778|
|AGENT_MEMORY_SEARCH_LIMIT|Memory search limit|5|Deployment|Restart|applications/platform_runtime/api/routes.py:780|
|AGENT_MEMORY_EVENT_INJECT_MAX|Memory event inject max|5|Memory|Next task|business_capabilities/memory/injection.py:58|
|AGENT_MEMORY_SEARCH_HALF_LIFE_DAYS|Memory search half life days|30|Deployment|Restart|business_capabilities/memory/store.py:177|
|AGENT_MEMORY_EMBEDDING_PROFILE_ID|Memory embedding profile id|None|Deployment / Model gateway|Restart|business_capabilities/memory/store.py:208|
|AGENT_MEMORY_EMBEDDING_PROFILE_VERSION|Memory embedding profile version|None|Deployment / Model gateway|Restart|business_capabilities/memory/store.py:209|
|AGENT_MEMORY_PII_MASKING_ENABLED|Memory pii masking enabled|True|Deployment|Restart|business_capabilities/memory/governance.py:53|
|AGENT_MEMORY_RULE_SCAN_INTERVAL_MINUTES|Memory rule scan interval minutes|15|Deployment|Restart|business_capabilities/memory/alerting.py:189|
|AGENT_MEMORY_FLAG_INJECT_MAX|Memory flag inject max|3|Memory|Next task|business_capabilities/memory/injection.py:77|
|AGENT_MEMORY_BLACKLIST_AUTO_HANDOFF|Memory blacklist auto handoff|False|Deployment|Restart|applications/platform_runtime/api/routes.py:781|
|AGENT_MEMORY_DECAY_HALF_LIFE_DAYS_PROFILE|Memory decay half life days profile|365|Deployment|Restart|business_capabilities/memory/decay.py:51|
|AGENT_MEMORY_DECAY_HALF_LIFE_DAYS_PREFERENCE|Memory decay half life days preference|90|Deployment|Restart|business_capabilities/memory/decay.py:52|
|AGENT_MEMORY_DECAY_HALF_LIFE_DAYS_EVENT|Memory decay half life days event|30|Deployment|Restart|business_capabilities/memory/decay.py:53|
|AGENT_MEMORY_DECAY_MIN_CONFIDENCE|Memory decay min confidence|0.3|Deployment|Restart|applications/seed_memory_phase7.py:646|
|AGENT_MEMORY_MAX_ITEMS_PER_CUSTOMER|Memory max items per customer|200|Deployment|Restart|business_capabilities/memory/decay.py:15|
|AGENT_MEMORY_REINFORCE_SAMPLE_RATE|Memory reinforce sample rate|1.0|Memory|Next task|business_capabilities/memory/injection.py:123|
|AGENT_MEMORY_INJECTION_LOG_RETENTION_DAYS|Memory injection logs (days)|90|Retention|Next cleanup|business_capabilities/memory/worker.py:397|
|AGENT_MEMORY_ALERT_SCAN_INTERVAL_MINUTES|Memory alert scan interval minutes|15|Deployment|Next scan|business_capabilities/memory/alerting.py:412|
|AGENT_MEMORY_ALERT_COOLDOWN_MINUTES|Memory alert cooldown minutes|60|Memory|Next scan|business_capabilities/memory/alerting.py:350|
|AGENT_MEMORY_ALERT_PENDING_TASK_MAX_AGE_MINUTES|Memory alert pending task max age minutes|60|Memory|Next scan|applications/seed_memory_phase7.py:95|
|AGENT_MEMORY_ALERT_PENDING_BACKLOG_THRESHOLD|Memory alert pending backlog threshold|500|Memory|Next scan|business_capabilities/memory/alerting.py:204|
|AGENT_MEMORY_ALERT_VECTOR_FALLBACK_RATE|Memory alert vector fallback rate|0.2|Memory|Next scan|business_capabilities/memory/alerting.py:149|
|AGENT_MEMORY_ALERT_WEBHOOK_URL|Memory alert webhook url|Empty|Deployment|Next scan|business_capabilities/memory/alerting.py:450|
|AGENT_MEMORY_ALERT_WEBHOOK_TIMEOUT_SECONDS|Memory alert webhook timeout seconds|5|Deployment|Next scan|business_capabilities/memory/alerting.py:462|
|AGENT_MODEL_BACKEND|Model backend|demo|Deployment / Model gateway|Restart|applications/seed_execution_platform.py:427|
|AGENT_MODEL_NAME|Model name|Empty|Deployment / Model gateway|Restart|applications/seed.py:73|
|AGENT_MODEL_API_KEY|Model api key|Omitted|Deployment / Model gateway|Restart|applications/platform_runtime/runtime_composition.py:450|
|AGENT_MODEL_BASE_URL|Model base url|None|Deployment / Model gateway|Restart|core_platform/platform_services/model_gateway/service.py:116|
|AGENT_MODEL_USE_RESPONSES_API|Model use responses api|True|Deployment / Model gateway|Restart|core_platform/platform_services/model_gateway/service.py:117|
|AGENT_MODEL_MAX_OUTPUT_TOKENS|Model max output tokens|Omitted|Deployment / Model gateway|Restart|core_platform/platform_services/model_gateway/service.py:120|
|AGENT_MODEL_GATEWAY_ALLOWED_HOSTS|Model gateway allowed hosts|Omitted|Deployment / Model gateway|Restart|applications/platform_runtime/runtime_composition.py:1587|
|AGENT_MODEL_GATEWAY_UI_ALLOWED_HOSTS|Model gateway ui allowed hosts|False|Deployment / Model gateway|Restart|core_platform/platform_services/model_gateway/host_allowlist.py:150|
|AGENT_MODEL_GATEWAY_CONCURRENCY|Model gateway concurrency|8|Deployment / Model gateway|Restart|applications/platform_runtime/runtime_composition.py:1427|
|AGENT_MODEL_CREDENTIAL_KEY_FILE|Model credential key file|Omitted|Deployment / Model gateway|Restart|business_capabilities/channel/service.py:95|
|AGENT_MODEL_GATEWAY_MEDIA_BYTES|Model gateway media bytes|5000000|Deployment / Model gateway|Restart|core_platform/platform_services/model_gateway/gateway.py:138|
|AGENT_MODEL_GATEWAY_RESPONSE_BYTES|Model gateway response bytes|10000000|Deployment / Model gateway|Restart|core_platform/platform_services/model_gateway/discovery.py:36|
|AGENT_KNOWLEDGE_UPLOAD_BYTES|Knowledge upload bytes|20000000|Deployment / Knowledge|Restart|applications/platform_runtime/api/routes.py:1539|
|AGENT_KNOWLEDGE_EXTRACTED_CHARS|Knowledge extracted chars|2000000|Deployment / Knowledge|Restart|business_capabilities/knowledge/parsers.py:153|
|AGENT_EXTERNAL_PLUGIN_DIRECTORY|External plugin directory|None|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1465|
|AGENT_EXTENSION_LIFECYCLE_TIMEOUT_SECONDS|Extension lifecycle timeout seconds|30.0|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1395|
|AGENT_MONITOR_FAST_INTERVAL_SECONDS|Fast interval seconds|60|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:310|
|AGENT_MONITOR_BUSINESS_INTERVAL_SECONDS|Business interval seconds|300|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/service.py:157|
|AGENT_MONITOR_INTEGRATION_INTERVAL_SECONDS|Integration interval seconds|300|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/service.py:158|
|AGENT_MONITOR_MODEL_PROBE_INTERVAL_SECONDS|Model probe interval seconds|300|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/service.py:159|
|AGENT_MONITOR_DAILY_INTERVAL_SECONDS|Daily interval seconds|86400|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/service.py:160|
|AGENT_MONITOR_STALE_AFTER_SECONDS|Monitor stale after seconds|180|Deployment|Restart|core_platform/platform_services/monitoring/service.py:499|
|AGENT_MONITOR_P0_CONFIRM_ROUNDS|P0 confirm rounds|1|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/service.py:319|
|AGENT_MONITOR_P1_CONFIRM_ROUNDS|P1 confirm rounds|2|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/service.py:320|
|AGENT_MONITOR_P2_CONFIRM_ROUNDS|P2 confirm rounds|3|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/service.py:321|
|AGENT_MONITOR_RECOVER_ROUNDS|Recover rounds|3|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/service.py:332|
|AGENT_MONITOR_REMINDER_MINUTES|Reminder minutes|120|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/service.py:448|
|AGENT_MONITOR_PG_LATENCY_WARN_MS|Pg latency warn ms|500|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:25|
|AGENT_MONITOR_POOL_WARN_RATIO|Pool warn ratio|0.8|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:55|
|AGENT_MONITOR_POOL_FAIL_RATIO|Pool fail ratio|0.95|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:53|
|AGENT_MONITOR_CPU_WARN_RATIO|Cpu warn ratio|0.75|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:81|
|AGENT_MONITOR_CPU_FAIL_RATIO|Cpu fail ratio|0.9|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:82|
|AGENT_MONITOR_MEMORY_WARN_RATIO|Memory warn ratio|0.75|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:90|
|AGENT_MONITOR_MEMORY_FAIL_RATIO|Memory fail ratio|0.9|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:91|
|AGENT_MONITOR_QUEUE_WARN_AGE_SECONDS|Queue warn age seconds|300|Monitoring and alerts|Next scan|applications/platform_runtime/monitoring_checks.py:201|
|AGENT_MONITOR_QUEUE_FAIL_AGE_SECONDS|Queue fail age seconds|900|Monitoring and alerts|Next scan|applications/platform_runtime/monitoring_checks.py:199|
|AGENT_MONITOR_WORKER_HEARTBEAT_TIMEOUT_SECONDS|Worker heartbeat timeout seconds|60|Monitoring and alerts|Next scan|applications/platform_runtime/monitoring_checks.py:218|
|AGENT_MONITOR_PROBE_WARN_AGE_MINUTES|Probe warn age minutes|15|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:262|
|AGENT_MONITOR_PROBE_FAIL_AGE_MINUTES|Probe fail age minutes|30|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:257|
|AGENT_MONITOR_MODEL_SUCCESS_WARN_RATIO|Model success warn ratio|0.95|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:199|
|AGENT_MONITOR_MODEL_SUCCESS_FAIL_RATIO|Model success fail ratio|0.8|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:197|
|AGENT_MONITOR_MODEL_ERROR_WARN_RATIO|Model error warn ratio|0.1|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:211|
|AGENT_MONITOR_MODEL_LATENCY_WARN_RATIO|Model latency warn ratio|0.5|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:230|
|AGENT_MONITOR_MODEL_LATENCY_FAIL_RATIO|Model latency fail ratio|1.0|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:228|
|AGENT_MONITOR_QUOTA_WARN_RATIO|Quota warn ratio|0.7|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:242|
|AGENT_MONITOR_QUOTA_FAIL_RATIO|Quota fail ratio|0.9|Monitoring and alerts|Next scan|core_platform/platform_services/monitoring/rules.py:240|
|AGENT_MONITOR_RUN_FAILURE_WARN_RATIO|Run failure warn ratio|0.05|Monitoring and alerts|Next scan|applications/platform_runtime/monitoring_checks.py:252|
|AGENT_MONITOR_RUN_FAILURE_FAIL_RATIO|Run failure fail ratio|0.1|Monitoring and alerts|Next scan|applications/platform_runtime/monitoring_checks.py:253|
|AGENT_MONITOR_TOOL_FAILURE_WARN_RATIO|Tool failure warn ratio|0.02|Monitoring and alerts|Next scan|applications/platform_runtime/monitoring_checks.py:263|
|AGENT_MONITOR_TOOL_FAILURE_FAIL_RATIO|Tool failure fail ratio|0.05|Monitoring and alerts|Next scan|applications/platform_runtime/monitoring_checks.py:264|
|AGENT_MONITOR_HANDOFF_WARN_AGE_SECONDS|Handoff warn age seconds|900|Monitoring and alerts|Next scan|applications/platform_runtime/monitoring_checks.py:277|
|AGENT_MONITOR_HANDOFF_FAIL_AGE_SECONDS|Handoff fail age seconds|1800|Monitoring and alerts|Next scan|applications/platform_runtime/monitoring_checks.py:275|
|AGENT_MONITOR_PRUNE_INTERVAL_SECONDS|Monitoring cleanup interval (s)|86400|Retention|Next cleanup|core_platform/platform_services/monitoring/service.py:292|
|AGENT_MONITOR_NOTIFICATION_RETENTION_DAYS|Closed alerts (days)|90|Retention|Next cleanup|core_platform/platform_services/monitoring/service.py:302|
|AGENT_MONITOR_SCAN_RETENTION_DAYS|Scan history (days)|7|Retention|Next cleanup|core_platform/platform_services/monitoring/service.py:311|
|AGENT_KNOWLEDGE_PARSER_URL|Knowledge parser url|None|Deployment / Knowledge|Restart|business_capabilities/knowledge/ingestion.py:112|
|AGENT_KNOWLEDGE_MINERU_API_TOKEN|Knowledge mineru api token|Omitted|Deployment / Knowledge|Restart|business_capabilities/knowledge/parsers.py:158|
|AGENT_KNOWLEDGE_DIRECTORY_SCOPE|Knowledge directory scope|None|Deployment / Knowledge|Restart|applications/seed_knowledge_runtime_demo.py:333|
|AGENT_KNOWLEDGE_PARSER_MODE|Knowledge parser mode|None|Deployment / Knowledge|Restart|business_capabilities/knowledge/parsers.py:134|
|AGENT_KNOWLEDGE_INTERNAL_PARSER_FORMATS|Knowledge internal parser formats|PydanticUndefined|Deployment / Knowledge|Restart|business_capabilities/knowledge/parsers.py:136|
|AGENT_KNOWLEDGE_EXTERNAL_PARSER_FORMATS|Knowledge external parser formats|PydanticUndefined|Deployment / Knowledge|Restart|business_capabilities/knowledge/parsers.py:135|
|AGENT_KNOWLEDGE_VECTOR_BACKEND|Knowledge vector backend|pgvector|Deployment / Knowledge|Restart|business_capabilities/knowledge/vector_backends.py:185|
|AGENT_KNOWLEDGE_PGVECTOR_HNSW|Knowledge pgvector hnsw|True|Deployment / Knowledge|Restart|business_capabilities/knowledge/vector_backends.py:230|
|AGENT_MILVUS_URL|Milvus url|None|Deployment / Knowledge|Restart|business_capabilities/knowledge/routes.py:139|
|AGENT_MILVUS_TOKEN|Milvus token|Omitted|Deployment / Knowledge|Restart|applications/platform_runtime/runtime_composition.py:445|
|AGENT_KNOWLEDGE_S3_ENDPOINT|Knowledge s3 endpoint|None|Deployment / Knowledge|Restart|core_platform/platform_services/monitoring/collectors.py:203|
|AGENT_KNOWLEDGE_S3_BUCKET|Knowledge s3 bucket|None|Deployment / Knowledge|Restart|business_capabilities/knowledge/ingestion.py:223|
|AGENT_KNOWLEDGE_S3_ACCESS_KEY|Knowledge s3 access key|Omitted|Deployment / Knowledge|Restart|applications/platform_runtime/runtime_composition.py:443|
|AGENT_KNOWLEDGE_S3_SECRET_KEY|Knowledge s3 secret key|Omitted|Deployment / Knowledge|Restart|applications/platform_runtime/runtime_composition.py:444|
|AGENT_SKILL_S3_ENDPOINT|Skill s3 endpoint|None|Deployment / Skills|Restart|core_platform/platform_services/storage/objects.py:93|
|AGENT_SKILL_S3_BUCKET|Skill s3 bucket|None|Deployment / Skills|Restart|core_platform/platform_services/storage/objects.py:94|
|AGENT_SKILL_S3_ACCESS_KEY|Skill s3 access key|Omitted|Deployment / Skills|Restart|core_platform/platform_services/storage/objects.py:95|
|AGENT_SKILL_S3_SECRET_KEY|Skill s3 secret key|Omitted|Deployment / Skills|Restart|core_platform/platform_services/storage/objects.py:96|
|AGENT_SKILL_PACKAGE_BYTES|Skill package bytes|52428800|Deployment / Skills|Restart|business_capabilities/skill_library/routes.py:104|
|AGENT_TOOLS_FILE|Tools file|None|Deployment|Restart|applications/platform_runtime/runtime_composition.py:1378|
|AGENT_SYSTEM_PROMPT|System prompt|Omitted|Deployment|Restart|applications/seed.py:98|
