"""The item of the invariants in a check of the computation (Epic 41, Story 41.6).

US-1 AC 2: a verdict whose files no run on record points at differs. US-2 AC 1:
a break left differs, named with its counts; a fix that held agrees, with what
was fixed. US-2 AC 3: a difference outside the kinds an agent may fix differs.
US-3 AC 2: a declaration with no result of layer C differs. The reading follows
the table under the State Diagram of the DesignDoc, top row first.
"""

from __future__ import annotations

import pytest

from insight_blueprint.models.check import CheckResult, CheckSubject
from insight_blueprint.models.design import AnalysisDesign
from insight_blueprint.models.run import (
    DECLARED_KINDS,
    OBSERVED_NAMES,
    DiffKind,
    RunLog,
)
from skills._shared import invariants
from skills._shared.check_invariants import (
    DIFF_WORDS,
    KIND_WORDS,
    OBSERVED_WORDS,
    invariants_item,
)

_DESIGN = {
    "id": "LIB-H01",
    "title": "Holding books longer",
    "hypothesis_statement": "Holding longer cuts the wait",
    "hypothesis_background": "Readers wait long",
    "metrics": [{"target": "wait_days_gap", "tier": "primary"}],
}
_SCOPE = {"population": "利用者", "grain": "予約1件", "denominator": "予約の数"}


def _design(**scope: object) -> AnalysisDesign:
    if not scope:
        return AnalysisDesign.model_validate(_DESIGN)
    return AnalysisDesign.model_validate(_DESIGN | {"data_scope": _SCOPE | scope})


def _result(layer: str, kind: str, outcome: str = "held", **observed: int) -> dict:
    return {"layer": layer, "kind": kind, "outcome": outcome, "observed": observed}


def _run(number: int, **fields: object) -> dict:
    return {
        "number": number,
        "notebook_digest": f"sha256:n{number}",
        "verdict_digest": f"sha256:v{number}",
        "design_digest": "sha256:d",
        "closed": True,
        "results": [_result("A", "finite_values", numbers=3, non_finite=0)],
    } | fields


def _log(*runs: dict) -> RunLog:
    return RunLog.model_validate({"design_id": "LIB-H01", "runs": list(runs)})


def _item(log: RunLog | None, *, current: bool = True, design=None):
    return invariants_item(
        design or _design(), log, current=current, code_current=current
    )


class TestWithoutARunOfTheseFiles:
    def test_no_record_of_runs_differs_and_says_running_again_checks(self) -> None:
        item = _item(None, current=False)
        assert item.subject is CheckSubject.invariants
        assert item.result is CheckResult.differs
        assert "実行した記録が無い" in item.note
        assert "実行し直すと確かめられる" in item.note
        assert item.cell is None

    def test_a_record_that_points_at_other_files_differs(self) -> None:
        item = _item(_log(_run(1)), current=False)
        assert item.result is CheckResult.differs
        assert "書き換わった" in item.note
        assert "実行し直すと確かめられる" in item.note

    def test_files_that_changed_win_over_a_break_of_an_older_run(self) -> None:
        broken = _run(1, results=[_result("C", "grain_unique", "broken", rows=9)])
        item = _item(_log(broken), current=False)
        assert "書き換わった" in item.note and "合わなかった" not in item.note


