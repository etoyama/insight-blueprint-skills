"""A costly source is read only when its estimate is below the limit (Epic 40, Story 40.3).

ADR-0094 5・6 and ADR-0098. Test list:
1 a source whose estimate is at or above the limit is sent no query that reads it;
2 a source whose estimate cannot be had is sent no query that reads it;
3 with no limit in the config, no costly source is read;
4 below the limit, the one query that was estimated is the one that runs, and
  BigQuery is told the limit as well;
5 no output, no record and no reason names the connection, and the text of a
  failure is dropped;
6 nothing is written to the source: only reads of its schema and SELECTs;
7 the figures follow the same rules as a local source (one column alone, no
  values of a number);
8 the config gives the limit, and the command passes it to the probe.

``bq`` is replaced here: no test reaches the network.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from pydantic import ValidationError
from ruamel.yaml import YAML

from insight_blueprint.models.precheck import NotProbed, NotProbedReason
from skills._shared import design_precheck, source_probe
from skills._shared.config_loader import load_probe_config
from skills._shared.models import ProbeConfig
from skills._shared.source_probe import probe_source

PROJECT = "secret-project-9"
DATASET = "hidden_dataset"
TABLE = "private_table"
LIMIT = 10_000_000

SCHEMA = [
    {"name": "amount", "type": "INTEGER", "mode": "NULLABLE"},
    {"name": "ward", "type": "STRING", "mode": "NULLABLE"},
    {"name": "code", "type": "STRING", "mode": "NULLABLE"},
    {"name": "day", "type": "DATE", "mode": "NULLABLE"},
    {"name": "tags", "type": "INTEGER", "mode": "REPEATED"},
    {"name": "shape", "type": "GEOGRAPHY", "mode": "NULLABLE"},
]

# What the one query returns: the row the SELECT builds, as TO_JSON_STRING writes it.
RESULT = {
    "n": 4,
    "c0": {
        "nulls": 1,
        "distinct_values": 3,
        "low": 10,
        "high": 30,
        # TO_JSON_STRING writes a FLOAT64 of 15.0 as 15.
        "spread": [10, 15, 20, 25, 30],
        "numbers": 0,
        "held": 0,
        "listed": None,
    },
    "c1": {
        "nulls": 0,
        "distinct_values": 3,
        "low": "east",
        "high": "south",
        "spread": None,
        "numbers": 0,
        "held": 4,
        "listed": ["east", "north", "south"],
    },
    "c2": {
        "nulls": 0,
        "distinct_values": 2,
        "low": "1",
        "high": "2",
        "spread": None,
        "numbers": 4,
        "held": 4,
        # Listed by a BigQuery that did not apply the rule: the probe drops it.
        "listed": ["1", "2"],
    },
    "c3": {
        "nulls": 1,
        "distinct_values": 3,
        "low": "2024-04-01",
        "high": "2024-04-04",
        "spread": None,
        "numbers": 0,
        "held": 0,
        "listed": ["2024-04-01", "2024-04-02", "2024-04-04"],
    },
    "c4": {"nulls": 0},
    "c5": {"nulls": 2},
}


def _dry_run(estimate: int | None, accuracy: str | None = "PRECISE") -> str:
    query: dict = {"statementType": "SELECT"}
    if estimate is not None:
        query["totalBytesProcessed"] = str(estimate)
    if accuracy is not None:
        query["totalBytesProcessedAccuracy"] = accuracy
    return json.dumps({"statistics": {"query": query}, "status": {"state": "DONE"}})


class FakeBq:
    """Stands for the ``bq`` the analyst's environment holds."""

    def __init__(
        self,
        *,
        estimate: int | None = 1_000,
        accuracy: str | None = "PRECISE",
        schema: object = SCHEMA,
        result: object = RESULT,
        fail: str | None = None,
        dry_output: str | None = None,
    ) -> None:
        self.calls: list[list[str]] = []
        self.estimate = estimate
        self.accuracy = accuracy
        self.schema = schema
        self.result = result
        self.fail = fail
        self.dry_output = dry_output

    def __call__(self, args: list[str], timeout: float) -> str:
        self.calls.append(list(args))
        step = self._step(args)
        if step == self.fail:
            # A real failure quotes what it failed on, and may quote a key.
            raise subprocess.CalledProcessError(
                1,
                ["bq", *args],
                output=f"{PROJECT}:{DATASET}.{TABLE} access_token=ya29.SECRET",
                stderr=f"BigQuery error in {PROJECT}: ya29.SECRET",
            )
        if step == "show":
            return json.dumps(self.schema)
        if step == "dry_run":
            if self.dry_output is not None:
                return self.dry_output
            return _dry_run(self.estimate, self.accuracy)
        return json.dumps([{"probe": json.dumps(self.result)}])

    @staticmethod
    def _step(args: list[str]) -> str:
        if args[0] == "show":
            return "show"
        return "dry_run" if "--dry_run" in args else "query"

    @property
    def reads(self) -> list[list[str]]:
        """The calls that read the data: queries that are not dry runs."""
        return [c for c in self.calls if self._step(c) == "query"]


