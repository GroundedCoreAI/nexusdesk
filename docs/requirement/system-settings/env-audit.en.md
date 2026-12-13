# Environment configuration audit

Compared templates at 1f8d43b and the local backup, counting unique keys including commented examples. No credentials or operator values are recorded.

Restored Codex, sandbox, authentication and network, memory alert, worker and deployment examples. All 210 local settings matched with process overrides excluded. Both init scripts generated 67 keys with 16 active. Template changes do not imply a backend feature was removed.

## backend/.env

Previously 173 keys, now 59 with 24 active. Removed 117 and added 3.

|Variable|Purpose|Before|After|Source|Text comparison|
|---|---|---|---|---|---|
|AGENT_API_TOKEN|Api token|Comment|Comment|Backend environment|Changed|
|AGENT_APPLICATION_TAB_ID|Application tab id|Comment|Absent|Backend environment|—|
|AGENT_APPLICATION_TAB_SCOPE|Application tab scope|Comment|Absent|Backend environment|—|
|AGENT_ASSISTANT_PROFILE_SCOPE|Assistant profile scope|Comment|Absent|Backend environment|—|
|AGENT_AUTHORIZATION_CONTEXT_TTL_SECONDS|Authorization context ttl seconds|Comment|Absent|Backend environment|—|
|AGENT_CS_ROUTING_HANDOFF_RULES|Cs routing handoff rules|Comment|Absent|Deployment or extension|—|
|AGENT_CS_ROUTING_TRACE_ENABLED|Cs routing trace enabled|Comment|Absent|Deployment or extension|—|
|AGENT_DATABASE_POOL_SIZE|Database pool size|Absent|Comment|Backend environment|—|
|AGENT_EMBEDDED_CHANNEL_WORKER|Embedded channel worker|Absent|Comment|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_CACHE_CAPACITY|Execution capability cache capacity|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_CACHE_RETRY_SECONDS|Execution capability cache retry seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_DEPLOYMENT_IDENTITY|Execution capability deployment identity|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_POLICY_CACHE_SECONDS|Execution capability policy cache seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_POLICY_TIMEOUT_SECONDS|Execution capability policy timeout seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_POLICY_VERSION|Execution capability policy version|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_PROBE_CACHE_SECONDS|Execution capability probe cache seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_PROBE_MAX_CONCURRENCY|Execution capability probe max concurrency|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_PROBE_TIMEOUT_SECONDS|Execution capability probe timeout seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_WARM_REFRESH_SECONDS|Execution capability warm refresh seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CREDENTIAL_GRANT_TTL_SECONDS|Execution credential grant ttl seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_EVENT_CLEANUP_INTERVAL_SECONDS|Execution event cleanup interval seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_EVENT_RETENTION_DAYS|Execution events (days)|Active|Absent|System settings|—|
|AGENT_EXECUTION_OUTBOX_BATCH_SIZE|Execution outbox batch size|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_OUTBOX_POLL_SECONDS|Execution outbox poll seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PARSER_MAX_DIAGNOSTICS_PER_MINUTE|Execution parser max diagnostics per minute|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PARSER_SAMPLE_MAX_BYTES|Execution parser sample max bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_CANCEL_GRACE_SECONDS|Execution process cancel grace seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_KILL_TIMEOUT_SECONDS|Execution process kill timeout seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_OUTPUT_MAX_BYTES|Execution process output max bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_RECONCILE_INTERVAL_SECONDS|Execution process reconcile interval seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_WALL_TIMEOUT_SECONDS|Execution process wall timeout seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_RESOURCE_CPU_SECONDS|Execution resource cpu seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_RESOURCE_MAX_PROCESSES|Execution resource max processes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_RESOURCE_SAMPLE_INTERVAL_SECONDS|Execution resource sample interval seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_SANDBOX_DOCKER_ALLOWLIST|Execution sandbox docker allowlist|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_SANDBOX_DOCKER_IMAGE|Execution sandbox docker image|Comment|Comment|Backend environment|Changed|
|AGENT_EXECUTION_SANDBOX_DOCKER_PROXY_ENDPOINT|Execution sandbox docker proxy endpoint|Comment|Comment|Backend environment|Changed|
|AGENT_EXECUTION_SNAPSHOT_MAX_BYTES|Execution snapshot max bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_WORKDIR_CLEANUP_INTERVAL_SECONDS|Execution workdir cleanup interval seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_WORKDIR_FAILED_RETENTION_SECONDS|Failed workspaces (s)|Active|Absent|System settings|—|
|AGENT_EXECUTION_WORKDIR_MAX_BYTES|Execution workdir max bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_WORKDIR_MAX_FILE_BYTES|Execution workdir max file bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_WORKDIR_RETENTION_SECONDS|Successful workspaces (s)|Active|Absent|System settings|—|
|AGENT_EXECUTION_WORKDIR_ROOT|Execution workdir root|Active|Absent|Backend environment|—|
|AGENT_EXTENSION_LIFECYCLE_TIMEOUT_SECONDS|Extension lifecycle timeout seconds|Comment|Absent|Backend environment|—|
|AGENT_EXTERNAL_PLUGIN_DIRECTORY|External plugin directory|Comment|Absent|Backend environment|—|
|AGENT_KNOWLEDGE_DIRECTORY_SCOPE|Knowledge directory scope|Comment|Absent|Backend environment|—|
|AGENT_KNOWLEDGE_EXTRACTED_CHARS|Knowledge extracted chars|Active|Absent|Backend environment|—|
|AGENT_KNOWLEDGE_PGVECTOR_HNSW|Knowledge pgvector hnsw|Comment|Absent|Backend environment|—|
|AGENT_KNOWLEDGE_UPLOAD_BYTES|Knowledge upload bytes|Active|Absent|Backend environment|—|
|AGENT_KNOWLEDGE_VECTOR_BACKEND|Knowledge vector backend|Comment|Comment|Backend environment|Changed|
|AGENT_MAX_MODEL_ROUNDS|Model round limit|Active|Absent|System settings|—|
|AGENT_MAX_TOOL_CALLS|Max tool calls|Active|Absent|System settings|—|
|AGENT_MEMORY_ALERT_COOLDOWN_MINUTES|Memory alert cooldown minutes|Comment|Absent|System settings|—|
|AGENT_MEMORY_ALERT_PENDING_BACKLOG_THRESHOLD|Memory alert pending backlog threshold|Comment|Absent|System settings|—|
|AGENT_MEMORY_ALERT_PENDING_TASK_MAX_AGE_MINUTES|Memory alert pending task max age minutes|Comment|Absent|System settings|—|
|AGENT_MEMORY_ALERT_VECTOR_FALLBACK_RATE|Memory alert vector fallback rate|Comment|Absent|System settings|—|
|AGENT_MEMORY_ALERT_WEBHOOK_URL|Memory alert webhook url|Comment|Comment|Backend environment|Changed|
|AGENT_METRIC_RUN_COUNT_DAY|Metric run count day|Comment|Absent|Backend environment|—|
|AGENT_METRIC_RUN_COUNT_SCOPE|Metric run count scope|Comment|Absent|Backend environment|—|
|AGENT_MODEL_API_KEY|Model api key|Comment|Absent|Backend environment|—|
|AGENT_MODEL_BACKEND|Model backend|Active|Absent|Backend environment|—|
|AGENT_MODEL_BASE_URL|Model base url|Comment|Absent|Backend environment|—|
|AGENT_MODEL_CREDENTIAL_KEY_FILE|Model credential key file|Absent|Comment|Backend environment|—|
|AGENT_MODEL_GATEWAY_ALLOWED_HOSTS|Model gateway allowed hosts|Comment|Comment|Backend environment|Changed|
|AGENT_MODEL_GATEWAY_CONCURRENCY|Model gateway concurrency|Active|Absent|Backend environment|—|
|AGENT_MODEL_GATEWAY_MEDIA_BYTES|Model gateway media bytes|Active|Absent|Backend environment|—|
|AGENT_MODEL_GATEWAY_RESPONSE_BYTES|Model gateway response bytes|Active|Absent|Backend environment|—|
|AGENT_MODEL_NAME|Model name|Comment|Absent|Backend environment|—|
|AGENT_MODEL_TIMEOUT_SECONDS|Model timeout seconds|Active|Absent|Backend environment|—|
|AGENT_MODEL_USE_RESPONSES_API|Model use responses api|Active|Absent|Backend environment|—|
|AGENT_MONITOR_BUSINESS_INTERVAL_SECONDS|Business interval seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_CPU_FAIL_RATIO|Cpu fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_CPU_WARN_RATIO|Cpu warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_DAILY_INTERVAL_SECONDS|Daily interval seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_FAST_INTERVAL_SECONDS|Fast interval seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_HANDOFF_FAIL_AGE_SECONDS|Handoff fail age seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_HANDOFF_WARN_AGE_SECONDS|Handoff warn age seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_INTEGRATION_INTERVAL_SECONDS|Integration interval seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_MEMORY_FAIL_RATIO|Memory fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_MEMORY_WARN_RATIO|Memory warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_MODEL_ERROR_WARN_RATIO|Model error warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_MODEL_LATENCY_FAIL_RATIO|Model latency fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_MODEL_LATENCY_WARN_RATIO|Model latency warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_MODEL_PROBE_INTERVAL_SECONDS|Model probe interval seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_MODEL_SUCCESS_FAIL_RATIO|Model success fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_MODEL_SUCCESS_WARN_RATIO|Model success warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_NOTIFICATION_RETENTION_DAYS|Closed alerts (days)|Comment|Absent|System settings|—|
|AGENT_MONITOR_P0_CONFIRM_ROUNDS|P0 confirm rounds|Comment|Absent|System settings|—|
|AGENT_MONITOR_P1_CONFIRM_ROUNDS|P1 confirm rounds|Comment|Absent|System settings|—|
|AGENT_MONITOR_P2_CONFIRM_ROUNDS|P2 confirm rounds|Comment|Absent|System settings|—|
|AGENT_MONITOR_PG_LATENCY_WARN_MS|Pg latency warn ms|Comment|Absent|System settings|—|
|AGENT_MONITOR_POOL_FAIL_RATIO|Pool fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_POOL_WARN_RATIO|Pool warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_PROBE_FAIL_AGE_MINUTES|Probe fail age minutes|Comment|Absent|System settings|—|
|AGENT_MONITOR_PROBE_WARN_AGE_MINUTES|Probe warn age minutes|Comment|Absent|System settings|—|
|AGENT_MONITOR_PRUNE_INTERVAL_SECONDS|Monitoring cleanup interval (s)|Comment|Absent|System settings|—|
|AGENT_MONITOR_QUEUE_FAIL_AGE_SECONDS|Queue fail age seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_QUEUE_WARN_AGE_SECONDS|Queue warn age seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_QUOTA_FAIL_RATIO|Quota fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_QUOTA_WARN_RATIO|Quota warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_RECOVER_ROUNDS|Recover rounds|Comment|Absent|System settings|—|
|AGENT_MONITOR_REMINDER_MINUTES|Reminder minutes|Comment|Absent|System settings|—|
|AGENT_MONITOR_RUN_FAILURE_FAIL_RATIO|Run failure fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_RUN_FAILURE_WARN_RATIO|Run failure warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_SCAN_RETENTION_DAYS|Scan history (days)|Comment|Absent|System settings|—|
|AGENT_MONITOR_STALE_AFTER_SECONDS|Monitor stale after seconds|Comment|Absent|Backend environment|—|
|AGENT_MONITOR_TOOL_FAILURE_FAIL_RATIO|Tool failure fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_TOOL_FAILURE_WARN_RATIO|Tool failure warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_WORKER_HEARTBEAT_TIMEOUT_SECONDS|Worker heartbeat timeout seconds|Comment|Absent|System settings|—|
|AGENT_OPERATOR_API_TOKEN|Operator api token|Comment|Comment|Backend environment|Changed|
|AGENT_QUEUE_CAPACITY|Queue capacity|Active|Comment|Backend environment|—|
|AGENT_RUN_TIMEOUT_SECONDS|Run timeout seconds|Active|Absent|System settings|—|
|AGENT_SEED_EXECUTION_GOVERNANCE_DEMO|Seed execution governance demo|Comment|Absent|Backend environment|—|
|AGENT_SEED_INDUSTRIES|Seed industries|Comment|Absent|Backend environment|—|
|AGENT_SEED_LOCALE|Seed locale|Comment|Absent|Backend environment|—|
|AGENT_SEED_SAMPLE_SKILLS|Seed sample skills|Active|Absent|Backend environment|—|
|AGENT_SERVICE_APP_CONNECTION_TIMEOUT_MAX|Service app connection timeout max|Active|Absent|Backend environment|—|
|AGENT_SERVICE_APP_CONNECTION_TIMEOUT_SECONDS|Service app connection timeout seconds|Active|Absent|Backend environment|—|
|AGENT_SERVICE_APP_CREDENTIAL_KEY_FILE|Service app credential key file|Comment|Comment|Backend environment|Changed|
|AGENT_SERVICE_APP_DEFAULT_PAGE_SIZE|Service app default page size|Active|Absent|Backend environment|—|
|AGENT_SERVICE_APP_EXAMPLES_ENABLED|Service app examples enabled|Active|Absent|Backend environment|—|
|AGENT_SKILL_AI_PROFILE_ID|Skill ai profile id|Comment|Absent|Backend environment|—|
|AGENT_SKILL_AI_PROFILE_VERSION|Skill ai profile version|Active|Absent|Backend environment|—|
|AGENT_SKILL_QUERY_CONTRACT_SCOPE|Skill query contract scope|Comment|Absent|Backend environment|—|
|AGENT_SKILL_TEST_MAX_INPUT_CHARS|Maximum test input characters|Active|Absent|System settings|—|
|AGENT_SKILL_TEST_MAX_OUTPUT_CHARS|Maximum test output characters|Active|Absent|System settings|—|
|AGENT_SKILL_TEST_TIMEOUT_SECONDS|Test timeout (s)|Active|Absent|System settings|—|
|AGENT_TENANT_CAPACITY|Tenant capacity|Active|Comment|Backend environment|—|
|AGENT_TOOL_CONCURRENCY|Concurrent HTTP tools per worker|Active|Absent|System settings|—|
|AGENT_TOOL_SECRET_CRM|Tool secret crm|Comment|Absent|Deployment or extension|—|
|AGENT_VIEWER_API_TOKEN|Viewer api token|Comment|Comment|Backend environment|Changed|

