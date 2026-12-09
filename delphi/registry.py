"""Load immutable doctrine definitions. Evaluator definitions live in delphi.evaluators.catalog."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class Doctrine:
    identifier: str
    version: str
    digest: str
    principles: tuple[dict[str, Any], ...]


def load_doctrine(path: Path) -> Doctrine:
    raw = path.read_bytes()
    definition = yaml.safe_load(raw)
    principles = tuple(definition["principles"])
    ids = [p["id"] for p in principles]
    if len(ids) != len(set(ids)) or not principles:
        raise ValueError("Doctrine has duplicate principle identifiers or is empty")
    for principle in principles:
        if not all(principle.get(key) for key in ("id", "title", "mandate", "review_question")):
            raise ValueError("Doctrine principle missing required fields")
    return Doctrine(
        identifier=definition["id"], version=str(definition["version"]),
        digest=hashlib.sha256(raw).hexdigest(), principles=principles,
    )
