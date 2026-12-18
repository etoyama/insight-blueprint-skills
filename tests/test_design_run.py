"""``design_io run``: the body of the command and the record it writes (Epic 41, Story 41.1).

The launch of the notebook is replaced by a fake that may write the verdict and
the capture, as the real notebook does. The real subprocess is run by
``tests/integration/test_design_run.py``.
"""

from __future__ import annotations

import json
import os
import re
import tomllib
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from filelock import FileLock, Timeout

from insight_blueprint.lineage.channel import (
    CAPTURE_FILE,
    DECLARED_FILE,
    RUN_DIR_ENV,
)
from insight_blueprint.models.design import AnalysisDesign
from insight_blueprint.models.run import (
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
)
from skills._shared import design_io, design_journal, design_run
from skills._shared._atomic import WRITE_LOCK_NAME
from skills._shared.notebook_files import parse_verdict
from tests.skills._markdown import section

SCOPE = {"population": "members", "grain": "member", "denominator": "none"}
NOTEBOOK = "# %% imports\nprint('run')\n"
VERDICT = json.dumps(
    {
        "conclusion": "c",
        "metrics": {"wait_days_gap": {"value": 2.5, "judgment": "supported"}},
    }
)
BROKEN = InvariantResult(
    layer=InvariantLayer.C,
    kind="grain_unique",
    label="user_id",
    outcome=InvariantOutcome.broken,
    observed={"duplicated": 2},
)


@pytest.fixture
def insight(tmp_path: Path) -> Path:
    base = tmp_path / ".insight"
    (base / "designs").mkdir(parents=True)
    (base / "notebooks").mkdir()
    return base


def _design(insight: Path, scope: dict[str, str] | None = SCOPE) -> str:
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
        data_scope=scope,
        base_dir=insight,
    )["id"]
    design_io.transition_status(design_id, "analyzing", insight)
    return design_id


def _notebook(insight: Path, design_id: str, text: str = NOTEBOOK) -> Path:
    path = insight / "notebooks" / f"{design_id}.py"
    path.write_text(text, encoding="utf-8")
    return path


def _verdict_path(insight: Path, design_id: str) -> Path:
    return insight / "notebooks" / f"{design_id}_verdict.json"


class Launch:
    """The fake of ``_launch``: what a notebook would leave behind."""

    def __init__(
        self,
        insight: Path,
        design_id: str,
        *,
        verdict: str | None = None,
        capture: RunCapture | str | None = None,
        code: int = 0,
        inside: Callable[[], None] | None = None,
    ) -> None:
        self.insight, self.design_id = insight, design_id
        self.verdict, self.capture, self.code, self.inside = (
            verdict,
            capture,
            code,
            inside,
        )
        self.calls: list[tuple[list[str], Path]] = []
        self.declared: dict[str, Any] = {}

    def __call__(self, argv: Sequence[str], cwd: Path, env: Mapping[str, str]) -> int:
        self.calls.append((list(argv), cwd))
        run_dir = Path(env[RUN_DIR_ENV])
        self.declared = json.loads((run_dir / DECLARED_FILE).read_text("utf-8"))
        if self.inside:
            self.inside()
        if self.verdict is not None:
            path = _verdict_path(self.insight, self.design_id)
            before = path.stat().st_mtime_ns if path.exists() else 0
            path.write_text(self.verdict, encoding="utf-8")
            # A coarse clock could leave the time as it was.
            os.utime(path, ns=(before + 10**9, before + 10**9))
        if isinstance(self.capture, RunCapture):
            (run_dir / CAPTURE_FILE).write_text(self.capture.model_dump_json())
        elif self.capture is not None:
            (run_dir / CAPTURE_FILE).write_text(self.capture)
        return self.code


@pytest.fixture
def launched(monkeypatch: pytest.MonkeyPatch) -> Callable[..., Launch]:
    def install(insight: Path, design_id: str, **more: Any) -> Launch:
        fake = Launch(insight, design_id, **more)
        monkeypatch.setattr(design_run, "_launch", fake)
        return fake

    return install


def _record(insight: Path, design_id: str) -> Path:
    return insight / "designs" / f"{design_id}_runs.yaml"


def _log(insight: Path, design_id: str) -> RunLog:
    log = design_run.load_runs(design_id, insight)
    assert log is not None
    return log


_DEEP = '{"metrics": ' + '{"a": ' * 100_000 + "1" + "}" * 100_001


def _decoder_stops_at_depth(monkeypatch: pytest.MonkeyPatch) -> None:
    """Have ``json.loads`` raise RecursionError on ``_DEEP``, as a decoder may."""
    loads = json.loads

    def stops(text: str | bytes, **kwargs: Any) -> Any:
        if text == _DEEP:
            raise RecursionError("maximum recursion depth exceeded")
        return loads(text, **kwargs)

    monkeypatch.setattr(json, "loads", stops)


