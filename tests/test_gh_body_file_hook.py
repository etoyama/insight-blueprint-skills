"""Tests for the hook that stops gh from sending an empty file as an issue or PR body (ADR-0091).

On 2026-12-11 the body of issue #410 was overwritten with nothing. The hook
runs before a Bash call and refuses a ``gh issue|pr`` call whose
``--body-file``/``-F`` names a file that already exists and is empty. It judges
nothing else and lets every other call through. It is run as a subprocess, the
way Claude Code invokes it.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
HOOK_PATH = REPO_ROOT / "scripts" / "check_gh_body_file.py"


def run_hook(command: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    payload = {
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "cwd": str(cwd),
    }
    return subprocess.run(
        [sys.executable, str(HOOK_PATH)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
    )


def _empty(tmp_path: Path, name: str = "empty.md") -> Path:
    path = tmp_path / name
    path.write_text("\n  \n", encoding="utf-8")
    return path


class TestAnExistingEmptyBodyFileIsRefused:
    def test_an_empty_file_given_by_absolute_path_is_refused(
        self, tmp_path: Path
    ) -> None:
        empty = _empty(tmp_path)

        result = run_hook(f"gh issue edit 410 --body-file {empty}", tmp_path)

        assert result.returncode == 2
        assert str(empty) in result.stderr

    def test_an_empty_file_given_by_relative_path_is_read_from_the_cwd(
        self, tmp_path: Path
    ) -> None:
        _empty(tmp_path)

        assert run_hook("gh pr edit 7 --body-file empty.md", tmp_path).returncode == 2

    def test_every_way_of_naming_the_file_is_read(self, tmp_path: Path) -> None:
        _empty(tmp_path)
        _empty(tmp_path, "my body.md")

        for command in (
            "gh pr create --body-file=empty.md",
            "gh issue comment 3 -F empty.md",
            "gh -R o/r issue edit 1 --body-file empty.md",
            "gh issue edit 1 --title 'a; b' --body-file empty.md",
            "gh pr edit 1 --title '' --body-file empty.md",
            'gh issue edit 1 --body-file "my body.md"',
            "URL=$(gh pr create --title t --body-file empty.md)",
            "git status && gh issue edit 1 \\\n  --body-file empty.md",
            "git status\ngh issue edit 1 --body-file empty.md",
            "git status # note\ngh issue edit 1 --body-file empty.md",
        ):
            assert run_hook(command, tmp_path).returncode == 2, command


class TestWhatTheHookCannotJudgeIsLetThrough:
    def test_a_file_with_text_is_allowed(self, tmp_path: Path) -> None:
        (tmp_path / "full.md").write_text("本文", encoding="utf-8")

        for command in (
            "gh issue edit 410 --body-file full.md",
            "URL=$(gh pr create --title t --body-file full.md)",
            "X=`gh pr create --body-file full.md`",
        ):
            assert run_hook(command, tmp_path).returncode == 0, command

    def test_a_file_that_does_not_exist_is_left_to_gh(self, tmp_path: Path) -> None:
        # gh itself fails on a missing file and writes nothing.
        assert (
            run_hook("gh issue comment 3 --body-file missing.md", tmp_path).returncode
            == 0
        )

    def test_a_file_the_same_command_names_elsewhere_is_allowed(
        self, tmp_path: Path
    ) -> None:
        # The hook runs before the command, which may fill the file first.
        _empty(tmp_path)

        for command in (
            "printf 'x' > empty.md && gh issue edit 1 --body-file empty.md",
            "echo x | tee empty.md && gh issue edit 1 --body-file empty.md",
        ):
            assert run_hook(command, tmp_path).returncode == 0, command

    def test_a_path_built_from_a_variable_or_a_cd_is_allowed(
        self, tmp_path: Path
    ) -> None:
        _empty(tmp_path)

        for command in (
            'gh issue edit 1 --body-file "$TMPDIR/empty.md"',
            "cd . && gh issue edit 1 --body-file empty.md",
        ):
            assert run_hook(command, tmp_path).returncode == 0, command

    def test_other_commands_are_allowed(self, tmp_path: Path) -> None:
        _empty(tmp_path)
        (tmp_path / "full.md").write_text("本文", encoding="utf-8")

        for command in (
            "gh pr diff 416 --name-only | grep -F empty.md",
            "git commit -F empty.md && gh pr create --body-file full.md",
            "gh pr create --title 'Handle -F empty.md' --body-file full.md",
            "gh pr view 1\ngit commit -F empty.md",
            "gh pr view 1 # check\ngit commit -F empty.md",
        ):
            assert run_hook(command, tmp_path).returncode == 0, command

        assert run_hook("gh pr view 409", tmp_path).returncode == 0
        assert run_hook("gh api -F empty.md repos/o/r", tmp_path).returncode == 0
        assert run_hook("cat empty.md", tmp_path).returncode == 0

    def test_a_payload_it_cannot_read_is_allowed(self, tmp_path: Path) -> None:
        result = subprocess.run(
            [sys.executable, str(HOOK_PATH)],
            input="not json",
            capture_output=True,
            text=True,
            cwd=str(tmp_path),
        )

        assert result.returncode == 0


def test_the_repository_settings_run_the_hook_before_bash() -> None:
    settings = json.loads((REPO_ROOT / ".claude/settings.json").read_text("utf-8"))
    commands = [
        hook["command"]
        for entry in settings["hooks"]["PreToolUse"]
        if entry["matcher"] == "Bash"
        for hook in entry["hooks"]
    ]
    assert any("scripts/check_gh_body_file.py" in c for c in commands)


def _settings_command() -> str:
    settings = json.loads((REPO_ROOT / ".claude/settings.json").read_text("utf-8"))
    (command,) = [
        hook["command"]
        for entry in settings["hooks"]["PreToolUse"]
        if entry["matcher"] == "Bash"
        for hook in entry["hooks"]
    ]
    return command


def test_the_settings_command_passes_the_refusal_on(tmp_path: Path) -> None:
    empty = _empty(tmp_path)
    payload = {"tool_input": {"command": f"gh issue edit 1 --body-file {empty}"}}

    result = subprocess.run(
        ["sh", "-c", _settings_command()],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={"CLAUDE_PROJECT_DIR": str(REPO_ROOT), "PATH": "/usr/bin:/bin"},
    )

    assert result.returncode == 2


def test_a_checkout_without_the_script_lets_bash_through(tmp_path: Path) -> None:
    result = subprocess.run(
        ["sh", "-c", _settings_command()],
        input="{}",
        capture_output=True,
        text=True,
        env={"CLAUDE_PROJECT_DIR": str(tmp_path), "PATH": "/usr/bin:/bin"},
    )

    assert result.returncode == 0
