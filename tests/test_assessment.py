from delphi.assessment import assess_static
from delphi.evaluators.agent_tools import AgentToolSurfaceEvaluator
from delphi.evaluators.patterns import PatternEvidenceEvaluator
from delphi.evaluators.diim import DIIMGuardEvaluator
from delphi.evaluators.testing import ProbabilisticTestEvaluator
from delphi.ingestion import inventory_checkout
from delphi.evaluators.catalog import default_catalog
from delphi.registry import load_doctrine


def test_doctrine_registry_and_evidence_workflow(sample_repo, settings):
    doctrine = load_doctrine(settings.root / "doctrine/cloudera-applied-ai/1.0.0.yaml")
    catalog = default_catalog()
    inventory = inventory_checkout(sample_repo, settings)
    collected = PatternEvidenceEvaluator(catalog.latest("regex-source-signals")).collect(inventory)
    collected += AgentToolSurfaceEvaluator(
        catalog.latest("python-action-surface")).collect(inventory)
    collected += DIIMGuardEvaluator(catalog.latest("python-diim-guard-shapes")).collect(inventory)
    collected += ProbabilisticTestEvaluator(
        catalog.latest("python-evaluation-test-shapes")).collect(inventory)
    assessments, evidence = assess_static(doctrine, collected)
    assert len(assessments) == 10
    assert any(e.kind == "potentially_consequential_action" and e.path == "src/app.py" for e in evidence)
    assert any(e.kind == "output_validation" for e in evidence)
    assert any(e.kind == "validation_branch_candidate" for e in evidence)
    assert any(e.kind == "evaluation_bound_candidate" for e in evidence)
    assert all(e.line_start >= 1 and e.id.startswith("ev-") for e in evidence)
    assert not any(a.status == "supported" for a in assessments)
    assert doctrine.digest and len(doctrine.digest) == 64


def test_doctrine_revision_is_content_addressed(settings, tmp_path):
    path = settings.root / "doctrine/cloudera-applied-ai/1.0.0.yaml"
    copy = tmp_path / "doctrine.yaml"
    copy.write_bytes(path.read_bytes())
    before = load_doctrine(copy)
    copy.write_text(copy.read_text().replace("The Probabilistic Application Mandate", "Revised principle"))
    after = load_doctrine(copy)
    assert before.version == after.version  # Version does not silently change; digest captures edits.
    assert before.digest != after.digest