class TestTheRecord:
    def test_a_first_run_adds_run_one_with_the_three_digests(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        notebook = _notebook(insight, design_id)
        launched(insight, design_id, verdict=VERDICT)
        result = design_run.run_notebook(design_id, insight)
        run = _log(insight, design_id).run(1)
        assert result["run"] == 1 and result["design_id"] == design_id
        assert run.notebook_digest.startswith("sha256:")
        assert run.verdict_digest and run.verdict_digest.startswith("sha256:")
        assert run.design_digest.startswith("sha256:")
        assert notebook.read_text(encoding="utf-8") == NOTEBOOK

    def test_a_second_run_adds_run_two_and_leaves_run_one_as_it_was(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        launched(
            insight, design_id, capture=RunCapture(declared=[BROKEN]), verdict=VERDICT
        )
        design_run.run_notebook(design_id, insight)
        first = yaml.safe_load(_record(insight, design_id).read_text("utf-8"))
        design_run.run_notebook(design_id, insight)
        both = yaml.safe_load(_record(insight, design_id).read_text("utf-8"))
        assert [r["number"] for r in both["runs"]] == [1, 2]
        assert both["runs"][0] == first["runs"][0]

    def test_the_record_holds_only_the_fields_of_the_models(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id, NOTEBOOK + "# secret notebook line\n")
        capture = RunCapture(
            steps=[CapturedStep(rows_before=3, rows_after=2)],
            declared=[BROKEN],
        )
        launched(insight, design_id, capture=capture, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        text = _record(insight, design_id).read_text("utf-8")
        run = yaml.safe_load(text)["runs"][0]
        assert set(run) == set(RunRecord.model_fields)
        assert "secret notebook line" not in text

    def test_a_float_the_record_holds_reads_back(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        shares = InvariantResult(
            layer=InvariantLayer.C,
            kind="share",
            outcome=InvariantOutcome.held,
            observed={"share": 0.25, "rows": 4},
        )
        launched(insight, design_id, capture=RunCapture(declared=[shares]))
        design_run.run_notebook(design_id, insight)
        results = _log(insight, design_id).run(1).results
        assert [r for r in results if r.layer is InvariantLayer.C] == [shares]

    def test_without_a_verdict_written_the_run_names_none_even_if_an_old_one_lies_there(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        old = _verdict_path(insight, design_id)
        old.write_text(VERDICT, encoding="utf-8")
        os.utime(old, ns=(10**9, 10**9))
        launched(insight, design_id)
        result = design_run.run_notebook(design_id, insight)
        assert result["wrote_verdict"] is False
        assert _log(insight, design_id).run(1).verdict_digest is None

    def test_a_verdict_rewritten_by_the_run_is_the_one_it_wrote(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        old = _verdict_path(insight, design_id)
        old.write_text("{}", encoding="utf-8")
        os.utime(old, ns=(10**9, 10**9))
        launched(insight, design_id, verdict=VERDICT)
        result = design_run.run_notebook(design_id, insight)
        assert result["wrote_verdict"] is True
        assert result["primary"] == [
            {"value": 2.5, "judgment": "supported", "sample_size": None}
        ]

    def test_a_verdict_that_does_not_parse_still_counts_as_written(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        launched(insight, design_id, verdict="{not json")
        result = design_run.run_notebook(design_id, insight)
        assert result["wrote_verdict"] is True
        assert result["primary"] == []
        assert _log(insight, design_id).run(1).verdict_digest

    def test_a_verdict_nested_too_deep_to_parse_still_counts_as_written(
        self,
        insight: Path,
        launched: Callable[..., Launch],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # How deep the decoder reads depends on the interpreter's stack (3.14.0
        # stops at 100 000 levels, 3.14.11 reads them), so it is made to stop.
        _decoder_stops_at_depth(monkeypatch)
        design_id = _design(insight)
        _notebook(insight, design_id)
        launched(insight, design_id, verdict=_DEEP)
        result = design_run.run_notebook(design_id, insight)
        assert result["wrote_verdict"] is True
        assert result["primary"] == []
        assert _log(insight, design_id).run(1).verdict_digest

    def test_a_verdict_nested_as_deep_as_any_decoder_stops_is_recorded(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        # Whether this interpreter reads it or not, the run is recorded.
        design_id = _design(insight)
        _notebook(insight, design_id)
        launched(insight, design_id, verdict=_DEEP)
        result = design_run.run_notebook(design_id, insight)
        assert result["wrote_verdict"] is True
        assert _log(insight, design_id).run(1).verdict_digest

    def test_a_verdict_nested_deep_enough_to_parse_is_still_recorded(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        # Deep enough for a recursive walk to fail, not for the JSON decoder.
        design_id = _design(insight)
        _notebook(insight, design_id)
        nested = '{"a": ' * 1200 + '"x"' + "}" * 1200
        deep = (
            '{"metrics": {"m": {"note": ' + nested + "}}, " + '"extra": ' + nested + "}"
        )
        launched(insight, design_id, verdict=deep)
        result = design_run.run_notebook(design_id, insight)
        assert result["wrote_verdict"] is True
        assert _log(insight, design_id).run(1).verdict_digest
        launched(insight, design_id, verdict=deep)
        design_run.run_notebook(design_id, insight)
        assert len(_log(insight, design_id).runs) == 2

    def test_a_run_that_fails_is_still_recorded(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        launched(insight, design_id, code=1)
        result = design_run.run_notebook(design_id, insight)
        assert result["exit_code"] == 1
        assert len(_log(insight, design_id).runs) == 1


class TestTheBase:
    def _broken_run(
        self,
        insight: Path,
        launched: Callable[..., Launch],
        verdict: str | None = VERDICT,
    ) -> tuple[str, dict[str, Any]]:
        design_id = _design(insight)
        _notebook(insight, design_id)
        launched(
            insight,
            design_id,
            capture=RunCapture(declared=[BROKEN]),
            verdict=verdict,
        )
        return design_id, design_run.run_notebook(design_id, insight)

    def test_a_broken_result_makes_the_run_its_own_base(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id, result = self._broken_run(insight, launched)
        assert result["closed"] is True
        assert result["results"][0]["kind"] == "grain_unique"
        # The command puts the results of layer C first, then evaluates the rest.
        assert result["broken"] == [result["results"][0] | {"fixable_by": None}]
        assert result["base_run"] == 1 and result["standing"] == "broken"
        assert result["base_primary"] is None
        base = insight / "designs" / f"{design_id}_runs_base.py"
        assert base.read_bytes() == NOTEBOOK.encode()

    def test_a_broken_run_that_wrote_no_verdict_is_no_base(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id, result = self._broken_run(insight, launched, verdict=None)
        assert result["standing"] == "broken"
        assert result["base_run"] is None
        assert not (insight / "designs" / f"{design_id}_runs_base.py").exists()

    def test_a_changed_notebook_off_the_contract_is_outside(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id, _ = self._broken_run(insight, launched)
        _notebook(insight, design_id, NOTEBOOK + "# fixed\n")
        launched(insight, design_id, verdict=VERDICT)
        result = design_run.run_notebook(design_id, insight)
        # NOTEBOOK is not the seven cells of the contract, so no kind reads it.
        assert result["diff_from_base"] == ["outside"]
        assert result["standing"] == "outside"
        # The base run wrote a verdict, as every base does, so it kept its snapshot.
        assert result["base_primary"] == result["primary"] != []

    def test_the_same_notebook_whose_break_is_gone_is_unexplained(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id, _ = self._broken_run(insight, launched)
        launched(insight, design_id)
        result = design_run.run_notebook(design_id, insight)
        assert result["diff_from_base"] == []
        assert result["standing"] == "unexplained"

    def test_a_base_body_that_was_edited_by_hand_is_not_trusted(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id, _ = self._broken_run(insight, launched)
        edited = NOTEBOOK + "# edited\n"
        _notebook(insight, design_id, edited)
        (insight / "designs" / f"{design_id}_runs_base.py").write_text(edited)
        launched(insight, design_id)
        result = design_run.run_notebook(design_id, insight)
        assert result["diff_from_base"] == ["outside"]

    def test_an_intact_base_body_is_compared_with_the_notebook_that_ran(
        self,
        insight: Path,
        launched: Callable[..., Launch],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        asked: list[tuple[str, str]] = []

        def classify(before: str, after: str) -> list[DiffKind]:
            asked.append((before, after))
            return [DiffKind.F1]

        monkeypatch.setattr(design_run, "classify_diff", classify)
        design_id, _ = self._broken_run(insight, launched, verdict=VERDICT)
        _notebook(insight, design_id, NOTEBOOK + "# fixed\n")
        # A closed run: an F1 only stands when the run shows the joins held.
        launched(insight, design_id, verdict=VERDICT, capture=RunCapture())
        result = design_run.run_notebook(design_id, insight)
        assert asked == [(NOTEBOOK, NOTEBOOK + "# fixed\n")]
        assert result["diff_from_base"] == ["F1"] and result["standing"] == "fixed"

    def test_without_the_base_body_the_difference_is_outside_unasked(
        self,
        insight: Path,
        launched: Callable[..., Launch],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def classify(before: str, after: str) -> list[DiffKind]:
            raise AssertionError("there is no base body to compare")

        monkeypatch.setattr(design_run, "classify_diff", classify)
        design_id, _ = self._broken_run(insight, launched)
        (insight / "designs" / f"{design_id}_runs_base.py").unlink()
        _notebook(insight, design_id, NOTEBOOK + "# fixed\n")
        launched(insight, design_id)
        result = design_run.run_notebook(design_id, insight)
        assert result["diff_from_base"] == ["outside"]

    def test_a_change_of_the_design_between_the_runs_is_outside(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id, _ = self._broken_run(insight, launched)
        design_io.update_design(
            design_id,
            {"data_scope": SCOPE | {"grain_keys": ["user_id"]}},
            insight,
        )
        launched(insight, design_id)
        result = design_run.run_notebook(design_id, insight)
        assert result["diff_from_base"] == ["outside"]

    def test_the_latest_run_is_not_current_once_the_data_scope_changed(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        notebook = _notebook(insight, design_id)
        launched(insight, design_id, verdict=VERDICT)
        design_run.run_notebook(design_id, insight)
        verdict = _verdict_path(insight, design_id).read_bytes()
        log = _log(insight, design_id)
        now = design_io.load_design(design_id, insight)
        assert log.is_current(
            verdict=verdict, notebook=notebook.read_bytes(), design=now
        )
        design_io.update_design(
            design_id, {"data_scope": SCOPE | {"grain_keys": ["user_id"]}}, insight
        )
        changed = design_io.load_design(design_id, insight)
        assert not log.is_current(
            verdict=verdict, notebook=notebook.read_bytes(), design=changed
        )


class TestTheChannel:
    def test_no_capture_leaves_the_run_not_closed(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        launched(insight, design_id)
        assert design_run.run_notebook(design_id, insight)["closed"] is False

    def test_a_capture_with_a_refused_label_is_not_taken(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        bad = {
            "declared": [
                {"layer": "C", "kind": "k", "label": "a b", "outcome": "broken"}
            ]
        }
        launched(insight, design_id, capture=json.dumps(bad))
        result = design_run.run_notebook(design_id, insight)
        assert result["closed"] is False
        assert [r for r in result["results"] if r["layer"] == "C"] == []

    def test_the_notebook_is_told_the_data_scope_of_the_design(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        fake = launched(insight, design_id)
        design_run.run_notebook(design_id, insight)
        assert fake.declared == {"data_scope": SCOPE}

    def test_a_design_without_a_scope_declares_none(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight, scope=None)
        _notebook(insight, design_id)
        fake = launched(insight, design_id)
        design_run.run_notebook(design_id, insight)
        assert fake.declared["data_scope"] is None

    def test_the_notebook_runs_from_the_folder_that_holds_insight(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        notebook = _notebook(insight, design_id)
        fake = launched(insight, design_id)
        design_run.run_notebook(design_id, insight)
        argv, cwd = fake.calls[0]
        assert cwd == insight.resolve().parent
        assert argv[-2:] == ["python", str(notebook.resolve())]

    def test_the_write_lock_is_not_held_while_the_notebook_runs(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        seen: list[bool] = []

        def watching() -> None:
            try:
                with FileLock(str(insight.resolve() / WRITE_LOCK_NAME), timeout=0):
                    seen.append(True)
            except Timeout:
                seen.append(False)

        launched(insight, design_id, inside=watching)
        design_run.run_notebook(design_id, insight)
        assert seen == [True]


class TestRefusals:
    def test_a_design_that_is_not_there(self, insight: Path) -> None:
        with pytest.raises(ValueError, match="not found"):
            design_run.run_notebook("LIB-H99", insight)

    def test_an_id_that_is_not_an_id(self, insight: Path) -> None:
        with pytest.raises(ValueError, match="Invalid design_id"):
            design_run.run_notebook("../x", insight)

    def test_a_design_without_a_notebook(self, insight: Path) -> None:
        design_id = _design(insight)
        with pytest.raises(ValueError, match="has no notebook to run"):
            design_run.run_notebook(design_id, insight)

    def test_a_notebook_that_is_a_link(self, insight: Path, tmp_path: Path) -> None:
        design_id = _design(insight)
        elsewhere = tmp_path / "elsewhere.py"
        elsewhere.write_text(NOTEBOOK)
        (insight / "notebooks" / f"{design_id}.py").symlink_to(elsewhere)
        with pytest.raises(ValueError, match="a link or not a file"):
            design_run.run_notebook(design_id, insight)

    def test_a_notebook_that_changed_while_it_ran_is_not_recorded(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        notebook = _notebook(insight, design_id)
        launched(
            insight,
            design_id,
            verdict=VERDICT,
            inside=lambda: notebook.write_text(NOTEBOOK + "# later\n"),
        )
        with pytest.raises(ValueError, match="while it ran"):
            design_run.run_notebook(design_id, insight)
        assert not _record(insight, design_id).exists()

    def test_a_second_run_of_a_design_under_way_is_refused(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        second: list[str] = []

        def run_again() -> None:
            with pytest.raises(ValueError, match="another run is under way") as e:
                design_run.run_notebook(design_id, insight)
            second.append(str(e.value))

        launched(insight, design_id, inside=run_again)
        design_run.run_notebook(design_id, insight)
        assert len(second) == 1
        assert [run.number for run in _log(insight, design_id).runs] == [1]
        # The lock is let go: the next run is taken.
        assert design_run.run_notebook(design_id, insight)["run"] == 2

    def test_a_notebook_that_is_not_utf8(self, insight: Path) -> None:
        design_id = _design(insight)
        (insight / "notebooks" / f"{design_id}.py").write_bytes(b"\xff\xfe")
        with pytest.raises(ValueError, match="UTF-8"):
            design_run.run_notebook(design_id, insight)

    def test_a_record_that_does_not_read_is_left_as_it_was(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        launched(insight, design_id)
        _record(insight, design_id).write_text("design_id: x\nruns: 5\n")
        before = _record(insight, design_id).read_bytes()
        with pytest.raises(ValueError, match="move"):
            design_run.run_notebook(design_id, insight)
        assert _record(insight, design_id).read_bytes() == before

    def test_a_record_that_is_a_link(
        self, insight: Path, tmp_path: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        launched(insight, design_id)
        target = tmp_path / "elsewhere.yaml"
        target.write_text(f"design_id: {design_id}\nruns: []\n")
        _record(insight, design_id).symlink_to(target)
        with pytest.raises(ValueError, match="move"):
            design_run.run_notebook(design_id, insight)
        assert _record(insight, design_id).is_symlink()
        assert target.read_text() == f"design_id: {design_id}\nruns: []\n"


class TestLoadRuns:
    def test_none_without_a_record(self, insight: Path) -> None:
        assert design_run.load_runs("LIB-H01", insight) is None

    def test_none_for_a_record_that_does_not_read(self, insight: Path) -> None:
        _record(insight, "LIB-H01").write_text("runs: 5\n")
        assert design_run.load_runs("LIB-H01", insight) is None

    def test_none_for_a_link(self, insight: Path, tmp_path: Path) -> None:
        target = tmp_path / "t.yaml"
        target.write_text("design_id: LIB-H01\nruns: []\n")
        _record(insight, "LIB-H01").symlink_to(target)
        assert design_run.load_runs("LIB-H01", insight) is None

    def test_none_for_the_record_of_another_design(self, insight: Path) -> None:
        _record(insight, "LIB-H01").write_text("design_id: LIB-H02\nruns: []\n")
        assert design_run.load_runs("LIB-H01", insight) is None

    def test_the_log_of_a_record_that_reads(self, insight: Path) -> None:
        _record(insight, "LIB-H01").write_text("design_id: LIB-H01\nruns: []\n")
        assert design_run.load_runs("LIB-H01", insight) == RunLog(design_id="LIB-H01")

    def test_an_id_that_is_not_an_id(self, insight: Path) -> None:
        with pytest.raises(ValueError, match="Invalid design_id"):
            design_run.load_runs("../x", insight)


class TestPrimary:
    def _design(self, *metrics: dict[str, str]) -> AnalysisDesign:
        return AnalysisDesign.model_validate(
            {
                "id": "LIB-H01",
                "title": "t",
                "status": "analyzing",
                "hypothesis_statement": "s",
                "hypothesis_background": "b",
                "metrics": list(metrics),
                "updated_at": "2026-11-28T10:00:00+09:00",
                "analysis_started_at": "2026-11-28T10:00:00+09:00",
            }
        )

    def _verdict(self, metrics: dict[str, Any]) -> dict[str, object]:
        return parse_verdict(json.dumps({"metrics": metrics}).encode(), "v.json")

    def test_none_without_a_verdict(self) -> None:
        assert design_run._primary(self._design({"target": "a"}), None) == []

    def test_one_snapshot_per_primary_metric_in_the_order_of_the_design(self) -> None:
        design = self._design(
            {"target": "a"},
            {"target": "g", "tier": "guardrail"},
            {"target": "b", "tier": "primary"},
            {"target": "c"},
        )
        verdict = self._verdict(
            {
                "b": {"value": 2, "judgment": "rejected", "sample_size": 12},
                "a": {"value": 1.5, "judgment": "supported", "sample_size": 30},
                "g": {"value": 0.1},
            }
        )
        assert design_run._primary(design, verdict) == [
            PrimarySnapshot(value=1.5, judgment="supported", sample_size=30),
            PrimarySnapshot(value=2.0, judgment="rejected", sample_size=12),
            PrimarySnapshot(),
        ]

    @pytest.mark.parametrize("judgment", [["supported"], {"a": 1}, 3, "maybe"])
    def test_a_judgment_that_is_not_one_of_the_words_is_none(
        self, judgment: object
    ) -> None:
        verdict = self._verdict({"a": {"value": 1, "judgment": judgment}})
        got = design_run._primary(self._design({"target": "a"}), verdict)
        assert got == [PrimarySnapshot(value=1.0)]

    def test_a_value_that_is_not_finite_is_none(self) -> None:
        verdict = self._verdict({"a": {"value": float("nan")}})
        got = design_run._primary(self._design({"target": "a"}), verdict)
        assert got == [PrimarySnapshot()]

    @pytest.mark.parametrize("size", [12.0, -3])
    def test_a_sample_size_that_is_no_count_is_none(self, size: float) -> None:
        # Layer A reads the same text the same way (sample_size_integer).
        verdict = self._verdict({"a": {"value": 1, "sample_size": size}})
        got = design_run._primary(self._design({"target": "a"}), verdict)
        assert got[0].sample_size is None

    def test_a_judgment_that_is_not_one_of_the_three_words_is_none(self) -> None:
        verdict = self._verdict({"a": {"value": 1, "judgment": "maybe"}})
        got = design_run._primary(self._design({"target": "a"}), verdict)
        assert got[0].judgment is None

    def test_a_value_that_is_text_is_none(self) -> None:
        verdict = self._verdict({"a": {"value": "high"}})
        got = design_run._primary(self._design({"target": "a"}), verdict)
        assert got[0].value is None


def _allowlist(insight: Path, text: str | None) -> None:
    if text is not None:
        rules = insight / "rules"
        rules.mkdir(exist_ok=True)
        (rules / "package_allowlist.yaml").write_text(text, encoding="utf-8")


def _listed(**names: str) -> str:
    body = "".join(f"  {key}: {value}\n" for key, value in names.items())
    return f"allowed_packages:\n{body}"


class TestWithPackages:
    def test_no_file_adds_nothing(self, insight: Path) -> None:
        assert design_run.with_packages("import foo\n", insight) == []

    @pytest.mark.parametrize(
        "text", ["a: [", "- x\n", "other: 1\n", "allowed_packages: 5\n", ""]
    )
    def test_a_file_that_cannot_be_read_is_an_error(
        self, insight: Path, text: str
    ) -> None:
        _allowlist(insight, text)
        with pytest.raises(ValueError, match="allowed_packages|allowlist"):
            design_run.with_packages("import foo\n", insight)

    @pytest.mark.parametrize(
        "pip", ["evil.tar.gz", "pkg-1.0-py3-none-any.whl", "pkg.ZIP", "pkg.tgz"]
    )
    def test_a_value_uv_would_read_as_an_archive_is_refused(
        self, insight: Path, pip: str
    ) -> None:
        _allowlist(insight, _listed(foo=pip))
        with pytest.raises(ValueError, match="not a package name"):
            design_run.with_packages("import foo\n", insight)

    def test_an_empty_mapping_adds_nothing(self, insight: Path) -> None:
        _allowlist(insight, "allowed_packages: {}\n")
        assert design_run.with_packages("import foo\n", insight) == []

    def test_a_package_the_notebook_imports_and_the_file_lists_is_passed(
        self, insight: Path
    ) -> None:
        _allowlist(insight, _listed(sklearn="scikit-learn", zeta="zeta-pkg"))
        text = "import sklearn.linear_model\nfrom zeta.sub import a\n"
        assert design_run.with_packages(text, insight) == ["scikit-learn", "zeta-pkg"]

    def test_a_package_listed_but_not_imported_is_not_passed(
        self, insight: Path
    ) -> None:
        _allowlist(insight, _listed(sklearn="scikit-learn"))
        assert design_run.with_packages("import os\n", insight) == []

    def test_a_relative_import_is_not_a_package(self, insight: Path) -> None:
        _allowlist(insight, _listed(local="local-pkg"))
        assert design_run.with_packages("from . import local\n", insight) == []

    def test_a_package_of_the_default_allowlist_is_never_passed(
        self, insight: Path
    ) -> None:
        _allowlist(
            insight, _listed(insight_blueprint="insight-blueprint-lineage", np="numpy")
        )
        text = "import insight_blueprint\nimport np\nimport pandas\n"
        assert design_run.with_packages(text, insight) == []

    @pytest.mark.parametrize("name", ["os", "re", "math", "socket"])
    def test_a_standard_library_module_listed_is_never_passed(
        self, insight: Path, name: str
    ) -> None:
        # notebook-contract.md asks the allowlist to list these, and uv cannot
        # install them: passing one stops the notebook before its first cell.
        _allowlist(insight, _listed(**{name: name}, sklearn="scikit-learn"))
        text = f"import {name}\nimport sklearn\n"
        assert design_run.with_packages(text, insight) == ["scikit-learn"]

    def test_a_name_listed_twice_is_passed_once_and_sorted(self, insight: Path) -> None:
        _allowlist(insight, _listed(a="same", b="same", c="alpha"))
        assert design_run.with_packages("import a, b, c\n", insight) == [
            "alpha",
            "same",
        ]

    def test_a_notebook_that_does_not_parse_adds_nothing(self, insight: Path) -> None:
        _allowlist(insight, _listed(foo="foo"))
        assert design_run.with_packages("def (:\n", insight) == []

    @pytest.mark.parametrize(
        "pip", ["-e", "git+https://x", "'a b'", "../x", "'-r'", "'x '"]
    )
    def test_a_pip_name_that_is_not_a_name_is_refused(
        self, insight: Path, pip: str
    ) -> None:
        _allowlist(insight, _listed(foo=pip))
        with pytest.raises(ValueError, match="foo"):
            design_run.with_packages("import foo\n", insight)

    def test_a_pip_name_that_is_not_a_string_is_refused(self, insight: Path) -> None:
        _allowlist(insight, _listed(foo="[1]"))
        with pytest.raises(ValueError, match="foo"):
            design_run.with_packages("import foo\n", insight)

    def test_the_default_allowlist_is_the_one_the_contract_names(self) -> None:
        contract = (
            Path(design_run.__file__).resolve().parents[1]
            / "analysis-notebook"
            / "references"
            / "notebook-contract.md"
        ).read_text(encoding="utf-8")
        block = section(contract, "### Default allowlist")
        fenced = re.search(r"```yaml\n(.*?)```", block, re.DOTALL)
        assert fenced
        assert (
            yaml.safe_load(fenced.group(1))["allowed_packages"]
            == design_run.DEFAULT_ALLOWLIST
        )

    def test_the_default_allowlist_ships_in_the_plugin_env(self) -> None:
        pyproject = tomllib.loads(
            (design_run.PLUGIN_ROOT / "pyproject.toml").read_text("utf-8")
        )
        shipped = " ".join(pyproject["project"]["optional-dependencies"]["notebook"])
        for pip in ("pandas", "matplotlib", "numpy"):
            assert pip in shipped


class TestRunCommand:
    def test_it_runs_the_notebook_in_the_plugin_env_with_the_notebook_extra(
        self, insight: Path
    ) -> None:
        notebook = insight / "notebooks" / "LIB-H01.py"
        assert design_run.run_command(notebook, []) == [
            "uv",
            "run",
            "--project",
            str(design_run.PLUGIN_ROOT),
            "--extra",
            "notebook",
            "python",
            str(notebook),
        ]

    def test_each_package_adds_a_with_before_python(self, insight: Path) -> None:
        notebook = insight / "notebooks" / "LIB-H01.py"
        argv = design_run.run_command(notebook, ["a", "b"])
        assert argv[-6:] == ["--with", "a", "--with", "b", "python", str(notebook)]


class TestClassifyDiff:
    def test_equal_texts_differ_in_no_kind(self) -> None:
        assert design_run.classify_diff("a", "a") == []

    def test_a_difference_in_a_text_off_the_contract_is_outside(self) -> None:
        assert design_run.classify_diff("a", "b") == [DiffKind.outside]


CELLS = ("imports", "data_load", "data_prep", "analysis", "viz", "verdict", "lineage")
JOINING = "df = raw_df.merge(other, on='k'{})\n"


def _contract(prep: str, analysis: str = "x = 1\n") -> str:
    """A notebook of the seven cells with *prep* and *analysis* as the body of two."""
    imports = "import pandas as pd\nimport numpy as np\n"
    bodies = (imports, "raw_df = None\n", prep, analysis) + (
        "y = 1\n",
        "z = 1\n",
        "w = 1\n",
    )
    return "".join(
        f"# %% {name}\n{body}" for name, body in zip(CELLS, bodies, strict=True)
    )


def _join(*, duplicated: int = 0, left: int = 5, after: int = 5) -> RunCapture:
    return RunCapture(
        declared=[BROKEN],
        joins=[
            JoinRecord(
                expect="m:1",
                rows_left=left,
                rows_after=after,
                duplicated_left_keys=0,
                duplicated_right_keys=duplicated,
            )
        ],
    )


class TestAFixToAJoinHoldsOnlyIfTheRunShowsIt:
    """US-2: the command reads the counts of the run before it calls a join fix F1."""

    def _fixed(
        self,
        insight: Path,
        launched: Callable[..., Launch],
        capture: RunCapture | None,
    ) -> dict[str, Any]:
        design_id = _design(insight)
        _notebook(insight, design_id, _contract(JOINING.format("")))
        launched(
            insight, design_id, capture=RunCapture(declared=[BROKEN]), verdict=VERDICT
        )
        design_run.run_notebook(design_id, insight)
        _notebook(insight, design_id, _contract(JOINING.format(", validate='m:1'")))
        launched(insight, design_id, capture=capture)
        return design_run.run_notebook(design_id, insight)

    def test_counts_that_show_a_right_table_without_repeats_leave_it_f1(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        result = self._fixed(insight, launched, _join())
        assert result["diff_from_base"] == ["F1"]

    def test_a_join_without_counts_leaves_it_f1(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        # Pandas stopped the run on a repeated key, so reaching the close shows it.
        result = self._fixed(insight, launched, RunCapture())
        assert result["diff_from_base"] == ["F1"]

    def test_a_run_that_never_closed_is_outside(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        assert self._fixed(insight, launched, None)["diff_from_base"] == ["outside"]

    def test_a_repeated_key_in_the_right_table_is_outside(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        result = self._fixed(insight, launched, _join(duplicated=1))
        assert result["diff_from_base"] == ["outside"]

    def test_a_join_that_changed_the_rows_is_outside(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        result = self._fixed(insight, launched, _join(after=6))
        assert result["diff_from_base"] == ["outside"]

    def test_the_other_kinds_stay_when_f1_is_turned_outside(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id, _contract(JOINING.format("")))
        launched(
            insight, design_id, capture=RunCapture(declared=[BROKEN]), verdict=VERDICT
        )
        design_run.run_notebook(design_id, insight)
        after = _contract(
            JOINING.format(", validate='m:1'"), analysis="np.random.seed(1)\nx = 1\n"
        )
        _notebook(insight, design_id, after)
        launched(insight, design_id, capture=None)
        result = design_run.run_notebook(design_id, insight)
        assert result["diff_from_base"] == ["F2", "outside"]


def _reflect(insight: Path, design_id: str, kind: str = "reflect") -> None:
    design_journal.append_journal_event(
        design_id, {"type": kind, "content": "the analyst answered"}, insight
    )


class TestTheFirstRunAfterTheAnswer:
    """The answer is a ``reflect`` event of the journal, later than the latest run."""

    def _broken(
        self, insight: Path, launched: Callable[..., Launch], design_id: str
    ) -> dict[str, Any]:
        launched(
            insight, design_id, capture=RunCapture(declared=[BROKEN]), verdict=VERDICT
        )
        return design_run.run_notebook(design_id, insight)

    def _two_runs_with(
        self, insight: Path, launched: Callable[..., Launch], event: str | None
    ):
        design_id = _design(insight)
        _notebook(insight, design_id)
        self._broken(insight, launched, design_id)
        if event is not None:
            _reflect(insight, design_id, event)
        return design_id, self._broken(insight, launched, design_id)

    def test_a_reflect_event_after_the_latest_run_makes_the_next_a_new_base(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id, second = self._two_runs_with(insight, launched, "reflect")
        assert second["base_run"] == 2
        assert _log(insight, design_id).run(2).after_answer is True

    def test_a_reflect_event_before_the_latest_run_is_inherited_over(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        _reflect(insight, design_id)
        self._broken(insight, launched, design_id)
        second = self._broken(insight, launched, design_id)
        assert second["base_run"] == 1
        assert _log(insight, design_id).run(2).after_answer is False

    def test_an_event_of_another_type_is_no_answer(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        _, second = self._two_runs_with(insight, launched, "observation")
        assert second["base_run"] == 1

    def test_without_a_journal_the_base_is_inherited(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        _, second = self._two_runs_with(insight, launched, None)
        assert second["base_run"] == 1

    def test_each_run_is_stamped_with_a_time(
        self, insight: Path, launched: Callable[..., Launch]
    ) -> None:
        design_id, _ = self._two_runs_with(insight, launched, None)
        log = _log(insight, design_id)
        first, second = log.run(1).created_at, log.run(2).created_at
        assert first is not None and second is not None and first <= second


class TestAnsweredSince:
    def _record(self, **more: Any) -> RunRecord:
        fields: dict[str, Any] = {
            "number": 1,
            "notebook_digest": "n",
            "verdict_digest": None,
            "design_digest": "d",
            "closed": True,
            "created_at": datetime(2026, 12, 15, 9, 0, tzinfo=UTC),
        }
        return RunRecord(**(fields | more))

    def _journal(self, insight: Path, *events: tuple[str, object]) -> None:
        journal = {
            "metadata": {"design_id": "D1"},
            "events": [
                {"id": f"D1-E{n:02d}", "type": kind, "created_at": at}
                for n, (kind, at) in enumerate(events, start=1)
            ],
        }
        path = insight / "designs" / "D1_journal.yaml"
        path.write_text(yaml.safe_dump(journal), encoding="utf-8")

    def test_no_run_is_no_answer(self, insight: Path) -> None:
        assert design_run._answered_since("D1", insight, None) is False

    def test_a_run_without_a_time_is_no_answer(self, insight: Path) -> None:
        self._journal(insight, ("reflect", "2030-01-01T00:00:00+09:00"))
        run = self._record(created_at=None)
        assert design_run._answered_since("D1", insight, run) is False

    def test_a_reflect_event_at_the_time_of_the_run_or_later_is_an_answer(
        self, insight: Path
    ) -> None:
        self._journal(insight, ("reflect", "2026-12-15T18:00:00+09:00"))
        assert design_run._answered_since("D1", insight, self._record()) is True

    def test_a_reflect_event_before_the_run_is_no_answer(self, insight: Path) -> None:
        self._journal(insight, ("reflect", "2026-12-15T08:59:00+00:00"))
        assert design_run._answered_since("D1", insight, self._record()) is False

    def test_the_zones_are_compared_as_times(self, insight: Path) -> None:
        # 09:00 UTC is 18:00 in Tokyo: 17:59 there is the minute before.
        self._journal(insight, ("reflect", "2026-12-15T17:59:00+09:00"))
        assert design_run._answered_since("D1", insight, self._record()) is False

    def test_an_event_time_that_cannot_be_read_is_no_answer(
        self, insight: Path
    ) -> None:
        self._journal(
            insight,
            ("reflect", "yesterday"),
            ("reflect", None),
            ("reflect", "2030-01-01T00:00:00"),
        )
        assert design_run._answered_since("D1", insight, self._record()) is False

    def test_a_journal_that_does_not_read_is_no_answer(self, insight: Path) -> None:
        (insight / "designs" / "D1_journal.yaml").write_text("- not\n- a mapping\n")
        assert design_run._answered_since("D1", insight, self._record()) is False


def _snap(judgment: str = "supported", size: int | None = 10) -> PrimarySnapshot:
    return PrimarySnapshot.model_validate(
        {"value": 1.0, "judgment": judgment, "sample_size": size}
    )


def _broke(*labels: str) -> list[InvariantResult]:
    return [BROKEN.model_copy(update={"label": label}) for label in labels]


def _logged(*runs: dict[str, Any]) -> RunLog:
    """A log of the runs given as the keywords of ``RunLog.appended``."""
    log = RunLog(design_id="D1")
    for run in runs:
        kinds = run.get("diff", [])
        log = log.appended(
            notebook_digest=run["notebook"],
            verdict_digest=run.get("verdict", "v"),
            design_digest="d",
            closed=True,
            results=run.get("results", _broke(*run.get("broke", ()))),
            primary=run.get("primary", [_snap()]),
            scan=[],
            after_answer=run.get("after", False),
            diff=lambda base, kinds=kinds: kinds,
        )
    return log


class TestFixableBy:
    """The command, not the agent, says which kind fixes a break (FLOW-0027)."""

    def _log(self) -> RunLog:
        results = [
            BROKEN.model_copy(
                update={"layer": InvariantLayer.B, "kind": kind, "label": ""}
            )
            for kind in ("join_cardinality", "no_try")
        ]
        return _logged({"notebook": "a", "results": results})

    def test_each_broken_result_of_the_json_names_the_kind_that_fixes_it(self) -> None:
        broken = design_run.run_json(self._log(), 0)["broken"]
        assert [(b["kind"], b["fixable_by"]) for b in broken] == [
            ("join_cardinality", "F1"),
            ("no_try", None),
        ]

    def test_the_record_does_not_keep_it(self) -> None:
        assert "fixable_by" not in self._log().runs[-1].results[0].model_dump()


class TestStopFixing:
    """US-2 AC 3 and 4: the command says when the agent must stop and put the base back."""

    def test_a_log_without_a_break_has_nothing_to_stop(self) -> None:
        assert design_run.stop_fixing(_logged({"notebook": "a"})) == []

    def test_the_run_that_broke_first_has_nothing_to_stop(self) -> None:
        assert design_run.stop_fixing(_logged({"notebook": "a", "broke": ["x"]})) == []

    def test_a_notebook_equal_to_the_base_again_has_nothing_to_stop(self) -> None:
        log = _logged({"notebook": "a", "broke": ["x"]}, {"notebook": "a"})
        assert design_run.stop_fixing(log) == []

    def test_the_reasons_stay_once_the_base_is_put_back(self) -> None:
        # The run of the base put back has no difference of its own; without
        # the reasons of the runs before it, the agent would start fixing again.
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.outside]},
            {"notebook": "a", "broke": ["x"]},
        )
        assert design_run.stop_fixing(log) == [design_run.FixStop.outside]

    def test_the_reasons_of_every_run_on_the_base_are_given_once_in_order(self) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.F1], "broke": ["x", "y"]},
            {"notebook": "c", "diff": [DiffKind.outside], "broke": ["x", "y"]},
        )
        assert design_run.stop_fixing(log) == [
            design_run.FixStop.outside,
            design_run.FixStop.newly_broken,
        ]

    def test_the_reasons_end_with_the_base_when_the_analyst_answered(self) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.outside]},
            {"notebook": "b", "after": True},
        )
        assert design_run.stop_fixing(log) == []

    def test_a_fix_inside_the_kinds_that_kept_the_primary_has_nothing_to_stop(
        self,
    ) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]}, {"notebook": "b", "diff": [DiffKind.F1]}
        )
        assert design_run.stop_fixing(log) == []

    def test_a_break_before_any_verdict_has_no_base_and_nothing_to_stop(self) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"], "verdict": None, "primary": []},
            {"notebook": "b"},
        )
        assert log.runs[-1].base_run is None
        assert design_run.stop_fixing(log) == []

    def test_a_fix_that_stops_before_its_verdict_stops_the_fixing(self) -> None:
        # The base always wrote a verdict, so there is a notebook to put back.
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.F1], "verdict": None, "primary": []},
        )
        assert design_run.stop_fixing(log) == [design_run.FixStop.primary_moved]

    def test_a_difference_outside_stops(self) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.outside]},
        )
        assert design_run.stop_fixing(log) == [design_run.FixStop.outside]

    def test_a_primary_metric_that_moved_stops(self) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.F1], "primary": [_snap("rejected")]},
        )
        assert design_run.stop_fixing(log) == [design_run.FixStop.primary_moved]

    def test_a_break_the_base_did_not_have_stops(self) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.F1], "broke": ["x", "y"]},
        )
        assert design_run.stop_fixing(log) == [design_run.FixStop.newly_broken]

    def test_a_break_the_base_had_does_not_stop_by_itself(self) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x", "y"]},
            {"notebook": "b", "diff": [DiffKind.F1], "broke": ["x"]},
        )
        assert design_run.stop_fixing(log) == []

    def test_the_same_kind_tried_in_two_notebooks_with_the_break_left_stops(
        self,
    ) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.F1], "broke": ["x"]},
            {"notebook": "c", "diff": [DiffKind.F1], "broke": ["x"]},
        )
        assert design_run.stop_fixing(log) == [design_run.FixStop.same_kind_twice]

    def test_the_same_notebook_run_twice_is_one_try(self) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.F1], "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.F1], "broke": ["x"]},
        )
        assert design_run.stop_fixing(log) == []

    def test_two_tries_of_the_same_kind_end_in_a_run_that_holds_say_nothing(
        self,
    ) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.F1], "broke": ["x"]},
            {"notebook": "c", "diff": [DiffKind.F1]},
        )
        assert design_run.stop_fixing(log) == []

    def test_two_tries_of_different_kinds_are_not_the_same_kind(self) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.F1], "broke": ["x"]},
            {"notebook": "c", "diff": [DiffKind.F2], "broke": ["x"]},
        )
        assert design_run.stop_fixing(log) == []

    def test_a_kind_kept_in_a_second_fix_counts_as_tried_twice(self) -> None:
        # The difference is told from the base, so the first fix is in the
        # second notebook too: with a break left, two notebooks are the end.
        log = _logged(
            {"notebook": "a", "broke": ["x", "y"]},
            {"notebook": "b", "diff": [DiffKind.F1], "broke": ["y"]},
            {"notebook": "c", "diff": [DiffKind.F1, DiffKind.F2], "broke": ["y"]},
        )
        assert design_run.stop_fixing(log) == [design_run.FixStop.same_kind_twice]

    def test_tries_on_an_earlier_base_are_not_counted(self) -> None:
        # Run 3 broke after the analyst answered, so it is a base of its own.
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.F1], "broke": ["x"]},
            {"notebook": "c", "broke": ["x"], "after": True},
            {"notebook": "d", "diff": [DiffKind.F1], "broke": ["x"]},
        )
        assert design_run.stop_fixing(log) == []

    def test_every_reason_is_listed_in_the_order_of_the_enum(self) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.F1], "broke": ["x"]},
            {
                "notebook": "c",
                "diff": [DiffKind.F1, DiffKind.outside],
                "broke": ["x", "y"],
                "primary": [_snap("rejected")],
            },
        )
        assert design_run.stop_fixing(log) == list(design_run.FixStop)

    def test_the_members_are_the_four_reasons(self) -> None:
        assert [r.value for r in design_run.FixStop] == [
            "outside",
            "primary_moved",
            "newly_broken",
            "same_kind_twice",
        ]

    def test_the_json_prints_the_reasons(self) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.outside]},
        )
        assert design_run.run_json(log, 0)["stop_fixing"] == ["outside"]

    def test_the_json_prints_none_for_a_first_run(self) -> None:
        assert design_run.run_json(_logged({"notebook": "a"}), 0)["stop_fixing"] == []

    def test_the_json_says_whether_the_notebook_is_the_one_of_the_base(self) -> None:
        changed = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.outside]},
        )
        assert design_run.run_json(changed, 0)["notebook_is_base"] is False
        put_back = _logged(
            {"notebook": "a", "broke": ["x"]},
            # The design changed: a difference though the notebook is the same.
            {"notebook": "a", "diff": [DiffKind.outside], "broke": ["x"]},
        )
        assert design_run.run_json(put_back, 0)["notebook_is_base"] is True

    def test_the_json_says_nothing_of_the_base_notebook_without_a_base(self) -> None:
        assert (
            design_run.run_json(_logged({"notebook": "a"}), 0)["notebook_is_base"]
            is None
        )

    def test_the_record_does_not_hold_whether_the_notebook_is_the_base(self) -> None:
        log = _logged({"notebook": "a", "broke": ["x"]})
        assert "notebook_is_base" not in json.dumps(log.model_dump(mode="json"))

    def test_the_record_does_not_hold_the_reasons(self) -> None:
        log = _logged(
            {"notebook": "a", "broke": ["x"]},
            {"notebook": "b", "diff": [DiffKind.outside]},
        )
        assert "stop_fixing" not in json.dumps(log.model_dump(mode="json"))


