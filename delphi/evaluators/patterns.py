"""Rule-configured source scanner; signals are candidates, not proof of controls."""
from __future__ import annotations

import fnmatch
import hashlib
import re

from delphi.evaluators.base import EvidenceEvaluator
from delphi.ingestion import Inventory
from delphi.models import Evidence


class PatternEvidenceEvaluator(EvidenceEvaluator):
    invariants = (
        "Evidence IDs are derived from signal ID, file path and line, so they are stable "
        "across runs.",
        "A `paths` list restricts a signal to matching files; `dir/**` matches everything "
        "below dir.",
    )

    def __init__(self, definition):
        super().__init__(definition)
        self.signals = [(s, re.compile(s["regex"])) for s in self.config["signals"]]

    def collect(self, inventory: Inventory) -> list[tuple[str, Evidence]]:
        findings: list[tuple[str, Evidence]] = []
        cap = self.config["max_matches_per_signal"]
        max_line = self.config["max_line_length"]
        excerpt_chars = self.config["excerpt_chars"]
        # Cap evidence per signal so one file cannot dominate the assessment.
        counts: dict[str, int] = {}
        for file in inventory.files:
            for line_no, line in enumerate(file.content.splitlines(), start=1):
                if len(line) > max_line:
                    continue
                for sig, pattern in self.signals:
                    signal_id = sig["id"]
                    if counts.get(signal_id, 0) >= cap:
                        continue
                    paths = sig.get("paths", [])
                    if paths and not any(fnmatch.fnmatch(file.path, p) or (p.endswith("/**") and file.path.startswith(p[:-3] + "/")) for p in paths):
                        continue
                    if not pattern.search(line):
                        continue
                    fingerprint = f"{signal_id}:{file.path}:{line_no}".encode()
                    eid = "ev-" + hashlib.sha256(fingerprint).hexdigest()[:16]
                    findings.append((sig["principle"], Evidence(
                        id=eid, kind=sig["kind"], description=f"Possible {sig['kind'].replace('_', ' ')} signal",
                        path=file.path, line_start=line_no, line_end=line_no,
                        excerpt=line.strip()[:excerpt_chars], collector=self.id,
                    )))
                    counts[signal_id] = counts.get(signal_id, 0) + 1
        return findings
