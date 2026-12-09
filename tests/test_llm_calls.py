import json
from dataclasses import replace
from shutil import copytree

import httpx
from fastapi.testclient import TestClient

from delphi import web
from delphi.assessment import assess_static
from delphi.llm import refine_with_llm, summarize
from delphi.registry import load_doctrine
from delphi.service import ReviewService
from delphi.storage import ReviewStore

USAGE = {"prompt_tokens": 400, "completion_tokens": 120, "total_tokens": 520,
         "prompt_tokens_details": {"cached_tokens": 50},
         "completion_tokens_details": {"reasoning_tokens": 90}}


def _reply(status="insufficient_evidence", http=200, answer=None):
    content = answer if answer is not None else json.dumps(
        {"status": status, "rationale": "r", "evidence_ids": [], "confidence": "high",
         "recommendations": []})
    body = {"id": "resp-1", "model": "test-model-2026", "usage": USAGE, "choices": [{
        "finish_reason": "stop", "message": {"content": [
            {"type": "thinking", "thinking": [{"type": "text", "text": "Weighing the evidence."}]},
            {"type": "text", "text": content}]}}]}
    if http != 200:
        return httpx.Response(http, json={"message": "top_p must be 1 when using greedy sampling."})
    return httpx.Response(http, json=body)


def _patch(monkeypatch, handler):
    real_client = httpx.Client
    monkeypatch.setattr("delphi.llm.httpx.Client",
                        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))


def _enabled(settings):
    return replace(settings, llm_enabled=True, llm_base_url="https://model.example.com/v1",
                   llm_model="test-model", llm_api_key="sk-secret")


def test_each_call_records_prompts_response_tokens_and_outcome(settings, monkeypatch):
    replies = iter([_reply(), _reply(answer="not json"), _reply(http=400)] + [_reply()] * 7)
    _patch(monkeypatch, lambda request: next(replies))
    doctrine = load_doctrine(settings.root / "doctrine/cloudera-applied-ai/1.0.0.yaml")
    baseline, evidence = assess_static(doctrine, [])
    calls = []
    refine_with_llm(_enabled(settings), doctrine, baseline, evidence, calls=calls)
    assert [c.outcome for c in calls[:3]] == ["accepted", "rejected", "error"]
    first = calls[0]
    assert first.principle_id == "P01" and first.evaluator == "llm-principle-assessor/0.2.0"
    assert (first.prompt_tokens, first.completion_tokens, first.reasoning_tokens,
            first.cached_tokens, first.total_tokens) == (400, 120, 90, 50, 520)
    assert first.reasoning_text == "Weighing the evidence." and first.finish_reason == "stop"
    assert first.response_model == "test-model-2026" and first.request_params["top_p"] == 1
    assert "Never infer that a control works" in first.system_prompt
    assert json.loads(first.user_message)["principle"]["id"] == "P01"
    assert first.static_status == "insufficient_evidence"
    assert first.final_status == first.static_status
    assert calls[1].answer_text == "not json" and "JSONDecodeError" in calls[1].error
    assert calls[2].http_status == 400 and "greedy sampling" in calls[2].raw_response
    assert all("sk-secret" not in c.model_dump_json() for c in calls)

    summary = summarize(calls)
    assert (summary.calls, summary.accepted, summary.rejected, summary.errors) == (10, 8, 1, 1)
    assert summary.prompt_tokens == 400 * 9 and summary.reasoning_tokens == 90 * 9
    assert summary.changed_from_static == 0


def test_llm_pages_show_calls_and_compare_runs(settings, sample_repo, monkeypatch):
    from delphi import service as module

    def fixture_clone(url, branch, checkout, settings, revision=None):
        copytree(sample_repo, checkout)
        return revision or "c" * 40

    _patch(monkeypatch, lambda request: _reply(status="gap_identified")
           if "P03" in request.content.decode() else _reply())
    monkeypatch.setattr(module, "clone_repository", fixture_clone)
    settings = _enabled(settings)
    store = ReviewStore(settings.data_dir)
    monkeypatch.setattr(web.app.state, "store", store)
    monkeypatch.setattr(web.app.state, "service", ReviewService(settings, store))
    client = TestClient(web.app)

    first = client.post("/api/reviews", json={"repository_url": "https://github.com/example/repo"})
    first_id = first.json()["review_id"]
    report = client.get(f"/api/reviews/{first_id}").json()["report"]
    assert report["llm_usage"]["total_tokens"] == 520 * 10
    assert report["llm_usage"]["rejected"] == 1  # P03: gap_identified without citations
    assert "user_message" not in json.dumps(report)  # call bodies live outside the report
    assert len(client.get(f"/api/reviews/{first_id}/llm-calls").json()) == 10

    page = client.get(f"/reviews/{first_id}/llm").text
    assert "Weighing the evidence." in page and "Never infer that a control works" in page
    assert "Substantive judgment has no cited evidence" in page
    assert f'/reviews/{first_id}/llm"' in client.get(f"/reviews/{first_id}").text

    second = client.post(f"/api/reviews/{first_id}/rerun",
                         json={"evaluator_versions": {"llm-principle-assessor": "0.1.0"}})
    second_id = second.json()["review_id"]
    runs = client.get("/api/llm/runs").json()
    assert {r["review_id"] for r in runs} == {first_id, second_id}
    assert "Compare selected" in client.get("/llm").text
    compare = client.get(f"/llm/compare?ids={first_id}&ids={second_id}")
    assert compare.status_code == 200 and "llm-principle-assessor/0.1.0" in compare.text
    assert "different commits" not in compare.text
    assert client.get(f"/llm/compare?ids={first_id}").status_code == 422


def test_static_only_review_has_no_llm_calls(settings, sample_repo, monkeypatch):
    from delphi import service as module

    monkeypatch.setattr(module, "clone_repository",
                        lambda url, branch, checkout, settings, revision=None:
                        copytree(sample_repo, checkout) and "d" * 40)
    store = ReviewStore(settings.data_dir)
    monkeypatch.setattr(web.app.state, "store", store)
    monkeypatch.setattr(web.app.state, "service", ReviewService(settings, store))
    client = TestClient(web.app)
    review_id = client.post("/api/reviews",
                            json={"repository_url": "https://github.com/example/repo"}).json()["review_id"]
    assert client.get(f"/api/reviews/{review_id}").json()["report"]["llm_usage"] is None
    assert "No model calls recorded" in client.get(f"/reviews/{review_id}/llm").text
    assert "No LLM-assisted reviews" in client.get("/llm").text
