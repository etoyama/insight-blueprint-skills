"""``design_io run-again``: the run again of layer D (Epic 41, Story 41.10, US-1 AC 6).

A design whose sources are all local (CSV, DuckDB) runs its notebook once more
on the same input, and the new run records whether its verdict is the one the
run before wrote. A design that reads any other source is never run again: each
of its runs records layer D as not checkable. The launch of the notebook is the
fake of ``tests/test_design_run.py``; the real subprocess is run by
``tests/integration/test_design_run_again.py``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from filelock import FileLock

from insight_blueprint.models.check import CheckResult
from insight_blueprint.models.run import (
    DiffKind,
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
    RunCapture,
    RunLog,
    RunStanding,
)
from skills._shared import catalog_io, design_io, design_run, invariants
from skills._shared.check_invariants import invariants_item
from skills._shared.design_check import invariants_before_a_conclusion
from skills._shared.design_io import validate_schema
from tests import test_design_run as _run_tests
from tests.test_design_run import BROKEN, VERDICT, Launch, _notebook

# The fixtures of the run, shared by name so pytest finds them here.
insight = _run_tests.insight
launched = _run_tests.launched

LOCAL = {"type": "csv", "connection": {"file_path": "data/loans.csv"}}
COSTLY = {
    "type": "sql",
    "connection": {
        "provider": "bigquery",
        "project": "p",
        "dataset": "d",
        "table": "t",
    },
}
OTHER_VERDICT = json.dumps(
    {
        "conclusion": "c",
        "metrics": {"wait_days_gap": {"value": 2.7, "judgment": "supported"}},
    }
)


def _design(insight: Path, *sources: dict) -> str:
    # The local source is a file of the project, as the run again reads it.
    data = insight.parent / "data"
    data.mkdir(exist_ok=True)
    (data / "loans.csv").write_text("days\n7\n", encoding="utf-8")
    for number, source in enumerate(sources):
        catalog_io.create_source(
            id=f"src{number}",
            name=f"src{number}",
            type=source["type"],
            description="a synthetic source",
            connection=source.get("connection", {}),
            base_dir=insight,
        )
    design_id = design_io.create_design(
        theme_id="LIB",
        title="Holding books longer",
        hypothesis_statement="A longer hold shortens the wait",
        hypothesis_background="Seven days leave many unclaimed",
        methodology={"method": "difference of means"},
        metrics=[
            {
                "target": "wait_days_gap",
                "tier": "primary",
                "comparison": "supported at 2.0 days or more, rejected under 1.0 day",
            }
        ],
        source_ids=[f"src{number}" for number in range(len(sources))],
        base_dir=insight,
    )["id"]
    design_io.transition_status(design_id, "analyzing", insight)
    _notebook(insight, design_id)
    return design_id


def _log(insight: Path, design_id: str) -> RunLog:
    log = design_run.load_runs(design_id, insight)
    assert log is not None
    return log


def _layer_d(result: InvariantResult) -> bool:
    return result.layer is InvariantLayer.D


def _d_of(log: RunLog, number: int) -> list[InvariantResult]:
    return [r for r in log.run(number).results if _layer_d(r)]


class TestWhichDesignIsRunAgain:
    def test_a_run_of_a_design_that_reads_a_costly_source_says_layer_d_is_not_checkable(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL, COSTLY)
        launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        assert _d_of(_log(insight, design_id), 1) == [
            InvariantResult(
                layer=InvariantLayer.D,
                kind=invariants.AgainKind.source_not_local,
                outcome=InvariantOutcome.not_checkable,
            )
        ]

    def test_a_design_that_names_no_source_is_not_read_as_local(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        assert [r.kind for r in _d_of(_log(insight, design_id), 1)] == [
            invariants.AgainKind.source_not_local
        ]

    def test_a_source_missing_from_the_catalog_is_not_read_as_local(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL)
        (insight / "catalog" / "sources" / "src0.yaml").unlink()
        launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        assert [r.kind for r in _d_of(_log(insight, design_id), 1)] == [
            invariants.AgainKind.source_not_local
        ]

    def test_a_run_of_a_local_design_says_it_is_not_run_again_yet(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL, LOCAL)
        launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        assert _d_of(_log(insight, design_id), 1) == [
            InvariantResult(
                layer=InvariantLayer.D,
                kind=invariants.AgainKind.not_run_again_yet,
                outcome=InvariantOutcome.not_checkable,
            )
        ]

    def test_the_run_again_holds_layer_d_once(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL)
        launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        design_run.run_again(design_id, insight)
        assert [r.kind for r in _d_of(_log(insight, design_id), 2)] == [
            invariants.AgainKind.same_verdict_again
        ]

    def test_a_design_that_reads_a_costly_source_is_not_run_again(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, COSTLY)
        fake = launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        result = design_run.run_again(design_id, insight)
        assert result == {
            "design_id": design_id,
            "ran_again": False,
            "not_run_because": "not_local",
        }
        assert len(fake.calls) == 1
        assert len(_log(insight, design_id).runs) == 1


class TestTheRunAgain:
    def test_the_same_verdict_again_holds_in_a_new_run(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL)
        fake = launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        result = design_run.run_again(design_id, insight)
        assert result["ran_again"] is True and result["run"] == 2
        assert len(fake.calls) == 2
        log = _log(insight, design_id)
        assert _d_of(log, 2) == [
            InvariantResult(
                layer=InvariantLayer.D,
                kind=invariants.AgainKind.same_verdict_again,
                outcome=InvariantOutcome.held,
                observed={"metrics_moved": 0, "parts_moved": 0, "verdict_unread": 0},
            )
        ]
        assert log.standing() is RunStanding.untouched

    def test_the_order_of_the_keys_is_no_difference(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL)
        fake = launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        fake.verdict = json.dumps(dict(reversed(json.loads(VERDICT).items())))
        design_run.run_again(design_id, insight)
        assert [r.outcome for r in _d_of(_log(insight, design_id), 2)] == [
            InvariantOutcome.held
        ]

    def test_another_verdict_breaks_and_counts_what_moved(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL)
        fake = launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        moved = json.loads(OTHER_VERDICT) | {"conclusion": "another"}
        fake.verdict = json.dumps(moved)
        result = design_run.run_again(design_id, insight)
        log = _log(insight, design_id)
        assert _d_of(log, 2) == [
            InvariantResult(
                layer=InvariantLayer.D,
                kind=invariants.AgainKind.same_verdict_again,
                outcome=InvariantOutcome.broken,
                observed={"metrics_moved": 1, "parts_moved": 1, "verdict_unread": 0},
            )
        ]
        assert [b["kind"] for b in result["broken"]] == [
            invariants.AgainKind.same_verdict_again
        ]
        assert result["broken"][0]["fixable_by"] is None
        assert result["standing"] == "broken"
        # The verdict of the run again is the one on file, and the latest run names it.
        assert log.is_current(
            verdict=(insight / "notebooks" / f"{design_id}_verdict.json").read_bytes(),
            notebook=(insight / "notebooks" / f"{design_id}.py").read_bytes(),
            design=design_io.load_design(design_id, insight),
        )

    def test_a_break_of_the_run_again_is_no_base_of_later_fixes(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        # No agent fixes layer D; the run again of the next check finds it again.
        design_id = _design(insight, LOCAL)
        fake = launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        fake.verdict = OTHER_VERDICT
        design_run.run_again(design_id, insight)
        assert _log(insight, design_id).run(2).base_run is None
        assert not design_run.base_notebook_path(design_id, insight).exists()
        later = design_run.run_notebook(design_id, insight)
        assert (later["standing"], later["broken"]) == ("untouched", [])

    @pytest.mark.parametrize("second", [None, "{not json"])
    def test_a_run_again_that_writes_no_verdict_it_can_read_breaks(
        self, insight: Path, launched: Callable[..., Launch], second: str | None
    ) -> None:
        # The same input did not give the same verdict: 1 run in 2 wrote none.
        design_id = _design(insight, LOCAL)
        fake = launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        fake.verdict, fake.code = second, 1
        result = design_run.run_again(design_id, insight)
        assert result["ran_again"] is True and result["exit_code"] == 1
        assert _d_of(_log(insight, design_id), 2) == [
            InvariantResult(
                layer=InvariantLayer.D,
                kind=invariants.AgainKind.same_verdict_again,
                outcome=InvariantOutcome.broken,
                observed={"metrics_moved": 0, "parts_moved": 0, "verdict_unread": 1},
            )
        ]

    def test_a_fixed_run_run_again_keeps_its_base_and_its_kinds(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL)
        fake = launched(
            insight, design_id, verdict=VERDICT, capture=RunCapture(declared=[BROKEN])
        )
        design_run.run_notebook(design_id, insight)
        _notebook(insight, design_id, "# %% imports\nprint('fixed')\n")
        fake.capture = RunCapture()
        design_run.run_notebook(design_id, insight)
        before = _log(insight, design_id).run(2)
        design_run.run_again(design_id, insight)
        again = _log(insight, design_id).run(3)
        assert (again.base_run, again.diff_from_base) == (
            before.base_run,
            before.diff_from_base,
        )
        assert DiffKind.outside in again.diff_from_base


class TestTheCheckReadsARunAgainThatWroteNoVerdict:
    """M1: the verdict on file is the run before's, yet layer D broke."""

    def _broke_with_no_verdict(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> str:
        design_id = _design(insight, LOCAL)
        fake = launched(insight, design_id, verdict=VERDICT, capture=RunCapture())
        design_run.run_notebook(design_id, insight)
        fake.verdict, fake.code = None, 1
        design_run.run_again(design_id, insight)
        return design_id

    def test_it_says_the_break_and_no_file_rewritten(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = self._broke_with_no_verdict(insight, launched)
        item = invariants_before_a_conclusion(design_id, insight)
        assert item.result is CheckResult.differs
        assert item.note.startswith(
            "同じ入力で実行し直した結果（手元のデータソースだけ）: 合わなかった。"
        )
        assert "書き換わった" not in item.note

    def test_a_notebook_rewritten_since_is_said_as_well(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = self._broke_with_no_verdict(insight, launched)
        _notebook(insight, design_id, "# %% imports\nprint('changed')\n")
        item = invariants_before_a_conclusion(design_id, insight)
        assert item.result is CheckResult.differs
        assert "実行し直した結果" in item.note and "書き換わった" in item.note


class TestWhatMoved:
    def test_metrics_that_are_no_mapping_and_differ_count_as_a_metric(self) -> None:
        result = invariants.again_result({"metrics": [1]}, {"metrics": [2]})
        assert result.observed == {
            "metrics_moved": 1,
            "parts_moved": 0,
            "verdict_unread": 0,
        }


class TestARunAgainIsNoMaterialToStopFixing:
    """ADR-0104 4: no agent fixes layer D, so a run again gives no reason to stop fixing."""

    def test_a_break_of_layer_d_after_a_fix_that_held_keeps_the_fix(
        self,
        insight: Path,
        launched: Callable[..., Launch],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(
            design_run, "classify_diff", lambda before, after: [DiffKind.F1]
        )
        design_id = _design(insight, LOCAL)
        fake = launched(
            insight, design_id, verdict=VERDICT, capture=RunCapture(declared=[BROKEN])
        )
        design_run.run_notebook(design_id, insight)
        _notebook(insight, design_id, "# %% imports\nprint('fixed')\n")
        fake.capture = RunCapture()
        fixed = design_run.run_notebook(design_id, insight)
        assert (fixed["standing"], fixed["stop_fixing"]) == ("fixed", [])
        fake.verdict = OTHER_VERDICT
        again = design_run.run_again(design_id, insight)
        assert again["stop_fixing"] == []
        # The analyst has the design computed again: no reflect, the base stays.
        fake.verdict = VERDICT
        later = design_run.run_notebook(design_id, insight)
        assert later["stop_fixing"] == []


class TestWhenThereIsNothingToRunAgain:
    def test_a_design_with_no_run_is_not_run_again(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL)
        fake = launched(insight, design_id, verdict=VERDICT)
        result = design_run.run_again(design_id, insight)
        assert result["not_run_because"] == "not_current"
        assert fake.calls == []

    def test_a_notebook_changed_since_its_run_is_not_run_again(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL)
        fake = launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        _notebook(insight, design_id, "# %% imports\nprint('changed')\n")
        result = design_run.run_again(design_id, insight)
        assert result["not_run_because"] == "not_current"
        assert len(fake.calls) == 1

    def test_a_run_that_wrote_no_verdict_is_not_run_again(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL)
        fake = launched(insight, design_id, code=1)
        design_run.run_notebook(design_id, insight)
        result = design_run.run_again(design_id, insight)
        assert result["not_run_because"] == "not_current"
        assert len(fake.calls) == 1

    def test_a_design_run_again_is_not_run_again_while_its_files_stay(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL)
        fake = launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        design_run.run_again(design_id, insight)
        result = design_run.run_again(design_id, insight)
        assert result == {
            "design_id": design_id,
            "ran_again": False,
            "not_run_because": "ran_again",
        }
        assert len(fake.calls) == 2

    def test_a_verdict_that_does_not_parse_is_not_run_again_and_stays_not_yet(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        # Nothing to compare with: the check reads layer D as not run again yet.
        design_id = _design(insight, LOCAL)
        fake = launched(insight, design_id, verdict="{not json", capture=RunCapture())
        design_run.run_notebook(design_id, insight)
        result = design_run.run_again(design_id, insight)
        assert result == {
            "design_id": design_id,
            "ran_again": False,
            "not_run_because": "unreadable_verdict",
        }
        assert len(fake.calls) == 1
        design = validate_schema(design_io.load_design(design_id, insight))
        item = invariants_item(
            design, _log(insight, design_id), current=True, code_current=True
        )
        assert "同じ入力での実行し直し（最新の実行では、まだしていない）" in (item.note)

    @pytest.mark.parametrize(
        "source",
        [
            {"type": "csv", "connection": {"file_path": "s3://bucket/loans.csv"}},
            {"type": "csv", "connection": {"file_path": "https://example.com/l.csv"}},
            {
                "type": "sql",
                "connection": {
                    "provider": "duckdb",
                    "table": "loans",
                    "database_path": "md:prod",
                },
            },
        ],
    )
    def test_a_remote_csv_or_duckdb_is_never_run_again(
        self, insight: Path, launched: Callable[..., Launch], source: dict
    ) -> None:
        design_id = _design(insight, source)
        fake = launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        assert [r.kind for r in _d_of(_log(insight, design_id), 1)] == [
            invariants.AgainKind.source_not_local
        ]
        result = design_run.run_again(design_id, insight)
        assert result["not_run_because"] == "not_local"
        assert len(fake.calls) == 1


class TestARunAgainThatIsRefused:
    def test_another_run_under_way_is_said_in_the_output_and_nothing_is_added(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, LOCAL)
        launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        lock = FileLock(str(design_run.record_path(design_id, insight)) + ".run.lock")
        with lock:
            result = design_run.run_again(design_id, insight)
        assert result == {
            "design_id": design_id,
            "ran_again": False,
            "not_run_because": "refused",
            "refused": f"{design_id}: another run is under way",
        }
        log = _log(insight, design_id)
        assert len(log.runs) == 1
        assert [r.kind for r in _d_of(log, 1)] == [
            invariants.AgainKind.not_run_again_yet
        ]

    def test_the_command_exits_0_with_the_reason(
        self,
        insight: Path,
        launched: Callable[..., Launch],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        design_id = _design(insight, LOCAL)
        launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        (insight / "notebooks" / f"{design_id}.py").write_bytes(b"\xff\xfe")
        capsys.readouterr()
        code = design_io._main(
            ["run-again", "--id", design_id, "--base-dir", str(insight)]
        )
        shown = json.loads(capsys.readouterr().out)
        assert code == 0
        assert shown["not_run_because"] == "refused"
        assert "not UTF-8" in shown["refused"]


class TestTheCommand:
    def test_design_io_run_again_needs_the_id(
        self, insight: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert design_io._main(["run-again", "--base-dir", str(insight)]) == 1
        assert "run-again requires --id" in capsys.readouterr().err

    @pytest.mark.parametrize("extra", [["--target", "x"], ["--status", "x"]])
    def test_design_io_run_again_refuses_more_than_the_id(
        self, insight: Path, extra: list[str], capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = design_io._main(
            ["run-again", "--id", "LIB-H01", "--base-dir", str(insight), *extra]
        )
        assert code == 1
        assert "run-again takes --id only" in capsys.readouterr().err
