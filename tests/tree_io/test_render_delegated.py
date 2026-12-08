"""The tree page and the analysis notes say what was decided when delegated (Epic 39, Story #394).

US-3 AC 2 and AC 3: the page reads the mark ``delegated`` on a statement, a
decision and a journal event, and says the record was decided by the agent the
analyst delegated to. The code decides it from the mark; a theme without marks
gives the page it gave before. Synthetic data (``tests._strength_tree``).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from insight_blueprint.models.tree import Strength
from skills._shared import tree_io
from skills._shared.delegated_words import (
    DELEGATED_MARK,
    DELEGATED_WORD,
    JUDGMENTS_HEADING,
    NOTE_JUDGMENTS_POINTER,
)
from skills._shared.tree_read import load_tree_model
from tests import _strength_tree as gym
from tests.tree_io import _delegated_theme as theme

JUDGMENTS = ("GYM-J01", "GYM-J02", "GYM-J03", "GYM-J04")


@pytest.fixture(scope="module")
def marked(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return theme.build(tmp_path_factory.mktemp("marked") / ".insight", delegated=True)


@pytest.fixture(scope="module")
def unmarked(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return theme.build(
        tmp_path_factory.mktemp("unmarked") / ".insight", delegated=False
    )


def _page(base: Path, *, upload: bool = False) -> str:
    return Path(
        tree_io.render(gym.THEME, base_dir=base, upload=upload)["path"]
    ).read_text("utf-8")


def theme_stated(base: Path) -> list[str]:
    answer = load_tree_model(gym.THEME, base).root().current_answer()
    assert answer is not None
    return [
        s.text
        for s in answer.statements
        if s.strength is Strength.stated and s.delegated
    ]


def theme_unstrengthened(base: Path) -> list[str]:
    answer = load_tree_model(gym.THEME, base).root().current_answer()
    assert answer is not None
    found = [s.text for s in answer.statements if s.strength is None and s.delegated]
    assert found
    return found


def _strength_screens(page: str) -> str:
    """Every screen where the analyst chooses how far to say: their marks stay."""
    return "".join(
        re.findall(
            r'<section[^>]* class="[^"]*strength[^"]*"[^>]*>.*?</section>', page, re.S
        )
    )


def _section(page: str, section_id: str) -> str:
    found = re.search(rf'<section[^>]* id="{section_id}">.*?</section>', page, re.S)
    assert found, f"no section {section_id}"
    return found[0]


class TestTheMarksAreSaidOnThePage:
    def test_a_delegated_stated_sentence_says_the_strength_and_the_mark(
        self, marked: Path
    ) -> None:
        answer = load_tree_model(gym.THEME, marked).root().current_answer()
        assert answer is not None
        stated = [
            s
            for s in answer.statements
            if s.strength is Strength.stated and s.delegated
        ]
        assert stated

        page = _page(marked)

        for statement in stated:
            assert f"{statement.text}（言える）{DELEGATED_MARK}" in page

    def test_a_delegated_decision_holds_the_mark(self, marked: Path) -> None:
        decisions = _section(_page(marked), "decisions")
        (last,) = [
            line for line in decisions.split("<li>") if theme.NEXT_REASON in line
        ]

        assert DELEGATED_MARK in last

    def test_a_decision_of_the_analyst_holds_no_mark(self, marked: Path) -> None:
        decisions = _section(_page(marked), "decisions")
        (first,) = [line for line in decisions.split("<li>") if "最初に" in line]

        assert DELEGATED_MARK not in first

    def test_a_result_not_used_yet_when_delegated_holds_the_mark(
        self, marked: Path
    ) -> None:
        assert f"{theme.NOT_USED}{DELEGATED_MARK}" in _page(marked)

    def test_a_delegated_conclusion_holds_the_mark_in_the_note(
        self, marked: Path
    ) -> None:
        assert f"{theme.CONCLUSION}{DELEGATED_MARK}" in _page(marked)


class TestTheReasonsAreListedOnce:
    def test_the_page_lists_every_judgment_with_its_reason(self, marked: Path) -> None:
        listed = _section(_page(marked), "judgments")

        for judgment_id in JUDGMENTS:
            assert judgment_id in listed
        assert "各文をどこまで言うか決める" in listed
        assert "次に調べる論点: GYM-Q05" in listed

    def test_a_note_holds_no_list_of_its_own_and_points_to_the_page(
        self, marked: Path
    ) -> None:
        page = _page(marked)

        assert page.count(f">{JUDGMENTS_HEADING}<") == 1
        assert NOTE_JUDGMENTS_POINTER in _section(page, "note-GYM-H01")
        assert 'href="#judgments"' in _section(page, "note-GYM-H01")

    def test_a_note_without_marks_points_nowhere(self, marked: Path) -> None:
        assert NOTE_JUDGMENTS_POINTER not in _section(_page(marked), "note-GYM-H03")

    def test_a_mark_whose_judgment_was_removed_says_so(
        self, marked: Path, tmp_path: Path
    ) -> None:
        import shutil

        base = tmp_path / ".insight"
        shutil.copytree(marked, base)
        path = base / "themes" / f"{gym.THEME}_delegation.yaml"
        record = yaml.safe_load(path.read_text("utf-8"))
        record["scopes"][-1]["judgments"] = [
            j for j in record["scopes"][-1]["judgments"] if j["id"] != "GYM-J04"
        ]
        path.write_text(yaml.safe_dump(record, allow_unicode=True), "utf-8")

        listed = _section(_page(base), "judgments")

        assert "GYM-J04" in listed
        assert "この判断の理由は残っていない" in listed


class TestTheUploadedPageSaysTheSame:
    def test_the_uploaded_page_holds_the_marks_and_the_reasons(
        self, marked: Path
    ) -> None:
        page = _page(marked, upload=True)

        assert f"{theme.NOT_USED}{DELEGATED_MARK}" in page
        assert "GYM-J04" in _section(page, "judgments")


class TestAThemeWithoutMarksIsAsBefore:
    def test_the_page_says_nothing_of_a_delegated_judgment(
        self, unmarked: Path
    ) -> None:
        assert DELEGATED_WORD not in _page(unmarked)
        assert DELEGATED_WORD not in _page(unmarked, upload=True)


class TestTheMarkIsSaidWhereTheRecordFirstAppears:
    """The human chose it on the sample: a mark on every repeat was too many."""

    def test_a_stated_sentence_holds_the_mark_once_outside_the_strength_screen(
        self, marked: Path
    ) -> None:
        page = _page(marked)
        stated = theme_stated(marked)

        for text in stated:
            said = f"{text}（言える）{DELEGATED_MARK}"
            assert said in _section(page, "subject-answer")
            assert page.count(said) == 1 + _strength_screens(page).count(said)

    def test_the_quote_of_a_delegated_conclusion_holds_no_mark(
        self, marked: Path
    ) -> None:
        page = _page(marked)

        assert f"{theme.CONCLUSION}{DELEGATED_MARK}</blockquote>" not in page
        assert f"{theme.CONCLUSION}</blockquote>" in _section(page, "decisions")

    def test_the_journal_of_the_note_repeats_the_conclusion_without_the_mark(
        self, marked: Path
    ) -> None:
        page = _page(marked)

        assert f"{theme.CONCLUSION}{DELEGATED_MARK}" in _section(
            page, "note-GYM-H01-conclusion"
        )
        assert DELEGATED_MARK not in _section(page, "note-GYM-H01-progress")

    def test_a_sentence_without_strength_holds_no_mark(self, marked: Path) -> None:
        page = _page(marked)

        for text in theme_unstrengthened(marked):
            assert text in page
            assert f"{text}{DELEGATED_MARK}" not in page


class TestTheRenderNamesTheStatedSentencesChosenWhenDelegated:
    """AC 4: ``/tree-upload`` lists them first from what the code returns."""

    @pytest.mark.parametrize("upload", [False, True])
    def test_the_result_lists_each_delegated_stated_sentence(
        self, marked: Path, upload: bool
    ) -> None:
        answer = load_tree_model(gym.THEME, marked).root().current_answer()
        assert answer is not None
        expected = [
            {"text": s.text, "delegated": s.delegated}
            for s in answer.statements
            if s.strength is Strength.stated and s.delegated
        ]
        assert expected

        result = tree_io.render(gym.THEME, base_dir=marked, upload=upload)

        assert result["delegated_stated"] == expected

    def test_a_theme_without_marks_lists_none(self, unmarked: Path) -> None:
        result = tree_io.render(gym.THEME, base_dir=unmarked, upload=True)
        assert result["delegated_stated"] == []


class TestTheChatSaysTheSameWords:
    def test_the_confirmed_answer_in_the_chat_holds_the_mark(
        self, marked: Path, unmarked: Path
    ) -> None:
        import json

        assert DELEGATED_MARK in json.dumps(
            tree_io.chat(gym.THEME, base_dir=marked), ensure_ascii=False
        )
        assert DELEGATED_WORD not in json.dumps(
            tree_io.chat(gym.THEME, base_dir=unmarked), ensure_ascii=False
        )
