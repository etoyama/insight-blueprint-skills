"""Readers for the parts of /analysis-reflection that several structure tests check.

SKILL.md only routes (Story 37.1). The reflection on one design (Steps 1 to 5) lives in
``references/design-reflection.md``, the theme reflection in ``references/theme-reflection.md``
with its Step T3 in ``references/theme-answers.md`` up to the question before writing, and
the writing and Step T4 in ``references/theme-write.md``.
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
