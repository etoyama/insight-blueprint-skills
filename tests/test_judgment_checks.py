"""The check of a delegated judgment (ADR-0088 5, ADR-0089).

An agent that did not write the designs, or the result, reviews them before the
judgment is written. Whether a check passed is not written by anyone: it is read
from its points, since only a point on the denominator, the grain or the primary
metric holds a design back (ADR-0088 2) or sets a result aside (ADR-0089 2).
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from insight_blueprint.models.delegation import (
    CheckKind,
    DelegatedJudgment,
    JudgmentCheck,
)


def _point(
    text: str = "分母が取り置いた本の全件になっていない", **over: object
) -> dict:
    return {"text": text, "touches": ["denominator"]} | over


def _check(**over: object) -> dict:
    return {"kind": "design_review", "target": "LIB-H01", "points": []} | over


def _judgment(**over: object) -> dict:
    data: dict = {
        "id": "LIB-J01",
        "gate": "handover_check",
        "targets": ["LIB-H01"],
        "reason": {
            "problem": "LIB-H01 を任せるか",
            "options": ["任せる", "残す"],
            "deciding_criterion": "レビューの指摘が分母・粒度・主指標に触れない",
        },
        "created_at": "2026-12-08T10:00:00+09:00",
        "checks": [_check()],
    }
    return data | over


class TestACheckPassesUnlessAPointTouchesWhatIsCounted:
    def test_a_check_without_points_passed(self) -> None:
        assert JudgmentCheck.model_validate(_check()).passed

    def test_a_point_that_touches_nothing_counted_lets_it_pass(self) -> None:
        check = JudgmentCheck.model_validate(
            _check(points=[_point("図の軸に単位が無い", touches=[])])
        )

        assert check.passed

    @pytest.mark.parametrize("touch", ["denominator", "grain", "primary_metric"])
    def test_a_point_on_the_denominator_the_grain_or_the_primary_metric_fails_it(
        self, touch: str
    ) -> None:
        check = JudgmentCheck.model_validate(_check(points=[_point(touches=[touch])]))

        assert not check.passed

    def test_passed_is_read_never_written(self) -> None:
        with pytest.raises(ValidationError, match="passed"):
            JudgmentCheck.model_validate(_check(passed=True))
        assert "passed" not in JudgmentCheck.model_validate(_check()).model_dump()

    def test_a_point_touches_only_what_is_counted(self) -> None:
        with pytest.raises(ValidationError, match="touches"):
            JudgmentCheck.model_validate(_check(points=[_point(touches=["chart"])]))

    def test_a_point_says_something(self) -> None:
        with pytest.raises(ValidationError, match="text"):
            JudgmentCheck.model_validate(_check(points=[_point(" ")]))

    def test_its_kinds(self) -> None:
        assert [k.value for k in CheckKind] == [
            "design_review",
            "result_review",
            "hole_hunt",
        ]


class TestAJudgmentHoldsTheChecksOfItsTargets:
    def test_the_checks_read_back(self) -> None:
        judgment = DelegatedJudgment.model_validate(_judgment())

        assert judgment.check_of("LIB-H01") == JudgmentCheck.model_validate(_check())
        assert judgment.check_of("LIB-H02") is None

    def test_a_judgment_without_checks_is_saved_as_before(self) -> None:
        judgment = DelegatedJudgment.model_validate(
            _judgment(gate="endings", checks=[])
        )

        assert "checks" not in judgment.model_dump(mode="json")

    def test_a_check_names_a_target_of_the_judgment(self) -> None:
        with pytest.raises(ValidationError, match="LIB-H02"):
            DelegatedJudgment.model_validate(
                _judgment(checks=[_check(target="LIB-H02")])
            )

    def test_a_target_is_checked_once(self) -> None:
        with pytest.raises(ValidationError, match="twice"):
            DelegatedJudgment.model_validate(_judgment(checks=[_check(), _check()]))

    def test_the_check_before_handing_over_reviews_every_design(self) -> None:
        """ADR-0088 1: no design is handed over without a review."""
        with pytest.raises(ValidationError, match="LIB-H02"):
            DelegatedJudgment.model_validate(_judgment(targets=["LIB-H01", "LIB-H02"]))

    @pytest.mark.parametrize(
        ("gate", "kind"),
        [
            ("handover_check", "result_review"),
            ("endings", "design_review"),
            ("strength", "result_review"),
            ("next_question", "design_review"),
            ("next_question", "hole_hunt"),
            ("endings", "hole_hunt"),
        ],
    )
    def test_a_check_is_of_the_kind_its_gate_takes(self, gate: str, kind: str) -> None:
        with pytest.raises(ValidationError, match=kind):
            DelegatedJudgment.model_validate(
                _judgment(gate=gate, checks=[_check(kind=kind)])
            )

    def test_an_ending_may_be_judged_without_a_review(self) -> None:
        """Setting aside, or computing again, needs none: only a conclusion does."""
        judgment = DelegatedJudgment.model_validate(
            _judgment(gate="endings", checks=[])
        )

        assert judgment.check_of("LIB-H01") is None


def _hunt(**over: object) -> dict:
    return {"kind": "hole_hunt", "target": "2", "points": []} | over


def _strength(**over: object) -> dict:
    return _judgment(gate="strength", targets=["2"], checks=[_hunt()]) | over


class TestADraftOfTheAnswerIsReadForHoles:
    """US-5 AC 2: an agent that did not write the draft looks for holes in it."""

    def test_a_hunt_that_found_nothing_passed(self) -> None:
        assert JudgmentCheck.model_validate(_hunt()).passed

    def test_a_hole_fails_the_hunt(self) -> None:
        """A hole is another reading of the evidence, or a sentence past it: never counted."""
        check = JudgmentCheck.model_validate(
            _hunt(points=[{"text": "同じ結果は季節の違いとも読める"}])
        )

        assert not check.passed

    def test_a_hole_touches_nothing_counted(self) -> None:
        with pytest.raises(ValidationError, match="hole"):
            JudgmentCheck.model_validate(
                _hunt(points=[{"text": "分母が違う", "touches": ["denominator"]}])
            )

    def test_the_strength_is_judged_after_the_hunt(self) -> None:
        judgment = DelegatedJudgment.model_validate(_strength())

        assert judgment.check_of("2") == JudgmentCheck.model_validate(_hunt())

    def test_the_strength_is_never_judged_without_a_hunt(self) -> None:
        with pytest.raises(ValidationError, match="hole_hunt"):
            DelegatedJudgment.model_validate(_strength(checks=[]))


class TestAJudgmentIsHeldWhenACheckFailed:
    def test_a_judgment_whose_checks_passed_is_not_held(self) -> None:
        assert not DelegatedJudgment.model_validate(_judgment()).held

    def test_a_judgment_with_one_check_that_failed_is_held(self) -> None:
        judgment = DelegatedJudgment.model_validate(
            _strength(checks=[_hunt(points=[{"text": "別の読み方がある"}])])
        )

        assert judgment.held

    def test_a_judgment_without_checks_is_not_held(self) -> None:
        """Nothing checked it, so nothing held it back (US-5 AC 3)."""
        judgment = DelegatedJudgment.model_validate(
            _judgment(gate="next_question", targets=["LIB-Q02"], checks=[])
        )

        assert not judgment.held
