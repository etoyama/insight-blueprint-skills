"""Structure tests: a delegated judgment is answered after an agent that did not write it reviewed it.

Epic 39 US-2 AC 4 (ADR-0088), US-5 AC 1 (ADR-0089) and US-5 AC 2. The check before handing
over is answered only after a review of the designs, and a design the review
held back stays for the analyst while the round does not end. An ending is
answered only after a review of the result, and a result the review held back
is set aside. The draft of the answer to the subject is read for holes before
its strength is chosen, and a hunt that found none says so. What was held back is read from ``held_back`` of ``tree_io judge``
and ``left_for_analyst`` of ``tree_io handover``, never from the reviewer's words.
The commands each part shows are run against a synthetic theme, and the rules
are read by their key words in one sentence (#331).
"""

from __future__ import annotations

import io
import json
import re
from pathlib import Path

import pytest

from insight_blueprint.models.delegation import CheckPoint, JudgmentCheck
from skills._shared import design_io, tree_io
from skills._shared.delegation_io import delegate
from tests.skills._auto import auto_step, handover_item, handover_part
from tests.skills._markdown import said_together, table_rows, unwrap
from tests.skills._shown import questions_in, run_shown_design_line
from tests.skills._skill_text import references, skill_text
from tests.tree_io._support import (
    AIM,
    ALL_GATES,
    ROOT_QUESTION,
    _add,
    _design,
    prechecked,
)

CHECK = "#### The check before handing over"
ENDINGS = "#### How an analysis ends"
STRENGTH = "#### How far the answer to the subject is said"
GATES = "#### The delegated gates"
ASKING = "### Asking what is delegated"
JUDGE = re.compile(
    r"^echo '(?P<payload>\{.*\})' \| tree_io (?P<args>judge [^\n]+)$", re.M
)


def _file(skill: str, name: str) -> str:
    (path,) = [p for p in references(skill) if p.name == name]
    return path.read_text(encoding="utf-8")


