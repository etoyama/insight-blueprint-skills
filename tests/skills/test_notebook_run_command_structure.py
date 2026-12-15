"""Structure tests for how the procedures run a notebook (Epic 41, Story 41.7, US-1 AC 1, US-2).

/analysis-notebook (Steps 4 and 5), /data-lineage and the brief of an execution agent run the
notebook through one command, `design_io run --id <design id>`. The command tells the kind
of every difference from the notebook of the base run; the agent fixes only F1 to F3 and
never waits for the analyst because of an invariant.
"""

from __future__ import annotations

import re

import pytest

from insight_blueprint.models.run import DiffKind
from skills._shared import design_run
from tests.skills._markdown import section, table_row, unwrap
from tests.skills._notebook_run import RUN, commands
from tests.skills.test_skill_structure import SKILLS_DIR, _read_skill

CONTRACT = SKILLS_DIR / "analysis-notebook" / "references" / "notebook-contract.md"
BRIEF = SKILLS_DIR / "analysis-auto" / "references" / "execution-brief.md"
BRIEF_HEADING = "#### The brief of an execution agent"
RUN_OF_A_DESIGN = RUN.replace("{id}", "{design_id}")

# The values of `stop_fixing`. They equal `design_run.FixStop`; the test wires that import
# when the code branch of Story 41.7 merges.
STOP_FIXING = ["outside", "primary_moved", "newly_broken", "same_kind_twice"]


def _contract() -> str:
    return CONTRACT.read_text(encoding="utf-8")


def _brief() -> str:
    return unwrap(section(BRIEF.read_text(encoding="utf-8"), BRIEF_HEADING))


def _step(number: int) -> str:
    return unwrap(section(_read_skill("analysis-notebook"), f"### Step {number}: "))


def _procedures() -> dict[str, str]:
    return {
        "analysis-notebook": _read_skill("analysis-notebook"),
        "notebook-contract": _contract(),
        "data-lineage": _read_skill("data-lineage"),
    }


def _runs_a_notebook(command: str) -> bool:
    """The run command, or a `uv run` that is not the one-line import check."""
    return "design_io run" in command or (
        command.startswith("uv run") and "python -c" not in command
    )


class TestEveryProcedureRunsTheNotebookWithTheCommand:
    """US-1 AC 1: no procedure runs the notebook another way."""

    @pytest.mark.parametrize(
        "name", ["analysis-notebook", "notebook-contract", "data-lineage"]
    )
    def test_every_command_that_runs_a_notebook_is_the_run_command(
        self, name: str
    ) -> None:
        runs = [c for c in commands(_procedures()[name]) if _runs_a_notebook(c)]
        assert runs
        assert {c.replace("{design_id}", "{id}") for c in runs} == {RUN}

    def test_no_bash_block_under_skills_runs_python_on_a_notebook(self) -> None:
        by_hand = re.compile(r"\bpython3?\s+\S*\.insight/notebooks/\S+\.py")
        found = [
            f"{path.relative_to(SKILLS_DIR)}: {command}"
            for path in sorted(SKILLS_DIR.rglob("*.md"))
            for command in commands(path.read_text(encoding="utf-8"))
            if by_hand.search(command)
        ]
        assert found == []

    def test_the_three_procedures_name_the_same_command(self) -> None:
        assert f"`{RUN_OF_A_DESIGN}`" in _step(4)
        assert f"`{RUN}`" in unwrap(
            section(_read_skill("data-lineage"), "## Running the notebook")
        )
        assert f"`{RUN_OF_A_DESIGN}`" in _brief()


class TestStepThreeClosesTheSession:
    def test_the_lineage_cell_ends_with_the_closing_call(self) -> None:
        assert re.search(
            r"`# %% lineage`: `export_lineage_as_mermaid\(session, project_path=\".\"\)`"
            r"[^`]*`session\.close\(raw_df=raw_df, df_clean=df_clean, results=results\)`"
            r"[^.]*last line of that cell",
            _step(3),
        )


class TestStepFourRunsTheCommand:
    """US-1 AC 1: the run, what it writes, and the keys the next step reads."""

    def test_it_says_where_the_command_runs_and_what_it_prints(self) -> None:
        step = _step(4)
        for word in ("project directory", "plugin env", "stderr", "stdout"):
            assert word in step
        assert "one JSON object" in step

    def test_it_says_which_record_the_command_appends_to_and_that_no_one_writes_it(
        self,
    ) -> None:
        assert re.search(
            r"appends one run to the record `\.insight/designs/\{design_id\}_runs\.yaml`"
            r"[^.]*no one writes[^.]*by hand",
            _step(4),
        )

    @pytest.mark.parametrize(
        "key", ["exit_code", "broken", "base_run", "diff_from_base", "stop_fixing"]
    )
    def test_it_names_the_keys_the_next_step_reads(self, key: str) -> None:
        assert f"`{key}`" in _step(4)


