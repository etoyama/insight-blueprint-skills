"""Structure tests for the parts of a SKILL.md kept in its reference files (Epic 36, US-7).

The dialogue agent reads a SKILL.md whole every time. A long part that only some rounds
need lives in the skill's ``references/``, and the body says when to read it. These tests
hold the moved parts to one place and the links between body and reference to paths that
resolve from where Claude Code loads the plugin.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from tests.skills._markdown import section, unwrap
from tests.skills._reflection import reflection_section
from tests.skills._skill_text import IN_STEP, MOVED
from tests.skills.test_skill_structure import SKILLS_DIR, _read_skill

_LINK = re.compile(r"\]\(([^)\s]+)\)")
_HEADING = re.compile(r"^#{2,4} .+$", re.MULTILINE)

# A pointer says when to read the reference and where to go on: a few lines.
POINTER_LINES = 6


def _reference(skill: str, name: str) -> str:
    return (SKILLS_DIR / skill / "references" / name).read_text(encoding="utf-8")


def _pointing(skill: str, pointing: str) -> str:
    return (SKILLS_DIR / skill / pointing).read_text(encoding="utf-8")


def _link(pointing: str, name: str) -> str:
    """The link to ``references/name`` as written in ``pointing``, relative to it."""
    return os.path.relpath(f"references/{name}", os.path.dirname(pointing) or ".")


def _prose() -> list[Path]:
    return sorted(SKILLS_DIR.glob("*/SKILL.md")) + sorted(
        SKILLS_DIR.glob("*/references/*.md")
    )


@pytest.mark.parametrize(("skill", "name", "pointing", "heading"), MOVED)
class TestAMovedPartIsReadFromItsReference:
    """US-7 AC 1: the pointing file says when to read the reference and links it."""

    def test_the_pointer_links_the_reference_under_its_heading(
        self, skill: str, name: str, pointing: str, heading: str
    ) -> None:
        pointer = section(_pointing(skill, pointing), heading)
        assert f"]({_link(pointing, name)})" in pointer

    def test_the_pointer_says_when_to_read_it(
        self, skill: str, name: str, pointing: str, heading: str
    ) -> None:
        pointer = unwrap(section(_pointing(skill, pointing), heading))
        assert re.search(
            rf"(Read|read)[^.]*\[[^]]+\]\({re.escape(_link(pointing, name))}\)[^.]*"
            r"\b(when|before|whenever)\b",
            pointer,
        ), pointer

    def test_the_part_is_written_in_one_place_only(
        self, skill: str, name: str, pointing: str, heading: str
    ) -> None:
        body = _pointing(skill, pointing)
        held = set(_HEADING.findall(_reference(skill, name)))
        assert held, f"{name} holds no heading"
        # One reference may hold several parts, each with a pointer of its own.
        pointed = tuple(
            h for s, n, p, h in MOVED if (s, n, p) == (skill, name, pointing)
        )
        moved = {line for line in held if not line.startswith(pointed)}
        assert [h for h in moved if h in body.splitlines()] == []


# The moved parts that took their heading with them: the pointing file keeps a pointer only.
MOVED_STEPS = [moved for moved in MOVED if (moved[0], moved[1]) not in IN_STEP]


@pytest.mark.parametrize(("skill", "name", "pointing", "heading"), MOVED_STEPS)
def test_a_pointer_to_a_moved_step_holds_no_step_of_its_own(
    skill: str, name: str, pointing: str, heading: str
) -> None:
    """Gate of Epic 37 (F3): a part pasted back under its pointer fails here."""
    pointer = section(_pointing(skill, pointing), heading)
    assert len([line for line in pointer.splitlines() if line.strip()]) <= POINTER_LINES
    assert "```" not in pointer


def _reached(skill_md: Path) -> set[Path]:
    """The files of the skill that links reach from its SKILL.md, the SKILL.md included."""
    skill_dir = skill_md.parent
    seen, todo = {skill_md}, [skill_md]
    while todo:
        here = todo.pop()
        text = here.read_text(encoding="utf-8")
        linked = [here.parent / t.split("#", 1)[0] for t in _LINK.findall(text)]
        # Some skills name a reference as `references/x.md` in code, not as a link.
        named = [skill_dir / n for n in re.findall(r"references/[\w.-]+\.md", text)]
        for path in (p.resolve() for p in linked + named):
            if path.parent == skill_dir / "references" and path.exists():
                if path not in seen:
                    seen.add(path)
                    todo.append(path)
    return seen


def test_every_reference_is_reached_from_its_skill() -> None:
    """A reference is linked from its SKILL.md, or from a reference the SKILL.md reaches.

    Two references that link each other are not reached unless a chain starts at SKILL.md.
    """
    orphans = [
        ref.relative_to(SKILLS_DIR).as_posix()
        for ref in sorted(SKILLS_DIR.glob("*/references/*.md"))
        if ref.resolve() not in _reached((ref.parents[1] / "SKILL.md").resolve())
    ]
    assert orphans == []


@pytest.mark.parametrize(
    "path", _prose(), ids=lambda p: p.relative_to(SKILLS_DIR).as_posix()
)
def test_relative_links_resolve_from_the_file(path: Path) -> None:
    dead = [
        target
        for target in _LINK.findall(path.read_text(encoding="utf-8"))
        if not target.startswith(("http://", "https://", "mailto:", "#"))
        and not (path.parent / target.split("#", 1)[0]).exists()
    ]
    assert dead == []


def test_a_round_of_one_node_reads_how_to_stop_an_analysis() -> None:
    """The stop is asked in a round of one node as well, and its steps are in handover.md."""
    pointer = unwrap(section(_read_skill("analysis-auto"), "### Step 3H:"))
    assert re.search(
        r"\[references/handover\.md\]\(references/handover\.md\)[^.]*"
        r"the analyst asks to stop an analysis",
        pointer,
    ), pointer


@pytest.mark.parametrize("path", _prose(), ids=lambda p: f"{p.parent.name}/{p.name}")
def test_a_command_written_with_theme_names_the_theme(path: Path) -> None:
    """#311: `tree_io render --theme` alone exits 2, so a step written that way fails once.

    Every command that takes `--theme` is held to it, whatever the command. A flag
    named on its own (`--theme` is the source's `theme_id`) is not a command.
    """
    text = path.read_text(encoding="utf-8")
    bare = [
        found.group(0)
        for found in re.finditer(r"[\w/{}.-]+ [^`\n]*?--theme(?![ =][\w{<\"$])", text)
    ]
    assert bare == []


REFLECTION = SKILLS_DIR / "analysis-reflection"
ENTRY_LIMIT = 150
REFERENCE_LIMIT = 400

# Step 0, the command tables, Chaining and Language Rules; a route is only pointed to.
ENTRY_HEADINGS = [
    "## When to Use",
    "## When NOT to Use",
    "## Workflow",
    "### Step 0: Pick the reflection",
    "## Design Reflection",
    "## Theme Reflection",
    "## design_io Reference",
    "## tree_io / tree_check Reference",
    "## Chaining",
    "## Language Rules",
]

STEP_HEADINGS = [
    "### Step 0: Pick the reflection",
    "### Step 1: Load Design + Journal",
    "### Step 2: Present Analysis Summary",
    "### Step 3: Guided Reflection (3 Questions)",
    "### Step 4: Record Conclusion",
    "### Step 5: Derive a Design (when the hypothesis changes)",
    "### Step T1: Load the tree, its designs and their journals",
    "### Step T2: Write the statements of each node",
    "### Step T3: Write the answers through tree_io",
    "### Step T4: Check the tree after writing",
    "### Step T5: Present the current answers",
    "### Step T6: Show the next candidates",
    "### Step T7: Record what the analyst heard and decided (KEEP gate)",
]

# US-10 of Epic 38: each stage of the theme reflection is read from a file of its own. This
# is the order of the round, which is not the order of the parts in the files.
THEME_STAGE_ORDER = [
    ("theme-draft.md", "### Step T2: "),
    ("theme-draft.md", "#### Before writing: results no answer above rests on"),
    ("theme-ask.md", "#### Before writing: statements that seem to say more"),
    ("theme-ask.md", "#### Before writing: the question"),
    ("theme-ask.md", "#### Before writing: the reply"),
    ("theme-write.md", "#### Send the answers"),
    ("theme-write.md", "### Step T4: "),
    ("theme-present.md", "### Step T5: "),
    ("theme-decide.md", "### Step T6: "),
    ("theme-decide.md", "### Step T7: "),
]


def _lines(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines())


class TestTheReflectionEntryOnlyRoutes:
    """US-5: the dialogue agent reads the steps of its route only (#313).

    Epic 36 moved the theme reflection out with no limit on the length, and the reference
    grew by 225 lines. The limits below fail the build when a file grows past them.
    """

    def test_the_entry_holds_the_routing_only(self) -> None:
        """AC 1."""
        headings = _HEADING.findall(_read_skill("analysis-reflection"))
        assert headings == ENTRY_HEADINGS

    def test_the_entry_is_at_most_150_lines(self) -> None:
        """AC 1, AC 3."""
        assert _lines(REFLECTION / "SKILL.md") <= ENTRY_LIMIT

    def test_each_route_first_reads_one_reference(self) -> None:
        """AC 2: Step 0 sends a design and a theme to one reference file each."""
        step_0 = section(_read_skill("analysis-reflection"), "### Step 0:")
        assert sorted(set(_LINK.findall(step_0))) == [
            "references/design-reflection.md",
            "references/theme-reflection.md",
        ]

    @pytest.mark.parametrize(
        "path",
        sorted((REFLECTION / "references").glob("*.md")),
        ids=lambda p: p.name,
    )
    def test_every_reference_is_at_most_400_lines(self, path: Path) -> None:
        """AC 2, AC 3: also the ones read later, so none grows unseen."""
        assert _lines(path) <= REFERENCE_LIMIT

    @pytest.mark.parametrize("heading", STEP_HEADINGS)
    def test_every_step_keeps_its_heading_and_is_written_once(
        self, heading: str
    ) -> None:
        """AC 4: a pointer may repeat the heading of the step it moved, one file holds it."""
        pointers = {
            (REFLECTION / pointing, prefix)
            for skill, name, pointing, prefix in MOVED
            if skill == "analysis-reflection"
            and heading in _reference(skill, name).splitlines()
        }
        files = [
            REFLECTION / "SKILL.md",
            *sorted((REFLECTION / "references").glob("*.md")),
        ]
        holders = [
            path.name
            for path in files
            if heading in path.read_text(encoding="utf-8").splitlines()
            and not any(
                path == where and heading.startswith(prefix)
                for where, prefix in pointers
            )
        ]
        assert len(holders) == 1, holders


class TestEachStageOfTheThemeReflectionHasItsFile:
    """US-10 of Epic 38: the dialogue agent reads the steps of the stage it is in."""

    @pytest.mark.parametrize(
        ("name", "heading"),
        [("theme-reflection.md", "### Step T1: "), *THEME_STAGE_ORDER],
    )
    def test_the_part_is_held_by_the_file_of_its_stage(
        self, name: str, heading: str
    ) -> None:
        """AC 1."""
        reference = _reference("analysis-reflection", name)
        assert section(reference, heading) == reflection_section(heading)

    def test_the_start_of_the_theme_route_gives_the_parts_in_their_order(self) -> None:
        """AC 1: the files are not read in the order of the parts, so the order is said."""
        start = _reference("analysis-reflection", "theme-reflection.md")
        order = re.findall(
            r"^(#{3,4} .+)\n\nRead \[[^]]+\]\((theme-[a-z]+\.md)\)", start, re.MULTILINE
        )
        assert [
            (name, heading[: len(h)])
            for (heading, name), (_, h) in zip(order, THEME_STAGE_ORDER, strict=True)
        ] == THEME_STAGE_ORDER

    @pytest.mark.parametrize(
        ("name", "said"),
        [
            ("theme-reflection.md", "After each part, come back here for the next one"),
            ("theme-draft.md", "go back to the theme reflection for what comes next"),
            ("theme-ask.md", "go back to the theme reflection for what comes next"),
        ],
    )
    def test_a_file_with_two_parts_sends_back_to_the_order(
        self, name: str, said: str
    ) -> None:
        """AC 3: read straight on, the file would skip the part between its two."""
        assert said in unwrap(_reference("analysis-reflection", name))

    def test_the_entry_points_to_the_first_file_of_each_route_only(self) -> None:
        """AC 2: the files of the later stages are read when the stage is reached."""
        entry = _read_skill("analysis-reflection")
        assert {t for t in _LINK.findall(entry) if t.startswith("references/")} == {
            "references/design-reflection.md",
            "references/theme-reflection.md",
        }
