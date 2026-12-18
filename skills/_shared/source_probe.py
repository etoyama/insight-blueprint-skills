"""Read one data source and describe each of its columns (ADR-0094).

This is the only module that reads the ``connection`` of a source. What it
returns names no path, environment variable, schema or table, and a failure
returns a reason only: the text of a driver's error holds the path it failed
on, so it is dropped here and never travels up to a log or a record.

Every figure is computed from one column alone (ADR-0094 3). No caller can give
a query, a column or a filter: the SQL is built from this module's own text,
with each name quoted and each path passed as an argument.

A costly source (BigQuery) is read through the ``bq`` of the analyst's
environment, and only when the estimate of its one query is below the limit
(ADR-0094 5, ADR-0098). No key or token passes through this process.
"""

from __future__ import annotations

import codecs
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from time import monotonic
from typing import Any, NamedTuple

import duckdb

from insight_blueprint.models.precheck import (
    BIGQUERY_READ_SECONDS,
    ELLIPSIS,
    LOCAL_READ_SECONDS,
    MAX_LISTED_VALUES,
    MAX_TEXT_LENGTH,
    NUMERIC_TEXT_SHARE,
    ColumnProfile,
    NotProbed,
    NotProbedReason,
    Scalar,
    SourceProbe,
)
from skills._shared.models import ProbeConfig

# Extensions are never fetched or loaded: a probe of a local source stays local
# (ADR-0096 3).
_DUCKDB_CONFIG: dict[str, Any] = {
    "autoinstall_known_extensions": False,
    "autoload_known_extensions": False,
}
_CSV_VIEW = "probe_source"
# Read through a name of this module, so that a test can shorten it.
_LOCAL_SECONDS: float = LOCAL_READ_SECONDS
# Any text parses as a CSV, a file of settings or keys too, so a file is read
# as one only by its name (ADR-0096 7).
_CSV_SUFFIXES = frozenset({".csv", ".tsv", ".txt"})
_QUARTILES = [0.25, 0.5, 0.75]

