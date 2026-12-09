from fastapi.testclient import TestClient

from delphi import web
from delphi.service import ReviewService
from delphi.storage import ReviewStore


def test_health_and_minimal_ui(settings, monkeypatch):
    store = ReviewStore(settings.data_dir)
    monkeypatch.setattr(web.app.state, "store", store)
    monkeypatch.setattr(web.app.state, "service", ReviewService(settings, store))
    client = TestClient(web.app)
    assert client.get("/healthz").json()["status"] == "ok"
    assert "Start a review" in client.get("/").text
    assert len(client.get("/api/doctrine").json()["principles"]) == 10
    invalid = client.post("/api/reviews", json={"repository_url": "https://127.0.0.1/private"})
    assert invalid.status_code == 422


def test_api_complete_review_without_external_network(settings, sample_repo, monkeypatch):
    from shutil import copytree
    from delphi import service as module

    def fixture_clone(url, branch, checkout, settings, revision=None):
        copytree(sample_repo, checkout)
        return "c" * 40

    monkeypatch.setattr(module, "clone_repository", fixture_clone)
    store = ReviewStore(settings.data_dir)
    monkeypatch.setattr(web.app.state, "store", store)
    monkeypatch.setattr(web.app.state, "service", ReviewService(settings, store))
    client = TestClient(web.app)
    response = client.post("/api/reviews", json={"repository_url": "https://github.com/example/repo"})
    assert response.status_code == 202
    identifier = response.json()["review_id"]
    fetched = client.get(f"/api/reviews/{identifier}")
    assert fetched.status_code == 200
    assert fetched.json()["state"] == "completed"
    assert fetched.json()["report"]["assessments"][0]["principle_id"] == "P01"
    html = client.get(f"/reviews/{identifier}").text
    assert "Principle findings" in html
    assert "src/app.py" in html