class TestABreakLeftDiffers:
    def test_the_break_is_named_with_its_counts(self) -> None:
        run = _run(
            1,
            results=[
                _result("C", "grain_unique", "broken", rows=1000, duplicated=12),
            ],
        )
        item = _item(_log(run), design=_design(grain_keys=["book_id"]))
        assert item.result is CheckResult.differs
        assert "キーの重複: 合わなかった。行数 1000 件、重複 12 件" in item.note

    def test_the_label_is_shown_beside_the_kind(self) -> None:
        run = _run(
            1,
            results=[
                {
                    **_result("C", "grain_no_missing", "broken", rows=10, missing=2),
                    "label": "book_id",
                }
            ],
        )
        item = _item(_log(run), design=_design(grain_keys=["book_id"]))
        assert "キーの欠損（book_id）: 合わなかった。" in item.note

    def test_a_break_without_a_count_says_there_was_nothing_to_check_it_with(
        self,
    ) -> None:
        # 41.3: a declaration checked against no material breaks, with no count.
        run = _run(1, results=[_result("C", "denominator_count", "broken")])
        item = _item(
            _log(run), design=_design(denominator_count={"expected": 9, "tolerance": 0})
        )
        assert "分母の件数: 合わなかった。確かめる材料が" in item.note

    def test_a_break_of_a_declaration_says_the_design_is_what_to_fix(self) -> None:
        run = _run(1, results=[_result("C", "value_range", "broken", rows=5)])
        item = _item(_log(run), design=_design(ranges={"rate": {"min": 0, "max": 1}}))
        assert "直すのは分析設計" in item.note

    def test_a_break_of_a_declaration_says_where_to_fix_it_and_what_follows(
        self,
    ) -> None:
        # The question keeps its two answers (design-ask.md): the note says the
        # declaration is fixed with /analysis-design and that running again
        # after the fix checks the fixed values (Story 41.11).
        run = _run(1, results=[_result("C", "value_range", "broken", rows=5)])
        item = _item(_log(run), design=_design(ranges={"rate": {"min": 0, "max": 1}}))
        assert "/analysis-design" in item.note
        assert "直した後に計算し直させると、直した値で確かめ直す" in item.note
        assert "粒度のキー・分母の期待件数・値域" in item.note

    def test_a_break_of_a_declaration_alone_may_be_read_as_it_is(self) -> None:
        run = _run(1, results=[_result("C", "value_range", "broken", rows=5)])
        item = _item(_log(run), design=_design(ranges={"rate": {"min": 0, "max": 1}}))
        assert (
            "分析設計の値のほうが違うなら、直すまでは「このまま読む」と答えてよい"
            in item.note
        )

    def test_a_declaration_with_no_result_beside_it_says_nothing_of_reading_as_it_is(
        self,
    ) -> None:
        # The grain keys are declared and the run holds no result for them.
        run = _run(1, results=[_result("C", "value_range", "broken", rows=5)])
        design = _design(grain_keys=["id"], ranges={"rate": {"min": 0, "max": 1}})
        item = _item(_log(run), design=design)
        assert "/analysis-design" in item.note
        assert "このまま読む" not in item.note

    @pytest.mark.parametrize(
        "beside",
        [
            # Nothing to check the declaration against: no count.
            _result("C", "denominator_count", "broken"),
            # Another table was handed to the closing call: no declaration is involved.
            _result("C", "close_reads_the_notebook_tables", "broken"),
        ],
    )
    def test_a_break_of_layer_c_without_a_count_says_nothing_of_reading_as_it_is(
        self, beside: dict
    ) -> None:
        run = _run(1, results=[_result("C", "value_range", "broken", rows=5), beside])
        design = _design(
            ranges={"rate": {"min": 0, "max": 1}},
            denominator_count={"expected": 9, "tolerance": 0},
        )
        item = _item(_log(run), design=design)
        assert "/analysis-design" in item.note
        assert "このまま読む" not in item.note

    def test_a_break_of_the_code_beside_it_says_nothing_of_reading_as_it_is(
        self,
    ) -> None:
        # FLOW-0027: the code says when reading as it is is fine; a break the
        # notebook is to fix stands beside the declaration's here.
        run = _run(
            1,
            results=[
                _result("C", "value_range", "broken", rows=5),
                _result("A", "p_value_range", "broken", p_out_of_range=1),
            ],
        )
        item = _item(_log(run), design=_design(ranges={"rate": {"min": 0, "max": 1}}))
        assert "/analysis-design" in item.note
        assert "このまま読む" not in item.note

    def test_a_break_of_the_code_says_nothing_of_the_design(self) -> None:
        run = _run(1, results=[_result("B", "seeded_random", "broken", unseeded=1)])
        assert "直すのは分析設計" not in _item(_log(run)).note

    def test_a_break_wins_over_a_run_that_did_not_reach_its_end(self) -> None:
        # The table: a break left differs even without the closing call.
        run = _run(
            1,
            closed=False,
            results=[_result("A", "p_value_range", "broken", p_out_of_range=1)],
        )
        assert _item(_log(run)).result is CheckResult.differs

    def test_an_unknown_kind_is_named_as_written(self) -> None:
        run = _run(1, results=[_result("E", "new_kind", "broken", rows=1)])
        assert "new_kind: 合わなかった。" in _item(_log(run)).note


