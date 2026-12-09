"""The report says what was decided when delegated (Epic 39, Story #394).

US-3 AC 2 and AC 3: the report reads the mark ``delegated`` and says the record
was decided by the agent the analyst delegated to, in the words of the page.
A theme without marks gives the report it gave before.
Synthetic data (``tests._strength_tree``).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from insight_blueprint.models.tree import Strength
from skills._shared import tree_io
from skills._shared.delegated_words import (
    DELEGATED_MARK,
    DELEGATED_WORD,
    JUDGMENTS_HEADING,
    REPORT_JUDGMENTS_LEAD,
)
from skills._shared.tree_read import load_tree_model
from tests import _strength_tree as gym
from tests.tree_io import _delegated_theme as theme


@pytest.fixture(scope="module")
def marked(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return theme.build(tmp_path_factory.mktemp("marked") / ".insight", delegated=True)


@pytest.fixture(scope="module")
def unmarked(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return theme.build(
        tmp_path_factory.mktemp("unmarked") / ".insight", delegated=False
    )


def _report(base: Path) -> dict:
    result = tree_io.report(gym.THEME, base_dir=base)
    assert result["written"], result
    return result


def _text(base: Path) -> str:
    return Path(_report(base)["path"]).read_text("utf-8")


def _delegated_stated(base: Path) -> list[dict[str, str]]:
    answer = load_tree_model(gym.THEME, base).root().current_answer()
    assert answer is not None
    return [
        {"text": s.text, "delegated": s.delegated}
        for s in answer.statements
        if s.strength is Strength.stated and s.delegated
    ]


def _body(base: Path) -> str:
    return _text(base).split("## Appendix", 1)[0]


def _appendix(base: Path) -> str:
    return _text(base).split("## Appendix", 1)[1]


class TestTheMarksStayInTheAppendix:
    """The human chose it on the sample: the report goes to the customer."""

    def test_the_body_holds_no_mark(self, marked: Path) -> None:
        body = _body(marked)

        assert DELEGATED_WORD not in body
        for statement in _delegated_stated(marked):
            assert f"{statement['text']}（言える）" in body
        assert f"理由: {theme.NEXT_REASON}" in body

    def test_the_appendix_row_of_a_delegated_conclusion_holds_the_mark(
        self, marked: Path
    ) -> None:
        assert f"{theme.CONCLUSION}{DELEGATED_MARK}" in _appendix(marked)

    def test_the_appendix_lists_each_judgment_with_its_reason(
        self, marked: Path
    ) -> None:
        appendix = _appendix(marked)

        assert f"### {JUDGMENTS_HEADING}" in appendix
        assert REPORT_JUDGMENTS_LEAD in appendix
        for judgment_id in ("GYM-J01", "GYM-J02", "GYM-J03", "GYM-J04"):
            assert judgment_id in appendix
        assert "各文をどこまで言うか決める" in appendix


class TestTheReportNamesTheStatedSentencesChosenWhenDelegated:
    """AC 4: the code lists them, so the gate before sending never counts them."""

    def test_the_result_lists_each_delegated_stated_sentence(
        self, marked: Path
    ) -> None:
        assert _report(marked)["delegated_stated"] == _delegated_stated(marked)

    def test_a_theme_without_marks_lists_none(self, unmarked: Path) -> None:
        assert _report(unmarked)["delegated_stated"] == []


class TestAThemeWithoutMarksIsAsBefore:
    def test_the_report_says_nothing_of_a_delegated_judgment(
        self, unmarked: Path
    ) -> None:
        assert DELEGATED_WORD not in _text(unmarked)
