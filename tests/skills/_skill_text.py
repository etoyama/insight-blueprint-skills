"""Read a skill's prose where it is written: its SKILL.md or one of its reference files.

A long part of a SKILL.md that only some rounds need lives in ``references/`` (Epic 36,
US-7). A structure test asks for a heading and gets the body under it from the file that
holds it, so the test checks the moved sentences and never the pointer left in the body.
"""

from __future__ import annotations

from pathlib import Path

from tests.skills._markdown import section
from tests.skills.test_skill_structure import SKILLS_DIR, _read_skill


def references(skill: str) -> list[Path]:
    return sorted((SKILLS_DIR / skill / "references").glob("*.md"))


def skill_text(skill: str) -> str:
    """The SKILL.md and its reference files, for a check that holds the whole skill."""
    return "\n".join(
        [_read_skill(skill)]
        + [p.read_text(encoding="utf-8") for p in references(skill)]
    )


# (skill, reference file, the file that points to it, the heading of the pointer)
MOVED = [
    ("analysis-auto", "handover.md", "SKILL.md", "### Step 3H:"),
    ("analysis-auto", "execution-brief.md", "SKILL.md", "### Step 3H:"),
    # Step 0 routes a design and a theme, each to its reference, from inside its own text.
    ("analysis-reflection", "design-reflection.md", "SKILL.md", "### Step 0:"),
    ("analysis-reflection", "theme-reflection.md", "SKILL.md", "### Step 0:"),
    (
        "analysis-reflection",
        "computation-check.md",
        "references/design-reflection.md",
        "### Step 2:",
    ),
    # Step 3 asks the three questions; it left design-reflection.md at its limit (#366).
    (
        "analysis-reflection",
        "design-ask.md",
        "references/design-reflection.md",
        "### Step 3:",
    ),
    # Step T3 keeps its heading in theme-reflection.md, which gives the order of its parts.
    *(
        ("analysis-reflection", name, "references/theme-reflection.md", heading)
        for name, heading in [
            ("theme-draft.md", "### Step T2:"),
            (
                "theme-draft.md",
                "#### Before writing: results no answer above rests on",
            ),
            ("theme-ask.md", "#### Before writing: the question"),
            ("theme-ask.md", "#### Before writing: the reply"),
            ("theme-write.md", "#### Send the answers"),
            ("theme-write.md", "### Step T4:"),
            ("theme-present.md", "### Step T5:"),
            ("theme-decide.md", "### Step T6:"),
            ("theme-decide.md", "### Step T7:"),
        ]
    ),
]

# The references a step points to from inside its own text: the step keeps its heading
# and its words, so its file is no pointer and the reference need not hold the heading.
IN_STEP = {
    ("analysis-auto", "execution-brief.md"),
    ("analysis-reflection", "computation-check.md"),
    ("analysis-reflection", "design-reflection.md"),
    ("analysis-reflection", "theme-reflection.md"),
}


def _heading_line(text: str, heading: str) -> str | None:
    return next(
        (
            line
            for line in text.splitlines()
            if line.startswith("#") and line.startswith(heading)
        ),
        None,
    )


def held_section(
    texts: dict[str, str], pointers: set[tuple[str, str]], heading: str
) -> str:
    """The body under ``heading`` from the one file of ``texts`` that holds the part.

    ``texts`` maps a file of the skill (``SKILL.md``, ``references/x.md``) to its text.
    ``pointers`` are the (file, heading) pairs that hold a pointer to a part moved with
    its heading: such a file is never read, so a part that lost its heading is refused.
    ``heading`` must name one heading line: ``### Step 3`` would match both
    ``### Step 3:`` and ``### Step 3H:``.
    """
    lines = {
        file: line
        for file, text in texts.items()
        if (line := _heading_line(text, heading))
    }
    assert len(set(lines.values())) <= 1, (
        f"{heading!r} names several headings: {sorted(set(lines.values()))}"
    )
    assert lines, f"no heading starts with {heading!r}"
    parts = [
        file
        for file, line in lines.items()
        if not any(
            file == where and line.startswith(prefix) for where, prefix in pointers
        )
    ]
    assert parts, f"only its pointer holds {heading!r}: {sorted(lines)}"
    assert len(parts) == 1, f"{heading!r} is held by several files: {sorted(parts)}"
    return section(texts[parts[0]], heading)


def skill_section(skill: str, heading: str) -> str:
    """The body under ``heading``, read from the file of the skill that holds the part.

    A moved part leaves its heading with a pointer under it, in SKILL.md or in another
    reference (Story 37.1). ``MOVED`` names those pointers, so the part is read from the
    other file, however long the pointer is.
    """
    texts = {
        f"references/{p.name}": p.read_text(encoding="utf-8") for p in references(skill)
    }
    texts["SKILL.md"] = _read_skill(skill)
    pointers = {
        (pointing, prefix)
        for s, name, pointing, prefix in MOVED
        if s == skill and (s, name) not in IN_STEP
    }
    return held_section(texts, pointers, heading)
