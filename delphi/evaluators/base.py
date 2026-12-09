"""Evaluator SDK contract. Each evaluator returns observations only, never arbitrary code."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from delphi.ingestion import Inventory
from delphi.models import Evidence

if TYPE_CHECKING:
    from delphi.evaluators.catalog import EvaluatorDefinition


class EvidenceEvaluator(ABC):
    """Engine for one `implementation`; all tunable behavior comes from the definition's config."""

    # Behavior fixed in code rather than configuration; shown on the Evaluators page.
    invariants: tuple[str, ...] = ()

    def __init__(self, definition: EvaluatorDefinition):
        self.definition = definition
        self.config = definition.config

    @property
    def id(self) -> str:
        return self.definition.id

    @property
    def version(self) -> str:
        return self.definition.version

    @abstractmethod
    def collect(self, inventory: Inventory) -> list[tuple[str, Evidence]]:
        """Produce (principle_id, normalized evidence) pairs."""
