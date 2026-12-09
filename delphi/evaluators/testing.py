"""P10-specific structural signals for tests, eval assertions, and bounds."""
from __future__ import annotations

import ast
import hashlib

from delphi.evaluators.base import EvidenceEvaluator
from delphi.ingestion import Inventory
from delphi.models import Evidence


class ProbabilisticTestEvaluator(EvidenceEvaluator):
    invariants = (
        "Only `.py` files whose lowercase path contains a path term are parsed. An assert matches "
        "when its expression or the file path contains a metric term; comparisons are bounds.",
    )

    def collect(self, inventory: Inventory) -> list[tuple[str, Evidence]]:
        path_terms = tuple(self.config["path_terms"])
        metric_terms = tuple(self.config["metric_terms"])
        excerpt_chars = self.config["excerpt_chars"]
        found = []
        for file in inventory.files:
            if not file.path.endswith(".py"):
                continue
            name = file.path.lower()
            if not any(term in name for term in path_terms):
                continue
            try:
                tree = ast.parse(file.content)
            except SyntaxError:
                continue
            lines = file.content.splitlines()
            for node in ast.walk(tree):
                if not isinstance(node, ast.Assert):
                    continue
                expression = ast.unparse(node.test).lower()
                if not any(term in expression or term in name for term in metric_terms):
                    continue
                kind = (self.config["bound_kind"] if isinstance(node.test, ast.Compare)
                        else self.config["assertion_kind"])
                line = node.lineno
                digest = hashlib.sha256(f"ptest:{file.path}:{line}".encode()).hexdigest()[:16]
                found.append((self.config["principle"], Evidence(
                    id=f"ev-{digest}", kind=kind, description=self.config["description"],
                    path=file.path, line_start=line, line_end=line,
                    excerpt=lines[line - 1].strip()[:excerpt_chars], collector=self.id,
                )))
        return found[:self.config["max_records"]]