def _bigquery(**more: object) -> dict:
    connection = {
        "provider": "bigquery",
        "project_id": PROJECT,
        "dataset": DATASET,
        "table": TABLE,
        **more,
    }
    return {"id": "bq", "type": "sql", "connection": connection}


@pytest.fixture
def bq(monkeypatch: pytest.MonkeyPatch) -> FakeBq:
    fake = FakeBq()
    monkeypatch.setattr(source_probe, "_run_bq", fake)
    return fake


def _with(monkeypatch: pytest.MonkeyPatch, **kwargs: object) -> FakeBq:
    fake = FakeBq(**kwargs)  # type: ignore[arg-type]
    monkeypatch.setattr(source_probe, "_run_bq", fake)
    return fake


def _probe(tmp_path: Path, limit: int = LIMIT, **more: object):
    return probe_source("bq", _bigquery(**more), tmp_path, config=_listed(limit))


def _listed(limit: int = 0, *projects: str) -> ProbeConfig:
    """A config that lists PROJECT, or *projects* when given."""
    return ProbeConfig(
        max_bytes_processed=limit, bigquery_projects=frozenset(projects or {PROJECT})
    )


def _column(probe, name: str):
    assert probe.columns is not None, probe
    return next(c for c in probe.columns if c.name == name)


