"""Reviewed, synthetic inputs and outcomes. No connector or customer identifiers."""

import json
from copy import deepcopy
from dataclasses import dataclass
from typing import Literal

from langchain_core.messages import AIMessage, ToolMessage

from agent_platform.business_capabilities.evaluation.service import MockTools

Scenario = Literal["knowledge-v1", "lookup-v1", "ticket-v1", "handoff-v1"]


class FixtureTools(MockTools):
    """Only an exact reviewed response may reach the model or the effect log."""

    def __init__(self, schema, name, result):
        response = {"ok": True, "result": result}
        self.expected = json.dumps(response, sort_keys=True)
        super().__init__([schema], {name: deepcopy(response)})

    async def execute(self, name, args):
        response = await super().execute(name, args)
        if (
            self.violations
            or self.calls != [name]
            or json.dumps(response, sort_keys=True) != self.expected
        ):
            self.violations.append(name)
            return {"ok": False, "error": "fixture_mismatch"}
        return response


@dataclass(frozen=True)
class Fixture:
    name: str
    permission: str
    effect: str
    field: str
    reference: str
    result: dict
    answer: str

    @property
    def arguments(self):
        return {self.field: self.reference}

    def tools(self):
        schema = {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Synthetic rehearsal only. " + self.effect,
                "parameters": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [self.field],
                    "properties": {self.field: {"type": "string", "enum": [self.reference]}},
                },
            },
        }
        return FixtureTools(schema, self.name, self.result)

    async def ainvoke(self, messages):
        if isinstance(messages[-1], ToolMessage):
            return AIMessage(content=self.answer)
        return AIMessage(
            content="", tool_calls=[{"name": self.name, "args": self.arguments, "id": "demo"}]
        )


FIXTURES: dict[Scenario, Fixture] = {
    "knowledge-v1": Fixture(
        "knowledge_search",
        "knowledge.read",
        "simulated_read",
        "query",
        "DEMO-FAQ-001",
        {"reference": "DEMO-FAQ-001", "return_window_days": 7},
        "The synthetic return policy allows seven days.",
    ),
    "lookup-v1": Fixture(
        "lookup_order",
        "ticket.read",
        "simulated_read",
        "order",
        "DEMO-ORDER-001",
        {"items_cents": [1250, 1250], "total_cents": 2500},
        "The simulated order totals 2500 cents.",
    ),
    "ticket-v1": Fixture(
        "propose_ticket",
        "ticket.manage",
        "would_write",
        "order",
        "DEMO-ORDER-001",
        {"subject": "Demo order ***", "proposal_only": True},
        "A ticket was proposed. No ticket was created.",
    ),
    "handoff-v1": Fixture(
        "propose_handoff",
        "handoff.manage",
        "would_handoff",
        "queue",
        "DEMO-QUEUE",
        {"queue": "DEMO-QUEUE", "proposal_only": True},
        "A handoff was proposed. No queue was joined.",
    ),
}
