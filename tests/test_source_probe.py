"""Read one data source and describe each column (Epic 40, Story 40.1, ADR-0094).

Test list (rules of the sketch): 3 the file is the same after the read; 4 a
column's figures come from that column alone; 5 a number lists no values; 6 a
name in the connection is quoted, never joined into a statement; 7 no extension
is fetched and no URL is read; 8 a source that cannot be read gives a reason.
The data is built here, in ``tmp_path``.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import duckdb
import pytest

from insight_blueprint.models.precheck import (
    ELLIPSIS,
    MAX_LISTED_VALUES,
    MAX_TEXT_LENGTH,
    NotProbedReason,
)
from skills._shared import source_probe
from skills._shared.source_probe import probe_source


def _duck(path: Path, *statements: str) -> Path:
    con = duckdb.connect(str(path))
    for statement in statements:
        con.execute(statement)
    con.close()
    return path


def _source(**connection: object) -> dict:
    return {"id": "s", "type": "sql", "connection": connection}


def _column(probe, name: str):
    assert probe.columns is not None, probe
    return next(c for c in probe.columns if c.name == name)


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return _duck(
        tmp_path / "data.duckdb",
        "CREATE SCHEMA budget",
        "CREATE TABLE budget.items (amount INTEGER, ward VARCHAR, day DATE, "
        "price DECIMAL(10,2), ok BOOLEAN, tags INTEGER[])",
        "INSERT INTO budget.items VALUES "
        "(10, 'north', '2024-04-01', 1.50, true, [1]),"
        "(20, 'south', '2024-04-02', 2.50, false, [2]),"
        "(30, 'north', NULL, NULL, true, [3]),"
        "(NULL, 'east', '2024-04-04', 4.50, NULL, NULL)",
    )


def _duck_source(db: Path, **more: object) -> dict:
    return _source(
        provider="duckdb", database_path=str(db), table="items", schema="budget", **more
    )


class TestADuckDbTable:
    def test_the_rows_are_counted(self, db: Path, tmp_path: Path) -> None:
        assert probe_source("s", _duck_source(db), tmp_path).rows == 4

    def test_a_number_has_a_range_empty_values_distinct_values_and_quartiles(
        self, db: Path, tmp_path: Path
    ) -> None:
        amount = _column(probe_source("s", _duck_source(db), tmp_path), "amount")
        assert (amount.min, amount.max, amount.nulls, amount.distinct) == (10, 30, 1, 3)
        assert amount.quartiles == (15.0, 20.0, 25.0)

    def test_a_number_lists_no_values_however_few_it_has(
        self, db: Path, tmp_path: Path
    ) -> None:
        amount = _column(probe_source("s", _duck_source(db), tmp_path), "amount")
        assert amount.distinct == 3 <= MAX_LISTED_VALUES
        assert amount.values is None

    def test_a_decimal_is_a_number_with_floats(self, db: Path, tmp_path: Path) -> None:
        price = _column(probe_source("s", _duck_source(db), tmp_path), "price")
        assert (price.min, price.max) == (1.5, 4.5)
        assert price.values is None and price.quartiles is not None

    def test_a_text_with_few_values_lists_them_in_order(
        self, db: Path, tmp_path: Path
    ) -> None:
        ward = _column(probe_source("s", _duck_source(db), tmp_path), "ward")
        assert ward.values == ["east", "north", "south"]
        assert ward.quartiles is None

    def test_a_date_is_written_as_an_iso_text(self, db: Path, tmp_path: Path) -> None:
        day = _column(probe_source("s", _duck_source(db), tmp_path), "day")
        assert (day.min, day.max, day.nulls) == ("2024-04-01", "2024-04-04", 1)

    def test_a_boolean_lists_its_values(self, db: Path, tmp_path: Path) -> None:
        ok = _column(probe_source("s", _duck_source(db), tmp_path), "ok")
        assert ok.values == [False, True] and ok.nulls == 1

    def test_a_list_column_has_empty_values_and_no_range_or_count(
        self, db: Path, tmp_path: Path
    ) -> None:
        tags = _column(probe_source("s", _duck_source(db), tmp_path), "tags")
        assert (tags.nulls, tags.distinct, tags.min, tags.values) == (
            1,
            None,
            None,
            None,
        )

    def test_a_table_without_a_schema_is_read_in_the_default_one(
        self, tmp_path: Path
    ) -> None:
        path = _duck(
            tmp_path / "d.duckdb",
            "CREATE TABLE t (a INTEGER)",
            "INSERT INTO t VALUES (1)",
        )
        source = _source(provider="DuckDB", database_path=str(path), table="t")
        assert probe_source("s", source, tmp_path).rows == 1

    def test_a_relative_path_is_read_from_the_root(self, db: Path) -> None:
        source = _source(
            provider="duckdb", database_path=db.name, table="items", schema="budget"
        )
        assert probe_source("s", source, db.parent).rows == 4

    def test_the_path_is_read_from_the_variable_the_connection_names(
        self, db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PROBE_TEST_DB", str(db))
        source = _source(
            provider="duckdb",
            database_path_env="PROBE_TEST_DB",
            table="items",
            schema="budget",
        )
        assert probe_source("s", source, tmp_path).rows == 4

    def test_an_empty_table_has_rows_zero_and_no_range(self, tmp_path: Path) -> None:
        path = _duck(tmp_path / "e.duckdb", "CREATE TABLE t (a INTEGER, b VARCHAR)")
        probe = probe_source(
            "s",
            _source(provider="duckdb", database_path=str(path), table="t"),
            tmp_path,
        )
        assert probe.rows == 0
        a = _column(probe, "a")
        assert (a.min, a.max, a.distinct, a.quartiles) == (None, None, 0, None)
        assert _column(probe, "b").values == []

    def test_a_long_text_is_cut_and_marked(self, tmp_path: Path) -> None:
        path = _duck(
            tmp_path / "l.duckdb",
            "CREATE TABLE t (a VARCHAR)",
            f"INSERT INTO t VALUES ('{'x' * 100}')",
        )
        a = _column(
            probe_source(
                "s",
                _source(provider="duckdb", database_path=str(path), table="t"),
                tmp_path,
            ),
            "a",
        )
        assert a.min == "x" * MAX_TEXT_LENGTH + ELLIPSIS
        assert a.values == ["x" * MAX_TEXT_LENGTH + ELLIPSIS]

    def test_a_long_column_name_is_cut_and_marked(self, tmp_path: Path) -> None:
        # A file without a header gives its first row as names: a name is data too.
        name = "n" * 100
        path = _duck(tmp_path / "n.duckdb", f'CREATE TABLE t AS SELECT 1 AS "{name}"')
        probe = probe_source(
            "s",
            _source(provider="duckdb", database_path=str(path), table="t"),
            tmp_path,
        )
        assert probe.columns is not None
        assert [c.name for c in probe.columns] == ["n" * MAX_TEXT_LENGTH + ELLIPSIS]
        assert probe.columns[0].max == 1

    def test_an_enum_lists_its_values_as_a_text_does(self, tmp_path: Path) -> None:
        path = _duck(
            tmp_path / "e.duckdb",
            "CREATE TYPE stage AS ENUM ('ask', 'final')",
            "CREATE TABLE t (s stage)",
            "INSERT INTO t VALUES ('ask'), ('final'), ('ask')",
        )
        s = _column(
            probe_source(
                "s",
                _source(provider="duckdb", database_path=str(path), table="t"),
                tmp_path,
            ),
            "s",
        )
        assert (s.distinct, s.values) == (2, ["ask", "final"])

    def test_a_uuid_has_a_count_of_distinct_values(self, tmp_path: Path) -> None:
        path = _duck(tmp_path / "u.duckdb", "CREATE TABLE t AS SELECT uuid() AS u")
        u = _column(
            probe_source(
                "s",
                _source(provider="duckdb", database_path=str(path), table="t"),
                tmp_path,
            ),
            "u",
        )
        assert u.distinct == 1

    def test_a_text_with_many_values_lists_none(self, tmp_path: Path) -> None:
        path = _duck(
            tmp_path / "m.duckdb",
            "CREATE TABLE t AS SELECT 'v' || i::VARCHAR AS a FROM range(50) r(i)",
        )
        a = _column(
            probe_source(
                "s",
                _source(provider="duckdb", database_path=str(path), table="t"),
                tmp_path,
            ),
            "a",
        )
        assert a.distinct == 50 and a.values is None

    def test_a_number_that_is_not_finite_is_written_as_a_text(
        self, tmp_path: Path
    ) -> None:
        path = _duck(
            tmp_path / "n.duckdb",
            "CREATE TABLE t (a DOUBLE)",
            "INSERT INTO t VALUES ('inf'), (1.0)",
        )
        a = _column(
            probe_source(
                "s",
                _source(provider="duckdb", database_path=str(path), table="t"),
                tmp_path,
            ),
            "a",
        )
        assert a.max == "inf" and a.min == 1.0
        assert a.quartiles is None

    def test_a_table_name_with_a_quote_is_read_as_a_name(self, tmp_path: Path) -> None:
        # Rule 6: the name is quoted, never joined into the statement.
        path = _duck(
            tmp_path / "q.duckdb", 'CREATE TABLE "a""; DROP TABLE x; --" (c INTEGER)'
        )
        source = _source(
            provider="duckdb", database_path=str(path), table='a"; DROP TABLE x; --'
        )
        assert probe_source("s", source, tmp_path).rows == 0


class TestAColumnIsDescribedFromItselfAlone:
    """Rule 4: the figures of a column do not move when another column does."""

    def test_another_columns_values_swapped_leave_the_figures_as_they_were(
        self, tmp_path: Path
    ) -> None:
        def figures(group: str) -> object:
            path = _duck(
                tmp_path / f"{group}.duckdb",
                "CREATE TABLE t (score INTEGER, grp VARCHAR)",
                f"INSERT INTO t VALUES (1, '{group}a'), (2, '{group}a'), (50, '{group}b'), (60, '{group}b')",
            )
            probe = probe_source(
                "s",
                _source(provider="duckdb", database_path=str(path), table="t"),
                tmp_path,
            )
            return _column(probe, "score").model_dump()

        assert figures("x") == figures("y")

    def test_no_column_holds_a_figure_of_another_column(
        self, db: Path, tmp_path: Path
    ) -> None:
        probe = probe_source("s", _duck_source(db), tmp_path)
        assert probe.columns is not None
        for column in probe.columns:
            assert set(column.model_dump(exclude_none=True)) <= {
                "name",
                "min",
                "max",
                "nulls",
                "distinct",
                "values",
                "quartiles",
            }


class TestTheDataSourceIsNotWritten:
    def test_the_file_has_the_same_bytes_after_the_read(
        self, db: Path, tmp_path: Path
    ) -> None:
        before = hashlib.sha256(db.read_bytes()).hexdigest()
        probe_source("s", _duck_source(db), tmp_path)
        assert hashlib.sha256(db.read_bytes()).hexdigest() == before

    def test_what_duckdb_spills_goes_nowhere_near_the_data(
        self, db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # DuckDB spills beside the file it opened unless it is told where.
        asked: list[str] = []
        real = source_probe._profile

        def watching(con, table):
            asked.append(
                con.execute("SELECT current_setting('temp_directory')").fetchone()[0]
            )
            return real(con, table)

        monkeypatch.setattr(source_probe, "_profile", watching)
        assert probe_source("s", _duck_source(db), tmp_path).rows == 4
        csv = tmp_path / "a.csv"
        csv.write_text("a\n1\n", encoding="utf-8")
        source = {"type": "csv", "connection": {"file_path": str(csv)}}
        assert probe_source("s", source, tmp_path).rows == 1
        assert len(asked) == 2
        for where in asked:
            assert where and not Path(where).resolve().is_relative_to(tmp_path)
            assert not Path(where).exists()

    def test_a_view_that_reads_another_file_is_not_followed(
        self, tmp_path: Path
    ) -> None:
        # Rule 7: opened without external access, so a view reaches no other file.
        other = tmp_path / "other.csv"
        other.write_text("a\n1\n", encoding="utf-8")
        path = _duck(
            tmp_path / "v.duckdb",
            f"CREATE VIEW t AS SELECT * FROM read_csv('{other}')",
        )
        probe = probe_source(
            "s",
            _source(provider="duckdb", database_path=str(path), table="t"),
            tmp_path,
        )
        assert probe.not_probed is not None
        assert probe.not_probed.reason is NotProbedReason.unreadable


class TestACsvFile:
    def _csv(self, tmp_path: Path, text: str, encoding: str = "utf-8") -> Path:
        path = tmp_path / "data.csv"
        path.write_bytes(text.encode(encoding))
        return path

    def _source(self, path: Path, **more: object) -> dict:
        return {
            "id": "s",
            "type": "csv",
            "connection": {"file_path": str(path), **more},
        }

    def test_a_utf8_file_is_described(self, tmp_path: Path) -> None:
        path = self._csv(tmp_path, "amount,ward\n10,north\n20,south\n")
        probe = probe_source("s", self._source(path), tmp_path)
        assert probe.rows == 2
        assert _column(probe, "amount").max == 20
        assert _column(probe, "ward").values == ["north", "south"]

    def test_a_cp932_file_is_read_in_its_encoding(self, tmp_path: Path) -> None:
        path = self._csv(tmp_path, "区,件数\n北区,1\n南区,2\n", "cp932")
        probe = probe_source("s", self._source(path, encoding="cp932"), tmp_path)
        assert set(_column(probe, "区").values or []) == {"北区", "南区"}
        assert _column(probe, "件数").max == 2

    def test_a_tab_delimited_file_is_read_by_its_delimiter(
        self, tmp_path: Path
    ) -> None:
        path = self._csv(tmp_path, "a\tb\n1\tx\n2\ty\n")
        probe = probe_source("s", self._source(path, delimiter="\t"), tmp_path)
        assert [c.name for c in probe.columns or []] == ["a", "b"]

    def test_the_file_is_the_same_after_the_read(self, tmp_path: Path) -> None:
        path = self._csv(tmp_path, "a\n1\n")
        before = path.read_bytes()
        probe_source("s", self._source(path, encoding="cp932"), tmp_path)
        assert path.read_bytes() == before

    def test_the_temporary_copy_of_a_recoded_file_is_removed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr("tempfile.tempdir", str(tmp_path / "tmp"))
        (tmp_path / "tmp").mkdir()
        path = self._csv(tmp_path, "a\n1\n", "cp932")
        probe_source("s", self._source(path, encoding="cp932"), tmp_path)
        assert list((tmp_path / "tmp").iterdir()) == []

    def test_an_unknown_encoding_is_unreadable(self, tmp_path: Path) -> None:
        path = self._csv(tmp_path, "a\n1\n")
        probe = probe_source("s", self._source(path, encoding="no-such"), tmp_path)
        assert probe.not_probed is not None
        assert probe.not_probed.reason is NotProbedReason.unreadable


class TestASourceThatCannotBeReadGivesAReason:
    """Rule 8: no exception comes out; the reason is all there is."""

    def _reason(self, source: dict, root: Path) -> NotProbedReason:
        probe = probe_source("s", source, root)
        assert probe.not_probed is not None, probe
        assert probe.rows is None and probe.columns is None
        return probe.not_probed.reason

    def test_a_missing_file_is_unreadable(self, tmp_path: Path) -> None:
        source = _source(provider="duckdb", database_path="nope.duckdb", table="t")
        assert self._reason(source, tmp_path) is NotProbedReason.unreadable

    def test_a_variable_that_is_not_set_is_unreadable(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("PROBE_TEST_UNSET", raising=False)
        source = _source(
            provider="duckdb", database_path_env="PROBE_TEST_UNSET", table="t"
        )
        assert self._reason(source, tmp_path) is NotProbedReason.unreadable

    def test_a_table_that_is_not_there_is_unreadable(
        self, db: Path, tmp_path: Path
    ) -> None:
        source = _source(provider="duckdb", database_path=str(db), table="missing")
        assert self._reason(source, tmp_path) is NotProbedReason.unreadable

    def test_a_file_that_is_not_a_database_is_unreadable(self, tmp_path: Path) -> None:
        broken = tmp_path / "broken.duckdb"
        broken.write_bytes(b"not a database" * 100)
        source = _source(provider="duckdb", database_path=str(broken), table="t")
        assert self._reason(source, tmp_path) is NotProbedReason.unreadable

    @pytest.mark.parametrize(
        "path", ["https://example.invalid/d.duckdb", "s3://bucket/d.duckdb", "md:db"]
    )
    def test_a_path_that_is_not_a_local_file_is_not_opened(
        self, tmp_path: Path, path: str
    ) -> None:
        source = _source(provider="duckdb", database_path=path, table="t")
        assert self._reason(source, tmp_path) is NotProbedReason.unreadable

    def test_a_csv_url_is_not_read(self, tmp_path: Path) -> None:
        source = {
            "type": "csv",
            "connection": {"file_path": "https://example.invalid/a.csv"},
        }
        assert self._reason(source, tmp_path) is NotProbedReason.unreadable

    def test_a_kind_it_does_not_read_is_unsupported(self, tmp_path: Path) -> None:
        source = _source(provider="bigquery", project="p", dataset="d", table="t")
        assert self._reason(source, tmp_path) is NotProbedReason.unsupported

    @pytest.mark.parametrize(
        "source",
        [
            {"type": "sql"},
            {"type": "sql", "connection": "a string"},
            {"type": "sql", "connection": {}},
            {"type": "sql", "connection": {"provider": "duckdb"}},
            {"type": "sql", "connection": {"provider": "duckdb", "table": "t"}},
            {"type": "csv", "connection": {"delimiter": ","}},
        ],
    )
    def test_a_connection_of_a_shape_it_cannot_read_is_unsupported(
        self, tmp_path: Path, source: dict
    ) -> None:
        assert self._reason(source, tmp_path) is NotProbedReason.unsupported


class TestAPathWrittenInTheCatalogStaysInsideTheProject:
    """ADR-0096 6: a catalog file from elsewhere cannot point the probe at any file."""

    @pytest.fixture
    def root(self, tmp_path: Path) -> Path:
        path = tmp_path / "project"
        path.mkdir()
        return path

    @pytest.fixture
    def outside(self, tmp_path: Path) -> Path:
        path = tmp_path / "elsewhere" / "notes.csv"
        path.parent.mkdir()
        path.write_text("secret\nvalue\n", encoding="utf-8")
        return path

    def _reason(self, source: dict, root: Path) -> NotProbedReason:
        probe = probe_source("s", source, root)
        assert probe.rows is None and probe.columns is None
        assert probe.not_probed is not None
        return probe.not_probed.reason

    def _csv(self, file_path: str) -> dict:
        return {"type": "csv", "connection": {"file_path": file_path}}

    def test_a_csv_named_by_an_absolute_path_outside_is_not_read(
        self, root: Path, outside: Path
    ) -> None:
        reason = self._reason(self._csv(str(outside)), root)
        assert reason is NotProbedReason.outside_project

    def test_a_csv_reached_by_leaving_the_project_with_dots_is_not_read(
        self, root: Path, outside: Path
    ) -> None:
        reason = self._reason(self._csv("../elsewhere/notes.csv"), root)
        assert reason is NotProbedReason.outside_project

    def test_a_link_inside_the_project_to_a_file_outside_is_not_read(
        self, root: Path, outside: Path
    ) -> None:
        (root / "data.csv").symlink_to(outside)
        reason = self._reason(self._csv("data.csv"), root)
        assert reason is NotProbedReason.outside_project

    def test_a_path_under_the_home_sign_is_read_as_a_name_in_the_project(
        self, root: Path
    ) -> None:
        # No file of that name is in the project; the home folder is not looked in.
        reason = self._reason(self._csv("~/notes.csv"), root)
        assert reason is NotProbedReason.unreadable

    def test_a_duckdb_file_named_by_a_path_outside_is_not_read(
        self, root: Path, tmp_path: Path
    ) -> None:
        db = _duck(tmp_path / "out.duckdb", "CREATE TABLE t AS SELECT 1 AS a")
        source = _source(provider="duckdb", database_path=str(db), table="t")
        assert self._reason(source, root) is NotProbedReason.outside_project

    def test_a_duckdb_file_outside_is_read_when_the_analysts_variable_names_it(
        self, root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        db = _duck(tmp_path / "out.duckdb", "CREATE TABLE t AS SELECT 1 AS a")
        monkeypatch.setenv("PROBE_TEST_DB", str(db))
        source = _source(
            provider="duckdb", database_path_env="PROBE_TEST_DB", table="t"
        )
        assert probe_source("s", source, root).rows == 1

    def test_a_file_inside_the_project_named_by_an_absolute_path_is_read(
        self, root: Path
    ) -> None:
        inside = root / "data" / "a.csv"
        inside.parent.mkdir()
        inside.write_text("a\n1\n", encoding="utf-8")
        assert probe_source("s", self._csv(str(inside)), root).rows == 1


class TestOnlyADataFileIsReadAsACsv:
    """ADR-0096 7: any text parses as a CSV, so the name of the file decides."""

    def _reason(self, root: Path, file_path: str, **more: object) -> NotProbedReason:
        source = {"type": "csv", "connection": {"file_path": file_path, **more}}
        probe = probe_source("s", source, root)
        assert probe.rows is None and probe.columns is None
        assert probe.not_probed is not None
        return probe.not_probed.reason

    def test_a_file_of_settings_is_not_read_whatever_the_delimiter(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / ".env").write_text("KEY=1\nTOKEN=held\n", encoding="utf-8")
        reason = self._reason(tmp_path, ".env", delimiter="=")
        assert reason is NotProbedReason.hidden_file

    def test_a_file_under_a_hidden_folder_is_not_read(self, tmp_path: Path) -> None:
        (tmp_path / ".secrets").mkdir()
        (tmp_path / ".secrets" / "a.csv").write_text("a\n1\n", encoding="utf-8")
        reason = self._reason(tmp_path, ".secrets/a.csv")
        assert reason is NotProbedReason.hidden_file

    @pytest.mark.parametrize("name", ["notes", "keys.json", "a.csv.bak", "id_rsa.pem"])
    def test_a_file_whose_name_is_not_of_a_data_file_is_not_read(
        self, tmp_path: Path, name: str
    ) -> None:
        (tmp_path / name).write_text("a\n1\n", encoding="utf-8")
        assert self._reason(tmp_path, name) is NotProbedReason.not_a_data_file

    @pytest.mark.parametrize("name", ["a.csv", "a.tsv", "a.txt", "A.CSV"])
    def test_a_file_with_the_name_of_a_data_file_is_read(
        self, tmp_path: Path, name: str
    ) -> None:
        (tmp_path / name).write_text("a\n1\n2\n", encoding="utf-8")
        source = {"type": "csv", "connection": {"file_path": name}}
        assert probe_source("s", source, tmp_path).rows == 2

    def test_a_hidden_duckdb_file_named_by_the_catalog_is_not_read(
        self, tmp_path: Path
    ) -> None:
        _duck(tmp_path / ".cache.duckdb", "CREATE TABLE t AS SELECT 1 AS a")
        source = _source(provider="duckdb", database_path=".cache.duckdb", table="t")
        probe = probe_source("s", source, tmp_path)
        assert probe.not_probed is not None
        assert probe.not_probed.reason is NotProbedReason.hidden_file

    def test_a_project_under_a_hidden_folder_is_still_read(
        self, tmp_path: Path
    ) -> None:
        # Only the part the catalog wrote is judged: a worktree lives under .claude/.
        root = tmp_path / ".worktrees" / "project"
        root.mkdir(parents=True)
        (root / "a.csv").write_text("a\n1\n", encoding="utf-8")
        source = {"type": "csv", "connection": {"file_path": "a.csv"}}
        assert probe_source("s", source, root).rows == 1


class TestATextThatHoldsNumbersListsNoValues:
    """ADR-0094 3: a number kept as a text is a number for the list of values."""

    def _column(self, tmp_path: Path, *values: str):
        rows = ", ".join(f"('{v}')" for v in values)
        path = _duck(
            tmp_path / "v.duckdb",
            "CREATE TABLE t (v VARCHAR)",
            f"INSERT INTO t VALUES {rows}",
        )
        source = _source(provider="duckdb", database_path=str(path), table="t")
        return _column(probe_source("s", source, tmp_path), "v")

    def test_a_text_of_numbers_lists_no_values(self, tmp_path: Path) -> None:
        v = self._column(tmp_path, "120", "340")
        assert v.values is None
        assert (v.distinct, v.min, v.max) == (2, "120", "340")

    def test_a_text_half_of_whose_values_are_numbers_lists_no_values(
        self, tmp_path: Path
    ) -> None:
        assert self._column(tmp_path, "12.5", "7.25", "N/A", "none").values is None

    def test_a_text_less_than_half_of_whose_values_are_numbers_lists_them(
        self, tmp_path: Path
    ) -> None:
        v = self._column(tmp_path, "12.5", "N/A", "none")
        assert v.values == ["12.5", "N/A", "none"]

    def test_a_text_with_no_number_lists_its_values(self, tmp_path: Path) -> None:
        assert self._column(tmp_path, "north", "south").values == ["north", "south"]

    def test_the_share_is_counted_by_rows_not_by_distinct_values(
        self, tmp_path: Path
    ) -> None:
        # Three of four rows hold a number: the column is one of numbers.
        assert self._column(tmp_path, "5", "5", "5", "N/A").values is None


class TestACsvWithoutAHeader:
    """ADR-0096 8: the first row of data is not taken for the names of the columns."""

    def test_the_first_row_of_a_table_of_groups_is_not_the_names(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "g.csv").write_text("north,12.5\nsouth,7.25\neast,9.0\n")
        source = {"type": "csv", "connection": {"file_path": "g.csv"}}
        probe = probe_source("s", source, tmp_path)
        assert probe.rows == 3
        assert probe.columns is not None
        assert not {"north", "12.5"} & {c.name for c in probe.columns}

    def test_a_header_is_still_read_as_the_names(self, tmp_path: Path) -> None:
        (tmp_path / "h.csv").write_text("ward,wait\nnorth,12.5\nsouth,7.25\n")
        source = {"type": "csv", "connection": {"file_path": "h.csv"}}
        probe = probe_source("s", source, tmp_path)
        assert probe.columns is not None
        assert (probe.rows, [c.name for c in probe.columns]) == (2, ["ward", "wait"])


class TestALocalSource:
    """Which sources the run again of layer D reads (Epic 41, Story 41.10).

    A source is local when ``probe_source`` would read a file of the project
    for it: the same function tells both, so a URL, a remote database or a file
    outside the project is never run again (US-1 AC 6).
    """

    @pytest.fixture
    def root(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        (tmp_path / "data").mkdir()
        (tmp_path / "data" / "a.csv").write_text("x\n1\n", encoding="utf-8")
        (tmp_path / "d.duckdb").write_bytes(b"")
        monkeypatch.setenv("DB", str(tmp_path / "d.duckdb"))
        return tmp_path

    @pytest.mark.parametrize(
        "source",
        [
            {"type": "csv", "connection": {"file_path": "data/a.csv"}},
            _source(provider="duckdb", table="t", database_path="d.duckdb"),
            _source(provider="DuckDB", table="t", database_path_env="DB"),
        ],
    )
    def test_a_csv_or_duckdb_file_of_the_project_is_local(
        self, root: Path, source: dict
    ) -> None:
        assert source_probe.is_local_source(source, root)

    @pytest.mark.parametrize(
        "source",
        [
            {"type": "csv", "connection": {"file_path": "s3://bucket/big.csv"}},
            {"type": "csv", "connection": {"file_path": "https://example.com/a.csv"}},
            _source(provider="duckdb", table="t", database_path="md:prod"),
            _source(provider="duckdb", table="t"),
            {"type": "csv", "connection": {"file_path": "../elsewhere.csv"}},
            {"type": "csv", "connection": {"file_path": "data/missing.csv"}},
            {"type": "csv", "connection": {"file_path": "data/a\x00.csv"}},
            _source(provider="bigquery", project="p", dataset="d", table="t"),
            {"type": "csv", "connection": {"url": "https://example.com/a.csv"}},
            _source(provider="duckdb"),
            {"type": "csv"},
            {"type": "api", "connection": {"endpoint": "x"}},
        ],
    )
    def test_any_other_source_is_not_local(self, root: Path, source: dict) -> None:
        assert not source_probe.is_local_source(source, root)

    def test_a_path_that_cannot_be_resolved_is_not_local(
        self, root: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def unresolved(*_: object) -> Path:
            raise OSError("a loop of links")

        monkeypatch.setattr(source_probe, "_local_path", unresolved)
        source = {"type": "csv", "connection": {"file_path": "data/a.csv"}}
        assert not source_probe.is_local_source(source, root)

    def test_a_loop_of_links_is_not_local(self, root: Path) -> None:
        (root / "data" / "loop.csv").symlink_to(root / "data" / "loop.csv")
        source = {"type": "csv", "connection": {"file_path": "data/loop.csv"}}
        assert not source_probe.is_local_source(source, root)

    def test_a_loop_of_links_as_python_3_11_reports_it_is_unreadable(
        self, root: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Path.resolve raises RuntimeError for a loop before Python 3.13.
        resolve = Path.resolve

        def looped(self: Path, strict: bool = False) -> Path:
            if self.name == "loop.csv":
                raise RuntimeError(f"Symlink loop from '{self}'")
            return resolve(self, strict=strict)

        # The file is there, so only the loop can make it unreadable.
        (root / "data" / "loop.csv").write_text("a\n1\n", encoding="utf-8")
        source = {"type": "csv", "connection": {"file_path": "data/loop.csv"}}
        assert source_probe.is_local_source(source, root)
        monkeypatch.setattr(Path, "resolve", looped)
        assert not source_probe.is_local_source(source, root)
        probe = probe_source("s", source, root)
        assert probe.not_probed is not None
        assert probe.not_probed.reason is NotProbedReason.unreadable
