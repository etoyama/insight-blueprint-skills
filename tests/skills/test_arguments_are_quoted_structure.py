"""A skill writes `$ARGUMENTS` only inside the quoted sentence, at most once (#237, F03).

Claude Code replaces `$ARGUMENTS` with what the analyst typed after the command, so
"use `$ARGUMENTS` as `theme_id`" becomes "use `FRN で探索の分析設計を作りたい` as
`theme_id`".
"""

from tests.skills.test_skill_structure import SKILLS_DIR

QUOTED = "The skill's arguments: `$ARGUMENTS` (may be empty)."

SKILL_FILES = sorted(SKILLS_DIR.glob("*/SKILL.md"))


def _unquoted_uses(text: str) -> list[str]:
    return [
        line.strip()
        for line in text.splitlines()
        if "$ARGUMENTS" in line and QUOTED not in line
    ]


def test_every_use_of_the_arguments_is_inside_the_quoted_sentence() -> None:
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
    # analysis-auto never writes the variable; test_auto_walk_structure guards that.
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
    assert not _unquoted_uses(
        f"{QUOTED} If the user passed arguments, use them as `theme_id`."
    )
