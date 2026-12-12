"""Tests for the CI check that a PR changing the plugin writes a CHANGELOG line (ADR-0092).

The check is run as a subprocess against a throwaway repository whose HEAD is
the merge commit CI checks out, with the user's git config shut out.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from scripts.check_changelog import DISTRIBUTED

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check_changelog.py"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "changelog.yml"


def _git_env() -> dict[str, str]:
    # CI runs a plain git with core.quotePath at its default. The caller's GIT_*
    # go too: a pre-commit hook in a worktree sets GIT_DIR to that worktree.
    return {
        **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
    }


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        env=_git_env(),
    ).stdout.strip()


def _commit(repo: Path, files: dict[str, str | None], message: str) -> None:
    for rel, text in files.items():
        path = repo / rel
        if text is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repository on main with one commit, and a branch pr for the PR."""
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "test")
    _commit(
        tmp_path,
        {"CHANGELOG.md": "# Changelog\n", "skills/a/SKILL.md": "a\n"},
        "base",
    )
    _git(tmp_path, "branch", "pr")
    return tmp_path


def _pr(repo: Path, files: dict[str, str | None]) -> None:
    _git(repo, "switch", "-q", "pr")
    _commit(repo, files, "pr")
    _git(repo, "switch", "-q", "main")


def _merge_ref(repo: Path) -> None:
    """Check out what CI checks out: pr merged into main as it is now."""
    _git(repo, "switch", "-q", "--detach", "main")
    _git(repo, "merge", "-q", "--no-ff", "--no-edit", "pr")


def run_check(repo: Path, labels: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True,
        text=True,
        cwd=str(repo),
        env={**_git_env(), "PR_LABELS": labels},
    )


class TestAPrChangingThePluginWithoutANoteFails:
    @pytest.mark.parametrize("top", DISTRIBUTED)
    def test_a_change_under_a_distributed_path_without_changelog_fails(
        self, repo: Path, top: str
    ) -> None:
        _pr(repo, {f"{top}x.py": "x = 1\n"})
        _merge_ref(repo)

        result = run_check(repo)

        assert result.returncode == 1
        assert f"{top}x.py" in result.stdout

    def test_the_refusal_says_both_ways_to_pass(self, repo: Path) -> None:
        _pr(repo, {"skills/a/SKILL.md": "b\n"})
        _merge_ref(repo)

        result = run_check(repo)

        assert "CHANGELOG.md" in result.stdout
        assert "no-changelog" in result.stdout

    def test_a_changelog_line_main_got_after_the_pr_began_does_not_count(
        self, repo: Path
    ) -> None:
        _pr(repo, {"skills/a/SKILL.md": "b\n"})
        _commit(repo, {"CHANGELOG.md": "# Changelog\n\n- other\n"}, "main change")
        _merge_ref(repo)

        assert run_check(repo).returncode == 1

    def test_a_path_git_would_quote_still_counts(self, repo: Path) -> None:
        # A plain git quotes a non-ASCII path ("skills/\345...") in --name-only.
        _pr(repo, {"skills/分析/SKILL.md": "a\n"})
        _merge_ref(repo)

        result = run_check(repo)

        assert result.returncode == 1
        assert "skills/分析/SKILL.md" in result.stdout

    def test_moving_a_skill_out_of_the_distributed_paths_fails(
        self, repo: Path
    ) -> None:
        _pr(repo, {"skills/a/SKILL.md": None, "docs/a/SKILL.md": "a\n"})
        _merge_ref(repo)

        result = run_check(repo)

        assert result.returncode == 1
        assert "skills/a/SKILL.md" in result.stdout


class TestOtherPrsPass:
    def test_a_change_with_a_changelog_line_passes(self, repo: Path) -> None:
        _pr(repo, {"skills/a/SKILL.md": "b\n", "CHANGELOG.md": "# Changelog\n\n- b\n"})
        _merge_ref(repo)

        assert run_check(repo).returncode == 0

    @pytest.mark.parametrize("rel", ["docs/x.md", "tests/test_x.py", "uv.lock"])
    def test_a_change_outside_the_distributed_paths_passes(
        self, repo: Path, rel: str
    ) -> None:
        _pr(repo, {rel: "x\n"})
        _merge_ref(repo)

        assert run_check(repo).returncode == 0

    def test_a_skill_main_changed_after_the_pr_began_does_not_count(
        self, repo: Path
    ) -> None:
        _pr(repo, {"docs/x.md": "x\n"})
        _commit(repo, {"skills/a/SKILL.md": "main\n"}, "main change")
        _merge_ref(repo)

        assert run_check(repo).returncode == 0

    def test_a_pr_with_the_no_changelog_label_passes(self, repo: Path) -> None:
        _pr(repo, {"skills/a/SKILL.md": "b\n"})
        _merge_ref(repo)

        assert run_check(repo, labels="dependencies,no-changelog").returncode == 0

    def test_a_label_that_only_contains_the_name_does_not_pass(
        self, repo: Path
    ) -> None:
        _pr(repo, {"skills/a/SKILL.md": "b\n"})
        _merge_ref(repo)

        assert run_check(repo, labels="no-changelog-yet").returncode == 1


class TestAHeadItCannotReadIsNotARefusal:
    def test_a_head_that_is_not_a_merge_exits_2(self, repo: Path) -> None:
        # On the PR's tip, HEAD^1 is its own last commit: the verdict would be
        # about that commit alone.
        _pr(repo, {"skills/a/SKILL.md": "b\n"})
        _git(repo, "switch", "-q", "pr")
        _commit(repo, {"docs/x.md": "x\n"}, "docs only")

        assert run_check(repo).returncode == 2


def test_a_git_dir_from_the_caller_stays_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Checks the fixtures, not the check: a commit in a worktree runs the pre-commit pytest with GIT_DIR and
    # GIT_INDEX_FILE set to the worktree's absolute paths.
    caller = tmp_path / "caller.git"
    monkeypatch.setenv("GIT_DIR", str(caller))
    monkeypatch.setenv("GIT_INDEX_FILE", str(caller / "index"))
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "test")
    _commit(repo, {"README.md": "x\n"}, "base")
    run_check(repo)

    assert not caller.exists()


@pytest.mark.parametrize("top", DISTRIBUTED)
def test_each_distributed_path_is_a_directory_of_this_repository(top: str) -> None:
    # A renamed directory would leave the check watching nothing.
    assert (REPO_ROOT / top).is_dir()


def test_the_workflow_passes_no_expression_into_the_shell() -> None:
    # A label name pasted into run: by ${{ }} would be run as shell code.
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    runs = [
        step["run"]
        for job in workflow["jobs"].values()
        for step in job["steps"]
        if "check_changelog.py" in step.get("run", "")
    ]
    assert len(runs) == 1
    assert "${{" not in runs[0]
