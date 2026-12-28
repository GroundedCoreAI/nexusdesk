from pathlib import Path

from agent_platform.core_platform.platform_services.i18n import Catalog

messages = Catalog(Path(__file__).with_name("messages.json"))
