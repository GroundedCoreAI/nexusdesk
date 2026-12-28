"""Static copy for new resources. Existing names belong to the operator."""

from pathlib import Path

from agent_platform.core_platform.platform_services.i18n import Catalog, resolve_locale
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

seeds = Catalog(Path(__file__).with_name("seed_messages.json"))


def seed_language(settings: Settings) -> str:
    return resolve_locale(settings.seed_locale)
