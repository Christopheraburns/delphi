import pytest

from delphi.ingestion import inventory_checkout, validate_branch, validate_git_url


def test_reject_url_credentials_and_private_hosts(settings):
    for url in ("file:///etc/passwd", "https://127.0.0.1/a", "http://github.com/org/repo",
                "https://user:token@github.com/org/repo", "https://github.com:8443/org/repo",
                "https://github.com/org/repo?x=1"):
        with pytest.raises(ValueError):
            validate_git_url(url, settings)
    assert validate_git_url("https://github.com/a/b.git", settings) == "https://github.com/a/b.git"


def test_reject_bad_branches():
    for branch in ("--upload-pack=/tmp/x", "../evil", "main..dev", "evil.lock", "some branch"):
        with pytest.raises(ValueError):
            validate_branch(branch)
    assert validate_branch("feature/docs") == "feature/docs"


def test_scan_avoids_secrets(sample_repo, settings):
    inventory = inventory_checkout(sample_repo, settings)
    names = {file.path for file in inventory.files}
    assert "README.md" in names and "src/app.py" in names
    assert ".env" not in names
    assert all("SECRET_THAT_MUST_NOT_LEAK" not in file.content for file in inventory.files)


def test_pinned_revision_must_be_full_sha():
    import pytest

    from delphi.ingestion import validate_revision

    assert validate_revision("a" * 40) == "a" * 40
    for bad in ("abc123", "A" * 40, "a" * 39 + "g", "--upload-pack=x"):
        with pytest.raises(ValueError):
            validate_revision(bad)