_NUMBERS = frozenset(
    "TINYINT SMALLINT INTEGER BIGINT HUGEINT UTINYINT USMALLINT UINTEGER UBIGINT "
    "UHUGEINT FLOAT DOUBLE DECIMAL".split()
)
# The types that order and compare by value; any other holds no range or count.
_ORDERED = _NUMBERS | {
    "VARCHAR",
    "ENUM",
    "UUID",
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
    """A source this module does not read. Carries why, and nothing of the source."""

    def __init__(
        self,
        reason: NotProbedReason,
        *,
        estimate: int | None = None,
        limit: int | None = None,
    ) -> None:
        super().__init__(reason.value)
        self.not_probed = NotProbed(reason=reason, estimate=estimate, limit=limit)


def _deadline() -> float:
    """When the read of one local source must have ended, on the monotonic clock."""
    return monotonic() + _LOCAL_SECONDS


def _left(deadline: float) -> float:
    """Seconds left before *deadline*; refuses the source when none is left."""
    left = deadline - monotonic()
    if left <= 0:
        raise _Refused(NotProbedReason.timed_out)
    return left


# Seconds between two interrupts after the deadline: DuckDB drops an interrupt
# that comes while no statement runs, so it is sent again until the read ends.
_INTERRUPT_AGAIN = 0.2


def _interrupting(
    con: duckdb.DuckDBPyConnection, deadline: float, done: threading.Event
) -> None:
    """Interrupt *con* from *deadline* on, again and again, until *done* is set."""
    wait = deadline - monotonic()
    while not done.wait(max(wait, 0)):
        con.interrupt()
        wait = _INTERRUPT_AGAIN


@contextmanager
def _connected(
    database: str, deadline: float, **more: Any
) -> Generator[duckdb.DuckDBPyConnection]:
    """A connection to *database* that is closed, and leaves nothing, on the way out.

    DuckDB spills what does not fit in memory beside the file it opened, which
    would write next to the data source: it is given a folder of its own. A
    statement running at *deadline* or after it is interrupted, and the source is
    refused as ``timed_out``, so the command comes back from any source.
    """
    _left(deadline)
    with tempfile.TemporaryDirectory() as spill:
        con = duckdb.connect(
            database, config={**_DUCKDB_CONFIG, "temp_directory": spill}, **more
        )
        done = threading.Event()
        watch = threading.Thread(
            target=_interrupting, args=(con, deadline, done), daemon=True
        )
        try:
            watch.start()
            yield con
        except duckdb.InterruptException:
            raise _Refused(NotProbedReason.timed_out) from None
        finally:
            # Joined before the close: no interrupt reaches a closed connection.
            done.set()
            if watch.is_alive():
                watch.join()
            con.close()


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
        return ColumnProfile(name=_text(name), nulls=int(row[0]) if row else 0)
    is_number = declared in _NUMBERS
    quartiles = (
        f", quantile_cont({column}::DOUBLE, {_QUARTILES})" if is_number else ", NULL"
    )
    # A text may hold numbers ("N/A" among them): how many of its values read as one.
    as_numbers = (
        f", count(TRY_CAST({column} AS DOUBLE)), count({column})"
        if declared == "VARCHAR"
        else ", 0, 0"
    )
    row = con.execute(
        f"SELECT count(*) - count({column}), count(DISTINCT {column}), "
        f"min({column}), max({column}){quartiles}{as_numbers} FROM {table}"
    ).fetchone()
    assert row is not None
    nulls, distinct, low, high, spread, numbers, held = row

    def listed() -> list[object]:
        found = con.execute(
            f"SELECT DISTINCT {column} FROM {table} WHERE {column} IS NOT NULL "
            f"ORDER BY {column}"
        ).fetchall()
        return [raw for (raw,) in found]

    gathered = _Gathered(
        int(nulls), int(distinct), low, high, spread, is_number, numbers, held
    )
    return _profile_of(name, gathered, listed)


class _Gathered(NamedTuple):
    """The figures read of one column that orders, before the rules of the record."""

    nulls: int
    distinct: int
    low: object
    high: object
    # The three quartiles of a number, as read; anything else is no quartiles.
    spread: object
    is_number: bool
    # Of a text: how many of its values read as a number, and how many are not null.
    numbers: int
    held: int


def _profile_of(
    name: str, gathered: _Gathered, listed: Callable[[], list[object] | None]
) -> ColumnProfile:
    """The column as the record holds it: the one place of the rules of ADR-0094 3.

    *listed* reads the values of the column, and is called only when the column
    may list them.
    """
    g = gathered
    holds_numbers = g.is_number or (
        g.held > 0 and g.numbers >= NUMERIC_TEXT_SHARE * g.held
    )
    values: list[Scalar] | None = None
    # A number lists none of its values, however few: a table of one row per
    # group would otherwise show the figure of each group (ADR-0094 3).
    if not holds_numbers and g.distinct <= MAX_LISTED_VALUES:
        raw = listed()
        if raw is not None:
            values = [v for item in raw if (v := _scalar(item)) is not None]
    return ColumnProfile(
        name=_text(name),
        min=_scalar(g.low),
        max=_scalar(g.high),
        nulls=g.nulls,
        distinct=g.distinct,
        values=values,
        quartiles=_finite_quartiles(g.spread) if g.is_number else None,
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
    try:
        path = (root / written).resolve()
    # A loop of links: Path.resolve raises RuntimeError for one before 3.13.
    except RuntimeError as error:
        raise _Refused(NotProbedReason.unreadable) from error
    if from_catalog:
        inside = root.resolve()
        if not path.is_relative_to(inside):
            raise _Refused(NotProbedReason.outside_project)
        # Judged below the root only: the project itself may sit under a hidden folder.
        if any(part.startswith(".") for part in path.relative_to(inside).parts):
            raise _Refused(NotProbedReason.hidden_file)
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
    source: Mapping[str, Any],
    connection: Mapping[str, Any],
    root: Path,
    config: ProbeConfig,
) -> tuple[int, list[ColumnProfile]]:
    path = _local_path(source, connection, root)
    # Read-only, so no statement can change the file (ADR-0094 4).
    with _connected(str(path), _deadline(), read_only=True) as con:
        # Without external access, a view in the file cannot reach a URL or
        # another file.
        con.execute("SET enable_external_access = false")
        table = _quote(str(connection["table"]))
        schema = connection.get("schema")
        if isinstance(schema, str) and schema:
            table = f"{_quote(schema)}.{table}"
        return _profile(con, table)


# -- CSV --------------------------------------------------------------------


def _is_csv(source: Mapping[str, Any], connection: Mapping[str, Any]) -> bool:
    return source.get("type") == "csv" and isinstance(connection.get("file_path"), str)


# Characters copied at a time from a file in another encoding: the deadline is
# looked at between two of them.
_COPY_CHUNK = 1 << 20


@contextmanager
def _readable_by_duckdb(
    path: Path, encoding: str, deadline: float
) -> Generator[tuple[Path, str]]:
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
            while chunk := source.read(_COPY_CHUNK):
                _left(deadline)
                target.write(chunk)
        yield Path(copy), "utf-8"
    finally:
        os.unlink(copy)


def _read_csv(
    source: Mapping[str, Any],
    connection: Mapping[str, Any],
    root: Path,
    config: ProbeConfig,
) -> tuple[int, list[ColumnProfile]]:
    path = _local_path(source, connection, root)
    if path.suffix.lower() not in _CSV_SUFFIXES:
        raise _Refused(NotProbedReason.not_a_data_file)
    encoding = connection.get("encoding", "utf-8")
    delimiter = connection.get("delimiter", ",")
    if not isinstance(encoding, str) or not isinstance(delimiter, str):
        raise _Refused(NotProbedReason.unsupported)
    deadline = _deadline()
    with _readable_by_duckdb(path, encoding, deadline) as (readable, duckdb_encoding):
        with _connected(":memory:", deadline) as con:
            # The path and the delimiter are arguments, never part of a statement.
            con.read_csv(
                str(readable),
                delimiter=delimiter,
                encoding=duckdb_encoding,
            ).create_view(_CSV_VIEW)
            return _profile(con, _quote(_CSV_VIEW))


# -- BigQuery ---------------------------------------------------------------

# Seconds a call of bq may take. The schema and the dry run are quick; the query
# reads the table.
_BQ_QUICK = 120
_BQ_QUERY = BIGQUERY_READ_SECONDS
# The names BigQuery gives its projects, datasets and tables. A name of any other
# shape is not sent: it is placed in a statement and in an argument of bq.
_BQ_PROJECT = re.compile(r"(?:[a-z0-9][a-z0-9.-]*:)?[a-z][a-z0-9-]*[a-z0-9]")
_BQ_DATASET = re.compile(r"[A-Za-z0-9_]+")
_BQ_TABLE = re.compile(r"\w[\w\- ]*")
_BQ_NUMBERS = frozenset(
    "INTEGER INT64 FLOAT FLOAT64 NUMERIC BIGNUMERIC DECIMAL BIGDECIMAL".split()
)
_BQ_ORDERED = _BQ_NUMBERS | {
    "STRING",
    "BOOLEAN",
    "BOOL",
    "DATE",
    "DATETIME",
    "TIME",
    "TIMESTAMP",
}
# The estimate is used only when the bytes cannot be more than it says.
_BQ_ACCURATE = frozenset({"PRECISE", "UPPER_BOUND"})


def _is_bigquery(source: Mapping[str, Any], connection: Mapping[str, Any]) -> bool:
    provider = connection.get("provider")
    return isinstance(provider, str) and provider.lower() == "bigquery"


def _run_bq(args: list[str], timeout: float) -> str:
    """What ``bq`` prints for *args*, as JSON. Raises on any failure.

    The analyst's ``bq`` holds the credentials and the project the job runs in;
    nothing of them passes through here. Its error text names what it failed on,
    and the caller drops it.
    """
    bq = shutil.which("bq")
    if bq is None:
        raise FileNotFoundError("bq")
    done = subprocess.run(
        [bq, "--headless", "--quiet", "--format=json", *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )
    return done.stdout


def _bq_table(connection: Mapping[str, Any]) -> tuple[str, str, str]:
    names = (
        (connection.get("project_id"), _BQ_PROJECT),
        (connection.get("dataset"), _BQ_DATASET),
        (connection.get("table"), _BQ_TABLE),
    )
    if not all(isinstance(n, str) and shape.fullmatch(n) for n, shape in names):
        raise _Refused(NotProbedReason.unsupported)
    project, dataset, table = (str(n) for n, _ in names)
    return project, dataset, table


def _bq_quote(name: str) -> str:
    return "`" + name.replace("\\", "\\\\").replace("`", "\\`") + "`"


def _bq_fields(shown: object) -> list[tuple[str, str, str]]:
    if not isinstance(shown, list) or not shown:
        raise ValueError("schema")
    fields = []
    for field in shown:
        if not isinstance(field, dict):
            raise ValueError("schema")
        name, kind = field.get("name"), field.get("type")
        if not isinstance(name, str) or not isinstance(kind, str):
            raise ValueError("schema")
        fields.append((name, kind.upper(), str(field.get("mode", "NULLABLE")).upper()))
    return fields


def _bq_column(column: str, kind: str, mode: str) -> str:
    """The figures of one column, from that column alone (ADR-0094 3)."""
    if mode == "REPEATED":
        # BigQuery holds no NULL array: an empty one stands for it.
        return "STRUCT(0 AS nulls)"
    if kind not in _BQ_ORDERED:
        return f"STRUCT(COUNTIF({column} IS NULL) AS nulls)"
    is_number = kind in _BQ_NUMBERS
    spread = f"APPROX_QUANTILES(CAST({column} AS FLOAT64), 4)" if is_number else "NULL"
    numbers = (
        f"COUNTIF(SAFE_CAST({column} AS FLOAT64) IS NOT NULL)"
        if kind == "STRING"
        else "0"
    )
    held = f"COUNT({column})" if kind == "STRING" else "0"
    # The values of a number never leave BigQuery, nor those of a text of numbers.
    # A second guard: what the answer may list is decided by _profile_of.
    listed = "NULL"
    if not is_number:
        as_text = (
            f" AND (COUNT({column}) = 0 OR COUNTIF(SAFE_CAST({column} AS FLOAT64) "
            f"IS NOT NULL) < {NUMERIC_TEXT_SHARE} * COUNT({column}))"
            if kind == "STRING"
            else ""
        )
        listed = (
            f"IF(COUNT(DISTINCT {column}) <= {MAX_LISTED_VALUES}{as_text}, "
            f"ARRAY_AGG(DISTINCT {column} IGNORE NULLS ORDER BY {column} "
            f"LIMIT {MAX_LISTED_VALUES}), NULL)"
        )
    return (
        f"STRUCT(COUNTIF({column} IS NULL) AS nulls, "
        f"COUNT(DISTINCT {column}) AS distinct_values, MIN({column}) AS low, "
        f"MAX({column}) AS high, {spread} AS spread, {numbers} AS numbers, "
        f"{held} AS held, {listed} AS listed)"
    )


def _bq_sql(table: str, fields: list[tuple[str, str, str]]) -> str:
    """One SELECT for every figure of *table*, so its dry run is its whole cost."""
    columns = ",\n".join(
        f"  -- c{i}\n  {_bq_column(_bq_quote(name), kind, mode)} AS c{i}"
        for i, (name, kind, mode) in enumerate(fields)
    )
    return (
        "SELECT TO_JSON_STRING(t) AS probe FROM (\n"
        f"SELECT COUNT(*) AS n,\n{columns}\nFROM {table}\n) AS t"
    )


def _bq_estimate(sql: str) -> int:
    """The bytes the dry run of *sql* says it reads. Raises when it says nothing sure."""
    job = json.loads(
        _run_bq(["query", "--use_legacy_sql=false", "--dry_run", sql], _BQ_QUICK)
    )
    query = job["statistics"]["query"]
    if query.get("totalBytesProcessedAccuracy", "PRECISE") not in _BQ_ACCURATE:
        raise ValueError("estimate")
    estimate = int(query["totalBytesProcessed"])
    if estimate < 0:
        raise ValueError("estimate")
    return estimate


def _bq_profile(
    fields: list[tuple[str, str, str]], answer: object
) -> tuple[int, list[ColumnProfile]]:
    if not isinstance(answer, list) or len(answer) != 1:
        raise ValueError("answer")
    row = json.loads(answer[0]["probe"])
    rows = _bq_number(row["n"])
    if isinstance(rows, bool) or not isinstance(rows, int):
        raise ValueError("answer")
    return rows, [
        _bq_column_profile(name, kind, mode, row[f"c{i}"])
        for i, (name, kind, mode) in enumerate(fields)
    ]


def _bq_column_profile(
    name: str, kind: str, mode: str, figures: dict[str, Any]
) -> ColumnProfile:
    nulls = int(figures["nulls"])
    if mode == "REPEATED" or kind not in _BQ_ORDERED:
        return ColumnProfile(name=_text(name), nulls=nulls)
    is_number = kind in _BQ_NUMBERS
    spread = figures.get("spread")
    low, high = figures.get("low"), figures.get("high")
    if is_number:
        low, high = _bq_number(low), _bq_number(high)
    gathered = _Gathered(
        nulls,
        int(figures["distinct_values"]),
        low,
        high,
        [_bq_float(q) for q in spread[1:4]]
        if isinstance(spread, list) and len(spread) == 5
        else None,
        is_number,
        int(figures["numbers"]),
        int(figures["held"]),
    )
    listed = figures.get("listed")
    return _profile_of(
        name, gathered, lambda: listed if isinstance(listed, list) else None
    )


def _bq_number(value: object) -> object:
    """A number as TO_JSON_STRING wrote it, read back as a number.

    It writes a FLOAT64 of 1.0 as 1, and a NUMERIC with a fraction or an
    integer beyond 2**53 as a quoted text.
    """
    if isinstance(value, bool) or not isinstance(value, str):
        return value
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value


def _bq_float(value: object) -> object:
    number = _bq_number(value)
    if isinstance(number, int) and not isinstance(number, bool):
        return float(number)
    return number


def _read_bigquery(
    source: Mapping[str, Any],
    connection: Mapping[str, Any],
    root: Path,
    config: ProbeConfig,
) -> tuple[int, list[ColumnProfile]]:
    """Read *connection*'s table only when the estimate of its query is below *limit*."""
    project, dataset, table = _bq_table(connection)
    # Judged before bq is called at all: not even the schema of a project the
    # analyst did not list is asked for.
    if project not in config.bigquery_projects:
        raise _Refused(NotProbedReason.project_not_listed)
    limit = config.max_bytes_processed
    try:
        fields = _bq_fields(
            json.loads(
                _run_bq(["show", "--schema", f"{project}:{dataset}.{table}"], _BQ_QUICK)
            )
        )
        sql = _bq_sql(_bq_quote(f"{project}.{dataset}.{table}"), fields)
        estimate = _bq_estimate(sql)
    except Exception:  # noqa: BLE001 - bq's message names the table and the project
        raise _Refused(NotProbedReason.no_estimate) from None
    if estimate >= limit:
        raise _Refused(NotProbedReason.over_limit, estimate=estimate, limit=limit)
    # BigQuery refuses the job too if it would bill more than the limit.
    try:
        answer = _run_bq(
            ["query", "--use_legacy_sql=false", f"--maximum_bytes_billed={limit}", sql],
            _BQ_QUERY,
        )
    except subprocess.TimeoutExpired:
        raise _Refused(NotProbedReason.timed_out) from None
    return _bq_profile(fields, json.loads(answer))


# One row per kind of source: whether the connection is of that kind, and how to
# read it. A new kind of source is a new row.
_Read = Callable[
    [Mapping[str, Any], Mapping[str, Any], Path, ProbeConfig],
    tuple[int, list[ColumnProfile]],
]
_READERS: tuple[
    tuple[Callable[[Mapping[str, Any], Mapping[str, Any]], bool], _Read], ...
] = (
    (_is_csv, _read_csv),
    (_is_duckdb, _read_duckdb),
    (_is_bigquery, _read_bigquery),
)


def _local_path(
    source: Mapping[str, Any], connection: Mapping[str, Any], root: Path
) -> Path:
    """The file of the project a CSV or DuckDB source reads; refused otherwise.

    A URL or a remote database (``md:``) is no file below *root*.
    """
    if _is_csv(source, connection):
        return _local_file(connection.get("file_path"), root)
    if _is_duckdb(source, connection):
        return _duckdb_path(connection, root)
    raise _Refused(NotProbedReason.unsupported)


def is_local_source(source: Mapping[str, Any], root: Path) -> bool:
    """Whether *source* reads a file of the project, which costs nothing to read.

    It is the file ``probe_source`` would read. The run again of layer D reads
    only such sources (Epic 41, US-1 AC 6).
    """
    connection = source.get("connection")
    if not isinstance(connection, Mapping):
        return False
    try:
        _local_path(source, connection, root)
    # ValueError: a path with a NUL character, which no file has.
    except (_Refused, OSError, ValueError):
        return False
    return True


def probe_source(
    source_id: str,
    source: Mapping[str, Any],
    root: Path,
    *,
    config: ProbeConfig = ProbeConfig(),  # noqa: B008 - frozen, so one shared default is safe
) -> SourceProbe:
    """Describe the columns of *source*, a catalog source as it is on file.

    *root* is what a relative path is read from (the folder that holds
    ``.insight``). *config* says what of a costly source may be read; a local
    source reads none of it. Raises nothing: a source that cannot be read comes back
    with its reason, and the text of the driver's error is dropped.
    """
    connection = source.get("connection")
    if not isinstance(connection, Mapping):
        return _not_probed(source_id, NotProbedReason.unsupported)
    for is_kind, read in _READERS:
        if not is_kind(source, connection):
            continue
        try:
            rows, columns = read(source, connection, root, config)
        except _Refused as refused:
            return SourceProbe(source_id=source_id, not_probed=refused.not_probed)
        except Exception:  # noqa: BLE001 - a driver's message holds the path it failed on
            return _not_probed(source_id, NotProbedReason.unreadable)
        return SourceProbe(source_id=source_id, rows=rows, columns=columns)
    return _not_probed(source_id, NotProbedReason.unsupported)


def _not_probed(source_id: str, reason: NotProbedReason) -> SourceProbe:
    return SourceProbe(source_id=source_id, not_probed=NotProbed(reason=reason))
