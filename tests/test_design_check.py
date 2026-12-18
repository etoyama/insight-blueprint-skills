"""The check of the computation: what the code looks at, the record and its reader.

Epic 36, Story 36.4 (ADR-0070). US-4 AC 1: one result per subject. AC 2: the
code looks at the metrics, the figures and the order of the cells. AC 5: the
check remembers its verdict, and reads as not done once the verdict changed.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from insight_blueprint.models.check import (
    CheckResult,
    CheckSubject,
    design_digest,
)
from insight_blueprint.validate import validate_schema
from skills._shared import design_check, design_io
from skills._shared._atomic import atomic_write_yaml
from skills._shared.design_note_check import (
    CHECK_SUBJECT_WORDS,
    NoteCheck,
    check_summary,
)
from tests._runs import record_run as _record_run

REPO_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = (
    REPO_ROOT / "tests" / "integration" / "fixtures" / "sample_notebook.py"
).read_text(encoding="utf-8")
CRITERION = "supported at 2.0 days or more, rejected under 1.0 day"
VERDICT = {
    "conclusion": "the gap is two days",
    "metrics": {
        "wait_days_gap": {"value": 2.1, "support_line": 2.0, "judgment": "supported"},
        "missing_rate": {"value": 0.01, "threshold": 0.05, "pass": True},
    },
    "figures": [{"file": "LIB-H01_fig01.png", "title": "gap"}],
}
READ_BY_THE_AGENT = (
    "population",
    "grain",
    "denominator",
    "extraction",
    "compared_against",
    "criterion",
)


@pytest.fixture
def insight(tmp_path: Path) -> Path:
    base = tmp_path / ".insight"
    (base / "designs").mkdir(parents=True)
    (base / "notebooks").mkdir()
    return base


def _confirmation(insight: Path) -> str:
    design_id = design_io.create_design(
        theme_id="LIB",
        title="Holding books longer",
        hypothesis_statement="A longer hold shortens the wait",
        hypothesis_background="Seven days leave many unclaimed",
        methodology={"method": "difference of means"},
        metrics=[
            {"target": "wait_days_gap", "tier": "primary", "comparison": CRITERION},
            {"target": "missing_rate", "tier": "guardrail", "comparison": "under 5%"},
        ],
        chart=[{"intent": "comparison", "type": "bar"}],
        base_dir=insight,
    )["id"]
    design_io.transition_status(design_id, "analyzing", insight)
    return design_id


def _exploration(insight: Path) -> str:
    design_id = design_io.create_design(
        theme_id="LIB",
        title="How long people wait",
        analysis_intent="exploratory",
        exploration_question="How far apart are the branches?",
        exploration_background="Nobody has measured the spread",
        methodology={"method": "describe"},
        metrics=[{"target": "wait_days_gap"}],
        base_dir=insight,
    )["id"]
    design_io.transition_status(design_id, "analyzing", insight)
    return design_id


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8


def _save_result(
    insight: Path,
    design_id: str,
    verdict: dict | None = None,
    notebook: str = NOTEBOOK,
    *,
    not_saved: tuple[str, ...] = (),
    run: bool = True,
) -> Path:
    """Write the notebook, the verdict and each figure it lists but *not_saved*.

    With *run*, the record of the runs holds one run of these very files, as
    ``design_io run`` leaves it.
    """
    notebooks = insight / "notebooks"
    (notebooks / f"{design_id}.py").write_text(notebook, encoding="utf-8")
    verdict = VERDICT if verdict is None else verdict
    for figure in verdict.get("figures", []):
        if figure.get("file") and figure["file"] not in not_saved:
            (notebooks / figure["file"]).write_bytes(PNG)
    path = notebooks / f"{design_id}_verdict.json"
    path.write_text(json.dumps(verdict), "utf-8")
    if run:
        _record_run(insight, design_id)
    return path


def _payload(
    insight: Path, design_id: str, *, without: tuple[str, ...] = (), **items: dict
) -> dict:
    """What a reader sends after reading the files of *design_id* as they are now."""
    reading = design_check.check_reading(design_id, insight)
    return {
        "checked_by": "check_agent",
        "verdict_digest": reading.verdict_digest,
        "design_digest": reading.design_digest,
        "notebook_digest": reading.notebook_digest,
        "items": [
            {"subject": subject, "result": "agrees"} | items.get(subject, {})
            for subject in READ_BY_THE_AGENT
            if subject not in without
        ],
    }


def _code_items(
    insight: Path, verdict: dict, notebook: str | None = NOTEBOOK
) -> dict[CheckSubject, design_check.CheckItem]:
    design_id = _confirmation(insight)
    design = validate_schema(design_io.load_design(design_id, insight))
    # The figures the verdict lists are on file, as a notebook that ran leaves them.
    _save_result(insight, design_id, verdict)
    notebooks = insight / "notebooks"
    items = design_check.code_items(
        design,
        verdict,
        notebook,
        notebooks,
        log=None,
        current=False,
        code_current=False,
    )
    return {item.subject: item for item in items}


def _json(reading: design_check.CheckReading) -> dict:
    """The reading as ``design_io checked`` prints it."""
    return design_check.reading_json(reading)


def _record_path(insight: Path, design_id: str) -> Path:
    return insight / "designs" / f"{design_id}_check.yaml"


class TestTheMaterialOfAValueIsNotRead:
    """A metric may hold the material of its value (Epic 41); this check reads names."""

    def test_a_verdict_with_material_gives_the_items_of_one_without(
        self, tmp_path: Path
    ) -> None:
        material = {"aggregation": "mean", "total": 4.2, "count": 2}
        metrics = {
            name: {**metric, "material": material}
            for name, metric in VERDICT["metrics"].items()
        }
        bases = []
        for name in ("a", "b"):
            base = tmp_path / name / ".insight"
            (base / "designs").mkdir(parents=True)
            (base / "notebooks").mkdir()
            bases.append(base)
        with_material = _code_items(bases[0], VERDICT | {"metrics": metrics})
        without = _code_items(bases[1], VERDICT)
        assert {k: v.model_dump() for k, v in with_material.items()} == {
            k: v.model_dump() for k, v in without.items()
        }
        assert with_material[CheckSubject.metrics].result is CheckResult.agrees


class TestTheCodeLooksAtTheMetrics:
    """US-4 AC 2: the metrics of the design and of the verdict, by name."""

    def test_the_same_names_agree(self, insight: Path) -> None:
        item = _code_items(insight, VERDICT)[CheckSubject.metrics]
        assert item.result is CheckResult.agrees

    def test_a_metric_of_the_design_missing_from_the_verdict_differs(
        self, insight: Path
    ) -> None:
        metrics = {"wait_days_gap": VERDICT["metrics"]["wait_days_gap"]}
        item = _code_items(insight, VERDICT | {"metrics": metrics})[
            CheckSubject.metrics
        ]
        assert item.result is CheckResult.differs
        assert "missing_rate" in item.note
        assert "wait_days_gap" not in item.note
        assert item.cell == "analysis"

    def test_a_metric_of_the_verdict_the_design_does_not_have_differs(
        self, insight: Path
    ) -> None:
        metrics = VERDICT["metrics"] | {"gap_against_last_year": {"value": 0.3}}
        item = _code_items(insight, VERDICT | {"metrics": metrics})[
            CheckSubject.metrics
        ]
        assert item.result is CheckResult.differs
        assert "gap_against_last_year" in item.note
        assert "missing_rate" not in item.note

    def test_a_renamed_metric_is_named_on_both_sides(self, insight: Path) -> None:
        metrics = {"gap": {"value": 2.1}, "missing_rate": {"value": 0.01}}
        item = _code_items(insight, VERDICT | {"metrics": metrics})[
            CheckSubject.metrics
        ]
        assert "wait_days_gap" in item.note and "「gap」" in item.note

    def test_a_verdict_without_metrics_misses_every_metric(self, insight: Path) -> None:
        verdict = {k: v for k, v in VERDICT.items() if k != "metrics"}
        item = _code_items(insight, verdict)[CheckSubject.metrics]
        assert item.result is CheckResult.differs
        assert "wait_days_gap" in item.note and "missing_rate" in item.note


class TestTheCodeLooksAtTheFigures:
    """US-4 AC 2: as many figures as the design specifies."""

    def test_as_many_figures_as_charts_agree(self, insight: Path) -> None:
        item = _code_items(insight, VERDICT)[CheckSubject.figures]
        assert item.result is CheckResult.agrees

    def test_another_number_of_figures_differs(self, insight: Path) -> None:
        figures = [*VERDICT["figures"], {"file": "LIB-H01_fig02.png"}]
        item = _code_items(insight, VERDICT | {"figures": figures})[
            CheckSubject.figures
        ]
        assert item.result is CheckResult.differs
        assert "2" in item.note and "1" in item.note
        assert item.cell == "viz"

    def test_a_verdict_without_figures_holds_none(self, insight: Path) -> None:
        verdict = {k: v for k, v in VERDICT.items() if k != "figures"}
        item = _code_items(insight, verdict)[CheckSubject.figures]
        assert item.result is CheckResult.differs
        assert "0" in item.note


class TestTheCodeLooksAtTheOrderOfTheCells:
    """US-4 AC 2: the seven cells of the contract, in order."""

    def test_the_cells_of_the_contract_agree(self, insight: Path) -> None:
        item = _code_items(insight, VERDICT)[CheckSubject.cells]
        assert item.result is CheckResult.agrees

    def test_a_notebook_without_one_of_the_cells_differs(self, insight: Path) -> None:
        notebook = NOTEBOOK.replace("# %% viz\n", "")
        item = _code_items(insight, VERDICT, notebook)[CheckSubject.cells]
        assert item.result is CheckResult.differs
        assert "data_load" in item.note
        assert item.cell is None

    def test_without_a_notebook_the_cells_are_not_checkable(
        self, insight: Path
    ) -> None:
        item = _code_items(insight, VERDICT, None)[CheckSubject.cells]
        assert item.result is CheckResult.not_checkable
        assert item.note

    def test_the_code_gives_its_four_subjects_and_no_other(self, insight: Path) -> None:
        assert set(_code_items(insight, VERDICT)) == {
            CheckSubject.metrics,
            CheckSubject.figures,
            CheckSubject.cells,
            CheckSubject.invariants,
        }


class TestTheCodeReadsTheResultAsTheNoteShowsIt:
    """The check compares the figures and the metrics the analysis note shows."""

    def test_a_figure_whose_file_is_missing_is_not_counted(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        charts = [{"intent": "comparison"}, {"intent": "trend"}]
        design_io.update_design(design_id, {"chart": charts}, insight)
        figures = [{"file": "LIB-H01_fig01.png"}, {"file": "LIB-H01_fig02.png"}]
        verdict = VERDICT | {"figures": figures}
        _save_result(insight, design_id, verdict, not_saved=("LIB-H01_fig02.png",))
        reading = design_check.record_check(
            design_id, _payload(insight, design_id), insight
        )
        assert [d["subject"] for d in _json(reading)["differences"]] == ["figures"]
        assert "1 枚" in _json(reading)["differences"][0]["note"]

    def test_a_metric_that_is_not_an_object_is_not_counted(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        metrics = VERDICT["metrics"] | {"missing_rate": 0.01}
        verdict = VERDICT | {"metrics": metrics}
        _save_result(insight, design_id, verdict)
        reading = design_check.record_check(
            design_id, _payload(insight, design_id), insight
        )
        assert [d["subject"] for d in _json(reading)["differences"]] == ["metrics"]
        assert "missing_rate" in _json(reading)["differences"][0]["note"]


class TestCheckWritesTheRecord:
    """US-4 AC 1: one record per design, one result per subject."""

    def test_a_confirmation_gets_all_ten_subjects(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        record = design_io.read_yaml(_record_path(insight, design_id))
        assert [i["subject"] for i in record["items"]] == [
            s.value for s in CheckSubject
        ]
        assert {i["result"] for i in record["items"]} == {"agrees"}
        assert record["design_id"] == design_id
        assert record["checked_by"] == "check_agent"

    def test_an_exploration_holds_no_criterion(self, insight: Path) -> None:
        design_id = _exploration(insight)
        verdict = {"metrics": {"wait_days_gap": {"value": 1.8}}, "figures": []}
        _save_result(insight, design_id, verdict)
        payload = _payload(insight, design_id, without=("criterion",))
        design_check.record_check(design_id, payload, insight)
        record = design_io.read_yaml(_record_path(insight, design_id))
        assert "criterion" not in [i["subject"] for i in record["items"]]
        assert len(record["items"]) == 9

    def test_the_differences_come_back(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        metrics = VERDICT["metrics"] | {"gap_against_last_year": {"value": 0.3}}
        verdict = VERDICT | {"metrics": metrics}
        _save_result(insight, design_id, verdict)
        grain = {"result": "differs", "note": "per visit", "cell": "data_prep"}
        reading = design_check.record_check(
            design_id, _payload(insight, design_id, grain=grain), insight
        )
        assert _json(reading)["checked"] is True
        assert [d["subject"] for d in _json(reading)["differences"]] == [
            "grain",
            "metrics",
        ]
        assert (
            _json(reading)["differences"][0]
            == {
                "subject": "grain",
                "label": "粒度",
                "line": "粒度: per visit",
            }
            | grain
        )

    def test_checking_again_replaces_the_record(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        grain = {"result": "differs", "note": "per visit", "cell": "data_prep"}
        design_check.record_check(
            design_id, _payload(insight, design_id, grain=grain), insight
        )
        reading = design_check.record_check(
            design_id,
            _payload(insight, design_id) | {"checked_by": "same_session"},
            insight,
        )
        assert _json(reading)["differences"] == []
        assert _json(reading)["checked_by"] == "same_session"

    def test_the_status_and_the_journal_stay_as_they_were(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        before = design_io.load_design(design_id, insight)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        assert design_io.load_design(design_id, insight) == before
        assert not (insight / "designs" / f"{design_id}_journal.yaml").exists()


class TestCheckRefusesWhatItCannotRecord:
    def _refused(self, insight: Path, design_id: str, payload: dict, match: str):
        with pytest.raises(ValueError, match=match):
            design_check.record_check(design_id, payload, insight)
        assert not _record_path(insight, design_id).exists()

    @pytest.mark.parametrize("subject", ["metrics", "figures", "cells", "invariants"])
    def test_the_reader_cannot_answer_what_the_code_looks_at(
        self, insight: Path, subject: str
    ) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        payload = _payload(insight, design_id)
        payload["items"].append({"subject": subject, "result": "agrees"})
        self._refused(insight, design_id, payload, subject)

    def test_a_subject_the_reader_left_out(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        self._refused(
            insight,
            design_id,
            _payload(insight, design_id, without=("grain",)),
            "grain",
        )

    def test_a_confirmation_without_its_criterion(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        self._refused(
            insight,
            design_id,
            _payload(insight, design_id, without=("criterion",)),
            "criterion",
        )

    def test_an_exploration_with_a_criterion(self, insight: Path) -> None:
        design_id = _exploration(insight)
        verdict = {"metrics": {"wait_days_gap": {}}}
        _save_result(insight, design_id, verdict)
        self._refused(insight, design_id, _payload(insight, design_id), "criterion")

    def test_a_difference_without_its_cell(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        grain = {"result": "differs", "note": "per visit"}
        self._refused(
            insight, design_id, _payload(insight, design_id, grain=grain), "cell"
        )

    def test_no_word_on_who_checked(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        payload = {
            k: v for k, v in _payload(insight, design_id).items() if k != "checked_by"
        }
        self._refused(insight, design_id, payload, "checked_by")

    def test_no_word_on_which_verdict_was_read(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        payload = {
            k: v
            for k, v in _payload(insight, design_id).items()
            if k != "verdict_digest"
        }
        self._refused(insight, design_id, payload, "verdict_digest")

    def test_a_verdict_written_again_while_the_reader_read(self, insight: Path) -> None:
        """What the reader read of one verdict is not recorded for another."""
        design_id = _confirmation(insight)
        path = _save_result(insight, design_id)
        payload = _payload(insight, design_id)
        path.write_text(json.dumps(VERDICT | {"conclusion": "rerun"}), "utf-8")
        self._refused(insight, design_id, payload, "changed")

    @pytest.mark.parametrize("key", ["design_digest", "notebook_digest"])
    def test_no_word_on_which_design_or_notebook_was_read(
        self, insight: Path, key: str
    ) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        payload = {k: v for k, v in _payload(insight, design_id).items() if k != key}
        self._refused(insight, design_id, payload, key)

    def test_a_notebook_written_again_while_the_reader_read(
        self, insight: Path
    ) -> None:
        """The code the reader read is the code the subjects of the code are taken from."""
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        payload = _payload(insight, design_id)
        notebook = insight / "notebooks" / f"{design_id}.py"
        notebook.write_text(NOTEBOOK + "\nx = 1\n", "utf-8")
        self._refused(insight, design_id, payload, "notebook_digest")

    def test_a_design_written_again_while_the_reader_read(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        payload = _payload(insight, design_id)
        charts = [{"intent": "comparison"}, {"intent": "trend"}]
        design_io.update_design(design_id, {"chart": charts}, insight)
        self._refused(insight, design_id, payload, "design_digest")

    def test_a_payload_that_is_not_an_object(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        self._refused(insight, design_id, [], "payload")  # type: ignore[arg-type]

    def test_a_design_without_a_verdict(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        self._refused(insight, design_id, _payload(insight, design_id), "verdict")

    def test_a_verdict_that_is_not_json(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id).write_text("{not json", "utf-8")
        self._refused(insight, design_id, _payload(insight, design_id), "JSON")

    def test_a_design_that_does_not_exist(self, insight: Path) -> None:
        with pytest.raises(ValueError, match="not found"):
            design_check.record_check("LIB-H09", _payload(insight, "LIB-H09"), insight)


class TestTheCheckReadsTheRecordOfTheRuns:
    """Epic 41 US-1 AC 2, US-3 AC 4: the item of the invariants comes from the runs."""

    def test_a_run_of_these_files_that_held_agrees(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        reading = design_check.record_check(
            design_id, _payload(insight, design_id), insight
        )
        items = {i["subject"]: i for i in _json(reading)["items"]}
        assert items["invariants"]["result"] == "agrees"
        assert items["invariants"]["label"] == "数の確かめ"

    def test_a_verdict_without_a_run_on_record_differs(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id, run=False)
        reading = design_check.record_check(
            design_id, _payload(insight, design_id), insight
        )
        [difference] = _json(reading)["differences"]
        assert difference["subject"] == "invariants"
        assert "実行し直すと確かめられる" in difference["note"]
        assert "cell" not in difference

    def test_a_run_of_other_files_differs(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        path = _save_result(insight, design_id)
        path.write_text(json.dumps(VERDICT | {"conclusion": "by hand"}), "utf-8")
        reading = design_check.record_check(
            design_id, _payload(insight, design_id), insight
        )
        assert [d["subject"] for d in _json(reading)["differences"]] == ["invariants"]

    def test_a_run_added_after_the_check_leaves_it_not_done(
        self, insight: Path
    ) -> None:
        # The run may leave the verdict byte for byte as it was: the item read
        # then would say there is no run.
        design_id = _confirmation(insight)
        _save_result(insight, design_id, run=False)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        _record_run(insight, design_id)
        assert design_check.check_reading(design_id, insight).checked is False

    def test_any_run_added_after_the_check_leaves_it_not_done(
        self, insight: Path
    ) -> None:
        # The check names the latest run it read by its number, not by the
        # words of its item: a plugin that words the item otherwise leaves the
        # checks on record done.
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        assert design_check.check_reading(design_id, insight).checked is True
        _record_run(insight, design_id)
        assert design_check.check_reading(design_id, insight).checked is False

    def test_the_words_of_the_item_on_record_do_not_decide_whether_it_is_done(
        self, insight: Path
    ) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        record = design_io.read_yaml(_record_path(insight, design_id))
        for item in record["items"]:
            if item["subject"] == "invariants":
                item["note"] = "worded by an earlier plugin"
        atomic_write_yaml(_record_path(insight, design_id), record)
        assert design_check.check_reading(design_id, insight).checked is True

    def test_a_record_saved_before_the_invariants_stays_done(
        self, insight: Path
    ) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id, run=False)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        record = design_io.read_yaml(_record_path(insight, design_id))
        record["items"] = [i for i in record["items"] if i["subject"] != "invariants"]
        atomic_write_yaml(_record_path(insight, design_id), record)
        reading = design_check.check_reading(design_id, insight)
        assert reading.checked is True
        assert len(_json(reading)["items"]) == 9


class TestTheReadingSaysWhetherTheLatestRunHasABaseRun:
    """ADR-0103 6: a delegated compute again waits while a run before a fix is kept.

    ``has_base_run`` reads the base run ``design_io run`` prints for the latest
    run, so the dialogue agent reads the case from the output (FLOW-0027).
    """

    def test_a_latest_run_with_a_base_run_has_one(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id, run=False)
        _record_run(insight, design_id, base_run=1)

        assert _json(design_check.check_reading(design_id, insight))["has_base_run"]

    def test_a_latest_run_without_a_base_run_has_none(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)

        reading = design_check.record_check(
            design_id, _payload(insight, design_id), insight
        )

        assert _json(reading)["has_base_run"] is False

    def test_no_run_on_record_has_none(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id, run=False)

        assert (
            _json(design_check.check_reading(design_id, insight))["has_base_run"]
            is False
        )


class TestTheReaderTellsWhetherTheCheckIsDone:
    """US-4 AC 5: done only for the verdict that is there now."""

    def test_without_a_verdict_there_is_nothing_to_check(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        design = design_io.load_design(design_id, insight)
        assert _json(design_check.check_reading(design_id, insight)) == {
            "line": None,
            "design_id": design_id,
            "has_verdict": False,
            "verdict_digest": None,
            "design_digest": design_digest(design),
            "notebook_digest": None,
            "checked": False,
            "checked_by": None,
            "items": [],
            "differences": [],
            "has_base_run": False,
        }

    def test_a_verdict_not_yet_checked(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        reading = design_check.check_reading(design_id, insight)
        assert (
            _json(reading)["has_verdict"] is True and _json(reading)["checked"] is False
        )
        # The name of the verdict a reader is about to read, to send back with its items.
        assert (
            _json(reading)["verdict_digest"]
            == _payload(insight, design_id)["verdict_digest"]
        )

    def test_a_checked_verdict_reads_as_the_command_returned(
        self, insight: Path
    ) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        grain = {"result": "differs", "note": "per visit", "cell": "data_prep"}
        written = design_check.record_check(
            design_id, _payload(insight, design_id, grain=grain), insight
        )
        reading = design_check.check_reading(design_id, insight)
        assert _json(reading) == _json(written)
        assert _json(reading)["checked"] is True
        assert len(_json(reading)["items"]) == 10

    def test_a_changed_verdict_reads_as_not_checked(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        path = _save_result(insight, design_id)
        grain = {"result": "differs", "note": "per visit", "cell": "data_prep"}
        design_check.record_check(
            design_id, _payload(insight, design_id, grain=grain), insight
        )
        metrics = VERDICT["metrics"] | {"wait_days_gap": {"value": 0.4}}
        path.write_text(json.dumps(VERDICT | {"metrics": metrics}), "utf-8")
        reading = design_check.check_reading(design_id, insight)
        assert _json(reading)["checked"] is False
        # What was read against another verdict is not shown for this one.
        assert _json(reading)["items"] == [] and _json(reading)["differences"] == []
        assert _json(reading)["checked_by"] is None

    def test_a_verdict_written_again_with_the_same_text_stays_checked(
        self, insight: Path
    ) -> None:
        design_id = _confirmation(insight)
        path = _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        path.write_text(path.read_text("utf-8"), "utf-8")
        assert design_check.check_reading(design_id, insight).checked is True

    def test_checking_the_new_verdict_makes_it_done_again(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        path = _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        again = VERDICT | {"conclusion": "again"}
        path.write_text(json.dumps(again), "utf-8")
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        assert design_check.check_reading(design_id, insight).checked is True

    @pytest.mark.parametrize(
        "record",
        [b"items: nothing\n", b"- a list\n", b"key: [unclosed\n", b"\xff\xfe\x00"],
        ids=["another shape", "not a mapping", "broken YAML", "not UTF-8"],
    )
    def test_a_record_that_does_not_read_is_not_a_check(
        self, insight: Path, record: bytes
    ) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        _record_path(insight, design_id).write_bytes(record)
        assert design_check.check_reading(design_id, insight).checked is False

    def test_a_record_that_is_a_folder_is_not_a_check(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        _record_path(insight, design_id).mkdir()
        assert design_check.check_reading(design_id, insight).checked is False

    def test_the_record_of_another_design_is_not_a_check(self, insight: Path) -> None:
        design_id, other = _confirmation(insight), _confirmation(insight)
        _save_result(insight, design_id)
        _save_result(insight, other)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        _record_path(insight, other).write_bytes(
            _record_path(insight, design_id).read_bytes()
        )
        assert design_check.check_reading(other, insight).checked is False

    def test_a_design_that_does_not_read_is_not_checked(self, insight: Path) -> None:
        """It does not stop the reading either: a page reads many designs."""
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        design = insight / "designs" / f"{design_id}_hypothesis.yaml"
        design.write_text("key: [unclosed\n", "utf-8")
        assert design_check.check_reading(design_id, insight).checked is False

    @pytest.mark.skipif(os.geteuid() == 0, reason="root reads a file of mode 000")
    def test_a_verdict_that_cannot_be_read_is_not_checked(self, insight: Path) -> None:
        """It does not stop the reading, as a record or a design that does not read."""
        design_id = _confirmation(insight)
        path = _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        path.chmod(0)
        try:
            reading = design_check.check_reading(design_id, insight)
        finally:
            path.chmod(0o644)
        assert reading.checked is False
        assert reading.has_verdict is True and reading.verdict_digest is None

    def test_a_design_changed_after_the_check_reads_as_not_checked(
        self, insight: Path
    ) -> None:
        """ADR-0070 7: a difference of the design before the change is not shown."""
        design_id = _confirmation(insight)
        metrics = VERDICT["metrics"] | {"gap_against_last_year": {"value": 0.3}}
        verdict = VERDICT | {"metrics": metrics}
        _save_result(insight, design_id, verdict)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        held = design_io.load_design(design_id, insight)["metrics"]
        design_io.update_design(
            design_id,
            {
                "metrics": [
                    *held,
                    {"target": "gap_against_last_year", "tier": "secondary"},
                ]
            },
            insight,
        )
        reading = design_check.check_reading(design_id, insight)
        assert (
            _json(reading)["checked"] is False and _json(reading)["differences"] == []
        )
        # The design changed, so the notebook runs again before it is checked
        # again (Epic 41 US-3 AC 3).
        _record_run(insight, design_id)
        again = design_check.record_check(
            design_id, _payload(insight, design_id), insight
        )
        assert _json(again)["checked"] is True and _json(again)["differences"] == []

    def test_another_chart_reads_as_not_checked(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        charts = [{"intent": "comparison"}, {"intent": "trend"}]
        design_io.update_design(design_id, {"chart": charts}, insight)
        assert design_check.check_reading(design_id, insight).checked is False

    def test_a_field_the_check_does_not_read_keeps_the_check(
        self, insight: Path
    ) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        design_io.update_design(
            design_id,
            {"title": "Another title", "referenced_knowledge": {"src": ["K1"]}},
            insight,
        )
        assert design_check.check_reading(design_id, insight).checked is True

    def test_a_write_that_fills_a_default_the_file_left_out_keeps_the_check(
        self, insight: Path
    ) -> None:
        """The design is named as it validates, not as the file spells it."""
        design_id = _confirmation(insight)
        path = insight / "designs" / f"{design_id}_hypothesis.yaml"
        data = design_io.read_yaml(path)
        del data["metrics"][0]["tier"]
        atomic_write_yaml(path, data)
        _save_result(insight, design_id)
        assert design_check.record_check(
            design_id, _payload(insight, design_id), insight
        ).checked
        design_io.update_design(
            design_id, {"referenced_knowledge": {"src": ["K1"]}}, insight
        )
        assert design_check.check_reading(design_id, insight).checked is True

    def test_a_notebook_changed_after_the_check_reads_as_not_checked(
        self, insight: Path
    ) -> None:
        """A change of the code may leave the verdict as it was (gate review)."""
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        notebook = insight / "notebooks" / f"{design_id}.py"
        notebook.write_text(NOTEBOOK + "\nx = 1\n", "utf-8")
        assert design_check.check_reading(design_id, insight).checked is False

    def test_a_check_made_without_a_notebook_stays_done_while_there_is_none(
        self, insight: Path
    ) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        (insight / "notebooks" / f"{design_id}.py").unlink()
        reading = design_check.record_check(
            design_id, _payload(insight, design_id), insight
        )
        assert reading.checked and reading.notebook_digest is None
        assert design_check.check_reading(design_id, insight).checked is True

    def test_a_move_of_the_status_keeps_the_check(self, insight: Path) -> None:
        """A review of the result sends the design to in_review and back."""
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        design_io.transition_status(design_id, "in_review", insight)
        assert design_check.check_reading(design_id, insight).checked is True

    def test_an_id_that_is_not_one_is_refused(self, insight: Path) -> None:
        with pytest.raises(ValueError, match="design_id"):
            design_check.check_reading("../LIB-H01", insight)

    def test_a_linked_verdict_is_not_read(self, insight: Path, tmp_path: Path) -> None:
        design_id = _confirmation(insight)
        elsewhere = tmp_path / "verdict.json"
        elsewhere.write_text(json.dumps(VERDICT), "utf-8")
        (insight / "notebooks" / f"{design_id}_verdict.json").symlink_to(elsewhere)
        assert design_check.check_reading(design_id, insight).has_verdict is False

    def test_a_linked_record_is_not_read(self, insight: Path, tmp_path: Path) -> None:
        """#319: the record is read under the rule of the verdict and the notebook."""
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        record = _record_path(insight, design_id)
        elsewhere = tmp_path / "check.yaml"
        record.rename(elsewhere)
        record.symlink_to(elsewhere)
        assert design_check.check_reading(design_id, insight).checked is False


