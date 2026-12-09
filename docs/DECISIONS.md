# Architecture Decision Records (ADRs)

These records preserve the decisions from the Delphi design conversations as of 2026-10-26. They explicitly separate **accepted architecture principles**, **implemented v0.1 choices**, and **future intentions**. Source doctrine is a draft, not ratified science.

| ID | Decision | Status |
|---|---|---|
| ADR-001 | Engineering doctrine, not a checklist/certification | Accepted |
| ADR-002 | README-first contract, optional and advisory | Accepted; parser planned |
| ADR-003 | Independent principle, evaluator, and evidence subsystems | Implemented baseline |
| ADR-004 | Versioned doctrine registry and evolving criteria | Implemented baseline; editing planned |
| ADR-005 | Pluggable evaluator SDK and hybrid evaluation styles | Basic SDK implemented; rich plugins planned |
| ADR-006 | Evidence before judgment, source citations and uncertainty | Implemented baseline |
| ADR-007 | Contextual profiles and exception treatment | Accepted; implementation planned |
| ADR-008 | Human-driven doctrine governance and regression | Accepted; implementation planned |
| ADR-009 | Local Docker + Workbench from same Git source | Implemented baseline |
| ADR-010 | Conservative, read-only, bounded ingestion and secret hygiene | Implemented baseline; hardening planned |
| ADR-011 | Single-node first; no mandatory graph/vector platform | Implemented |
| ADR-012 | Persist revisions and reproducible review provenance | Partially implemented |
| ADR-013 | Principle-specific evaluators can overlap | Implemented via mappings; specialized extensions planned |
| ADR-014 | Self-review and continuous evaluator improvement | Accepted; implementation planned |
| ADR-015 | Static-only works without model service; LLM opt-in | Implemented |
| ADR-016 | Versioned, re-runnable evaluator definitions | Implemented baseline |

## ADR-001 — Doctrine, not certification

**Context:** The *Elements of Trustworthy AI Systems* paper was distilled from long engineering experience. It is an evolving doctrine rather than a settled scientific standard. Not every project can fully implement all ten, and their interactions matter more than a compliance score.

**Decision:** Assess principle-specific engineering intent, evidence, consequences, and uncertainty. No overall ten-point pass/fail score. Retain historical versions as interpretation evolves.

**Consequence:** Reports distinguish partial support from missing evidence, contradictions, and intentional exceptions. No scoring-based gate in v0.1.

## ADR-002 — README discovery interface is optional

**Context:** The repository README is an ideal place to publish project intent, scopes, evidence references, and explanations. However, mandating a YAML contract first would bias evaluation toward documentation rather than actual engineering.

**Decision:** Review arbitrary Git repos without Delphi metadata. Later recognize `## Delphi Engineering Review` and optional versioned YAML delimited by `<!-- delphi:begin -->` and `<!-- delphi:end -->`; optional `.delphi/review.yaml` may supplement it. Developer claims are never evidence of implementation on their own.

**Consequence:** README currently scanned as ordinary documentation; structured contract parser is planned. Same evidence/assessment core regardless of metadata availability.

## ADR-003 — Decouple doctrine, discovery, and evaluator logic

**Context:** New agentic patterns and new engineering principles must not require rewriting the whole app.

**Decision:** Doctrine registry defines expectations; evaluator registry identifies inspection techniques; evidence engine normalizes observations; assessment engine weighs relevance and risk. Stable IDs separate definitions from display labels.

**Consequence:** Independent versioning and future replacement of evaluators; new doctrine packs can coexist. v0.1 maps signals to P01–P10 via configuration.

## ADR-004 — Version principle definitions and criteria

**Context:** Principle wording, rationale, applicability, subcriteria, and reference evidence may evolve.

**Decision:** Use versioned doctrine packs, with stable principle IDs, review questions, and provenance. A future Principle Editor edits drafts, tests them, and publishes immutable versions. Do not renumber existing IDs on additions.

**Consequence:** v0.1 stores YAML version + SHA-256 digest; criterion decomposition, immutable registry enforcement, UI editing, multiple packs, and draft/publish mechanics are backlog items.

## ADR-005 — Replaceable evaluator plugins

**Context:** Static syntax checks, LLM architectural reasoning, execution experiments, and expert assessments establish different kinds of evidence.

**Decision:** Standard evaluator SDK contract and separate implementations for deterministic, LLM, sandbox-execution, and human evaluators. One evaluator may support multiple principles; one principle may use several evaluators.

**Consequence:** v0.1 includes configurable pattern scanner, P02/P04/P10 structural Python AST scanners, and optional model reasoning. These are source indicators, not proven semantic evaluation of engineering boundaries. Execution and human evaluator adapters must not be mocked as completed.

## ADR-006 — Evidence first, not plausible narrative

**Context:** A file named `lineage.py` or mention of `rollback` does not prove functionality. An LLM may confidently invent a review finding.

**Decision:** Keep citations to exact repo commit/path/line, attach verifiability levels, treat missing data as uncertainty rather than failure, validate model-supplied evidence IDs, and maintain explicit limitations. Source data is untrusted input to LLMs.

**Consequence:** Static results cannot report full 'supported' status. The model adapter downgrades unsupported full-certification claims; dynamic verification is future work.

## ADR-007 — Risk/context aware applicability, not identical expectations

**Context:** A POC chatbot, production classification service, and autonomous banking agent require different review depths.

