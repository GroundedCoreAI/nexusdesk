"""Named FastAPI dependencies for the reviewed action catalog."""

from typing import Annotated

from fastapi import Depends

from .access import Principal, require_permission

AgentManage = Annotated[Principal, Depends(require_permission("agent.manage"))]
AgentPublish = Annotated[Principal, Depends(require_permission("agent.publish"))]
AgentRead = Annotated[Principal, Depends(require_permission("agent.read"))]
ApplicationExperienceRead = Annotated[
    Principal, Depends(require_permission("application.experience.read"))
]
ApplicationManage = Annotated[Principal, Depends(require_permission("application.manage"))]
ApplicationPublish = Annotated[Principal, Depends(require_permission("application.publish"))]
ApplicationRead = Annotated[Principal, Depends(require_permission("application.read"))]
ApplicationRun = Annotated[Principal, Depends(require_permission("application.run"))]
ApprovalProcess = Annotated[Principal, Depends(require_permission("approval.process"))]
ApprovalSubmit = Annotated[
    Principal, Depends(require_permission("approval.submit", "approval.process"))
]
ApprovalRead = Annotated[Principal, Depends(require_permission("approval.read"))]
AuditRead = Annotated[Principal, Depends(require_permission("audit.read"))]
ChannelManage = Annotated[Principal, Depends(require_permission("channel.manage"))]
ChannelRead = Annotated[Principal, Depends(require_permission("channel.read"))]
ConfirmationDecide = Annotated[Principal, Depends(require_permission("confirmation.decide"))]
CredentialRead = Annotated[Principal, Depends(require_permission("credential.read"))]
EvaluationManage = Annotated[Principal, Depends(require_permission("evaluation.manage"))]
EvaluationRead = Annotated[Principal, Depends(require_permission("evaluation.read"))]
EvaluationRun = Annotated[Principal, Depends(require_permission("evaluation.run"))]
ExecutionAudit = Annotated[Principal, Depends(require_permission("execution.audit"))]
ExecutionManage = Annotated[Principal, Depends(require_permission("execution.manage"))]
ExtensionManage = Annotated[Principal, Depends(require_permission("extension.manage"))]
IdentityManage = Annotated[Principal, Depends(require_permission("identity.manage"))]
KnowledgeAclManage = Annotated[Principal, Depends(require_permission("knowledge.acl.manage"))]
KnowledgeBrowse = Annotated[Principal, Depends(require_permission("knowledge.browse"))]
KnowledgeManage = Annotated[Principal, Depends(require_permission("knowledge.manage"))]
KnowledgePublish = Annotated[Principal, Depends(require_permission("knowledge.publish"))]
MemberManage = Annotated[Principal, Depends(require_permission("member.manage"))]
MemberRead = Annotated[Principal, Depends(require_permission("member.read"))]
MemoryBrowse = Annotated[Principal, Depends(require_permission("memory.browse"))]
MemoryManage = Annotated[Principal, Depends(require_permission("memory.manage"))]
MetricRead = Annotated[Principal, Depends(require_permission("metric.read"))]
MetricSeal = Annotated[Principal, Depends(require_permission("metric.seal"))]
ModelInvoke = Annotated[Principal, Depends(require_permission("model.invoke"))]
ModelManage = Annotated[Principal, Depends(require_permission("model.manage"))]
ModelRead = Annotated[Principal, Depends(require_permission("model.read"))]
MonitoringManage = Annotated[Principal, Depends(require_permission("monitoring.manage"))]
MonitoringRead = Annotated[Principal, Depends(require_permission("monitoring.read"))]
ObservabilityRead = Annotated[Principal, Depends(require_permission("observability.read"))]
OpenPlatformManage = Annotated[Principal, Depends(require_permission("open-platform.manage"))]
OpenPlatformRead = Annotated[Principal, Depends(require_permission("open-platform.read"))]
PlatformRead = Annotated[Principal, Depends(require_permission("platform.read"))]
RoleRead = Annotated[Principal, Depends(require_permission("role.read"))]
RoleManage = Annotated[Principal, Depends(require_permission("role.manage"))]
RuntimeRead = Annotated[Principal, Depends(require_permission("runtime.read"))]
SettingsManage = Annotated[Principal, Depends(require_permission("settings.manage"))]
SettingsRead = Annotated[Principal, Depends(require_permission("settings.read"))]
TeamManage = Annotated[Principal, Depends(require_permission("team.manage"))]
TeamRead = Annotated[Principal, Depends(require_permission("team.read"))]
TeamTaskSubmit = Annotated[Principal, Depends(require_permission("team.task.submit"))]
TeamTaskRead = Annotated[Principal, Depends(require_permission("team.task.read"))]
ToolManage = Annotated[Principal, Depends(require_permission("tool.manage"))]
ToolRead = Annotated[Principal, Depends(require_permission("tool.read"))]

SandboxAudit = Annotated[Principal, Depends(require_permission("sandbox.audit"))]
