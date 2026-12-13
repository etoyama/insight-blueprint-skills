"""The procedure of fixing the scope, delegated or not (Epic 40, Story 40.6; ADR-0095 4-6).

Test list:
- the question that delegates names five judgments, the fifth in the words every
  reader uses, and says it is chosen only with the check before handing over;
- both tables of gates hold a row for it, and no judgment is written for it;
- a delegated check goes by ``ask_analyst`` of ``tree_io handover``: it asks the
  analyst about those designs and reviews the others, and the designs handed
  over go on while the analyst answers;
- the precheck says a narrowed design stays with the analyst unless ``scope_fix``
  is delegated;
- the brief of the review names ``scope`` as what a point of a design review
  may touch, and the shown judgment with such a point reads.
"""

from __future__ import annotations

import json
import re

from insight_blueprint.models.delegation import CheckKind, Counted, JudgmentCheck
from skills._shared.tree_words import GATE_WORDS
from tests.skills._auto import auto_step, handover_item, handover_part
from tests.skills._markdown import said_together, table_rows, unwrap
from tests.skills._shown import questions_in
from tests.skills._skill_text import references

ASKING = "### Asking what is delegated"
JUDGMENTS = "#### The judgments"
GATES = "#### The delegated gates"
CHECK = "#### The check before handing over"
PRECHECK = "#### The precheck of a design"
SCOPE_FIX_WORDS = "データに合わせて分析の範囲を直すこと"


def _row(heading: str) -> list[str]:
    return next(r for r in table_rows(handover_part(heading)) if r[0] == "`scope_fix`")


def _brief() -> str:
    (path,) = [
        p for p in references("analysis-review") if p.name == "delegated-review.md"
    ]
    return path.read_text(encoding="utf-8")


class TestTheQuestionNamesTheFifthJudgment:
    """US-5 AC 1."""

    def test_it_lists_five_judgments_with_the_fifth_after_the_check(self) -> None:
        (question,) = questions_in(handover_part(ASKING))

        assert "次の5つです" in question
        assert f"2. {SCOPE_FIX_WORDS}" in question
        assert question.index("1. 分析を任せる前の確認") < question.index(
            f"2. {SCOPE_FIX_WORDS}"
        )

    def test_it_says_the_fifth_is_chosen_only_with_the_check(self) -> None:
        (question,) = questions_in(handover_part(ASKING))

        assert "2 は、1 を任せたときだけ選べます" in question

    def test_it_says_what_happens_with_and_without_it(self) -> None:
        (question,) = questions_in(handover_part(ASKING))

        assert "論点に答えなくなる" in question
        assert "必ず残して" in question

    def test_the_words_are_those_every_reader_uses(self) -> None:
        from insight_blueprint.models.delegation import DelegatedGate

        assert GATE_WORDS[DelegatedGate.scope_fix] == SCOPE_FIX_WORDS
        assert _row(JUDGMENTS)[2] == SCOPE_FIX_WORDS

    def test_all_names_every_judgment(self) -> None:
        asking = unwrap(handover_part(ASKING))

        assert said_together(asking, "「全部」", "all five judgments")

    def test_the_reference_says_a_reply_that_names_it_alone_is_asked_again(
        self,
    ) -> None:
        asking = unwrap(handover_part(ASKING))

        assert said_together(asking, "`scope_fix`", "without `handover_check`", "ask")


class TestItIsNoGateOfItsOwn:
    def test_the_skill_counts_it_among_what_can_be_delegated(self) -> None:
        pointer = auto_step("## Delegated judgments")

        assert said_together(pointer, "Only five judgments", "fixing the scope")
        assert said_together(
            pointer, "fixing the scope", "only with the check before handing over"
        )

    def test_its_row_says_it_widens_the_check(self) -> None:
        answer = _row(GATES)[2]

        assert "`handover_check`" in answer
        assert said_together(answer, "no judgment", "`scope_fix`")

    def test_the_gate_policy_says_it_widens_the_check(self) -> None:
        policy = auto_step("## Gate policy")

        assert said_together(policy, "`scope_fix`", "`scope_changed`", "analyst")


class TestADelegatedCheckGoesByAskAnalyst:
    """US-4 AC 3, US-5 AC 2."""

    def test_the_reference_asks_nothing_about_the_other_designs(self) -> None:
        check = handover_part(CHECK)

        assert said_together(check, "ask the analyst nothing", "`ask_analyst`")

    def test_the_reference_says_why_a_design_is_named(self) -> None:
        check = handover_part(CHECK)

        assert said_together(check, "`why`", "`left_for_analyst`", "`scope_changed`")
        assert said_together(
            check, "`scope_changed`", "`scope_fix`", "not", "`delegation.gates`"
        )

    def test_judge_refuses_what_ask_analyst_names(self) -> None:
        check = handover_part(CHECK)

        assert said_together(check, "`tree_io judge`", "refuses", "`ask_analyst`")

    def test_judge_refuses_a_design_whose_precheck_is_not_done(self) -> None:
        check = handover_part(CHECK)

        assert said_together(
            check, "`tree_io judge` refuses", "`precheck_not_done`", "precheck"
        )

    def test_no_design_is_reviewed_until_every_precheck_is_done(self) -> None:
        # As handover.md item 3 says: read alone, this part must not let a design
        # whose precheck is not done be reviewed beside the others.
        check = unwrap(handover_part(CHECK))

        assert "have no design reviewed until `precheck_not_done` is empty" in check
        assert check.index("`precheck_not_done`") < check.index(
            "have the other designs reviewed"
        )

    def test_the_designs_handed_over_go_on_while_the_analyst_answers(self) -> None:
        check = handover_part(CHECK)

        assert said_together(
            check, "until the analyst answers", "designs handed over go on"
        )

    def test_with_fixing_delegated_a_narrowed_design_is_reviewed(self) -> None:
        check = handover_part(CHECK)

        assert said_together(check, "`scope_fix`", "`scope_changed`", "reviewed")
        assert said_together(check, "`scope_changes`", "never write")

    def test_held_back_names_a_point_on_the_scope_too(self) -> None:
        check = handover_part(CHECK)

        assert said_together(
            check, "`held_back`", "denominator", "grain", "primary metric", "scope"
        )

    def test_item_3_of_the_hand_over_goes_by_ask_analyst(self) -> None:
        item = handover_item("check before handing over")

        assert said_together(item, "ask nothing", "`ask_analyst`")
        assert said_together(item, "`ask_analyst`", "ask the analyst")
        assert "leave every design of `scope_changed` out" not in unwrap(item)


class TestThePrecheckSaysWhoReadsANarrowedDesign:
    def test_the_analyst_reads_it_unless_fixing_is_delegated(self) -> None:
        precheck = handover_part(PRECHECK)

        assert said_together(
            precheck,
            "the analyst reads a design of `scope_changed` before it runs",
            "unless `scope_fix` is in `delegation.gates`",
        )


class TestTheBriefNamesTheScope:
    def test_scope_is_what_a_point_of_a_design_review_may_touch(self) -> None:
        brief = _brief()
        rows = [r[0].strip("`") for r in table_rows(brief) if r[0].startswith("`")]

        assert [c.value for c in Counted] == [r for r in rows if r in set(Counted)]
        assert said_together(brief, "`scope`", "`design_review`", "only")
        assert said_together(brief, "`scope`", "no longer answers", "question")

    def test_the_points_shown_read(self) -> None:
        (block, _) = re.findall(r"```json\n(.*?)```", _brief(), re.S)

        for target, points in json.loads(block).items():
            JudgmentCheck(kind=CheckKind.design_review, target=target, points=points)
