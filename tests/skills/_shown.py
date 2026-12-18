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
from tests.skills._markdown import section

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
# A file followed by ``#{heading}`` is read under that ``## `` heading alone, when only
# that part of the file has been rewritten.
SHOWN_FILES = (
    "skills/_shared/check_invariants.py",
    "skills/_shared/declared_words.py",
    "skills/_shared/delegated_words.py",
    "skills/_shared/design_note_check.py",
    "skills/_shared/handover_words.py",
    "skills/_shared/precheck_words.py",
    "skills/_shared/scan.py",
    "skills/_shared/strength_screen.py",
    "skills/_shared/strength_words.py",
    "skills/_shared/tree_words.py",
    "skills/analysis-auto/SKILL.md#Gate policy",
    "skills/analysis-auto/references/delegation.md",
    "skills/analysis-auto/references/handover.md",
    "skills/analysis-reflection/SKILL.md",
    "skills/analysis-reflection/references/computation-check.md",
    "skills/analysis-reflection/references/design-ask.md",
    "skills/analysis-reflection/references/design-reflection.md",
    "skills/analysis-reflection/references/theme-ask.md",
    "skills/analysis-reflection/references/theme-decide.md",
    "skills/analysis-reflection/references/theme-draft.md",
    "skills/analysis-reflection/references/theme-present.md",
    "skills/analysis-reflection/references/theme-reflection.md",
    "skills/analysis-reflection/references/theme-write.md",
    "skills/analysis-review/references/delegated-review.md",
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


def _parts(markdown: str) -> tuple[list[str], list[str]]:
    """The shown fenced blocks of *markdown*, and its lines outside every fence."""
    blocks: list[str] = []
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
                blocks.append("\n".join(block))
            fence = None
        else:
            block.append(line)
    return blocks, prose


def _paragraphs(prose: list[str]) -> list[str]:
    return re.split(r"\n\s*\n", "\n".join(prose))


def shown_blocks(markdown: str) -> list[str]:
    """The templates of *markdown*: its fenced blocks of what the analyst reads."""
    return [b for b in _parts(markdown)[0] if _JAPANESE.search(b)]


def shown_inline(markdown: str) -> list[str]:
    """The Japanese quoted in the running text of *markdown*, outside every template."""
    found: list[str] = []
    for paragraph in _paragraphs(_parts(markdown)[1]):
        found += _quoted(paragraph)
        found += re.findall(r'"([^"]*)"', paragraph)
    return [re.sub(r"\n\s*", "", t) for t in found if _JAPANESE.search(t)]


def shown_in_markdown(markdown: str) -> list[str]:
    """The Japanese a skill shows: quoted, in a template, or on a line of its own."""
    blocks, prose = _parts(markdown)
    found = list(blocks)
    found += [line.strip() for line in prose if _BARE_LINE.match(line)]
    for paragraph in _paragraphs(prose):
        found += _quoted(paragraph)
        found += re.findall(r'"([^"]*)"', paragraph)
        found += re.findall(r"`([^`]*)`", paragraph)
    return [re.sub(r"\n\s*", "", text) for text in found if _JAPANESE.search(text)]


# A sentence that asks the analyst for an answer (ADR-0077).
_ASKS = re.compile(r"(か|ください)(（[^）]*）)?[。」]?$|？$")
# What the question decides: the first sentence of its template.
_DECIDES = re.compile(r"(決めます|確かめます|選びます)。$")
# What answering does: a sentence of the form 「…と、…ます。」.
_DOES = re.compile(r"(と|ば|たら|なら)、[^。]*(ます|ません)。$")


def sentences(text: str) -> list[str]:
    """The sentences of *text*, each line and each 。 or ？ ending one."""
    return [s.strip() for s in re.split(r"(?<=[。？])|\n", text) if s.strip()]


def asks(text: str) -> bool:
    """Whether *text* asks the analyst for an answer."""
    return any(_ASKS.search(s) for s in sentences(text))


def questions_in(markdown: str) -> list[str]:
    """The templates of *markdown* that ask the analyst for an answer."""
    return [block for block in shown_blocks(markdown) if asks(block)]


def missing_lead(question: str) -> list[str]:
    """What the lead of *question* lacks: 'decides' first, and 'does' (ADR-0077 1, 3)."""
    said = sentences(question)
    lacks = [] if said and _DECIDES.search(said[0]) else ["decides"]
    return lacks + ([] if any(_DOES.search(s) for s in said) else ["does"])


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


def source_of(entry: str) -> str:
    """The text of an entry of ``SHOWN_FILES``: the file, or its one ``## `` section."""
    rel, _, heading = entry.partition("#")
    source = (REPO_ROOT / rel).read_text(encoding="utf-8")
    return section(source, f"## {heading}") if heading else source


def shown_texts(rel: str) -> list[str]:
    """The sentences for the analyst of one entry of ``SHOWN_FILES``."""
    source = source_of(rel)
    return shown_in_python(source) if rel.endswith(".py") else shown_in_markdown(source)


def unshaped_skill_files() -> list[str]:
    """The files of a skill not yet in ``SHOWN_FILES`` as a whole (ADR-0082 3).

    A file listed for one section only still counts: the rest of it is not shaped.
    """
    whole = set(SHOWN_FILES)
    files = [
        *REPO_ROOT.glob("skills/*/SKILL.md"),
        *REPO_ROOT.glob("skills/*/references/*.md"),
    ]
    return sorted(
        rel
        for rel in (path.relative_to(REPO_ROOT).as_posix() for path in files)
        if rel not in whole
    )
