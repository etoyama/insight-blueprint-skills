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


def test_design_io_imports_design_precheck_at_the_top_of_the_module() -> None:
    assert "skills._shared.design_precheck" in _top_level_imports("design_io")


def test_design_precheck_does_not_import_design_io_or_catalog_io() -> None:
    # catalog_io imports design_io, so reaching it from here would close a cycle.
    imports = _top_level_imports("design_precheck")
    assert not [n for n in imports if "design_io" in n or "catalog_io" in n]


def test_source_probe_reads_no_design_and_no_record() -> None:
    imports = _top_level_imports("source_probe")
    above = ("design_io", "design_precheck", "design_files", "catalog_io")
    assert not [n for n in imports if any(a in n for a in above)]


def test_each_module_imports_alone_without_a_cycle() -> None:
    for module in (
        "design_io",
        "design_check",
        "design_precheck",
        "source_probe",
        "design_journal",
        "tree_delegation",
        "tree_files",
    ):
        result = subprocess.run(
            [sys.executable, "-c", f"import skills._shared.{module}"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stderr


def _loaded_after_import(module: str) -> set[str]:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            f"import sys, skills._shared.{module}; print('\\n'.join(sys.modules))",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return set(result.stdout.split())


def test_design_journal_loads_nothing_above_it() -> None:
    # Run in a fresh interpreter: a lazy import inside a function still runs
    # when the function does, and a cycle through it hides from the top level.
    loaded = _loaded_after_import("design_journal")
    above = {"design_io", "tree_delegation", "tree_read", "tree_io"}
    assert not {f"skills._shared.{name}" for name in above} & loaded


def test_design_journal_imports_only_at_the_top_of_the_module() -> None:
    tree = ast.parse((SHARED / "design_journal.py").read_text(encoding="utf-8"))
    nested = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Import | ast.ImportFrom) and node not in tree.body
    ]
    assert not nested


def test_tree_delegation_reads_files_without_design_io() -> None:
    assert "skills._shared.design_io" not in _loaded_after_import("tree_delegation")


def test_the_handover_and_its_words_load_no_reader_of_data() -> None:
    # The page and tree_io handover only read the record: opening a source is
    # design_precheck's and source_probe's, and duckdb is slow to import.
    for module in ("handover", "tree_words"):
        loaded = _loaded_after_import(module)
        readers = {"skills._shared.design_precheck", "skills._shared.source_probe"}
        assert not (readers | {"duckdb"}) & loaded, module


def test_the_entry_points_of_a_run_import_neither_the_command_nor_its_body() -> None:
    # design_run calls them: a way back would close a cycle.
    for module in ("invariants", "scan"):
        imports = _top_level_imports(module)
        assert not [n for n in imports if "design_io" in n or "design_run" in n]


def test_design_io_imports_without_pandas() -> None:
    # The plugin runs design_io without the notebook extra (bin/design_io).
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; sys.modules['pandas'] = None; import skills._shared.design_io",
        ],
        capture_output=True,
        text=True,
        cwd=SHARED.parent.parent,
    )
    assert result.returncode == 0, result.stderr
