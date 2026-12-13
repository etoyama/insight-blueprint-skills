"""The shapes of a `connection` that /catalog-register shows are ones `design_io probe` reads.

Epic 40, Story 40.1 (ADR-0096 4). The skill says which sources the probe reads;
the probe decides it in code. These tests hold the two together: a sample the
skill shows for a local source must not come back as a kind the probe does not
read.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from insight_blueprint.models.precheck import NotProbedReason
from skills._shared.source_probe import probe_source
from tests.skills._markdown import section, unwrap
from tests.skills.test_skill_structure import _read_skill

_CONNECTION = re.compile(r'"connection": (\{[^\n]*?\})[,\n]')


def _sample(workflow: str, kind: str) -> dict:
    """The one sample `connection` of *workflow* that names *kind*."""
    text = section(_read_skill("catalog-register"), workflow)
    found = [json.loads(c) for c in _CONNECTION.findall(text) if kind in c]
    assert len(found) == 1, found
    return found[0]


class TestTheProbeReadsTheShapesTheSkillShows:
    def test_the_sql_workflow_shows_a_duckdb_file_by_path_and_table(self) -> None:
        connection = _sample("## SQL Source Workflow", "duckdb")
        assert {"provider", "database_path", "table"} <= set(connection)

    def test_the_sql_workflow_names_the_variable_for_a_file_outside_the_project(
        self,
    ) -> None:
        workflow = unwrap(
            section(_read_skill("catalog-register"), "## SQL Source Workflow")
        )
        assert "`database_path_env`" in workflow
        assert "ADR-0094" in workflow

    def test_the_duckdb_sample_is_a_kind_the_probe_reads(self, tmp_path: Path) -> None:
        source = {
            "type": "sql",
            "connection": _sample("## SQL Source Workflow", "duckdb"),
        }
        probe = probe_source("sample", source, tmp_path)
        # The file of the sample is not there; the kind is one the probe reads.
        assert probe.not_probed is not None
        assert probe.not_probed.reason is NotProbedReason.unreadable

    def test_the_csv_sample_is_a_kind_the_probe_reads(self, tmp_path: Path) -> None:
        source = {
            "type": "csv",
            "connection": _sample("## CSV Source Workflow", "file_path"),
        }
        probe = probe_source("sample", source, tmp_path)
        assert probe.not_probed is not None
        assert probe.not_probed.reason is NotProbedReason.unreadable

    def test_a_duckdb_file_named_by_a_variable_is_a_kind_the_probe_reads(
        self, tmp_path: Path
    ) -> None:
        connection = _sample("## SQL Source Workflow", "duckdb")
        del connection["database_path"]
        connection["database_path_env"] = "A_VARIABLE_NO_TEST_SETS"
        probe = probe_source(
            "sample", {"type": "sql", "connection": connection}, tmp_path
        )
        assert probe.not_probed is not None
        assert probe.not_probed.reason is NotProbedReason.unreadable

    def test_the_sql_workflow_says_a_written_path_is_read_only_inside_the_project(
        self,
    ) -> None:
        workflow = unwrap(
            section(_read_skill("catalog-register"), "## SQL Source Workflow")
        )
        assert "read only when it leads into the project" in workflow
        assert "only through `database_path_env`" in workflow

    def test_the_sql_workflow_says_which_files_are_not_read(self) -> None:
        workflow = unwrap(
            section(_read_skill("catalog-register"), "## SQL Source Workflow")
        )
        assert "A hidden file" in workflow
        assert "`.csv`, `.tsv` or `.txt`" in workflow


class TestTheProbeReadsTheBigQuerySampleBelowALimit:
    """Story 40.3 (ADR-0098): the BigQuery sample is a kind the probe reads."""

    def test_the_bigquery_sample_is_a_kind_the_probe_reads(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        from skills._shared import source_probe

        def no_bq(args: list[str], timeout: float) -> str:
            raise FileNotFoundError("bq")

        monkeypatch.setattr(source_probe, "_run_bq", no_bq)
        source = {
            "type": "sql",
            "connection": _sample("## SQL Source Workflow", "bigquery"),
        }
        from skills._shared.models import ProbeConfig

        config = ProbeConfig(
            max_bytes_processed=1,
            bigquery_projects=frozenset({source["connection"]["project_id"]}),
        )
        probe = probe_source("sample", source, tmp_path, config=config)
        # Without bq the estimate cannot be had; the kind is one the probe reads.
        assert probe.not_probed is not None
        assert probe.not_probed.reason is NotProbedReason.no_estimate

    def test_the_sql_workflow_says_a_bigquery_source_is_read_below_the_limit(
        self,
    ) -> None:
        workflow = unwrap(
            section(_read_skill("catalog-register"), "## SQL Source Workflow")
        )
        assert "`probe.max_bytes_processed`" in workflow
        assert "`probe.bigquery_projects`" in workflow
        assert "`bq`" in workflow
        assert "ADR-0098" in workflow
