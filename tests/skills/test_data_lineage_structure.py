"""Structure tests for /data-lineage (Epic 31 US-1, ADR-0047).

/data-lineage runs the notebook /analysis-notebook made, in the plugin env, with the
same command. It installs nothing outside the plugin and stops on any other target.
"""

from __future__ import annotations

import re

import pytest

from tests.skills._markdown import section, unwrap
from tests.skills._notebook_run import RUN, commands
from tests.skills.test_skill_structure import _read_skill

# A command that installs a package, not a mention such as "nothing to `pip install`".
INSTALL_COMMAND = re.compile(r"\b(uv add|pip install)\s+[\w\"'\[-]")


def _skill() -> str:
    return _read_skill("data-lineage")


class TestDataLineagePrerequisites:
    """/data-lineage installs nothing outside the plugin (ADR-0047)."""

    def test_data_lineage_tells_to_install_nothing(self) -> None:
        """SKILL.md has no install command (US-1 AC 1)."""
        assert not INSTALL_COMMAND.search(_skill())

    def test_data_lineage_argument_hint_has_no_setup(self) -> None:
        """The argument hint offers no setup subcommand (US-1 AC 1)."""
        hint = re.search(r"^argument-hint:(.*)$", _skill(), re.MULTILINE)
        assert hint is not None
        assert "setup" not in hint.group(1)

    def test_data_lineage_runs_notebook_with_analysis_notebook_command(self) -> None:
        """Modes B and C run the notebook with /analysis-notebook's command (US-1 AC 2)."""
        assert commands(section(_skill(), "## Running the notebook")) == [RUN]

    def test_data_lineage_leaves_the_packages_to_the_command(self) -> None:
        """The command passes --with for the allowlisted packages; the skill passes none."""
        running = unwrap(section(_skill(), "## Running the notebook"))
        assert "`design_io run` passes `--with` itself" in running
        assert "package_allowlist.yaml" in running
        assert "Package allowlist — format & supplying packages" in running

    def test_data_lineage_fixes_nothing_in_the_notebook(self) -> None:
        """A run to redraw the diagram is no fix: a failure goes to /analysis-notebook."""
        running = unwrap(section(_skill(), "## Running the notebook"))
        assert "fixes nothing" in running
        assert "/analysis-notebook {id}" in running

    def test_data_lineage_reads_the_failure_from_the_exit_code_of_the_output(
        self,
    ) -> None:
        """The skill names the key that tells a failed run, not a judgment of its own."""
        running = unwrap(section(_skill(), "## Running the notebook"))
        assert re.search(r"reads only `exit_code` of the output", running)
        assert re.search(r"`exit_code` is not 0[^.]*/analysis-notebook \{id\}", running)

    def test_data_lineage_targets_contract_notebook_and_stops_otherwise(self) -> None:
        """Only the contract notebook is a target; others stop with a pointer (US-1 AC 3)."""
        target = section(_skill(), "## Target")
        assert "design_io get --id {id}" in target
        assert ".insight/notebooks/{id}.py` exists" in target
        assert "uses `tracked_pipe`" in target
        assert "/analysis-notebook {id}" in target
        assert "**stop**" in target

    def test_an_id_with_no_design_stops_before_it_reaches_a_path(self) -> None:
        """{id} goes into a path and a shell command, so the design lookup is a gate."""
        target = section(_skill(), "## Target")
        checks = re.findall(r"^\d+\. (.*)$", target, re.MULTILINE)
        assert "design_io get --id {id}" in checks[0]
        assert "`{}`" in checks[0]
        rule = unwrap(target)
        assert "first that fails" in rule
        assert "no design" in rule

    @pytest.mark.parametrize("mode", ["### Mode B", "### Mode C"])
    def test_each_mode_checks_the_target_before_it_runs_the_notebook(
        self, mode: str
    ) -> None:
        """Both modes check the target, then run the notebook (US-1 AC 2, AC 3)."""
        body = section(_skill(), mode)
        target = body.index('"Target"')
        run = body.index('"Running the notebook"')
        assert target < run


def test_the_refactor_mode_reads_the_chain_of_each_table_on_its_own() -> None:
    """A second table's steps are not read as steps of the main table (Epic 41, Story 41.3)."""
    mode = unwrap(section(_skill(), "### Mode C"))
    assert "`table=`" in mode
    assert "their own chain" in mode
