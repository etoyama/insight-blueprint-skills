"""The record of the runs of a notebook (Epic 41, Story 41.1).

US-1 AC 5: the record cannot hold a row value. US-3 AC 3: a change of the
data_scope of the design makes the last run not current.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from insight_blueprint.models.check import design_digest, file_digest
from insight_blueprint.models.design import DECLARED_KEYS
from insight_blueprint.models.run import (
    DECLARED_KINDS,
    OBSERVED_NAMES,
    STEP_MARKS,
    CapturedStep,
    DiffKind,
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
    JoinRecord,
    PrimarySnapshot,
    RunCapture,
    RunLog,
    RunRecord,
    RunStanding,
    ScanCount,
    ScanKind,
    primary_moved,
    safe_label,
)

DESIGN: dict[str, Any] = {
    "id": "LIB-H01",
    "title": "Holding books longer",
    "status": "analyzing",
    "metrics": [{"target": "wait_days_gap"}],
    "updated_at": "2026-11-28T10:00:00+09:00",
    "analysis_started_at": "2026-11-28T10:00:00+09:00",
}


def _result(
    outcome: InvariantOutcome = InvariantOutcome.broken, **more: Any
) -> InvariantResult:
    fields: dict[str, Any] = {
        "layer": InvariantLayer.C,
        "kind": "grain_unique",
        "outcome": outcome,
    }
    return InvariantResult(**(fields | more))


def _record(number: int = 1, **more: Any) -> RunRecord:
    fields: dict[str, Any] = {
        "number": number,
        "notebook_digest": "n",
        "verdict_digest": None,
        "design_digest": "d",
        "closed": True,
    }
    return RunRecord(**(fields | more))


class TestEnums:
    def test_each_enum_holds_exactly_its_members(self) -> None:
        assert [m.value for m in InvariantLayer] == ["A", "B", "C", "D", "E"]
        assert [m.value for m in InvariantOutcome] == [
            "held",
            "broken",
            "not_checkable",
        ]
        assert [m.value for m in DiffKind] == ["F1", "F2", "F3", "outside"]
        assert [m.value for m in ScanKind] == [
            "secret",
            "personal",
            "connection",
            "small_group",
        ]
        assert [m.value for m in RunStanding] == [
            "broken",
            "untouched",
            "outside",
            "unexplained",
            "primary_moved",
            "fixed",
        ]


class TestSafeLabel:
    @pytest.mark.parametrize("text", ["継続率", "user_id", "a.b:c-d", "x" * 64])
    def test_a_label_that_fits_is_kept(self, text: str) -> None:
        assert safe_label(text) == text

    @pytest.mark.parametrize(
        "text", ["", "a b", "a@b", "x" * 65, "a\n", None, 3, ["a"]]
    )
    def test_anything_else_becomes_empty(self, text: object) -> None:
        assert safe_label(text) == ""


class TestInvariantResult:
    @pytest.mark.parametrize("label", ["継続率", "user_id", "a.b:c-d", ""])
    def test_it_takes_a_label_that_fits(self, label: str) -> None:
        assert _result(label=label).label == label

    @pytest.mark.parametrize("label", ["a b", "a@b", "x" * 65, "a\n"])
    def test_it_refuses_a_label_that_does_not_fit(self, label: str) -> None:
        with pytest.raises(ValidationError):
            _result(label=label)

    @pytest.mark.parametrize("kind", ["", "Grain", "1a", "a-b", "a" * 65, "a\n"])
    def test_it_refuses_a_kind_that_is_not_a_name(self, kind: str) -> None:
        with pytest.raises(ValidationError):
            _result(kind=kind)

    def test_it_takes_numbers_by_name(self) -> None:
        got = _result(observed={"duplicated": 2, "share": 0.5})
        assert got.observed == {"duplicated": 2, "share": 0.5}

    @pytest.mark.parametrize(
        "observed",
        [
            {"rows": "x"},
            {"rows": True},
            {"rows": float("nan")},
            {"rows": float("inf")},
            {"rows": float("-inf")},
            {"rows": [1]},
        ],
    )
    def test_it_refuses_an_observed_value_that_is_not_a_finite_number(
        self, observed: dict[str, Any]
    ) -> None:
        with pytest.raises(ValidationError):
            _result(observed=observed)

    @pytest.mark.parametrize("name", sorted(OBSERVED_NAMES))
    def test_it_takes_each_name_of_the_closed_list(self, name: str) -> None:
        assert _result(observed={name: 1}).observed == {name: 1}

    @pytest.mark.parametrize(
        "name", ["max", "min", "key_value", "user_id", "Rows", "rows ", "a b", ""]
    )
    def test_it_refuses_an_observed_name_outside_the_closed_list(
        self, name: str
    ) -> None:
        # A free name could carry a value of a row (a maximum, a key).
        with pytest.raises(ValidationError, match="observed"):
            _result(observed={name: 1})

    def test_the_closed_list_names_counts_only(self) -> None:
        assert not {"max", "min", "value", "mean"} & OBSERVED_NAMES
        assert all(re.fullmatch(r"[a-z][a-z0-9_]{0,63}", n) for n in OBSERVED_NAMES)

    @pytest.mark.parametrize("field", ["values", "reason"])
    def test_it_cannot_hold_a_row_value(self, field: str) -> None:
        with pytest.raises(ValidationError):
            _result(**{field: "secret reason"})

    def test_it_is_frozen(self) -> None:
        with pytest.raises(ValidationError):
            _result().label = "x"  # type: ignore[misc]


class TestSmallModels:
    def test_a_snapshot_refuses_a_value_that_is_not_finite(self) -> None:
        with pytest.raises(ValidationError):
            PrimarySnapshot(value=float("nan"))

    def test_a_snapshot_refuses_an_unknown_judgment(self) -> None:
        with pytest.raises(ValidationError):
            PrimarySnapshot(judgment="maybe")  # type: ignore[arg-type]

    def test_a_snapshot_refuses_a_float_sample_size(self) -> None:
        with pytest.raises(ValidationError):
            PrimarySnapshot(sample_size=12.0)  # type: ignore[arg-type]

    def test_a_scan_count_is_not_negative(self) -> None:
        with pytest.raises(ValidationError):
            ScanCount(kind=ScanKind.secret, count=-1)

    def test_a_capture_holds_its_defaults(self) -> None:
        capture = RunCapture()
        assert capture.steps == [] and capture.raw_rows is None


class TestRunRecord:
    def test_the_number_starts_at_one(self) -> None:
        with pytest.raises(ValidationError):
            _record(0)

    def test_the_base_run_is_none_or_a_run_up_to_this_one(self) -> None:
        assert _record(2, base_run=2).base_run == 2
        for bad in (0, 3):
            with pytest.raises(ValidationError):
                _record(2, base_run=bad)

    def test_a_kind_is_held_once_in_enum_order(self) -> None:
        ok = _record(2, base_run=1, diff_from_base=[DiffKind.F1, DiffKind.outside])
        assert ok.diff_from_base == [DiffKind.F1, DiffKind.outside]
        for bad in (
            [DiffKind.F1, DiffKind.F1],
            [DiffKind.outside, DiffKind.F1],
        ):
            with pytest.raises(ValidationError):
                _record(2, base_run=1, diff_from_base=bad)

    def test_a_diff_needs_a_base_that_is_another_run(self) -> None:
        with pytest.raises(ValidationError):
            _record(2, diff_from_base=[DiffKind.F1])
        with pytest.raises(ValidationError):
            _record(2, base_run=2, diff_from_base=[DiffKind.F1])

    def test_broken_lists_the_broken_results(self) -> None:
        held, broke = _result(InvariantOutcome.held), _result()
        assert _record(results=[held, broke]).broken() == [broke]


class TestRunLog:
    def test_the_runs_are_numbered_in_order(self) -> None:
        RunLog(design_id="D", runs=[_record(1), _record(2)])
        with pytest.raises(ValidationError):
            RunLog(design_id="D", runs=[_record(2)])
        with pytest.raises(ValidationError):
            RunLog(design_id="D", runs=[_record(1), _record(1)])

    def test_run_gives_a_run_by_number_and_refuses_an_absent_one(self) -> None:
        log = RunLog(design_id="D", runs=[_record(1)])
        assert log.run(1).number == 1
        with pytest.raises(ValueError, match="no run 2"):
            log.run(2)

    def test_an_empty_log_has_no_latest_no_standing_and_nothing_broken(self) -> None:
        log = RunLog(design_id="D")
        assert log.latest() is None
        assert log.standing() is None
        assert log.broken() == []


class TestIsCurrent:
    VERDICT = b'{"metrics": {}}'
    NOTEBOOK = b"# %% imports\n"

    def _log(self) -> RunLog:
        return RunLog(
            design_id="D",
            runs=[
                _record(
                    notebook_digest=file_digest(self.NOTEBOOK),
                    verdict_digest=file_digest(self.VERDICT),
                    design_digest=design_digest(DESIGN),
                )
            ],
        )

    def test_it_is_current_for_the_files_it_ran(self) -> None:
        assert self._log().is_current(
            verdict=self.VERDICT, notebook=self.NOTEBOOK, design=DESIGN
        )

    def test_it_is_not_current_once_a_file_changed(self) -> None:
        log = self._log()
        assert not log.is_current(verdict=b"{}", notebook=self.NOTEBOOK, design=DESIGN)
        assert not log.is_current(verdict=None, notebook=self.NOTEBOOK, design=DESIGN)
        assert not log.is_current(
            verdict=self.VERDICT, notebook=b"# changed", design=DESIGN
        )

    def test_a_missing_notebook_is_never_current(self) -> None:
        assert not self._log().is_current(
            verdict=self.VERDICT, notebook=None, design=DESIGN
        )

    def test_a_run_without_a_verdict_is_current_while_there_is_none(self) -> None:
        log = RunLog(
            design_id="D",
            runs=[
                _record(
                    notebook_digest=file_digest(self.NOTEBOOK),
                    design_digest=design_digest(DESIGN),
                )
            ],
        )
        assert log.is_current(verdict=None, notebook=self.NOTEBOOK, design=DESIGN)
        assert not log.is_current(
            verdict=self.VERDICT, notebook=self.NOTEBOOK, design=DESIGN
        )

    def test_a_change_of_the_data_scope_alone_is_not_current(self) -> None:
        scoped = DESIGN | {"data_scope": {"grain_keys": ["user_id"]}}
        assert not self._log().is_current(
            verdict=self.VERDICT, notebook=self.NOTEBOOK, design=scoped
        )

    def test_a_change_of_the_status_alone_stays_current(self) -> None:
        moved = DESIGN | {"status": "in_review"}
        assert self._log().is_current(
            verdict=self.VERDICT, notebook=self.NOTEBOOK, design=moved
        )

    def test_without_a_run_it_is_not_current(self) -> None:
        assert not RunLog(design_id="D").is_current(
            verdict=None, notebook=self.NOTEBOOK, design=DESIGN
        )


Step = tuple[bool, str, str, bool]


def _step(broken: bool, notebook: str, design: str = "d", after: bool = False) -> Step:
    return (broken, notebook, design, after)


def _differ(table: dict[tuple[str, str], list[DiffKind]]) -> Callable[..., Any]:
    def diff_for(base_notebook: str, notebook: str) -> list[DiffKind]:
        return table.get((base_notebook, notebook), [DiffKind.outside])

    return diff_for


def _build(steps: list[Step], table: dict[tuple[str, str], list[DiffKind]]) -> RunLog:
    log = RunLog(design_id="D")
    diff_for = _differ(table)
    for broken, notebook, design, after in steps:
        log = log.appended(
            notebook_digest=notebook,
            # A run that wrote no verdict cannot be compared: say each wrote one.
            verdict_digest="v",
            design_digest=design,
            closed=True,
            results=[_result()] if broken else [_result(InvariantOutcome.held)],
            primary=[],
            scan=[],
            after_answer=after,
            diff=lambda base, nb=notebook: diff_for(base.notebook_digest, nb),
        )
    return log


B, OK = True, False
F1, F2, F3, OUT = DiffKind.F1, DiffKind.F2, DiffKind.F3, DiffKind.outside
S = RunStanding

SCENARIOS = [
    pytest.param([_step(OK, "a")], {}, None, [], S.untouched, id="first run holds"),
    pytest.param([_step(B, "a")], {}, 1, [], S.broken, id="first run breaks"),
    pytest.param(
        [_step(B, "a"), _step(OK, "b")],
        {("a", "b"): [F1]},
        1,
        [F1],
        S.fixed,
        id="fixed by F1",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "b")],
        {("a", "b"): [F1, F3]},
        1,
        [F1, F3],
        S.fixed,
        id="fixed by two kinds",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "b")],
        {("a", "b"): [OUT]},
        1,
        [OUT],
        S.outside,
        id="gone by an outside diff",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "a")],
        {},
        1,
        [],
        S.unexplained,
        id="gone with no diff",
    ),
    pytest.param(
        [_step(B, "a"), _step(B, "b")],
        {("a", "b"): [F1]},
        1,
        [F1],
        S.broken,
        id="still broken after F1",
    ),
    pytest.param(
        [_step(B, "a"), _step(B, "b"), _step(OK, "c")],
        {("a", "b"): [F1], ("a", "c"): [F1, F2]},
        1,
        [F1, F2],
        S.fixed,
        id="second fix on top",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "b"), _step(OK, "b")],
        {("a", "b"): [F1]},
        1,
        [F1],
        S.fixed,
        id="rerun of the fixed notebook",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "b"), _step(OK, "c")],
        {("a", "b"): [F1], ("a", "c"): [OUT]},
        1,
        [OUT],
        S.outside,
        id="rewritten outside after passing",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "b"), _step(OK, "b")],
        {("a", "b"): [OUT]},
        1,
        [OUT],
        S.outside,
        id="rerun does not clear outside",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "b"), _step(OK, "c")],
        {("a", "b"): [OUT], ("a", "c"): [F1, OUT]},
        1,
        [F1, OUT],
        S.outside,
        id="a later F1 does not clear outside",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "b"), _step(B, "a")],
        {("a", "b"): [F1]},
        1,
        [],
        S.broken,
        id="reverted to the base",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "b"), _step(B, "a"), _step(OK, "b")],
        {("a", "b"): [F1]},
        1,
        [F1],
        S.fixed,
        id="reverted then fixed again",
    ),
    pytest.param(
        [_step(B, "a", "d1"), _step(OK, "a", "d2")],
        {},
        1,
        [OUT],
        S.outside,
        id="declaration changed, same notebook",
    ),
    pytest.param(
        [_step(B, "a", "d1"), _step(OK, "b", "d2")],
        {("a", "b"): [F1]},
        1,
        [F1, OUT],
        S.outside,
        id="declaration changed with F1",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "b"), _step(OK, "c", after=True)],
        {("a", "b"): [OUT]},
        None,
        [],
        S.untouched,
        id="after the answer, holds",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "b"), _step(B, "c", after=True)],
        {("a", "b"): [OUT]},
        3,
        [],
        S.broken,
        id="after the answer, breaks",
    ),
    pytest.param(
        [
            _step(B, "a"),
            _step(OK, "b"),
            _step(B, "c", after=True),
            _step(OK, "d"),
        ],
        {("a", "b"): [OUT], ("c", "d"): [F2]},
        3,
        [F2],
        S.fixed,
        id="after the answer, breaks, fixed",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "b"), _step(OK, "c", after=True)],
        {("a", "b"): [F1]},
        None,
        [],
        S.untouched,
        id="after the answer on a fixed run",
    ),
    pytest.param(
        [_step(OK, "a"), _step(B, "b")],
        {},
        2,
        [],
        S.broken,
        id="break shows on a later run",
    ),
    pytest.param(
        [_step(OK, "a"), _step(B, "b"), _step(OK, "a")],
        {("b", "a"): [OUT]},
        2,
        [OUT],
        S.outside,
        id="break undone by going back",
    ),
    pytest.param(
        [_step(B, "a"), _step(OK, "b"), _step(OK, "b"), _step(B, "c")],
        {("a", "b"): [F1], ("a", "c"): [F2]},
        1,
        [F2],
        S.broken,
        id="base is inherited over a clean run",
    ),
    pytest.param(
        [_step(B, "a", after=True)],
        {},
        1,
        [],
        S.broken,
        id="after_answer on the first run",
    ),
    pytest.param(
        [_step(B, "a"), _step(B, "a")],
        {},
        1,
        [],
        S.broken,
        id="same notebook breaks twice",
    ),
    pytest.param(
        [_step(OK, "a"), _step(OK, "b")],
        {},
        None,
        [],
        S.untouched,
        id="no base, later runs stay untouched",
    ),
    pytest.param(
        [
            _step(B, "a"),
            _step(OK, "b"),
            _step(OK, "c", after=True),
            _step(B, "d"),
        ],
        {("a", "b"): [OUT]},
        4,
        [],
        S.broken,
        id="new break after the answer keeps its own base",
    ),
    pytest.param(
        [
            _step(B, "a"),
            _step(OK, "b"),
            _step(B, "c", after=True),
            _step(B, "d"),
            _step(OK, "e"),
        ],
        {("c", "d"): [F1], ("c", "e"): [F1]},
        3,
        [F1],
        S.fixed,
        id="after the answer inherits again afterwards",
    ),
]


class TestStanding:
    @pytest.mark.parametrize(
        ("steps", "table", "base_run", "diff", "standing"), SCENARIOS
    )
    def test_the_last_run_reads_as_the_scenario_says(
        self,
        steps: list[Step],
        table: dict[tuple[str, str], list[DiffKind]],
        base_run: int | None,
        diff: list[DiffKind],
        standing: RunStanding,
    ) -> None:
        last = _build(steps, table).latest()
        assert last is not None
        assert (last.base_run, last.diff_from_base) == (base_run, diff)
        assert _build(steps, table).standing() == standing

    def _append(self, log: RunLog, notebook: str, verdict: str | None) -> RunLog:
        return log.appended(
            notebook_digest=notebook,
            verdict_digest=verdict,
            design_digest="d",
            closed=verdict is not None,
            results=[_result()],
            primary=[],
            scan=[],
            after_answer=False,
            diff=lambda base: [DiffKind.outside],
        )

    def test_a_broken_run_that_wrote_no_verdict_is_no_base(self) -> None:
        # It gave the analyst no number to keep: the agent is still writing the notebook.
        log = self._append(RunLog(design_id="D"), "a", None)
        assert log.runs[-1].base_run is None
        assert log.standing() is RunStanding.broken

    def test_the_first_broken_run_that_wrote_a_verdict_is_the_base(self) -> None:
        log = self._append(RunLog(design_id="D"), "a", None)
        log = self._append(log, "b", "v")
        assert (log.runs[-1].base_run, log.runs[-1].diff_from_base) == (2, [])
        log = self._append(log, "c", None)
        assert (log.runs[-1].base_run, log.runs[-1].diff_from_base) == (2, [OUT])

    def test_diff_is_not_called_when_the_notebook_is_the_base_notebook(self) -> None:
        calls: list[RunRecord] = []

        def diff(base: RunRecord) -> Iterable[DiffKind]:
            calls.append(base)
            return [DiffKind.F1]

        log = _build([_step(B, "a")], {})
        log.appended(
            notebook_digest="a",
            verdict_digest=None,
            design_digest="d",
            closed=True,
            results=[],
            primary=[],
            scan=[],
            after_answer=False,
            diff=diff,
        )
        assert calls == []

    def test_diff_is_not_called_for_a_run_that_is_its_own_base(self) -> None:
        def diff(base: RunRecord) -> Iterable[DiffKind]:
            raise AssertionError("called")

        RunLog(design_id="D").appended(
            notebook_digest="a",
            verdict_digest=None,
            design_digest="d",
            closed=True,
            results=[_result()],
            primary=[],
            scan=[],
            after_answer=False,
            diff=diff,
        )

    def test_appended_keeps_the_earlier_runs_as_they_were(self) -> None:
        steps = [_step(B, "a"), _step(OK, "b"), _step(B, "a")]
        table = {("a", "b"): [F1]}
        for cut in (1, 2):
            before = _build(steps[:cut], table)
            after = _build(steps[: cut + 1], table)
            assert [r.model_dump() for r in after.runs[:cut]] == [
                r.model_dump() for r in before.runs
            ]
            assert len(after.runs) == cut + 1

    def test_a_fix_that_moves_the_judgment_of_the_primary_metric_is_no_fix(
        self,
    ) -> None:
        def run(log: RunLog, notebook: str, broken: bool, judgment: str) -> RunLog:
            return log.appended(
                notebook_digest=notebook,
                verdict_digest="v",
                design_digest="d",
                closed=True,
                results=[_result() if broken else _result(InvariantOutcome.held)],
                primary=[_snap(judgment)],
                scan=[],
                after_answer=False,
                diff=lambda base: [F1],
            )

        base = run(RunLog(design_id="D"), "a", True, "supported")
        assert run(base, "b", False, "supported").standing() == RunStanding.fixed
        assert run(base, "b", False, "rejected").standing() == RunStanding.primary_moved


def _verdict_run(*primary: PrimarySnapshot, written: bool = True) -> RunRecord:
    return _record(verdict_digest="v" if written else None, primary=list(primary))


def _snap(
    judgment: str | None = "supported", value: float | None = 1.0, size: int | None = 10
) -> PrimarySnapshot:
    return PrimarySnapshot.model_validate(
        {"value": value, "judgment": judgment, "sample_size": size}
    )


class TestPrimaryMoved:
    """US-2 AC 4: a fix that moves the verdict of the primary metric is not a fix."""

    def test_the_same_judgment_and_size_is_not_moved(self) -> None:
        assert not primary_moved(_verdict_run(_snap()), _verdict_run(_snap()))

    def test_only_the_value_differing_is_not_moved(self) -> None:
        assert not primary_moved(
            _verdict_run(_snap(value=1.0)), _verdict_run(_snap(value=9.5))
        )

    def test_a_base_run_without_a_verdict_is_moved(self) -> None:
        assert primary_moved(_verdict_run(written=False), _verdict_run(_snap()))

    def test_a_latest_run_without_a_verdict_is_moved(self) -> None:
        assert primary_moved(_verdict_run(_snap()), _verdict_run(written=False))

    def test_two_runs_without_a_verdict_are_moved(self) -> None:
        assert primary_moved(_verdict_run(written=False), _verdict_run(written=False))

    def test_a_different_number_of_primary_metrics_is_moved(self) -> None:
        assert primary_moved(_verdict_run(_snap()), _verdict_run(_snap(), _snap()))

    def test_a_judgment_that_changed_is_moved(self) -> None:
        assert primary_moved(
            _verdict_run(_snap("supported")), _verdict_run(_snap("rejected"))
        )

    def test_a_judgment_the_base_did_not_have_is_moved(self) -> None:
        assert primary_moved(_verdict_run(_snap(None)), _verdict_run(_snap(None)))

    def test_a_sample_size_that_changed_is_moved(self) -> None:
        assert primary_moved(_verdict_run(_snap(size=10)), _verdict_run(_snap(size=9)))

    def test_a_sample_size_that_went_is_moved(self) -> None:
        assert primary_moved(
            _verdict_run(_snap(size=10)), _verdict_run(_snap(size=None))
        )

    def test_a_sample_size_the_base_did_not_write_may_be_written(self) -> None:
        assert not primary_moved(
            _verdict_run(_snap(size=None)), _verdict_run(_snap(size=12))
        )

    def test_the_second_of_two_metrics_is_compared_by_place(self) -> None:
        base = _verdict_run(_snap("supported"), _snap("rejected"))
        assert primary_moved(base, _verdict_run(_snap("supported"), _snap("supported")))
        assert not primary_moved(
            base, _verdict_run(_snap("supported"), _snap("rejected"))
        )


class TestWhenARunHappened:
    def test_a_run_has_no_time_unless_told(self) -> None:
        assert _record().created_at is None

    def test_a_run_holds_a_time_with_its_zone(self) -> None:
        at = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
        assert _record(created_at=at).created_at == at

    def test_a_time_without_a_zone_is_refused(self) -> None:
        with pytest.raises(ValidationError):
            _record(created_at=datetime(2026, 12, 15, 9, 0))

    def test_appended_stamps_the_run_with_the_time_it_is_given(self) -> None:
        at = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
        log = RunLog(design_id="D").appended(
            notebook_digest="a",
            verdict_digest=None,
            design_digest="d",
            closed=True,
            results=[],
            primary=[],
            scan=[],
            after_answer=False,
            diff=lambda base: [],
            created_at=at,
        )
        assert log.runs[0].created_at == at

    def test_appended_without_a_time_leaves_it_unknown(self) -> None:
        assert _build([_step(B, "a")], {}).runs[0].created_at is None

    def test_a_record_with_a_time_reads_back_from_json(self) -> None:
        at = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
        run = _record(created_at=at)
        assert RunRecord.model_validate(run.model_dump(mode="json")) == run


class TestACaptureSpeaksForLayerCOnly:
    """ADR-0100 5: the command evaluates the other layers from files the notebook cannot speak for."""

    def _result(self, layer: str) -> dict[str, Any]:
        return {"layer": layer, "kind": "grain_unique", "outcome": "held"}

    def test_a_result_of_layer_c_is_taken(self) -> None:
        capture = RunCapture.model_validate({"declared": [self._result("C")]})
        assert [r.kind for r in capture.declared] == ["grain_unique"]

    @pytest.mark.parametrize("layer", ["A", "B", "D", "E"])
    def test_a_result_of_another_layer_is_refused(self, layer: str) -> None:
        with pytest.raises(ValidationError, match="layer C only"):
            RunCapture.model_validate({"declared": [self._result(layer)]})


class TestCapturedStepAndJoinRecord:
    def test_a_step_holds_counts_and_names_only(self) -> None:
        step = CapturedStep(rows_before=10, rows_after=8)
        assert step.function_name == "" and step.cell == "" and step.table == ""
        assert step.expands is False and step.mark == ""

    def test_a_step_is_refused_a_reason(self) -> None:
        with pytest.raises(ValidationError):
            CapturedStep.model_validate(
                {"rows_before": 1, "rows_after": 1, "reason": "free text"}
            )

    @pytest.mark.parametrize(
        "field, value",
        [
            ("function_name", "has space"),
            ("function_name", "x" * 129),
            ("cell", "1bad"),
            ("cell", "a" * 65),
            ("table", "has space"),
            ("mark", "free_name"),
            ("rows_before", -1),
            ("rows_after", 1.5),
        ],
    )
    def test_a_step_refuses_a_name_that_is_not_one(
        self, field: str, value: object
    ) -> None:
        with pytest.raises(ValidationError):
            CapturedStep.model_validate(
                {"rows_before": 1, "rows_after": 1, field: value}
            )

    def test_a_lambda_name_fits(self) -> None:
        assert CapturedStep(rows_before=1, rows_after=1, function_name="<lambda>")

    def test_the_marks_are_a_closed_list(self) -> None:
        assert STEP_MARKS == frozenset({"denominator"})

    def test_a_join_holds_counts_and_an_expectation(self) -> None:
        join = JoinRecord(
            expect="m:1",
            rows_left=3,
            rows_after=3,
            duplicated_left_keys=2,
            duplicated_right_keys=0,
        )
        assert join.expect == "m:1"

    def test_a_join_refuses_an_expectation_not_in_the_list(self) -> None:
        with pytest.raises(ValidationError):
            JoinRecord.model_validate(
                {
                    "expect": "1:m",
                    "rows_left": 1,
                    "rows_after": 1,
                    "duplicated_left_keys": 0,
                    "duplicated_right_keys": 0,
                }
            )

    def test_a_capture_holds_typed_steps_and_joins(self) -> None:
        capture = RunCapture.model_validate(
            {
                "steps": [{"rows_before": 2, "rows_after": 1}],
                "joins": [
                    {
                        "expect": "1:1",
                        "rows_left": 1,
                        "rows_after": 1,
                        "duplicated_left_keys": 0,
                        "duplicated_right_keys": 0,
                    }
                ],
                "clean_rows": 1,
            }
        )
        assert capture.steps[0].rows_after == 1 and capture.clean_rows == 1

    def test_a_capture_refuses_a_step_with_a_reason(self) -> None:
        with pytest.raises(ValidationError):
            RunCapture.model_validate(
                {"steps": [{"rows_before": 1, "rows_after": 1, "reason": "x"}]}
            )

    def test_the_declared_kinds_cover_the_declared_keys_exactly(self) -> None:
        # grain_keys answers for two kinds, so this is a set, not a partition.
        keys = {key for keys in DECLARED_KINDS.values() for key in keys}
        assert keys == set(DECLARED_KEYS)