class TestTheReadingSaysTheCheckInTheWordsOfTheScreens:
    """The chat shows the line and the words the analysis note shows (gate review)."""

    def test_the_line_is_the_one_of_the_status_of_the_note(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        grain = {"result": "differs", "note": "per visit", "cell": "data_prep"}
        reading = design_check.record_check(
            design_id, _payload(insight, design_id, grain=grain), insight
        )
        assert _json(reading)["line"] == check_summary(NoteCheck.of(reading))

    def test_without_a_verdict_there_is_no_line(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        assert _json(design_check.check_reading(design_id, insight))["line"] is None

    def test_each_item_and_difference_names_its_subject_in_the_word_of_the_note(
        self, insight: Path
    ) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        grain = {"result": "differs", "note": "per visit", "cell": "data_prep"}
        shown = _json(
            design_check.record_check(
                design_id, _payload(insight, design_id, grain=grain), insight
            )
        )
        for item in [*shown["items"], *shown["differences"]]:
            assert item["label"] == CHECK_SUBJECT_WORDS[CheckSubject(item["subject"])]

    def test_the_record_holds_no_label(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        record = design_io.read_yaml(_record_path(insight, design_id))
        assert all("label" not in item for item in record["items"])


def _cli(insight: Path, *argv: str, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "skills._shared.design_io", *argv]
        + ["--base-dir", str(insight)],
        input=stdin,
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )


class TestTheCommandsOfDesignIo:
    def test_check_writes_the_record_and_prints_the_reading(
        self, insight: Path
    ) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        run = _cli(
            insight,
            "check",
            "--id",
            design_id,
            stdin=json.dumps(_payload(insight, design_id)),
        )
        assert run.returncode == 0, run.stderr
        assert json.loads(run.stdout)["checked"] is True
        assert _record_path(insight, design_id).exists()

    def test_checked_reads_it_back_without_stdin(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        design_check.record_check(design_id, _payload(insight, design_id), insight)
        run = _cli(insight, "checked", "--id", design_id)
        assert run.returncode == 0, run.stderr
        assert json.loads(run.stdout) == _json(
            design_check.check_reading(design_id, insight)
        )

    def test_a_refused_check_writes_nothing(self, insight: Path) -> None:
        design_id = _confirmation(insight)
        _save_result(insight, design_id)
        payload = json.dumps(_payload(insight, design_id, without=("grain",)))
        run = _cli(insight, "check", "--id", design_id, stdin=payload)
        assert run.returncode != 0
        assert not _record_path(insight, design_id).exists()
