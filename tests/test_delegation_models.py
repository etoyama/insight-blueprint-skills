"""The delegation record of a theme: what the analyst delegated, and until when.

Epic 39 US-1 (ADR-0085, ADR-0086). Synthetic data only.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from pydantic import TypeAdapter, ValidationError

from insight_blueprint.models.common import JST
from insight_blueprint.models.delegation import (
    DelegatedGate,
    DelegatedJudgment,
    Delegation,
    DelegationScope,
    DelegationState,
    JudgmentReason,
    Until,
)
from insight_blueprint.models.tree import QuestionTree

START = datetime(2026, 12, 8, 9, 0, tzinfo=JST)
LATER = START + timedelta(hours=1)


def _until(data: dict) -> Until:
    return TypeAdapter(Until).validate_python(data)


def _scope(**over: object) -> DelegationScope:
    data: dict = {
        "gates": ["endings", "strength"],
        "until": {"kind": "rounds", "rounds": 2},
        "started_at": START,
    }
    return DelegationScope.model_validate(data | over)


def _decision(kind: str, node_id: str, round_: int, at: datetime | None) -> dict:
    decision: dict = {"round": round_, "kind": kind, "node_id": node_id, "reason": "r"}
    return decision | ({"created_at": at} if at is not None else {})


def _tree(
    decisions: list[dict] | None = None, root_answers: list[dict] | None = None
) -> QuestionTree:
    return QuestionTree.model_validate(
        {
            "theme_id": "LIB",
            "root_revisions": [
                {
                    "revision": 1,
                    "question": "取り置き期限を延ばす試行をするか",
                    "aim": {
                        "kind": "business",
                        "decision_maker": "図書館員",
                        "decision": "試行を始めるか",
                    },
                }
            ],
            "nodes": [
                {
                    "id": "LIB-Q01",
                    "question": "取り置き期限を延ばす試行をするか",
                    "answers": root_answers or [],
                },
                {
                    "id": "LIB-Q02",
                    "question": "期限切れを数えられるか",
                    "parent_question_id": "LIB-Q01",
                    "contribution": "件数が変わる",
                    "design_ids": ["LIB-H01"],
                },
            ],
            "decisions": decisions or [],
        }
    )


def _answer(round_: int, kinds: list[str], at: datetime | None) -> dict:
    answer: dict = {
        "round": round_,
        "root_revision": 1,
        "statements": [
            {"kind": kind, "text": f"文{i}", "cites": ["LIB-H01-E01"]}
            for i, kind in enumerate(kinds)
        ],
    }
    return answer | ({"created_at": at} if at is not None else {})


class TestTheScopeNamesGatesTheAnalystMayDelegate:
    """AC 1: the judgments the analyst may delegate, and nothing else."""

    def test_the_gates(self) -> None:
        assert [g.value for g in DelegatedGate] == [
            "handover_check",
            "scope_fix",
            "endings",
            "strength",
            "next_question",
        ]

    def test_a_scope_without_a_gate_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="gates"):
            _scope(gates=[])

    def test_a_gate_named_twice_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="named twice"):
            _scope(gates=["endings", "endings"])

    @pytest.mark.parametrize("gate", ["external_send", "premortem", "close"])
    def test_a_judgment_that_is_never_delegated_is_refused(self, gate: str) -> None:
        with pytest.raises(ValidationError):
            _scope(gates=[gate])


class TestTheScopeSaysWhereItEnds:
    """AC 2."""

    def test_a_scope_without_its_end_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="until"):
            DelegationScope.model_validate({"gates": ["endings"], "started_at": START})

    @pytest.mark.parametrize(
        "until",
        [
            {"kind": "rounds"},
            {"kind": "rounds", "rounds": 0},
            {"kind": "rounds", "rounds": True},
            {"kind": "rounds", "rounds": "2"},
            {"kind": "rounds", "rounds": 1.0},
            {"kind": "time"},
            {"kind": "time", "at": "2026-12-08T18:00:00"},
            {"kind": "subject_answered", "rounds": 2},
            {"kind": "forever"},
        ],
    )
    def test_an_end_that_cannot_be_reached_or_read_is_refused(
        self, until: dict
    ) -> None:
        with pytest.raises(ValidationError):
            _until(until)

    def test_rounds_end_after_that_many_decisions_since_the_start(self) -> None:
        until = _until({"kind": "rounds", "rounds": 2})
        before = _decision("start", "LIB-Q02", 0, START - timedelta(days=1))
        first = _decision("deepen", "LIB-Q02", 0, LATER)
        second = _decision("deepen", "LIB-Q02", 0, LATER + timedelta(hours=1))

        assert not until.reached(_tree([before, first]), START, LATER)
        assert until.reached(_tree([before, first, second]), START, LATER)

    def test_a_decision_without_a_time_counts_as_made_since(self) -> None:
        """Written by hand, so nobody knows: the analyst is asked sooner, not later."""
        until = _until({"kind": "rounds", "rounds": 1})

        assert until.reached(
            _tree([_decision("start", "LIB-Q02", 0, None)]), START, LATER
        )

    def test_a_decision_with_a_time_of_no_zone_counts_as_made_since(self) -> None:
        """A tree written by hand may hold one: it is not compared, and not a crash."""
        until = _until({"kind": "rounds", "rounds": 1})
        no_zone = datetime(2026, 12, 1, 9, 0)

        assert until.reached(
            _tree([_decision("start", "LIB-Q02", 0, no_zone)]), START, LATER
        )

    def test_an_answer_with_a_time_of_no_zone_counts_as_written_since(self) -> None:
        until = _until({"kind": "subject_answered"})
        no_zone = _answer(1, ["claim"], datetime(2026, 12, 1, 9, 0))

        assert until.reached(_tree(root_answers=[no_zone]), START, LATER)

    def test_a_time_ends_when_it_comes(self) -> None:
        until = _until({"kind": "time", "at": LATER})

        assert not until.reached(_tree(), START, LATER - timedelta(seconds=1))
        assert until.reached(_tree(), START, LATER)

    def test_the_subject_is_answered_once_no_sentence_of_it_is_left_open(self) -> None:
        until = _until({"kind": "subject_answered"})
        open_ = _answer(1, ["claim", "undetermined"], LATER)
        said = _answer(2, ["claim", "weakening"], LATER)

        assert not until.reached(_tree(), START, LATER)
        assert not until.reached(_tree(root_answers=[open_]), START, LATER)
        assert until.reached(_tree(root_answers=[open_, said]), START, LATER)

    def test_an_answer_written_before_the_start_does_not_end_it(self) -> None:
        until = _until({"kind": "subject_answered"})
        earlier = _answer(1, ["claim"], START - timedelta(days=1))

        assert not until.reached(_tree(root_answers=[earlier]), START, LATER)


class TestTheStateOfAScope:
    def test_a_scope_is_active_until_it_ends(self) -> None:
        assert _scope().state(_tree(), LATER) is DelegationState.active

    def test_a_scope_the_analyst_ended_is_stopped(self) -> None:
        scope = _scope(ended_at=LATER)

        assert scope.state(_tree(), LATER) is DelegationState.stopped

    def test_a_scope_that_reached_its_end_is_finished(self) -> None:
        scope = _scope(until={"kind": "time", "at": LATER})

        assert scope.state(_tree(), LATER) is DelegationState.finished

    def test_a_scope_cannot_end_before_it_started(self) -> None:
        with pytest.raises(ValidationError, match="ended_at"):
            _scope(ended_at=START - timedelta(seconds=1))


class TestTheRecordKeepsEveryScope:
    """ADR-0086 1: one file per theme, appended to."""

    def _record(self, scopes: list[dict]) -> Delegation:
        return Delegation.model_validate({"theme_id": "LIB", "scopes": scopes})

    def test_only_the_last_scope_may_be_open(self) -> None:
        open_ = _scope().model_dump()
        with pytest.raises(ValidationError, match="only the last scope"):
            self._record([open_, _scope(started_at=LATER).model_dump()])

    def test_a_scope_starts_after_the_one_before_ended(self) -> None:
        first = _scope(ended_at=LATER).model_dump()
        with pytest.raises(ValidationError, match="before the scope"):
            self._record([first, _scope(started_at=START).model_dump()])

    def test_the_current_scope_is_the_last(self) -> None:
        first = _scope(ended_at=LATER).model_dump()
        second = _scope(gates=["next_question"], started_at=LATER).model_dump()

        current = self._record([first, second]).current()

        assert current.gates == [DelegatedGate.next_question]

    def test_a_record_names_a_theme_and_holds_a_scope(self) -> None:
        with pytest.raises(ValidationError):
            Delegation.model_validate({"theme_id": "lib", "scopes": [_scope()]})
        with pytest.raises(ValidationError):
            self._record([])


def _reason(**over: object) -> dict:
    data: dict = {
        "problem": "取消を含めるか決める",
        "options": ["含める", "除く"],
        "deciding_criterion": "取消は延長で変わらない",
        "cites": ["LIB-H01-E01"],
    }
    return data | over


def _judgment(**over: object) -> dict:
    data: dict = {
        "id": "LIB-J01",
        "gate": "endings",
        "targets": ["LIB-H01"],
        "reason": _reason(),
        "created_at": LATER,
    }
    return data | over


def _judged(*judgments: dict, gates: list[str] | None = None) -> Delegation:
    scope = _scope(gates=gates or ["endings", "strength"], judgments=list(judgments))
    return Delegation.model_validate(
        {"theme_id": "LIB", "scopes": [scope.model_dump()]}
    )


class TestAJudgmentCannotBeWrittenWithoutItsReason:
    """US-3 AC: who decided and why is on record."""

    def test_a_judgment_without_a_reason_is_refused(self) -> None:
        data = _judgment()
        del data["reason"]
        with pytest.raises(ValidationError, match="reason"):
            DelegatedJudgment.model_validate(data)

    @pytest.mark.parametrize("field", ["problem", "deciding_criterion"])
    @pytest.mark.parametrize("blank", ["", "  "])
    def test_a_reason_needs_its_problem_and_its_criterion(
        self, field: str, blank: str
    ) -> None:
        with pytest.raises(ValidationError, match=field):
            JudgmentReason.model_validate(_reason(**{field: blank}))

    def test_a_reason_without_options_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="options"):
            JudgmentReason.model_validate({**_reason(), "options": None})

    def test_a_reason_with_fewer_than_two_options_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="options"):
            JudgmentReason.model_validate(_reason(options=["含める"]))

    def test_an_option_may_not_be_blank_or_named_twice(self) -> None:
        with pytest.raises(ValidationError, match="options"):
            JudgmentReason.model_validate(_reason(options=["含める", " "]))
        with pytest.raises(ValidationError, match="twice"):
            JudgmentReason.model_validate(_reason(options=["含める", "含める"]))

    def test_a_cite_named_twice_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="twice"):
            JudgmentReason.model_validate(_reason(cites=["LIB-H01-E01"] * 2))

    def test_the_texts_that_may_state_a_number(self) -> None:
        reason = JudgmentReason.model_validate(_reason())

        assert reason.texts() == [
            "取消を含めるか決める",
            "含める",
            "除く",
            "取消は延長で変わらない",
        ]

    def test_a_judgment_names_at_least_one_target(self) -> None:
        with pytest.raises(ValidationError, match="targets"):
            DelegatedJudgment.model_validate(_judgment(targets=[]))

    def test_a_target_may_not_be_blank_or_named_twice(self) -> None:
        with pytest.raises(ValidationError, match="targets"):
            DelegatedJudgment.model_validate(_judgment(targets=[" "]))
        with pytest.raises(ValidationError, match="twice"):
            DelegatedJudgment.model_validate(_judgment(targets=["LIB-H01"] * 2))

    def test_a_judgment_has_a_time_with_a_zone(self) -> None:
        with pytest.raises(ValidationError, match="created_at"):
            DelegatedJudgment.model_validate(
                _judgment(created_at="2026-12-08T10:00:00")
            )


class TestAJudgmentLivesUnderItsScope:
    def test_a_judgment_of_a_gate_the_scope_does_not_hold_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="gate"):
            _judged(_judgment(gate="next_question"))

    def test_the_judgments_are_listed_across_scopes_in_order(self) -> None:
        first = _scope(ended_at=LATER, judgments=[_judgment(id="LIB-J01")]).model_dump()
        second = _scope(
            started_at=LATER,
            judgments=[_judgment(id="LIB-J02", created_at=LATER)],
        ).model_dump()
        record = Delegation.model_validate(
            {"theme_id": "LIB", "scopes": [first, second]}
        )

        assert [j.id for j in record.judgments()] == ["LIB-J01", "LIB-J02"]
        assert record.judgment("LIB-J02") is not None
        assert record.judgment("LIB-J03") is None

    def test_a_judgment_id_names_the_theme_and_a_number(self) -> None:
        for bad in ("LIB-J1", "GYM-J01", "LIB-H01", "J01"):
            with pytest.raises(ValidationError, match="id"):
                _judged(_judgment(id=bad))

    def test_a_judgment_id_is_not_used_twice_across_scopes(self) -> None:
        first = _scope(ended_at=LATER, judgments=[_judgment()]).model_dump()
        second = _scope(started_at=LATER, judgments=[_judgment()]).model_dump()
        with pytest.raises(ValidationError, match="twice"):
            Delegation.model_validate({"theme_id": "LIB", "scopes": [first, second]})

    def test_a_cite_of_another_theme_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="cite"):
            _judged(_judgment(reason=_reason(cites=["GYM-H01-E01"])))

    def test_a_cite_that_is_not_an_event_id_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="cite"):
            _judged(_judgment(reason=_reason(cites=["LIB-H01"])))

    def test_a_scope_without_judgments_is_written_as_it_always_was(self) -> None:
        written = _judged().model_dump(mode="json", exclude_none=True)

        assert "judgments" not in written["scopes"][0]

    def test_a_scope_with_judgments_is_written_with_them(self) -> None:
        written = _judged(_judgment()).model_dump(mode="json", exclude_none=True)

        assert written["scopes"][0]["judgments"][0]["id"] == "LIB-J01"
        assert Delegation.model_validate(written) == _judged(_judgment())


def _review(target: str, *touches: str) -> dict:
    points = [{"text": "分母が違う", "touches": list(touches)}] if touches else []
    return {"kind": "result_review", "target": target, "points": points}


class TestASetAsideIsAnsweredByALaterJudgmentOfTheSameDesign:
    """ADR-0103 5: a set-aside is read first until the same analysis is ended again."""

    def test_a_later_judgment_of_its_gate_on_the_design_ends_it_again(self) -> None:
        record = _judged(
            _judgment(checks=[_review("LIB-H01")]),
            _judgment(id="LIB-J02", checks=[_review("LIB-H01")]),
        )

        assert record.ended_again(record.judgments()[0], "LIB-H01")

    def test_a_later_judgment_on_another_target_of_a_bundle_does_not(self) -> None:
        record = _judged(
            _judgment(
                targets=["LIB-H01", "LIB-H02"],
                checks=[_review("LIB-H01"), _review("LIB-H02")],
            ),
            _judgment(id="LIB-J02", checks=[_review("LIB-H01")]),
        )

        assert not record.ended_again(record.judgments()[0], "LIB-H02")

    def test_the_last_judgment_is_not_ended_again(self) -> None:
        record = _judged(_judgment(checks=[_review("LIB-H01")]))

        assert not record.ended_again(record.judgments()[0], "LIB-H01")


class TestAJudgmentStaysHeldUntilALaterOneOfItsGatePassed:
    """US-5 AC 3: what a later judgment settled is no longer read first."""

    def test_a_judgment_whose_check_failed_is_still_held(self) -> None:
        record = _judged(_judgment(checks=[_review("LIB-H01", "denominator")]))

        assert record.still_held(record.judgments()[0])

    def test_a_later_judgment_of_its_gate_that_passed_settles_it(self) -> None:
        record = _judged(
            _judgment(checks=[_review("LIB-H01", "denominator")]),
            _judgment(id="LIB-J02", checks=[_review("LIB-H01")]),
        )

        assert not record.still_held(record.judgments()[0])

    def test_a_later_judgment_that_failed_again_settles_nothing(self) -> None:
        record = _judged(
            _judgment(checks=[_review("LIB-H01", "denominator")]),
            _judgment(id="LIB-J02", checks=[_review("LIB-H01", "grain")]),
        )

        assert record.still_held(record.judgments()[0])

    def test_a_later_judgment_on_another_target_settles_nothing(self) -> None:
        record = _judged(
            _judgment(checks=[_review("LIB-H01", "denominator")]),
            _judgment(id="LIB-J02", targets=["LIB-H02"], checks=[_review("LIB-H02")]),
        )

        assert record.still_held(record.judgments()[0])

    def test_a_judgment_whose_checks_passed_is_not_held(self) -> None:
        record = _judged(_judgment(checks=[_review("LIB-H01")]))

        assert not record.still_held(record.judgments()[0])

    def test_a_judgment_without_checks_is_not_held(self) -> None:
        """Nothing checked it, so nothing held it back (US-5 AC 3)."""
        record = _judged(_judgment(checks=[]))

        assert not record.still_held(record.judgments()[0])

    def test_a_judgment_with_one_check_that_failed_among_passed_ones_is_held(
        self,
    ) -> None:
        record = _judged(
            _judgment(
                targets=["LIB-H01", "LIB-H02"],
                checks=[_review("LIB-H01"), _review("LIB-H02", "grain")],
            )
        )

        assert record.still_held(record.judgments()[0])
