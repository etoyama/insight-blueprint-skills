"""The journal marks of a delegated judgment (Epic 39 US-4, ADR-0086 5, ADR-0089 3).

``design_io conclude-delegated`` writes the conclusion the dialogue agent answered
for the analyst, and ``design_io not-used-yet`` takes the judgment it rests on.
Both write ``metadata.delegated`` only for a judgment ``tree_io judge`` wrote.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from insight_blueprint.lineage.channel import RunCapture
from insight_blueprint.models.analysis_stage import AnalysisStage
from insight_blueprint.models.check import CODE_SUBJECTS, required_subjects
from skills._shared import (
    catalog_io,
    design_check,
    design_io,
    design_journal,
    design_run,
)
from skills._shared._atomic import atomic_write_yaml
from skills._shared.delegation_io import end_delegation
from tests._runs import ran, record_run
from tests.test_design_run import VERDICT, Launch
from tests.test_design_run_again import OTHER_VERDICT
from tests.tree_io._support import _judged, _stamped

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def awaiting(delegated: Path) -> Path:
    """The delegated world with LIB-H01 and LIB-H02 awaiting their reflection."""
    for design_id in ("LIB-H01", "LIB-H02"):
        design_io.transition_status(design_id, "analyzing", delegated)
    _stamped(delegated, ["LIB-H01", "LIB-H02"])
    # Each ran through design_io run and broke nothing (ADR-0100).
    ran(delegated, ["LIB-H01", "LIB-H02"])
    return delegated


def _events(base: Path, design_id: str = "LIB-H01") -> list[dict]:
    return design_journal.journal_events(design_id, base)


def _conclude(base: Path, judgment_id: str, design_id: str = "LIB-H01", **over) -> dict:
    kwargs: dict = {"delegated": judgment_id, "base_dir": base}
    return design_io.conclude_delegated(design_id, "延長を支持する", **kwargs | over)


class TestConcludeDelegated:
    def test_it_writes_the_conclusion_with_the_mark(self, awaiting: Path) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        event = _conclude(awaiting, judgment_id, resolves=["LIB-H01-E01"])

        assert event["type"] == "conclude"
        assert event["content"] == "延長を支持する"
        assert event["metadata"] == {
            "resolves": ["LIB-H01-E01"],
            "delegated": judgment_id,
        }
        assert _events(awaiting)[-1] == event

    def test_the_status_of_the_design_does_not_change(self, awaiting: Path) -> None:
        _conclude(awaiting, _judged(awaiting, "endings", ["LIB-H01"]))

        assert design_io.load_design("LIB-H01", awaiting)["status"] == "analyzing"

    def test_each_design_of_a_bundle_names_the_same_judgment(
        self, awaiting: Path
    ) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01", "LIB-H02"])

        first = _conclude(awaiting, judgment_id, "LIB-H01")
        second = _conclude(awaiting, judgment_id, "LIB-H02")

        assert first["metadata"]["delegated"] == second["metadata"]["delegated"]

    def test_an_id_of_no_judgment_is_refused_and_nothing_is_written(
        self, awaiting: Path
    ) -> None:
        before = _events(awaiting)

        with pytest.raises(ValueError, match="tree_io judge"):
            _conclude(awaiting, "LIB-J09")
        assert _events(awaiting) == before

    def test_a_judgment_of_another_design_is_refused(self, awaiting: Path) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H02"])

        with pytest.raises(ValueError, match="not a target"):
            _conclude(awaiting, judgment_id, "LIB-H01")

    def test_a_judgment_of_another_gate_is_refused(self, awaiting: Path) -> None:
        judgment_id = _judged(awaiting, "handover_check", ["LIB-H01"])

        with pytest.raises(ValueError, match="handover_check"):
            _conclude(awaiting, judgment_id)

    def test_after_the_analyst_took_the_judgments_back_it_is_refused(
        self, awaiting: Path
    ) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])
        end_delegation("LIB", base_dir=awaiting)

        with pytest.raises(ValueError, match="asked instead"):
            _conclude(awaiting, judgment_id)

    def test_an_analysis_not_used_yet_is_left_to_the_analyst(
        self, awaiting: Path
    ) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])
        design_io.not_used_yet("LIB-H01", "分母に指摘", awaiting)

        with pytest.raises(ValueError, match="not_used_yet"):
            _conclude(awaiting, judgment_id)

    def test_a_result_a_review_holds_is_refused_and_can_be_set_aside(
        self, awaiting: Path
    ) -> None:
        """The review of its result the analyst asked for has not passed (Story 39.3)."""
        design_io.transition_status("LIB-H01", "in_review", awaiting)
        assert (
            design_journal.stage_reading("LIB-H01", awaiting).stage
            is AnalysisStage.awaiting_reflection
        )
        before = _events(awaiting)

        with pytest.raises(ValueError, match="review"):
            _conclude(awaiting, _judged(awaiting, "endings", ["LIB-H01"]))
        assert _events(awaiting) == before
        event = design_io.not_used_yet(
            "LIB-H01",
            "結果のレビューが終わっていない",
            base_dir=awaiting,
            delegated=_judged(awaiting, "endings", ["LIB-H01"]),
        )
        assert event["metadata"]["delegated"] == "LIB-J02"

    def test_an_analysis_without_a_result_is_refused(self, delegated: Path) -> None:
        judgment_id = _judged(delegated, "endings", ["LIB-H01"])

        with pytest.raises(ValueError, match="before_run"):
            _conclude(delegated, judgment_id)

    @pytest.mark.parametrize("content", ["", "  ", None])
    def test_a_conclusion_without_words_is_refused(
        self, awaiting: Path, content: str | None
    ) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        with pytest.raises(ValueError, match="empty"):
            design_io.conclude_delegated(
                "LIB-H01", content, delegated=judgment_id, base_dir=awaiting
            )

    @pytest.mark.parametrize("delegated_id", ["", None])
    def test_a_conclusion_without_a_judgment_is_refused(
        self, awaiting: Path, delegated_id: str | None
    ) -> None:
        with pytest.raises(ValueError, match="delegated"):
            _conclude(awaiting, delegated_id)  # type: ignore[arg-type]

    def test_what_it_resolves_is_a_list_of_event_ids(self, awaiting: Path) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        with pytest.raises(ValueError, match="resolves"):
            _conclude(awaiting, judgment_id, resolves="LIB-H01-E01")

    def test_a_design_of_a_theme_without_a_tree_holds_no_mark(
        self, awaiting: Path
    ) -> None:
        design_id = design_io.create_design(
            theme_id="FP",
            title="Test",
            analysis_intent="exploratory",
            exploration_question="How far apart are the regions?",
            exploration_background="Nobody has measured the spread",
            methodology={"method": "describe"},
            base_dir=awaiting,
        )["id"]
        design_io.transition_status(design_id, "analyzing", awaiting)
        design_journal.append_journal_events(
            design_id, [{"type": "observe", "content": "seen"}], awaiting
        )

        with pytest.raises(ValueError, match="no question tree"):
            _conclude(awaiting, "FP-J01", design_id)


class TestOneJudgmentWritesOneEndingOfADesign:
    def test_a_second_conclusion_under_the_same_judgment_is_refused(
        self, awaiting: Path
    ) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])
        _conclude(awaiting, judgment_id)
        before = _events(awaiting)

        with pytest.raises(ValueError, match="already"):
            _conclude(awaiting, judgment_id)
        assert _events(awaiting) == before

    def test_not_used_yet_after_its_conclusion_is_refused(self, awaiting: Path) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])
        _conclude(awaiting, judgment_id)
        before = _events(awaiting)

        with pytest.raises(ValueError, match="already"):
            design_io.not_used_yet(
                "LIB-H01", "分母に指摘が出た", awaiting, delegated=judgment_id
            )
        assert _events(awaiting) == before


class TestNotUsedYetDelegated:
    def test_it_holds_both_marks(self, awaiting: Path) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        event = design_io.not_used_yet(
            "LIB-H01", "分母に指摘が出た", awaiting, delegated=judgment_id
        )

        assert event["metadata"] == {"not_used_yet": True, "delegated": judgment_id}
        reading = design_journal.stage_reading("LIB-H01", awaiting)
        assert reading.stage is AnalysisStage.not_used_yet
        assert reading.not_used.reason == "分母に指摘が出た"

    def test_an_id_of_no_judgment_is_refused_and_nothing_is_written(
        self, awaiting: Path
    ) -> None:
        before = _events(awaiting)

        with pytest.raises(ValueError, match="tree_io judge"):
            design_io.not_used_yet(
                "LIB-H01", "分母に指摘", awaiting, delegated="LIB-J09"
            )
        assert _events(awaiting) == before

    def test_without_a_judgment_it_is_the_mark_of_the_analyst(
        self, awaiting: Path
    ) -> None:
        event = design_io.not_used_yet("LIB-H01", "季節の偏り", awaiting)

        assert event["metadata"] == {"not_used_yet": True}

    def test_the_analyst_marking_it_again_is_taken(self, awaiting: Path) -> None:
        design_io.not_used_yet("LIB-H01", "季節の偏り", awaiting)

        event = design_io.not_used_yet("LIB-H01", "分母にも指摘", awaiting)

        assert event["metadata"] == {"not_used_yet": True}

    def test_over_the_analysts_not_used_yet_it_is_refused_and_nothing_is_written(
        self, awaiting: Path
    ) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])
        design_io.not_used_yet("LIB-H01", "季節の偏り", awaiting)
        before = _events(awaiting)

        with pytest.raises(ValueError, match="not_used_yet"):
            design_io.not_used_yet(
                "LIB-H01", "分母に指摘", awaiting, delegated=judgment_id
            )
        assert _events(awaiting) == before

    def test_over_a_delegated_not_used_yet_it_is_refused_too(
        self, awaiting: Path
    ) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])
        design_io.not_used_yet("LIB-H01", "季節の偏り", awaiting, delegated=judgment_id)
        before = _events(awaiting)

        with pytest.raises(ValueError, match="not_used_yet"):
            design_io.not_used_yet(
                "LIB-H01", "分母に指摘", awaiting, delegated=judgment_id
            )
        assert _events(awaiting) == before


class TestTheMarkIsWrittenOnlyByItsCommands:
    def test_appending_an_event_with_the_mark_is_refused(self, awaiting: Path) -> None:
        with pytest.raises(ValueError, match="metadata.delegated is written only"):
            design_journal.append_journal_event(
                "LIB-H01",
                {
                    "type": "conclude",
                    "content": "x",
                    "metadata": {"delegated": "LIB-J01"},
                },
                awaiting,
            )

    def test_recording_a_result_with_the_mark_is_refused(self, awaiting: Path) -> None:
        before = _events(awaiting)

        with pytest.raises(ValueError, match="conclude-delegated"):
            design_journal.append_journal_events(
                "LIB-H01",
                [
                    {
                        "type": "conclude",
                        "content": "x",
                        "metadata": {"delegated": "LIB-J01"},
                    }
                ],
                awaiting,
            )
        assert _events(awaiting) == before


def _cli(base: Path, command: str, payload: dict) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "skills._shared.design_io", command]
        + ["--id", "LIB-H01", "--base-dir", str(base)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )


class TestTheCommands:
    def test_conclude_delegated_prints_the_event_written(self, awaiting: Path) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        done = _cli(
            awaiting,
            "conclude-delegated",
            {"content": "支持する", "resolves": [], "delegated": judgment_id},
        )

        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout)["metadata"]["delegated"] == judgment_id

    def test_conclude_delegated_without_a_judgment_exits_1(
        self, awaiting: Path
    ) -> None:
        done = _cli(awaiting, "conclude-delegated", {"content": "支持する"})

        assert done.returncode == 1
        assert "delegated" in done.stderr

    def test_not_used_yet_takes_the_judgment(self, awaiting: Path) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        done = _cli(
            awaiting,
            "not-used-yet",
            {"content": "分母に指摘", "delegated": judgment_id},
        )

        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout)["metadata"] == {
            "not_used_yet": True,
            "delegated": judgment_id,
        }

    def test_not_used_yet_with_an_id_of_no_judgment_exits_1(
        self, awaiting: Path
    ) -> None:
        done = _cli(
            awaiting, "not-used-yet", {"content": "分母に指摘", "delegated": "LIB-J09"}
        )

        assert done.returncode == 1
        assert "tree_io judge" in done.stderr


def _reviewed(points: list[dict], design_id: str = "LIB-H01") -> list[dict]:
    return [{"kind": "result_review", "target": design_id, "points": points}]


_ON_THE_DENOMINATOR = {
    "text": "分母に取消した予約が入っている",
    "touches": ["denominator"],
}


class TestAConclusionRestsOnAReviewThatPassed:
    """ADR-0089 1, 2: a delegated ending is answered after a review of the result."""

    def test_a_judgment_without_a_review_of_the_result_concludes_nothing(
        self, awaiting: Path
    ) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"], checks=[])
        before = _events(awaiting)

        with pytest.raises(ValueError, match="result_review"):
            _conclude(awaiting, judgment_id)
        assert _events(awaiting) == before

    def test_a_review_that_touched_what_is_counted_concludes_nothing(
        self, awaiting: Path
    ) -> None:
        judgment_id = _judged(
            awaiting, "endings", ["LIB-H01"], checks=_reviewed([_ON_THE_DENOMINATOR])
        )

        with pytest.raises(ValueError, match="not-used-yet"):
            _conclude(awaiting, judgment_id)

    def test_a_point_on_anything_else_lets_it_conclude(self, awaiting: Path) -> None:
        points = [{"text": "図の縦軸に単位が無い", "touches": []}]
        judgment_id = _judged(
            awaiting, "endings", ["LIB-H01"], checks=_reviewed(points)
        )

        assert _conclude(awaiting, judgment_id)["metadata"]["delegated"] == judgment_id

    def test_a_flagged_result_is_set_aside_on_the_same_judgment(
        self, awaiting: Path
    ) -> None:
        judgment_id = _judged(
            awaiting, "endings", ["LIB-H01"], checks=_reviewed([_ON_THE_DENOMINATOR])
        )

        design_io.not_used_yet(
            "LIB-H01",
            "結果のレビューの指摘: 分母に取消した予約が入っている",
            awaiting,
            delegated=judgment_id,
        )

        reading = design_journal.stage_reading("LIB-H01", awaiting)
        assert reading.stage is AnalysisStage.not_used_yet


def _broke(kind: str = "p_value_range", **observed: int) -> dict:
    observed = observed or {"p_values": 1, "p_out_of_range": 1}
    return {"layer": "A", "kind": kind, "outcome": "broken", "observed": observed}


_HELD = {
    "layer": "A",
    "kind": "finite_values",
    "outcome": "held",
    "observed": {"numbers": 3, "non_finite": 0},
}


class TestAConclusionRestsOnNumbersThatHeld:
    """US-2 AC 6: a break left in the numbers of the result concludes nothing.

    The refusal reads what the item of the invariants of the check reads
    (``check_invariants.invariants_item``), and gives the reason to set the
    result aside with, as the check says it.
    """

    def _refused(self, base: Path) -> str:
        judgment_id = _judged(base, "endings", ["LIB-H01"])
        before = _events(base)
        with pytest.raises(ValueError, match="not-used-yet") as refused:
            _conclude(base, judgment_id)
        assert _events(base) == before
        return str(refused.value)

    def test_a_break_left_in_the_latest_run_concludes_nothing(
        self, awaiting: Path
    ) -> None:
        record_run(awaiting, "LIB-H01", results=[_broke()])

        said = self._refused(awaiting)

        assert "数の確かめ: p 値の範囲: 合わなかった。" in said
        assert "0 から 1 の外の p 値 1 件" in said

    def test_the_reason_is_the_line_the_check_writes_for_the_same_files(
        self, awaiting: Path
    ) -> None:
        """ADR-0103 M2: the refusal and the check read the run one way."""
        (awaiting / "notebooks" / "LIB-H01_verdict.json").write_text(
            '{"conclusion": "減った", "metrics": {"Y": {"value": 1.0}}}', "utf-8"
        )
        record_run(awaiting, "LIB-H01", results=[_broke()])
        reading = design_check.check_reading("LIB-H01", awaiting)
        judges = design_io.load_design("LIB-H01", awaiting)["analysis_intent"] != (
            "exploratory"
        )
        payload = {
            "checked_by": "check_agent",
            "verdict_digest": reading.verdict_digest,
            "design_digest": reading.design_digest,
            "notebook_digest": reading.notebook_digest,
            "items": [
                {"subject": s.value, "result": "agrees"}
                for s in required_subjects(judges)
                if s not in CODE_SUBJECTS
            ],
        }
        checked = design_check.reading_json(
            design_check.record_check("LIB-H01", payload, awaiting)
        )
        (line,) = [
            d["line"] for d in checked["differences"] if d["subject"] == "invariants"
        ]

        said = self._refused(awaiting)

        assert said.endswith(line)

    def test_a_result_no_run_is_on_record_for_concludes_nothing(
        self, awaiting: Path
    ) -> None:
        design_run.record_path("LIB-H01", awaiting).unlink()

        said = self._refused(awaiting)

        assert (
            "数の確かめ: 今の分析コード・結果・分析設計で、分析コードを実行した記録が無い。"
            in said
        )

    def test_a_notebook_written_after_its_run_concludes_nothing(
        self, awaiting: Path
    ) -> None:
        (awaiting / "notebooks" / "LIB-H01.py").write_text("# 書き換えた\n", "utf-8")

        said = self._refused(awaiting)

        assert "最後に実行した後に" in said

    def test_a_break_gone_by_a_change_outside_the_fixes_concludes_nothing(
        self, awaiting: Path
    ) -> None:
        record_run(awaiting, "LIB-H01", results=[_broke()], base_run=2)
        record_run(
            awaiting, "LIB-H01", results=[_HELD], base_run=2, diff_from_base=["outside"]
        )

        said = self._refused(awaiting)

        assert "直してよい種類の外の書き換えがある" in said

    def test_a_break_an_agent_fixed_lets_it_conclude(self, awaiting: Path) -> None:
        # Both runs wrote a verdict that says the same of the primary metric.
        verdict = awaiting / "notebooks" / "LIB-H01_verdict.json"
        verdict.write_text('{"conclusion": "減った"}', encoding="utf-8")
        primary = [{"judgment": "supported", "sample_size": 840}]
        record_run(awaiting, "LIB-H01", results=[_broke()], base_run=2, primary=primary)
        record_run(
            awaiting,
            "LIB-H01",
            results=[_HELD],
            base_run=2,
            diff_from_base=["F3"],
            primary=primary,
        )
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        assert _conclude(awaiting, judgment_id)["metadata"]["delegated"] == judgment_id

    def test_a_run_that_did_not_reach_its_close_with_nothing_declared_concludes(
        self, awaiting: Path
    ) -> None:
        # Nothing broke and nothing was declared: the check says not_checkable,
        # which is no break left.
        record_run(awaiting, "LIB-H01", results=[_HELD], closed=False)
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        assert _conclude(awaiting, judgment_id)["metadata"]["delegated"] == judgment_id

    def test_a_verdict_that_moved_when_run_again_concludes_nothing(
        self, awaiting: Path
    ) -> None:
        """Story 41.10: layer D reaches the refusal through the record alone."""
        moved = {
            "layer": "D",
            "kind": "same_verdict_again",
            "outcome": "broken",
            "observed": {"metrics_moved": 1, "parts_moved": 0, "verdict_unread": 0},
        }
        record_run(awaiting, "LIB-H01", results=[_HELD, moved], base_run=2)

        said = self._refused(awaiting)

        assert (
            "数の確かめ: 同じ入力で実行し直した結果（手元のデータソースだけ）: 合わなかった。"
            in said
        )

    def test_a_broken_result_is_set_aside_with_the_reason_it_was_refused_with(
        self, awaiting: Path
    ) -> None:
        record_run(awaiting, "LIB-H01", results=[_broke()])
        said = self._refused(awaiting)
        reason = said[said.index("数の確かめ: ") :]

        design_io.not_used_yet(
            "LIB-H01",
            reason,
            awaiting,
            delegated=_judged(awaiting, "endings", ["LIB-H01"]),
        )

        reading = design_journal.stage_reading("LIB-H01", awaiting)
        assert reading.stage is AnalysisStage.not_used_yet
        assert _events(awaiting)[-1]["content"] == reason

    def test_the_command_prints_the_refusal_on_stderr_and_exits_1(
        self, awaiting: Path
    ) -> None:
        record_run(awaiting, "LIB-H01", results=[_broke()])
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        done = _cli(
            awaiting,
            "conclude-delegated",
            {"content": "延長を支持する", "delegated": judgment_id},
        )

        assert done.returncode == 1
        assert "数の確かめ: p 値の範囲: 合わなかった。" in done.stderr


class TestAReviewCoversOnlyTheResultItRead:
    """A result written after the judgment was never reviewed (computed again)."""

    def test_a_result_newer_than_the_judgment_concludes_nothing(
        self, awaiting: Path
    ) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])
        design_journal.append_journal_event(
            "LIB-H01",
            {"type": "observe", "content": "計算し直した割合"},
            awaiting,
        )

        with pytest.raises(ValueError, match="newer"):
            _conclude(awaiting, judgment_id)

    @pytest.mark.parametrize("kind", ["observe", "evidence"])
    def test_each_kind_of_result_newer_than_the_judgment_concludes_nothing(
        self, awaiting: Path, kind: str
    ) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])
        design_journal.append_journal_event(
            "LIB-H01", {"type": kind, "content": "計算し直した割合"}, awaiting
        )

        with pytest.raises(ValueError, match="newer"):
            _conclude(awaiting, judgment_id)

    @pytest.mark.parametrize("kind", ["reflect", "question", "hypothesize", "decide"])
    def test_an_event_that_records_no_result_lets_the_conclusion_through(
        self, awaiting: Path, kind: str
    ) -> None:
        # delegation.md writes the judgment first, then answers Step 3, whose
        # answers are reflect events: they are no result the review missed.
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])
        design_journal.append_journal_event(
            "LIB-H01", {"type": kind, "content": "Step 3 の答え"}, awaiting
        )

        event = _conclude(awaiting, judgment_id)

        assert event["metadata"]["delegated"] == judgment_id

    @pytest.mark.parametrize("written", ["2099-01-01T00:00:00", "いつか", None])
    def test_a_result_whose_time_does_not_compare_counts_as_newer(
        self, awaiting: Path, written: str | None
    ) -> None:
        # Written by hand without a zone, it cannot be shown to be older:
        # the safe side refuses, as models/delegation.py::_since does.
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])
        path = awaiting / "designs" / "LIB-H01_journal.yaml"
        journal = design_journal.load_journal("LIB-H01", awaiting)
        journal["events"].append(
            {"id": "LIB-H01-E99", "type": "observe", "content": "手で書いた結果"}
            | ({} if written is None else {"created_at": written})
        )
        atomic_write_yaml(path, journal)

        with pytest.raises(ValueError, match="newer"):
            _conclude(awaiting, judgment_id)


class TestTheJournalWritesNoMarkUnchecked:
    """design_journal sits under the delegation record: design_io hands it the check."""

    def test_a_conclusion_without_its_check_is_refused(self, awaiting: Path) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])
        before = _events(awaiting)

        with pytest.raises(ValueError, match="design_io"):
            design_journal.conclude_delegated(
                "LIB-H01", "延長を支持する", delegated=judgment_id, base_dir=awaiting
            )
        assert _events(awaiting) == before

    def test_a_delegated_not_used_yet_without_its_check_is_refused(
        self, awaiting: Path
    ) -> None:
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        with pytest.raises(ValueError, match="design_io"):
            design_journal.not_used_yet(
                "LIB-H01", "分母に指摘", awaiting, delegated=judgment_id
            )


class TestAComputeAgainOnAKeptBaseRunConcludesNothing:
    """ADR-0103 6: why a delegated compute again waits while ``has_base_run`` is true.

    Computing as the design says changes the extraction, a filter or a value,
    which is ``outside`` the kinds of fix (notebook-contract.md). On a run
    before a fix kept as the base, the agent is told to put that run back,
    and no conclusion is written on what it computed.
    """

    _SAID = [{"judgment": "supported", "sample_size": 840}]

    def test_the_run_after_it_reads_outside_and_concludes_nothing(
        self, awaiting: Path
    ) -> None:
        verdict = awaiting / "notebooks" / "LIB-H01_verdict.json"
        verdict.write_text('{"conclusion": "減った"}', encoding="utf-8")
        record_run(
            awaiting, "LIB-H01", results=[_broke()], base_run=2, primary=self._SAID
        )
        record_run(
            awaiting,
            "LIB-H01",
            results=[_HELD],
            base_run=2,
            diff_from_base=["F1"],
            primary=self._SAID,
        )
        # Computed again without an answer: the base run is kept.
        record_run(
            awaiting,
            "LIB-H01",
            results=[_HELD],
            base_run=2,
            diff_from_base=["outside"],
            primary=self._SAID,
        )
        log = design_run.load_runs("LIB-H01", awaiting)
        assert log is not None

        assert design_run.stop_fixing(log) == [design_run.FixStop.outside]
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])
        with pytest.raises(ValueError, match="not-used-yet"):
            _conclude(awaiting, judgment_id)


class TestAConclusionWaitsForTheRunAgain:
    """US-1 AC 6 on a delegated conclusion: a design of local sources is run again first.

    The refusal reads the kind of layer D the latest run holds, and says it
    as the check names the item (ADR-0104).
    """

    @pytest.fixture
    def launched(self, awaiting: Path, monkeypatch: pytest.MonkeyPatch) -> Launch:
        # LIB-H01 reads the CSV of the project tree_io's precheck gave it.
        fake = Launch(awaiting, "LIB-H01", verdict=VERDICT, capture=RunCapture())
        monkeypatch.setattr(design_run, "_launch", fake)
        return fake

    def test_a_run_after_a_break_of_layer_d_concludes_nothing(
        self, awaiting: Path, launched: Launch
    ) -> None:
        design_run.run_notebook("LIB-H01", awaiting)
        launched.verdict = OTHER_VERDICT
        design_run.run_again("LIB-H01", awaiting)
        # The agent runs it once more without a check: layer D is not run again yet.
        design_run.run_notebook("LIB-H01", awaiting)
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        with pytest.raises(ValueError, match="not-used-yet") as refused:
            _conclude(awaiting, judgment_id)

        assert (
            "数の確かめ: 同じ入力での実行し直し（最新の実行では、まだしていない）"
            in str(refused.value)
        )

    def test_a_run_again_that_wrote_the_same_verdict_concludes(
        self, awaiting: Path, launched: Launch
    ) -> None:
        design_run.run_notebook("LIB-H01", awaiting)
        assert design_run.run_again("LIB-H01", awaiting)["ran_again"] is True
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        assert _conclude(awaiting, judgment_id)["metadata"]["delegated"] == judgment_id

    def test_a_design_that_reads_no_local_source_concludes_unrun_again(
        self, awaiting: Path, launched: Launch
    ) -> None:
        catalog_io.create_source(
            id="lib_remote",
            name="lib_remote",
            type="csv",
            description="a synthetic source",
            connection={"type": "csv", "file_path": "s3://bucket/holds.csv"},
            base_dir=awaiting,
        )
        design_io.update_design("LIB-H01", {"source_ids": ["lib_remote"]}, awaiting)
        design_run.run_notebook("LIB-H01", awaiting)
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        assert _conclude(awaiting, judgment_id)["metadata"]["delegated"] == judgment_id

    def test_a_record_with_no_layer_d_concludes_as_before(self, awaiting: Path) -> None:
        # ``ran`` wrote a run as the record held it before Story 41.10.
        judgment_id = _judged(awaiting, "endings", ["LIB-H01"])

        assert _conclude(awaiting, judgment_id)["metadata"]["delegated"] == judgment_id
