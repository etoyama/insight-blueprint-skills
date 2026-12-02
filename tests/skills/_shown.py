"""What a skill shows: the ``*_io`` commands to run, and the sentences for the analyst.

A shown command that no longer runs against the library is a broken instruction, so
the tests execute the text itself instead of a copy of it. A sentence for the analyst
is told from the instruction around it, so that a test of the words the analyst reads
leaves the words the agent reads alone (ADR-0083).
"""

from __future__ import annotations

import ast
import importlib.util
import io
import json
import re
from pathlib import Path

import pytest

from skills._shared import design_io, tree_io

PIPED = re.compile(r"echo '(?P<payload>\{.*?\})' \| tree_io (?P<args>[^\n]+)", re.S)
DESIGN_PIPED = re.compile(
    r"echo '(?P<payload>\{.*?\})'(?: \\\n\s*)? \| design_io (?P<args>[^\n]+)", re.S
)


def run_shown_commands(
    prose: str, insight: Path, monkeypatch: pytest.MonkeyPatch
) -> list[str]:
    """Run every ``echo '<json>' | tree_io ...`` shown in *prose* against *insight*."""
    ran: list[str] = []
    for shown in PIPED.finditer(prose):
        args = shown["args"].split()
        monkeypatch.setattr("sys.stdin", io.StringIO(shown["payload"]))
        assert tree_io._main([*args, "--base-dir", str(insight)]) == 0, shown[0]
        ran.append(args[0])
    return ran


def run_shown_line(
    prose: str, command: str, insight: Path, monkeypatch: pytest.MonkeyPatch
) -> int:
    """Run the one-line ``tree_io <command> ...`` shown in *prose* with empty stdin."""
    shown = re.search(rf"^[ \t]*tree_io ({re.escape(command)} [^\n]+)$", prose, re.M)
    assert shown, f"no tree_io {command} command is shown"
    args = shown[1].split()
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    return tree_io._main([*args, "--base-dir", str(insight)])


def run_shown_design_commands(
    prose: str,
    insight: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> list[dict]:
    """Run every ``echo '<json>' | design_io ...`` shown in *prose*; return each result."""
    results: list[dict] = []
    for shown in DESIGN_PIPED.finditer(prose):
        monkeypatch.setattr("sys.stdin", io.StringIO(shown["payload"]))
        capsys.readouterr()
        args = [*shown["args"].split(), "--base-dir", str(insight)]
        assert design_io._main(args) == 0, shown[0]
        results.append(json.loads(capsys.readouterr().out))
    return results


def run_shown_design_line(prose: str, command: str, insight: Path) -> int:
    """Run the one-line ``design_io <command> ...`` shown in *prose*."""
    shown = re.search(rf"^[ \t]*design_io ({re.escape(command)} [^\n]+)$", prose, re.M)
    assert shown, f"no design_io {command} command is shown"
    return design_io._main([*shown[1].split(), "--base-dir", str(insight)])


REPO_ROOT = Path(__file__).resolve().parents[2]

_spec = importlib.util.spec_from_file_location(
    "export_yomiyasu_words", REPO_ROOT / "scripts/export_yomiyasu_words.py"
)
assert _spec and _spec.loader
_words = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_words)

# The files whose sentences for the analyst are read for the words the glossary says not
# to use. An Epic adds the files it rewrites (ADR-0082, ADR-0083).
SHOWN_FILES = (
    "skills/_shared/strength_screen.py",
    "skills/_shared/tree_words.py",
    "skills/analysis-reflection/references/design-reflection.md",
    "skills/analysis-reflection/references/theme-ask.md",
)

_JAPANESE = re.compile(r"[ぁ-んァ-ヶ一-鿿]")
_FENCE = re.compile(r"\s*(`{3,})(\w*)\s*$")
_FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n", re.S)
# The fences that hold what the analyst reads; the others hold commands and data.
_SHOWN_FENCES = {"", "text", "markdown"}
# A line that opens in Japanese, after the marks of a heading, a list, a quote or an
# emphasis. A heading counts because a skill may show its heading as the question.
_BARE_LINE = re.compile(
    r"^[ \t]*(?:#{1,6}[ \t]+)?(?:(?:[-*>]|\d+\.)[ \t]+)*(?:\*\*)?[「（ぁ-んァ-ヶ一-鿿]"
)


