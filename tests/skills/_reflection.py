"""Readers for the parts of /analysis-reflection that several structure tests check.

SKILL.md only routes (Story 37.1). The reflection on one design (Steps 1 to 5) lives in
``references/design-reflection.md``. The theme reflection starts in
``references/theme-reflection.md``, which holds Step T1 and the order of the other steps,
and each later stage lives in a file of its own (Story 38.1): ``theme-draft.md``,
``theme-ask.md``, ``theme-write.md``, ``theme-present.md`` and ``theme-decide.md``.
"""

from __future__ import annotations

from tests.skills._skill_text import skill_section, skill_text
from tests.skills.test_skill_structure import _read_skill


def reflection() -> str:
    """The SKILL.md of /analysis-reflection, without its reference files."""
    return _read_skill("analysis-reflection")


def reflection_all() -> str:
    """The SKILL.md of /analysis-reflection and its reference files."""
    return skill_text("analysis-reflection")


def reflection_section(heading: str) -> str:
    """The body under a heading of /analysis-reflection, from the file that holds it."""
    return skill_section("analysis-reflection", heading)


def before_writing() -> str:
    """Step T3 after the view and up to the writing: the checked draft and the question.

    The draft lives in ``theme-draft.md`` and the question in ``theme-ask.md``.
    """
    return reflection_section(
        "#### Before writing: results no answer above rests on"
    ) + reflection_section("#### Before writing: the question")
