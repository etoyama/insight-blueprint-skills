"""``design_io run`` with the real ``uv run`` and a real notebook subprocess (Epic 41, Story 41.1).

Skipped when the optional ``notebook`` extra (pandas) is not installed, as the
contract test is.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("pandas")

import yaml  # noqa: E402

from insight_blueprint.models.check import CheckResult  # noqa: E402
from insight_blueprint.models.design import AnalysisDesign  # noqa: E402
from skills._shared import design_io, design_journal, design_run  # noqa: E402
from skills._shared._atomic import atomic_write_yaml  # noqa: E402
from skills._shared.notebook_files import verdict_path  # noqa: E402
from tests.integration._check import invariants_of_the_check  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "sample_notebook.py"
DESIGN_ID = "SAMPLE"


@pytest.fixture
def insight(tmp_path: Path) -> Path:
    base = tmp_path / ".insight"
    for folder in ("designs", "notebooks", "lineage"):
        (base / folder).mkdir(parents=True)
    made = design_io.create_design(
        theme_id="LIB",
        title="Group B has a higher mean",
        hypothesis_statement="Group B has a higher mean value than group A",
        hypothesis_background="The sample notebook",
        methodology={"method": "difference of means"},
        metrics=[
            {
                "target": "mean_diff",
                "tier": "primary",
                "comparison": "supported at 5.0 or more, rejected under 1.0",
            }
        ],
        data_scope={"population": "rows", "grain": "row", "denominator": "none"},
        base_dir=base,
    )
    (base / "designs" / f"{made['id']}_hypothesis.yaml").unlink()
    design = {**made, "id": DESIGN_ID}
    atomic_write_yaml(base / "designs" / f"{DESIGN_ID}_hypothesis.yaml", design)
    design_io.transition_status(DESIGN_ID, "analyzing", base)
    return base


def _repoint(text: str) -> str:
    """Send the three outputs of the fixture under .insight/, where the note reads them."""
    for old, new in (
        ('Path("verdict.json")', 'Path(".insight/notebooks/SAMPLE_verdict.json")'),
        (
            'fig.savefig("SAMPLE_fig01.png"',
            'fig.savefig(".insight/notebooks/SAMPLE_fig01.png"',
        ),
        ('output_path="lineage.mmd"', 'output_path=".insight/lineage/lineage.mmd"'),
    ):
        assert old in text, old
        text = text.replace(old, new)
    return text


def _write_notebook(insight: Path, text: str) -> Path:
    path = insight / "notebooks" / f"{DESIGN_ID}.py"
    path.write_text(text, encoding="utf-8")
    return path


def test_the_sample_notebook_runs_and_the_run_is_recorded(insight: Path) -> None:
    notebook = _write_notebook(insight, _repoint(FIXTURE.read_text(encoding="utf-8")))
    result = design_run.run_notebook(DESIGN_ID, insight)
    assert result["exit_code"] == 0
    assert result["wrote_verdict"] is True
    # The fixture has no closing call yet (Story 41.3).
    assert result["closed"] is False
    assert result["primary"] == [
        {"value": 9.0, "judgment": "supported", "sample_size": 3}
    ]
    record = yaml.safe_load(
        (insight / "designs" / f"{DESIGN_ID}_runs.yaml").read_text("utf-8")
    )
    assert [run["number"] for run in record["runs"]] == [1]
    log = design_run.load_runs(DESIGN_ID, insight)
    assert log is not None
    design = design_io.load_design(DESIGN_ID, insight)
    verdict = verdict_path(DESIGN_ID, insight).read_bytes()
    assert log.is_current(
        verdict=verdict, notebook=notebook.read_bytes(), design=design
    )


def test_the_notebook_reads_the_scope_and_hands_a_capture_over(insight: Path) -> None:
    _write_notebook(
        insight,
        "\n".join(
            [
                "import json",
                "from pathlib import Path",
                "from insight_blueprint.lineage import channel",
                "from insight_blueprint.models.run import InvariantResult, RunCapture",
                "scope = channel.declared_scope()",
                "broken = InvariantResult(layer='C', kind='grain_unique',",
                "    label='user_id', outcome='broken', observed={'duplicated': 2})",
                "assert channel.hand_over(RunCapture(declared=[broken]))",
                "Path('.insight/notebooks/SAMPLE_verdict.json').write_text(",
                "    json.dumps({'conclusion': scope.model_dump_json(), 'metrics': {}}))",
                "",
            ]
        ),
    )
    result = design_run.run_notebook(DESIGN_ID, insight)
    assert result["exit_code"] == 0 and result["closed"] is True
    assert [r["kind"] for r in result["broken"]] == ["grain_unique"]
    assert result["standing"] == "broken"
    verdict = json.loads(verdict_path(DESIGN_ID, insight).read_text("utf-8"))
    design = AnalysisDesign.model_validate(design_io.load_design(DESIGN_ID, insight))
    assert design.data_scope is not None
    assert json.loads(verdict["conclusion"]) == design.data_scope.model_dump(
        mode="json"
    )


def test_a_notebook_that_raises_is_still_recorded(insight: Path) -> None:
    _write_notebook(insight, "raise RuntimeError('boom')\n")
    result = design_run.run_notebook(DESIGN_ID, insight)
    assert result["exit_code"] != 0
    log = design_run.load_runs(DESIGN_ID, insight)
    assert log is not None
    assert log.run(1).verdict_digest is None


def test_the_run_of_the_sample_notebook_holds_the_invariants_it_can_check(
    insight: Path,
) -> None:
    _write_notebook(insight, _repoint(FIXTURE.read_text(encoding="utf-8")))
    result = design_run.run_notebook(DESIGN_ID, insight)
    rows = {(r["layer"], r["kind"]): r["outcome"] for r in result["results"]}
    assert rows == {
        ("A", "finite_values"): "held",
        ("A", "interval_bounds"): "held",
        # The sample writes no p-value, and no closing call hands a direction over.
        ("A", "p_value_range"): "not_checkable",
        ("A", "judgment_between_lines"): "held",
        ("A", "hypothesis_direction"): "not_checkable",
        ("A", "sample_size_integer"): "held",
        ("B", "join_cardinality"): "held",
        ("B", "expanding_steps"): "held",
        ("B", "no_try"): "held",
        ("B", "tracked_row_drops"): "held",
        ("B", "seeded_random"): "held",
        # The sample has no closing call to hand the steps over, and no material.
        ("B", "step_chain"): "not_checkable",
        ("B", "rows_grow_when_declared"): "not_checkable",
        ("B", "join_expectation"): "not_checkable",
        ("E", "material_value"): "not_checkable",
        ("E", "groups_add_up"): "not_checkable",
        ("E", "denominator_rows"): "not_checkable",
        # The design names no source, so nothing tells that it reads a local one.
        ("D", "same_verdict_again"): "not_checkable",
    }


def test_the_run_records_the_kinds_and_counts_of_the_scan_and_no_value(
    insight: Path,
) -> None:
    """Story 41.8, US-4 AC 5: the record keeps the kind and the count only."""
    email = "hanako.yamada@example.co.jp"
    text = _repoint(FIXTURE.read_text(encoding="utf-8"))
    # The data-load cell holds the connection values and is never shown or scanned.
    text = text.replace(
        "# %% data_load\n", '# %% data_load\nSOURCE = "/Users/hanako/data.csv"\n'
    )
    text = text.replace("# %% data_prep\n", f'# %% data_prep\nOWNER = "{email}"\n')
    _write_notebook(insight, text)

    result = design_run.run_notebook(DESIGN_ID, insight)

    # Groups A and B of the fixture are measured on 2 and 1 rows.
    assert result["scan"] == [
        {"kind": "secret", "count": 0},
        {"kind": "personal", "count": 1},
        {"kind": "connection", "count": 0},
        {"kind": "small_group", "count": 2},
    ]
    record = (insight / "designs" / f"{DESIGN_ID}_runs.yaml").read_text("utf-8")
    for value in (email, "hanako", "AKIA"):
        assert value not in record


# Story 41.3: the closing call hands the command layer C.

CLOSING_CALL = "\nsession.close(raw_df=raw_df, df_clean=df_clean, results=results)\n"


def _declare(insight: Path, **keys: object) -> None:
    path = insight / "designs" / f"{DESIGN_ID}_hypothesis.yaml"
    design = yaml.safe_load(path.read_text("utf-8"))
    design["data_scope"].update(keys)
    atomic_write_yaml(path, design)


def _layer_c(insight: Path) -> dict[tuple[str, str], str]:
    record = yaml.safe_load(
        (insight / "designs" / f"{DESIGN_ID}_runs.yaml").read_text("utf-8")
    )
    run = record["runs"][0]
    assert run["closed"] is True
    return {
        (r["kind"], r["label"]): r["outcome"]
        for r in run["results"]
        if r["layer"] == "C"
    }


def test_a_closed_notebook_hands_over_the_layer_c_results(insight: Path) -> None:
    _declare(
        insight,
        grain_keys=["group"],
        ranges={"value": {"min": 0, "max": 100}},
        max_dropped_share=0.25,
    )
    text = _repoint(FIXTURE.read_text(encoding="utf-8")) + CLOSING_CALL
    _write_notebook(insight, text)
    result = design_run.run_notebook(DESIGN_ID, insight)
    assert result["exit_code"] == 0 and result["closed"] is True
    layer_c = _layer_c(insight)
    assert layer_c[("grain_unique", "")] == "broken"
    assert layer_c[("grain_no_missing", "group")] == "held"
    assert layer_c[("value_range", "value")] == "held"
    assert layer_c[("dropped_share", "")] == "held"
    assert layer_c[("period_within", "")] == "not_checkable"
    assert [r["kind"] for r in result["broken"]] == ["grain_unique"]


def test_a_design_without_declared_keys_breaks_nothing(insight: Path) -> None:
    text = _repoint(FIXTURE.read_text(encoding="utf-8")) + CLOSING_CALL
    _write_notebook(insight, text)
    design_run.run_notebook(DESIGN_ID, insight)
    layer_c = _layer_c(insight)
    assert layer_c and set(layer_c.values()) == {"not_checkable"}


def test_a_notebook_that_does_not_close_is_not_closed(insight: Path) -> None:
    _declare(insight, grain_keys=["group"])
    _write_notebook(insight, _repoint(FIXTURE.read_text(encoding="utf-8")))
    result = design_run.run_notebook(DESIGN_ID, insight)
    assert result["closed"] is False


def test_a_notebook_that_hands_another_table_to_close_breaks(insight: Path) -> None:
    text = (
        _repoint(FIXTURE.read_text(encoding="utf-8"))
        + "\nsession.close(raw_df=raw_df, df_clean=df_clean.copy(), results=results)\n"
    )
    _write_notebook(insight, text)
    design_run.run_notebook(DESIGN_ID, insight)
    layer_c = _layer_c(insight)
    assert layer_c[("close_reads_the_notebook_tables", "df_clean")] == "broken"


# --- Story 41.7: the command tells the kinds of a fix --------------------------

_FIX_NOTEBOOK = """# %% imports
import json
from pathlib import Path

