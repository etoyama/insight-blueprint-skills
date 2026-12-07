"""design_io imports design_check and design_journal at the top: the dependency runs one way (#320)."""

import ast
import subprocess
import sys
from pathlib import Path

SHARED = Path(__file__).resolve().parent.parent / "skills" / "_shared"


def _top_level_imports(module: str) -> set[str]:
    tree = ast.parse((SHARED / f"{module}.py").read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)
    return names


def test_design_io_imports_design_check_at_the_top_of_the_module() -> None:
    assert "skills._shared.design_check" in _top_level_imports("design_io")


def test_design_io_imports_design_journal_at_the_top_of_the_module() -> None:
    assert "skills._shared.design_journal" in _top_level_imports("design_io")


def test_design_check_does_not_import_design_io() -> None:
    imports = _top_level_imports("design_check")
    assert not [name for name in imports if "design_io" in name]


def test_design_journal_does_not_import_design_io_anywhere() -> None:
    # Walking the whole tree, not just the top level: a lazy import would hide a cycle.
    tree = ast.parse((SHARED / "design_journal.py").read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
            imported.update(f"{node.module}.{a.name}" for a in node.names)
        elif isinstance(node, ast.Import):
            imported.update(a.name for a in node.names)
    assert not [name for name in imported if "design_io" in name]


def test_each_module_imports_alone_without_a_cycle() -> None:
    for module in ("design_io", "design_check", "design_journal"):
        result = subprocess.run(
            [sys.executable, "-c", f"import skills._shared.{module}"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stderr
