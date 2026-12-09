"""Constrained read-only Git checkout and bounded text inventory."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from delphi.config import Settings

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "dist", "build", "__pycache__", ".next", "vendor"}
TEXT_SUFFIXES = {".py", ".md", ".txt", ".yaml", ".yml", ".toml", ".json", ".js", ".jsx", ".ts", ".tsx", ".go", ".java", ".rs", ".sh", ".sql", ".xml", ".ini", ".cfg", ".properties", ".tf"}
EXACT_TEXT = {"dockerfile", "makefile", ".gitignore", "requirements.txt"}
SECRET_NAMES = {".env", ".npmrc", ".pypirc", "id_rsa", "id_ed25519"}
BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,249}$")
REVISION_RE = re.compile(r"^[0-9a-f]{40}$")


@dataclass(frozen=True)
class ScannedFile:
    path: str
    content: str


@dataclass(frozen=True)
class Inventory:
    files: tuple[ScannedFile, ...]
    total_bytes: int
    truncated: bool


def validate_git_url(url: str, settings: Settings) -> str:
    parsed = urlsplit(url.strip())
    if (parsed.scheme != "https" or not parsed.hostname
            or parsed.hostname.lower() not in settings.allowed_git_hosts
            or parsed.username or parsed.password or parsed.port not in (None, 443)
            or parsed.query or parsed.fragment or not parsed.path.strip("/")):
        raise ValueError("Only HTTPS Git URLs on configured allowed hosts are accepted")
    if any(c in url for c in "\n\r\x00") or parsed.path.startswith("//"):
        raise ValueError("Invalid repository URL")
    return url.strip()


def validate_branch(branch: str | None) -> str | None:
    if branch is None or branch == "":
        return None
    if not BRANCH_RE.fullmatch(branch) or ".." in branch or branch.endswith(".lock"):
        raise ValueError("Invalid branch name")
    return branch


def validate_revision(revision: str | None) -> str | None:
    if revision is None:
        return None
    if not REVISION_RE.fullmatch(revision):
        raise ValueError("Revision must be a full 40-character commit SHA")
    return revision


def clone_repository(url: str, branch: str | None, checkout: Path, settings: Settings,
                     revision: str | None = None) -> str:
    """Shallow clone of a branch tip, or of one exact commit when `revision` is given."""
    url = validate_git_url(url, settings)
    branch = validate_branch(branch)
    revision = validate_revision(revision)
    checkout.parent.mkdir(parents=True, exist_ok=True)
    if checkout.exists():
        raise ValueError("Checkout directory already exists")
    safe = ["git", "-c", "protocol.file.allow=never", "-c", "core.hooksPath=/dev/null"]
    if revision:
        # Hosts such as GitHub allow fetching a single reachable commit by SHA.
        steps = [
            [*safe, "init", "-q", str(checkout)],
            [*safe, "-C", str(checkout), "fetch", "-q", "--depth", "1", "--no-tags",
             "--no-recurse-submodules", "--", url, revision],
            [*safe, "-C", str(checkout), "checkout", "-q", "--detach", "FETCH_HEAD"],
        ]
    else:
        cmd = [*safe, "clone", "--depth", "1", "--single-branch", "--no-tags",
               "--no-recurse-submodules"]
        if branch:
            cmd.extend(["--branch", branch])
        cmd.extend(["--", url, str(checkout)])
        steps = [cmd]
    env = os.environ.copy()
    env.update({"GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1", "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ALLOW_PROTOCOL": "https"})
    try:
        for step in steps:
            subprocess.run(step, capture_output=True, text=True,
                           timeout=settings.git_timeout_seconds, check=True, env=env)
        resolved = subprocess.check_output(
            ["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True,
            timeout=10, env=env).strip()
    except (subprocess.SubprocessError, OSError) as exc:
        shutil.rmtree(checkout, ignore_errors=True)
        # Don't expose stderr: it may contain credentials or private Git server details.
        raise RuntimeError("Repository clone failed; check URL, branch, network access, and permissions") from exc
    if revision and resolved != revision:
        shutil.rmtree(checkout, ignore_errors=True)
        raise RuntimeError("Fetched commit does not match the requested revision")
    return resolved


def inventory_checkout(checkout: Path, settings: Settings) -> Inventory:
    files: list[ScannedFile] = []
    total_bytes = 0
    truncated = False
    for parent, dirs, names in os.walk(checkout, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not (Path(parent) / d).is_symlink())
        for name in sorted(names):
            path = Path(parent) / name
            if path.is_symlink() or not path.is_file():
                continue
            lower = name.lower()
            if (lower in SECRET_NAMES or lower.endswith((".pem", ".key", ".p12", ".pfx"))
                    or lower.startswith(".env.") or "credential" in lower or "secret" in lower):
                continue
            if path.suffix.lower() not in TEXT_SUFFIXES and lower not in EXACT_TEXT:
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if size > 250_000 or len(files) >= settings.max_files or total_bytes + size > settings.max_total_bytes:
                truncated = True
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            files.append(ScannedFile(path=path.relative_to(checkout).as_posix(), content=content))
            total_bytes += size
    return Inventory(tuple(files), total_bytes, truncated)
