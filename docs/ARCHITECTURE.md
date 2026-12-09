# Delphi — Conceptual & MVP Architecture

**Architecture status:** initial implementation baseline, 2026-10-26. The diagrams include both *implemented v0.1* and explicitly marked *planned* components.

## 1. System context

Delphi evaluates engineering rigor using versioned doctrine. It is not intended to enforce a prescribed SDLC or produce a pass/fail certification. The current ten principles are the first doctrine, based on an author's professional experience, and must evolve with changes in AI and agentic engineering.

```mermaid
flowchart LR
  Dev[Engineering team] --> Repo[(Git repository)]
  Dev --> UI[Delphi Web UI]
  Repo --> Ingest[Read-only repository ingestion]
  UI --> API[Delphi API / Review Orchestrator]
  API --> Ingest
  Doctrine[(Versioned doctrine packs)] --> API
  Ingest --> Evidence[(Normalized evidence)]
  Evidence --> Assess[Assessment and reconciliation]
  API --> Assess
  Assess --> Store[(Versioned review history)]
  Store --> UI
  Expert[Human engineering reviewer] -. planned feedback .-> Gov[Doctrine governance]
  Gov -. planned publish .-> Doctrine
```

## 2. Runtime decomposition

```mermaid
flowchart TB
  subgraph Frontend[Presentation / Workbench application]
    UI[Minimal HTML interface]
    REST[FastAPI REST service]
  end
  subgraph Control[Review control plane]
    Orch[ReviewService orchestration]
    Pack[Principle Registry: doctrine YAML]
    Bind[Evaluator catalog: versioned definitions]
    Rev[Review tickets and state]
  end
  subgraph Discovery[Source discovery plane]
    Git[HTTPS Git clone: allowlisted hosts]
    Inv[Bounded source inventory]
    Regex[Configured regex signal collector]
    AST[Python AST P02 / P04 / P10 structural collectors]
  end
  subgraph Judgement[Evaluation plane]
    Baseline[Conservative static assessment]
    LLM[Optional LLM evaluator - explicit opt-in]
    Result[Evidence-cited principle assessments]
  end
  UI --> REST --> Orch
  Orch --> Pack & Bind & Rev
  Orch --> Git --> Inv --> Regex & AST
  Regex & AST --> Baseline
  Pack --> Baseline
  Baseline --> LLM --> Result
  Baseline --> Result
  Result --> Rev
  Rev --> REST
  style LLM stroke-dasharray: 5 5
```

The planned Evaluator SDK includes execution-based and human-assessment adapters. v0.1 implements a Python interface, configurable regex discovery, and P02/P04/P10 AST structural collectors; detailed per-principle plugins are next. v0.1's LLM evaluator receives evidence excerpts, not the full repository.

## 3. Review execution sequence

```mermaid
sequenceDiagram
  participant U as Reviewer
  participant A as UI / API
  participant S as Review Store
  participant O as Orchestrator
  participant G as Git
  participant E as Evidence Collectors
  participant P as Principle Registry
  participant M as Optional LLM
  U->>A: Submit HTTPS Git URL (+ optional branch)
  A->>A: Validate URL/host/branch
  A->>S: Create queued review
  A-->>U: 202 + review_id
  A->>O: Run in application background task
  O->>S: running
  O->>G: Clone depth=1, no submodules
  G-->>O: Checkout + commit SHA
  O->>E: Scan bounded source inventory
  E-->>O: Evidence ID + file + lines
  O->>P: Resolve doctrine version + digest
  P-->>O: Principle definitions + chosen evaluator versions
  O->>O: Conservative static findings
  opt Explicit LLM opt-in
    O->>M: Untrusted excerpts + principle question
    M-->>O: Proposed structured judgment
    O->>O: Validate IDs and downgrade unsupported assertions
  end
  O->>S: Immutable report payload per completed run
  O->>O: Remove checkout
  U->>A: GET /api/reviews/{id}
  A->>S: Load persisted report
  S-->>U: Findings with evidence and limitations
```

## 4. Principle / evaluator / evidence separation

```mermaid
flowchart TD
  D[Doctrine pack v1.0.0] --> C[Stable principle IDs + review questions]
  B[Evaluator catalog: versioned definitions] --> R[Rule / AST / LLM evaluators]
  I[Repository inventory] --> R
  R --> E[Reusable evidence records]
  E --> A[Assessment assembly]
  C --> A
  X[Project context and risk profile - planned] -.-> A
  H[Human judgment - planned] -.-> A
  A --> O[Review with doctrine version, evaluator version, commit SHA]
  E --> P02[P02 DIIM]
  E --> P04[P04 containment]
  E --> P05[P05 zero trust]
```

Evaluator plugins may serve multiple principles. Evidence may also be reused without rescanning when assessing a previously captured snapshot, though cross-review caching is *not implemented yet*.

## 5. Doctrine evolution and compatibility (planned governance)

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Validating: add/change criterion or evaluator mapping
  Validating --> Draft: failed regression
  Validating --> AwaitingApproval: reference-repo regression succeeds
  AwaitingApproval --> Draft: rejected / revised
  AwaitingApproval --> Published: approved
  Published --> Superseded: publish new version
  Published --> Archived: retired from active selection
  Superseded --> Archived
```

v0.1's doctrine is read-only from versioned YAML. The Principle Editor, publishing workflow, pack dependencies, policy profiles, and regression suite are backlog items. The doctrine SHA-256 digest is recorded in each review, so modifying a file without changing its version is detectable. Future releases must reject modification of previously published pack contents rather than merely recording a mismatch.

## 6. Deployment topology

```mermaid
flowchart LR
  subgraph Laptop[Docker Desktop]
    Browser1[Browser] --> LocalPort[127.0.0.1:8080]
    LocalPort --> Docker[Delphi container]
    Docker --> Vol[(Persistent Docker volume)]
  end
  subgraph Cloud[Cloudera AI Workbench]
    Browser2[Authenticated Workbench user] --> Proxy[Workbench application proxy / SSO]
    Proxy --> Start[launch.py / FastAPI]
    Start --> Mount[(Persistent project filesystem)]
  end
  Docker -. identical Python package .- Start
  Docker --> Git1[Allowed HTTPS Git hosts]
  Start --> Git1
  Docker -. explicit opt-in .-> Models[Approved model endpoint]
  Start -. explicit opt-in .-> Models
```

**Operational limits:** single worker/process and SQLite in v0.1; no distributed queue or API-native authorization. This is suitable for controlled local and Workbench pilot deployments, not an internet-facing multi-tenant service.

## 7. Data model

- `Doctrine`: immutable identifier, semantic version, content SHA-256, principle definitions.
- `EvaluatorDefinition`: `evaluators/<id>/<version>.yaml` — stage, engine (`implementation`), and all tunable configuration including signals and LLM prompts; SHA-256 digest. Reports store an `EvaluatorRef` (id, version, stage, digest) per evaluator run, plus `rerun_of` and the LLM model used.
- `Evidence`: ID, category, observation, source path/lines, short excerpt, collector and verification level.
- `Assessment`: principle ID, status, explanation, cited evidence IDs, confidence, recommendations, evaluator identifier.
- `ReviewReport`: target Git URL, commit SHA, doctrine ID/version/hash, evaluator versions, mode, inventory size, evidence, assessments, limitations.
- `ReviewTicket`: queued/running/completed/failed/interrupted lifecycle; JSON persisted in SQLite.

**Missing v0.1 fields:** revision-aware project profiles, explicit criterion-level outcome, reviewer overrides and authorship, reference test results, model prompt/template version and full LLM reproducibility record. See burndown.