class TestTheCommand:
    def test_it_prints_one_json_object(
        self,
        insight: Path,
        launched: Callable[..., Launch],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        design_id = _design(insight)
        _notebook(insight, design_id)
        launched(insight, design_id, verdict=VERDICT)
        code = design_io._main(["run", "--base-dir", str(insight), "--id", design_id])
        assert code == 0
        printed = json.loads(capsys.readouterr().out)
        assert printed["run"] == 1 and printed["standing"] == "untouched"

    def test_it_asks_for_an_id(
        self, insight: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert design_io._main(["run", "--base-dir", str(insight)]) == 1
        assert "design_io: run requires --id" in capsys.readouterr().err

    @pytest.mark.parametrize("flag", ["--target", "--status"])
    def test_it_takes_the_id_only(
        self, insight: Path, capsys: pytest.CaptureFixture[str], flag: str
    ) -> None:
        argv = ["run", "--base-dir", str(insight), "--id", "LIB-H01", flag, "x"]
        assert design_io._main(argv) == 1
        assert "run takes --id only" in capsys.readouterr().err


def test_the_record_and_the_verdict_table_spell_the_same_judgments() -> None:
    """models cannot import skills, so the words are written twice."""
    from typing import get_args

    from insight_blueprint.models.run import Judgment
    from skills._shared.verdict_table import MetricJudgment

    assert set(get_args(Judgment)) == {word.value for word in MetricJudgment}


def test_a_verdict_nested_too_deep_is_refused_as_one_that_does_not_parse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _decoder_stops_at_depth(monkeypatch)
    with pytest.raises(ValueError, match="v.json is not valid JSON"):
        parse_verdict(_DEEP.encode(), "v.json")
