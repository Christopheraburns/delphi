"""P02-specific source signals: guard-like code structure, not proof of inference integrity."""
from __future__ import annotations

import ast
import hashlib

from delphi.evaluators.base import EvidenceEvaluator
from delphi.ingestion import Inventory
from delphi.models import Evidence


class DIIMGuardEvaluator(EvidenceEvaluator):
    invariants = (
        "An `if` qualifies when its condition or enclosing function name contains a check word "
        "and its body contains a `raise` or `return`.",
    )

    def collect(self, inventory: Inventory) -> list[tuple[str, Evidence]]:
        check_words = tuple(self.config["check_words"])
        excerpt_chars = self.config["excerpt_chars"]
        found = []
        for file in inventory.files:
            if not file.path.endswith(".py"):
                continue
            try:
                tree = ast.parse(file.content)
            except SyntaxError:
                continue
            lines = file.content.splitlines()
            # Parent lookup allows a validation function to contain a generic predicate.
            parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
            for node in ast.walk(tree):
                if not isinstance(node, ast.If):
                    continue
                predicate = ast.unparse(node.test).lower()
                parent = parents.get(node)
                function_name = ""
                while parent is not None:
                    if isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        function_name = parent.name.lower()
                        break
                    parent = parents.get(parent)
                if not any(word in predicate or word in function_name for word in check_words):
                    continue
                # Check for an actual control-flow branch, not merely a comment or function name.
                if not any(isinstance(n, (ast.Raise, ast.Return)) for child in node.body for n in ast.walk(child)):
                    continue
                line = node.lineno
                digest = hashlib.sha256(f"diim:{file.path}:{line}".encode()).hexdigest()[:16]
                found.append((self.config["principle"], Evidence(
                    id=f"ev-{digest}", kind=self.config["evidence_kind"],
                    description=self.config["description"],
                    path=file.path, line_start=line, line_end=line,
                    excerpt=lines[line - 1].strip()[:excerpt_chars], collector=self.id,
                )))
        return found[:self.config["max_records"]]
