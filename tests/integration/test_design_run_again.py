"""``design_io run-again`` with the real ``uv run`` and a notebook that reads a CSV (Story 41.10).

A design that reads one local CSV runs twice on the same input: a notebook
that computes the same numbers holds layer D, and one that draws random numbers
with no seed breaks it, which the check then reads as a difference. A design
that reads BigQuery is never run again. Skipped without the ``notebook`` extra
(pandas), as the other runs of a real notebook are.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("pandas")

from insight_blueprint.models.check import CheckResult  # noqa: E402
from skills._shared import catalog_io, design_io, design_run  # noqa: E402
from skills._shared._atomic import atomic_write_yaml  # noqa: E402
from tests.integration._check import invariants_of_the_check  # noqa: E402

DESIGN_ID = "LOANS"

# The cells of the contract; the data_load cell reads the CSV of the catalog.
NOTEBOOK = """# %% imports
import json
from pathlib import Path

import numpy as np
import pandas as pd

from insight_blueprint.lineage import LineageSession, tracked_pipe

# %% data_load
raw_df = pd.read_csv("data/loans.csv")
session = LineageSession(name="LOANS-analysis", design_id="LOANS")

# %% data_prep
def keep_all(df):
    return df


df_clean = raw_df.pipe(tracked_pipe(keep_all, reason="keep every row", session=session))

# %% analysis
a = df_clean.loc[df_clean["group"] == "A", "value"]
b = df_clean.loc[df_clean["group"] == "B", "value"]
diff = float(b.mean() - a.mean()) + NOISE
judgment = "supported" if diff >= 5.0 else "inconclusive"
results = {
    "hypothesis_direction": judgment,
    "metrics": {
        "mean_diff": {
            "value": diff,
            "support_line": 5.0,
            "reject_line": 1.0,
            "judgment": judgment,
            "sample_size": int(len(a) + len(b)),
        }
    },
}

# %% viz
figure_manifest = []

# %% verdict
verdict = {"metrics": results["metrics"], "figures": figure_manifest}
Path(".insight/notebooks/LOANS_verdict.json").write_text(json.dumps(verdict))

# %% lineage
session.close(raw_df=raw_df, df_clean=df_clean, results=results)
"""
SAME = "0.0"
# A draw with no seed: each run adds another number.
UNSEEDED = "float(np.random.default_rng().normal(0.0, 0.001))"
# No random call, so layer B sees nothing: only the run again tells.
CLOCK = "__import__('time').perf_counter_ns() % 997 / 1e6 + 1e-9"


CSV = {"type": "csv", "connection": {"file_path": "data/loans.csv"}}
BIGQUERY = {
    "type": "sql",
    "connection": {
        "provider": "bigquery",
        "project": "p",
        "dataset": "d",
        "table": "t",
    },
}


@pytest.fixture
def local(tmp_path: Path) -> Path:
    return _with_design(tmp_path, CSV)


def _with_design(tmp_path: Path, source: dict) -> Path:
    base = tmp_path / ".insight"
    for folder in ("designs", "notebooks", "lineage"):
        (base / folder).mkdir(parents=True)
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "loans.csv").write_text(
        "group,value\nA,10\nA,12\nB,20\nB,22\n", encoding="utf-8"
    )
    catalog_io.create_source(
        id="loans",
        name="loans",
        description="a synthetic table of loans",
        base_dir=base,
        **source,
    )
    made = design_io.create_design(
        theme_id="LIB",
        title="Group B has a higher mean",
        hypothesis_statement="Group B has a higher mean value than group A",
        hypothesis_background="A synthetic CSV",
        methodology={"method": "difference of means"},
        metrics=[
            {
                "target": "mean_diff",
                "tier": "primary",
                "comparison": "supported at 5.0 or more, rejected under 1.0",
            }
        ],
        source_ids=["loans"],
        base_dir=base,
    )
    # The notebook writes the verdict of LOANS.
    (base / "designs" / f"{made['id']}_hypothesis.yaml").unlink()
    atomic_write_yaml(
        base / "designs" / f"{DESIGN_ID}_hypothesis.yaml", {**made, "id": DESIGN_ID}
    )
    design_io.transition_status(DESIGN_ID, "analyzing", base)
    return base


def _write(base: Path, noise: str) -> None:
    (base / "notebooks" / f"{DESIGN_ID}.py").write_text(
        NOTEBOOK.replace("NOISE", noise), encoding="utf-8"
    )


def _layer_d(result: dict) -> list[tuple[str, str, dict]]:
    return [
        (r["kind"], r["outcome"], r["observed"])
        for r in result["results"]
        if r["layer"] == "D"
    ]


def test_a_notebook_that_computes_the_same_numbers_holds(local: Path) -> None:
    _write(local, SAME)
    first = design_run.run_notebook(DESIGN_ID, local)
    assert first["exit_code"] == 0 and _layer_d(first) == [
        ("not_run_again_yet", "not_checkable", {})
    ]

    again = design_run.run_again(DESIGN_ID, local)

    assert again["ran_again"] is True and again["run"] == 2
    assert _layer_d(again) == [
        (
            "same_verdict_again",
            "held",
            {"metrics_moved": 0, "parts_moved": 0, "verdict_unread": 0},
        )
    ]
    assert invariants_of_the_check(local, DESIGN_ID).result is CheckResult.agrees
    # The files stay, so the call of the next check runs nothing.
    assert design_run.run_again(DESIGN_ID, local)["not_run_because"] == "ran_again"


def test_a_draw_with_no_seed_breaks_and_the_check_says_so(local: Path) -> None:
    _write(local, UNSEEDED)
    design_run.run_notebook(DESIGN_ID, local)

    again = design_run.run_again(DESIGN_ID, local)

    assert _layer_d(again) == [
        (
            "same_verdict_again",
            "broken",
            {"metrics_moved": 1, "parts_moved": 0, "verdict_unread": 0},
        )
    ]
    # Layer B already found the draw with no seed in run 1, which is the base.
    assert again["standing"] == "broken" and again["base_run"] == 1
    assert {b["kind"] for b in again["broken"]} == {
        "seeded_random",
        "same_verdict_again",
    }
    item = invariants_of_the_check(local, DESIGN_ID)
    assert item.result is CheckResult.differs
    assert "同じ分析コードを同じデータで実行し直すと、結果が変わった" in item.note


def test_a_number_that_moves_with_no_random_call_is_caught_by_the_run_again_alone(
    local: Path,
) -> None:
    _write(local, CLOCK)
    first = design_run.run_notebook(DESIGN_ID, local)
    assert first["broken"] == []

    again = design_run.run_again(DESIGN_ID, local)

    assert [b["kind"] for b in again["broken"]] == ["same_verdict_again"]
    # The run again is the first run that broke, so later fixes are read against it.
    assert again["base_run"] == 2


def test_a_design_that_reads_bigquery_is_never_run_again(tmp_path: Path) -> None:
    base = _with_design(tmp_path, BIGQUERY)
    _write(base, SAME)
    first = design_run.run_notebook(DESIGN_ID, base)

    again = design_run.run_again(DESIGN_ID, base)

    assert _layer_d(first) == [("source_not_local", "not_checkable", {})]
    assert again == {
        "design_id": DESIGN_ID,
        "ran_again": False,
        "not_run_because": "not_local",
    }
    log = design_run.load_runs(DESIGN_ID, base)
    assert log is not None and len(log.runs) == 1
    item = invariants_of_the_check(base, DESIGN_ID)
    assert (
        "同じ入力での実行し直し（手元に無いデータソースを読むので、しない）"
        in item.note
    )
