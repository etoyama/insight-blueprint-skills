"""Each module of the plugin stays at or under 1000 lines (ADR-0099).

Story reviews looked at bugs and security only, so a module grew past 1000
lines across Stories and was found only at the Epic gate. This test finds it
at the commit that crosses the line. tests/ is not held to it (ADR-0099).
"""

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
MAX_LINES = 1000
GLOBS = ("skills/_shared/*.py", "src/**/*.py", "hooks/*.py")


def _modules() -> list[Path]:
    return sorted(path for glob in GLOBS for path in REPO_ROOT.glob(glob))


def test_each_glob_finds_a_module() -> None:
    # A glob that matches nothing would pass every file it was meant to hold.
    for glob in GLOBS:
        assert list(REPO_ROOT.glob(glob)), glob


@pytest.mark.parametrize(
    "path", _modules(), ids=lambda p: str(p.relative_to(REPO_ROOT))
)
def test_a_module_has_at_most_1000_lines(path: Path) -> None:
    lines = len(path.read_text(encoding="utf-8").splitlines())
    assert lines <= MAX_LINES, (
        f"{path.relative_to(REPO_ROOT)} has {lines} lines: split it by responsibility"
    )
