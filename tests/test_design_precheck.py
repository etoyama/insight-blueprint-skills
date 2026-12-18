"""The precheck of the data: the record, the command and what never leaves it.

Epic 40, Story 40.1 (ADR-0094). Test list, by the rules of the sketch:
1 the command takes the id and nothing else; 2 no value of a ``connection``
reaches stdout, stderr or the record, on a read or on any failure; 3 the data
source is not written; 8 a source that was not read does not fail the command.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from insight_blueprint.models.precheck import (
    DesignPrecheck,
    NotProbedReason,
    precheck_json,
)
from skills._shared import catalog_io, design_io, design_precheck, source_probe
from skills._shared.design_io import read_yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
# A word no other text of a run holds. Every value of a connection carries it.
MARK = "qx7marker"


@pytest.fixture
def insight(tmp_path: Path) -> Path:
    base = tmp_path / ".insight"
    (base / "designs").mkdir(parents=True)
    return base


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    path = tmp_path / MARK
    path.mkdir()
    return path


def _duckdb_file(path: Path) -> Path:
    con = duckdb.connect(str(path))
    con.execute(f"CREATE SCHEMA {MARK}_schema")
    con.execute(
        f"CREATE TABLE {MARK}_schema.{MARK}_table (amount INTEGER, ward VARCHAR)"
    )
    con.execute(
        f"INSERT INTO {MARK}_schema.{MARK}_table VALUES (10, 'north'), (20, 'south')"
    )
    con.close()
    return path


def _source(
    insight: Path, source_id: str, source_type: str = "sql", **connection: object
) -> None:
    catalog_io.create_source(
        id=source_id,
        name=source_id,
        type=source_type,
        description="a synthetic source",
        connection=dict(connection),
        base_dir=insight,
    )


def _design(insight: Path, source_ids: list[str], *, started: bool = False) -> str:
    design_id = design_io.create_design(
        theme_id="LIB",
        title="Holding books longer",
        hypothesis_statement="A longer hold shortens the wait",
        hypothesis_background="Seven days leave many unclaimed",
        methodology={"method": "difference of means"},
        metrics=[{"target": "wait_days_gap", "tier": "primary", "comparison": "x"}],
        source_ids=source_ids,
        base_dir=insight,
    )["id"]
    if started:
        design_io.transition_status(design_id, "analyzing", insight)
    return design_id


def _record(insight: Path, design_id: str) -> Path:
    return insight / "designs" / f"{design_id}_precheck.yaml"


def _good_source(insight: Path, data_dir: Path, source_id: str = "good") -> None:
    path = data_dir / "d.duckdb"
    if not path.exists():
        _duckdb_file(path)
    _source(
        insight,
        source_id,
        provider="duckdb",
        database_path=str(path),
        schema=f"{MARK}_schema",
        table=f"{MARK}_table",
    )


class TestRecordProbe:
    def test_the_record_holds_one_probe_for_each_source_in_the_order_of_the_design(
        self, insight: Path, data_dir: Path
    ) -> None:
        _good_source(insight, data_dir, "b-source")
        _source(
            insight, "a-source", provider="bigquery", project=f"{MARK}-p", table="t"
        )
        design_id = _design(insight, ["b-source", "a-source"])
        precheck = design_precheck.record_probe(design_id, insight)
        assert [s.source_id for s in precheck.probe.sources] == ["b-source", "a-source"]
        assert precheck.probe.sources[0].rows == 2
        assert precheck.probe.sources[1].not_probed is not None

    def test_the_record_is_on_file_and_reads_back_as_what_was_returned(
        self, insight: Path, data_dir: Path
    ) -> None:
        _good_source(insight, data_dir)
        design_id = _design(insight, ["good"])
        precheck = design_precheck.record_probe(design_id, insight)
        on_file = DesignPrecheck.model_validate(read_yaml(_record(insight, design_id)))
        assert on_file.probe.sources == precheck.probe.sources
        assert on_file.design_id == design_id

    def test_a_source_given_twice_is_read_once(
        self, insight: Path, data_dir: Path
    ) -> None:
        _good_source(insight, data_dir)
        design_id = _design(insight, ["good", "good"])
        assert design_precheck.record_probe(design_id, insight).probe.source_ids == [
            "good"
        ]

    def test_a_later_probe_replaces_the_record(
        self, insight: Path, data_dir: Path
    ) -> None:
        _good_source(insight, data_dir)
        design_id = _design(insight, ["good"])
        design_precheck.record_probe(design_id, insight)
        first = _record(insight, design_id).read_text(encoding="utf-8")
        design_precheck.record_probe(design_id, insight)
        assert _record(insight, design_id).read_text(encoding="utf-8") != first

    def test_a_source_that_cannot_be_read_leaves_its_reason_and_the_probe_goes_on(
        self, insight: Path, data_dir: Path
    ) -> None:
        _source(
            insight,
            "gone",
            provider="duckdb",
            database_path=str(data_dir / "no.duckdb"),
            table="t",
        )
        _good_source(insight, data_dir)
        design_id = _design(insight, ["gone", "good"])
        precheck = design_precheck.record_probe(design_id, insight)
        reasons = [
            s.not_probed.reason if s.not_probed else None
            for s in precheck.probe.sources
        ]
        assert reasons == [NotProbedReason.unreadable, None]

    def test_the_catalog_file_of_the_source_is_not_written(
        self, insight: Path, data_dir: Path
    ) -> None:
        _good_source(insight, data_dir)
        catalog = insight / "catalog" / "sources" / "good.yaml"
        before = catalog.read_bytes()
        design_precheck.record_probe(_design(insight, ["good"]), insight)
        assert catalog.read_bytes() == before

    def test_the_design_is_not_written(self, insight: Path, data_dir: Path) -> None:
        _good_source(insight, data_dir)
        design_id = _design(insight, ["good"])
        path = insight / "designs" / f"{design_id}_hypothesis.yaml"
        before = path.read_bytes()
        design_precheck.record_probe(design_id, insight)
        assert path.read_bytes() == before

    def test_the_data_source_has_the_same_bytes_after_the_probe(
        self, insight: Path, data_dir: Path
    ) -> None:
        _good_source(insight, data_dir)
        data = data_dir / "d.duckdb"
        before = hashlib.sha256(data.read_bytes()).hexdigest()
        design_precheck.record_probe(_design(insight, ["good"]), insight)
        assert hashlib.sha256(data.read_bytes()).hexdigest() == before

    def test_the_data_is_read_with_no_lock_held_on_the_insight_folder(
        self, insight: Path, data_dir: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # A slow source must not stop the other writers of .insight.
        from filelock import FileLock, Timeout

        from skills._shared._atomic import WRITE_LOCK_NAME

        _good_source(insight, data_dir)
        design_id = _design(insight, ["good"])
        real = source_probe.probe_source
        seen: list[bool] = []

        def watching(*args: object, **kwargs: object):
            try:
                with FileLock(str(insight.resolve() / WRITE_LOCK_NAME), timeout=0):
                    seen.append(True)
            except Timeout:
                seen.append(False)
            return real(*args, **kwargs)

        monkeypatch.setattr(design_precheck, "probe_source", watching)
        design_precheck.record_probe(design_id, insight)
        assert seen == [True]


class TestRecordProbeRefuses:
    def _nothing_written(self, insight: Path, design_id: str) -> None:
        assert not _record(insight, design_id).exists()

    def test_a_design_that_is_not_there(self, insight: Path) -> None:
        with pytest.raises(ValueError, match="not found"):
            design_precheck.record_probe("LIB-H99", insight)

    def test_a_design_id_that_is_not_an_id(self, insight: Path) -> None:
        with pytest.raises(ValueError, match="Invalid design_id"):
            design_precheck.record_probe("../x", insight)

    def test_a_design_with_no_source_ids(self, insight: Path) -> None:
        design_id = _design(insight, [])
        with pytest.raises(ValueError, match="source_ids"):
            design_precheck.record_probe(design_id, insight)
        self._nothing_written(insight, design_id)

    def test_a_source_the_catalog_lacks(self, insight: Path, data_dir: Path) -> None:
        _good_source(insight, data_dir)
        design_id = _design(insight, ["good", "missing"])
        with pytest.raises(ValueError, match="missing"):
            design_precheck.record_probe(design_id, insight)
        self._nothing_written(insight, design_id)

    def test_a_design_whose_analysis_has_started(
        self, insight: Path, data_dir: Path
    ) -> None:
        _good_source(insight, data_dir)
        design_id = _design(insight, ["good"], started=True)
        with pytest.raises(ValueError, match="analysis has started"):
            design_precheck.record_probe(design_id, insight)
        self._nothing_written(insight, design_id)

    def test_a_design_whose_sources_change_while_the_data_is_read(
        self, insight: Path, data_dir: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _good_source(insight, data_dir)
        _good_source(insight, data_dir, "other")
        design_id = _design(insight, ["good"])
        real = source_probe.probe_source

        def changing(*args: object, **kwargs: object):
            design_io.update_design(
                design_id, {"source_ids": ["good", "other"]}, insight
            )
            return real(*args, **kwargs)

        monkeypatch.setattr(design_precheck, "probe_source", changing)
        with pytest.raises(ValueError, match="changed while"):
            design_precheck.record_probe(design_id, insight)
        self._nothing_written(insight, design_id)

    def test_a_source_whose_catalog_file_changes_while_the_data_is_read(
        self, insight: Path, data_dir: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # The figures would be of the old place under the name of the new one.
        _good_source(insight, data_dir)
        design_id = _design(insight, ["good"])
        real = source_probe.probe_source

        def changing(*args: object, **kwargs: object):
            catalog_io.update_source("good", {"description": "moved"}, base_dir=insight)
            return real(*args, **kwargs)

        monkeypatch.setattr(design_precheck, "probe_source", changing)
        with pytest.raises(ValueError, match="changed while"):
            design_precheck.record_probe(design_id, insight)
        self._nothing_written(insight, design_id)


def _cli(insight: Path, *argv: str, stdin: str = "", env: dict | None = None):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "skills._shared.design_io",
            *argv,
            "--base-dir",
            str(insight),
        ],
        input=stdin,
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        env={**os.environ, **(env or {})},
    )


class TestTheCommandTakesTheIdAndNothingElse:
    """Rule 1."""

    def test_the_command_prints_the_record(self, insight: Path, data_dir: Path) -> None:
        _good_source(insight, data_dir)
        design_id = _design(insight, ["good"])
        run = _cli(insight, "probe", "--id", design_id)
        assert run.returncode == 0, run.stderr
        printed = json.loads(run.stdout)
        assert printed == precheck_json(
            DesignPrecheck.model_validate(read_yaml(_record(insight, design_id)))
        )
        assert printed["probe"]["sources"][0]["rows"] == 2

    def test_no_id_is_refused(self, insight: Path) -> None:
        run = _cli(insight, "probe")
        assert run.returncode == 1 and "--id" in run.stderr

    @pytest.mark.parametrize("flag", ["--target", "--status"])
    def test_a_flag_for_another_command_is_refused_and_nothing_is_written(
        self, insight: Path, data_dir: Path, flag: str
    ) -> None:
        _good_source(insight, data_dir)
        design_id = _design(insight, ["good"])
        run = _cli(insight, "probe", "--id", design_id, flag, "x")
        assert run.returncode == 1 and "--id only" in run.stderr
        assert not _record(insight, design_id).exists()

    def test_what_is_on_stdin_changes_nothing(
        self, insight: Path, data_dir: Path
    ) -> None:
        _good_source(insight, data_dir)
        design_id = _design(insight, ["good"])

        def sources(stdin: str) -> object:
            run = _cli(insight, "probe", "--id", design_id, stdin=stdin)
            assert run.returncode == 0, run.stderr
            return json.loads(run.stdout)["probe"]["sources"]

        sql = json.dumps(
            {"sql": "SELECT * FROM t", "columns": ["amount"], "group_by": "ward"}
        )
        assert sources("") == sources(sql)

    def test_the_command_has_no_argument_that_takes_a_query_a_column_or_a_group(
        self,
    ) -> None:
        handler, takes_payload = design_io._COMMANDS["probe"]
        assert takes_payload is False


class TestNoValueOfAConnectionLeaves:
    """Rule 2: on a read and on each kind of failure, stdout, stderr and the record say none."""

    def _connections(self, insight: Path, data_dir: Path) -> dict[str, dict]:
        good = _duckdb_file(data_dir / "d.duckdb")
        broken = data_dir / "broken.duckdb"
        broken.write_bytes(b"not a database" * 100)
        schema, table = f"{MARK}_schema", f"{MARK}_table"
        return {
            "read": dict(
                provider="duckdb", database_path=str(good), schema=schema, table=table
            ),
            "read_by_variable": dict(
                provider="duckdb",
                database_path_env=f"{MARK.upper()}_DB",
                schema=schema,
                table=table,
            ),
            "no_variable": dict(
                provider="duckdb",
                database_path_env=f"{MARK.upper()}_UNSET",
                schema=schema,
                table=table,
            ),
            "no_file": dict(
                provider="duckdb",
                database_path=str(data_dir / f"{MARK}_none.duckdb"),
                schema=schema,
                table=table,
            ),
            "no_table": dict(
                provider="duckdb",
                database_path=str(good),
                schema=f"{MARK}_nothing",
                table=f"{MARK}_nothing",
            ),
            "broken_file": dict(
                provider="duckdb", database_path=str(broken), table=table
            ),
            "other_kind": dict(
                provider="bigquery",
                project=f"{MARK}-project",
                dataset=f"{MARK}_ds",
                table=table,
            ),
            "url": dict(
                provider="duckdb",
                database_path=f"https://{MARK}.invalid/d.duckdb",
                table=table,
            ),
        }

    def test_nothing_of_any_connection_is_in_the_outputs_of_a_run(
        self, insight: Path, data_dir: Path
    ) -> None:
        connections = self._connections(insight, data_dir)
        for name, connection in connections.items():
            _source(insight, name.replace("_", "-"), **connection)
        csv = data_dir / f"{MARK}.csv"
        csv.write_text("a\n1\n", encoding="utf-8")
        _source(insight, "csv-read", "csv", file_path=str(csv))
        _source(
            insight, "csv-gone", "csv", file_path=str(data_dir / f"{MARK}_none.csv")
        )
        ids = [n.replace("_", "-") for n in connections] + ["csv-read", "csv-gone"]
        design_id = _design(insight, ids)
        env = {f"{MARK.upper()}_DB": str(data_dir / "d.duckdb")}

        run = _cli(insight, "probe", "--id", design_id, env=env)
        assert run.returncode == 0, run.stderr
        precheck = DesignPrecheck.model_validate(json.loads(run.stdout))
        outputs = {
            "stdout": run.stdout,
            "stderr": run.stderr,
            "record": _record(insight, design_id).read_text(encoding="utf-8"),
            "dump": repr(precheck.probe.sources),
        }
        leaked = [name for name, text in outputs.items() if MARK in text.lower()]
        assert leaked == []
        # Every source is in the record, whether it was read or not.
        assert [s.source_id for s in precheck.probe.sources] == ids

    def test_nothing_of_the_connection_is_in_the_error_of_a_refusal(
        self, insight: Path, data_dir: Path
    ) -> None:
        _source(
            insight,
            "good",
            provider="duckdb",
            database_path=str(data_dir / f"{MARK}.duckdb"),
            table=MARK,
        )
        design_id = _design(insight, ["good", "missing"])
        run = _cli(insight, "probe", "--id", design_id)
        assert run.returncode == 1
        assert MARK not in (run.stdout + run.stderr).lower()

    def test_the_reason_of_a_source_not_probed_names_no_place(
        self, insight: Path, data_dir: Path
    ) -> None:
        _source(
            insight,
            "gone",
            provider="duckdb",
            database_path=str(data_dir / f"{MARK}.duckdb"),
            table="t",
        )
        design_id = _design(insight, ["gone"])
        run = _cli(insight, "probe", "--id", design_id)
        source = json.loads(run.stdout)["probe"]["sources"][0]
        assert source == {"source_id": "gone", "not_probed": {"reason": "unreadable"}}

    def test_a_catalog_file_that_does_not_parse_is_refused_without_its_text(
        self, insight: Path, data_dir: Path
    ) -> None:
        # The error of a key given twice quotes its value, and the key is a connection.
        _good_source(insight, data_dir, "torn")
        on_file = insight / "catalog" / "sources" / "torn.yaml"
        on_file.write_text(
            on_file.read_text(encoding="utf-8") + f"connection: {MARK}_twice\n",
            encoding="utf-8",
        )
        design_id = _design(insight, ["torn"])
        run = _cli(insight, "probe", "--id", design_id)
        assert run.returncode == 1
        assert "torn" in run.stderr
        assert MARK not in (run.stdout + run.stderr).lower()
        assert not _record(insight, design_id).exists()


# --- Story 40.2 (ADR-0094): the self-check and its fixes ----------------------
#
# Test list: a self-check holds each lens once; the values before and after are
# read from the design; an input that carries them is refused; only a field of
# FIXABLE_FIELDS is fixed; a fix that fails the check of update writes nothing;
# the scope mark follows from the changes; a self-check done again and a later
# probe keep the changes; the reading follows probe, self-check and update;
# not_checkable follows from the probe; a self-check needs a probe of this design.

from insight_blueprint.models.precheck import SelfCheckLens  # noqa: E402

LENSES = [lens.value for lens in SelfCheckLens]
SCOPE = {"population": "all loans", "grain": "one loan", "denominator": "all loans"}


def _payload(**given: dict) -> dict:
    """Every lens agrees, but those *given* (lens name -> the item without its lens)."""
    return {
        "items": [
            {"lens": lens, "result": "agrees", **given.get(lens, {})} for lens in LENSES
        ]
    }


def _fixed(note: str = "the data differs", **changes: object) -> dict:
    return {"result": "fixed", "note": note, "changes": changes}


def _probed(insight: Path, data_dir: Path, source_ids: list[str] | None = None) -> str:
    """A design with a data_scope, probed once (its one source is read)."""
    _good_source(insight, data_dir)
    design_id = _design(insight, source_ids or ["good"])
    design_io.update_design(design_id, {"data_scope": SCOPE}, insight)
    design_precheck.record_probe(design_id, insight)
    return design_id


def _on_file(insight: Path, design_id: str) -> DesignPrecheck:
    return DesignPrecheck.model_validate(read_yaml(_record(insight, design_id)))


def _self_check(insight: Path, design_id: str, payload: object = None):
    given = _payload() if payload is None else payload
    return design_io.self_check_design(design_id, given, insight)


def _changes(insight: Path, design_id: str, lens: str) -> list:
    check = _on_file(insight, design_id).self_check
    assert check is not None
    return next(i for i in check.items if i.lens.value == lens).changes


def _unchanged(insight: Path, design_id: str) -> tuple[bytes, bytes]:
    return (
        (insight / "designs" / f"{design_id}_hypothesis.yaml").read_bytes(),
        _record(insight, design_id).read_bytes(),
    )


class TestSelfCheckRecordsEachLensOnce:
    def test_a_self_check_that_agrees_everywhere_is_recorded(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        _self_check(insight, design_id)
        check = _on_file(insight, design_id).self_check
        assert check is not None
        assert [i.lens.value for i in check.items] == LENSES
        assert {i.result for i in check.items} == {"agrees"}

    def test_the_items_may_come_in_any_order(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        payload = _payload()
        payload["items"].reverse()
        _self_check(insight, design_id, payload)
        check = _on_file(insight, design_id).self_check
        assert check is not None
        assert [i.lens.value for i in check.items] == LENSES

    def test_a_self_check_that_lacks_a_lens_is_not_recorded(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        payload = _payload()
        payload["items"].pop()
        with pytest.raises(ValueError, match="census_inference"):
            _self_check(insight, design_id, payload)
        assert _unchanged(insight, design_id) == before

    def test_a_self_check_that_gives_a_lens_twice_is_not_recorded(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        payload = _payload()
        payload["items"].append({"lens": "grain", "result": "agrees"})
        with pytest.raises(ValueError, match="grain"):
            _self_check(insight, design_id, payload)
        assert _unchanged(insight, design_id) == before


class TestTheValuesBeforeAndAfterAreReadFromTheDesign:
    def test_a_fixed_population_is_recorded_with_its_old_and_new_text(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        new = {**SCOPE, "population": "loans of fiscal 2026"}
        _self_check(insight, design_id, _payload(data_fit=_fixed(data_scope=new)))
        assert [c.model_dump() for c in _changes(insight, design_id, "data_fit")] == [
            {
                "field": "data_scope.population",
                "before": "all loans",
                "after": "loans of fiscal 2026",
            }
        ]
        on_file = read_yaml(insight / "designs" / f"{design_id}_hypothesis.yaml")
        assert on_file["data_scope"]["population"] == "loans of fiscal 2026"

    def test_a_field_that_is_not_a_mapping_is_one_change_of_the_whole_field(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        metrics = [{"target": "other_gap", "tier": "primary", "comparison": "x"}]
        _self_check(
            insight, design_id, _payload(primary_metric=_fixed(metrics=metrics))
        )
        (change,) = _changes(insight, design_id, "primary_metric")
        assert change.field == "metrics"
        assert change.before[0]["target"] == "wait_days_gap"
        assert change.after[0]["target"] == "other_gap"

    def test_a_field_the_design_lacked_has_a_null_before(
        self, insight: Path, data_dir: Path
    ) -> None:
        _good_source(insight, data_dir)
        design_id = _design(insight, ["good"])
        design_precheck.record_probe(design_id, insight)
        _self_check(insight, design_id, _payload(grain=_fixed(data_scope=SCOPE)))
        (change,) = _changes(insight, design_id, "grain")
        assert (change.field, change.before, change.after) == (
            "data_scope",
            None,
            SCOPE,
        )

    def test_a_key_that_did_not_change_gives_no_change(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        new = {**SCOPE, "grain": "one loan per day"}
        _self_check(insight, design_id, _payload(grain=_fixed(data_scope=new)))
        assert [c.field for c in _changes(insight, design_id, "grain")] == [
            "data_scope.grain"
        ]

    def test_the_digest_of_the_record_is_that_of_the_design_after_the_fixes(
        self, insight: Path, data_dir: Path
    ) -> None:
        from insight_blueprint.models.precheck import precheck_digest

        design_id = _probed(insight, data_dir)
        new = {**SCOPE, "population": "loans of fiscal 2026"}
        _self_check(insight, design_id, _payload(data_fit=_fixed(data_scope=new)))
        check = _on_file(insight, design_id).self_check
        design = read_yaml(insight / "designs" / f"{design_id}_hypothesis.yaml")
        assert check is not None
        assert check.design_digest == precheck_digest(design)


class TestWhatTheAgentMayGive:
    @pytest.mark.parametrize(
        "item",
        [
            {"before": "x"},
            {"after": "x"},
            {"field": "title"},
            {"scope_changed": True},
        ],
    )
    def test_an_item_that_carries_values_or_marks_is_refused(
        self, insight: Path, data_dir: Path, item: dict
    ) -> None:
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        with pytest.raises(ValueError):
            _self_check(insight, design_id, _payload(grain=item))
        assert _unchanged(insight, design_id) == before

    def test_changes_as_a_list_is_refused(self, insight: Path, data_dir: Path) -> None:
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        item = {
            "result": "fixed",
            "note": "x",
            "changes": [{"field": "title", "before": "a", "after": "b"}],
        }
        with pytest.raises(ValueError):
            _self_check(insight, design_id, _payload(grain=item))
        assert _unchanged(insight, design_id) == before

    @pytest.mark.parametrize(
        "payload", [[], "x", {"items": "x"}, {"items": [], "a": 1}]
    )
    def test_a_payload_that_is_not_the_shape_is_refused(
        self, insight: Path, data_dir: Path, payload: object
    ) -> None:
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        with pytest.raises(ValueError):
            _self_check(insight, design_id, payload)
        assert _unchanged(insight, design_id) == before

    @pytest.mark.parametrize("field", ["status", "id", "before", "analysis_started_at"])
    def test_a_field_outside_the_fixable_ones_is_refused(
        self, insight: Path, data_dir: Path, field: str
    ) -> None:
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        with pytest.raises(ValueError, match=field):
            _self_check(insight, design_id, _payload(grain=_fixed(**{field: "x"})))
        assert _unchanged(insight, design_id) == before

    def test_a_result_that_is_not_fixed_gives_no_changes(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        item = {"changes": {"title": "new"}}
        with pytest.raises(ValueError, match="fixed"):
            _self_check(insight, design_id, _payload(grain=item))

    def test_a_fixed_item_with_no_changes_is_refused(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        with pytest.raises(ValueError, match="grain"):
            _self_check(insight, design_id, _payload(grain=_fixed()))

    def test_a_fix_that_leaves_every_named_field_as_it_was_is_refused(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        with pytest.raises(ValueError, match="grain"):
            _self_check(insight, design_id, _payload(grain=_fixed(data_scope=SCOPE)))
        assert _unchanged(insight, design_id) == before

    def test_the_same_field_under_two_lenses_is_refused(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        payload = _payload(grain=_fixed(title="one"), denominator=_fixed(title="two"))
        with pytest.raises(ValueError, match="title"):
            _self_check(insight, design_id, payload)
        assert _unchanged(insight, design_id) == before

    def test_a_fix_that_fails_the_check_of_update_writes_neither_file(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        blank = {**SCOPE, "grain": " "}
        with pytest.raises(ValueError):
            _self_check(insight, design_id, _payload(grain=_fixed(data_scope=blank)))
        assert _unchanged(insight, design_id) == before

    def test_a_fix_is_read_as_the_file_will_hold_it(
        self, insight: Path, data_dir: Path
    ) -> None:
        # YAML gives U+0085 back as a space: the two titles are one on file, so
        # the fix moves nothing, and a record of it would not read again.
        design_id = _probed(insight, data_dir)
        design_io.update_design(design_id, {"title": "Loans "}, insight)
        before = _unchanged(insight, design_id)
        with pytest.raises(ValueError, match="as it was"):
            _self_check(insight, design_id, _payload(grain=_fixed(title="Loans\u0085")))
        assert _unchanged(insight, design_id) == before

    def test_a_record_that_would_not_read_again_is_refused_and_writes_neither_file(
        self, insight: Path, data_dir: Path
    ) -> None:
        # YAML does not give a lone surrogate back as it was written. The next
        # probe replaces a record that does not read, and its fixes with it.
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        fix = _fixed(note="n\ud800", data_scope={**SCOPE, "grain": "one branch"})
        with pytest.raises(ValueError):
            _self_check(insight, design_id, _payload(grain=fix))
        assert _unchanged(insight, design_id) == before

    def test_the_fixes_of_all_lenses_are_written_together(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        payload = _payload(
            grain=_fixed(title="a new title"),
            denominator=_fixed(exploration_question=None, hypothesis_background="bg"),
        )
        _self_check(insight, design_id, payload)
        on_file = read_yaml(insight / "designs" / f"{design_id}_hypothesis.yaml")
        assert on_file["title"] == "a new title"
        assert on_file["hypothesis_background"] == "bg"
        assert [c.field for c in _changes(insight, design_id, "grain")] == ["title"]
        assert [c.field for c in _changes(insight, design_id, "denominator")] == [
            "hypothesis_background"
        ]


def _scope_marked(insight: Path, design_id: str) -> bool:
    return _on_file(insight, design_id).scope_changed()


class TestTheScopeMarkOfTheCommand:
    def test_a_fix_under_data_fit_marks_the_scope(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        _self_check(insight, design_id, _payload(data_fit=_fixed(title="narrower")))
        assert _scope_marked(insight, design_id)

    @pytest.mark.parametrize("lens", ["denominator", "grain", "primary_metric"])
    def test_a_fix_of_the_population_marks_it_under_any_lens(
        self, insight: Path, data_dir: Path, lens: str
    ) -> None:
        design_id = _probed(insight, data_dir)
        new = {**SCOPE, "population": "loans of fiscal 2026"}
        _self_check(insight, design_id, _payload(**{lens: _fixed(data_scope=new)}))
        assert _scope_marked(insight, design_id)

    def test_a_fix_of_source_ids_marks_the_scope(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        _good_source(insight, data_dir, "other")
        payload = _payload(grain=_fixed(source_ids=["good", "other"]))
        _self_check(insight, design_id, payload)
        assert _scope_marked(insight, design_id)

    def test_a_fix_of_the_grain_under_grain_does_not(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        new = {**SCOPE, "grain": "one loan per day"}
        _self_check(insight, design_id, _payload(grain=_fixed(data_scope=new)))
        assert not _scope_marked(insight, design_id)

    def test_a_fix_of_the_metrics_under_primary_metric_does_not(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        metrics = [{"target": "other_gap", "tier": "primary", "comparison": "x"}]
        payload = _payload(primary_metric=_fixed(metrics=metrics))
        _self_check(insight, design_id, payload)
        assert not _scope_marked(insight, design_id)


class TestTheChangesAreKept:
    def test_a_self_check_done_again_keeps_the_changes_and_the_mark(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        new = {**SCOPE, "population": "loans of fiscal 2026"}
        _self_check(insight, design_id, _payload(data_fit=_fixed(data_scope=new)))
        first = _changes(insight, design_id, "data_fit")
        _self_check(insight, design_id)
        assert _changes(insight, design_id, "data_fit") == first
        assert _scope_marked(insight, design_id)

    def test_the_result_and_the_note_are_those_of_the_latest_self_check(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        _self_check(insight, design_id, _payload(grain=_fixed(title="one")))
        _self_check(insight, design_id, _payload(grain={"note": "still right"}))
        check = _on_file(insight, design_id).self_check
        assert check is not None
        grain = next(i for i in check.items if i.lens.value == "grain")
        assert (grain.result, grain.note) == ("agrees", "still right")
        assert [c.field for c in grain.changes] == ["title"]

    def test_a_second_fix_follows_the_first_under_the_same_lens(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        _self_check(insight, design_id, _payload(grain=_fixed(title="one")))
        _self_check(insight, design_id, _payload(grain=_fixed(title="two")))
        changes = _changes(insight, design_id, "grain")
        assert [(c.before, c.after) for c in changes] == [
            ("Holding books longer", "one"),
            ("one", "two"),
        ]

    def test_probing_again_keeps_the_changes_and_the_mark_but_the_reading_is_stale(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        _self_check(insight, design_id, _payload(data_fit=_fixed(title="narrower")))
        kept = _changes(insight, design_id, "data_fit")
        design_precheck.record_probe(design_id, insight)
        assert _changes(insight, design_id, "data_fit") == kept
        assert _scope_marked(insight, design_id)
        reading = design_precheck.precheck_reading(design_id, insight)
        assert reading.state == "stale" and not reading.needs_probe
        _self_check(insight, design_id)
        assert design_precheck.precheck_reading(design_id, insight).state == "done"


class TestTheReading:
    def _state(self, insight: Path, design_id: str) -> str:
        return design_precheck.precheck_reading(design_id, insight).state

    def test_with_no_record_a_probe_is_needed(self, insight: Path) -> None:
        design_id = _design(insight, ["good"])
        reading = design_precheck.precheck_reading(design_id, insight)
        assert (reading.state, reading.needs_probe, reading.precheck) == (
            "no_record",
            True,
            None,
        )
        assert not reading.scope_changed

    def test_a_design_that_is_not_there_is_refused(self, insight: Path) -> None:
        with pytest.raises(ValueError, match="not found"):
            design_precheck.precheck_reading("LIB-H99", insight)

    def test_after_the_probe_and_after_the_self_check(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        assert self._state(insight, design_id) == "no_self_check"
        _self_check(insight, design_id)
        reading = design_precheck.precheck_reading(design_id, insight)
        assert (reading.state, reading.needs_probe) == ("done", False)

    @pytest.mark.parametrize(
        ("field", "value", "needs_probe"),
        [
            ("source_ids", ["good", "other"], True),
            ("data_scope", {**SCOPE, "grain": "one loan per day"}, False),
            (
                "metrics",
                [{"target": "other_gap", "tier": "primary", "comparison": "x"}],
                False,
            ),
            ("methodology", {"method": "another method"}, False),
        ],
    )
    def test_an_update_of_a_prechecked_field_makes_it_stale(
        self,
        insight: Path,
        data_dir: Path,
        field: str,
        value: object,
        needs_probe: bool,
    ) -> None:
        design_id = _probed(insight, data_dir)
        _good_source(insight, data_dir, "other")
        _self_check(insight, design_id)
        design_io.update_design(design_id, {field: value}, insight)
        reading = design_precheck.precheck_reading(design_id, insight)
        assert (reading.state, reading.needs_probe) == ("stale", needs_probe)

    @pytest.mark.parametrize(
        "change",
        [
            {"title": "another title"},
            {"hypothesis_background": "another background"},
            # The whole design is written back, with a default the file left out.
            {"analysis_intent": "confirmatory"},
        ],
    )
    def test_an_update_of_another_field_keeps_it_done(
        self, insight: Path, data_dir: Path, change: dict
    ) -> None:
        design_id = _probed(insight, data_dir)
        _self_check(insight, design_id)
        design_io.update_design(design_id, change, insight)
        assert self._state(insight, design_id) == "done"

    def test_a_record_that_does_not_read_is_no_record(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        _record(insight, design_id).write_text("design_id: [", encoding="utf-8")
        assert self._state(insight, design_id) == "no_record"

    def test_a_record_of_story_40_1_with_no_self_check_reads(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        assert "self_check" not in _record(insight, design_id).read_text(
            encoding="utf-8"
        )
        assert _on_file(insight, design_id).self_check is None
        assert self._state(insight, design_id) == "no_self_check"


class TestNotCheckableFollowsFromTheProbe:
    def _none_read(self, insight: Path) -> str:
        _source(
            insight,
            "gone",
            provider="duckdb",
            database_path=str(insight / "no.duckdb"),
            table="t",
        )
        design_id = _design(insight, ["gone"])
        design_precheck.record_probe(design_id, insight)
        return design_id

    def _not_checkable(self, *lenses: str) -> dict:
        return _payload(
            **{lens: {"result": "not_checkable", "note": "no data"} for lens in lenses}
        )

    def test_it_is_refused_when_every_source_was_read(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        with pytest.raises(ValueError, match="not_checkable"):
            _self_check(insight, design_id, self._not_checkable("data_fit"))
        assert _unchanged(insight, design_id) == before

    def test_it_is_required_for_the_two_lenses_when_no_source_was_read(
        self, insight: Path
    ) -> None:
        design_id = self._none_read(insight)
        with pytest.raises(ValueError, match="data_fit"):
            _self_check(insight, design_id)
        with pytest.raises(ValueError, match="census_inference"):
            _self_check(insight, design_id, self._not_checkable("data_fit"))
        _self_check(
            insight, design_id, self._not_checkable("data_fit", "census_inference")
        )
        assert design_precheck.precheck_reading(design_id, insight).state == "done"

    @pytest.mark.parametrize("lens", ["denominator", "grain", "primary_metric"])
    def test_it_is_refused_for_the_lenses_that_need_no_data(
        self, insight: Path, lens: str
    ) -> None:
        design_id = self._none_read(insight)
        payload = self._not_checkable("data_fit", "census_inference", lens)
        with pytest.raises(ValueError, match="not_checkable"):
            _self_check(insight, design_id, payload)


class TestSelfCheckRefuses:
    def test_a_design_that_is_not_there(self, insight: Path) -> None:
        with pytest.raises(ValueError, match="not found"):
            _self_check(insight, "LIB-H99")

    def test_a_design_with_no_probe(self, insight: Path) -> None:
        design_id = _design(insight, ["good"])
        with pytest.raises(ValueError, match="probe"):
            _self_check(insight, design_id)
        assert not _record(insight, design_id).exists()

    def test_a_design_whose_analysis_has_started(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        design_io.transition_status(design_id, "analyzing", insight)
        before = _unchanged(insight, design_id)
        with pytest.raises(ValueError, match="analysis has started"):
            _self_check(insight, design_id)
        assert _unchanged(insight, design_id) == before

    def test_a_probe_of_other_sources_than_the_design_names(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        design_io.update_design(design_id, {"source_ids": ["good", "other"]}, insight)
        before = _unchanged(insight, design_id)
        with pytest.raises(ValueError, match="probe .*again"):
            _self_check(insight, design_id)
        assert _unchanged(insight, design_id) == before

    def test_a_record_on_file_that_does_not_read(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        _record(insight, design_id).write_text("design_id: [", encoding="utf-8")
        before = _unchanged(insight, design_id)
        # The reading says the same: no record, probe first.
        with pytest.raises(ValueError, match="design_io probe"):
            _self_check(insight, design_id)
        assert _unchanged(insight, design_id) == before

    def test_a_probe_replaces_a_record_that_does_not_read(
        self, insight: Path, data_dir: Path
    ) -> None:
        # The reading sends the agent to the probe, so the probe has to go through.
        design_id = _probed(insight, data_dir)
        _record(insight, design_id).write_text("design_id: [", encoding="utf-8")
        reading = design_precheck.precheck_reading(design_id, insight)
        assert (reading.state, reading.needs_probe) == ("no_record", True)
        design_precheck.record_probe(design_id, insight)
        assert (
            design_precheck.precheck_reading(design_id, insight).state
            == "no_self_check"
        )

    def test_a_self_check_made_before_the_probe_is_written_is_older_than_the_probe(
        self, insight: Path, data_dir: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # It read the earlier probe, so it is not done for the one written after it.
        # The probe waits for the lock after the data is read; the self-check
        # takes it first.
        design_id = _probed(insight, data_dir)
        real = design_precheck.write_lock

        def checked_first(base: Path):
            _self_check(insight, design_id)
            return real(base)

        monkeypatch.setattr(design_precheck, "write_lock", checked_first)
        design_precheck.record_probe(design_id, insight)
        assert _on_file(insight, design_id).self_check is not None
        assert design_precheck.precheck_reading(design_id, insight).state == "stale"


class TestTheSelfCheckCommand:
    def test_it_prints_the_state_the_mark_and_the_record(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        payload = _payload(data_fit=_fixed(title="narrower"))
        run = _cli(insight, "self-check", "--id", design_id, stdin=json.dumps(payload))
        assert run.returncode == 0, run.stderr
        printed = json.loads(run.stdout)
        assert printed["design_id"] == design_id
        assert (printed["state"], printed["needs_probe"]) == ("done", False)
        assert printed["scope_changed"] is True
        assert printed["record"] == precheck_json(_on_file(insight, design_id))

    def test_no_id_is_refused(self, insight: Path) -> None:
        run = _cli(insight, "self-check", stdin=json.dumps(_payload()))
        assert run.returncode == 1 and "--id" in run.stderr

    @pytest.mark.parametrize("flag", ["--target", "--status"])
    def test_a_flag_for_another_command_is_refused_and_nothing_is_written(
        self, insight: Path, data_dir: Path, flag: str
    ) -> None:
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        run = _cli(
            insight,
            "self-check",
            "--id",
            design_id,
            flag,
            "x",
            stdin=json.dumps(_payload()),
        )
        assert run.returncode == 1 and "items on stdin only" in run.stderr
        assert _unchanged(insight, design_id) == before

    def test_a_refused_payload_exits_with_a_message_and_writes_nothing(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        before = _unchanged(insight, design_id)
        run = _cli(insight, "self-check", "--id", design_id, stdin="[]")
        assert run.returncode == 1 and run.stderr.startswith("design_io:")
        assert _unchanged(insight, design_id) == before

    def test_it_reads_a_payload_from_stdin(self) -> None:
        _, takes_payload = design_io._COMMANDS["self-check"]
        assert takes_payload is True

    def test_nothing_of_a_connection_is_in_what_it_prints_or_writes(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        run = _cli(
            insight,
            "self-check",
            "--id",
            design_id,
            stdin=json.dumps(_payload(data_fit=_fixed(title="narrower"))),
        )
        assert run.returncode == 0, run.stderr
        written = _record(insight, design_id).read_text(encoding="utf-8")
        assert MARK not in (run.stdout + run.stderr + written).lower()


class TestTheScopeMarkOfTheDeclaredKeys:
    """A fix of a key that says how a row is counted is not a change of the scope,
    unless it is made under data_fit (ADR-0101)."""

    @pytest.mark.parametrize(
        ("lens", "key", "value"),
        [
            ("grain", "grain_keys", ["loan_id"]),
            ("denominator", "denominator_count", {"expected": 10, "tolerance": 0.1}),
        ],
    )
    def test_a_counting_key_added_under_its_own_lens_does_not_mark(
        self, insight: Path, data_dir: Path, lens: str, key: str, value: object
    ) -> None:
        design_id = _probed(insight, data_dir)
        new = {**SCOPE, key: value}
        _self_check(insight, design_id, _payload(**{lens: _fixed(data_scope=new)}))
        assert [c.field for c in _changes(insight, design_id, lens)] == [
            f"data_scope.{key}"
        ]
        assert not _scope_marked(insight, design_id)

    def test_a_counting_key_added_under_data_fit_marks(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        new = {**SCOPE, "grain_keys": ["loan_id"]}
        _self_check(insight, design_id, _payload(data_fit=_fixed(data_scope=new)))
        assert _scope_marked(insight, design_id)

    def test_a_key_that_selects_rows_marks_under_any_lens(
        self, insight: Path, data_dir: Path
    ) -> None:
        design_id = _probed(insight, data_dir)
        new = {**SCOPE, "max_dropped_share": 0.1}
        _self_check(insight, design_id, _payload(grain=_fixed(data_scope=new)))
        assert _scope_marked(insight, design_id)

    def test_a_fix_of_the_three_sentences_keeps_the_declared_keys(
        self, insight: Path, data_dir: Path
    ) -> None:
        # ADR-0101 7: the self-check writes through the same merge as update.
        design_id = _probed(insight, data_dir)
        design_io.update_design(
            design_id, {"data_scope": {**SCOPE, "grain_keys": ["loan_id"]}}, insight
        )
        design_precheck.record_probe(design_id, insight)
        new = {**SCOPE, "population": "loans of fiscal 2026"}
        _self_check(insight, design_id, _payload(data_fit=_fixed(data_scope=new)))
        on_file = design_io.load_design(design_id, insight)["data_scope"]
        assert on_file == {**new, "grain_keys": ["loan_id"]}
        assert [c.field for c in _changes(insight, design_id, "data_fit")] == [
            "data_scope.population"
        ]
