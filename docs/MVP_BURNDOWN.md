# Delphi MVP Burndown / Continuity Plan

**Last updated:** 2026-10-26  **Current milestone:** v0.1 foundation (initial working code)

This file is the authoritative *resume point* if a session ends. An item is checked only if code/docs for that item exist in this repository. Verified tests are separately recorded below; do not assume Docker validation merely because files are present.

## M0 — Working foundation (v0.1)

- [x] M0.01 Establish repository layout and Python package (`delphi/`, `pyproject.toml`).
- [x] M0.02 Record conceptual architecture and design decisions in Markdown and Mermaid (`docs/ARCHITECTURE.md`, `docs/DECISIONS.md`).
- [x] M0.03 Transcribe 10 principle titles, mandates, review questions into versioned doctrine YAML (`doctrine/cloudera-applied-ai/1.0.0.yaml`).
- [x] M0.04 Define canonical data contracts (`delphi/models.py`).
- [x] M0.05 Implement doctrine loading, uniqueness checks, content digest (`delphi/registry.py`).
- [x] M0.06 Build HTTPS Git URL allowlist, branch checks, bounded text inventory (`delphi/ingestion.py`).
- [x] M0.07 Implement evaluator SDK, configurable source indicators, AST action scanning (`delphi/evaluators/`).
- [x] M0.08 Implement cautious static assembly of P01–P10 findings (`delphi/assessment.py`).
- [x] M0.09 Implement optional OpenAI-compatible model assessment with evidence-ID validation (`delphi/llm.py`).
- [x] M0.10 Implement persisted review state and restart recovery using SQLite (`delphi/storage.py`).
- [x] M0.11 Implement review orchestrator, commit-pinned reports, temporary checkout cleanup (`delphi/service.py`).
- [x] M0.12 Minimal HTML UI, API, health endpoint (`delphi/web.py`, templates, CSS).
- [x] M0.13 Dockerfile, Compose with localhost binding, Workbench-compatible `launch.py` and Docker `start.sh`.
- [x] M0.14 Development and deployment instructions (`README.md`, `docs/WORKBENCH.md`).
- [x] M0.15 Write initial unit and integration tests (`tests/`).
- [x] M0.16 Run tests against local fixture and fix failures. **See Validation log below.**
- [ ] M0.17 Validate `docker compose up --build` *on Docker Desktop* and record screenshots/host details (cannot validate Docker Desktop from build environment without Docker daemon).
- [ ] M0.18 Run an end-to-end review of a real remote public repository, with network access and a chosen test URL.
- [ ] M0.19 Import project into target Cloudera AI Workbench runtime, launch application, verify proxy and persistence.

## M1 — Evaluation quality (MVP feature-complete)

- [ ] M1.01 Define criterion-level review schema (Pxx.Cyy IDs), preserving principle provenance.
- [ ] M1.02 Add context discovery (project type, model services, read-only vs action-taking, deployment stage).
- [ ] M1.03 Implement composable applicability/risk profiles, including 'unknown' and 'deferred'.
- [ ] M1.04 Add focused P02 evaluator: output gates, trust-boundary data flow, actual validation tests.
- [ ] M1.05 Add focused P04 evaluator: action surfaces, tool permissions, cross-agent delegation, rollback controls.
- [ ] M1.06 Add focused P10 evaluator: eval dataset, graded rubric, regression gate, threshold measurement.
- [ ] M1.07 Add seven focused evaluators for P01, P03, P05–P09, with explicit quality limits.
- [ ] M1.08 Cross-principle reconciliation: shared evidence, gaps, contradictions, provenance.
- [ ] M1.09 Add manual reviewer notes, findings dispositions, intentional exception/risk owner/review date.
- [ ] M1.10 Add evidence-specific positive/negative test fixtures and golden reference repositories.
- [x] M1.11 Add prompts/rubric versions, model IDs and non-secret generation parameters to reports. *(Evaluator definition version + digest, model, request parameters and full prompts per call; 2026-10-27.)*
- [ ] M1.12 Compare static-only vs LLM-assisted results and quantify hallucination/false-positive rates. *Partial: per-call telemetry, `changed_from_static`, LLM runs comparison page; accuracy needs labelled reference repositories (M1.10).*
- [ ] M1.13 Provide human-review-ready summary and prioritized, scope-sensitive recommendations.

## M2 — Evolving doctrine

- [ ] M2.01 Read optional `## Delphi Engineering Review` block from README; parse schema-versioned YAML safely.
- [ ] M2.02 Support linked optional `.delphi/review.yaml`, rejecting traversal and untrusted references.
- [ ] M2.03 Compare developer claims with independently observed code evidence; flag contradictions.
- [ ] M2.04 Implement draft/published/superseded doctrine packs and immutability validation.
- [ ] M2.05 Create Principle Editor UI (definition, criterion, applicability, evidence guidance, version).
- [ ] M2.06 Add evaluator metadata discovery and capability permissions; separate executable upgrades from declarative edits. *Partial: versioned declarative definitions, engine registry, Evaluators page, pinned-version reviews and same-commit re-runs (ADR-016); capability permissions pending.*
- [ ] M2.07 Add doctrine regression harness (old/new packs on pinned reference repositories).
- [ ] M2.08 Add human approvals and accountable author/audit trail for published packs.
- [ ] M2.09 Support additional agentic-systems doctrine pack without renumbering initial ten.
- [ ] M2.10 Add reviewer feedback loop for missed signals and false positive rates; require human publication.

