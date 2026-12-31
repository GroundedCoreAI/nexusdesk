from agent_platform.business_capabilities.agent_config.service import AgentService
from agent_platform.business_capabilities.approval.service import ApprovalService
from agent_platform.business_capabilities.approval.tools import ApprovalToolContribution
from agent_platform.business_capabilities.channel.service import ChannelService
from agent_platform.business_capabilities.conversation.execution import RunSubmission
from agent_platform.business_capabilities.conversation.service import ConversationService
from agent_platform.business_capabilities.customer_service.confirmation import (
    CustomerConfirmationAdapter,
)
from agent_platform.business_capabilities.customer_service.routing.settings import (
    load_customer_service_routing_settings,
)
from agent_platform.business_capabilities.customer_service.service import CustomerService
from agent_platform.business_capabilities.customer_service.service_apps.runtime import (
    ApplicationRuntimeResolver,
)
from agent_platform.business_capabilities.customer_service.service_apps.service import (
    ServiceApplicationService,
)
from agent_platform.business_capabilities.customer_service.tools import (
    CustomerServiceToolContribution,
)
from agent_platform.business_capabilities.human_handoff.service import HandoffService
from agent_platform.business_capabilities.knowledge.ingestion import IngestionService
from agent_platform.business_capabilities.knowledge.retrieval import Retrieval
from agent_platform.business_capabilities.knowledge.service import KnowledgeService
from agent_platform.business_capabilities.knowledge.tools import KnowledgeToolContribution
from agent_platform.business_capabilities.knowledge.vector_store import VectorIndex
from agent_platform.business_capabilities.knowledge.workspace import Workspace
from agent_platform.business_capabilities.memory.service import MemoryService
from agent_platform.business_capabilities.memory.store import TsVectorStore
from agent_platform.business_capabilities.memory.tools import MemoryToolContribution
from agent_platform.business_capabilities.open_platform.service import OpenPlatform
from agent_platform.business_capabilities.skill_library.service import SkillLibraryService
from agent_platform.core_platform.agent_execution.registry import AdapterRegistry
from agent_platform.core_platform.platform_services.access_control.service import MemberDirectory
from agent_platform.core_platform.platform_services.events import DurableEventBus
from agent_platform.core_platform.platform_services.identity.staff import StaffDirectory
from agent_platform.core_platform.platform_services.model_gateway.gateway import ModelGateway
from agent_platform.core_platform.platform_services.monitoring.service import MonitoringService
from agent_platform.core_platform.platform_services.observability.service import (
    ObservabilityService,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    TenantScopeService,
)
from agent_platform.core_platform.policy_harness.service import ExecutionPolicy
from agent_platform.core_platform.tool_gateway.egress import ToolEgressPolicy
from agent_platform.core_platform.tool_gateway.ledger import ToolOperationLedger
from agent_platform.core_platform.tool_gateway.registry import ToolRegistry
from agent_platform.core_platform.tool_gateway.replay import DurableToolReplayCache
from agent_platform.core_platform.tool_gateway.workspace import ToolWorkspace

from .monitoring_checks import BUSINESS_REGISTRATIONS
from .tool_defaults import BUILTIN_SCHEMAS


