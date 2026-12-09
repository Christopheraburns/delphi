"""Runtime settings: no credentials or project-specific configuration in code."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    allowed_git_hosts: frozenset[str]
    max_files: int
    max_total_bytes: int
    git_timeout_seconds: int
    llm_enabled: bool
    llm_base_url: str
    llm_model: str
    llm_api_key: str = field(repr=False)
    llm_timeout_seconds: float = 120.0
    root: Path = ROOT

    @classmethod
    def from_env(cls) -> "Settings":
        data_dir = Path(os.getenv("DELPHI_DATA_DIR", str(ROOT / "data"))).resolve()
        return cls(
            data_dir=data_dir,
            allowed_git_hosts=frozenset(
                x.strip().lower() for x in os.getenv("DELPHI_ALLOWED_GIT_HOSTS", "github.com").split(",") if x.strip()
            ),
            max_files=int(os.getenv("DELPHI_MAX_FILES", "2000")),
            max_total_bytes=int(os.getenv("DELPHI_MAX_TOTAL_BYTES", "6000000")),
            git_timeout_seconds=int(os.getenv("DELPHI_GIT_TIMEOUT_SECONDS", "75")),
            llm_enabled=os.getenv("DELPHI_LLM_ENABLED", "false").lower() == "true",
            llm_base_url=os.getenv("DELPHI_LLM_BASE_URL", "").rstrip("/"),
            llm_model=os.getenv("DELPHI_LLM_MODEL", ""),
            llm_api_key=os.getenv("DELPHI_LLM_API_KEY", ""),
            llm_timeout_seconds=float(os.getenv("DELPHI_LLM_TIMEOUT_SECONDS", "120")),
        )