class TestOverTheLimitNothingIsRead:
    def test_an_estimate_at_the_limit_is_not_read(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        fake = _with(monkeypatch, estimate=LIMIT)
        probe = _probe(tmp_path)
        assert fake.reads == []
        assert probe.not_probed == NotProbed(
            reason=NotProbedReason.over_limit, estimate=LIMIT, limit=LIMIT
        )

    def test_an_estimate_above_the_limit_is_not_read(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        fake = _with(monkeypatch, estimate=LIMIT + 1)
        probe = _probe(tmp_path)
        assert fake.reads == []
        assert probe.not_probed is not None
        assert probe.not_probed.reason is NotProbedReason.over_limit
        assert (probe.not_probed.estimate, probe.not_probed.limit) == (LIMIT + 1, LIMIT)

    def test_with_no_limit_given_nothing_is_read(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        fake = _with(monkeypatch, estimate=0)
        probe = probe_source("bq", _bigquery(), tmp_path, config=_listed())
        assert fake.reads == []
        assert probe.not_probed is not None
        assert probe.not_probed.reason is NotProbedReason.over_limit
        assert probe.not_probed.limit == 0


class TestWithoutAnEstimateNothingIsRead:
    @pytest.mark.parametrize("step", ["show", "dry_run"])
    def test_a_step_before_the_estimate_that_fails_reads_nothing(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, step: str
    ) -> None:
        fake = _with(monkeypatch, fail=step)
        probe = _probe(tmp_path)
        assert fake.reads == []
        assert probe.not_probed == NotProbed(reason=NotProbedReason.no_estimate)

    def test_a_dry_run_that_gives_no_bytes_reads_nothing(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        fake = _with(monkeypatch, estimate=None)
        probe = _probe(tmp_path)
        assert fake.reads == []
        assert probe.not_probed == NotProbed(reason=NotProbedReason.no_estimate)

    def test_an_estimate_that_is_only_a_lower_bound_reads_nothing(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        fake = _with(monkeypatch, accuracy="LOWER_BOUND")
        assert _probe(tmp_path).not_probed == NotProbed(
            reason=NotProbedReason.no_estimate
        )
        assert fake.reads == []

    @pytest.mark.parametrize("accuracy", ["UPPER_BOUND", None])
    def test_an_upper_bound_or_a_precise_estimate_is_used(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, accuracy: str | None
    ) -> None:
        fake = _with(monkeypatch, accuracy=accuracy)
        assert _probe(tmp_path).rows == 4
        assert len(fake.reads) == 1

    @pytest.mark.parametrize("output", ["not json", "[]", '{"statistics": 1}'])
    def test_a_dry_run_whose_answer_does_not_parse_reads_nothing(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, output: str
    ) -> None:
        fake = _with(monkeypatch, dry_output=output)
        assert _probe(tmp_path).not_probed == NotProbed(
            reason=NotProbedReason.no_estimate
        )
        assert fake.reads == []

    def test_without_bq_on_the_path_nothing_is_read(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setattr(source_probe.shutil, "which", lambda name: None)
        probe = _probe(tmp_path)
        assert probe.not_probed == NotProbed(reason=NotProbedReason.no_estimate)

    def test_a_schema_that_does_not_parse_reads_nothing(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        fake = _with(monkeypatch, schema={"not": "a list"})
        assert _probe(tmp_path).not_probed == NotProbed(
            reason=NotProbedReason.no_estimate
        )
        assert fake.reads == []


class TestBelowTheLimitTheEstimatedQueryRuns:
    def test_the_query_that_runs_is_the_one_that_was_estimated(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        _probe(tmp_path)
        dry = [c for c in bq.calls if "--dry_run" in c]
        assert len(dry) == 1 and len(bq.reads) == 1
        assert dry[0][-1] == bq.reads[0][-1]

    def test_bigquery_is_told_the_limit_too(self, bq: FakeBq, tmp_path: Path) -> None:
        _probe(tmp_path)
        assert f"--maximum_bytes_billed={LIMIT}" in bq.reads[0]

    def test_one_query_reads_the_source(self, bq: FakeBq, tmp_path: Path) -> None:
        _probe(tmp_path)
        assert len(bq.reads) == 1

    def test_a_failure_of_the_query_is_unreadable(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        _with(monkeypatch, fail="query")
        assert _probe(tmp_path).not_probed == NotProbed(
            reason=NotProbedReason.unreadable
        )

    @pytest.mark.parametrize("result", [[], "text", {"n": "four"}, {"n": True}])
    def test_an_answer_that_does_not_parse_is_unreadable(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, result: object
    ) -> None:
        _with(monkeypatch, result=result)
        assert _probe(tmp_path).not_probed == NotProbed(
            reason=NotProbedReason.unreadable
        )


class TestTheFiguresFollowTheRulesOfALocalSource:
    def test_the_rows_are_counted(self, bq: FakeBq, tmp_path: Path) -> None:
        assert _probe(tmp_path).rows == 4

    def test_a_number_has_a_range_and_quartiles_and_lists_no_values(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        amount = _column(_probe(tmp_path), "amount")
        assert (amount.min, amount.max, amount.nulls, amount.distinct) == (10, 30, 1, 3)
        assert amount.quartiles == (15.0, 20.0, 25.0)
        assert amount.values is None

    def test_a_text_with_few_values_lists_them(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        assert _column(_probe(tmp_path), "ward").values == ["east", "north", "south"]

    def test_a_text_that_holds_numbers_lists_no_values(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        assert _column(_probe(tmp_path), "code").values is None

    def test_a_date_lists_its_values(self, bq: FakeBq, tmp_path: Path) -> None:
        day = _column(_probe(tmp_path), "day")
        assert day.values == ["2024-04-01", "2024-04-02", "2024-04-04"]
        assert day.quartiles is None

    def test_a_repeated_or_unordered_column_has_empty_values_only(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        probe = _probe(tmp_path)
        for name, nulls in (("tags", 0), ("shape", 2)):
            column = _column(probe, name)
            assert (column.nulls, column.distinct, column.min, column.values) == (
                nulls,
                None,
                None,
                None,
            )

    def test_more_values_than_are_listed_are_dropped(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        many = json.loads(json.dumps(RESULT))
        many["c1"]["distinct_values"] = 13
        many["c1"]["listed"] = [f"w{i:02}" for i in range(12)]
        _with(monkeypatch, result=many)
        assert _column(_probe(tmp_path), "ward").values is None

    def test_the_query_groups_nothing_and_joins_nothing(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        _probe(tmp_path)
        sql = bq.reads[0][-1].upper()
        for word in ("GROUP BY", " JOIN ", " OVER", "WHERE"):
            assert word not in sql

    def test_every_aggregate_of_a_column_names_that_column_alone(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        _probe(tmp_path)
        sql = bq.reads[0][-1]
        for i, field in enumerate(SCHEMA):
            start = sql.index("STRUCT(", sql.index(f"-- c{i}"))
            end = sql.index(f" AS c{i}", start)
            part = sql[start:end]
            others = {f["name"] for f in SCHEMA} - {field["name"]}
            assert not any(f"`{o}`" in part for o in others), part


class TestNothingIsWrittenToTheSource:
    def test_only_the_schema_is_shown_and_selects_are_sent(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        _probe(tmp_path)
        assert {c[0] for c in bq.calls} == {"show", "query"}
        for call in bq.calls:
            if call[0] == "query":
                assert call[-1].lstrip().upper().startswith("SELECT")
                assert not any(
                    a.startswith(("--destination", "--replace", "--append"))
                    for a in call
                )

    def test_the_query_holds_no_statement_that_changes_data(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        _probe(tmp_path)
        sql = bq.reads[0][-1].upper()
        for word in ("INSERT", "UPDATE ", "DELETE", "MERGE", "CREATE", "DROP", ";"):
            assert word not in sql


class TestTheConnectionDoesNotLeak:
    @pytest.mark.parametrize("step", ["show", "dry_run", "query", None])
    def test_no_record_names_the_connection_or_a_key(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, step: str | None
    ) -> None:
        _with(monkeypatch, fail=step)
        shown = _probe(tmp_path).model_dump_json()
        for secret in (PROJECT, DATASET, TABLE, "ya29", "SECRET"):
            assert secret not in shown

    def test_over_the_limit_the_record_holds_numbers_only(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        _with(monkeypatch, estimate=LIMIT * 2)
        dumped = _probe(tmp_path).model_dump(mode="json", exclude_none=True)
        assert dumped == {
            "source_id": "bq",
            "not_probed": {
                "reason": "over_limit",
                "estimate": LIMIT * 2,
                "limit": LIMIT,
            },
        }

    def test_a_failure_logs_nothing(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        _with(monkeypatch, fail="query")
        _probe(tmp_path)
        out = capsys.readouterr()
        for secret in (PROJECT, "ya29"):
            assert secret not in out.out + out.err + caplog.text


class TestTheConnectionNamesATable:
    @pytest.mark.parametrize(
        "bad",
        [
            {"project_id": "-oops"},
            {"dataset": "a.b"},
            {"table": "t`; DROP TABLE x"},
            {"project_id": None},
            {"dataset": 3},
        ],
    )
    def test_a_name_that_is_not_of_a_table_is_unsupported(
        self, bq: FakeBq, tmp_path: Path, bad: dict
    ) -> None:
        probe = _probe(tmp_path, **bad)
        assert probe.not_probed == NotProbed(reason=NotProbedReason.unsupported)
        assert bq.calls == []

    def test_the_table_is_shown_by_its_full_name(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        _probe(tmp_path)
        assert bq.calls[0] == ["show", "--schema", f"{PROJECT}:{DATASET}.{TABLE}"]

    def test_a_column_name_with_a_backtick_stays_a_name(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        schema = [{"name": "a`b", "type": "STRING", "mode": "NULLABLE"}]
        result = {"n": 1, "c0": dict(RESULT["c1"])}
        fake = _with(monkeypatch, schema=schema, result=result)
        _probe(tmp_path)
        assert "`a\\`b`" in fake.reads[0][-1]

    def test_the_provider_is_read_in_any_case(self, bq: FakeBq, tmp_path: Path) -> None:
        assert _probe(tmp_path, provider="BigQuery").rows == 4


class TestTheNotProbedRecord:
    def test_over_the_limit_holds_the_estimate_and_the_limit(self) -> None:
        with pytest.raises(ValidationError):
            NotProbed(reason=NotProbedReason.over_limit)

    def test_an_estimate_below_the_limit_is_not_over_it(self) -> None:
        with pytest.raises(ValidationError):
            NotProbed(reason=NotProbedReason.over_limit, estimate=1, limit=2)

    def test_another_reason_holds_no_estimate(self) -> None:
        with pytest.raises(ValidationError):
            NotProbed(reason=NotProbedReason.unreadable, estimate=1, limit=0)

    def test_a_negative_figure_is_refused(self) -> None:
        with pytest.raises(ValidationError):
            NotProbed(reason=NotProbedReason.over_limit, estimate=-1, limit=-2)


def _config(path: Path, data: object) -> Path:
    with path.open("w", encoding="utf-8") as f:
        YAML().dump(data, f)
    return path


class TestTheLimitComesFromTheConfig:
    def test_no_file_is_a_limit_of_zero(self, tmp_path: Path) -> None:
        assert load_probe_config(tmp_path / "config.yaml") == ProbeConfig()

    def test_no_section_is_a_limit_of_zero(self, tmp_path: Path) -> None:
        path = _config(tmp_path / "config.yaml", {"schema_version": 1})
        assert load_probe_config(path) == ProbeConfig()

    def test_the_bytes_written_are_the_limit(self, tmp_path: Path) -> None:
        path = _config(
            tmp_path / "config.yaml", {"probe": {"max_bytes_processed": 1_000_000_000}}
        )
        assert load_probe_config(path).max_bytes_processed == 1_000_000_000

    @pytest.mark.parametrize("bad", [-1, "1GB", True, 1.5, None])
    def test_a_limit_that_is_not_a_count_of_bytes_is_refused(
        self, tmp_path: Path, bad: object
    ) -> None:
        path = _config(
            tmp_path / "config.yaml", {"probe": {"max_bytes_processed": bad}}
        )
        with pytest.raises(ValueError, match="max_bytes_processed"):
            load_probe_config(path)


class TestTheCommandPassesTheLimit:
    def test_the_limit_of_the_config_reaches_the_probe(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        base = tmp_path / "ws"
        (base / "designs").mkdir(parents=True)
        (base / "catalog" / "sources").mkdir(parents=True)
        _config(
            base / "config.yaml",
            {"probe": {"max_bytes_processed": 1234, "bigquery_projects": ["p-1"]}},
        )
        seen: list[ProbeConfig] = []

        def probe(source_id, source, root, *, config):
            seen.append(config)
            return source_probe._not_probed(source_id, NotProbedReason.unsupported)

        monkeypatch.setattr(design_precheck, "probe_source", probe)
        monkeypatch.setattr(design_precheck, "_source_ids", lambda d, b: ["s"])
        monkeypatch.setattr(design_precheck, "_catalog_source", lambda s, b: {"id": s})
        design_precheck.record_probe("D1", base)
        assert seen == [ProbeConfig(1234, frozenset({"p-1"}))]


class TestWhatThePmAskedToHoldInPlace:
    """The PM's three points on Story 40.3 (2026-12-13)."""

    def test_with_no_limit_the_record_says_limit_zero(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        # The page tells "no limit is set" from "over the limit" by limit: 0 alone.
        _with(monkeypatch, estimate=5)
        dumped = probe_source("bq", _bigquery(), tmp_path, config=_listed()).model_dump(
            mode="json", exclude_none=True
        )
        assert dumped["not_probed"] == {
            "reason": "over_limit",
            "estimate": 5,
            "limit": 0,
        }

    def test_an_expired_sign_in_is_no_estimate_and_names_no_account(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        def expired(args: list[str], timeout: float) -> str:
            raise subprocess.CalledProcessError(
                1,
                ["bq", *args],
                output="",
                stderr="invalid_grant: analyst@example.com must run gcloud auth login",
            )

        monkeypatch.setattr(source_probe, "_run_bq", expired)
        probe = _probe(tmp_path)
        assert probe.not_probed == NotProbed(reason=NotProbedReason.no_estimate)
        assert "analyst@example.com" not in probe.model_dump_json()

    def test_without_bq_installed_the_runner_raises_and_the_probe_says_no_estimate(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setattr(source_probe.shutil, "which", lambda name: None)
        with pytest.raises(FileNotFoundError):
            source_probe._run_bq(["show"], 1)
        assert _probe(tmp_path).not_probed == NotProbed(
            reason=NotProbedReason.no_estimate
        )

    def test_bq_is_called_with_a_list_and_no_shell(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: dict = {}

        def run(argv, **kwargs):
            seen["argv"], seen["kwargs"] = argv, kwargs
            return subprocess.CompletedProcess(argv, 0, stdout="[]", stderr="")

        monkeypatch.setattr(source_probe.shutil, "which", lambda name: "/bin/bq")
        monkeypatch.setattr(source_probe.subprocess, "run", run)
        source_probe._run_bq(["show", "--schema", "p:d.t"], 1)
        assert isinstance(seen["argv"], list)
        assert seen["argv"][-3:] == ["show", "--schema", "p:d.t"]
        assert not seen["kwargs"].get("shell", False)
        assert seen["kwargs"]["stdin"] is subprocess.DEVNULL


class TestNumbersAsTheJsonOfBigQueryWritesThem:
    """TO_JSON_STRING writes 1.0 as 1, and a NUMERIC with a fraction as a text."""

    def test_quartiles_of_whole_numbers_are_kept_as_floats(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        assert _column(_probe(tmp_path), "amount").quartiles == (15.0, 20.0, 25.0)

    def test_a_numeric_written_as_a_text_is_a_number(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        schema = [{"name": "price", "type": "NUMERIC", "mode": "NULLABLE"}]
        result = {
            "n": "4",
            "c0": {
                **RESULT["c0"],
                "low": "1.25",
                "high": "99999999999999999999",
                "spread": ["1.25", 2, "2.5", 3, "99999999999999999999"],
            },
        }
        _with(monkeypatch, schema=schema, result=result)
        probe = _probe(tmp_path)
        price = _column(probe, "price")
        assert probe.rows == 4
        assert (price.min, price.max) == (1.25, 99999999999999999999)
        assert price.quartiles == (2.0, 2.5, 3.0)

    def test_a_text_column_keeps_its_values_as_texts(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        _with(monkeypatch)
        code = _column(_probe(tmp_path), "code")
        assert (code.min, code.max) == ("1", "2")


class TestARefusalOfTheConfigNamesTheKeyNotTheValue:
    def test_a_wrong_limit_names_the_key_and_not_the_value(
        self, tmp_path: Path
    ) -> None:
        path = _config(
            tmp_path / "config.yaml", {"probe": {"max_bytes_processed": "abc-9876"}}
        )
        with pytest.raises(ValueError) as refused:
            load_probe_config(path)
        assert "probe.max_bytes_processed" in str(refused.value)
        assert "abc-9876" not in str(refused.value)

    def test_a_config_that_is_not_yaml_quotes_none_of_its_lines(
        self, tmp_path: Path
    ) -> None:
        path = tmp_path / "config.yaml"
        path.write_text("probe:\n  max_bytes_processed: [abc-9876\n", encoding="utf-8")
        with pytest.raises(ValueError) as refused:
            load_probe_config(path)
        assert "config.yaml" in str(refused.value)
        assert "abc-9876" not in str(refused.value)
        assert refused.value.__cause__ is None


class TestOnlyAProjectTheAnalystListedIsRead:
    """The analyst's config, not the catalog, says which projects may be read."""

    def test_with_no_project_listed_bq_is_never_called(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        config = ProbeConfig(max_bytes_processed=LIMIT)
        probe = probe_source("bq", _bigquery(), tmp_path, config=config)
        assert probe.not_probed == NotProbed(reason=NotProbedReason.project_not_listed)
        assert bq.calls == []

    def test_a_project_not_on_the_list_calls_no_show_and_no_dry_run(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        config = _listed(LIMIT, "another-project")
        probe = probe_source("bq", _bigquery(), tmp_path, config=config)
        assert probe.not_probed == NotProbed(reason=NotProbedReason.project_not_listed)
        assert bq.calls == []

    @pytest.mark.parametrize(
        "listed", ["SECRET-PROJECT-9", "secret-project", "secret-project-9 "]
    )
    def test_the_list_is_matched_exactly(
        self, bq: FakeBq, tmp_path: Path, listed: str
    ) -> None:
        probe = probe_source("bq", _bigquery(), tmp_path, config=_listed(LIMIT, listed))
        assert probe.not_probed == NotProbed(reason=NotProbedReason.project_not_listed)
        assert bq.calls == []

    def test_a_listed_project_is_read(self, bq: FakeBq, tmp_path: Path) -> None:
        assert _probe(tmp_path).rows == 4

    def test_a_name_of_the_wrong_shape_is_unsupported_even_if_listed(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        probe = probe_source(
            "bq",
            _bigquery(project_id="-oops"),
            tmp_path,
            config=_listed(LIMIT, "-oops"),
        )
        assert probe.not_probed == NotProbed(reason=NotProbedReason.unsupported)
        assert bq.calls == []

    def test_the_record_does_not_name_the_project(
        self, bq: FakeBq, tmp_path: Path
    ) -> None:
        probe = probe_source(
            "bq", _bigquery(), tmp_path, config=ProbeConfig(max_bytes_processed=LIMIT)
        )
        assert PROJECT not in probe.model_dump_json()


class TestTheListComesFromTheConfig:
    def test_no_list_is_an_empty_list(self, tmp_path: Path) -> None:
        path = _config(tmp_path / "config.yaml", {"probe": {"max_bytes_processed": 1}})
        assert load_probe_config(path).bigquery_projects == frozenset()

    def test_the_projects_written_are_the_list(self, tmp_path: Path) -> None:
        path = _config(
            tmp_path / "config.yaml", {"probe": {"bigquery_projects": ["a-1", "b-2"]}}
        )
        assert load_probe_config(path).bigquery_projects == frozenset({"a-1", "b-2"})

    @pytest.mark.parametrize("bad", ["a-1", [1], [None], {"a": 1}, None])
    def test_a_list_that_is_not_of_names_is_refused_naming_the_key(
        self, tmp_path: Path, bad: object
    ) -> None:
        path = _config(tmp_path / "config.yaml", {"probe": {"bigquery_projects": bad}})
        with pytest.raises(ValueError, match="probe.bigquery_projects") as refused:
            load_probe_config(path)
        assert "a-1" not in str(refused.value)
