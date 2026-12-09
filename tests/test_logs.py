import logging

import pytest
from fastapi.testclient import TestClient

from delphi import logs, web
from delphi.service import ReviewService
from delphi.storage import ReviewStore


@pytest.fixture
def captured(settings):
    before = {name: list(logging.getLogger(name).handlers) for name in logs.CAPTURED_LOGGERS}
    logs.install(settings.data_dir)
    logs.install(settings.data_dir)  # idempotent
    yield settings.data_dir
    for name, handlers in before.items():
        logger = logging.getLogger(name)
        for handler in set(logger.handlers) - set(handlers):
            logger.removeHandler(handler)
            handler.close()


def test_install_is_idempotent_and_records_review_id(captured):
    assert sum(1 for h in logging.getLogger("delphi").handlers
               if getattr(h, "delphi_capture", None)) >= 1
    log = logging.getLogger("delphi.test")
    log.info("outside review")
    with logs.review_context("abc123"):
        log.warning("LLM assessment failed for P01: HTTPStatusError: HTTP 404")
    entries = logs.recent(captured)
    assert [e["message"] for e in entries][:2] == [
        "LLM assessment failed for P01: HTTPStatusError: HTTP 404", "outside review"]
    assert logs.recent(captured, review_id="abc123")[0]["level"] == "WARNING"
    assert [e["message"] for e in logs.recent(captured, min_level="WARNING")] == [
        "LLM assessment failed for P01: HTTPStatusError: HTTP 404"]


def test_failed_review_is_logged_with_traceback(captured, settings):
    store = ReviewStore(settings.data_dir)
    service = ReviewService(settings, store)
    review_id = store.create("https://github.com/example/missing").review_id

    def broken_clone(*args, **kwargs):
        raise RuntimeError("clone exploded")

    import delphi.service as module
    original = module.clone_repository
    module.clone_repository = broken_clone
    try:
        service.run(review_id)
    finally:
        module.clone_repository = original
    entries = logs.recent(captured, review_id=review_id)
    assert entries[0]["level"] == "ERROR" and "clone exploded" in entries[0]["detail"]
    assert entries[-1]["message"].startswith("Review started")


def test_log_page_and_api(captured, settings, monkeypatch):
    store = ReviewStore(settings.data_dir)
    monkeypatch.setattr(web.app.state, "store", store)
    monkeypatch.setattr(web.app.state, "service", ReviewService(settings, store))
    with logs.review_context("deadbeef-0000"):
        logging.getLogger("delphi.llm").warning(
            "LLM assessment failed for P02: HTTPStatusError: HTTP 401")
    client = TestClient(web.app)
    assert 'href="/logs"' in client.get("/").text
    page = client.get("/logs?review=deadbeef-0000&level=warning")
    assert page.status_code == 200 and "HTTP 401" in page.text
    assert "HTTP 401" not in client.get("/logs?review=other").text
    assert client.get("/api/logs?level=bogus").json()[0]["review_id"] == "deadbeef-0000"
