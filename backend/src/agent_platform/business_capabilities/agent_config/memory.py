"""Phase 5 agent memory config resolution (C-3, C-5).

Pure, database-free helpers shared by the injection (worker), extraction
dispatch/execution, retrieval (platform_tools) and blacklist-handoff
(customer_service) paths. ``resolve_memory_config`` is the single source of
truth for how an agent's memory config combines with the platform-level
switches — the platform can only be tightened by the agent, never loosened
(G4 / FR-2).
"""

from dataclasses import dataclass

from agent_platform.business_capabilities.agent_config.service import AgentConfig
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

# Canonical order for the injectable/scribable types. ``flag`` is deliberately
# absent: it is a platform-governed marker and never an agent option (C-5).
MEMORY_TYPES = ("profile", "preference", "event")


@dataclass(frozen=True)
class EffectiveMemoryConfig:
    summary: bool
    read: bool
    write: bool
    types: frozenset
    search: bool
    write_mode: str
    inject_max_items: int
    search_limit: int
    blacklist_auto_handoff: bool


def resolve_memory_config(cfg: AgentConfig, s: Settings) -> EffectiveMemoryConfig:
    """Combine the agent config with the platform ceilings (C-3).

    There is no platform-level memory kill switch any more: read, write, search
    and summary are exactly what the Agent declares, so a deployment-wide off
    cannot silently shadow a published Agent. The platform still contributes the
    numeric ceilings (``min``-capped) and the blacklist handoff, which is ORed
    because enabling it is the tightening direction.
    """
    return EffectiveMemoryConfig(
        summary=cfg.summary_enabled,
        read=cfg.memory_enabled and cfg.memory_read_enabled,
        write=cfg.memory_enabled and cfg.memory_write,
        types=frozenset(cfg.memory_types),
        search=cfg.memory_enabled and cfg.memory_read_enabled and cfg.memory_search_enabled,
        write_mode=cfg.memory_write_mode,
        inject_max_items=min(
            cfg.memory_inject_max_items or s.memory_inject_max_items,
            s.memory_inject_max_items,
        ),
        # D2: settings.memory_search_limit is both the platform default and
        # the platform ceiling; the store's memory_search_limit_max stays as
        # a second-line clamp for direct calls.
        search_limit=min(cfg.memory_search_limit or s.memory_search_limit, s.memory_search_limit),
        blacklist_auto_handoff=s.memory_blacklist_auto_handoff
        or cfg.memory_blacklist_auto_handoff,
    )


def resolve_agent_memory(config, settings: Settings) -> EffectiveMemoryConfig:
    """Resolve the effective memory config from a stored agent config snapshot.

    ``config`` is the ``config`` dict inside a run's agent snapshot. It is the
    full :class:`AgentConfig` dump on every published run, but a legacy run
    may carry no snapshot (or a partial dict in unit tests); both fall back to
    the all-default config so pre-Phase-5 behaviour is preserved. ``system_prompt``
    is the only required field and is padded with a placeholder — the memory
    gates never read it.
    """
    cfg = AgentConfig.model_validate({"system_prompt": "x", **(config or {})})
    return resolve_memory_config(cfg, settings)