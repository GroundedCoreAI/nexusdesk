"""Guards for the agent config catalog.

The catalog exists so the console stops restating labels, defaults and bounds.
These tests hold it to the model it claims to describe: if a field is added,
renamed or re-bounded, the catalog has to follow in the same commit.
"""

from agent_platform.business_capabilities.agent_config.catalog import (
    WIZARD_DEFAULTS,
    config_defaults,
    config_schema,
)
from agent_platform.business_capabilities.agent_config.service import AgentConfig


def test_catalog_covers_every_model_field():
    schema = config_schema()

    assert {field["name"] for field in schema["fields"]} == set(AgentConfig.model_fields)


def test_defaults_come_from_the_model():
    """Every default is read from pydantic, never restated in the catalog."""

    instance = AgentConfig(system_prompt="x").model_dump(mode="json")

    for name, value in config_defaults().items():
        assert instance[name] == value, name


def test_required_fields_have_no_default():
    required = {name for name, info in AgentConfig.model_fields.items() if info.is_required()}
    by_name = {field["name"]: field for field in config_schema()["fields"]}

    assert required == {"system_prompt"}
    assert not required & set(config_defaults())
    assert by_name["system_prompt"]["required"] is True
    assert by_name["system_prompt"]["default"] is None


def test_bounds_are_projected():
    by_name = {field["name"]: field for field in config_schema()["fields"]}

    assert by_name["system_prompt"]["constraints"] == {"min_length": 1, "max_length": 16000}
    assert by_name["tool_names"]["constraints"] == {"max_length": 30}
    assert by_name["max_model_rounds"]["constraints"] == {"minimum": 1, "maximum": 30}


def test_every_field_belongs_to_a_declared_group():
    schema = config_schema()
    groups = {group["key"] for group in schema["groups"]}

    assert groups == {"behavior", "execution", "memory"}
    assert all(field["group"] in groups for field in schema["fields"])


def test_composite_fields_are_not_rendered_as_plain_inputs():
    """Engine blocks are owned by the execution section, not a generic renderer."""

    by_name = {field["name"]: field for field in config_schema()["fields"]}

    for name in ("engine", "react", "codex", "model_profile_version"):
        assert by_name[name]["editable"] is False, name


def test_wizard_defaults_are_valid_config_values():
    config = {"system_prompt": "x", **WIZARD_DEFAULTS}

    assert AgentConfig.model_validate(config).tool_names == WIZARD_DEFAULTS["tool_names"]
