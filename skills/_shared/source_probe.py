"""Read one data source and describe each of its columns (ADR-0094).

This is the only module that reads the ``connection`` of a source. What it
returns names no path, environment variable, schema or table, and a failure
returns a reason only: the text of a driver's error holds the path it failed
on, so it is dropped here and never travels up to a log or a record.

Every figure is computed from one column alone (ADR-0094 3). No caller can give
a query, a column or a filter: the SQL is built from this module's own text,
with each name quoted and each path passed as an argument.
"""

from __future__ import annotations

import codecs
import math
import os
import shutil
import tempfile
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb

from insight_blueprint.models.precheck import (
    ELLIPSIS,
    MAX_LISTED_VALUES,
    MAX_TEXT_LENGTH,
    ColumnProfile,
    NotProbed,
    NotProbedReason,
    Scalar,
    SourceProbe,
)

# Extensions are never fetched or loaded: a probe of a local source stays local
# (ADR-0096 3).
_DUCKDB_CONFIG: dict[str, Any] = {
    "autoinstall_known_extensions": False,
    "autoload_known_extensions": False,
}
_CSV_VIEW = "probe_source"
_QUARTILES = [0.25, 0.5, 0.75]

_NUMBERS = frozenset(
    "TINYINT SMALLINT INTEGER BIGINT HUGEINT UTINYINT USMALLINT UINTEGER UBIGINT "
    "UHUGEINT FLOAT DOUBLE DECIMAL".split()
)
# The types that order and compare by value; any other holds no range or count.
_ORDERED = _NUMBERS | {
    "VARCHAR",
    "BOOLEAN",
    "DATE",
    "TIME",
    "TIMESTAMP",
    "TIMESTAMP_S",
    "TIMESTAMP_MS",
    "TIMESTAMP_NS",
    "TIMESTAMP WITH TIME ZONE",
    "TIME WITH TIME ZONE",
}
# What DuckDB reads without help; any other encoding is turned to UTF-8 first.
_DUCKDB_ENCODINGS = {"utf-8": "utf-8", "utf-16": "utf-16", "iso8859-1": "latin-1"}


class _Refused(Exception):
    """A source this module does not read. Carries a reason and nothing else."""

    def __init__(self, reason: NotProbedReason) -> None:
        super().__init__(reason.value)
        self.reason = reason


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _text(value: str) -> str:
    if len(value) <= MAX_TEXT_LENGTH:
        return value
    return value[:MAX_TEXT_LENGTH] + ELLIPSIS


def _scalar(value: object) -> Scalar | None:
    """A value as the record writes it: a bool, a number or a text."""
    if value is None or isinstance(value, bool | int):
        return value
    if isinstance(value, float):
        # A NaN or an infinity has no form in JSON and none a YAML reader keeps.
        return value if math.isfinite(value) else str(value)
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime | date | time):
        return value.isoformat()
    return _text(str(value))


def _base_type(declared: str) -> str:
    # DECIMAL(18,3) is a DECIMAL; INTEGER[] and STRUCT(...) are none of the above.
    if declared.endswith("]") or declared.startswith(("STRUCT", "MAP", "UNION")):
        return declared
    return declared.split("(")[0]


def _profile(
    con: duckdb.DuckDBPyConnection, table: str
) -> tuple[int, list[ColumnProfile]]:
    """The rows and the columns of *table*. *table* is already quoted."""
    rows = con.execute(f"SELECT count(*) FROM {table}").fetchone()
    described = con.execute(f"DESCRIBE SELECT * FROM {table}").fetchall()
    return int(rows[0]) if rows else 0, [
        _column(con, table, name, _base_type(str(declared)))
        for name, declared, *_ in described
    ]


def _column(
    con: duckdb.DuckDBPyConnection, table: str, name: str, declared: str
) -> ColumnProfile:
    """One column, from that column alone (ADR-0094 3)."""
    column = _quote(name)
    if declared not in _ORDERED:
        row = con.execute(f"SELECT count(*) - count({column}) FROM {table}").fetchone()
        return ColumnProfile(name=name, nulls=int(row[0]) if row else 0)
    is_number = declared in _NUMBERS
    quartiles = (
        f", quantile_cont({column}::DOUBLE, {_QUARTILES})" if is_number else ", NULL"
    )
    row = con.execute(
        f"SELECT count(*) - count({column}), count(DISTINCT {column}), "
        f"min({column}), max({column}){quartiles} FROM {table}"
    ).fetchone()
    assert row is not None
    nulls, distinct, low, high, spread = row
    values: list[Scalar] | None = None
    # A number lists none of its values, however few: a table of one row per
    # group would otherwise show the figure of each group (ADR-0094 3).
    if not is_number and distinct <= MAX_LISTED_VALUES:
        listed = con.execute(
            f"SELECT DISTINCT {column} FROM {table} WHERE {column} IS NOT NULL "
            f"ORDER BY {column}"
        ).fetchall()
        values = [v for (raw,) in listed if (v := _scalar(raw)) is not None]
    return ColumnProfile(
        name=name,
        min=_scalar(low),
        max=_scalar(high),
        nulls=int(nulls),
        distinct=int(distinct),
        values=values,
        quartiles=_finite_quartiles(spread),
    )


def _finite_quartiles(spread: object) -> tuple[float, float, float] | None:
    if not isinstance(spread, list) or len(spread) != 3:
        return None
    if not all(isinstance(q, float) and math.isfinite(q) for q in spread):
        return None
    return (spread[0], spread[1], spread[2])