def not_shown_words(glossary: str) -> set[str]:
    """The names of the rows whose words to show begin with 使わない, in both tables."""
    phrases = [
        line.strip("|").split("|")
        for line in _words.section(glossary, "Words shown to the analyst").splitlines()
        if line.startswith("|")
    ]
    rows = [(r[_words.TERM], r[_words.SHOWN]) for r in _words.terms_rows(glossary)]
    rows += [(inner.strip(), shown.strip()) for inner, shown in phrases]
    return {
        inner.split("（", 1)[0] for inner, shown in rows if shown.startswith("使わない")
    }


def _quoted(prose: str) -> list[str]:
    """Every outermost 「…」 of *prose*, with the ones inside it."""
    found: list[str] = []
    depth = start = 0
    for i, char in enumerate(prose):
        if char == "「":
            if depth == 0:
                start = i + 1
            depth += 1
        elif char == "」" and depth:
            depth -= 1
            if depth == 0:
                found.append(prose[start:i])
    return found


def shown_in_markdown(markdown: str) -> list[str]:
    """The Japanese a skill shows: quoted, in a template, or on a line of its own."""
    found: list[str] = []
    prose: list[str] = []
    block: list[str] = []
    fence: re.Match[str] | None = None
    for line in _FRONT_MATTER.sub("", markdown).splitlines():
        mark = _FENCE.match(line)
        if fence is None and mark:
            fence, block = mark, []
            # A paragraph ends at a fence, so an open quote does not reach past it.
            prose.append("")
        elif fence is None:
            prose.append(line)
        elif mark and len(mark[1]) >= len(fence[1]) and not mark[2]:
            if fence[2] in _SHOWN_FENCES:
                found.append("\n".join(block))
            fence = None
        else:
            block.append(line)
    found += [line.strip() for line in prose if _BARE_LINE.match(line)]
    for paragraph in re.split(r"\n\s*\n", "\n".join(prose)):
        found += _quoted(paragraph)
        found += re.findall(r'"([^"]*)"', paragraph)
        found += re.findall(r"`([^`]*)`", paragraph)
    return [re.sub(r"\n\s*", "", text) for text in found if _JAPANESE.search(text)]


def shown_in_python(source: str) -> list[str]:
    """The Japanese strings of a module, with the module's own constants filled in."""
    tree = ast.parse(source)
    constants: dict[str, str] = {}

    def text(node: ast.AST) -> str:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.JoinedStr):
            return "".join(text(value) for value in node.values)
        if isinstance(node, ast.FormattedValue):
            return text(node.value)
        if isinstance(node, ast.Name):
            return constants.get(node.id, "{}")
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return text(node.left) + text(node.right)
        return "{}"

    def is_text(node: ast.AST) -> bool:
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return is_text(node.left) or is_text(node.right)
        return isinstance(node, ast.JoinedStr) or (
            isinstance(node, ast.Constant) and isinstance(node.value, str)
        )

    for node in tree.body:
        if isinstance(node, ast.Assign | ast.AnnAssign) and node.value is not None:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name) and is_text(node.value):
                    constants[target.id] = text(node.value)

    found: list[str] = []

    def walk(node: ast.AST) -> None:
        if is_text(node):
            found.append(text(node))
            return
        docstring = (
            node.body[0]
            if isinstance(
                node,
                ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
            )
            and ast.get_docstring(node) is not None
            else None
        )
        for child in ast.iter_child_nodes(node):
            if child is not docstring:
                walk(child)

    walk(tree)
    return [t for t in found if _JAPANESE.search(t)]


def shown_texts(rel: str) -> list[str]:
    """The sentences for the analyst of one file of the repository."""
    source = (REPO_ROOT / rel).read_text(encoding="utf-8")
    return shown_in_python(source) if rel.endswith(".py") else shown_in_markdown(source)
