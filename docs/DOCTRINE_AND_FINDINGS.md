# Doctrine provenance and review semantics

## Primary source

The initial doctrine was transcribed from *The Elements of Trustworthy AI Systems — Cloudera's Ten Principles of Applied AI Engineering* (July 2026, internal draft), supplied by the project author. The draft divides the ten principles into:

- **Runtime trust loop:** P01 Probabilistic Application Mandate; P02 Deterministic Inference Integrity Mandate (DIIM); P03 Degradation Matrix; P04 Blast-Radius Containment; P05 Zero-Trust Inputs.
- **Lifecycle improvement loop:** P06 End-to-End Lineage; P07 Feedback Loop Architecture.
- **Engineering discipline:** P08 Temporal Thinking; P09 Cost and Latency as First-Class Constraints; P10 Testing the Probabilistic System.

The draft's Section VII contains the source review question for each principle, captured in `doctrine/cloudera-applied-ai/1.0.0.yaml`. The local semantic version `1.0.0` designates **Delphi's first transcription**, not formal publication status or claim of correctness. A principle's mandate may be abbreviated in this operational model; consult the original paper for its nuance and examples. The original PDF was deliberately **not bundled** into the source repo, since it is marked as an internal working draft.

## The engineering distinction

**Principle** = what is expected. **Criterion** = an evaluable proposition about that expectation (planned first-class object). **Evaluator** = an interchangeable method to search for or verify evidence. **Evidence** = a source-grounded observation. **Assessment** = a contextual, uncertainty-aware interpretation of the evidence. **Review** = a reproducible aggregation against specific Git and doctrine revisions.

No project is required to implement a standard lifecycle, data layer, LLM vendor, orchestration toolkit, or future Delphi README block.

## Findings taxonomy

- `supported` — adequate, verified evidence supports scoped engineering implementation; **static-only MVP never issues this**.
- `partially_supported` — indicators or confirmed implementations support part of the requirement, with important limitations.
- `gap_identified` — supported evidence establishes an applicable gap; cannot be inferred solely from missing source patterns.
- `intentional_exception` — documented, risk-accepted limitation; not automatically judged safe.
- `not_applicable` — the principle or criterion is legitimately outside assessed project scope, with explicit reason.
- `insufficient_evidence` — no defensible finding yet; *not* a failure.
- `contradicted` — evidence contradicts an engineering claim.

Static-only v0.1 marks `partially_supported` when **two distinct kinds of source indicator** exist, but this remains low-confidence and provisional; it is not a full assessment of engineering readiness. In the model-assisted path, citing source evidence IDs is mandatory for substantive claims. An invalid model judgment is discarded and replaced with the static result.

## Evidence requirements

Every source observation includes an identifier, relative file path, 1-based line reference, short excerpt, signal kind, collector, and verification level. Each review includes Git commit SHA, doctrine identifier/version/digest, evaluator versions, and mode. No unanchored claim should be phrased as directly verified. In future, the quality engine should distinguish static source, executed test, runtime telemetry, and verified human attestation.

## Why doctrine governance matters

A changed result must be attributable to *one or more of*: changed repository code/commit, changed doctrine/criterion, changed evaluator, changed model/prompt, changed applicable profile, or changed available evidence. The draft doctrine is deliberately revisable: agentic action, delegation, tool authority, memory, and prompt injection may alter criteria or justify a new doctrine pack. Changes require reference-project regression and human approval, not self-modification by the LLM.
