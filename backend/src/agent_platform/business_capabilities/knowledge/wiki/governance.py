"""Deterministic checks over ACL-filtered pages. No model calls or raw source traversal."""

import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal

# A field label includes its conditions. Do not infer that member and retail terms match.
FIELD = re.compile(
    r"^([^:=\n]{2,64})\s*[:=]\s*(\d{1,14}(?:\.\d{1,6})?)\s*(个工作日|工作日|天|日|小时|分钟|个月|年|元|%|days?|hours?|months?)\s*(?:[。.;]|\[\d+\])?\s*$",
    re.IGNORECASE,
)
LINK = re.compile(r"\[\[([^\]\n]{1,180})\]\]")


def facts(body: str) -> set[tuple[str, str, Decimal]]:
    found = set()
    fenced = False
    for raw in body.splitlines():
        line = unicodedata.normalize("NFKC", raw.strip()).casefold()
        if line.startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced or line.startswith(">"):
            continue
        match = FIELD.fullmatch(line.lstrip("-+ ").replace("**", ""))
        if match:
            key, value, unit = match.groups()
            found.add((" ".join(key.split()), unit, Decimal(value)))
    return found


def inspect_pages(rows: list[dict], now: datetime) -> dict:
    titles = defaultdict(list)
    values = defaultdict(lambda: defaultdict(set))
    issues = []
    incoming = set()
    outgoing = set()

    def issue(page: dict, kind: str, detail: str = "", related: dict | None = None) -> None:
        issues.append(
            {
                "id": page["id"],
                "title": page["title"],
                "version": page["version"],
                "kind": kind,
                "detail": detail,
                "related_id": related["id"] if related else None,
                "related_title": related["title"] if related else None,
            }
        )

    active = []
    for row in rows:
        if row.get("valid_until") and row["valid_until"] < now.date():
            issue(row, "expired", row["valid_until"].isoformat())
            continue
        active.append(row)
        titles[row["title"]].append(row)
        if now - row["created_at"] >= timedelta(days=90):
            issue(row, "aging", row["created_at"].date().isoformat())
        for key, unit, value in facts(row["body"]):
            values[key, unit][row["id"]].add(value)
    by_id = {r["id"]: r for r in active}
    for (key, unit), group in sorted(values.items()):
        if len(set().union(*group.values())) < 2:
            continue
        for pid, items in group.items():
            other = next((k for k in group if k != pid and group[k] != items), pid)
            pair = items | group[other]
            issue(
                by_id[pid],
                "conflict",
                key + " · " + " / ".join(f"{v}{unit}" for v in sorted(pair)),
                by_id[other] if other != pid else None,
            )
    for page in active:
        if len(titles[page["title"]]) > 1:
            issue(page, "duplicate")
        for label in sorted(set(LINK.findall(page["body"]))):
            candidates = titles.get(label, [])
            if len(candidates) != 1 or candidates[0]["id"] == page["id"]:
                issue(page, "link", label)
            else:
                outgoing.add(page["id"])
                incoming.add(candidates[0]["id"])
    if len(active) > 1:
        for page in active:
            if page["id"] not in incoming | outgoing:
                issue(page, "isolated")
    flagged = len({item["id"] for item in issues})
    return {
        "total": len(rows),
        "healthy": len(rows) - flagged,
        "flagged": flagged,
        "pending": sum(not r["published"] for r in rows),
        "issues": issues,
    }
