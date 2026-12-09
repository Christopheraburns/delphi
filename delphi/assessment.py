"""Conservative baseline interpretation of discovered evidence."""
from __future__ import annotations

from collections import defaultdict

from delphi.evaluators.catalog import EvaluatorDefinition, default_catalog
from delphi.models import Assessment, Evidence
from delphi.registry import Doctrine

INVARIANTS = (
    "Never reports `supported`, `gap_identified` or `contradicted`: static source matches cannot "
    "establish effectiveness or a violation.",
    "Recommendations come from the doctrine's per-principle `recommendation`, not this config.",
)


def assess_static(
    doctrine: Doctrine, associated: list[tuple[str, Evidence]],
    definition: EvaluatorDefinition | None = None,
) -> tuple[list[Assessment], list[Evidence]]:
    definition = definition or default_catalog().latest("static-indicators")
    config = definition.config
    text = config["rationale"]
    action_kind = config["action_kind"]
    by_principle: dict[str, list[Evidence]] = defaultdict(list)
    unique: dict[str, Evidence] = {}
    for principle_id, evidence in associated:
        unique[evidence.id] = evidence
        by_principle[principle_id].append(evidence)
    results = []
    for principle in doctrine.principles:
        matching = by_principle[principle["id"]]
        kinds = {e.kind for e in matching if e.kind != action_kind}
        actions = [e for e in matching if e.kind == action_kind]
        if len(kinds) >= config["partial_support_min_kinds"]:
            status = "partially_supported"
            rationale = text["partial"]
        elif matching:
            status = "insufficient_evidence"
            rationale = text["weak"]
        else:
            status = "insufficient_evidence"
            rationale = text["none"]
        if actions:
            rationale += " " + text["actions_suffix"]
        results.append(Assessment(
            principle_id=principle["id"], title=principle["title"], status=status,
            rationale=rationale,
            evidence_ids=list(dict.fromkeys(e.id for e in matching))[:config["max_evidence_ids"]],
            confidence=config["confidence"], recommendations=[principle["recommendation"]],
            evaluator=definition.label,
        ))
    return results, sorted(unique.values(), key=lambda e: (e.path, e.line_start, e.id))
