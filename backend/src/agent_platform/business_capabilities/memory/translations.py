from pathlib import Path

from agent_platform.core_platform.platform_services.i18n import Catalog, customer_language

messages = Catalog(Path(__file__).with_name("messages.json"))


def prompt_language(language: str | None, history: list[dict], fallback: str = "") -> str:
    latest = next(
        (
            row["content"]
            for row in reversed(history)
            if row.get("role") == "user"
            and isinstance(row.get("content"), str)
            and row["content"].strip()
        ),
        fallback,
    )
    return customer_language(language, latest)
