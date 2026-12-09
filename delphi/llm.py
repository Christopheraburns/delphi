"""Optional OpenAI-compatible evaluator. Never required for baseline reviews."""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone

import httpx

from delphi.config import Settings
from delphi.evaluators.catalog import EvaluatorDefinition, default_catalog
from delphi.models import Assessment, Evidence, LLMCall, LLMRunSummary
from delphi.registry import Doctrine

LOG = logging.getLogger(__name__)
RAW_RESPONSE_CHARS = 100_000
ALLOWED = {
    "supported", "partially_supported", "gap_identified", "intentional_exception",
    "not_applicable", "insufficient_evidence", "contradicted",
}


INVARIANTS = (
    "Model and endpoint come from the deployment (DELPHI_LLM_MODEL, DELPHI_LLM_BASE_URL); the API "
    "key is never stored in a definition or report.",
    "Answers must use an allowed status and confidence and cite only evidence IDs that were sent; "
    "substantive statuses must cite at least one. Otherwise the static finding is kept.",
    "`supported` is downgraded to `partially_supported` with low confidence: excerpts cannot "
    "establish full runtime correctness.",
    "Reasoning-model replies (a list of parts) are read from their final text parts only.",
)


def _endpoint(base_url: str) -> str:
    from urllib.parse import urlsplit

    parsed = urlsplit(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError("DELPHI_LLM_BASE_URL must be a valid HTTP(S) endpoint")
    if parsed.scheme == "http" and parsed.hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError("Non-loopback inference endpoints must use HTTPS")
    return base_url.rstrip("/") + "/chat/completions"


def _message_text(content: str | list) -> str:
    """Reasoning models return a list of parts; only the final "text" parts are the answer."""
    if isinstance(content, str):
        return content
    return "".join(part["text"] for part in content if part.get("type") == "text")


def _reasoning_text(message: dict) -> str | None:
    """Model reasoning, from Mistral-style "thinking" parts or a `reasoning_content` field."""
    texts = []
    content = message.get("content")
    if isinstance(content, list):
        for part in content:
            if part.get("type") == "thinking":
                thinking = part.get("thinking")
                texts.extend([thinking] if isinstance(thinking, str) else
                             [p.get("text", "") for p in thinking or [] if isinstance(p, dict)])
    for key in ("reasoning_content", "reasoning"):
        if isinstance(message.get(key), str):
            texts.append(message[key])
    return "\n".join(t for t in texts if t)[:RAW_RESPONSE_CHARS] or None


def _record_response(call: LLMCall, body: dict) -> None:
    """Copy response metadata and token usage onto the call (OpenAI-compatible fields)."""
    choice = body["choices"][0]
    message = choice["message"]
    call.response_model, call.response_id = body.get("model"), body.get("id")
    call.finish_reason = choice.get("finish_reason")
    call.reasoning_text = _reasoning_text(message)
    usage = body.get("usage") or {}
    call.usage = usage or None
    call.prompt_tokens = usage.get("prompt_tokens")
    call.completion_tokens = usage.get("completion_tokens")
    call.total_tokens = usage.get("total_tokens")
    call.reasoning_tokens = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
    call.cached_tokens = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
    call.answer_text = _message_text(message["content"])


def summarize(calls: list[LLMCall]) -> LLMRunSummary | None:
    if not calls:
        return None
    latencies = sorted(c.latency_ms for c in calls)

    def total(field: str) -> int:
        return sum(getattr(c, field) or 0 for c in calls)

    return LLMRunSummary(
        evaluator=calls[0].evaluator, model=calls[0].model, calls=len(calls),
        accepted=sum(c.outcome == "accepted" for c in calls),
        rejected=sum(c.outcome == "rejected" for c in calls),
        errors=sum(c.outcome == "error" for c in calls),
        prompt_tokens=total("prompt_tokens"), completion_tokens=total("completion_tokens"),
        reasoning_tokens=total("reasoning_tokens"), cached_tokens=total("cached_tokens"),
        total_tokens=total("total_tokens"), latency_ms_total=sum(latencies),
        latency_ms_median=latencies[len(latencies) // 2], latency_ms_max=latencies[-1],
        changed_from_static=sum(c.outcome == "accepted" and c.final_status != c.static_status
                                for c in calls),
    )


def build_request(definition: EvaluatorDefinition, model: str, principle: dict,
                  evidence: list[Evidence]) -> dict:
    """The chat/completions body for one principle (also rendered on the Evaluators page)."""
    config = definition.config
    shape = config["user_message"]
    payload = {
        "principle": {k: principle[k] for k in shape["principle_fields"]},
        "discovered_evidence": [
            {"id": e.id, "kind": e.kind, "path": e.path, "line": e.line_start,
             "untrusted_source_excerpt": e.excerpt[:shape["excerpt_chars"]]} for e in evidence
        ],
        "inspection_limit": shape["inspection_limit"],
    }
    # Versioned parameters first, so a definition cannot replace the model or messages.
    return {
        **config["request"],
        "model": model,
        "messages": [
            {"role": "system", "content": config["system_prompt"]},
            {"role": "user", "content": json.dumps(payload)},
        ],
    }


def refine_with_llm(
    settings: Settings, doctrine: Doctrine, current: list[Assessment], evidence: list[Evidence],
    definition: EvaluatorDefinition | None = None, calls: list[LLMCall] | None = None,
) -> tuple[list[Assessment], str]:
    """Review each principle with bounded evidence. Untrusted repo snippets are DATA only.

    Model outputs must name evidence IDs that exist; invalid outputs are discarded.
    Prompt, payload limits and request parameters come from the versioned definition.
    When `calls` is given, one LLMCall per principle is appended to it, whatever the outcome.
    """
    if not settings.llm_enabled:
        return current, "static-only"
    if not settings.llm_model or not settings.llm_base_url:
        raise ValueError("LLM enabled but model/base URL not configured")
    definition = definition or default_catalog().latest("llm-principle-assessor")
    config = definition.config
    shape = config["user_message"]
    label = f"{definition.label} ({settings.llm_model})"
    endpoint = _endpoint(settings.llm_base_url)
    by_id = {e.id: e for e in evidence}
    results = []
    for seq, (assessment, principle) in enumerate(zip(current, doctrine.principles, strict=True)):
        subset = [by_id[eid] for eid in assessment.evidence_ids if eid in by_id][:shape["max_evidence"]]
        request = build_request(definition, settings.llm_model, principle, subset)
        call = LLMCall(
            seq=seq, principle_id=principle["id"], evaluator=definition.label,
            model=settings.llm_model, started_at=datetime.now(timezone.utc).isoformat(),
            latency_ms=0, outcome="error", static_status=assessment.status,
            request_params={k: v for k, v in request.items() if k != "messages"},
            system_prompt=request["messages"][0]["content"],
            user_message=request["messages"][1]["content"], evidence_sent=len(subset),
        )
        answered = False  # True once the model's answer text has been extracted
        started = time.perf_counter()
        try:
            timeout = settings.llm_timeout_seconds
            with httpx.Client(timeout=timeout, follow_redirects=False) as client:
                response = client.post(endpoint, json=request, headers={
                    "Authorization": f"Bearer {settings.llm_api_key}" if settings.llm_api_key else "",
                    "Content-Type": "application/json",
                })
            call.latency_ms = round((time.perf_counter() - started) * 1000)
            call.http_status = response.status_code
            call.raw_response = response.text[:RAW_RESPONSE_CHARS]
            response.raise_for_status()
            body = response.json()
            _record_response(call, body)
            answered = True
            answer = json.loads(call.answer_text or "")
            status = answer["status"]
            ids = answer["evidence_ids"]
            confidence = answer["confidence"]
            call.model_status, call.confidence = status, confidence
            call.cited_evidence = len(ids) if isinstance(ids, list) else None
            if (status not in ALLOWED or confidence not in {"low", "medium", "high"}
                    or not isinstance(ids, list) or not all(i in {e.id for e in subset} for i in ids)):
                raise ValueError("Unverifiable model judgment")
            # High-confidence positive/negative claims require explicit cited evidence.
            if status in {"supported", "partially_supported", "gap_identified", "contradicted"} and not ids:
                raise ValueError("Substantive judgment has no cited evidence")
            # Static excerpts cannot establish full runtime correctness or no gaps.
            if status == "supported":
                status = "partially_supported"
                confidence = "low"
                call.downgraded = True
            results.append(Assessment(
                principle_id=principle["id"], title=principle["title"], status=status,
                rationale=str(answer["rationale"])[:config["rationale_chars"]], evidence_ids=ids[:30],
                confidence=confidence,
                recommendations=[str(x)[:300] for x in
                                 answer.get("recommendations", [])[:config["max_recommendations"]]],
                evaluator=label,
            ))
            call.outcome, call.final_status = "accepted", status
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
            if not call.latency_ms:
                call.latency_ms = round((time.perf_counter() - started) * 1000)
            # Status code only: response bodies may echo the request's source excerpts.
            detail = (f"HTTP {exc.response.status_code}" if isinstance(exc, httpx.HTTPStatusError)
                      else str(exc)[:200])
            LOG.warning("LLM assessment failed for %s: %s: %s",
                        principle["id"], type(exc).__name__, detail)
            call.outcome = "rejected" if answered else "error"
            call.error = f"{type(exc).__name__}: {detail}"
            call.final_status = assessment.status
            results.append(assessment)
        if calls is not None:
            calls.append(call)
    return results, _review_mode(sum(r.evaluator == label for r in results), len(results))


def _review_mode(assessed: int, total: int) -> str:
    """Report what the model actually contributed, not merely that it was enabled."""
    if assessed == total:
        return "llm-assisted"
    if assessed == 0:
        return "static-only (LLM enabled but every model call failed)"
    return f"llm-assisted ({assessed}/{total} principles; others fell back to static)"
