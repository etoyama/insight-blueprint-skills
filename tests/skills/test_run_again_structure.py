"""Structure tests: the run again of layer D comes right before the check (Epic 41, US-1 AC 6).

The check of the computation is done before any question on how a design ends,
on its own and from the endings of ``/analysis-auto``. Its first step runs
``design_io run-again``, so the record the check reads holds layer D, once:
the command decides whether to run, and a second call runs nothing while the
files stay. The steps read nothing of what it prints to choose a way: every
case goes on to the check, which reads the record (FLOW-0027).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from skills._shared import catalog_io, design_io, design_run
from tests.skills._auto import handover_item, handover_part
from tests.skills._markdown import said_together, unwrap
from tests.skills._reflection import reflection_section
from tests.skills._shown import run_shown_design_line
from tests.skills.test_skill_structure import _prose_files, _read_skill

RUN = "### Run the check of the computation"
SHOWN = re.compile(r"^[ \t]*design_io (run-again|checked) --id", re.M)


def _run() -> str:
    return reflection_section(RUN)


class TestTheCheckRunsItFirst:
    def test_the_first_command_of_the_check_is_the_run_again(self) -> None:
        assert [m[1] for m in SHOWN.finditer(_run())][:2] == ["run-again", "checked"]

    def test_it_goes_on_to_the_check_whatever_the_run_again_printed(self) -> None:
        run = unwrap(_run())
        assert said_together(run, "whatever", "`design_io run-again`", "prints")

    def test_no_step_reads_the_stderr_of_the_run_again(self) -> None:
        # A refusal is in what the command prints, so no step tells cases apart
        # by its stderr.
        assert "stderr" not in _run().split("2. ", 1)[0]

    def test_no_step_reads_why_nothing_ran(self) -> None:
        # The command decides whether to run; the record tells what it found.
        for path in _prose_files():
            assert "not_run_because" not in path.read_text(encoding="utf-8"), path

    def test_the_reference_of_the_reflection_lists_the_command(self) -> None:
        skill = _read_skill("analysis-reflection")
        assert re.search(r"^\| `run-again --id ID` \|", skill, re.M)


class TestAReturnWaitsForTheRunAgainAlone:
    def test_the_return_says_the_run_again_is_the_one_wait(self) -> None:
        # ADR-0104: step 1 runs in this conversation, before the check agent starts.
        item = unwrap(handover_item("return"))
        assert said_together(item, "except", "`design_io run-again`", "waits")


class TestADelegatedEnding:
    def test_the_run_again_of_the_check_is_no_run_the_analyst_asks_for(self) -> None:
        ending = unwrap(handover_part("#### How an analysis ends"))
        assert said_together(ending, "`design_io run-again`", "check", "analyst")


class TestTheShownCommand:
    @pytest.fixture
    def insight(self, tmp_path: Path) -> Path:
        base = tmp_path / ".insight"
        (base / "designs").mkdir(parents=True)
        (base / "notebooks").mkdir()
        return base

    def test_the_shown_command_runs_for_a_design_with_no_run(
        self, insight: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        catalog_io.create_source(
            id="loans",
            name="loans",
            type="csv",
            description="a synthetic source",
            connection={"file_path": "data/loans.csv"},
            base_dir=insight,
        )
        design_id = design_io.create_design(
            theme_id="LIB",
            title="Holding books longer",
            hypothesis_statement="A longer hold shortens the wait",
            hypothesis_background="Seven days leave many unclaimed",
            methodology={"method": "difference of means"},
            metrics=[{"target": "gap", "tier": "primary", "comparison": "x"}],
            source_ids=["loans"],
            base_dir=insight,
        )["id"]
        (insight / "notebooks" / f"{design_id}.py").write_text("print(1)\n")
        shown = _run().replace("{design_id}", design_id)
        capsys.readouterr()
        assert run_shown_design_line(shown, "run-again", insight) == 0
        assert design_run.load_runs(design_id, insight) is None
