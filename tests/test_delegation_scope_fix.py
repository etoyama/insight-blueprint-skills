"""The fifth judgment the analyst may delegate: fixing the scope to fit the data (ADR-0095 4-6).

Epic 40, Story 40.6. Test list, by the rules of US-4 AC 3 and US-5 AC 1-3:
- ``scope_fix`` is delegated only beside ``handover_check``;
- a record of the four judgments written before it reads and saves as it was;
- no judgment is of the gate ``scope_fix``: it widens the check before handing over;
- a point of a review of designs may touch the scope, and holds the design back;
  no other check takes such a point;
- a judgment keeps the fixes that moved the scope of a target it handed over, and
  only a scope that delegated ``scope_fix`` holds such a judgment.
Synthetic data only.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from insight_blueprint.models.delegation import (
    Counted,
    DelegatedGate,
    DelegatedJudgment,
    Delegation,
    DelegationScope,
    JudgmentCheck,
)

START = "2026-12-13T09:00:00+09:00"
LATER = "2026-12-13T10:00:00+09:00"
REASON = {
    "problem": "LIB-H01 を任せるか",
    "options": ["任せる", "残す"],
    "deciding_criterion": "レビューの指摘が分母・粒度・主指標・範囲に触れない",
}
NARROWED = {
    "field": "data_scope.population",
    "before": "2021〜2025年度に取り置いた予約",
    "after": "2025年度に取り置いた予約",
}


def _scope(gates: list[str], judgments: list[dict] | None = None) -> dict:
    return {
        "gates": gates,
        "until": {"kind": "rounds", "rounds": 2},
        "started_at": START,
        "judgments": judgments or [],
    }


def _review(target: str = "LIB-H01", *touches: str) -> dict:
    points = [{"text": "指摘", "touches": list(touches)}] if touches else []
    return {"kind": "design_review", "target": target, "points": points}


def _judgment(**over: object) -> dict:
    data: dict = {
        "id": "LIB-J01",
        "gate": "handover_check",
        "targets": ["LIB-H01"],
        "reason": REASON,
        "created_at": LATER,
        "checks": [_review()],
    }
    return data | over


class TestFixingTheScopeIsDelegatedOnlyBesideTheCheck:
    """US-5 AC 1 (ADR-0095 4)."""

    def test_it_is_named_right_after_the_check_it_widens(self) -> None:
        assert [g.value for g in DelegatedGate] == [
            "handover_check",
            "scope_fix",
            "endings",
            "strength",
            "next_question",
        ]

    def test_a_scope_that_delegates_it_with_the_check_reads(self) -> None:
        scope = DelegationScope.model_validate(_scope(["handover_check", "scope_fix"]))

        assert DelegatedGate.scope_fix in scope.gates

    @pytest.mark.parametrize(
        "gates", [["scope_fix"], ["scope_fix", "endings", "strength", "next_question"]]
    )
    def test_a_scope_that_delegates_it_without_the_check_is_refused(
        self, gates: list[str]
    ) -> None:
        with pytest.raises(ValidationError, match="scope_fix.*handover_check"):
            DelegationScope.model_validate(_scope(gates))

    def test_no_judgment_is_of_this_gate(self) -> None:
        with pytest.raises(ValidationError, match="scope_fix"):
            DelegatedJudgment.model_validate(_judgment(gate="scope_fix", checks=[]))


class TestARecordWrittenBeforeItReadsAsItWas:
    def test_the_four_judgments_read_and_save_unchanged(self) -> None:
        saved = {
            "theme_id": "LIB",
            "scopes": [
                {
                    "gates": ["handover_check", "endings", "strength", "next_question"],
                    "until": {"kind": "rounds", "rounds": 2},
                    "started_at": START,
                    "judgments": [_judgment()],
                }
            ],
        }

        record = Delegation.model_validate(saved)

        assert DelegatedGate.scope_fix not in record.current().gates
        written = record.model_dump(mode="json", exclude_none=True)
        assert written["scopes"][0]["gates"] == saved["scopes"][0]["gates"]
        assert "scope_changes" not in written["scopes"][0]["judgments"][0]
        assert Delegation.model_validate(written) == record


class TestAPointMayTouchTheScope:
    """ADR-0095 6: a fixed design that no longer answers its question is held back."""

    def test_a_review_of_designs_with_such_a_point_does_not_pass(self) -> None:
        check = JudgmentCheck.model_validate(_review("LIB-H01", "scope"))

        assert check.points[0].touches == [Counted.scope]
        assert not check.passed

    def test_a_review_of_a_result_takes_no_such_point(self) -> None:
        with pytest.raises(ValidationError, match="scope"):
            JudgmentCheck.model_validate(
                _review("LIB-H01", "scope") | {"kind": "result_review"}
            )

    def test_the_refusal_names_the_scope_of_any_design_not_only_a_fixed_one(
        self,
    ) -> None:
        # A review may find the period of a design no fix touched off its question too.
        with pytest.raises(ValidationError) as refused:
            JudgmentCheck.model_validate(
                _review("LIB-H01", "scope") | {"kind": "result_review"}
            )

        assert "no longer answers" in str(refused.value)
        assert "fix moved" not in str(refused.value)


class TestAJudgmentKeepsTheFixesOfWhatItHandedOver:
    """US-5 AC 3: the values before and after stay with the judgment."""

    def _changed(self, **over: object) -> dict:
        return _judgment(
            scope_changes=[{"target": "LIB-H01", "changes": [NARROWED]}], **over
        )

    def test_a_scope_that_delegated_fixing_holds_it(self) -> None:
        record = Delegation.model_validate(
            {
                "theme_id": "LIB",
                "scopes": [_scope(["handover_check", "scope_fix"], [self._changed()])],
            }
        )

        kept = record.judgments()[0].scope_changes
        assert [(c.target, c.changes[0].after) for c in kept] == [
            ("LIB-H01", "2025年度に取り置いた予約")
        ]
        saved = record.model_dump(mode="json", exclude_none=True)
        assert saved["scopes"][0]["judgments"][0]["scope_changes"] == [
            {"target": "LIB-H01", "changes": [NARROWED]}
        ]

    def test_a_scope_that_did_not_delegate_fixing_refuses_it(self) -> None:
        with pytest.raises(ValidationError, match="scope_fix"):
            DelegationScope.model_validate(
                _scope(["handover_check"], [self._changed()])
            )

    def test_only_the_check_before_handing_over_holds_them(self) -> None:
        with pytest.raises(ValidationError, match="scope_changes"):
            DelegatedJudgment.model_validate(self._changed(gate="endings", checks=[]))

    def test_they_name_a_target_of_the_judgment_once(self) -> None:
        other = {"target": "LIB-H02", "changes": [NARROWED]}
        with pytest.raises(ValidationError, match="LIB-H02"):
            DelegatedJudgment.model_validate(_judgment(scope_changes=[other]))
        twice = [{"target": "LIB-H01", "changes": [NARROWED]}] * 2
        with pytest.raises(ValidationError, match="named twice"):
            DelegatedJudgment.model_validate(_judgment(scope_changes=twice))

    def test_a_target_without_a_fix_is_not_named(self) -> None:
        with pytest.raises(ValidationError):
            DelegatedJudgment.model_validate(
                _judgment(scope_changes=[{"target": "LIB-H01", "changes": []}])
            )

    def test_a_judgment_without_them_is_saved_as_it_always_was(self) -> None:
        saved = DelegatedJudgment.model_validate(_judgment()).model_dump(mode="json")

        assert "scope_changes" not in saved