class TestStepFiveIsTheFixLoop:
    """US-2 AC 2 to 5: the command tells the kind; the agent fixes F1 to F3 only."""

    def test_the_command_not_the_agent_tells_the_kind_of_a_difference(self) -> None:
        assert "The command, not you, tells the kind of a difference" in _step(5)

    @pytest.mark.parametrize("kind", [kind.value for kind in DiffKind])
    def test_it_names_every_kind_of_a_difference(self, kind: str) -> None:
        assert f"`{kind}`" in _step(5)

    def test_it_points_to_the_contract_for_the_conditions_of_the_three_kinds(
        self,
    ) -> None:
        step = _step(5)
        assert "notebook-contract.md" in step
        assert "What an agent may fix on its own" in step

    def test_a_break_the_three_kinds_cannot_fix_is_left_for_the_check_to_show(
        self,
    ) -> None:
        assert re.search(
            r"F1 to F3 cannot fix[^.]*leave it as it is[^.]*"
            r"the check shows it as a difference",
            _step(5),
        )

    def test_a_declaration_that_does_not_fit_the_data_is_never_changed(self) -> None:
        step = _step(5)
        assert re.search(
            r"[Nn]ever change a `data_scope` declaration that does not fit the data"
            r"[^.]*ADR-0064",
            step,
        )
        assert "nor `judgment`" in step

    @pytest.mark.parametrize("value", STOP_FIXING)
    def test_it_names_every_value_of_stop_fixing(self, value: str) -> None:
        assert f"`{value}`" in _step(5)

    def test_the_values_of_stop_fixing_are_those_of_the_command(self) -> None:
        fix_stop = getattr(design_run, "FixStop", None)
        if fix_stop is None:
            pytest.skip("design_run.FixStop is not merged yet")
        assert [value.value for value in fix_stop] == STOP_FIXING

    def test_a_stop_restores_the_base_notebook_and_fixes_nothing_further(self) -> None:
        base = f"`.insight/designs/{{design_id}}{design_run.BASE_SUFFIX}`"
        assert re.search(
            rf"`stop_fixing` is not empty[^.]*copy {re.escape(base)} over "
            r"`\.insight/notebooks/\{design_id\}\.py`[^.]*run the command once more"
            r"[^.]*fix nothing further",
            _step(5),
        )

    def test_the_agent_never_waits_for_the_analyst_because_of_an_invariant(
        self,
    ) -> None:
        assert re.search(
            r"[Nn]ever wait for the analyst because of an invariant", _step(5)
        )

    def test_an_exception_is_fixed_only_while_there_is_no_base_run(self) -> None:
        step = _step(5)
        assert "`exit_code` is not 0" in step
        assert "`base_run` is null" in step
        assert re.search(r"never wrap code in `try`", step)
        assert "`tracked_pipe`" in step

    def test_the_cases_come_in_the_order_stop_clean_fixable_unfixable_exception(
        self,
    ) -> None:
        step = _step(5)
        marks = [
            step.index("`stop_fixing` is not empty"),
            step.index("`broken` is empty"),
            step.index("`broken` holds a break that F1 to F3 can fix"),
            step.index("`broken` holds a break that F1 to F3 cannot fix"),
            step.index("`exit_code` is not 0"),
        ]
        assert marks == sorted(marks)


class TestTheContractTellsWhatAnAgentMayFix:
    """The conditions of F1 to F3, as rules a writer can follow."""

    HEADING = "## What an agent may fix on its own"

    def _part(self) -> str:
        return section(_contract(), self.HEADING)

    def test_the_section_comes_before_execution(self) -> None:
        contract = _contract()
        assert contract.index(self.HEADING) < contract.index("## Execution")

    @pytest.mark.parametrize("kind", [DiffKind.F1, DiffKind.F2, DiffKind.F3])
    def test_the_table_has_a_row_for_each_kind(self, kind: DiffKind) -> None:
        assert table_row(self._part(), kind.value)

    def test_f1_names_the_join_forms_the_key_and_how_and_the_run_condition(
        self,
    ) -> None:
        row = unwrap(" ".join(table_row(self._part(), "F1")))
        for word in (
            "validate",
            "expect",
            "session.merge",
            "key",
            "`how`",
            "duplicated_right_keys",
            "row count",
        ):
            assert word in row

    def test_f2_adds_a_seed_and_never_changes_one(self) -> None:
        row = unwrap(" ".join(table_row(self._part(), "F2")))
        assert "seed" in row
        assert "never changes" in row

    def test_f3_names_the_four_fields(self) -> None:
        row = unwrap(" ".join(table_row(self._part(), "F3")))
        for field in ("lower", "upper", "p_value", "level"):
            assert f"`{field}`" in row

    def test_what_is_always_outside_is_listed(self) -> None:
        part = unwrap(self._part())
        for outside in (
            "extraction",
            "filter",
            "missing values",
            "duplicates",
            "join keys",
            "`judgment`",
            "`value`",
            "declaration",
            "`expands=True`",
            "between cells",
        ):
            assert outside in part


class TestTheBriefOfAnExecutionAgent:
    """US-2 AC 3 and 5: the agent runs through the command and fixes only F1 to F3."""

    def test_it_runs_the_notebook_only_through_the_run_command(self) -> None:
        assert f"runs the notebook only through `{RUN_OF_A_DESIGN}`" in _brief()

    def test_it_follows_step_five_of_the_skill(self) -> None:
        assert "follows Step 5 of the skill" in _brief()

    def test_it_fixes_only_the_kinds_f1_to_f3(self) -> None:
        assert "fixes only the kinds F1 to F3" in _brief()

    def test_it_never_edits_the_data_scope_of_the_design(self) -> None:
        assert "never edits the `data_scope` of the design" in _brief()

    def test_it_does_not_stop_to_ask_because_an_invariant_broke(self) -> None:
        assert re.search(
            r"does not stop to ask because an invariant broke[^.]*"
            r"the break returns with the result",
            _brief(),
        )

    def test_the_lines_about_asking_the_analyst_are_kept(self) -> None:
        brief = _brief()
        assert "design_io ask-analyst" in brief
        assert "It never asks the analyst anything itself" in brief


class TestDataLineageFixesNothing:
    def test_it_runs_the_command_and_edits_no_notebook(self) -> None:
        running = unwrap(
            section(_read_skill("data-lineage"), "## Running the notebook")
        )
        assert f"`{RUN}`" in running
        assert "fixes nothing" in running