def _judge_shown(
    prose: str, insight: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> list[dict]:
    """Run every ``tree_io judge`` shown in *prose*; return what each printed."""
    printed: list[dict] = []
    for shown in JUDGE.finditer(prose):
        monkeypatch.setattr("sys.stdin", io.StringIO(shown["payload"]))
        capsys.readouterr()
        args = [*shown["args"].split(), "--base-dir", str(insight)]
        assert tree_io._main(args) == 0, shown[0]
        printed.append(json.loads(capsys.readouterr().out))
    return printed


@pytest.fixture
def before_run(tmp_path: Path) -> Path:
    """LIB-H01 on LIB-Q02 and LIB-H02 on LIB-Q03, handed over together, every gate delegated."""
    base = tmp_path / ".insight"
    tree_io.create_tree(theme_id="LIB", question=ROOT_QUESTION, aim=AIM, base_dir=base)
    for node_id in ("LIB-Q02", "LIB-Q03"):
        _add(base, question=f"{node_id} の問い")
        design_id = _design(base)
        prechecked(base, design_id)
        tree_io.link_design("LIB", node_id, design_id, base_dir=base)
    tree_io.decide(
        "LIB",
        kind="start",
        node_id="LIB-Q02",
        with_node_ids=["LIB-Q03"],
        reason="互いの結果を待たない",
        base_dir=base,
    )
    delegate(
        "LIB", gates=ALL_GATES, until={"kind": "rounds", "rounds": 5}, base_dir=base
    )
    return base


class TestTheScopeSaysWhatTheCheckBeforeHandingOverDoes:
    """US-2 AC 4: the analyst hears it when the scope is asked."""

    def test_the_question_says_a_held_design_keeps_the_round_open(self) -> None:
        (question,) = questions_in(handover_part(ASKING))

        assert "書いていない別のエージェント" in question
        assert "分母・粒度・主指標" in question
        assert "次の回へは進みません" in question


class TestTheCheckBeforeHandingOverIsAnsweredAfterAReview:
    """US-2 AC 4 (ADR-0088)."""

    def test_its_row_says_it_is_answered_after_a_review(self) -> None:
        row = next(
            r for r in table_rows(handover_part(GATES)) if r[0] == "`handover_check`"
        )

        assert said_together(row[2], "review", "did not write")
        assert "*The check before handing over*" in row[2]

    def test_the_designs_are_reviewed_by_an_agent_that_did_not_write_them(self) -> None:
        check = handover_part(CHECK)

        assert said_together(check, "agent", "did not write", "design_review")
        assert said_together(check, "ask the analyst nothing")

    def test_the_review_is_briefed_from_the_review_skill(self) -> None:
        check = unwrap(handover_part(CHECK))

        assert "../../analysis-review/references/delegated-review.md" in check

    def test_what_is_held_back_is_read_from_the_output(self) -> None:
        check = handover_part(CHECK)

        assert said_together(check, "`held_back`", "never", "hand")
        assert said_together(check, "never", "judge", "points", "yourself")

    def test_a_held_design_is_asked_and_the_round_does_not_end(self) -> None:
        check = handover_part(CHECK)

        assert said_together(check, "`left_for_analyst`", "ask the analyst")
        assert said_together(check, "round", "does not end")

    def test_the_commands_shown_hand_over_only_what_passed(
        self,
        before_run: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        check = handover_part(CHECK)

        (written,) = _judge_shown(check, before_run, monkeypatch, capsys)

        assert written["gate"] == "handover_check"
        assert written["held_back"] == ["LIB-H02"]
        assert run_shown_design_line(check, "transition", before_run) == 0
        assert design_io.load_design("LIB-H01", before_run)["status"] == "analyzing"
        handover = tree_io.handover("LIB", base_dir=before_run)
        assert handover["left_for_analyst"] == ["LIB-H02"]

    def test_item_3_of_the_hand_over_goes_by_the_record(self) -> None:
        item = handover_item("check before handing over")

        assert said_together(item, "`handover_check`", "`delegation.gates`")
        assert said_together(item, "`left_for_analyst`", "ask")


class TestAnEndingIsAnsweredAfterAReviewOfTheResult:
    """US-5 AC 1 (ADR-0089)."""

    def test_the_result_is_reviewed_before_the_ending(self) -> None:
        ending = handover_part(ENDINGS)

        assert said_together(ending, "agent", "did not write", "result_review")
        assert "Ask no review of the result" not in ending

    def test_the_judgment_is_written_before_the_ending_is_chosen(self) -> None:
        """The ending goes by ``held_back`` of the output, never by the reviewer's points."""
        ending = handover_part(ENDINGS)

        assert said_together(ending, "judgment", "before you choose", "`held_back`")
        assert said_together(ending, "never", "choose", "points", "yourself")

    def test_a_held_result_is_set_aside_with_the_points(self) -> None:
        ending = handover_part(ENDINGS)

        assert said_together(
            ending, "`held_back`", "`design_io not-used-yet`", "points"
        )

    def test_the_points_of_a_review_that_held_nothing_are_limits_of_the_conclusion(
        self,
    ) -> None:
        """A design ``held_back`` does not name still carries what its review found."""
        ending = handover_part(ENDINGS)

        assert said_together(ending, "`held_back`", "points", "limits", "conclusion")

    def test_a_conclusion_without_a_review_that_passed_is_refused(self) -> None:
        ending = handover_part(ENDINGS)

        assert said_together(
            ending, "`design_io conclude-delegated`", "refuses", "result_review"
        )

    def test_the_endings_shown_carry_their_reviews(
        self,
        before_run: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        shown = [
            json.loads(m["payload"]) for m in JUDGE.finditer(handover_part(ENDINGS))
        ]

        assert all(
            {c["kind"] for c in payload["checks"]} == {"result_review"}
            and {c["target"] for c in payload["checks"]} == set(payload["targets"])
            for payload in shown
        )

    def test_the_reflection_says_where_the_review_runs(self) -> None:
        reflection = _file("analysis-reflection", "design-reflection.md")

        assert said_together(reflection, "`endings`", "Step 2", "result_review")


class TestTheDraftIsReadForHolesBeforeTheStrength:
    """US-5 AC 2: an agent that did not write the draft looks for holes in it."""

    def test_an_agent_that_did_not_write_the_draft_hunts_its_holes(self) -> None:
        strength = handover_part(STRENGTH)

        assert said_together(strength, "agent", "did not write", "`hole_hunt`")
        assert "../../analysis-review/references/delegated-review.md" in unwrap(
            strength
        )

    def test_the_hunt_comes_before_the_reply(self) -> None:
        strength = handover_part(STRENGTH)

        assert said_together(strength, "hole_hunt", "before", "reply")

    def test_the_holes_are_kept_unchanged_and_never_judged_yourself(self) -> None:
        strength = handover_part(STRENGTH)

        assert said_together(strength, "`checks`", "unchanged")
        assert said_together(strength, "never", "points", "yourself")

    def test_a_hole_stops_nothing(self) -> None:
        """The judgment is read first on return; the walk goes on (US-2 AC 1)."""
        strength = handover_part(STRENGTH)

        assert said_together(strength, "hole", "walk goes on")

    def test_the_strength_shown_carries_its_hunt(self) -> None:
        (payload,) = [
            json.loads(m["payload"]) for m in JUDGE.finditer(handover_part(STRENGTH))
        ]

        (check,) = payload["checks"]
        assert check["kind"] == "hole_hunt"
        assert check["target"] == payload["targets"][0]

    def test_the_brief_names_the_two_holes(self) -> None:
        brief = _file("analysis-review", "delegated-review.md")

        assert said_together(brief, "`hole_hunt`", "`tree_io chat")
        assert said_together(brief, "another reading", "same")
        assert said_together(brief, "past", "cited")

    def test_the_brief_returns_holes_that_touch_nothing(self) -> None:
        brief = _file("analysis-review", "delegated-review.md")
        (_, block) = re.findall(r"```json\n(.*?)```", brief, re.S)

        returned = json.loads(block)
        for target, points in returned.items():
            JudgmentCheck.model_validate(
                {"kind": "hole_hunt", "target": target, "points": points}
            )
        assert said_together(brief, "hole", "no `touches`")

    def test_the_theme_reflection_says_where_the_hunt_runs(self) -> None:
        reflection = _file("analysis-reflection", "theme-reflection.md")

        assert said_together(reflection, "`strength`", "Step T3", "`hole_hunt`")

    def test_a_hunt_that_found_nothing_returns_an_empty_list(self) -> None:
        brief = _file("analysis-review", "delegated-review.md")

        assert said_together(brief, "no hole", "empty list")


class TestTheReviewSkillBriefsTheAgent:
    def test_the_skill_points_to_the_brief(self) -> None:
        skill = unwrap(skill_text("analysis-review"))

        assert "references/delegated-review.md" in skill
        assert said_together(skill, "delegated", "records no review batch")

    def test_the_brief_returns_the_points_a_check_holds(self) -> None:
        brief = _file("analysis-review", "delegated-review.md")
        (block, _) = re.findall(r"```json\n(.*?)```", brief, re.S)

        returned = json.loads(block)
        for points in returned.values():
            for point in points:
                CheckPoint.model_validate(point)
        assert {t for p in returned.values() for pt in p for t in pt["touches"]} == {
            "denominator",
            "grain",
            "primary_metric",
            "scope",
        }

    def test_the_brief_writes_nothing(self) -> None:
        brief = _file("analysis-review", "delegated-review.md")

        assert said_together(brief, "write nothing")
        assert said_together(brief, "`touches`", "denominator", "grain", "primary")


class TestTheFourGatesAreAnsweredWithoutAsking:
    """Every delegated gate is answered; a design the review held back is the analyst's."""

    @pytest.mark.parametrize(
        "text",
        [
            lambda: auto_step("## Delegated judgments"),
            lambda: handover_part("### Step 3H: Hand several nodes over together"),
            lambda: handover_part("### Answering a delegated gate"),
        ],
        ids=["SKILL.md", "handover.md", "delegation.md"],
    )
    def test_never_ask_names_the_four_gates(self, text) -> None:
        assert said_together(
            text(),
            "never ask",
            "`handover_check`",
            "`endings`",
            "`strength`",
            "`next_question`",
        )

    def test_the_gate_policy_names_the_check_before_handing_over(self) -> None:
        assert said_together(
            auto_step("## Gate policy"),
            "`delegation.gates`",
            "**check before handing over**",
            "`handover_check`",
        )
