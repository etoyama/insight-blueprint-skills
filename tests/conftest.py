"""Hooks for the whole test run."""

from __future__ import annotations

from tests.skills._shown import unshaped_skill_files


def pytest_terminal_summary(terminalreporter) -> None:  # noqa: ANN001
    """Say how many files of a skill still ask in the old shape (ADR-0082 3)."""
    count = len(unshaped_skill_files())
    terminalreporter.write_line(
        f"ADR-0082: 問いの形を揃えていない skill のファイル {count} 個"
    )