## backend/.env.example

Previously 174 keys, now 58 with 4 active. Removed 119 and added 3.

|Variable|Purpose|Before|After|Source|Text comparison|
|---|---|---|---|---|---|
|AGENT_API_TOKEN|Api token|Comment|Comment|Backend environment|Changed|
|AGENT_APPLICATION_TAB_ID|Application tab id|Comment|Absent|Backend environment|—|
|AGENT_APPLICATION_TAB_SCOPE|Application tab scope|Comment|Absent|Backend environment|—|
|AGENT_APP_NAME|App name|Active|Absent|Backend environment|—|
|AGENT_ASSISTANT_PROFILE_SCOPE|Assistant profile scope|Comment|Absent|Backend environment|—|
|AGENT_AUTHORIZATION_CONTEXT_TTL_SECONDS|Authorization context ttl seconds|Comment|Absent|Backend environment|—|
|AGENT_AUTHORIZATION_GOVERNANCE_SCOPE|Authorization governance scope|Comment|Absent|Backend environment|—|
|AGENT_CODEX_ALLOWED_VERSIONS|Codex allowed versions|Comment|Comment|Backend environment|Changed|
|AGENT_CODEX_CLI_EXECUTABLE_PATH|Codex cli executable path|Comment|Comment|Backend environment|Changed|
|AGENT_CODEX_TRUSTED_TENANTS|Codex trusted tenants|Comment|Comment|Backend environment|Changed|
|AGENT_CS_ROUTING_HANDOFF_RULES|Cs routing handoff rules|Comment|Absent|Deployment or extension|—|
|AGENT_CS_ROUTING_TRACE_ENABLED|Cs routing trace enabled|Comment|Absent|Deployment or extension|—|
|AGENT_DATABASE_POOL_SIZE|Database pool size|Absent|Comment|Backend environment|—|
|AGENT_EMBEDDED_CHANNEL_WORKER|Embedded channel worker|Absent|Comment|Backend environment|—|
|AGENT_EMBEDDED_WORKER|Embedded worker|Active|Comment|Backend environment|—|
|AGENT_ENVIRONMENT|Environment|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_CACHE_CAPACITY|Execution capability cache capacity|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_CACHE_RETRY_SECONDS|Execution capability cache retry seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_DEPLOYMENT_IDENTITY|Execution capability deployment identity|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_POLICY_CACHE_SECONDS|Execution capability policy cache seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_POLICY_TIMEOUT_SECONDS|Execution capability policy timeout seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_POLICY_VERSION|Execution capability policy version|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_PROBE_CACHE_SECONDS|Execution capability probe cache seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_PROBE_MAX_CONCURRENCY|Execution capability probe max concurrency|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_PROBE_TIMEOUT_SECONDS|Execution capability probe timeout seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CAPABILITY_WARM_REFRESH_SECONDS|Execution capability warm refresh seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CREDENTIAL_GRANT_TTL_SECONDS|Execution credential grant ttl seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_CREDENTIAL_KEY_FILE|Execution credential key file|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_EVENT_CLEANUP_INTERVAL_SECONDS|Execution event cleanup interval seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_EVENT_RETENTION_DAYS|Execution events (days)|Active|Absent|System settings|—|
|AGENT_EXECUTION_OUTBOX_BATCH_SIZE|Execution outbox batch size|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_OUTBOX_POLL_SECONDS|Execution outbox poll seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PARSER_MAX_DIAGNOSTICS_PER_MINUTE|Execution parser max diagnostics per minute|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PARSER_SAMPLE_MAX_BYTES|Execution parser sample max bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_CANCEL_GRACE_SECONDS|Execution process cancel grace seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_KILL_TIMEOUT_SECONDS|Execution process kill timeout seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_OUTPUT_MAX_BYTES|Execution process output max bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_RECONCILE_INTERVAL_SECONDS|Execution process reconcile interval seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_WALL_TIMEOUT_SECONDS|Execution process wall timeout seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_RESOURCE_CPU_SECONDS|Execution resource cpu seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_RESOURCE_ENFORCEMENT_REQUIRED|Execution resource enforcement required|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_RESOURCE_MAX_PROCESSES|Execution resource max processes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_RESOURCE_MEMORY_BYTES|Execution resource memory bytes|Active|Comment|Backend environment|Changed|
|AGENT_EXECUTION_RESOURCE_SAMPLE_INTERVAL_SECONDS|Execution resource sample interval seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_RUNTIME_HOST_ID|Execution runtime host id|Comment|Comment|Backend environment|Changed|
|AGENT_EXECUTION_SANDBOX_DOCKER_ALLOWLIST|Execution sandbox docker allowlist|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_SANDBOX_DOCKER_IMAGE|Execution sandbox docker image|Comment|Comment|Backend environment|Changed|
|AGENT_EXECUTION_SANDBOX_DOCKER_PROXY_ENDPOINT|Execution sandbox docker proxy endpoint|Comment|Comment|Backend environment|Changed|
|AGENT_EXECUTION_SANDBOX_PROVIDER|Execution sandbox provider|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_SANDBOX_REQUIRED|Execution sandbox required|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_SNAPSHOT_MAX_BYTES|Execution snapshot max bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_UNTRUSTED_TENANTS_ENABLED|Execution untrusted tenants enabled|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_WORKDIR_CLEANUP_INTERVAL_SECONDS|Execution workdir cleanup interval seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_WORKDIR_FAILED_RETENTION_SECONDS|Failed workspaces (s)|Active|Absent|System settings|—|
|AGENT_EXECUTION_WORKDIR_MAX_BYTES|Execution workdir max bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_WORKDIR_MAX_FILE_BYTES|Execution workdir max file bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_WORKDIR_RETENTION_SECONDS|Successful workspaces (s)|Active|Absent|System settings|—|
|AGENT_EXECUTION_WORKDIR_ROOT|Execution workdir root|Active|Absent|Backend environment|—|
|AGENT_EXTENSION_LIFECYCLE_TIMEOUT_SECONDS|Extension lifecycle timeout seconds|Comment|Absent|Backend environment|—|
|AGENT_EXTERNAL_PLUGIN_DIRECTORY|External plugin directory|Comment|Absent|Backend environment|—|
|AGENT_KNOWLEDGE_DIRECTORY_SCOPE|Knowledge directory scope|Comment|Absent|Backend environment|—|
|AGENT_KNOWLEDGE_EXTERNAL_PARSER_FORMATS|Knowledge external parser formats|Active|Comment|Backend environment|—|
|AGENT_KNOWLEDGE_EXTRACTED_CHARS|Knowledge extracted chars|Active|Absent|Backend environment|—|
|AGENT_KNOWLEDGE_INTERNAL_PARSER_FORMATS|Knowledge internal parser formats|Active|Comment|Backend environment|—|
|AGENT_KNOWLEDGE_PARSER_MODE|Knowledge parser mode|Active|Comment|Backend environment|—|
|AGENT_KNOWLEDGE_PGVECTOR_HNSW|Knowledge pgvector hnsw|Comment|Absent|Backend environment|—|
|AGENT_KNOWLEDGE_S3_BUCKET|Knowledge s3 bucket|Comment|Comment|Backend environment|Changed|
|AGENT_KNOWLEDGE_UPLOAD_BYTES|Knowledge upload bytes|Active|Absent|Backend environment|—|
|AGENT_KNOWLEDGE_VECTOR_BACKEND|Knowledge vector backend|Comment|Comment|Backend environment|Changed|
|AGENT_MAX_MODEL_ROUNDS|Model round limit|Active|Absent|System settings|—|
|AGENT_MAX_TOOL_CALLS|Max tool calls|Active|Absent|System settings|—|
|AGENT_MEMORY_ALERT_COOLDOWN_MINUTES|Memory alert cooldown minutes|Comment|Absent|System settings|—|
|AGENT_MEMORY_ALERT_PENDING_BACKLOG_THRESHOLD|Memory alert pending backlog threshold|Comment|Absent|System settings|—|
|AGENT_MEMORY_ALERT_PENDING_TASK_MAX_AGE_MINUTES|Memory alert pending task max age minutes|Comment|Absent|System settings|—|
|AGENT_MEMORY_ALERT_VECTOR_FALLBACK_RATE|Memory alert vector fallback rate|Comment|Absent|System settings|—|
|AGENT_MEMORY_ALERT_WEBHOOK_URL|Memory alert webhook url|Comment|Comment|Backend environment|Changed|
|AGENT_METRIC_RUN_COUNT_DAY|Metric run count day|Comment|Absent|Backend environment|—|
|AGENT_METRIC_RUN_COUNT_SCOPE|Metric run count scope|Comment|Absent|Backend environment|—|
|AGENT_MODEL_API_KEY|Model api key|Comment|Absent|Backend environment|—|
|AGENT_MODEL_BACKEND|Model backend|Active|Absent|Backend environment|—|
|AGENT_MODEL_BASE_URL|Model base url|Comment|Absent|Backend environment|—|
|AGENT_MODEL_CREDENTIAL_KEY_FILE|Model credential key file|Absent|Comment|Backend environment|—|
|AGENT_MODEL_GATEWAY_ALLOWED_HOSTS|Model gateway allowed hosts|Comment|Comment|Backend environment|Changed|
|AGENT_MODEL_GATEWAY_CONCURRENCY|Model gateway concurrency|Active|Absent|Backend environment|—|
|AGENT_MODEL_GATEWAY_MEDIA_BYTES|Model gateway media bytes|Active|Absent|Backend environment|—|
|AGENT_MODEL_GATEWAY_RESPONSE_BYTES|Model gateway response bytes|Active|Absent|Backend environment|—|
|AGENT_MODEL_NAME|Model name|Comment|Absent|Backend environment|—|
|AGENT_MODEL_TIMEOUT_SECONDS|Model timeout seconds|Active|Absent|Backend environment|—|
|AGENT_MODEL_USE_RESPONSES_API|Model use responses api|Active|Absent|Backend environment|—|
|AGENT_MONITOR_BUSINESS_INTERVAL_SECONDS|Business interval seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_CPU_FAIL_RATIO|Cpu fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_CPU_WARN_RATIO|Cpu warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_DAILY_INTERVAL_SECONDS|Daily interval seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_FAST_INTERVAL_SECONDS|Fast interval seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_HANDOFF_FAIL_AGE_SECONDS|Handoff fail age seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_HANDOFF_WARN_AGE_SECONDS|Handoff warn age seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_INTEGRATION_INTERVAL_SECONDS|Integration interval seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_MEMORY_FAIL_RATIO|Memory fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_MEMORY_WARN_RATIO|Memory warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_MODEL_ERROR_WARN_RATIO|Model error warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_MODEL_LATENCY_FAIL_RATIO|Model latency fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_MODEL_LATENCY_WARN_RATIO|Model latency warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_MODEL_PROBE_INTERVAL_SECONDS|Model probe interval seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_MODEL_SUCCESS_FAIL_RATIO|Model success fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_MODEL_SUCCESS_WARN_RATIO|Model success warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_NOTIFICATION_RETENTION_DAYS|Closed alerts (days)|Comment|Absent|System settings|—|
|AGENT_MONITOR_P0_CONFIRM_ROUNDS|P0 confirm rounds|Comment|Absent|System settings|—|
|AGENT_MONITOR_P1_CONFIRM_ROUNDS|P1 confirm rounds|Comment|Absent|System settings|—|
|AGENT_MONITOR_P2_CONFIRM_ROUNDS|P2 confirm rounds|Comment|Absent|System settings|—|
|AGENT_MONITOR_PG_LATENCY_WARN_MS|Pg latency warn ms|Comment|Absent|System settings|—|
|AGENT_MONITOR_POOL_FAIL_RATIO|Pool fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_POOL_WARN_RATIO|Pool warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_PROBE_FAIL_AGE_MINUTES|Probe fail age minutes|Comment|Absent|System settings|—|
|AGENT_MONITOR_PROBE_WARN_AGE_MINUTES|Probe warn age minutes|Comment|Absent|System settings|—|
|AGENT_MONITOR_PRUNE_INTERVAL_SECONDS|Monitoring cleanup interval (s)|Comment|Absent|System settings|—|
|AGENT_MONITOR_QUEUE_FAIL_AGE_SECONDS|Queue fail age seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_QUEUE_WARN_AGE_SECONDS|Queue warn age seconds|Comment|Absent|System settings|—|
|AGENT_MONITOR_QUOTA_FAIL_RATIO|Quota fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_QUOTA_WARN_RATIO|Quota warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_RECOVER_ROUNDS|Recover rounds|Comment|Absent|System settings|—|
|AGENT_MONITOR_REMINDER_MINUTES|Reminder minutes|Comment|Absent|System settings|—|
|AGENT_MONITOR_RUN_FAILURE_FAIL_RATIO|Run failure fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_RUN_FAILURE_WARN_RATIO|Run failure warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_SCAN_RETENTION_DAYS|Scan history (days)|Comment|Absent|System settings|—|
|AGENT_MONITOR_STALE_AFTER_SECONDS|Monitor stale after seconds|Comment|Absent|Backend environment|—|
|AGENT_MONITOR_TOOL_FAILURE_FAIL_RATIO|Tool failure fail ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_TOOL_FAILURE_WARN_RATIO|Tool failure warn ratio|Comment|Absent|System settings|—|
|AGENT_MONITOR_WORKER_HEARTBEAT_TIMEOUT_SECONDS|Worker heartbeat timeout seconds|Comment|Absent|System settings|—|
|AGENT_OPERATOR_API_TOKEN|Operator api token|Comment|Comment|Backend environment|Changed|
|AGENT_QUEUE_CAPACITY|Queue capacity|Active|Comment|Backend environment|—|
|AGENT_RUN_TIMEOUT_SECONDS|Run timeout seconds|Active|Absent|System settings|—|
|AGENT_SEED_EXECUTION_GOVERNANCE_DEMO|Seed execution governance demo|Comment|Absent|Backend environment|—|
|AGENT_SEED_INDUSTRIES|Seed industries|Comment|Absent|Backend environment|—|
|AGENT_SEED_LOCALE|Seed locale|Comment|Absent|Backend environment|—|
|AGENT_SEED_SAMPLE_SKILLS|Seed sample skills|Active|Absent|Backend environment|—|
|AGENT_SERVICE_APP_CONNECTION_TIMEOUT_MAX|Service app connection timeout max|Active|Absent|Backend environment|—|
|AGENT_SERVICE_APP_CONNECTION_TIMEOUT_SECONDS|Service app connection timeout seconds|Active|Absent|Backend environment|—|
|AGENT_SERVICE_APP_CREDENTIAL_KEY_FILE|Service app credential key file|Comment|Comment|Backend environment|Changed|
|AGENT_SERVICE_APP_DEFAULT_PAGE_SIZE|Service app default page size|Active|Absent|Backend environment|—|
|AGENT_SERVICE_APP_EXAMPLES_ENABLED|Service app examples enabled|Active|Absent|Backend environment|—|
|AGENT_SKILL_AI_PROFILE_ID|Skill ai profile id|Comment|Absent|Backend environment|—|
|AGENT_SKILL_AI_PROFILE_VERSION|Skill ai profile version|Active|Absent|Backend environment|—|
|AGENT_SKILL_QUERY_CONTRACT_SCOPE|Skill query contract scope|Comment|Absent|Backend environment|—|
|AGENT_SKILL_TEST_MAX_INPUT_CHARS|Maximum test input characters|Active|Absent|System settings|—|
|AGENT_SKILL_TEST_MAX_OUTPUT_CHARS|Maximum test output characters|Active|Absent|System settings|—|
|AGENT_SKILL_TEST_TIMEOUT_SECONDS|Test timeout (s)|Active|Absent|System settings|—|
|AGENT_TENANT_CAPACITY|Tenant capacity|Active|Comment|Backend environment|—|
|AGENT_TENANT_ID|Tenant id|Active|Comment|Backend environment|—|
|AGENT_TOOL_ALLOWED_HOSTS|Tool allowed hosts|Active|Comment|Backend environment|Changed|
|AGENT_TOOL_ALLOW_PRIVATE_NETWORKS|Tool allow private networks|Active|Comment|Backend environment|—|
|AGENT_TOOL_CONCURRENCY|Concurrent HTTP tools per worker|Active|Absent|System settings|—|
|AGENT_TOOL_SECRET_CRM|Tool secret crm|Comment|Absent|Deployment or extension|—|
|AGENT_VIEWER_API_TOKEN|Viewer api token|Comment|Comment|Backend environment|Changed|
|AGENT_WORKER_CONCURRENCY|Worker concurrency|Active|Comment|Backend environment|—|

