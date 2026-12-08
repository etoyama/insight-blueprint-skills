"""Every reader still reads a theme whose records hold the marks (Epic 39, Story #392).

Every reader loads a journal event, a statement of the subject and a decision
that hold ``delegated``. The page and the report say the mark in the words of
``delegated_words`` (Story 39.4), never the field name. Synthetic data
(``tests._strength_tree``).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import design_io, design_journal, proposal_io, tree_io
from skills._shared.delegated_words import DELEGATED_MARK
from skills._shared.delegation_io import delegate, judge
from skills._shared.tree_check import check_marks
from skills._shared.tree_read import load_tree_model
from tests import _strength_tree as gym
from tests.tree_io._support import ALL_GATES, passing_checks
from tests.tree_io.test_confirm_delegated import CHOICES, REASON


def _judge(base: Path, gate: str, target: str) -> str:
    written = judge(
        gym.THEME,
        gate=gate,
        targets=[target],
        reason=REASON,
        checks=passing_checks(gate, [target]),
        base_dir=base,
    )
    return written["id"]


@pytest.fixture(scope="module")
def marked(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """GYM with a delegated conclusion, a delegated round 2 and a delegated decision."""
    base = tmp_path_factory.mktemp("marked") / ".insight"
    gym.build(base)
    tree_io.decide(
        gym.THEME, kind="start", node_id="GYM-Q02", reason="最初に", base_dir=base
    )
    delegate(
        gym.THEME,
        gates=ALL_GATES,
        until={"kind": "rounds", "rounds": 5},
        base_dir=base,
    )
    assert proposal_io.propose(gym.THEME, base_dir=base, **gym.proposal())["written"]
    proposal_io.confirm(
        gym.THEME,
        round=2,
        choices=CHOICES,
        delegated=_judge(base, "strength", "2"),
        base_dir=base,
    )
    design_journal.conclude_delegated(
        "GYM-H01",
        "入会から間もない月の退会が多い",
        delegated=_judge(base, "endings", "GYM-H01"),
        base_dir=base,
    )
    design_journal.not_used_yet(
        "GYM-H02",
        "声をかけた店が少ない",
        base,
        delegated=_judge(base, "endings", "GYM-H02"),
    )
    tree_io.decide(
        gym.THEME,
        kind="return",
        node_id="GYM-Q05",
        reason="休会の制度を見る",
        delegated=_judge(base, "next_question", "GYM-Q05"),
        base_dir=base,
    )
    return base


def test_the_theme_holds_all_three_marks(marked: Path) -> None:
    tree = load_tree_model(gym.THEME, marked)
    answer = tree.root().current_answer()
    assert answer is not None

    assert any(s.delegated for s in answer.statements)
    assert tree.decisions[-1].delegated is not None
    for design_id in ("GYM-H01", "GYM-H02"):
        last = design_journal.journal_events(design_id, marked)[-1]
        assert "delegated" in last["metadata"]
    assert check_marks(tree, marked) == []


def test_the_tree_page_is_rendered(marked: Path) -> None:
    page = Path(tree_io.render(gym.THEME, base_dir=marked)["path"]).read_text("utf-8")

    assert gym.SUBJECT in page
    assert DELEGATED_MARK in page
    assert "delegated" not in page


def test_the_analysis_note_is_rendered(marked: Path) -> None:
    shown = tree_io.render_design("GYM-H01", base_dir=marked)

    assert shown["anchor"]
    assert "入会から間もない月の退会が多い" in Path(shown["path"]).read_text("utf-8")


def test_the_report_is_written(marked: Path) -> None:
    result = tree_io.report(gym.THEME, base_dir=marked)

    assert result["written"], result
    text = Path(result["path"]).read_text("utf-8")
    assert DELEGATED_MARK in text
    assert "delegated" not in text


def test_the_position_of_the_walk_is_read(marked: Path) -> None:
    assert tree_io.position(gym.THEME, base_dir=marked)["state"]


def test_the_changes_are_read(marked: Path) -> None:
    assert tree_io.changes(gym.THEME, base_dir=marked)["analysed_since"] is not None


def test_the_stage_of_a_marked_analysis_is_read(marked: Path) -> None:
    assert design_io.load_design("GYM-H01", marked)["status"] == "analyzing"
    assert design_journal.stage_report("GYM-H02", marked)["stage"] == "not_used_yet"


def test_the_next_proposal_is_written_and_shown_in_the_chat(marked: Path) -> None:
    below = gym.proposal_below_only()
    below["answers"][0]["statements"][0]["text"] = (
        "休会の制度を使う会員は、退会が少ない"
    )
    below["left_out"] = {}
    written = proposal_io.propose(gym.THEME, base_dir=marked, **below)
    assert written["written"], written

    assert tree_io.chat(gym.THEME, base_dir=marked)
