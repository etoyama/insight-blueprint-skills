"""Structure tests: a delegated ending reads the item of the invariants (Epic 41, US-2 AC 6).

A design whose check found a difference in the numbers is never concluded on a
delegated judgment, and never computed again on one: it is set aside, with the
line of the check as its reason, copied as the refusal of
``design_io conclude-delegated`` gives it. An answer that has a design computed
again is written as a ``reflect`` event before the design is handed over again,
so its next run does not take over the run before the fix (ADR-0102 7).
"""

from __future__ import annotations

import io
from datetime import timedelta
from pathlib import Path

import pytest

from insight_blueprint.models.check import CheckSubject
from insight_blueprint.models.common import now_jst
from skills._shared import design_io, design_run
from skills._shared.design_note_check import CHECK_SUBJECT_WORDS
from tests._runs import record_run
from tests.skills._auto import handover_item_text, handover_part
from tests.skills._markdown import said_together, section, unwrap
from tests.skills._shown import DESIGN_PIPED
from tests.skills._skill_text import references

ENDINGS = "#### How an analysis ends"
ASKING = "### Asking what is delegated"
# The reason the refusal gives, as tree_delegation builds it.
REASON = f"{CHECK_SUBJECT_WORDS[CheckSubject.invariants]}: {{note}}"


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

        assert REASON in ending
        assert said_together(ending, "`note`", "never", "reword")

    def test_the_refusal_of_the_command_gives_the_same_reason(self) -> None:
        ending = handover_part(ENDINGS)

        assert said_together(
            ending, "`design_io conclude-delegated`", "refuses", "`invariants`"
        )

    def test_the_analyst_is_told_before_delegating(self) -> None:
        asking = unwrap(section(_delegation(), ASKING))

        assert (
            "数の確かめで合わなかった所が残る分析も、結論を書かずに「まだ使わない」にします"
            in (asking)
        )


class TestAnAnswerToComputeAgainIsWrittenFirst:
    def test_the_delegated_answer_is_written_as_reflect_before_handing_over(
        self,
    ) -> None:
        ending = handover_part(ENDINGS)

        assert said_together(
            ending, "`reflect`", "`design_io journal-append`", "before"
        )

    def test_the_analysts_answer_is_written_as_reflect_before_handing_over(
        self,
    ) -> None:
        endings = handover_item_text("endings")

        assert said_together(
            endings, "`reflect`", "`design_io journal-append`", "before"
        )

    def test_the_command_shown_makes_the_next_run_one_after_the_answer(
        self,
        awaiting: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        (shown,) = [
            m
            for m in DESIGN_PIPED.finditer(handover_item_text("endings"))
            if "journal-append" in m["args"]
        ]
        args = shown["args"].split()
        design_id = args[args.index("--id") + 1]
        record_run(
            awaiting,
            design_id,
            created_at=(now_jst() - timedelta(minutes=1)).isoformat(),
        )
        latest = design_run.load_runs(design_id, awaiting).latest()
        assert not design_run._answered_since(design_id, awaiting, latest)

        monkeypatch.setattr("sys.stdin", io.StringIO(shown["payload"]))
        assert design_io._main([*args, "--base-dir", str(awaiting)]) == 0

        assert design_run._answered_since(design_id, awaiting, latest)
