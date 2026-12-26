"""Single source of truth for the AI employee config surface.

The console used to carry its own copy of every field label, default value and
bound. Three copies drifted apart — the wizard shipped three default tools while
``AgentConfig`` shipped none, and the memory switches were re-defaulted in the
browser. This module derives the form metadata from ``AgentConfig`` itself, so a
field can only be described once.

Defaults are read from the pydantic model rather than restated here. The only
hand-written values are the parts a model cannot express: which group a field
belongs to, the i18n key of its label, whether the console renders it directly,
and the wizard's product-chosen prefill.
"""

from __future__ import annotations

import enum
from typing import Literal
from uuid import UUID

import annotated_types
from pydantic import BaseModel

from .config_models import AgentConfig

Group = Literal["behavior", "execution", "memory"]
Kind = Literal[
    "text",
    "string",
    "enum",
    "boolean",
    "integer",
    "string_list",
    "uuid_list",
    "enum_list",
    "model_profile",
    "composite",
]


class _Group:
    __slots__ = ("key", "label_key", "order")

    def __init__(self, key: Group, label_key: str, order: int) -> None:
        self.key, self.label_key, self.order = key, label_key, order


class _Field:
    """Presentation metadata for one ``AgentConfig`` field.

    ``editable`` is False when the console does not render the field as a plain
    input: ``engine``/``react``/``codex`` are driven by the execution section and
    ``model_profile_version`` always travels with ``model_profile_id``. Those
    entries stay in the catalog so the diff view can label them, but a generic
    renderer skips them.
    """

    __slots__ = (
        "choices",
        "editable",
        "group",
        "item_kind",
        "kind",
        "label_key",
        "name",
        "order",
        "platform_caps",
    )

    def __init__(
        self,
        name: str,
        group: Group,
        kind: Kind,
        label_key: str,
        order: int,
        *,
        editable: bool = True,
        choices: tuple[str, ...] = (),
        platform_caps: tuple[str, ...] = (),
        item_kind: str | None = None,
    ) -> None:
        self.name, self.group, self.kind = name, group, kind
        self.label_key, self.order, self.editable = label_key, order, editable
        self.choices, self.platform_caps = choices, platform_caps
        self.item_kind = item_kind


GROUPS: tuple[_Group, ...] = (
    _Group("behavior", "agentConfig.group.behavior", 10),
    _Group("execution", "agentConfig.group.execution", 20),
    _Group("memory", "agentConfig.group.memory", 30),
)

# Order follows the console's section order, not the model's declaration order:
# the behaviour section is what an operator edits most, the execution bindings
# are chosen through their own pickers, and memory sits last.
FIELDS: tuple[_Field, ...] = (
    _Field("system_prompt", "behavior", "text", "agentConfig.field.systemPrompt", 10),
    _Field(
        "resource_mode",
        "behavior",
        "enum",
        "employeeDetail.globalMode",
        12,
        choices=("manual", "global"),
    ),
    _Field("skill_refs", "behavior", "composite", "employeeDetail.skills", 15, editable=False),
    _Field(
        "tool_names", "behavior", "string_list", "agentConfig.field.tools", 20, item_kind="tool"
    ),
    _Field(
        "knowledge_base_ids",
        "behavior",
        "uuid_list",
        "agentConfig.field.knowledgeBases",
        30,
        item_kind="knowledge_base",
    ),
    _Field(
        "reply_language",
        "behavior",
        "enum",
        "agentConfig.field.replyLanguage",
        40,
        choices=("auto", "zh-CN", "zh-TW", "en", "hi"),
    ),
    _Field(
        "knowledge_strategies", "behavior", "composite", "wiki.agentStrategy", 35, editable=False
    ),
    _Field("engine", "execution", "composite", "agentConfig.field.engine", 50, editable=False),
    _Field("model_profile_id", "execution", "model_profile", "agentConfig.field.modelProfile", 60),
    _Field(
        "model_profile_version",
        "execution",
        "integer",
        "agentConfig.field.modelProfileVersion",
        61,
        editable=False,
    ),
    _Field("max_model_rounds", "execution", "integer", "agentConfig.field.maxModelRounds", 70),
    _Field("react", "execution", "composite", "agentConfig.field.react", 80, editable=False),
    _Field("codex", "execution", "composite", "agentConfig.field.codex", 90, editable=False),
    _Field(
        "disabled_capabilities",
        "execution",
        "string_list",
        "agentConfig.field.disabledCapabilities",
        100,
        editable=False,
    ),
    _Field(
        "summary_enabled",
        "memory",
        "boolean",
        "agentConfig.field.summaryEnabled",
        110,
    ),
    _Field(
        "memory_enabled",
        "memory",
        "boolean",
        "agentConfig.field.memoryEnabled",
        120,
    ),
    _Field(
        "memory_read_enabled",
        "memory",
        "boolean",
        "agentConfig.field.memoryRead",
        130,
    ),
    _Field(
        "memory_write",
        "memory",
        "boolean",
        "agentConfig.field.memoryWrite",
        140,
    ),
    _Field(
        "memory_types",
        "memory",
        "enum_list",
        "agentConfig.field.memoryTypes",
        150,
        choices=("profile", "preference", "event"),
    ),
    _Field(
        "memory_write_mode",
        "memory",
        "enum",
        "agentConfig.field.memoryWriteMode",
        160,
        choices=("auto", "review"),
    ),
    _Field(
        "memory_search_enabled",
        "memory",
        "boolean",
        "agentConfig.field.memorySearch",
        170,
        platform_caps=("memory_search_limit",),
    ),
    _Field(
        "memory_inject_max_items",
        "memory",
        "integer",
        "agentConfig.field.memoryInjectMaxItems",
        180,
        platform_caps=("memory_inject_max_items",),
    ),
    _Field(
        "memory_search_limit",
        "memory",
        "integer",
        "agentConfig.field.memorySearchLimit",
        190,
        platform_caps=("memory_search_limit",),
    ),
    _Field(
        "memory_blacklist_auto_handoff",
        "memory",
        "boolean",
        "agentConfig.field.memoryBlacklistAutoHandoff",
        200,
        platform_caps=("memory_blacklist_auto_handoff",),
    ),
)

