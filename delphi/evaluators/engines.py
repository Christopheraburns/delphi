"""Maps a definition's `implementation` name to the code that runs it.

Changing an engine so older definitions behave differently is a breaking change: add a new
implementation name instead, and keep the old one so published versions stay re-runnable.
"""
from __future__ import annotations

from delphi import assessment, llm
from delphi.evaluators.agent_tools import AgentToolSurfaceEvaluator
from delphi.evaluators.base import EvidenceEvaluator
from delphi.evaluators.catalog import EvaluatorCatalog, EvaluatorDefinition
from delphi.evaluators.diim import DIIMGuardEvaluator
from delphi.evaluators.patterns import PatternEvidenceEvaluator
from delphi.evaluators.testing import ProbabilisticTestEvaluator

COLLECTORS: dict[str, type[EvidenceEvaluator]] = {
    "regex-signals": PatternEvidenceEvaluator,
    "python-ast-calls": AgentToolSurfaceEvaluator,
    "python-ast-guards": DIIMGuardEvaluator,
    "python-ast-asserts": ProbabilisticTestEvaluator,
}
INVARIANTS: dict[str, tuple[str, ...]] = {
    **{name: cls.invariants for name, cls in COLLECTORS.items()},
    "static-thresholds": assessment.INVARIANTS,
    "openai-chat-assessor": llm.INVARIANTS,
}


def build_collector(definition: EvaluatorDefinition) -> EvidenceEvaluator:
    return COLLECTORS[definition.implementation](definition)


def validate_implementations(catalog: EvaluatorCatalog) -> None:
    for evaluator_id in catalog.ids():
        for definition in catalog.versions(evaluator_id):
            if definition.implementation not in INVARIANTS:
                raise ValueError(f"{definition.label}: unknown implementation "
                                 f"{definition.implementation!r}")
            if (definition.stage == "evidence") != (definition.implementation in COLLECTORS):
                raise ValueError(f"{definition.label}: implementation does not fit its stage")
