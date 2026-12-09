from pathlib import Path

import pytest

from delphi.config import ROOT, Settings


@pytest.fixture
def settings(tmp_path: Path):
    return Settings(
        data_dir=tmp_path / "data", allowed_git_hosts=frozenset({"github.com"}),
        max_files=2000, max_total_bytes=6_000_000, git_timeout_seconds=10,
        llm_enabled=False, llm_base_url="", llm_model="", llm_api_key="", root=ROOT,
    )


@pytest.fixture
def sample_repo(tmp_path):
    repo = tmp_path / "repository"
    (repo / "src").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "README.md").write_text("# Sample agent\nReview failure modes; human approval for destructive tasks.\n")
    (repo / "src" / "app.py").write_text(
        "import subprocess\n"
        "from pydantic import BaseModel\n"
        "def validate_output(answer):\n    if not answer:\n        raise ValueError('invalid output')\n    return True\n"
        "def run_task():\n    return subprocess.run(['true'], check=True)\n"
    )
    (repo / "tests" / "test_evals.py").write_text("def test_evals():\n    score = 0.95\n    assert score >= 0.9\n")
    (repo / ".env").write_text("SECRET_THAT_MUST_NOT_LEAK=123\n")
    return repo
