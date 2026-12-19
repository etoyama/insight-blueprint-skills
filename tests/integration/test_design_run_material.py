"""``design_io run`` reads the steps, the joins and the material of a closed notebook (Epic 41, Story 41.5).

Each notebook is the same share of hits by group, with one thing done wrong.
A confirmation judges the share of the whole and writes the share of each group
as a metric of its own; an exploration whose primary metric is measured per
group is where the groups are checked to add up (notebook-contract).
Skipped when the optional ``notebook`` extra (pandas) is not installed.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("pandas")

from skills._shared import design_io, design_run  # noqa: E402
from skills._shared._atomic import atomic_write_yaml  # noqa: E402

DESIGN_ID = "SHARE"

NOTEBOOK = """
# %% imports
import json
from pathlib import Path

import pandas as pd

from insight_blueprint.lineage import LineageSession, tracked_pipe

# %% data_load
session = LineageSession(name="share", design_id="SHARE")
source = pd.DataFrame(
    {
        "branch_id": [1, 1, 2, 2, 2, 3, 3, 3, 3, 3],
        "hit": [1, 0, 1, 1, 0, 0, 0, 1, None, 0],
        "year": [2024] * 8 + [2023] * 2,
    }
)
raw_df = source  # LOAD

# %% data_prep
branches = pd.DataFrame({"branch_id": [1, 2, 3], "group": ["a", "b", None]})  # BRANCHES


def add_branch(df):
    return session.merge(df, branches, on="branch_id", expect="m:1", how="left")


df_clean = raw_df.pipe(
    tracked_pipe(lambda d: d.dropna(subset=["hit"]), reason="no hit", session=session)
).pipe(tracked_pipe(add_branch, reason="the group of each branch", session=session))
session.mark("denominator")

# %% analysis
data = df_clean  # ANALYSIS
by_group = data.groupby("group")["hit"].agg(["sum", "count"])  # GROUPBY
groups = [
    {
        "group": [str(name)],
        "value": float(row["sum"] / row["count"]),
        "sample_size": int(row["count"]),
        "material": {
            "aggregation": "ratio",
            "numerator": float(row["sum"]),
            "denominator": float(row["count"]),
        },
    }
    for name, row in by_group.iterrows()
]
value = float(data["hit"].sum() / len(data))  # VALUE
judgment = "supported" if value >= 0.5 else "rejected" if value < 0.2 else "inconclusive"
whole = {
    "aggregation": "ratio",
    "numerator": float(data["hit"].sum()),
    "denominator": float(len(data)),
}
by_group_metric = {
    "by": ["group"],
    "sample_size": len(data),
    "material": whole,
    "groups": groups,
}
results = {
    "hypothesis_direction": judgment,
    "metrics": {
        "hit_share": {
            "value": value,
            "support_line": 0.5,
            "reject_line": 0.2,
            "judgment": judgment,
            "sample_size": len(data),
            "material": whole,
        },
        "hit_share_by_group": by_group_metric,
    },
}  # RESULTS

# %% viz
figure_manifest = []

# %% verdict
verdict = {"conclusion": "c", "metrics": results["metrics"], "figures": figure_manifest}
Path(".insight/notebooks/SHARE_verdict.json").write_text(json.dumps(verdict))

