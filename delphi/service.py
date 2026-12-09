"""Review orchestrator: collectors are independent of the versioned doctrine."""
from __future__ import annotations

import logging
import shutil

from delphi.assessment import assess_static
from delphi.config import Settings
from delphi.evaluators.catalog import EvaluatorDefinition, load_catalog, validate_against_doctrine
from delphi.evaluators.engines import build_collector, validate_implementations
from delphi.ingestion import (
    clone_repository,
    inventory_checkout,
    validate_branch,
    validate_git_url,
    validate_revision,
)
from delphi.llm import refine_with_llm, summarize
from delphi.logs import review_context
from delphi.models import EvaluatorRef, LLMCall, ReviewReport
from delphi.registry import load_doctrine
from delphi.storage import ReviewStore

LOG = logging.getLogger(__name__)


class ReviewService:
    def __init__(self, settings: Settings, store: ReviewStore):
        self.settings = settings
        self.store = store
        self.doctrine = load_doctrine(settings.root / "doctrine/cloudera-applied-ai/1.0.0.yaml")
        self.catalog = load_catalog(settings.root / "evaluators")
        validate_implementations(self.catalog)
        validate_against_doctrine(self.catalog, self.doctrine)

    def plan(self, evaluator_versions: dict[str, str] | None) -> list[EvaluatorDefinition]:
        """Resolve requested versions (latest otherwise); the LLM stage only when enabled."""
        chosen = self.catalog.resolve(evaluator_versions)
        return [d for d in chosen if d.stage != "refinement" or self.settings.llm_enabled]

    def start(self, url: str, branch: str | None,
              evaluator_versions: dict[str, str] | None = None) -> str:
        url = validate_git_url(url, self.settings)
        branch = validate_branch(branch)
        self.plan(evaluator_versions)
        # Persist a ticket first; the request handler schedules the actual work.
        ticket = self.store.create(url)
        return ticket.review_id

    def start_rerun(self, review_id: str,
                    evaluator_versions: dict[str, str] | None) -> tuple[str, dict]:
        """New review of the same repository at the same commit, with chosen evaluator versions.

        Returns the new review ID and the keyword arguments for `run`.
        """
        original = self.store.get(review_id)
        if original is None or original.report is None:
            raise ValueError("Only completed reviews can be re-run")
        identifier = self.start(original.repository_url, None, evaluator_versions)
        return identifier, {"evaluator_versions": evaluator_versions,
                            "revision": original.report.revision, "rerun_of": review_id}

    def run(self, identifier: str, branch: str | None = None,
            evaluator_versions: dict[str, str] | None = None, revision: str | None = None,
            rerun_of: str | None = None) -> None:
        with review_context(identifier):
            self._run(identifier, branch, evaluator_versions, validate_revision(revision), rerun_of)

    def _run(self, identifier: str, branch: str | None, evaluator_versions: dict[str, str] | None,
             revision: str | None, rerun_of: str | None) -> None:
        ticket = self.store.get(identifier)
        if ticket is None:
            return
        self.store.update(identifier, "running")
        target = f"commit {revision[:12]}" if revision else f"branch {branch or 'default'}"
        LOG.info("Review started: %s (%s)%s", ticket.repository_url, target,
                 f"; re-run of {rerun_of}" if rerun_of else "")
        checkout = self.settings.data_dir / "checkouts" / identifier
        try:
            plan = self.plan(evaluator_versions)
            LOG.info("Evaluators: %s", ", ".join(d.label for d in plan))
            revision = clone_repository(ticket.repository_url, branch, checkout, self.settings,
                                        revision=revision)
            inventory = inventory_checkout(checkout, self.settings)
            associated = []
            for definition in (d for d in plan if d.stage == "evidence"):
                associated.extend(build_collector(definition).collect(inventory))
            assessor = next(d for d in plan if d.stage == "assessment")
            baseline, evidence = assess_static(self.doctrine, associated, assessor)
            refiner = next((d for d in plan if d.stage == "refinement"), None)
            calls: list[LLMCall] = []
            assessments, mode = refine_with_llm(self.settings, self.doctrine, baseline, evidence,
                                                refiner, calls)
            self.store.save_llm_calls(identifier, calls)
            report = ReviewReport(
                review_id=identifier, repository_url=ticket.repository_url, revision=revision,
                doctrine_id=self.doctrine.identifier, doctrine_version=self.doctrine.version,
                doctrine_digest=self.doctrine.digest,
                evaluator_versions={d.id: d.version for d in plan},
                evaluators=[EvaluatorRef(id=d.id, version=d.version, stage=d.stage, digest=d.digest)
                            for d in plan],
                llm_model=self.settings.llm_model if refiner else None,
                llm_usage=summarize(calls), rerun_of=rerun_of,
                review_mode=mode, file_count=len(inventory.files), scanned_bytes=inventory.total_bytes,
                truncation_warning=("The scan reached scope/size limits; findings cover only the indexed files."
                                    if inventory.truncated else None),
                evidence=evidence, assessments=assessments,
                limitations=[
                    "Static source signals do not prove runtime behavior or policy compliance.",
                    "Unobserved controls may exist outside this repository or scan scope.",
                    "Tests and repository files were not executed; runtime verification requires isolated evaluation.",
                    "The evaluator identifies candidates, not a certification or a simple pass/fail score.",
                ],
            )
            self.store.update(identifier, "completed", report=report)
            LOG.info("Review completed at %s; mode: %s", revision[:12], mode)
        except Exception as exc:
            LOG.exception("Review %s failed (%s)", identifier, type(exc).__name__)
            # Do not expose internal paths, repository data, or potential credentials in UI errors.
            self.store.update(identifier, "failed", error="Review failed. Check the logs and allowed Git hosts.")
        finally:
            shutil.rmtree(checkout, ignore_errors=True)