class PlatformServices:
    def __init__(
        self,
        engine,
        repository,
        settings,
        snapshot,
        file_specs,
        model_client,
        contributions=None,
        tool_client=None,
        tool_network_policy: ToolEgressPolicy | None = None,
        adapter_registry: AdapterRegistry | None = None,
        execution_key_file=None,
    ):
        self.engine, self.repository, self.settings, self.snapshot = (
            engine,
            repository,
            settings,
            snapshot,
        )
        self.extensions = None
        self.contributions = contributions
        self.event_bus = DurableEventBus(engine)
        self.tools = ToolRegistry(engine, settings, file_specs, builtin_schemas=BUILTIN_SCHEMAS)
        self.ledger = ToolOperationLedger(engine)
        self.replay = DurableToolReplayCache(engine)
        self.tool_workspace = ToolWorkspace(
            self.tools,
            tool_client if tool_client is not None else model_client,
            network_policy=tool_network_policy,
        )
        self.tools.workspace = self.tool_workspace
        self.staff = StaffDirectory(engine)
        self.members = MemberDirectory(engine)
        self.approval = ApprovalService(engine, self.event_bus)
        self.tool_contributions = (ApprovalToolContribution(self.approval),)
        self.policy = ExecutionPolicy(self.tools, contributions)
        self.gateway = ModelGateway(
            engine, settings, model_client, execution_key_file=execution_key_file
        )
        self.agents = AgentService(
            engine,
            self.tools,
            self.gateway.catalog,
            adapter_registry=adapter_registry,
        )
        self.application_runtime = ApplicationRuntimeResolver(engine, self.agents, settings)
        self.service_apps = ServiceApplicationService(engine, self.agents)
        self.knowledge = KnowledgeService(engine)
        self.ingestion = IngestionService(engine, self.knowledge, settings, model_client)
        self.vector_index = VectorIndex(engine, self.gateway, settings, model_client)
        self.knowledge_workspace = Workspace(
            engine, settings, model_client, self.vector_index, self.gateway
        )
        self.retrieval = Retrieval(engine, self.knowledge, self.vector_index, self.gateway)
        from agent_platform.business_capabilities.skill_library.sandbox import SkillSandbox

        self.skill_sandbox = SkillSandbox(engine, settings)
        self.skill_library = SkillLibraryService(
            engine,
            settings,
            gateway=self.gateway,
            retrieval=self.retrieval,
            tools=self.tools,
            tool_workspace=self.tool_workspace,
        )
        self.memory = MemoryService(engine, settings)
        # Phase 3 retrieval store. The keyword implementation is always safe;
        # ``platform_runtime.runtime_composition.runtime_services`` replaces it with
        # the startup-probed implementation (pgvector when available).
        self.memory_store = TsVectorStore(engine, settings)
        self.conversations = ConversationService(engine, settings.history_turns, self.memory)
        self.handoffs = HandoffService(engine, repository)
        self.customer_routing_settings = load_customer_service_routing_settings()
        self.submission = RunSubmission(repository, settings, snapshot)
        self.customer = CustomerService(
            engine,
            repository,
            self.agents,
            self.handoffs,
            settings,
            snapshot,
            self.memory,
            events=self.event_bus,
            routing_settings=self.customer_routing_settings,
            application_runtime=self.application_runtime,
        )
        self.confirmation = CustomerConfirmationAdapter(self.customer)
        # B1: the application-scoped customer-session entry needs the Runtime
        # conversation service and CustomerService, both constructed above.
        self.service_apps.bind_sessions(
            conversations=self.conversations,
            customer=self.customer,
            application_runtime=self.application_runtime,
        )
        self.channels = ChannelService(
            engine,
            self.conversations,
            self.customer,
            settings,
            application_runtime=self.application_runtime,
        )
        self.tool_contributions = ()
        # Phase 7: settings feed the maintenance-overdue cadence of rule_scan
        # (2x the configured scan interval) in the memory health sections.
        self.observability = ObservabilityService(engine, settings)
        # Health checklist and notification centre. Platform checks ship with the
        # core module; capability-level backlog probes are registered here so
        # core_platform never imports business_capabilities.
        self.monitoring = MonitoringService(engine, settings)
        self.monitoring.register(BUSINESS_REGISTRATIONS)
        self.scope = TenantScopeService(engine)
        self.open_platform = OpenPlatform(self)
        self.evaluation = None

    def bind_tool_contributions(self) -> None:
        """Bind capability-owned tools after runtime probes finish."""

        contributions = (
            ("customer-service", CustomerServiceToolContribution(self.customer)),
            ("knowledge", KnowledgeToolContribution(self.retrieval, self.event_bus)),
            ("memory", MemoryToolContribution(self.memory_store, self.settings, self.event_bus)),
            ("approval", ApprovalToolContribution(self.approval)),
        )
        if self.contributions is None:
            self.tool_contributions = tuple(item for _, item in contributions)
            return
        for capability_id, contribution in contributions:
            self.contributions.register_tool(capability_id, contribution)
        self.tool_contributions = self.contributions.tool_contributions()