# %% lineage
session.close(raw_df=raw_df, df_clean=df_clean, results=results)
"""


_BY_GROUP = {"target": "hit_share_by_group", "aggregation": "ratio"}

_CONFIRMATION = {
    "hypothesis_statement": "Half of the visits hit",
    "hypothesis_background": "A synthetic notebook",
    "metrics": [
        {
            "target": "hit_share",
            "tier": "primary",
            "aggregation": "ratio",
            "comparison": "supported at 0.5 or more, rejected under 0.2",
        },
        {**_BY_GROUP, "tier": "secondary"},
    ],
}

_EXPLORATION = {
    "analysis_intent": "exploratory",
    "exploration_question": "How do the hits split by group?",
    "exploration_background": "A synthetic notebook",
    "metrics": [{**_BY_GROUP, "tier": "primary"}],
}

# The exploration shape of the results, in place of the confirmation's: the
# metric measured per group, and no judgment or line.
_CONFIRMATION_RESULTS = NOTEBOOK[
    NOTEBOOK.index("results = {") : NOTEBOOK.index("}  # RESULTS") + len("}  # RESULTS")
]
_EXPLORATION_RESULTS = (
    _CONFIRMATION_RESULTS,
    "results = {\n"
    '    "observed_direction": "o",\n'
    '    "confidence_level": "low",\n'
    '    "metrics": {"hit_share_by_group": by_group_metric},\n'
    "}  # RESULTS",
)


def _insight(tmp_path: Path, design: dict) -> Path:
    base = tmp_path / ".insight"
    for folder in ("designs", "notebooks", "lineage"):
        (base / folder).mkdir(parents=True)
    made = design_io.create_design(
        theme_id="LIB",
        title="Hits",
        methodology={"method": "share"},
        data_scope={"population": "visits", "grain": "visit", "denominator": "visits"},
        base_dir=base,
        **design,
    )
    (base / "designs" / f"{made['id']}_hypothesis.yaml").unlink()
    atomic_write_yaml(
        base / "designs" / f"{DESIGN_ID}_hypothesis.yaml", {**made, "id": DESIGN_ID}
    )
    design_io.transition_status(DESIGN_ID, "analyzing", base)
    return base


@pytest.fixture
def insight(tmp_path: Path) -> Path:
    return _insight(tmp_path, _CONFIRMATION)


@pytest.fixture
def exploration(tmp_path: Path) -> Path:
    return _insight(tmp_path, _EXPLORATION)


def _run(insight: Path, *edits: tuple[str, str]) -> dict[tuple[str, str], dict]:
    text = NOTEBOOK
    for old, new in edits:
        assert old in text, old
        text = text.replace(old, new)
    (insight / "notebooks" / f"{DESIGN_ID}.py").write_text(text, encoding="utf-8")
    result = design_run.run_notebook(DESIGN_ID, insight)
    assert result["exit_code"] == 0 and result["closed"] is True
    return {(r["layer"], r["kind"]): r for r in result["results"] if r["layer"] in "BE"}


_STEPS_AND_MATERIAL = (
    ("B", "step_chain"),
    ("B", "rows_grow_when_declared"),
    ("B", "join_expectation"),
    ("E", "material_value"),
    ("E", "groups_add_up"),
    ("E", "denominator_rows"),
)

# Every group named: the groups split the whole.
_EVERY_GROUP = ('"group": ["a", "b", None]})  # BRANCHES', '"group": ["a", "b", "c"]})')


def _outcomes(rows: dict[tuple[str, str], dict]) -> dict[tuple[str, str], str]:
    return {key: rows[key]["outcome"] for key in _STEPS_AND_MATERIAL}


def test_a_sound_notebook_holds_every_invariant_of_the_steps_and_the_material(
    insight: Path,
) -> None:
    rows = _run(insight, _EVERY_GROUP)
    # The primary metric of a confirmation holds no groups and layer E reads
    # primary metrics only, so the sums are not checkable here (#496); they are
    # checked in an exploration below.
    outcomes = _outcomes(rows)
    assert outcomes.pop(("E", "groups_add_up")) == "not_checkable"
    assert set(outcomes.values()) == {"held"}
    assert rows[("E", "denominator_rows")]["observed"] == {
        "rows_after": 9,
        "count": 9.0,
        "denominator_off": 0,
    }


def test_a_mean_of_the_group_shares_in_place_of_the_share_breaks(
    insight: Path,
) -> None:
    rows = _run(
        insight,
        _EVERY_GROUP,
        (
            'value = float(data["hit"].sum() / len(data))  # VALUE',
            'value = float((by_group["sum"] / by_group["count"]).mean())',
        ),
    )
    assert rows[("E", "material_value")]["outcome"] == "broken"
    assert rows[("E", "material_value")]["observed"]["mismatched"] == 1


def test_a_filter_at_load_is_not_a_break_of_the_steps(insight: Path) -> None:
    rows = _run(
        insight,
        _EVERY_GROUP,
        (
            "raw_df = source  # LOAD",
            'raw_df = source.pipe(tracked_pipe(lambda d: d[d["year"] == 2024],'
            ' reason="2024 only", session=session))',
        ),
    )
    assert rows[("B", "step_chain")]["outcome"] == "held"
    assert rows[("B", "step_chain")]["observed"] == {"steps": 2, "gaps": 0}


def test_a_one_to_one_join_whose_right_keys_repeat_breaks(insight: Path) -> None:
    rows = _run(
        insight,
        (
            '"group": ["a", "b", None]})  # BRANCHES',
            '"group": ["a", "b", "c"]})\n'
            "branches = pd.concat([branches, branches.iloc[[0]]])",
        ),
        ('expect="m:1"', 'expect="1:1"'),
    )
    assert rows[("B", "join_expectation")]["outcome"] == "broken"
    # The repeated key adds the rows of branch 1 again, in a step that did not say so.
    assert rows[("B", "rows_grow_when_declared")]["outcome"] == "broken"


def test_a_drop_in_the_analysis_cell_breaks_the_denominator(insight: Path) -> None:
    # The hole layer B leaves (41.4): a drop outside data_prep, caught by the material.
    rows = _run(
        insight,
        _EVERY_GROUP,
        ("data = df_clean  # ANALYSIS", 'data = df_clean[df_clean["branch_id"] != 1]'),
    )
    assert rows[("E", "denominator_rows")]["outcome"] == "broken"
    assert rows[("B", "step_chain")]["outcome"] == "held"


def test_a_metric_with_no_material_is_not_checkable(insight: Path) -> None:
    text_edits = (
        _EVERY_GROUP,
        ('            "material": whole,\n', ""),
    )
    rows = _run(insight, *text_edits)
    assert {rows[("E", kind)]["outcome"] for _, kind in _STEPS_AND_MATERIAL[3:]} == {
        "not_checkable"
    }


def test_a_metric_measured_per_group_in_the_contract_shape_is_checked(
    exploration: Path,
) -> None:
    rows = _run(exploration, _EVERY_GROUP, _EXPLORATION_RESULTS)
    assert set(_outcomes(rows).values()) == {"held"}


def test_a_group_the_groupby_drops_unseen_breaks(exploration: Path) -> None:
    # Branch 3 has no group: groupby leaves its rows out of every group.
    rows = _run(exploration, _EXPLORATION_RESULTS)
    assert rows[("E", "groups_add_up")]["outcome"] == "broken"
    assert rows[("E", "material_value")]["outcome"] == "held"