## M3 — Hardening and operating model

- [ ] M3.01 Put identity/authorization/CSRF controls at app or gateway boundary; define tenant access.
- [ ] M3.02 Implement controlled private Git clone (scoped credentials from secret store, secure askpass or app connector).
- [ ] M3.03 Restrict Git ingress/egress with network policy, DNS resolution controls, download quotas/timeouts.
- [ ] M3.04 Move scanning to isolated worker with resource quotas; protect API responsiveness on slow clones.
- [ ] M3.05 Enforce source excerpt redaction, secret detection, and source retention policy.
- [ ] M3.06 Build opt-in sandbox execution harness, offline dependencies, strict permissions/time limits.
- [ ] M3.07 Add bounded background queue and resume/retry behavior; consider external worker/jobs for scale.
- [ ] M3.08 Persist normalized evidence separately from report JSON for reuse, filtering, and lineage.
- [ ] M3.09 Add review diff across commit/doctrine/evaluator versions.
- [ ] M3.10 Add per-service observability, operational dashboards, and drift alerts for Delphi itself.
- [ ] M3.11 Establish dependency security updates, SBOM, image signing, vulnerability scanning, CI gates.
- [ ] M3.12 Implement database migrations and backup policy; use PostgreSQL/object store only if scale requires it.

## Validation log

> This section must be updated after running tests and Docker/Workbench smoke checks. Record observed commands, date, and result rather than projecting success.

- Python tests: **PASS — 11 tests (`python -m pytest -q`, 2026-10-26).** **PASS — 27 tests under Python 3.12 (2026-10-27)**, adding LLM failure labelling/JSON mode/`top_p`/reasoning-model replies/timeout, log capture and pages, evaluator catalog validation, pinned versions, same-commit re-run, evaluator pages (API key absent).
- API smoke checks: **PASS — FastAPI TestClient covers health, doctrine API, request validation, completed review, HTML results. Live `bash start.sh` and `python launch.py` smoke probes both returned health OK; `/api/doctrine` returned ten principles (2026-10-26).**
- Docker Desktop: **PARTIAL (2026-10-26/27)** — image built and run with `docker run` (not `docker compose`: local Compose v2.23.3 predates the `env_file` long syntax), Docker Desktop 4.26.1 on macOS. `/healthz` OK; static-only and Mistral `mistral-large-4` LLM-assisted reviews of `github.com/Christopheraburns/optiness` completed (all 10 principles model-assessed with `DELPHI_LLM_TIMEOUT_SECONDS=120`). Re-run of pre-ADR-016 static review `63235570` at commit `cbb0d15bc193` reproduced identical evidence (79) and findings. Same commit gave P01 `gap_identified` then `insufficient_evidence` across two LLM runs: model output is not deterministic at temperature 0.
- LLM telemetry (2026-10-27): two `llm-principle-assessor/0.2.0` runs with `mistral-large-4` on `optiness` commit `cbb0d15bc193` (`8540c49a`, re-run `6f2cc49b`). Run 1: 10/10 accepted, 8,133 prompt / 26,691 completion tokens (23,473 reasoning, 88%), 360 s model time, slowest call 117.7 s. Run 2: P02 timed out at 120.2 s and fell back to static; P01 status differed between runs (genuine model variance). Per-call latency approaches the 120 s default timeout on evidence-heavy principles.
- Cloudera Workbench: **NOT EXECUTED**, requires target Cloudera environment.

## How to resume after an interruption

1. Read this file and `docs/DECISIONS.md` before proposing design changes.
2. Confirm tree state: `git status --short`; never overwrite user-local changes.
3. Create local environment: `python -m pip install -e '.[dev]'`.
4. Run `pytest -q`; note failures and fix before adding features.
5. Smoke locally: `python -m uvicorn delphi.web:app --host 127.0.0.1 --port 8080`; visit `/healthz` and `/api/doctrine`.
6. On Docker Desktop: `cp .env.example .env && docker compose up --build`; verify URL `http://localhost:8080` and a public Git review.
7. Mark completed checkboxes only after verifying that milestone's acceptance behavior.
8. Implement the smallest unchecked **M0** item first; then begin M1 criterion/evaluator quality before M2 principle editor.
9. For each code change, add/update tests and architecture decisions; update the validation log with commands and observations.
10. Record all new evaluator IDs, doctrine versions, and migration changes; old review records must remain interpretable.

## Definition of MVP success

- [ ] A user supplies an arbitrary, supported public HTTPS Git repo URL, without changing its README.
- [ ] A review completes in Docker Desktop and again in a Cloudera Workbench Application.
- [ ] Each of the ten principles receives a cautious assessment with status, rationale, uncertainty, and file/line citations where available.
- [ ] Principle-specific P02/P04/P10 evaluators exceed simple keyword matching and pass reference-repo regression tests.
- [ ] The team can modify a criterion/evaluator binding and rerun an unchanged repository with a different versioned interpretation, while retaining the old result.
- [ ] UI, API, logs and persisted reports do not leak credentials or automatically execute untrusted project code.