**Decision:** Introduce composable, versioned context profiles (e.g. pilot, production, action-taking, regulated) rather than forcing one weighted checklist. Capture reason/risk owner/review date for intentional exceptions; do not automatically approve exceptions.

**Consequence:** Profiles and exception workflows are still planned. v0.1 applies ten default questions and reports insufficient evidence where warranted.

## ADR-008 — Human-governed doctrine evolution

**Context:** A single project correction should inform the doctrine but must not automatically rewrite it.

**Decision:** Draft → validate on reference repos → human approval → immutable publish → supersede/archive. Track false positives and reviewer disagreements as feedback. Doctrine versions and evaluator versions evolve separately.

**Consequence:** The initial repository has a fixed pinned doctrine. Governance and evaluator golden-set regression are pending.

## ADR-009 — Docker Desktop first, Workbench deployment without fork

**Context:** Local development/test needs Docker Desktop, and final deployment needs Git pull inside a Cloudera Workbench application.

**Decision:** A single Python FastAPI project; `launch.py` respects `CDSW_APP_PORT` for Workbench, Docker `start.sh` binds the container interface, Dockerfile installs system Git, Compose binds locally, project mount stores state in Workbench. No Cloudera-specific code branches.

**Consequence:** Runtime environment and network access must be provided by host. Cloudera runtimes vary, so the documented setup should be verified in the user's deployment.

## ADR-010 — Secure-by-default pilot scope

**Context:** Git repositories and model-facing README text are untrusted; Git can run smudge filters and hooks; source code may contain secrets. User explicitly requires no hardcoded API keys.

**Decision:** HTTPS allowlist; disallow embedded Git credentials; no submodules; disable global Git config, file protocol, LFS smudge; bounded inventory; skip common secret files; don't execute source/test/build scripts; runtime-only LLM credentials; persist only needed findings; remove temporary checkout after review.

**Consequence:** More hardening needed: app-level auth/CSRF, immutable filesystem sandboxing, egress controls, Git size/preflight quotas, log redaction, secret scanners, scanned data retention policy, and tenant isolation. Do not treat v0.1 as hardened multi-tenant infrastructure.

## ADR-011 — Simple persistence before special databases

**Context:** A relational model suffices for current artifacts and audit history; neither vector nor graph storage is required solely by the application architecture.

**Decision:** Single-process SQLite with JSON report records and a persisted data directory. The evidence graph is logical (linking IDs), not a graph database.

**Consequence:** Future workload scale may demand PostgreSQL, object storage, and external workers; changes should be driven by demonstrated requirements.

## ADR-012 — Provenance for reproducibility

**Context:** A report may change because code, doctrine, evaluator, or model changes.

**Decision:** Record repository commit SHA, doctrine version + digest, evaluator versions, and review mode. Later record prompt versions, model versions, policy profile, configuration, test fixtures, and reviewer decisions.

**Consequence:** Initial reports are auditable at source citation level but are not fully replayable, particularly when an LLM is used.

## ADR-013 — Principle-specific evaluation need not imply ten isolated engines

**Context:** Agent tool permissions may inform blast-radius containment and zero-trust input controls; lineage also feeds feedback and evaluations.

**Decision:** Share observations across evaluators and principles. An AST action-surface collector informs P04; further explicit mappings to P05 and P06 can be introduced. Don't redundantly reread an entire repo ten times.

## ADR-014 — Apply Delphi principles to Delphi

**Context:** Delphi itself uses probabilistic review logic, so it is subject to the same engineering rigor being assessed.

**Decision:** Include source-grounded output checks, versioning, feedback, test coverage, review history, and planned evaluator regression. Review Delphi as a reference repo in a future automated harness.

## ADR-015 — Optional model reasoning

**Context:** The initial version must run locally without access to a model endpoint, while still supporting model-assisted architectural interpretation when approved.

**Decision:** Default static-only; send bounded source excerpts only with explicit `DELPHI_LLM_ENABLED=true`. Use an OpenAI-compatible endpoint injected by runtime configuration, without hardcoded credentials. Validate citations; gracefully fall back if inference fails.

**Consequence:** Rich semantic findings require a configured, approved endpoint and still need human adjudication for uncertain/high-stakes claims.

## ADR-016 — Versioned, re-runnable evaluator definitions

**Context:** Evaluator behavior (LLM prompts and request parameters, regex signals, AST word lists, thresholds) lived in Python constants and a single bindings file, so a report could not show what an evaluator actually did, and an older interpretation could not be run again. The LLM request had already changed once (`top_p`, JSON mode) with no record.

**Decision:** Each evaluator version is a declarative file `evaluators/<id>/<version>.yaml` naming a Python engine (`implementation`). Engines read all tunable behavior from the definition; rules that must not vary (citation validation, `supported` downgrade, never-`supported` static results) stay in code and are displayed as fixed. Reviews may pin any version per evaluator; re-runs fetch the original commit by SHA. Reports record id, version and SHA-256 of each definition used. Evaluator versions evolve independently of doctrine versions (ADR-008).

**Consequence:** `config/evaluator-bindings.yaml` became `regex-source-signals/0.1.0`; v0.1 constants became `0.1.0` definitions, and a re-run of a pre-change review reproduced identical evidence and findings. `llm-principle-assessor` has `0.1.0` (original request) and `0.2.0` (adds `top_p: 1`, JSON mode). Immutability is detected (digest mismatch warning), not yet enforced; publishing workflow, approvals and UI editing remain M2 work. Model and endpoint stay deployment settings, so an LLM re-run is only reproducible to the extent the model is.
