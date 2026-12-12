"""Tests for the CI check that a PR changing the plugin writes a CHANGELOG line (ADR-0092).

PRs #407 and #408 changed what users get and left no line in CHANGELOG; the
rule to write one bound only a Story. The check fails a PR whose diff changes a
distributed path and not CHANGELOG.md, unless the PR has the ``no-changelog``
label. It is run as a subprocess against a throwaway git repository, the way
the workflow runs it.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check_changelog.py"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "changelog.yml"
DISTRIBUTED = ("skills", "src", "hooks", "bin")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _commit(repo: Path, files: dict[str, str], message: str) -> str:
    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> tuple[Path, str]:
    """A repository with one commit, the base of the PR."""
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "test")
    base = _commit(
        tmp_path,
        {"CHANGELOG.md": "# Changelog\n", "skills/a/SKILL.md": "a\n"},
        "base",
    )
    return tmp_path, base


def run_check(
    repo: Path, base: str, labels: str = ""
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--base", base],
        capture_output=True,
        text=True,
        cwd=str(repo),
        env={"PATH": "/usr/bin:/bin:/usr/local/bin", "PR_LABELS": labels},
    )


class TestAPrChangingThePluginWithoutANoteFails:
    @pytest.mark.parametrize("top", DISTRIBUTED)
    def test_a_change_under_a_distributed_path_without_changelog_fails(
        self, repo: tuple[Path, str], top: str
    ) -> None:
        path, base = repo
        _commit(path, {f"{top}/x.py": "x = 1\n"}, "change")

        result = run_check(path, base)

        assert result.returncode == 1
        assert f"{top}/x.py" in result.stdout

    def test_the_refusal_says_both_ways_to_pass(self, repo: tuple[Path, str]) -> None:
        path, base = repo
        _commit(path, {"skills/a/SKILL.md": "b\n"}, "change")

        result = run_check(path, base)

        assert "CHANGELOG.md" in result.stdout
        assert "no-changelog" in result.stdout

    def test_a_change_made_on_main_after_the_base_does_not_count(
        self, repo: tuple[Path, str]
    ) -> None:
        # The diff is base...HEAD: what the PR changed, not what main changed since.
        path, base = repo
        _git(path, "switch", "-q", "-c", "pr")
        _commit(path, {"docs/x.md": "x\n"}, "pr change")
        _git(path, "switch", "-q", "main")
        _commit(path, {"skills/a/SKILL.md": "main\n"}, "main change")
        _git(path, "switch", "-q", "pr")

        result = run_check(path, base)

        assert result.returncode == 0


class TestOtherPrsPass:
    def test_a_change_with_a_changelog_line_passes(
        self, repo: tuple[Path, str]
    ) -> None:
        path, base = repo
        _commit(
            path,
            {"skills/a/SKILL.md": "b\n", "CHANGELOG.md": "# Changelog\n\n- b\n"},
            "change",
        )

        assert run_check(path, base).returncode == 0

    @pytest.mark.parametrize("rel", ["docs/x.md", "tests/test_x.py", "uv.lock"])
    def test_a_change_outside_the_distributed_paths_passes(
        self, repo: tuple[Path, str], rel: str
    ) -> None:
        path, base = repo
        _commit(path, {rel: "x\n"}, "change")

        assert run_check(path, base).returncode == 0

    def test_a_pr_with_the_no_changelog_label_passes(
        self, repo: tuple[Path, str]
    ) -> None:
        path, base = repo
        _commit(path, {"skills/a/SKILL.md": "b\n"}, "change")

        assert run_check(path, base, labels="dependencies,no-changelog").returncode == 0

    def test_a_label_that_only_contains_the_name_does_not_pass(
        self, repo: tuple[Path, str]
    ) -> None:
        path, base = repo
        _commit(path, {"skills/a/SKILL.md": "b\n"}, "change")

        assert run_check(path, base, labels="no-changelog-yet").returncode == 1


class TestTheDistributedPathsAreTheRepository:
    def test_the_check_watches_the_distributed_directories_of_this_repository(
        self,
    ) -> None:
        # A renamed directory would leave the check watching nothing.
        spec = importlib.util.spec_from_file_location("check_changelog", SCRIPT)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        assert module.DISTRIBUTED == tuple(f"{top}/" for top in DISTRIBUTED)
        assert all((REPO_ROOT / top).is_dir() for top in DISTRIBUTED)


class TestTheWorkflowRunsTheCheck:
    def _workflow(self) -> dict:
        return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))

    def test_it_runs_again_when_a_label_is_added_or_removed(self) -> None:
        # PyYAML reads the key "on" as True.
        types = self._workflow()[True]["pull_request"]["types"]
        assert {"labeled", "unlabeled", "synchronize"} <= set(types)

    def test_the_labels_reach_the_script_through_the_environment(self) -> None:
        steps = [
            step
            for job in self._workflow()["jobs"].values()
            for step in job["steps"]
            if "check_changelog.py" in step.get("run", "")
        ]
        assert len(steps) == 1
        # A label name inside run: would be pasted into the shell as code.
        assert "labels" not in steps[0]["run"]
        assert "pull_request.labels" in steps[0]["env"]["PR_LABELS"]