## deploy/production/.env.example

Previously 115 keys, now 67 with 13 active. Removed 59 and added 11.

|Variable|Purpose|Before|After|Source|Text comparison|
|---|---|---|---|---|---|
|AGENT_APP_NAME|App name|Active|Absent|Backend environment|—|
|AGENT_DATABASE_URL|Database url|Active|Active|Backend environment|Changed|
|AGENT_EMBEDDED_CHANNEL_WORKER|Embedded channel worker|Comment|Comment|Backend environment|Changed|
|AGENT_EXAMPLE_MOCK_BASE_URL|Example mock base url|Comment|Absent|Deployment or extension|—|
|AGENT_EXECUTION_CREDENTIAL_GRANT_TTL_SECONDS|Execution credential grant ttl seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_EVENT_CLEANUP_INTERVAL_SECONDS|Execution event cleanup interval seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_EVENT_RETENTION_DAYS|Execution events (days)|Active|Absent|System settings|—|
|AGENT_EXECUTION_OUTBOX_BATCH_SIZE|Execution outbox batch size|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_OUTBOX_POLL_SECONDS|Execution outbox poll seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PARSER_MAX_DIAGNOSTICS_PER_MINUTE|Execution parser max diagnostics per minute|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PARSER_SAMPLE_MAX_BYTES|Execution parser sample max bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_CANCEL_GRACE_SECONDS|Execution process cancel grace seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_KILL_TIMEOUT_SECONDS|Execution process kill timeout seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_OUTPUT_MAX_BYTES|Execution process output max bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_RECONCILE_INTERVAL_SECONDS|Execution process reconcile interval seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_PROCESS_WALL_TIMEOUT_SECONDS|Execution process wall timeout seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_RESOURCE_CPU_SECONDS|Execution resource cpu seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_RESOURCE_ENFORCEMENT_REQUIRED|Execution resource enforcement required|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_RESOURCE_MAX_PROCESSES|Execution resource max processes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_RESOURCE_SAMPLE_INTERVAL_SECONDS|Execution resource sample interval seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_SANDBOX_DOCKER_ALLOWLIST|Execution sandbox docker allowlist|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_SANDBOX_DOCKER_IMAGE|Execution sandbox docker image|Comment|Comment|Backend environment|Changed|
|AGENT_EXECUTION_SANDBOX_DOCKER_PROXY_ENDPOINT|Execution sandbox docker proxy endpoint|Comment|Comment|Backend environment|Changed|
|AGENT_EXECUTION_SANDBOX_PROVIDER|Execution sandbox provider|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_SANDBOX_REQUIRED|Execution sandbox required|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_UNTRUSTED_TENANTS_ENABLED|Execution untrusted tenants enabled|Active|Comment|Backend environment|—|
|AGENT_EXECUTION_WORKDIR_CLEANUP_INTERVAL_SECONDS|Execution workdir cleanup interval seconds|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_WORKDIR_FAILED_RETENTION_SECONDS|Failed workspaces (s)|Active|Absent|System settings|—|
|AGENT_EXECUTION_WORKDIR_MAX_BYTES|Execution workdir max bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_WORKDIR_MAX_FILE_BYTES|Execution workdir max file bytes|Active|Absent|Backend environment|—|
|AGENT_EXECUTION_WORKDIR_RETENTION_SECONDS|Successful workspaces (s)|Active|Absent|System settings|—|
|AGENT_EXECUTION_WORKDIR_ROOT|Execution workdir root|Active|Absent|Backend environment|—|
|AGENT_INITIAL_ADMIN_PASSWORD|Initial admin password|Comment|Active|Deployment or extension|Changed|
|AGENT_KNOWLEDGE_EXTERNAL_PARSER_FORMATS|Knowledge external parser formats|Active|Comment|Backend environment|—|
|AGENT_KNOWLEDGE_INTERNAL_PARSER_FORMATS|Knowledge internal parser formats|Active|Comment|Backend environment|—|
|AGENT_KNOWLEDGE_PARSER_MODE|Knowledge parser mode|Active|Comment|Backend environment|—|
|AGENT_KNOWLEDGE_PARSER_URL|Knowledge parser url|Comment|Comment|Backend environment|Changed|
|AGENT_KNOWLEDGE_S3_ACCESS_KEY|Knowledge s3 access key|Active|Comment|Backend environment|Changed|
|AGENT_KNOWLEDGE_S3_BUCKET|Knowledge s3 bucket|Active|Comment|Backend environment|—|
|AGENT_KNOWLEDGE_S3_ENDPOINT|Knowledge s3 endpoint|Active|Comment|Backend environment|Changed|
|AGENT_KNOWLEDGE_S3_SECRET_KEY|Knowledge s3 secret key|Active|Comment|Backend environment|Changed|
|AGENT_KNOWLEDGE_VECTOR_BACKEND|Knowledge vector backend|Absent|Comment|Backend environment|—|
|AGENT_MEMORY_ALERT_SCAN_INTERVAL_MINUTES|Memory alert scan interval minutes|Absent|Comment|Backend environment|—|
|AGENT_MEMORY_ALERT_WEBHOOK_TIMEOUT_SECONDS|Memory alert webhook timeout seconds|Absent|Comment|Backend environment|—|
|AGENT_MEMORY_ALERT_WEBHOOK_URL|Memory alert webhook url|Absent|Comment|Backend environment|—|
|AGENT_MILVUS_TOKEN|Milvus token|Active|Comment|Backend environment|Changed|
|AGENT_MILVUS_URL|Milvus url|Active|Comment|Backend environment|Changed|
|AGENT_MODEL_API_KEY|Model api key|Comment|Absent|Backend environment|—|
|AGENT_MODEL_BACKEND|Model backend|Comment|Active|Backend environment|Changed|
|AGENT_MODEL_BASE_URL|Model base url|Comment|Absent|Backend environment|—|
|AGENT_MODEL_GATEWAY_ALLOWED_HOSTS|Model gateway allowed hosts|Comment|Comment|Backend environment|Changed|
|AGENT_MODEL_NAME|Model name|Comment|Absent|Backend environment|—|
|AGENT_MODEL_USE_RESPONSES_API|Model use responses api|Comment|Absent|Backend environment|—|
|AGENT_OPERATOR_API_TOKEN|Operator api token|Active|Comment|Backend environment|Changed|
|AGENT_QUEUE_CAPACITY|Queue capacity|Absent|Comment|Backend environment|—|
|AGENT_SEED_EXECUTION_GOVERNANCE_DEMO|Seed execution governance demo|Active|Absent|Backend environment|—|
|AGENT_SEED_INDUSTRIES|Seed industries|Active|Absent|Backend environment|—|
|AGENT_SEED_MEMORY_DEMO|Seed memory demo|Comment|Absent|Deployment or extension|—|
|AGENT_SERVICE_APP_CREDENTIAL_KEY_FILE|Service app credential key file|Absent|Comment|Backend environment|—|
|AGENT_SERVICE_APP_EXAMPLES_ENABLED|Service app examples enabled|Active|Absent|Backend environment|—|
|AGENT_SKILL_S3_ACCESS_KEY|Skill s3 access key|Absent|Comment|Backend environment|—|
|AGENT_SKILL_S3_BUCKET|Skill s3 bucket|Absent|Comment|Backend environment|—|
|AGENT_SKILL_S3_ENDPOINT|Skill s3 endpoint|Absent|Comment|Backend environment|—|
|AGENT_SKILL_S3_SECRET_KEY|Skill s3 secret key|Absent|Comment|Backend environment|—|
|AGENT_TENANT_CAPACITY|Tenant capacity|Absent|Comment|Backend environment|—|
|AGENT_TOOL_ALLOWED_HOSTS|Tool allowed hosts|Active|Comment|Backend environment|Changed|
|AGENT_TOOL_ALLOW_PRIVATE_NETWORKS|Tool allow private networks|Active|Comment|Backend environment|Changed|
|AGENT_VIEWER_API_TOKEN|Viewer api token|Active|Comment|Backend environment|Changed|
|AGENT_WORKER_CONCURRENCY|Worker concurrency|Active|Comment|Backend environment|—|
|BUNDLED_MILVUS_CPUS|Bundled milvus cpus|Comment|Absent|Deployment or extension|—|
|BUNDLED_MILVUS_MEM_LIMIT|Bundled milvus mem limit|Comment|Absent|Deployment or extension|—|
|BUNDLED_MINIO_MEM_LIMIT|Bundled minio mem limit|Comment|Absent|Deployment or extension|—|
|BUNDLED_POSTGRES_MEM_LIMIT|Bundled postgres mem limit|Comment|Absent|Deployment or extension|—|
|MILVUS_IMAGE|Milvus image|Comment|Absent|Deployment or extension|—|
|MINIO_IMAGE|Minio image|Comment|Absent|Deployment or extension|—|
|MINIO_ROOT_PASSWORD|Minio root password|Comment|Comment|Deployment or extension|Changed|
|MINIO_ROOT_USER|Minio root user|Comment|Comment|Deployment or extension|Changed|
|MOCK_AUTH_TOKEN|Mock auth token|Comment|Absent|Deployment or extension|—|
|MOCK_LATENCY_MS|Mock latency ms|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_API_CPUS|Nexusdesk api cpus|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_API_MEM_LIMIT|Nexusdesk api mem limit|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_BIND|Nexusdesk bind|Active|Comment|Deployment or extension|—|
|NEXUSDESK_BUILD_NETWORK|Nexusdesk build network|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_IMAGE_REGISTRY|Nexusdesk image registry|Comment|Comment|Deployment or extension|Changed|
|NEXUSDESK_LOG_MAX_FILES|Nexusdesk log max files|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_LOG_MAX_SIZE|Nexusdesk log max size|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_MOCK_IMAGE|Nexusdesk mock image|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_MOCK_MEM_LIMIT|Nexusdesk mock mem limit|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_MOCK_PIDS_LIMIT|Nexusdesk mock pids limit|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_PORT|Nexusdesk port|Active|Comment|Deployment or extension|—|
|NEXUSDESK_RUNTIME_WORKER_CPUS|Nexusdesk runtime worker cpus|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_RUNTIME_WORKER_MEM_LIMIT|Nexusdesk runtime worker mem limit|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_RUNTIME_WORKER_PIDS_LIMIT|Nexusdesk runtime worker pids limit|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_VERSION|Nexusdesk version|Active|Comment|Deployment or extension|—|
|NEXUSDESK_WEB_MEM_LIMIT|Nexusdesk web mem limit|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_WEB_PIDS_LIMIT|Nexusdesk web pids limit|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_WORKER_CPUS|Nexusdesk worker cpus|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_WORKER_MEM_LIMIT|Nexusdesk worker mem limit|Comment|Absent|Deployment or extension|—|
|NEXUSDESK_WORKER_PIDS_LIMIT|Nexusdesk worker pids limit|Comment|Absent|Deployment or extension|—|
|NGINX_IMAGE|Nginx image|Comment|Absent|Deployment or extension|—|
|NODE_IMAGE|Node image|Comment|Absent|Deployment or extension|—|
|POSTGRES_IMAGE|Postgres image|Comment|Absent|Deployment or extension|—|
|POSTGRES_PASSWORD|Postgres password|Comment|Comment|Deployment or extension|Changed|
|PYTHON_IMAGE|Python image|Comment|Absent|Deployment or extension|—|

## deploy/quickstart/.env.example

Previously 1 keys, now 1 with 0 active. Removed 0 and added 0.

|Variable|Purpose|Before|After|Source|Text comparison|
|---|---|---|---|---|---|
|NEXUSDESK_SEED_KNOWLEDGE_RUNTIME_DEMO|Nexusdesk seed knowledge runtime demo|Active|Comment|Deployment or extension|—|

## frontend/.env.example

Previously 3 keys, now 3 with 3 active. Removed 0 and added 0.
