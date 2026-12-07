"""An analysis not used yet, as the walk, the progress and the pages read it (Story 38.3).

US-3 AC 3: the walk does not wait for it, and its question is not analyzed.
US-3 AC 4: the tree page, the analysis note and the position say the stage
from one reading, with the reason.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from insight_blueprint.models.analysis_stage import AnalysisStage
from insight_blueprint.models.tree import Progress
from skills._shared import design_io, design_journal, tree_io
from skills._shared.tree_words import NOT_USED_REASON, STAGE_WORDS, note_stage_line
from tests._stages import NOT_USED_WHY
from tests._tree_page import branch_cards, card_text, parse
from tests.tree_io._support import _add, _design, _finish, _rendered

WORD = STAGE_WORDS[AnalysisStage.not_used_yet][0]


def _with_result(base: Path, node_id: str) -> str:
    design_id = _design(base)
    tree_io.link_design("LIB", node_id, design_id, base_dir=base)
    design_io.transition_status(design_id, "analyzing", base_dir=base)
    design_journal.append_journal_events(
        design_id, [{"type": "observe", "content": "seen"}], base
    )
    return design_id


@pytest.fixture
def round_of_two(tree: Path) -> tuple[Path, str, str]:
    """LIB-Q02 and LIB-Q03 handed over together, each with a result on record."""
    for question in ("予約者の待ち", "曜日ごとの通知時刻"):
        _add(tree, question=question)
    tree_io.decide(
        "LIB",
        kind="start",
        node_id="LIB-Q02",
        with_node_ids=["LIB-Q03"],
        reason="互いの結果を待たない",
        base_dir=tree,
    )
    return tree, _with_result(tree, "LIB-Q02"), _with_result(tree, "LIB-Q03")


class TestTheWalk:
    def test_a_round_ends_with_an_analysis_not_used_yet(
        self, round_of_two: tuple[Path, str, str]
    ) -> None:
        base, used, set_aside = round_of_two
        _finish(base, used)
        design_journal.not_used_yet(set_aside, NOT_USED_WHY, base)

        position = tree_io.position("LIB", base_dir=base)

        assert position["state"] == "concluded"

    def test_the_position_names_its_stage(
        self, round_of_two: tuple[Path, str, str]
    ) -> None:
        base, used, set_aside = round_of_two
        _finish(base, used)
        design_journal.not_used_yet(set_aside, NOT_USED_WHY, base)

        position = tree_io.position("LIB", base_dir=base)

        stages = {
            d["design_id"]: d["stage"] for n in position["nodes"] for d in n["designs"]
        }
        assert stages == {used: "finished", set_aside: "not_used_yet"}

    def test_the_walk_still_waits_for_the_other_analysis(
        self, round_of_two: tuple[Path, str, str]
    ) -> None:
        base, waiting, set_aside = round_of_two
        design_journal.not_used_yet(set_aside, NOT_USED_WHY, base)

        position = tree_io.position("LIB", base_dir=base)

        assert (position["state"], position["design_ids"]) == ("in_progress", [waiting])

    def test_a_result_added_later_holds_the_walk_again(
        self, round_of_two: tuple[Path, str, str]
    ) -> None:
        base, used, set_aside = round_of_two
        _finish(base, used)
        design_journal.not_used_yet(set_aside, NOT_USED_WHY, base)
        design_journal.append_journal_events(
            set_aside, [{"type": "observe", "content": "季節ごとに数えた"}], base
        )

        position = tree_io.position("LIB", base_dir=base)

        assert (position["state"], position["design_ids"]) == (
            "in_progress",
            [set_aside],
        )

    def test_the_next_decision_is_taken(
        self, round_of_two: tuple[Path, str, str]
    ) -> None:
        base, used, set_aside = round_of_two
        _finish(base, used)
        design_journal.not_used_yet(set_aside, NOT_USED_WHY, base)

        tree_io.decide(
            "LIB", kind="deepen", node_id="LIB-Q02", reason="もう一本", base_dir=base
        )

        assert tree_io.position("LIB", base_dir=base)["state"] == "not_started"


class TestTheProgressOfItsQuestion:
    def test_the_question_is_not_analyzed(
        self, round_of_two: tuple[Path, str, str]
    ) -> None:
        base, used, set_aside = round_of_two
        _finish(base, used)
        design_journal.not_used_yet(set_aside, NOT_USED_WHY, base)

        progress = tree_io.progress("LIB", base_dir=base)

        assert progress["LIB-Q02"]["progress"] == Progress.analyzed
        assert progress["LIB-Q03"]["progress"] == Progress.investigating


class TestThePages:
    @pytest.fixture
    def html(self, round_of_two: tuple[Path, str, str]) -> str:
        base, _, set_aside = round_of_two
        design_journal.not_used_yet(set_aside, NOT_USED_WHY, base)
        return _rendered(base)

    def test_the_card_says_the_stage_and_the_reason(self, html: str) -> None:
        (card,) = branch_cards(parse(html), "LIB-Q03")

        assert WORD in card_text(card)
        assert f"{NOT_USED_REASON}: {NOT_USED_WHY}" in card_text(card)

    def test_the_card_of_another_analysis_carries_no_such_reason(
        self, html: str
    ) -> None:
        (card,) = branch_cards(parse(html), "LIB-Q02")

        assert NOT_USED_REASON not in card_text(card)

    def test_the_note_says_the_stage_and_the_reason_under_the_status(
        self, html: str
    ) -> None:
        line = note_stage_line(AnalysisStage.not_used_yet, NOT_USED_WHY)

        assert line == f"段階: {WORD}（{NOT_USED_WHY}）"
        assert html.count(f"<p>状態: 分析中（analyzing）</p><p>{line}</p>") == 1

    def test_the_page_explains_the_word_and_what_goes_with_it(self, html: str) -> None:
        assert STAGE_WORDS[AnalysisStage.not_used_yet][1] in html
        assert f"分析には「{NOT_USED_REASON}」を" in html


def test_a_reason_with_markup_is_shown_as_text(
    round_of_two: tuple[Path, str, str],
) -> None:
    base, _, set_aside = round_of_two
    design_journal.not_used_yet(set_aside, "<script>x</script>", base)

    html = _rendered(base)

    assert "<script>x</script>" not in html
    assert f"{NOT_USED_REASON}: &lt;script&gt;x&lt;/script&gt;" in html
    assert "（&lt;script&gt;x&lt;/script&gt;）</p>" in html
