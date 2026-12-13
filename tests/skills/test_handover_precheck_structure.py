"""Structure tests for the precheck of the designs in Step 3H (Epic 40, Story 40.5).

Before the check before handing over, the dialogue agent runs `design_io probe` and
`design_io self-check` for every design it hands over, and fixes a mismatch through
the self-check (US-1 AC 1, US-2 AC 4 and 5, ADR-0093, ADR-0094, ADR-0095). The
commands the procedure shows are run against the synthetic theme, with its sources
registered as CSV files.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from scripts.handoff_trial import build, load_scenario
from skills._shared import catalog_io, design_precheck
from tests.skills._auto import auto_gates, handover_item, handover_part
from tests.skills._markdown import said_together, section, table_row, unwrap
from tests.skills._shown import run_shown_design_commands, run_shown_design_line
from tests.skills.test_skill_structure import _read_skill

PRECHECK = "#### The precheck of a design"
SHOWN_DESIGN = "LIB-H04"
LENSES = (
    "denominator",
    "grain",
    "primary_metric",
    "data_fit",
    "census_inference",
)


def _precheck() -> str:
    return unwrap(handover_part(PRECHECK))


@pytest.fixture
def probed(tmp_path: Path) -> Path:
    """The synthetic theme of three designs, each source a CSV file in the repository."""
    insight = tmp_path / ".insight"
    build(load_scenario("lib-handover"), insight)
    data = tmp_path / "data"
    data.mkdir()
    for source_id in ("lib_holds", "lib_calendar", "lib_notices"):
        csv = data / f"{source_id}.csv"
        csv.write_text(
            "book_id,ready_on,branch\n1,2025-10-01,central\n2,2026-03-31,east\n",
            encoding="utf-8",
        )
        catalog_io.create_source(
            id=source_id,
            name=source_id,
            type="csv",
            description="a synthetic source",
            connection={"type": "csv", "file_path": f"data/{source_id}.csv"},
            base_dir=insight,
        )
    return insight


class TestThePrecheckRunsBeforeTheCheck:
    """US-1 AC 1: every design is probed and self-checked before the check is asked."""

    def test_the_check_is_not_asked_while_a_precheck_is_not_done(self) -> None:
        check = handover_item("check before handing over")
        assert re.search(r"`precheck_not_done`[^.]*not empty[^.]*do not ask", check)
        assert re.search(r"precheck[^.]*then run both commands again", check)

    def test_needs_probe_says_where_the_precheck_starts_again(self) -> None:
        check = handover_item("check before handing over")
        assert said_together(
            check, "`needs_probe`", "`design_io probe`", "`design_io self-check`"
        )

    def test_a_resumed_run_probes_again_before_it_self_checks(self) -> None:
        # The self-check reads what the probe printed; no other command prints it.
        check = handover_item("check before handing over")
        assert said_together(
            check,
            "`needs_probe` is false",
            "not in this conversation",
            "`design_io probe`",
        )

    def test_a_delegated_check_asks_the_analyst_about_a_narrowed_design(self) -> None:
        """US-4 AC 3: by ``ask_analyst``, which names it unless fixing is delegated."""
        check = handover_item("check before handing over")
        assert said_together(
            check, "`ask_analyst`", "`scope_changed`", "`scope_fix` is not in"
        )
        assert said_together(check, "ask the analyst", "`ask_analyst` alone")

    def test_the_precheck_comes_before_the_delegated_review(self) -> None:
        # A delegated check reviews and hands over: the precheck must be done first.
        check = handover_item("check before handing over")
        assert check.index("`precheck_not_done`") < check.index("`handover_check`")

    def test_the_designs_item_leaves_no_premortem_and_no_other_data_before_the_check(
        self,
    ) -> None:
        designs = handover_item("designs")
        assert re.search(r"[Nn]o premortem[^.]*before the check", designs)
        assert "*The precheck of a design*" in designs

    def test_the_precheck_runs_both_commands_for_each_design(self) -> None:
        precheck = _precheck()
        assert "`design_io probe --id {design_id}`" in precheck
        assert "`design_io self-check --id {design_id}`" in precheck
        assert re.search(r"one design after another", precheck)

    def test_the_gate_policy_names_the_precheck_as_auto(self) -> None:
        _, _, auto = table_row(auto_gates(), "check before handing over")
        assert "`design_io probe`" in auto
        assert "`design_io self-check`" in auto


class TestThePrecheckSeesTheDataOnlyThroughTheProbe:
    """ADR-0093 2, ADR-0094 1: no answer is computed and `connection` stays out."""

    def test_the_answer_of_the_design_is_never_computed(self) -> None:
        precheck = _precheck()
        assert said_together(precheck, "never compute", "`comparison`")
        assert said_together(precheck, "never compute", "question it explores")

    def test_no_minimum_maximum_or_quartiles_is_written_whatever_the_table(
        self,
    ) -> None:
        precheck = _precheck()
        # Whether a table holds one row per group is in no output of the code
        # (FLOW-0027), so the rule carries no such condition (the gate of Epic 40).
        assert said_together(
            precheck,
            "write no",
            "minimum",
            "maximum",
            "quartiles",
            "whatever the table",
        )
        assert "in a table of one row per\n  group, the minimum" not in precheck

    def test_no_source_is_read_another_way(self) -> None:
        precheck = _precheck()
        assert said_together(precheck, "no query of your own", "no file of a source")
        designs = handover_item("designs")
        assert "no data but what *The precheck of a design* below reads" in designs
        assert said_together(designs, "run no query of your own", "nothing yourself")
        # The flag itself stays out of the skill (test_connection_guard_structure.py).
        assert said_together(precheck, "never ask for `connection`")


class TestAFixGoesThroughTheSelfCheck:
    """US-2 AC 2 and 3 hold only when a fix is written by the command (Story 40.2)."""

    def test_a_fix_goes_in_the_changes_and_never_through_update(self) -> None:
        precheck = _precheck()
        assert said_together(precheck, "fix", "`changes`", "`design_io self-check`")
        assert said_together(precheck, "never write such a fix with `design_io update`")

    def test_the_five_lenses_are_named(self) -> None:
        precheck = _precheck()
        for lens in LENSES:
            assert f"`{lens}`" in precheck, lens

    def test_a_scope_narrowed_to_the_data_stays_with_the_analyst(self) -> None:
        precheck = _precheck()
        assert said_together(precheck, "narrow", "data holds")
        assert said_together(
            precheck,
            "the analyst reads a design of `scope_changed` before it runs",
            "unless `scope_fix` is in `delegation.gates`",
        )

    def test_a_new_source_means_a_new_probe(self) -> None:
        assert said_together(_precheck(), "`needs_probe`", "`design_io probe`")


class TestACensusKeepsItsMethod:
    """US-2 AC 4: a test on every row keeps its method and writes its population."""

    def test_the_method_is_kept_and_data_scope_is_left_as_it_is(self) -> None:
        precheck = _precheck()
        assert said_together(precheck, "keep", "method", "`census_inference`")
        assert said_together(precheck, "`methodology`", "sample of")
        assert said_together(precheck, "`data_scope`", "as it is")


class TestTheSelfCheckIsNoReview:
    """US-2 AC 5: the review of an agent that did not write the designs still runs."""

    def test_the_self_check_never_stands_in_for_the_review(self) -> None:
        assert said_together(_precheck(), "never stands in", "review")


class TestASourceNotProbed:
    """ADR-0094 6: the probe leaves a source with its reason; the analyst fixes the setting."""

    def test_the_agent_goes_on_without_it_and_changes_no_setting(self) -> None:
        precheck = _precheck()
        assert said_together(precheck, "`not_probed`", "go on")
        assert said_together(precheck, "never", "`.insight/config.yaml`", "catalog")

    def test_it_marks_the_lenses_it_cannot_check(self) -> None:
        assert said_together(_precheck(), "`not_checkable`", "`data_fit`")

    @pytest.mark.parametrize(
        "reason",
        ["over_limit", "project_not_listed", "no_estimate", "outside_project"],
    )
    def test_each_reason_says_what_the_analyst_can_do(self, reason: str) -> None:
        assert f"`{reason}`" in handover_part(PRECHECK)

    def test_the_question_names_the_sources_not_probed_and_the_narrowed_scopes(
        self,
    ) -> None:
        check = handover_item("check before handing over")
        assert "`scope_changed`" in check
        assert "`not_probed`" in check
        assert "データに合わせて範囲を直した分析設計" in check
        assert "データを読み取れなかったデータソース" in check
        # The words come from `handover`, as the page shows them (Story 40.4).
        assert "{label}: {before} → {after}" in check
        assert "{why}" in check
        assert said_together(check, "never word them again")


class TestACommentIsFollowedByAnotherSelfCheck:
    """A comment changes the design, so its precheck reads as stale (US-3 AC 2)."""

    def test_the_designs_a_comment_changed_are_self_checked_again(self) -> None:
        check = handover_item("check before handing over")
        assert said_together(check, "comment", "`data_scope`", "`precheck_not_done`")

    def test_a_comment_is_written_with_update_and_a_mismatch_with_the_self_check(
        self,
    ) -> None:
        check = handover_item("check before handing over")
        assert said_together(check, "change a comment asks for", "`design_io update`")
        assert said_together(
            check, "mismatch", "self-check", "never into this `update`"
        )


class TestTheShownCommandsRun:
    """The commands of the procedure run in the order it gives them."""

    def test_probe_then_self_check_record_a_precheck_that_is_done(
        self,
        probed: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        part = handover_part(PRECHECK)
        assert f"design_io probe --id {SHOWN_DESIGN}" in part
        assert run_shown_design_line(part, "probe", probed) == 0
        capsys.readouterr()
        (result,) = run_shown_design_commands(part, probed, monkeypatch, capsys)
        assert result["design_id"] == SHOWN_DESIGN
        reading = design_precheck.precheck_reading(SHOWN_DESIGN, probed)
        assert reading.state == "done"
        assert reading.scope_changed is True
        on_file = json.dumps(reading.precheck.model_dump(mode="json"))
        assert "data/lib_holds.csv" not in on_file


class TestTheConnectionReachesNoContext:
    """Story 40.1: the probe reads `connection` too, but no model's context holds it."""

    def test_the_design_skill_says_where_connection_is_read(self) -> None:
        step = unwrap(section(_read_skill("analysis-design"), "### Step 2.6: "))
        assert said_together(step, "`connection`", "`design_io probe`", "never prints")

    def test_the_round_of_several_nodes_in_the_design_skill_names_the_precheck(
        self,
    ) -> None:
        step = unwrap(section(_read_skill("analysis-design"), "### Step 2.6: "))
        assert said_together(step, "Step 3H", "precheck")
