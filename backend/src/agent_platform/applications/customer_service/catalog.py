"""Implemented MVP capabilities; production extensions are documented separately."""

from agent_platform.applications.customer_service.translations import messages

MODULES = [
    {
        "id": "channel",
        "name": messages.text("channel_integration"),
        "description": messages.text(
            "generic_webhooks_channel_tokens_conversation_mapping_message_deduplication_and_reply_retrieval"
        ),
        "status": "mvp",
    },
    {
        "id": "conversation",
        "name": messages.text("conversations"),
        "description": messages.text("messages_context_ownership_and_scheduling"),
        "status": "mvp",
    },
    {
        "id": "agent_config",
        "name": messages.text("agent_configuration_and_releases"),
        "description": messages.text("agent_definitions_versions_publishing_and_rollback"),
        "status": "mvp",
    },
    {
        "id": "agent_runtime",
        "name": "Agent Runtime",
        "description": messages.text(
            "asynchronous_react_loops_budgets_queuing_cancellation_and_event_replay"
        ),
        "status": "mvp",
    },
    {
        "id": "policy",
        "name": messages.text("policies_and_permissions"),
        "description": messages.text("authorization_data_scopes_action_confirmation_and_quotas"),
        "status": "mvp",
    },
    {
        "id": "model_gateway",
        "name": messages.text("model_gateway"),
        "description": messages.text(
            "five_model_categories_versioned_profiles_chat_streaming_request_controls_and_usage"
        ),
        "status": "mvp",
    },
    {
        "id": "knowledge",
        "name": messages.text("knowledge_services"),
        "description": messages.text(
            "documents_indexing_retrieval_citations_and_permission_filtering"
        ),
        "status": "mvp",
    },
    {
        "id": "tool_gateway",
        "name": messages.text("tool_gateway"),
        "description": messages.text(
            "read_only_api_registration_allowed_hosts_parameter_validation_activation_and_calls"
        ),
        "status": "mvp",
    },
    {
        "id": "customer_service",
        "name": messages.text("customer_service_workflows"),
        "description": messages.text(
            "message_routing_ticket_drafts_idempotent_confirmation_and_status_transitions"
        ),
        "status": "mvp",
    },
    {
        "id": "human_handoff",
        "name": messages.text("human_agent_collaboration"),
        "description": messages.text("handoffs_assignment_transfer_and_resuming_automated_service"),
        "status": "mvp",
    },
    {
        "id": "open_platform",
        "name": messages.text("open_platform"),
        "description": messages.text(
            "enterprise_apps_api_keys_public_apis_outbound_webhooks_sso_and_knowledge_sync"
        ),
        "status": "mvp",
    },
    {
        "id": "observability",
        "name": messages.text("observability_and_audit"),
        "description": messages.text("run_traces_latency_token_usage_and_audit_history"),
        "status": "mvp",
    },
    {
        "id": "evaluation",
        "name": messages.text("quality_evaluation_label"),
        "description": messages.text(
            "test_cases_mock_tools_assertions_and_versioned_evaluation_reports"
        ),
        "status": "mvp",
    },
]
