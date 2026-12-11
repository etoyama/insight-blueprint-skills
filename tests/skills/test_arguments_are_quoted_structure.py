"""A skill reads its arguments as quoted text, never as a value inside a sentence (#237, F03).

Claude Code replaces `$ARGUMENTS` with what the analyst typed after the command, so
"use `$ARGUMENTS` as `theme_id`" becomes "use `FRN で探索の分析設計を作りたい` as
`theme_id`". The skill states the arguments once, as a labelled line that stays
readable with any text in it, and the sentences after it pick the id out of that text.
"""

import re

from tests.skills.test_skill_structure import SKILLS_DIR

# The one form a skill may write the variable in: a label, the variable in code
# quotes, and a note that it can be empty.
QUOTED = "The skill's arguments: `$ARGUMENTS` (may be empty)."

# analysis-auto never writes the variable; test_auto_walk_structure guards that.
SKILL_FILES = sorted(SKILLS_DIR.glob("*/SKILL.md"))


def _unquoted_uses(text: str) -> list[str]:
    return [
        line.strip()
        for line in text.splitlines()
        if "$ARGUMENTS" in line and QUOTED not in line
    ]


def test_every_use_of_the_arguments_is_the_quoted_line() -> None:
    found = {
        p.parent.name: uses
        for p in SKILL_FILES
        if (uses := _unquoted_uses(p.read_text(encoding="utf-8")))
    }
    assert found == {}


def test_a_skill_that_reads_its_arguments_states_them_once() -> None:
    counts = {
        p.parent.name: p.read_text(encoding="utf-8").count("$ARGUMENTS")
        for p in SKILL_FILES
    }
    assert {name: n for name, n in counts.items() if n > 1} == {}
    assert {name for name, n in counts.items() if n == 1} == {
        "analysis-design",
        "analysis-framing",
        "analysis-journal",
        "analysis-review",
        "analysis-revision",
        "analysis-notebook",
        "catalog-register",
        "rq-problematization",
    }


def test_the_check_catches_a_substituted_sentence_and_passes_the_quoted_line() -> None:
    assert _unquoted_uses("If the user passed `$ARGUMENTS`, use it as `theme_id`.")
    assert not _unquoted_uses(f"{QUOTED} If they contain a theme id, use it.")


def test_the_substituted_line_still_reads_as_a_sentence() -> None:
    said = QUOTED.replace("$ARGUMENTS", "FRN で探索の分析設計を作りたい")
    assert re.fullmatch(r"The skill's arguments: `[^`]+` \(may be empty\)\.", said)


def _paragraph_after_the_quoted_line(text: str) -> str:
    start = text.index(QUOTED)
    end = text.find("\n\n", start)
    return text[start:end].lower()


def test_analysis_design_asks_for_the_theme_id_when_the_arguments_do_not_name_one() -> (
    None
):
    # theme_id defaults to "DEFAULT" in design_io, so a skill that cannot pick one
    # word out of the arguments would silently create DEFAULT-H01 (or EDA-H01 from
    # "EDA の FRN"). With no candidate or with two or more, the skill must ask.
    said = _paragraph_after_the_quoted_line(
        (SKILLS_DIR / "analysis-design" / "SKILL.md").read_text(encoding="utf-8")
    )
    assert re.search(r"\bno word\b|\bnone\b|\bno candidate\b", said)
    assert re.search(r"\btwo or more\b|\b2\+|\bmore than one\b", said)
    assert re.search(r"\bask\b", said)
    assert "default" in said
