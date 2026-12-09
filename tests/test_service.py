from pathlib import Path

from delphi.service import ReviewService
from delphi.storage import ReviewStore


def test_review_lifecycle_with_fixture_checkout(monkeypatch, settings, sample_repo):
    from delphi import service as module
    from shutil import copytree

    def fixture_clone(url, branch, checkout, settings, revision=None):
        copytree(sample_repo, checkout)
        return "a" * 40

    monkeypatch.setattr(module, "clone_repository", fixture_clone)
    store = ReviewStore(settings.data_dir)
    service = ReviewService(settings, store)
    review_id = service.start("https://github.com/example/repository", "main")
    service.run(review_id, "main")
    ticket = store.get(review_id)
    assert ticket.state == "completed"
    assert ticket.report is not None
    assert ticket.report.revision == "a" * 40
    assert len(ticket.report.assessments) == 10
    assert ticket.report.review_mode == "static-only"
    assert not (settings.data_dir / "checkouts" / review_id).exists()
    assert "SECRET_THAT_MUST_NOT_LEAK" not in ticket.report.model_dump_json()


def test_interrupted_jobs_are_recovered(settings):
    store = ReviewStore(settings.data_dir)
    ticket = store.create("https://github.com/a/b")
    store.recover()
    assert store.get(ticket.review_id).state == "interrupted"
