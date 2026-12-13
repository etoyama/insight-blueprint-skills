"""A source the probe cannot read in time is left with its reason (Epic 40, Story 40.7).

The deferred finding N-4 of the review of Story 40.3: ``design_io probe`` never came
back from a large local source. Test list, by the rule "the probe leaves a source it
could not read within the time limit unread, with its reason, and the command does not
fail":
- a DuckDB table whose read runs past the limit is not probed, for ``timed_out``,
  and the probe comes back soon after the limit;
- a CSV file the same, the copy of a file in another encoding included;
- a source read within the limit is described as before;
- a query of BigQuery that runs past the time ``bq`` is given is ``timed_out`` too;
- ``design_io probe`` writes the reason and still describes the other sources;
- the page and ``handover`` give the reason in words, and ``handover.md`` tells the
  analyst what to do about it.
The data is built here, in ``tmp_path``.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

import duckdb
import pytest

from insight_blueprint.models.precheck import NotProbed, NotProbedReason
from skills._shared import source_probe
from skills._shared.precheck_words import (
    not_probed_text,
)
from skills._shared.source_probe import probe_source
from tests.skills._auto import handover_part
from tests.skills._markdown import table_rows
from tests.test_source_probe_bigquery import _probe as _probe_bigquery
from tests.test_source_probe_bigquery import _with as _bq_with

LIMIT = 0.3
# A view whose every column is a long computation: reading it takes far longer
# than LIMIT, and it reaches no file and no URL.
SLOW_VIEW = (
    "CREATE VIEW slow AS SELECT a.range * b.range AS n "
    "FROM range(100000) a, range(100000) b"
)
TIMED_OUT = NotProbed(reason=NotProbedReason.timed_out)


@pytest.fixture(autouse=True)
def short_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(source_probe, "_LOCAL_SECONDS", LIMIT)


def _duck(path: Path, *statements: str) -> Path:
    con = duckdb.connect(str(path))
    for statement in statements:
        con.execute(statement)
    con.close()
    return path


def _duck_source(path: Path, table: str) -> dict:
    connection = {"provider": "duckdb", "database_path": str(path), "table": table}
    return {"id": "s", "type": "sql", "connection": connection}


def _timed(read):
    start = time.monotonic()
    probe = read()
    return probe, time.monotonic() - start


class TestALocalSourcePastTheLimit:
    def test_a_duckdb_table_is_not_probed_and_the_probe_comes_back(
        self, tmp_path: Path
    ) -> None:
        db = _duck(tmp_path / "slow.duckdb", SLOW_VIEW)

        probe, took = _timed(
            lambda: probe_source("s", _duck_source(db, "slow"), tmp_path)
        )

        assert probe.not_probed == TIMED_OUT
        assert probe.rows is None and probe.columns is None
        assert took < LIMIT + 5

    def test_a_deadline_between_two_statements_still_stops_the_next(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # The review of Story 40.7 (L1): DuckDB drops an interrupt that comes while
        # no statement runs, and the profile runs several statements per column.
        db = _duck(tmp_path / "quick.duckdb", "CREATE TABLE items (n INTEGER)")

        def between(con, table):
            con.execute("SELECT 1").fetchall()
            time.sleep(LIMIT * 2)
            con.execute(
                "SELECT count(DISTINCT a.range * b.range) "
                "FROM range(30000) a, range(30000) b"
            ).fetchall()
            return 1, []

        monkeypatch.setattr(source_probe, "_profile", between)

        probe, took = _timed(
            lambda: probe_source("s", _duck_source(db, "items"), tmp_path)
        )

        assert probe.not_probed == TIMED_OUT
        assert took < LIMIT * 2 + 3

    def test_a_csv_file_is_not_probed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (tmp_path / "holds.csv").write_text("n\n1\n2\n", "utf-8")
        profile = source_probe._profile

        def slow(con, table):
            # The read of a large file, which the interrupt stops alike.
            con.execute(SLOW_VIEW)
            return profile(con, "slow")

        monkeypatch.setattr(source_probe, "_profile", slow)
        source = {"type": "csv", "connection": {"file_path": "holds.csv"}}

        probe, took = _timed(lambda: probe_source("s", source, tmp_path))

        assert probe.not_probed == TIMED_OUT
        assert took < LIMIT + 5

    def test_the_copy_of_a_file_in_another_encoding_is_held_to_the_limit(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (tmp_path / "holds.csv").write_bytes("n\n1\n".encode("cp932"))
        # The deadline is set at 0; the first chunk copied is already past it.
        clock = iter([0.0, *[LIMIT * 10] * 5])
        monkeypatch.setattr(source_probe, "monotonic", lambda: next(clock))
        source = {
            "type": "csv",
            "connection": {"file_path": "holds.csv", "encoding": "cp932"},
        }

        assert probe_source("s", source, tmp_path).not_probed == TIMED_OUT

    def test_a_source_read_within_the_limit_is_described(self, tmp_path: Path) -> None:
        db = _duck(
            tmp_path / "quick.duckdb",
            "CREATE TABLE items (n INTEGER)",
            "INSERT INTO items VALUES (1), (2)",
        )

        probe = probe_source("s", _duck_source(db, "items"), tmp_path)

        assert probe.not_probed is None
        assert probe.rows == 2


class TestAQueryOfBigQueryPastItsTime:
    def test_it_is_timed_out(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake = _bq_with(monkeypatch)

        def slow(args: list[str], timeout: float) -> str:
            if args[0] == "query" and "--dry_run" not in args:
                raise subprocess.TimeoutExpired(["bq", *args], timeout)
            return fake(args, timeout)

        monkeypatch.setattr(source_probe, "_run_bq", slow)

        assert _probe_bigquery(tmp_path).not_probed == TIMED_OUT


class TestTheReasonIsSaid:
    def test_the_words_name_the_time(self) -> None:
        why = not_probed_text(TIMED_OUT)

        assert why.startswith("確かめていない（")
        assert "時間" in why

    def test_the_procedure_tells_the_analyst_what_to_do(self) -> None:
        rows = table_rows(handover_part("#### The precheck of a design"))

        assert any("`timed_out`" in row[0] for row in rows)
