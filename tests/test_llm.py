import json
from dataclasses import replace

from delphi.assessment import assess_static
from delphi.llm import refine_with_llm
from delphi.registry import load_doctrine


def test_llm_disabled_makes_no_network_calls(settings):
    doctrine = load_doctrine(settings.root / "doctrine/cloudera-applied-ai/1.0.0.yaml")
    baseline, evidence = assess_static(doctrine, [])
    output, mode = refine_with_llm(settings, doctrine, baseline, evidence)
    assert mode == "static-only" and output == baseline


def test_model_endpoint_disallows_cleartext_remote(settings):
    import pytest
    from delphi.llm import _endpoint

    with pytest.raises(ValueError):
        _endpoint("http://my-external-server:8080/v1")
    assert _endpoint("https://model.example.com/v1") == "https://model.example.com/v1/chat/completions"


def _llm_run(settings, monkeypatch, handler):
    import httpx

    real_client = httpx.Client
    monkeypatch.setattr("delphi.llm.httpx.Client",
                        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))
    enabled = replace(settings, llm_enabled=True, llm_base_url="https://model.example.com/v1",
                      llm_model="test-model", llm_api_key="secret")
    doctrine = load_doctrine(settings.root / "doctrine/cloudera-applied-ai/1.0.0.yaml")
    baseline, evidence = assess_static(doctrine, [])
    return baseline, *refine_with_llm(enabled, doctrine, baseline, evidence)


def _answer(status="insufficient_evidence", reasoning=False):
    import httpx

    content = json.dumps({"status": status, "rationale": "r", "evidence_ids": [],
                          "confidence": "low", "recommendations": []})
    if reasoning:
        content = [{"type": "thinking", "thinking": [{"type": "text", "text": "{not json"}]},
                   {"type": "text", "text": content}]
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def test_llm_requests_json_mode_and_labels_full_success(settings, monkeypatch):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return _answer()

    _, output, mode = _llm_run(settings, monkeypatch, handler)
    assert mode == "llm-assisted"
    assert all(a.evaluator == "llm-principle-assessor/0.2.0 (test-model)" for a in output)
    assert all(r["response_format"] == {"type": "json_object"} for r in requests)
    assert all(r["temperature"] == 0 and r["top_p"] == 1 for r in requests)


def test_llm_reads_answer_from_reasoning_model_parts(settings, monkeypatch):
    _, output, mode = _llm_run(settings, monkeypatch, lambda request: _answer(reasoning=True))
    assert mode == "llm-assisted"
    assert all(a.evaluator == "llm-principle-assessor/0.2.0 (test-model)" for a in output)


def test_llm_total_failure_is_not_labelled_llm_assisted(settings, monkeypatch, caplog):
    import httpx

    baseline, output, mode = _llm_run(settings, monkeypatch, lambda request: httpx.Response(404))
    assert output == baseline
    assert mode.startswith("static-only")
    assert "HTTP 404" in caplog.text and "secret" not in caplog.text


def test_llm_partial_failure_reports_count(settings, monkeypatch):
    import httpx

    calls = iter(range(100))

    def handler(request):
        return _answer() if next(calls) < 7 else httpx.Response(429)

    _, _, mode = _llm_run(settings, monkeypatch, handler)
    assert mode.startswith("llm-assisted (7/10")


def test_llm_timeout_is_configurable(settings, monkeypatch):
    from delphi.config import Settings

    monkeypatch.setenv("DELPHI_LLM_TIMEOUT_SECONDS", "300")
    assert Settings.from_env().llm_timeout_seconds == 300
    monkeypatch.delenv("DELPHI_LLM_TIMEOUT_SECONDS")
    assert Settings.from_env().llm_timeout_seconds == 120

    seen = []
    import httpx

    real_client = httpx.Client

    def client(**kw):
        seen.append(kw["timeout"])
        return real_client(transport=httpx.MockTransport(lambda request: _answer()), **kw)

    monkeypatch.setattr("delphi.llm.httpx.Client", client)
    enabled = replace(settings, llm_enabled=True, llm_base_url="https://model.example.com/v1",
                      llm_model="test-model", llm_timeout_seconds=7)
    doctrine = load_doctrine(settings.root / "doctrine/cloudera-applied-ai/1.0.0.yaml")
    baseline, evidence = assess_static(doctrine, [])
    refine_with_llm(enabled, doctrine, baseline, evidence)
    assert seen and set(seen) == {7}
