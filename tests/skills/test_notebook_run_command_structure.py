"""Structure tests for how the procedures run a notebook (Epic 41, Story 41.7, US-1 AC 1, US-2).

/analysis-notebook (Steps 4 and 5), /data-lineage and the brief of an execution agent run the
notebook through one command, `design_io run --id <design id>`. The command tells the kind
of every difference from the notebook of the base run; the agent fixes only F1 to F3 and
never waits for the analyst because of an invariant.
"""

from __future__ import annotations

import re

import pytest

from insight_blueprint.models.run import (
    DiffKind,
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
    RunLog,
)
from skills._shared import design_run, invariants_code
from tests.skills._markdown import section, table_row, unwrap
from tests.skills._notebook_run import RUN, commands
from tests.skills.test_skill_structure import SKILLS_DIR, _read_skill

CONTRACT = SKILLS_DIR / "analysis-notebook" / "references" / "notebook-contract.md"
BRIEF = SKILLS_DIR / "analysis-auto" / "references" / "execution-brief.md"
BRIEF_HEADING = "#### The brief of an execution agent"
RUN_OF_A_DESIGN = RUN.replace("{id}", "{design_id}")

STOP_FIXING = [reason.value for reason in design_run.FixStop]
_A_BROKEN_RUN = RunLog(design_id="D1").appended(
    notebook_digest="n",
    verdict_digest="v",
    design_digest="d",
    closed=True,
    results=[
        InvariantResult(
            layer=InvariantLayer.B,
            kind="join_cardinality",
            outcome=InvariantOutcome.broken,
            observed={"unvalidated": 1},
        )
    ],
    primary=[],
    scan=[],
    after_answer=False,
    diff=lambda base: [],
)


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
        assert RUN_OF_A_DESIGN in _step(4)
        assert RUN in unwrap(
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

    def test_it_names_every_key_of_the_output_the_next_step_reads(self) -> None:
        # The keys come from the command, so a key Step 5 starts to read
        # without Step 4 naming it fails here.
        printed = set(design_run.run_json(_A_BROKEN_RUN, 0))
        printed |= set(design_run.run_json(_A_BROKEN_RUN, 0)["broken"][0])
        read = {key for key in printed if f"`{key}`" in _step(5)}
        assert {
            "stop_fixing",
            "wrote_verdict",
            "fixable_by",
            "notebook_is_base",
        } <= read
        assert {key for key in read if f"`{key}`" not in _step(4)} == set()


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

    def test_a_break_no_kind_fixes_is_left_for_the_check_to_show(self) -> None:
        assert re.search(
            r"`fixable_by` is null[^.]*leave [^.]* as (it is|they are)[^.]*"
            r"the check shows (it|them) as (a difference|differences)",
            _step(5),
        )

    def test_the_command_names_the_kind_that_fixes_a_break(self) -> None:
        assert re.search(
            r"`fixable_by` (that )?is not null[^.]*in one change[^.]*every such break"
            r"[^.]*only the change of its kind",
            _step(5),
        )

    def test_a_break_left_after_the_one_change_is_read_from_the_output(self) -> None:
        # The difference is told from the base: a second notebook holds the
        # kinds of the first, so the command ends the fixing there.
        assert re.search(
            r"read the new output from case 1[^.]*second notebook that leaves a break"
            r"[^.]*`same_kind_twice`",
            _step(5),
        )

    def test_a_break_no_further_change_of_its_kind_fixes_is_left(self) -> None:
        # The same notebook run again prints the same output: without this
        # rule the case of a fixable break would fit without end.
        assert re.search(
            r"already holds every change of (that|its) kind[^.]*leave the break",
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

    def test_a_stop_restores_the_base_notebook_and_fixes_nothing_further(self) -> None:
        base = f"`.insight/designs/{{design_id}}{design_run.BASE_SUFFIX}`"
        assert re.search(
            rf"`stop_fixing` is not empty[^.]*`notebook_is_base` is false"
            rf"[^.]*copy {re.escape(base)} over "
            r"`\.insight/notebooks/\{design_id\}\.py`[^.]*run the command once more"
            r"[^.]*fix nothing further",
            _step(5),
        )

    def test_a_base_put_back_is_fixed_no_more(self) -> None:
        # A design changed since the base run is a difference with the base
        # notebook in place: the agent reads the notebook, not the difference.
        assert re.search(
            r"`stop_fixing` is not empty[^.]*`notebook_is_base` is true[^.]*fix nothing",
            _step(5),
        )

    def test_the_agent_never_waits_for_the_analyst_because_of_an_invariant(
        self,
    ) -> None:
        assert re.search(
            r"[Nn]ever wait for the analyst because of an invariant", _step(5)
        )

    def test_an_exception_is_fixed_without_hiding_it(self) -> None:
        step = _step(5)
        assert "`exit_code` is not 0" in step
        assert re.search(r"[Nn]ever wrap code in `try`", step)
        assert "`tracked_pipe`" in step

    def test_a_run_that_wrote_no_verdict_is_fixed_like_one_that_stopped(self) -> None:
        # Without a verdict nothing of layer A can break: read by `broken`
        # alone, such a run would go on to a step that reads the verdict.
        assert "`exit_code` is not 0 or `wrote_verdict` is false" in _step(5)

    def test_an_error_is_fixed_only_while_no_run_is_the_base(self) -> None:
        # After a base run the command reads the fix of an error as `outside`.
        assert re.search(r"`base_run` is null[^.:]*`exit_code` is not 0", _step(5))

    def test_no_case_goes_on_to_step_six_without_the_verdict_of_this_run(self) -> None:
        # With a base run a stop is left alone, in any case that goes on:
        # the verdict file would be the one an earlier run wrote.
        step = _step(5)
        rule = re.search(
            r"[Ww]hichever case[^.]*`wrote_verdict` is false[^.]*skip Step 6", step
        )
        last_case = re.search(r"\b6\. ", step)
        assert rule and last_case and rule.start() > last_case.start()

    def test_a_base_that_cannot_be_put_back_ends_the_fixing(self) -> None:
        assert re.search(
            r"`notebook_is_base` is still false[^.]*stop without Step 6[^.]*say",
            _step(5),
        )

    def test_the_cases_come_in_the_order_stop_exception_clean_fixable_unfixable(
        self,
    ) -> None:
        # A run that stopped on an exception may hold no break: read before
        # "`broken` is empty", it would go on with no verdict.
        step = _step(5)
        marks = [
            step.index("`notebook_is_base` is false"),
            step.index("`notebook_is_base` is true"),
            step.index("`exit_code` is not 0"),
            step.index("`broken` is empty"),
            step.index("`fixable_by` that is not null"),
            step.index("`fixable_by` is null"),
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

    def test_f1_names_every_word_the_command_reads_as_one_side(self) -> None:
        row = unwrap(" ".join(table_row(self._part(), "F1")))
        for word in sorted(invariants_code.ONE_SIDE):
            assert f'"{word}"' in row

    def test_f2_is_a_seed_the_draw_uses(self) -> None:
        # A seed below the draw, or on a call the check does not count as a
        # draw, takes the break away without making the numbers repeat.
        row = unwrap(" ".join(table_row(self._part(), "F2")))
        assert re.search(r"above every statement that draws", row)
        assert re.search(r"only the calls the invariant `seeded_random` counts", row)

    def test_f3_turns_a_percent_into_a_fraction_and_never_the_other_way(self) -> None:
        row = unwrap(" ".join(table_row(self._part(), "F3")))
        assert re.search(r"over 1 and under 100", row)

    def test_f3_is_only_a_field_nothing_else_can_read(self) -> None:
        row = unwrap(" ".join(table_row(self._part(), "F3")))
        assert re.search(r"key is written nowhere else in the notebook", row)
        assert re.search(
            r"`results` and `verdict` are read only in the `verdict` and `lineage` cells",
            row,
        )
        # The fixes this leaves to the analyst are named, so a writer expects them.
        assert re.search(r"prints `results`[^.]*figure[^.]*has no F3", row)

    def test_f3_is_a_field_of_a_dict_written_out_where_the_name_is_assigned(
        self,
    ) -> None:
        row = unwrap(" ".join(table_row(self._part(), "F3")))
        assert re.search(
            r"dict written out where `results` or `verdict` is assigned", row
        )
        # A writer who fills `results` item by item learns the fix goes to the analyst.
        assert re.search(r"item[^.]*written (after|later)[^.]*`outside`", row)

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
        assert RUN in running
        assert "fixes nothing" in running
