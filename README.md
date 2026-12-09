# Delphi

**Delphi is an extensible, evidence-based engineering reviewer for Git repositories.**
Its initial doctrine is the *Ten Principles of Applied AI Engineering* from the July 2026 internal draft of *The Elements of Trustworthy AI Systems*. The doctrine is versioned, deliberately revisable, and **not** represented as settled science, a certification standard, or a rigid checklist.

Delphi's long-term purpose is to help development teams demonstrate engineering rigor, identify uncertainty and important gaps, document risk decisions, and improve the review doctrine through experience.

## Current status — v0.1 foundation

**Runnable now:** minimal web UI, REST API, HTTPS Git ingestion on allowlisted hosts, bounded source inventory, a separately versioned principle registry and evaluator signal configuration, reusable normalized evidence, principle-specific AST and configurable regex evidence scanners, conservative per-principle findings, persistent review history, optional OpenAI-compatible LLM evaluator, Docker Desktop configuration, and a Cloudera AI Workbench startup script.

**Not yet implemented:** authenticating the application itself, repository-private Git authentication, sandboxed execution-based evaluators, full principle-specific semantic evaluators, full Doctrine Editor, revision UI and approval workflow, richer applicability profiles, change-aware reviews, and automated evaluator regression on curated reference projects. See [MVP Burndown](docs/MVP_BURNDOWN.md) for checked-off and pending steps.

### Docker Desktop quick start

```bash
# No credentials are required for the default static-only scanner.
cp .env.example .env

docker compose up --build -d
# Open http://localhost:8080
```

The default Compose mapping binds to **127.0.0.1** (not the public network interface). Review artifacts persist in a named Docker volume. The default allowlist is `github.com`; for an approved internal Git host set `DELPHI_ALLOWED_GIT_HOSTS` in `.env`. Public HTTPS Git repositories only for v0.1; do not paste access tokens into the URL.

Docker Compose v2.24+ is needed for optional `env_file` with `required: false`. Alternatively use `docker compose --env-file .env up --build -d` after creating `.env`.

To stop: `docker compose down` (preserves data). To remove development data: `docker compose down -v`.

### Cloudera AI Workbench application

1. Create a Workbench project by importing or pulling this repository into the project filesystem. Select an approved Python 3.11+ runtime with `git` available.
2. From a Workbench session terminal, install dependencies into the project runtime: `python -m pip install -r requirements.txt`.
3. Create a new **Workbench Application** and select `launch.py` as its Python application script (or use `python launch.py` when a start command is required). Docker and Workbench use the same Python code and API.
4. Set Workbench application environment variables via project settings/secrets, not in Git. Suggested: `DELPHI_DATA_DIR=/home/cdsw/.delphi-data` on a persistent writable project mount. Make sure the directory exists or can be created and is private to the project.
5. `launch.py` binds to `127.0.0.1:${CDSW_APP_PORT:-8080}` by default for the Workbench proxy; Docker uses `start.sh` binding inside the container. Use the **Workbench-managed application URL/proxy**, not a manually exposed port.
6. Launch and test `/healthz`, then conduct a review. Git network egress and package installation must be permitted by the deployment environment.

**Security:** the v0.1 web service has **no built-in user authentication**. Use Workbench's authenticated application access (or an SSO reverse proxy) and do not expose it directly on an untrusted public network. Cloudera deployment versions differ; verify the application/runtime start configuration in your environment. For public distribution, add explicit identity, authorization, and CSRF protection first.

### Optional LLM-assisted analysis

Without an LLM, Delphi conducts useful static discovery but explicitly **does not certify** that a principle is satisfied or violated. For model reasoning, set:

```dotenv
DELPHI_LLM_ENABLED=true
DELPHI_LLM_BASE_URL=https://your-approved-openai-compatible-endpoint/v1
DELPHI_LLM_MODEL=your-model-identifier
DELPHI_LLM_API_KEY=          # Inject at runtime via secrets management
DELPHI_LLM_TIMEOUT_SECONDS=120  # Per-principle call; raise for slow reasoning models
```

**Data governance:** turning this on sends *selected repository source excerpts* to that inference endpoint. Use only an approved customer-contained endpoint when analyzing proprietary projects. Never enable LLM mode merely because a token is available. No network call is made to an inference service when this feature is disabled.

