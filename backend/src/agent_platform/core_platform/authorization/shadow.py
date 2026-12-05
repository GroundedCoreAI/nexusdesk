"""Classify a candidate decision without changing the baseline outcome."""

from typing import Literal

ShadowClassification = Literal[
    "MATCH", "EXPLAINABLE_EXTRA_DENY", "UNEXPLAINED_NEW_ALLOW", "PRINCIPAL_SCOPE_MIXUP", "BYPASS"
]


def classify_candidate(
    *,
    baseline_allowed: bool,
    candidate_allowed: bool,
    scope_matches: bool = True,
    passed_boundaries: bool = True,
) -> ShadowClassification:
    if candidate_allowed and not scope_matches:
        return "PRINCIPAL_SCOPE_MIXUP"
    if candidate_allowed and not passed_boundaries:
        return "BYPASS"
    if baseline_allowed == candidate_allowed:
        return "MATCH"
    return "EXPLAINABLE_EXTRA_DENY" if baseline_allowed else "UNEXPLAINED_NEW_ALLOW"


def candidate_allows(*, grant_allowed: bool, baseline_allowed: bool) -> bool:
    """Compose a grant result with the mandatory baseline boundaries."""
    return grant_allowed and baseline_allowed
