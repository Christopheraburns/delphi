# Cloudera AI Workbench deployment runbook

**Goal:** import the **same Git repo** tested under Docker Desktop and run it as a Workbench application, without maintaining a Workbench-specific application fork.

## Preconditions

- Cloudera AI Workbench project and runtime with Python >=3.11; shell, `git`, and network egress for repo cloning. Verify which applications and runtime features are available in your deployment (on-prem/CDP Base and cloud releases differ).
- Approved, writable persistent project directory for `DELPHI_DATA_DIR` (for example `/home/cdsw/.delphi-data`). Source files should be imported to the Workbench project repository directory.
- Workbench application proxy/SSO access and approved source Git hosts.
- If using optional AI reasoning: approved *in-environment* OpenAI-compatible inference URL and runtime secret, if required.

## Installation

1. In the Workbench project, clone/import this Delphi repository.
2. Start a Workbench session in the project and run `python -m pip install -r requirements.txt`.
3. Set `DELPHI_DATA_DIR=/home/cdsw/.delphi-data` and ensure it is writable. You may choose a different persistent project directory.
4. Create a Workbench application and select `launch.py` as the Python application script. If your Workbench release accepts shell commands rather than a script picker, use `python launch.py`.
5. Launch the application using Workbench's managed proxy link. Delphi binds to `127.0.0.1:${CDSW_APP_PORT}` (default 8080 when unset).
6. Verify `/healthz` and `/api/doctrine`, then review a permitted small public repository and check line references.
7. Restart the application, verify completed reviews persist. Unfinished reviews will be marked `interrupted`.

## Configuration

- `DELPHI_ALLOWED_GIT_HOSTS`: comma-delimited hostname allowlist, e.g. `github.com,github.example.corp`.
- `DELPHI_DATA_DIR`: persistent writable directory.
- `DELPHI_MAX_FILES` and `DELPHI_MAX_TOTAL_BYTES`: inventory limits.
- `DELPHI_GIT_TIMEOUT_SECONDS`: clone operation timeout.
- `DELPHI_LLM_ENABLED`: default `false`, must be explicitly `true`.
- `DELPHI_LLM_BASE_URL`, `DELPHI_LLM_MODEL`, `DELPHI_LLM_API_KEY`: set through approved Workbench secret/env controls; do not commit secrets.
- `DELPHI_LLM_TIMEOUT_SECONDS`: per-principle model call timeout, default `120`. Reasoning models with large evidence sets may need more; timed-out principles fall back to static findings and appear on the Logs page.

## Portability caveats

A Dockerfile based on public `python:3.12-slim` is **for Docker Desktop**, not a replacement for a Cloudera-certified ML Runtime. The Workbench launch uses the project's existing approved runtime and the same Python package/source files. This is deliberate. If system Git or Python packages are missing in the chosen runtime, install them in a supported runtime or publish an approved custom runtime separately.

**Application security:** Workbench provides a potential access boundary, but the application itself has no authentication; verify your tenant's Workbench application policies before allowing customer code reviews. Do not expose Delphi's raw listener outside the Workbench proxy.

## References (verified when project scaffold was authored)

- Cloudera: [CDSW_APP_PORT environment variable](https://docs.cloudera.com/cdsw/latest/runtimes/topics/ml-engine-environment-variables-runtimes.html)
- Cloudera: [Web applications on CDSW_APP_PORT](https://docs.cloudera.com/cdsw/1.10.4/embedded-web-apps/topics/cdsw-tensorboard--shiny--and-others--cdsw-app-port-or-cdsw-readonly-port-.html)
- Cloudera: [Custom runtimes guidance](https://docs.cloudera.com/machine-learning/1.5.5/runtimes/ml-pvc-runtimes.pdf)

These documents describe relevant Cloudera behavior, but do not guarantee identical controls in every on-prem or cloud Workbench release.
