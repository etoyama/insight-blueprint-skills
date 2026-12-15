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
    JUDGMENTS_ANCHOR,
    JUDGMENTS_HEADING,
    NONE_HELD,
    NOTE_JUDGMENTS_POINTER,
    NOTHING_FOUND,
)
from skills._shared.tree_read import load_tree_model
from skills._shared.tree_words import reflection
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
        assert f'href="#{JUDGMENTS_ANCHOR}"' in _section(page, "note-GYM-H01")
        assert f'id="{JUDGMENTS_ANCHOR}"' in page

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


HOLE = "1文目は、引いた結果の期間より広い"


def _copied(marked: Path, tmp_path: Path) -> Path:
    import shutil

    base = tmp_path / ".insight"
    shutil.copytree(marked, base)
    return base


def _edit_record(base: Path, edit) -> None:
    """Change the delegation record as a reader would find it (the hook stops this by hand)."""
    path = base / "themes" / f"{gym.THEME}_delegation.yaml"
    record = yaml.safe_load(path.read_text("utf-8"))
    edit(record["scopes"][-1]["judgments"])
    path.write_text(yaml.safe_dump(record, allow_unicode=True), "utf-8")


def _hole_in_the_strength(judgments: list[dict]) -> None:
    (strength,) = [j for j in judgments if j["gate"] == "strength"]
    strength["checks"][0]["points"] = [{"text": HOLE}]


def _handed_over(judgments: list[dict]) -> None:
    judgments.append(
        {
            "id": "GYM-J05",
            "gate": "handover_check",
            "targets": ["GYM-H03"],
            "reason": {
                "problem": "GYM-H03 を任せるか",
                "options": ["任せる", "残す"],
                "deciding_criterion": "レビューが分母・粒度・主指標に触れなかった",
            },
            "created_at": "2026-12-08T10:00:00+09:00",
            "checks": [
                {
                    "kind": "design_review",
                    "target": "GYM-H03",
                    "points": [{"text": "図の縦軸に単位が無い", "touches": []}],
                }
            ],
        }
    )


def _read_first(page: str) -> str:
    """The part of the section the analyst reads first: everything before the fold."""
    return _section(page, "judgments").split("<details", 1)[0]


def _folded(page: str) -> str:
    found = re.search(r"<details.*?</details>", _section(page, "judgments"), re.S)
    assert found, "nothing folded"
    return found[0]


class TestOnlyTheJudgmentsHeldBackAreReadFirst:
    """US-5 AC 3: a judgment whose checks passed is folded on return."""

    def test_judgments_whose_checks_passed_are_folded(self, marked: Path) -> None:
        page = _page(marked)

        # GYM-J02 set GYM-H02 aside: it is read first (TestASetAsideIsReadFirst).
        for judgment_id in ("GYM-J01", "GYM-J03", "GYM-J04"):
            assert judgment_id in _folded(page)
            assert judgment_id not in _read_first(page)

    def test_without_a_judgment_held_or_set_aside_it_says_none_is(
        self, marked: Path, tmp_path: Path
    ) -> None:
        base = _copied(marked, tmp_path)
        _edit_record(base, _settled_later)

        assert NONE_HELD in _read_first(_page(base))

    def test_a_judgment_whose_hunt_found_a_hole_is_read_first(
        self, marked: Path, tmp_path: Path
    ) -> None:
        base = _copied(marked, tmp_path)
        _edit_record(base, _hole_in_the_strength)

        page = _page(base)

        assert "GYM-J03" in _read_first(page)
        assert HOLE in _read_first(page)
        assert "GYM-J03" not in _folded(page)
        assert NONE_HELD not in page

    def test_a_judgment_without_a_check_is_folded(self, marked: Path) -> None:
        """Nothing checked the next node, so nothing held it back."""
        assert "GYM-J04" in _folded(_page(marked))

    def test_a_mark_whose_judgment_was_removed_is_read_first(
        self, marked: Path, tmp_path: Path
    ) -> None:
        base = _copied(marked, tmp_path)
        _edit_record(
            base, lambda js: js.remove(next(j for j in js if j["id"] == "GYM-J04"))
        )

        assert "GYM-J04" in _read_first(_page(base))

    def test_a_hunt_that_found_nothing_says_so(self, marked: Path) -> None:
        """US-5 AC 2: the record keeps an empty list; the page says it found none."""
        assert NOTHING_FOUND in _folded(_page(marked))

    def test_the_section_is_read_before_the_tree(self, marked: Path) -> None:
        page = _page(marked)

        assert page.index('id="next-question"') < page.index('id="judgments"')
        assert page.index('id="judgments"') < page.index('id="decisions"')


class TestADesignHandedOverOnADelegatedJudgmentIsReadFirst:
    """US-5 AC 4: the analyst has not read its denominator or grain."""

    def test_it_is_read_first_though_its_review_passed(
        self, marked: Path, tmp_path: Path
    ) -> None:
        base = _copied(marked, tmp_path)
        _edit_record(base, _handed_over)

        first = _read_first(_page(base))

        assert "GYM-J05" in first
        assert "図の縦軸に単位が無い" in first