# The create wizard pre-fills a working starting point rather than an empty
# Agent. Only ``system_prompt`` is left to the console: it is localized prose,
# so the text lives in the locale bundle under this key instead of here.
WIZARD_PROMPT_KEY = "agentConfig.wizard.systemPrompt"
WIZARD_DEFAULTS: dict[str, object] = {
    "tool_names": ["knowledge_search", "propose_ticket", "memory_search"],
}


def _jsonable(value: object) -> object:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    return value


def _constraints(name: str) -> dict[str, object]:
    """Project the pydantic bound onto the four numbers the console needs."""

    info = AgentConfig.model_fields[name]
    bounds: dict[str, object] = {}
    for item in info.metadata:
        if isinstance(item, annotated_types.Ge):
            bounds["minimum"] = item.ge
        elif isinstance(item, annotated_types.Le):
            bounds["maximum"] = item.le
        elif isinstance(item, annotated_types.MinLen):
            bounds["min_length"] = item.min_length
        elif isinstance(item, annotated_types.MaxLen):
            bounds["max_length"] = item.max_length
    return bounds


def config_defaults() -> dict[str, object]:
    """Every non-required field's effective default.

    Read from a parsed instance rather than ``FieldInfo.default``: the
    ``normalize_execution`` validator expands ``react`` from ``None`` into a
    populated ``ReactConfig``, so the declared default and the value an empty
    draft actually takes on are not the same thing. The form needs the latter.

    ``system_prompt`` is the only required field (asserted in the catalog
    tests), so a single probe value lets the model fill in the rest.
    """

    parsed = AgentConfig.model_validate({"system_prompt": "probe"}).model_dump(mode="json")
    return {name: _jsonable(value) for name, value in parsed.items() if name != "system_prompt"}


def config_schema() -> dict[str, object]:
    """The console's contract for rendering and validating the config form."""

    defaults = config_defaults()
    fields = []
    for field in FIELDS:
        info = AgentConfig.model_fields[field.name]
        fields.append(
            {
                "name": field.name,
                "group": field.group,
                "kind": field.kind,
                "label_key": field.label_key,
                "order": field.order,
                "editable": field.editable,
                "required": info.is_required(),
                "nullable": not info.is_required() and defaults.get(field.name) is None,
                "default": defaults.get(field.name),
                "constraints": _constraints(field.name),
                "choices": list(field.choices),
                "item_kind": field.item_kind,
                "platform_caps": list(field.platform_caps),
            }
        )
    return {
        "version": "v1",
        "groups": [
            {"key": group.key, "label_key": group.label_key, "order": group.order}
            for group in GROUPS
        ],
        "fields": fields,
        "wizard": {"prompt_key": WIZARD_PROMPT_KEY, "defaults": WIZARD_DEFAULTS},
    }
