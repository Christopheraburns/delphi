"""Versioned evaluator definitions: the reviewable, re-runnable configuration of each evaluator.

A definition lives at evaluators/<id>/<version>.yaml and holds everything that may change between
versions (prompts, request parameters, signals, word lists, limits). Python code is the engine
named by `implementation`; it must keep accepting every published definition that names it.
Published files are treated as immutable; each review records the SHA-256 of what it ran.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from delphi.config import ROOT
from delphi.registry import Doctrine

STAGES = ("evidence", "assessment", "refinement")
_REQUIRED = ("id", "version", "name", "stage", "implementation", "order", "summary", "config")


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


@dataclass(frozen=True)
class EvaluatorDefinition:
    id: str
    version: str
    name: str
    stage: str
    implementation: str
    order: int
    summary: str
    released: str
    changes: str
    config: dict[str, Any]
    digest: str
    source: str

    @property
    def label(self) -> str:
        return f"{self.id}/{self.version}"


class EvaluatorCatalog:
    def __init__(self, definitions: list[EvaluatorDefinition]):
        self._by_key = {(d.id, d.version): d for d in definitions}
        if len(self._by_key) != len(definitions):
            raise ValueError("Duplicate evaluator id/version")
        self._versions: dict[str, list[EvaluatorDefinition]] = {}
        for definition in definitions:
            self._versions.setdefault(definition.id, []).append(definition)
        for versions in self._versions.values():
            versions.sort(key=lambda d: version_key(d.version), reverse=True)
            if len({d.stage for d in versions}) != 1:
                raise ValueError(f"Evaluator {versions[0].id} changes stage between versions")
        refiners = [i for i, v in self._versions.items() if v[0].stage != "evidence"]
        for stage in ("assessment", "refinement"):
            if sum(self._versions[i][0].stage == stage for i in refiners) != 1:
                raise ValueError(f"Exactly one {stage} evaluator is required")

    def ids(self) -> list[str]:
        return sorted(self._versions, key=lambda i: (STAGES.index(self.latest(i).stage),
                                                     self.latest(i).order, i))

    def versions(self, evaluator_id: str) -> list[EvaluatorDefinition]:
        """Newest first."""
        return list(self._versions[evaluator_id])

    def latest(self, evaluator_id: str) -> EvaluatorDefinition:
        return self._versions[evaluator_id][0]

    def get(self, evaluator_id: str, version: str) -> EvaluatorDefinition | None:
        return self._by_key.get((evaluator_id, version))

    def resolve(self, requested: dict[str, str] | None = None) -> list[EvaluatorDefinition]:
        """One definition per evaluator, latest unless a version is requested; pipeline order."""
        requested = requested or {}
        unknown = set(requested) - set(self._versions)
        if unknown:
            raise ValueError(f"Unknown evaluator: {', '.join(sorted(unknown))}")
        chosen = []
        for evaluator_id in self.ids():
            version = requested.get(evaluator_id)
            definition = self.get(evaluator_id, version) if version else self.latest(evaluator_id)
            if definition is None:
                raise ValueError(f"Unknown version {version} of evaluator {evaluator_id}")
            chosen.append(definition)
        return chosen


def _load(path: Path) -> EvaluatorDefinition:
    raw = path.read_bytes()
    obj = yaml.safe_load(raw)
    if not isinstance(obj, dict) or any(key not in obj for key in _REQUIRED):
        raise ValueError(f"{path}: evaluator definition missing required fields")
    definition = EvaluatorDefinition(
        id=str(obj["id"]), version=str(obj["version"]), name=str(obj["name"]),
        stage=str(obj["stage"]), implementation=str(obj["implementation"]), order=int(obj["order"]),
        summary=str(obj["summary"]).strip(), released=str(obj.get("released", "")),
        changes=str(obj.get("changes", "")).strip(), config=dict(obj["config"]),
        digest=hashlib.sha256(raw).hexdigest(), source=raw.decode("utf-8"),
    )
    if (definition.id, definition.version) != (path.parent.name, path.stem):
        raise ValueError(f"{path}: id/version must match its directory and file name")
    if definition.stage not in STAGES:
        raise ValueError(f"{path}: unknown stage {definition.stage}")
    version_key(definition.version)
    return definition


def load_catalog(directory: Path) -> EvaluatorCatalog:
    return EvaluatorCatalog([_load(p) for p in sorted(directory.glob("*/*.yaml"))])


def validate_against_doctrine(catalog: EvaluatorCatalog, doctrine: Doctrine) -> None:
    """Every principle a definition references must exist in the active doctrine."""
    valid = {p["id"] for p in doctrine.principles}
    for evaluator_id in catalog.ids():
        for definition in catalog.versions(evaluator_id):
            referenced = {s["principle"] for s in definition.config.get("signals", [])}
            if "principle" in definition.config:
                referenced.add(definition.config["principle"])
            if referenced - valid:
                raise ValueError(f"{definition.label} references unknown principle(s) "
                                 f"{sorted(referenced - valid)}")
            signal_ids = [s["id"] for s in definition.config.get("signals", [])]
            if len(signal_ids) != len(set(signal_ids)):
                raise ValueError(f"{definition.label} has duplicate signal identifiers")


@lru_cache(maxsize=1)
def default_catalog() -> EvaluatorCatalog:
    """The catalog shipped with this checkout (evaluators/ at the project root)."""
    return load_catalog(ROOT / "evaluators")