import pandas as pd

from insight_blueprint.lineage import LineageSession, tracked_pipe

# %% data_load
raw_df = pd.DataFrame({"group": ["A", "A", "B", "B"], "value": [10.0, 12.0, 20.0, 22.0]})
regions = pd.DataFrame({"group": ["A", "B"], "region": ["east", "west"]})
session = LineageSession(name="SAMPLE-analysis", design_id="SAMPLE")

# %% data_prep
def add_region(df):
    return JOIN


PREP_EXTRA
df_clean = raw_df.pipe(tracked_pipe(add_region, reason="add the region", session=session))

# %% analysis
a = df_clean.loc[df_clean["group"] == "A", "value"]
b = df_clean.loc[df_clean["group"] == "B", "value"]
diff = float(b.mean() - a.mean())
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
Path(".insight/notebooks/SAMPLE_verdict.json").write_text(json.dumps(verdict))

# %% lineage
session.close(raw_df=raw_df, df_clean=df_clean, results=results)
"""
_UNCHECKED = 'df.merge(regions, on="group", how="left")'
_COUNTED = 'session.merge(df, regions, on="group", expect="m:1", how="left")'
_FILTER = 'raw_df = raw_df[raw_df["value"] > 10]'


def _fix_notebook(join: str, prep_extra: str = "") -> str:
    return _FIX_NOTEBOOK.replace("JOIN", join).replace("PREP_EXTRA", prep_extra)


def _standing(result: dict) -> tuple:
    return (
        result["base_run"],
        result["diff_from_base"],
        result["standing"],
        result["stop_fixing"],
    )


def test_a_join_made_a_counted_join_after_a_break_reads_as_fixed(insight: Path) -> None:
    _write_notebook(insight, _fix_notebook(_UNCHECKED))
    first = design_run.run_notebook(DESIGN_ID, insight)
    assert [(r["kind"], r["fixable_by"]) for r in first["broken"]] == [
        ("join_cardinality", "F1")
    ]
    assert _standing(first) == (1, [], "broken", [])

    _write_notebook(insight, _fix_notebook(_COUNTED))
    second = design_run.run_notebook(DESIGN_ID, insight)
    assert second["broken"] == []
    assert _standing(second) == (1, ["F1"], "fixed", [])
    # The check reads the run the command recorded: the fix is no difference.
    assert invariants_of_the_check(insight, DESIGN_ID).result is CheckResult.agrees


def test_a_filter_added_with_the_fix_is_outside_and_the_base_is_put_back(
    insight: Path,
) -> None:
    notebook = _write_notebook(insight, _fix_notebook(_UNCHECKED))
    design_run.run_notebook(DESIGN_ID, insight)

    _write_notebook(insight, _fix_notebook(_COUNTED, _FILTER))
    second = design_run.run_notebook(DESIGN_ID, insight)
    # The filter drops a row, so the sample size of the primary metric moved too.
    assert _standing(second) == (
        1,
        ["outside"],
        "outside",
        ["outside", "primary_moved"],
    )

    notebook.write_bytes(design_run.base_notebook_path(DESIGN_ID, insight).read_bytes())
    third = design_run.run_notebook(DESIGN_ID, insight)
    # The reasons stay with the base put back, so the agent does not fix again.
    assert _standing(third) == (1, [], "broken", ["outside", "primary_moved"])
    assert [r["fixable_by"] for r in third["broken"]] == ["F1"]


def test_a_design_changed_after_a_break_tells_the_notebook_is_already_the_base(
    insight: Path,
) -> None:
    notebook = _write_notebook(insight, _fix_notebook(_UNCHECKED))
    design_run.run_notebook(DESIGN_ID, insight)

    _declare(insight, grain="one row per sale")
    second = design_run.run_notebook(DESIGN_ID, insight)
    # The design is not the one of the base run: a difference with the notebook untouched.
    assert "outside" in second["diff_from_base"]
    assert "outside" in second["stop_fixing"]
    assert second["notebook_is_base"] is True

    notebook.write_bytes(design_run.base_notebook_path(DESIGN_ID, insight).read_bytes())
    third = design_run.run_notebook(DESIGN_ID, insight)
    # Putting the base back changes nothing; what the agent reads says so.
    assert third["diff_from_base"] == second["diff_from_base"]
    assert third["notebook_is_base"] is True


def test_the_first_run_after_the_analyst_answered_starts_without_a_base(
    insight: Path,
) -> None:
    _write_notebook(insight, _fix_notebook(_UNCHECKED))
    design_run.run_notebook(DESIGN_ID, insight)
    _write_notebook(insight, _fix_notebook(_COUNTED, _FILTER))
    assert design_run.run_notebook(DESIGN_ID, insight)["standing"] == "outside"
    # Run again without an answer: the difference stays (US-2 AC 3).
    assert design_run.run_notebook(DESIGN_ID, insight)["standing"] == "outside"

    design_journal.append_journal_event(
        DESIGN_ID, {"type": "reflect", "content": "read it as it is"}, insight
    )
    after = design_run.run_notebook(DESIGN_ID, insight)
    assert _standing(after) == (None, [], "untouched", [])
    log = design_run.load_runs(DESIGN_ID, insight)
    assert log is not None
    assert [run.after_answer for run in log.runs] == [False, False, False, True]


def test_a_notebook_that_stopped_before_its_verdict_is_fixed_without_a_base(
    insight: Path,
) -> None:
    # A first draft that stops on an exception gave the analyst no number yet:
    # what the agent fixes with the exception is no difference to ask about.
    stopped = _fix_notebook(_UNCHECKED).replace("# %% analysis", "# %% analysis\nboom")
    _write_notebook(insight, stopped)
    first = design_run.run_notebook(DESIGN_ID, insight)
    assert first["exit_code"] != 0 and first["wrote_verdict"] is False
    assert [r["kind"] for r in first["broken"]] == ["join_cardinality"]
    assert _standing(first) == (None, [], "broken", [])

    _write_notebook(insight, _fix_notebook(_COUNTED))
    second = design_run.run_notebook(DESIGN_ID, insight)
    assert second["wrote_verdict"] is True
    assert _standing(second) == (None, [], "untouched", [])
