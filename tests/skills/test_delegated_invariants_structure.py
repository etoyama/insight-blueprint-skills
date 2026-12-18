"""Structure tests: a delegated ending reads the item of the invariants (Epic 41, US-2 AC 6).

A design whose check found a difference in the numbers is never concluded on a
delegated judgment, and never computed again on one: it is set aside, with the
line of the check as its reason, copied as the refusal of
``design_io conclude-delegated`` gives it. An answer that has a design computed
again is written as a ``reflect`` event before the design is handed over again,
so its next run does not take over the run before the fix (ADR-0102 7).
"""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest

from insight_blueprint.models.common import now_jst
from skills._shared import design_run
from tests._runs import record_run
from tests.skills._auto import handover_item_text, handover_part
from tests.skills._markdown import said_together, section, unwrap
from tests.skills._shown import run_shown_design_commands
from tests.skills._skill_text import references

ENDINGS = "#### How an analysis ends"
_BROKE = {
    "layer": "A",
    "kind": "p_value_range",
    "outcome": "broken",
    "observed": {"p_values": 1, "p_out_of_range": 1},
}
ASKING = "### Asking what is delegated"


def _endings_answers() -> list[str]:
    """The items of the answers of How an analysis ends, each as one text."""
    ending = handover_part(ENDINGS)
    start = ending.index("\n- ", ending.index("Its answer is one of three"))
    answers = ending[start + 1 : ending.index("\n\n", start)]
    return [unwrap(item) for item in re.split(r"\n(?=- )", answers)]


def _delegation() -> str:
    (path,) = [p for p in references("analysis-auto") if p.name == "delegation.md"]
    return path.read_text(encoding="utf-8")


class TestABreakIsSetAside:
    def test_a_difference_in_the_numbers_is_set_aside_never_concluded(self) -> None:
        ending = handover_part(ENDINGS)

        assert said_together(
            ending, "`invariants`", "`differences`", "`design_io not-used-yet`"
        )
        assert said_together(ending, "`invariants`", "never", "conclude")

    def test_it_is_never_computed_again_on_a_delegated_judgment(self) -> None:
        ending = handover_part(ENDINGS)

        assert said_together(ending, "`invariants`", "never", "compute", "again")

    def test_the_reason_is_the_line_of_the_check_as_it_is(self) -> None:
        ending = handover_part(ENDINGS)

        assert said_together(ending, "`invariants`", "`line`", "reason")
        assert said_together(ending, "never", "reword", "`line`")

    def test_computing_again_is_for_a_difference_other_than_the_numbers(
        self,
    ) -> None:
        ending = handover_part(ENDINGS)

        assert said_together(ending, "compute it again", "other than", "`invariants`")

    def test_a_run_before_a_fix_kept_sets_it_aside_instead_of_computing_again(
        self,
    ) -> None:
        """ADR-0103 6: each answer is read from a field of the check, and says what it does."""
        (compute_again,) = [
            item for item in _endings_answers() if item.startswith("- Compute it again")
        ]
        (set_aside,) = [
            item for item in _endings_answers() if item.startswith("- Set it aside")
        ]

        assert said_together(compute_again, "`has_base_run`", "false")
        assert "not-used-yet" not in compute_again
        assert said_together(
            set_aside, "`has_base_run`", "true", "other than", "`invariants`"
        )
        assert said_together(set_aside, "`line`", "each", "`differences`", "reason")

    def test_a_reason_of_the_review_and_a_difference_in_the_numbers_are_both_written(
        self,
    ) -> None:
        (set_aside,) = [
            item for item in _endings_answers() if item.startswith("- Set it aside")
        ]

        assert said_together(set_aside, "both", "review", "`line`", "`invariants`")
        assert said_together(set_aside, "never", "drop")

    def test_the_answers_are_three_items(self) -> None:
        assert len(_endings_answers()) == 3

    def test_the_refusal_of_the_command_gives_the_same_reason(self) -> None:
        ending = handover_part(ENDINGS)

        assert said_together(
            ending, "`design_io conclude-delegated`", "refuses", "`invariants`"
        )

    def test_the_refusal_covers_a_run_not_run_again_with_no_difference_in_step_2(
        self,
    ) -> None:
        """ADR-0104 8: the command waits on the run again, whatever Step 2 showed."""
        (conclude,) = [
            item for item in _endings_answers() if item.startswith("- End it on")
        ]

        assert said_together(
            conclude, "refuses", "not run again", "`differences`", "`invariants`"
        )
        assert said_together(conclude, "refusal", "reason", "set it aside")

    def test_the_analyst_is_told_before_delegating(self) -> None:
        asking = unwrap(section(_delegation(), ASKING))

        assert (
            "数の確かめが合わなかった分析も、結論を書かずに「まだ使わない」にします"
            in (asking)
        )
        # The command refuses more than a break left (ADR-0103): the analyst is told so.
        assert said_together(
            asking, "合わなかった所が残る", "実行した記録が無い", "書き換わった"
        )


class TestAnAnswerToComputeAgainIsWrittenFirst:
    def test_a_delegated_compute_again_writes_no_reflect(self) -> None:
        """ADR-0103 4: a delegated judgment is told by its mark alone (ADR-0086 7)."""
        ending = handover_part(ENDINGS)

        assert said_together(ending, "`reflect`", "only", "the analyst answered")
        assert said_together(ending, "delegated judgment", "writes nothing")

    def test_the_analysts_answer_is_written_as_reflect_before_handing_over(
        self,
    ) -> None:
        endings = handover_item_text("endings")

        assert said_together(
            endings, "`reflect`", "`design_io journal-append`", "before"
        )
        assert said_together(endings, "`reflect`", "only", "the analyst answered")

    def test_the_command_shown_makes_the_next_run_one_after_the_answer(
        self,
        awaiting: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        # LIB-H01 broke in a run before the answer: that run is its base.
        record_run(
            awaiting,
            "LIB-H01",
            results=[_BROKE],
            base_run=2,
            created_at=(now_jst() - timedelta(minutes=1)).isoformat(),
        )

        ((written,),) = run_shown_design_commands(
            handover_item_text("endings"), awaiting, monkeypatch, capsys
        )
        design_run.run_notebook("LIB-H01", awaiting)

        assert written["type"] == "reflect"
        latest = design_run.load_runs("LIB-H01", awaiting).latest()
        assert latest.after_answer
        assert latest.base_run is None