def _local_file(written: object, root: Path, *, from_catalog: bool = True) -> Path:
    """The file *written* names, relative to *root*. A URL is not a file.

    A path the catalog writes (*from_catalog*) must lead into *root*, links
    followed: a catalog file that came from elsewhere would otherwise have any
    file of this machine described into the record. A path read from a variable
    is the analyst's own word, and may lead anywhere (ADR-0096 6).
    """
    if not isinstance(written, str) or not written:
        raise _Refused(NotProbedReason.unsupported)
    # No expansion of "~": a catalog names a file of the project, not of a home.
    path = (root / written).resolve()
    if from_catalog and not path.is_relative_to(root.resolve()):
        raise _Refused(NotProbedReason.outside_project)
    if not path.is_file():
        raise _Refused(NotProbedReason.unreadable)
    return path


# -- DuckDB -----------------------------------------------------------------


def _is_duckdb(source: Mapping[str, Any], connection: Mapping[str, Any]) -> bool:
    provider = connection.get("provider")
    return (
        isinstance(provider, str)
        and provider.lower() == "duckdb"
        and isinstance(connection.get("table"), str)
    )


def _duckdb_path(connection: Mapping[str, Any], root: Path) -> Path:
    written = connection.get("database_path")
    if written is not None:
        return _local_file(written, root)
    env = connection.get("database_path_env")
    if not isinstance(env, str):
        raise _Refused(NotProbedReason.unsupported)
    named = os.environ.get(env)
    if named is None:
        raise _Refused(NotProbedReason.unreadable)
    return _local_file(named, root, from_catalog=False)


def _read_duckdb(
    source: Mapping[str, Any], connection: Mapping[str, Any], root: Path
) -> tuple[int, list[ColumnProfile]]:
    path = _duckdb_path(connection, root)
    # Read-only, so no statement can change the file (ADR-0094 4); without
    # external access, so a view in the file cannot reach a URL or another file.
    con = duckdb.connect(
        str(path),
        read_only=True,
        config={**_DUCKDB_CONFIG, "enable_external_access": False},
    )
    try:
        table = _quote(str(connection["table"]))
        schema = connection.get("schema")
        if isinstance(schema, str) and schema:
            table = f"{_quote(schema)}.{table}"
        return _profile(con, table)
    finally:
        con.close()


# -- CSV --------------------------------------------------------------------


def _is_csv(source: Mapping[str, Any], connection: Mapping[str, Any]) -> bool:
    return source.get("type") == "csv" and isinstance(connection.get("file_path"), str)


@contextmanager
def _readable_by_duckdb(path: Path, encoding: str) -> Generator[tuple[Path, str]]:
    """*path* and the encoding DuckDB reads it in; a temporary UTF-8 copy otherwise."""
    try:
        name = codecs.lookup(encoding).name
    except LookupError:
        raise _Refused(NotProbedReason.unreadable) from None
    if name in _DUCKDB_ENCODINGS:
        yield path, _DUCKDB_ENCODINGS[name]
        return
    handle, copy = tempfile.mkstemp(suffix=".csv")
    os.close(handle)
    try:
        with (
            open(path, encoding=name, newline="") as source,
            open(copy, "w", encoding="utf-8", newline="") as target,
        ):
            shutil.copyfileobj(source, target)
        yield Path(copy), "utf-8"
    finally:
        os.unlink(copy)


def _read_csv(
    source: Mapping[str, Any], connection: Mapping[str, Any], root: Path
) -> tuple[int, list[ColumnProfile]]:
    path = _local_file(connection.get("file_path"), root)
    encoding = connection.get("encoding", "utf-8")
    delimiter = connection.get("delimiter", ",")
    if not isinstance(encoding, str) or not isinstance(delimiter, str):
        raise _Refused(NotProbedReason.unsupported)
    with _readable_by_duckdb(path, encoding) as (readable, duckdb_encoding):
        con = duckdb.connect(":memory:", config=_DUCKDB_CONFIG)
        try:
            # The path and the delimiter are arguments, never part of a statement.
            con.read_csv(
                str(readable),
                header=True,
                delimiter=delimiter,
                encoding=duckdb_encoding,
            ).create_view(_CSV_VIEW)
            return _profile(con, _quote(_CSV_VIEW))
        finally:
            con.close()


# One row per kind of source: whether the connection is of that kind, and how to
# read it. A new kind of source is a new row.
_Read = Callable[
    [Mapping[str, Any], Mapping[str, Any], Path], tuple[int, list[ColumnProfile]]
]
_READERS: tuple[
    tuple[Callable[[Mapping[str, Any], Mapping[str, Any]], bool], _Read], ...
] = (
    (_is_csv, _read_csv),
    (_is_duckdb, _read_duckdb),
)


def probe_source(source_id: str, source: Mapping[str, Any], root: Path) -> SourceProbe:
    """Describe the columns of *source*, a catalog source as it is on file.

    *root* is what a relative path is read from (the folder that holds
    ``.insight``). Raises nothing: a source that cannot be read comes back with
    its reason, and the text of the driver's error is dropped.
    """
    connection = source.get("connection")
    if not isinstance(connection, Mapping):
        return _not_probed(source_id, NotProbedReason.unsupported)
    for is_kind, read in _READERS:
        if not is_kind(source, connection):
            continue
        try:
            rows, columns = read(source, connection, root)
        except _Refused as refused:
            return _not_probed(source_id, refused.reason)
        except Exception:  # noqa: BLE001 - a driver's message holds the path it failed on
            return _not_probed(source_id, NotProbedReason.unreadable)
        return SourceProbe(source_id=source_id, rows=rows, columns=columns)
    return _not_probed(source_id, NotProbedReason.unsupported)


def _not_probed(source_id: str, reason: NotProbedReason) -> SourceProbe:
    return SourceProbe(source_id=source_id, not_probed=NotProbed(reason=reason))
