"""Python AST scan for action surfaces; identifies authority review candidates."""
from __future__ import annotations

import ast
import hashlib

from delphi.evaluators.base import EvidenceEvaluator
from delphi.ingestion import Inventory
from delphi.models import Evidence


class AgentToolSurfaceEvaluator(EvidenceEvaluator):
    invariants = (
        "Only `.py` files that parse are inspected; a call matches when its callee, as written, "
        "is in `calls` (aliased imports are not resolved).",
    )

    def collect(self, inventory: Inventory) -> list[tuple[str, Evidence]]:
        calls = set(self.config["calls"])
        excerpt_chars = self.config["excerpt_chars"]
        records = []
        for source in inventory.files:
            if not source.path.endswith(".py"):
                continue
            try:
                tree = ast.parse(source.content)
            except SyntaxError:
                continue
            lines = source.content.splitlines()
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                try:
                    callee = ast.unparse(node.func)
                except Exception:
                    continue
                if callee not in calls:
                    continue
                number = getattr(node, "lineno", 1)
                digest = hashlib.sha256(f"action:{source.path}:{number}:{callee}".encode()).hexdigest()[:16]
                evidence = Evidence(
                    id=f"ev-{digest}", kind=self.config["evidence_kind"],
                    description=self.config["description"].format(callee=callee),
                    path=source.path, line_start=number, line_end=number,
                    excerpt=(lines[number - 1].strip()[:excerpt_chars] if number <= len(lines) else ""),
                    collector=self.id,
                )
                records.append((self.config["principle"], evidence))
        return records[:self.config["max_records"]]