LLM review uses bounded excerpts; it cannot establish absence or full runtime correctness. Its evidence identifiers are validated before findings are stored. False claims and untrusted source prompt-injection remain model limitations. We intentionally do not auto-execute repository code, dependency installation, tests, build scripts, Git hooks, or submodules.

## Evaluators

Every review runs a pipeline of evaluators: evidence collectors, one static assessor, and the optional LLM assessor. Each is defined by a versioned file, `evaluators/<id>/<version>.yaml`, holding its prompts, request parameters, signals, word lists and limits; the Python engine it names reads that configuration. The **Evaluators** page shows every version's configuration (including the LLM system prompt and an example request) and the rules fixed in code.

- **Changing an evaluator:** add a new version file; don't edit a published one. Reports record each definition's SHA-256, and a review page flags definitions edited in place since it ran.
- **Older versions:** choose versions under *Evaluator versions* when starting a review, or use *Re-run this review* on a completed review. Re-runs check out the original commit by SHA, so only the evaluators differ.
- **Engine changes:** if code must change so an existing definition would behave differently, register a new `implementation` name in `delphi/evaluators/engines.py` and keep the old one.

## LLM runs

When the LLM stage runs, every model call is recorded: request parameters, system prompt, user message, the model's reasoning (where the provider returns it), the answer, the raw HTTP response, token usage (prompt, completion, reasoning, cached), latency, finish reason, and outcome (`accepted`, `rejected` by validation, or `error`). Calls are stored in their own table, not in the report; the report keeps a summary. A review's **Model calls** page shows them, and **LLM runs** lists every LLM-assisted review with cost and speed and compares selected runs principle by principle. Use *Re-run this review* to compare evaluator versions or models on the same commit. Stored calls contain repository excerpts and model output, so treat them like the reports.

## API

- `GET /` — minimal UI
- `GET /healthz` — health probe
- `GET /api/doctrine` — active doctrine including version and content digest
- `POST /api/reviews` — start a review, JSON `{ "repository_url": "https://github.com/org/repo", "branch": "main" }`; omit `branch` to use default. Optional `"evaluator_versions": {"llm-principle-assessor": "0.1.0"}` pins versions; omitted evaluators use their latest
- `POST /api/reviews/{review_id}/rerun` — re-run a completed review at the same commit, optional `evaluator_versions`
- `GET /api/reviews/{review_id}` — current state and report with evidence
- `GET /api/reviews` — recent reviews
- `GET /api/evaluators`, `GET /api/evaluators/{id}/{version}` — evaluator versions, prompts and configuration
- `GET /api/reviews/{review_id}/llm-calls` — every model call: prompts, raw response, reasoning, token usage, latency, outcome
- `GET /api/llm/runs` — per-review LLM usage summaries for comparison
- `GET /api/logs?review={id}&level=WARNING` — application log entries
- `GET /api/docs` — interactive OpenAPI UI

Example:

```bash
curl -X POST http://localhost:8080/api/reviews \
  -H 'Content-Type: application/json' \
  -d '{"repository_url":"https://github.com/pallets/flask"}'
```

The POST returns `202` and a review ID. Fetch `/api/reviews/{review_id}` for results. Reviews run in-process as FastAPI background tasks and can overlap; there is no durable external queue or concurrency limit in this MVP. A Workbench process restart marks unfinished reviews `interrupted`; resubmit them. Avoid running multiple API worker processes against the current worker/store design.

## Development

```bash
python -m pip install -e '.[dev]'
pytest -q
python -m uvicorn delphi.web:app --host 127.0.0.1 --port 8080
```

## Design documentation

- [Architecture and Mermaid diagrams](docs/ARCHITECTURE.md)
- [Architecture decision records](docs/DECISIONS.md)
- [MVP burndown and resumption guide](docs/MVP_BURNDOWN.md)
- [Doctrine provenance and review semantics](docs/DOCTRINE_AND_FINDINGS.md)
- [Threat model and hardening backlog](docs/SECURITY.md)
- [Workbench deployment checklist](docs/WORKBENCH.md)

## Design tenet

> **Delphi standardizes how engineering rigor is demonstrated, not how solutions are engineered.**

The README is a future standard interface for engineering intent, but **zero README-specific Delphi metadata is required** for a repository to be reviewed.