def _settled_later(judgments: list[dict]) -> None:
    """GYM-J02 found a point on the denominator; GYM-J06 judged GYM-H02 again and passed."""
    (ending,) = [j for j in judgments if j["id"] == "GYM-J02"]
    ending["checks"][0]["points"] = [{"text": "分母が違う", "touches": ["denominator"]}]
    judgments.append(
        ending
        | {
            "id": "GYM-J06",
            "checks": [{"kind": "result_review", "target": "GYM-H02", "points": []}],
        }
    )


class TestASetAsideIsReadFirst:
    """Epic 41 US-2 AC 6, ADR-0089 5: an analysis set aside on a judgment is not missed on return.

    The judgment is read from the record: the one a delegated not used yet of
    the journal names, whatever its reason and whether its review passed.
    """

    def test_the_judgment_that_set_an_analysis_aside_is_read_first(
        self, marked: Path
    ) -> None:
        page = _page(marked)

        assert "GYM-J02" in _read_first(page)
        assert "GYM-J02" not in _folded(page)

    def test_a_later_ending_of_the_same_analysis_folds_it(
        self, marked: Path, tmp_path: Path
    ) -> None:
        base = _copied(marked, tmp_path)

        def ended_again(judgments: list[dict]) -> None:
            (ending,) = [j for j in judgments if j["id"] == "GYM-J02"]
            judgments.append(ending | {"id": "GYM-J06"})

        _edit_record(base, ended_again)

        page = _page(base)
        assert "GYM-J02" in _folded(page)
        assert "GYM-J02" not in _read_first(page)

    def test_a_later_ending_of_another_target_of_a_bundle_folds_nothing(
        self, marked: Path, tmp_path: Path
    ) -> None:
        """A bundle sets GYM-H02 aside; a later judgment ends GYM-H01 alone."""
        base = _copied(marked, tmp_path)

        def ended_the_other(judgments: list[dict]) -> None:
            (ending,) = [j for j in judgments if j["id"] == "GYM-J02"]
            ending["targets"] = ["GYM-H01", "GYM-H02"]
            checks = [c | {"target": "GYM-H01"} for c in ending["checks"]]
            judgments.append(
                ending | {"id": "GYM-J06", "targets": ["GYM-H01"], "checks": checks}
            )

        _edit_record(base, ended_the_other)

        page = _page(base)
        assert "GYM-J02" in _read_first(page)
        assert "GYM-J02" not in _folded(page)

    def test_an_analysis_the_analyst_set_aside_reads_nothing_first(
        self, unmarked: Path
    ) -> None:
        assert 'id="judgments"' not in _page(unmarked)

    def test_the_lead_says_a_set_aside_is_read_first(self, marked: Path) -> None:
        assert "任されて「まだ使わない」にした判断" in _read_first(_page(marked))


class TestTheSectionSaysReviewNotCheck:
    """Epic 41, Story 41.9: 「数の確かめ」 is an item of the check of the computation.

    The same page shows it in the analysis notes, so the section of the
    judgments calls what an agent that did not write it found a review.
    """

    def test_no_word_of_the_section_is_a_check(
        self, marked: Path, tmp_path: Path
    ) -> None:
        base = _copied(marked, tmp_path)
        _edit_record(base, _hole_in_the_strength)

        section = _section(_page(base), "judgments")

        assert "確かめ" not in section
        assert "レビュー" in section


class TestWhatALaterJudgmentSettledIsFolded:
    """Review of Story 39.6: the rows read first do not pile up as rounds go on."""

    def test_a_held_judgment_a_later_one_passed_is_folded(
        self, marked: Path, tmp_path: Path
    ) -> None:
        base = _copied(marked, tmp_path)
        _edit_record(base, _settled_later)

        page = _page(base)

        assert "GYM-J02" in _folded(page)
        assert "GYM-J02" not in _read_first(page)

    def test_a_held_judgment_comes_before_a_hand_over_that_passed(
        self, marked: Path, tmp_path: Path
    ) -> None:
        base = _copied(marked, tmp_path)

        def hand_over_first(judgments: list[dict]) -> None:
            _handed_over(judgments)
            judgments.insert(0, judgments.pop())
            _hole_in_the_strength(judgments)

        _edit_record(base, hand_over_first)

        first = _read_first(_page(base))

        assert first.index("GYM-J03") < first.index("GYM-J05")

    def test_the_round_of_a_hunt_is_said_as_its_judgment_says_it(
        self, marked: Path, tmp_path: Path
    ) -> None:
        base = _copied(marked, tmp_path)
        _edit_record(base, _hole_in_the_strength)

        assert f"穴探し {reflection(2)}（通らなかった）" in _read_first(_page(base))
