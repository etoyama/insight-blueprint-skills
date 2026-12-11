"""Tests for the hook that stops gh from writing an empty issue or PR body (ADR-0091).

On 2026-12-11 a subagent ran ``gh issue edit 410 --body-file <file>`` with an
empty file and wiped the issue body. The hook runs before a Bash call and
refuses a ``gh issue|pr edit|create|comment`` whose body would be empty. It is
run as a subprocess, the way Claude Code invokes it.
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
        cwd=str(cwd),
    )


class TestAnEmptyBodyIsRefused:
    def test_an_empty_body_file_is_refused(self, tmp_path: Path) -> None:
        empty = tmp_path / "body.md"
        empty.write_text("", encoding="utf-8")

        result = run_hook(f"gh issue edit 410 --body-file {empty}", tmp_path)

        assert result.returncode == 2
        assert str(empty) in result.stderr

    def test_a_body_file_of_only_whitespace_is_refused(self, tmp_path: Path) -> None:
        blank = tmp_path / "body.md"
        blank.write_text("\n  \n", encoding="utf-8")

        result = run_hook(f"gh pr edit 7 --body-file {blank}", tmp_path)

        assert result.returncode == 2

    def test_a_body_file_that_does_not_exist_is_refused(self, tmp_path: Path) -> None:
        result = run_hook("gh issue comment 3 --body-file missing.md", tmp_path)

        assert result.returncode == 2
        assert "missing.md" in result.stderr

    def test_the_equals_form_and_the_short_flag_are_read(self, tmp_path: Path) -> None:
        (tmp_path / "empty.md").write_text("", encoding="utf-8")

        assert run_hook("gh pr create --body-file=empty.md", tmp_path).returncode == 2
        assert run_hook("gh pr create -F empty.md", tmp_path).returncode == 2

    def test_an_empty_body_given_inline_is_refused(self, tmp_path: Path) -> None:
        assert run_hook('gh issue comment 3 --body ""', tmp_path).returncode == 2

    def test_a_gh_call_after_another_command_is_checked(self, tmp_path: Path) -> None:
        (tmp_path / "empty.md").write_text("", encoding="utf-8")

        result = run_hook("cd . && gh issue edit 1 --body-file empty.md", tmp_path)

        assert result.returncode == 2


class TestABodyTheHookCannotJudgeIsLetThrough:
    def test_a_body_file_with_text_is_allowed(self, tmp_path: Path) -> None:
        (tmp_path / "body.md").write_text("本文", encoding="utf-8")

        result = run_hook("gh issue edit 410 --body-file body.md", tmp_path)

        assert result.returncode == 0

    def test_a_body_read_from_stdin_is_allowed(self, tmp_path: Path) -> None:
        result = run_hook("echo hi | gh issue comment 3 --body-file -", tmp_path)

        assert result.returncode == 0

    def test_a_body_file_the_same_command_writes_first_is_allowed(
        self, tmp_path: Path
    ) -> None:
        # The hook runs before the command, so the file is not written yet.
        command = "printf 'x' > body.md && gh issue edit 1 --body-file body.md"

        assert run_hook(command, tmp_path).returncode == 0

    def test_a_path_with_a_shell_variable_is_allowed(self, tmp_path: Path) -> None:
        result = run_hook('gh issue edit 1 --body-file "$S/body.md"', tmp_path)

        assert result.returncode == 0

    def test_other_commands_are_allowed(self, tmp_path: Path) -> None:
        assert run_hook("gh pr view 409", tmp_path).returncode == 0
        assert run_hook("git status", tmp_path).returncode == 0


def test_the_repository_settings_run_the_hook_before_bash() -> None:
    settings = json.loads((REPO_ROOT / ".claude/settings.json").read_text("utf-8"))
    commands = [
        hook["command"]
        for entry in settings["hooks"]["PreToolUse"]
        if entry["matcher"] == "Bash"
        for hook in entry["hooks"]
    ]
    assert any("scripts/check_gh_body_file.py" in c for c in commands)