class TestADeclarationWithoutItsResult:
    def test_a_run_that_did_not_reach_its_end_with_a_declaration_differs(
        self,
    ) -> None:
        run = _run(1, closed=False)
        item = _item(_log(run), design=_design(grain_keys=["book_id"]))
        assert item.result is CheckResult.differs
        assert "キーの重複" in item.note and "キーの欠損" in item.note
        assert "最後まで走っていない" in item.note

    def test_a_declared_kind_that_was_not_checkable_differs(self) -> None:
        run = _run(1, results=[_result("C", "max_dropped_share_x", "held")])
        run["results"].append(_result("C", "dropped_share", "not_checkable"))
        item = _item(_log(run), design=_design(max_dropped_share=0.1))
        assert item.result is CheckResult.differs
        assert "落とした行の割合" in item.note
        assert "最後まで走っていない" not in item.note

    def test_each_declared_key_asks_for_its_own_kinds(self) -> None:
        results = [_result("C", kind) for kind in DECLARED_KINDS]
        run = _run(1, results=results)
        design = _design(
            grain_keys=["book_id"],
            denominator_count={"expected": 9, "tolerance": 0},
            period_column="day",
            period_start="2026-01-01",
            ranges={"rate": {"max": 1}},
            max_dropped_share=0.1,
        )
        assert _item(_log(run), design=design).result is CheckResult.agrees


class TestARunThatDidNotReachItsEnd:
    def test_without_a_declaration_it_is_not_checkable(self) -> None:
        item = _item(_log(_run(1, closed=False)))
        assert item.result is CheckResult.not_checkable
        assert "最後まで走っていない" in item.note


class TestATableHandedInThePlaceOfTheNotebooks:
    def test_it_says_another_table_was_handed_not_that_material_was_missing(
        self,
    ) -> None:
        # lineage/declared.py::handed_another_table breaks with no counts.
        broken = _result("C", "close_reads_the_notebook_tables", "broken") | {
            "label": "df_clean"
        }
        note = _item(_log(_run(1, results=[broken]))).note
        assert "最後に渡した表（df_clean）: 合わなかった。" in note
        assert "同じ名前の表と違う" in note
        assert "材料" not in note
        assert "分析設計のほう" not in note


class TestTheReadingOfTheBaseRun:
    def _two(self, *, kinds: list[str], design_digest: str = "sha256:d") -> RunLog:
        base = _run(1, base_run=1, results=[_result("B", "seeded_random", "broken")])
        latest = _run(2, base_run=1, diff_from_base=kinds, design_digest=design_digest)
        return _log(base, latest)

    def test_a_run_never_broken_agrees_with_no_note(self) -> None:
        item = _item(_log(_run(1)))
        assert item.result is CheckResult.agrees
        assert item.note == ""

    def test_a_fix_that_held_agrees_and_says_what_was_fixed(self) -> None:
        item = _item(self._two(kinds=["F1", "F2"]))
        assert item.result is CheckResult.agrees
        assert item.note.startswith("エージェントが直して通った。")
        assert "直す前の分析コードは 1 番目の実行" in item.note
        assert DIFF_WORDS[DiffKind.F1] in item.note
        assert DIFF_WORDS[DiffKind.F2] in item.note

    def test_a_fix_that_held_without_the_closing_call_still_says_it(self) -> None:
        base = _run(1, base_run=1, results=[_result("B", "seeded_random", "broken")])
        latest = _run(2, base_run=1, diff_from_base=["F2"], closed=False)
        item = _item(_log(base, latest))
        assert item.result is CheckResult.not_checkable
        assert item.note.startswith("エージェントが直して通った。")
        assert "最後まで走っていない" in item.note

    def test_a_difference_outside_the_fixes_differs(self) -> None:
        item = _item(self._two(kinds=["outside"]))
        assert item.result is CheckResult.differs
        assert "直してよい種類の外" in item.note
        assert "このまま読んでよい" in item.note

    def test_a_design_written_again_says_so(self) -> None:
        item = _item(self._two(kinds=["outside"], design_digest="sha256:d2"))
        assert "分析設計を書き換えて" in item.note

    def test_a_notebook_written_again_names_the_two_ways_it_happens(self) -> None:
        note = _item(self._two(kinds=["outside"])).note
        assert "分析設計を書き換えて" not in note
        assert "直して通った後" in note and "戻して消した" in note

    def test_a_primary_metric_that_moved_differs(self) -> None:
        def primary(judgment: str) -> list[dict]:
            return [{"value": 1.0, "judgment": judgment, "sample_size": 10}]

        base = _run(
            1,
            base_run=1,
            results=[_result("B", "seeded_random", "broken")],
            primary=primary("supported"),
        )
        latest = _run(2, base_run=1, diff_from_base=["F1"], primary=primary("rejected"))
        item = _item(_log(base, latest))
        assert item.result is CheckResult.differs
        assert "主指標の判定か標本サイズが" in item.note
        assert "1 番目の実行" in item.note

    def test_a_break_gone_with_no_difference_differs(self) -> None:
        base = _run(1, base_run=1, results=[_result("B", "seeded_random", "broken")])
        latest = _run(2, base_run=1, notebook_digest="sha256:n1")
        item = _item(_log(base, latest))
        assert item.result is CheckResult.differs
        assert "実行するたびに結果が変わっている" in item.note


