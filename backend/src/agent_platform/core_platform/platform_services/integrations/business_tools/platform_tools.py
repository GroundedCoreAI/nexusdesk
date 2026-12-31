import asyncio
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from agent_platform.core_platform.authorization.assistant import assistant_run, run_allowed
from agent_platform.core_platform.authorization.bindings import RunBinding, restore_binding
from agent_platform.core_platform.authorization.ledger import DecisionLedger
from agent_platform.core_platform.authorization.repository import GrantRepository
from agent_platform.core_platform.authorization.resources import (
    CONNECTOR_VERSION,
    QUERY_RESOURCES,
    resolve_query_resource,
)
from agent_platform.core_platform.authorization.shadow import candidate_allows, classify_candidate
from agent_platform.core_platform.platform_services.identity.permissions import permissions_for
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.tool_gateway.harness import ToolExecutionHarness
from agent_platform.extension_contracts import (
    OperationRecord,
    PolicyDecision,
    RuntimeBindings,
    ToolExecutionContext,
    ToolExecutionRequest,
    ToolExecutionResult,
    ToolRisk,
)

from .registry import HttpToolHandler, ToolHandlerRegistry

__all__ = ["PlatformTools"]


class PlatformTools:
    def __init__(
        self,
        http,
        bindings: RuntimeBindings,
        row,
        allowed,
        kb_ids,
        emit,
        *,
        calculation=None,
        skill_check: Callable[[RunBinding, int, str, str | None, UUID, int], Awaitable[None]]
        | None = None,
    ):
        self.skill_check = skill_check
        self.http, self.row = http, row
        self.bindings = bindings
        self.allowed, self.kb_ids, self.emit = allowed, [UUID(k) for k in kb_ids], emit
        self.extensions = bindings.extensions
        self.harness = ToolExecutionHarness()
        self.authorization_ledger = DecisionLedger(bindings.engine, "enforce")
        # Contributions arrive from the composition root; Core has no default that
        # would require importing a business capability.
        contributions = bindings.tool_contributions or ()
        contributed_handlers = []
        self._visible_tool_names = set()
        self._calculation = calculation
        if calculation:
            contributed_handlers.append(calculation)
            self._visible_tool_names.add(calculation.definition.name)
        for contribution in contributions:
            handlers = contribution.handlers(self.row, self.emit)
            contributed_handlers.extend(handlers)
            visible = getattr(contribution, "visible", None)
            if visible is None or visible(self.row):
                self._visible_tool_names.update(handler.definition.name for handler in handlers)
        self.workspace_reads = getattr(self.http, "workspace_reads", None)
        self.handlers = ToolHandlerRegistry(
            tuple(contributed_handlers)
            + tuple(HttpToolHandler(self.http, spec) for spec in self.http.specs.values())
        )
        contribution_registry = getattr(bindings, "contributions", None)
        if contribution_registry is not None and hasattr(
            contribution_registry, "validate_tool_definitions"
        ):
            for definition in self.handlers.definitions(self.allowed):
                if not contribution_registry.is_registered_capability(definition.capability):
                    continue
                contribution_registry.validate_tool_definitions(
                    definition.capability,
                    (definition,),
                )
        elif self.extensions is not None and hasattr(
            self.extensions, "validate_contribution_permissions"
        ):
            for definition in self.handlers.definitions(self.allowed):
                self.extensions.validate_contribution_permissions(
                    definition.capability,
                    definition.required_permissions,
                )

    def _risk(self, name) -> ToolRisk:
        handler = self.handlers.resolve(name)
        if handler is not None:
            return handler.definition.risk
        return "read"

    def _capability_enabled(self, name):
        handler = self.handlers.resolve(name)
        if handler is None or self.extensions is None:
            return True
        capability = handler.definition.capability
        # Only a registered capability gates execution. Plain HTTP skills report
        # "external-tool", which no business capability owns; gating it would
        # disable every application skill that is not a contributed handler.
        if self.extensions.get(capability) is None:
            return True
        return self.extensions.is_enabled(capability)

    @staticmethod
    def _execution_context(binding: RunBinding) -> ToolExecutionContext:
        return ToolExecutionContext(
            tenant_id=binding.tenant_id,
            run_id=binding.run_id,
            conversation_id=binding.conversation_id,
            actor_id=binding.principal_id,
            source="runtime",
            business_id=binding.business_id,
            workspace_id=binding.workspace_id,
        )

    @property
    def schemas(self):
        if self.row.get("authorization_binding") is None:
            return []
        return [
            definition.model_schema()
            for definition in self.handlers.definitions(self.allowed)
            if definition.risk == "read"
            and (
                (
                    definition.capability == "external-tool"
                    and self.workspace_reads is not None
                    and self.workspace_reads.includes(definition.name)
                )
                or (
                    (resource := QUERY_RESOURCES.get((definition.capability, definition.name)))
                    is not None
                    and resource.enabled
                    and (not resource.enforce_only or self.authorization_ledger.mode == "enforce")
                    and self._capability_enabled(definition.name)
                    and definition.name in self._visible_tool_names
                )
            )
        ]

    async def execute(self, name, args):
        call_id, started = uuid4(), time.monotonic()
        effect = self._risk(name)
        handler = self.handlers.resolve(name)
        adapter = "http" if isinstance(handler, HttpToolHandler) else "builtin"
        version = next(
            (
                s.get("version")
                for s in self.row.get("config", {}).get("agent", {}).get("tools", [])
                if s["spec"]["name"] == name
            ),
            None,
        )
        status, error = "failed", None
        try:
            result = await self._execute(name, args, call_id)
            contract_status = result.pop("_contract_status", None)
            # A proposal handler records a pending intent, so "ok" is true: the
            # proposal exists. A write gated *before* execution did nothing, and
            # reporting ok would let the model tell the customer it was done.
            gated_write = contract_status == "requires_confirmation" and effect != "proposal"
            if gated_write:
                status = "requires_confirmation"
                result["ok"] = False
                result["error"] = "confirmation_required"
            elif contract_status == "requires_confirmation" or (
                result.get("ok") and effect == "proposal"
            ):
                status = "requires_confirmation"
            elif contract_status == "cancelled":
                status = "cancelled"
            elif result.get("ok"):
                status = "succeeded"
            else:
                status = "failed"
            error = result.get("error")
            payload = {
                **result,
                "call_id": str(call_id),
                "execution_status": status,
                "retryable": False,
                "effect": effect,
                "tool_version": version,
            }
            return payload
        except asyncio.CancelledError:
            status, error = "cancelled", "tool_cancelled"
            raise
        finally:
            if self.bindings.ledger is not None:
                await self.bindings.ledger.record(
                    OperationRecord(
                        id=call_id,
                        tenant_id=self.row["tenant_id"],
                        run_id=self.row["id"],
                        tool_name=name if handler is not None else "tool:unmapped",
                        tool_version=version,
                        adapter_type=adapter,
                        effect=effect,
                        status=status,
                        error_code=error,
                        duration_ms=int((time.monotonic() - started) * 1000),
                    )
                )

    async def _execute(self, name, args, call_id):
        handler = self.handlers.resolve(name)
        definition = handler.definition if handler is not None else None
        resource = QUERY_RESOURCES.get((definition.capability, name)) if definition else None
        if (
            isinstance(handler, HttpToolHandler)
            and self.workspace_reads is not None
            and self.workspace_reads.includes(name)
        ):
            try:
                binding = restore_binding(self.row)
                context = self._execution_context(binding)
                decision = await self._query_policy(context, name)
                if (
                    not decision.allowed
                    or decision.confirmation.required
                    or name not in self.allowed
                ):
                    return {"ok": False, "error": "POLICY_DENY"}
                request = ToolExecutionRequest(
                    definition=definition, context=context, arguments=args
                )
                return self._legacy_result(await self.harness.execute(handler, request, decision))
            except ValidationError:
                return {"ok": False, "error": "invalid_arguments"}
            except DomainError as exc:
                return {"ok": False, "error": exc.code}
            except (SQLAlchemyError, OSError, TimeoutError):
                return {"ok": False, "error": "RESOURCE_UNAVAILABLE"}
        policy_version = "authorization-phase-0"
        binding = None
        mode = self.authorization_ledger.mode
        try:
            binding = restore_binding(self.row)
            if binding.principal_id != self.row.get("conversation_authorization_owner_id"):
                raise DomainError("RUN_SCOPE_CONFLICT", 403)
            if assistant_run(self.row):
                async with self.bindings.engine.connect() as connection:
                    if not await run_allowed(connection, binding, self.row):
                        raise DomainError("IAM_DENY", 403)
            if definition is not None and definition.risk != "read":
                raise DomainError("RESOURCE_NOT_QUERY_ONLY", 403)
            if (
                resource is None
                or not resource.enabled
                or (resource.enforce_only and mode != "enforce")
                or name not in self._visible_tool_names
                or not self._capability_enabled(name)
            ):
                raise DomainError("RESOURCE_UNAVAILABLE", 403)
            resolve_query_resource(resource.resource_id, resource.version)
            # A custom binding has no fixed baseline. Only enforcement mode can
            # verify its current scoped actions and exact resource rules below.
            if not (binding.role == "custom" and mode == "enforce") and not (
                definition.required_permissions | {resource.permission}
            ).issubset(permissions_for(binding.role)):
                raise DomainError("MISSING_PERMISSION", 403)
            context = self._execution_context(binding)
            decision = await self._query_policy(context, name, separate_profile=mode == "enforce")
            policy_version = decision.policy_version
            if not decision.allowed or decision.confirmation.required:
                raise DomainError("POLICY_DENY", 403)
        except DomainError as exc:
            reason = exc.code
        else:
            reason = "AUTHORIZED"
        comparison = None
        baseline_allowed = reason == "AUTHORIZED"
        if (
            resource is not None
            and binding is not None
            and mode != "off"
            and reason != "RUN_SCOPE_CONFLICT"
        ):
            candidate_allowed = False
            grant_reason = "GRANT_EVALUATION_UNAVAILABLE"
            try:
                grant = (
                    await GrantRepository(self.bindings.engine).evaluate(
                        binding, resource.resource_id, resource.version
                    )
                    if self.bindings.engine is not None
                    else None
                )
            except (DomainError, SQLAlchemyError, OSError, TimeoutError):
                grant = None
            if grant is not None:
                scope_matches = grant.scope == (
                    binding.principal_id,
                    binding.tenant_id,
                    binding.business_id,
                    binding.workspace_id,
                )
                ttl = getattr(self.bindings.settings, "authorization_context_ttl_seconds", None)
                context_expired = ttl is not None and (
                    binding.authorized_at is None
                    or datetime.now(UTC) >= binding.authorized_at + timedelta(seconds=ttl)
                )
                has_live_permission = (
                    definition.required_permissions | {resource.permission, binding.required_action}
                ).issubset(grant.permissions)
                if context_expired:
                    grant_reason = "AUTHORIZATION_CONTEXT_EXPIRED"
                elif not has_live_permission:
                    grant_reason = "IAM_DENY"
                elif not grant.resource_enabled:
                    grant_reason = "RESOURCE_UNAVAILABLE"
                elif not grant.allowed:
                    grant_reason = "GRANT_DENY"
                elif grant.connector is not None and not grant.connector.allowed:
                    grant_reason = "CONNECTOR_GRANT_DENY"
                elif name not in self.allowed:
                    grant_reason = "PROFILE_DENY"
                else:
                    grant_reason = "AUTHORIZED"
                    candidate_allowed = candidate_allows(
                        grant_allowed=True, baseline_allowed=baseline_allowed
                    )
                mismatch = classify_candidate(
                    baseline_allowed=baseline_allowed,
                    candidate_allowed=candidate_allowed,
                    scope_matches=scope_matches,
                    passed_boundaries=baseline_allowed,
                )
                if mismatch in {"PRINCIPAL_SCOPE_MIXUP", "BYPASS", "UNEXPLAINED_NEW_ALLOW"}:
                    candidate_allowed = False
                    grant_reason = mismatch
                comparison = {
                    "grant_evaluation": mismatch,
                    "candidate_reason": grant_reason,
                    "matched_grant_ids": [str(value) for value in grant.matched_grant_ids],
                    "authorization_revision": grant.revision,
                    "baseline_authorization_revision": binding.authorization_revision,
                }
                if grant.connector is not None:
                    comparison["connector_grant"] = {
                        "resource_id": grant.connector.resource_id,
                        "resource_version": CONNECTOR_VERSION,
                        "allowed": grant.connector.allowed,
                        "matched_grant_ids": [
                            str(value) for value in grant.connector.matched_grant_ids
                        ],
                    }
            if mode == "enforce" and baseline_allowed and not candidate_allowed:
                reason = grant_reason
        try:
            await self.authorization_ledger.record(
                principal_id=binding.principal_id
                if binding
                else self.row.get("authorization_owner_id"),
                tenant_id=self.row["tenant_id"],
                business_id=self.row.get("business_id"),
                workspace_id=self.row.get("workspace_id"),
                resource=resource.resource_id if resource else "tool:unmapped",
                correlation_id=call_id,
                reason_code=reason,
                policy_version=policy_version,
                allowed=reason == "AUTHORIZED",
                grant_comparison={
                    **(comparison or {}),
                    "resource_type": "TOOL" if resource is not None else None,
                    "resource_version": resource.version if resource is not None else None,
                },
            )
            if reason != "AUTHORIZED":
                return {"ok": False, "error": reason}
            if "query_skill_version" in self.row.get("config", {}):
                if (
                    name != self.row["config"].get("query_skill_tool")
                    or mode != "enforce"
                    or self.skill_check is None
                    or comparison is None
                ):
                    raise DomainError("SKILL_NOT_READY", 403)
                await self.skill_check(
                    binding,
                    self.row["config"]["query_skill_version"],
                    name,
                    self.row["config"].get("query_skill_release"),
                    call_id,
                    comparison["authorization_revision"],
                )
            request = ToolExecutionRequest(definition=definition, context=context, arguments=args)
            try:
                result = await self.harness.execute(handler, request, decision)
            except DomainError as exc:
                if exc.status in {403, 404}:
                    await self.authorization_ledger.record(
                        principal_id=binding.principal_id,
                        tenant_id=binding.tenant_id,
                        business_id=binding.business_id,
                        workspace_id=binding.workspace_id,
                        resource=resource.resource_id,
                        correlation_id=call_id,
                        reason_code="RESOURCE_SCOPE_DENIED",
                        policy_version=policy_version,
                    )
                raise
            return self._legacy_result(result)
        except ValidationError:
            return {"ok": False, "error": "invalid_arguments"}
        except DomainError as exc:
            return {"ok": False, "error": exc.code}

    async def _query_policy(
        self, context: ToolExecutionContext, name: str, *, separate_profile: bool = False
    ) -> PolicyDecision:
        try:
            allowed = [name] if separate_profile else self.allowed
            # Only the injected, snapshot-pinned handler lives outside the tool registry.
            if (
                self._calculation is not None
                and self.handlers.resolve(name) is self._calculation
                and name == "sandbox_calculate"
                and self._calculation.definition.capability == "skill-library"
            ):
                return await self.bindings.policy.evaluate_tool(
                    context, name, allowed, "read", registry_exempt=frozenset({name})
                )
            return await self.bindings.policy.evaluate_tool(context, name, allowed, "read")
        except Exception:  # noqa: BLE001 - fail closed for policy dependency errors
            raise DomainError("POLICY_DENY", 403) from None

    def _legacy_result(self, result: ToolExecutionResult):
        payload = {"ok": result.status != "failed"}
        # ``succeeded``/``failed`` stay derivable from ``ok``; only these two are
        # not, so only these travel alongside. ``execute`` pops the key before the
        # payload reaches the model.
        if result.status in {"requires_confirmation", "cancelled"}:
            payload["_contract_status"] = result.status
        if result.status != "failed" or result.data is not None:
            payload["data"] = result.data
        if result.message is not None:
            payload["message"] = result.message
        if result.error_code is not None:
            payload["error"] = result.error_code
        if result.confirmation_ref is not None:
            payload["confirmation_ref"] = str(result.confirmation_ref)
        payload.update(result.metadata)
        return payload
