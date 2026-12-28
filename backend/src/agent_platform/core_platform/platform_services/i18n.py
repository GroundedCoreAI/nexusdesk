"""Stateless language selection for localized backend responses."""

import re
from typing import Literal

Locale = Literal["zh-CN", "zh-TW", "en"]


def normalize_locale(value: str | None) -> Locale | None:
    tag = (value or "").strip().lower().replace("_", "-")
    if not re.fullmatch(r"[a-z]{2}(?:-[a-z0-9]{1,8})*", tag):
        return None
    language, *parts = tag.split("-")
    if language == "en":
        return "en"
    if language != "zh":
        return None
    if "hant" in parts or ("hans" not in parts and {"tw", "hk", "mo"}.intersection(parts)):
        return "zh-TW"
    return "zh-CN"


def resolve_locale(explicit: str | None, accept_language: str | None = None) -> Locale:
    """Prefer an explicit supported locale. Equal weights retain client order."""
    selected = normalize_locale(explicit)
    if selected:
        return selected
    best = 0.0
    for item in (accept_language or "").split(","):
        tag, _, params = item.partition(";")
        candidate = normalize_locale(tag)
        weight = 1.0
        if params:
            match = re.fullmatch(
                r"q=(0(?:[.]\d{0,3})?|1(?:[.]0{0,3})?)", params.strip(), re.IGNORECASE
            )
            if not match:
                continue
            weight = float(match[1])
        if candidate and weight > best:
            selected, best = candidate, weight
    return selected or "zh-CN"
