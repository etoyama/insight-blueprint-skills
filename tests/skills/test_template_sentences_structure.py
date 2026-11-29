"""Structure tests: a sentence of a template is shown as it is written (Epic 37, F13).

In a round on real data the agent reworded the question of the view to the tone the
analyst's own settings ask for: 「書いてください」 became 「書いてほしい」, and the last line
of the question became another sentence. The words the analyst reads are checked by a
human and pinned by tests; a reworded one is neither.
"""

from __future__ import annotations

import re

from tests.skills._markdown import section, unwrap
from tests.skills._reflection import reflection, reflection_section


def _rules() -> str:
    return unwrap(section(reflection(), "## Language Rules"))


def test_the_sentences_the_analyst_reads_are_shown_as_written() -> None:
    assert re.search(
        r"(?i)show them as they are written, filling only the `\{…\}` parts", _rules()
    )
    assert re.search(r"(?i)a template block, 「」 or quotes", _rules())


def test_the_tone_of_the_conversation_does_not_reword_them() -> None:
    assert re.search(
        r"(?i)never reword them to the tone of the conversation or of a CLAUDE\.md:"
        r" that tone is for your own sentences",
        _rules(),
    )


def test_the_theme_reflection_points_to_the_rule_once() -> None:
    head = unwrap(reflection_section("## Theme Reflection"))
    assert re.search(
        r"(?i)the sentences of its templates are shown as written \(Language Rules of"
        r" the SKILL\.md\)",
        head,
    )
