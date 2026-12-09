# Security threat model and pilot guardrails

Delphi processes attacker-controlled repository URLs and files, then may pass selected excerpts to an LLM. The reviewer itself is an AI application subject to Principles P01–P10. The current implementation is intended only for controlled local or authenticated Workbench pilot deployments.

## Trust boundaries

1. **Web client → application:** The UI has no built-in login. Docker maps to loopback; Cloudera deployments must use authenticated Workbench proxy/SSO. Do not publish raw port 8080 to the public internet.
2. **Git remote → local checkout:** Host allowlist, HTTPS only, no URL-embedded credentials, no submodules, no LFS smudge, Git global/system configuration disabled, shallow clone, clone timeout.
3. **Repo files → evidence:** Skip symlinks, common credentials filenames, binary/non-text files, oversized files, known generated dirs, and cap total scanned bytes. No test/build command execution.
4. **Evidence → LLM:** Disabled by default. If enabled, source excerpts may leave the host and must be limited to an approved endpoint. The model is instructed that source snippets are untrusted and its evidence IDs are validated. Prompt injection remains a residual risk.
5. **Report → reviewer:** Jinja autoescapes HTML. Reports state uncertainty, cite source, and never treat a detected token as proof of control.

## Residual risks / blocking gaps before production

- Git clone can still consume network/storage resources before the inventory cap is enforced; add cgroups, download quota, egress limits, repository size preflight and isolated workers.
- No private repo authentication, built-in authentication/authorization, CSRF tokens or project tenancy. These require follow-on implementation.
- Regex scans can include secrets embedded in ordinary source files; before analyzing sensitive repos, add a vetted redaction pipeline, encrypted storage, retention controls and approved internal LLM. Existing filename-based skip list is not a secret scanning solution.
- Git server redirects, DNS changes, and an overly broad allowed-host configuration increase SSRF risk. Network policy must restrict egress in addition to application validation.
- A running repository review may be interrupted by application restart. Jobs are marked interrupted, not resumed automatically.
- Static scans may have false positives and false negatives. Do not automate release gates or certification based on the initial results.
- Python dependencies have lower/upper ranges rather than fully locked hashes. Lock versions and run dependency/image scanning before production.
- On shared installations, SQLite/artifacts need permissions, encryption policies, and user-specific access controls.
- Don't use an LLM endpoint containing plaintext secrets in URL. Prefer Workbench secret configuration for bearer keys.

## Secrets and configuration

No API keys are included in the repository. `.env` is ignored; `.env.example` contains blank placeholders. Set secrets via Docker environment/secret injection or Cloudera project secrets (subject to site policy). Do not put tokens into Git URLs, form fields, commands, README contract blocks, or user-facing reports.
