"""Stateless language selection for localized backend responses."""

import json
import re
from pathlib import Path
from typing import Literal

from starlette.requests import Request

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


def request_locale(request: Request) -> Locale:
    return resolve_locale(
        request.query_params.get("locale"), request.headers.get("accept-language")
    )


class Catalog:
    """Only translate known display strings. Never interpret arbitrary data as templates."""

    def __init__(self, path: Path) -> None:
        self._entries: dict[str, dict[str, str]] = json.loads(path.read_text(encoding="utf-8"))
        self._legacy = {entry["zh-CN"]: key for key, entry in self._entries.items()}

    def text(self, key: str, locale: str = "zh-CN") -> str:
        entry = self._entries[key]
        return entry.get(locale, entry["zh-CN"])

    def variants(self, key: str) -> frozenset[str]:
        return frozenset(self._entries[key].values())

    def key_for(self, text: str) -> str | None:
        return self._legacy.get(text)

    def localize(self, text: str, locale: Locale) -> str:
        key = self.key_for(text)
        return self.text(key, locale) if key else text


def customer_language(language: str | None, text: str) -> str:
    """Use script hints only in auto mode. Ambiguous text retains the legacy default."""
    if not language or language == "auto":
        language = "zh-CN"
        if re.search("[一-鿿]", text):
            if re.search("[嗎謝幫請問開關訂單資訊這個還顧對話處臺灣詢]", text):
                language = "zh-TW"
        elif re.search("[ऀ-ॿ]", text):
            language = "hi"
        elif re.search("[a-zA-Z]{2,}", text):
            language = "en"
    return language if language in ("en", "zh-CN", "zh-TW", "hi") else "zh-CN"
