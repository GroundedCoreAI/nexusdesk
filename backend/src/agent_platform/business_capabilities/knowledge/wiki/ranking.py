"""Deterministic lexical ranking shared by the management preview and offline evaluation."""

from ..service import tokens

STOP = {"如何", "怎么", "么办", "办理", "什么", "是否", "可以", "请问", "需要", "哪些"}


def rank(query: str, title: str, body: str, aliases: str = "") -> tuple[int, int]:
    terms = set(tokens(query)) - STOP
    if not terms:
        return 0, 0
    score = 0
    for weight, value in ((4, title), (2, aliases), (1, body)):
        score += weight * len(terms.intersection(tokens(value)))
    lower = body.casefold()
    phrase = query.strip().casefold()
    if phrase in title.casefold():
        score += 8
    if phrase in lower:
        score += 3
        return score, lower.index(phrase)
    offsets = [lower.index(term) for term in terms if term in lower]
    return score, min(offsets, default=0)