class TestNotCheckableInvariantsAreNamed:
    def test_an_agreement_names_what_could_not_be_checked(self) -> None:
        run = _run(
            1,
            results=[
                _result("A", "finite_values"),
                _result("A", "p_value_range", "not_checkable"),
                _result("C", "grain_unique", "not_checkable"),
                _result("C", "grain_no_missing", "not_checkable"),
            ],
        )
        item = _item(_log(run))
        assert item.result is CheckResult.agrees
        assert (
            item.note == "確かめるものが無かった: p 値の範囲、キーの重複、キーの欠損。"
        )


class TestTheWordsCoverWhatTheRunsHold:
    def _kinds_of_the_code(self) -> set[str]:
        # Every kind the evaluation gives, read with nothing to read.
        given = invariants.evaluate(_design(), None, "", None)
        return {
            *(r.kind for r in given),
            *DECLARED_KINDS,
            "close_reads_the_notebook_tables",
            invariants.AgainKind.same_verdict_again,
            invariants.AgainKind.source_not_local,
            invariants.AgainKind.not_run_again_yet,
        }

    def test_every_kind_the_code_gives_has_a_word(self) -> None:
        assert self._kinds_of_the_code() <= set(KIND_WORDS)

    def test_every_count_has_a_word(self) -> None:
        assert set(OBSERVED_WORDS) == OBSERVED_NAMES

    @pytest.mark.parametrize("kind", list(DiffKind))
    def test_every_kind_of_difference_has_a_word(self, kind: DiffKind) -> None:
        assert DIFF_WORDS[kind]


class TestTheRunAgainOfLayerD:
    """Story 41.10: the item reads layer D from the latest run as any other layer."""

    def test_a_verdict_that_moved_when_run_again_differs_and_says_so(self) -> None:
        run = _run(
            2,
            results=[
                _result(
                    "D", "same_verdict_again", "broken", metrics_moved=1, parts_moved=0
                )
            ],
        )
        item = _item(_log(_run(1), run))
        assert item.result is CheckResult.differs
        assert item.note == (
            "同じ入力で実行し直した結果（手元のデータソースだけ）: 合わなかった。"
            "同じ分析コードを同じデータで実行し直すと、結果が変わった"
            "（実行し直して値が変わった指標 1 件）。"
            "種を渡していない乱数や、行の並び順、今日の日付や時刻に頼った計算があると、"
            "実行するたびに数が変わる。"
        )

    def test_a_run_again_that_wrote_no_verdict_differs_and_says_so(self) -> None:
        run = _run(
            2,
            results=[
                _result(
                    "D",
                    "same_verdict_again",
                    "broken",
                    metrics_moved=0,
                    parts_moved=0,
                    verdict_unread=1,
                )
            ],
        )
        item = _item(_log(_run(1), run))
        assert item.result is CheckResult.differs
        assert item.note == (
            "同じ入力で実行し直した結果（手元のデータソースだけ）: 合わなかった。"
            "同じ分析コードを同じデータで実行し直すと、結果が変わった"
            "（実行し直して書かれなかったか読めなかった verdict 1 件）。"
        )

    @pytest.mark.parametrize(
        ("kind", "said"),
        [
            (
                "source_not_local",
                "同じ入力での実行し直し（手元に無いデータソースを読むので、しない）",
            ),
            (
                "not_run_again_yet",
                "同じ入力での実行し直し（最新の実行では、まだしていない）",
            ),
        ],
    )
    def test_a_run_not_run_again_says_why_among_what_was_not_read(
        self, kind: str, said: str
    ) -> None:
        run = _run(
            1,
            results=[
                _result("A", "finite_values", numbers=3, non_finite=0),
                _result("D", kind, "not_checkable"),
            ],
        )
        item = _item(_log(run))
        assert item.result is CheckResult.agrees
        assert item.note == f"確かめるものが無かった: {said}。"
