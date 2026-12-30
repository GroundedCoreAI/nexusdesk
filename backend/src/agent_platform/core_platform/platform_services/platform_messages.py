from pathlib import Path

from .i18n import Catalog

platform_text = Catalog(Path(__file__).with_name("platform_messages.json"))
