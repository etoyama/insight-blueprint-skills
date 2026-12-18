"""The flow of Epic 41 end to end, across its Stories (ADR-0090).

A synthetic theme (LIB) whose design reads one local CSV runs a real notebook
through the commands in the order the procedures call them: ``design_io run``
records layers A, B, C and E, the check reads the item of the invariants,
a fix of a kind an agent may make holds against the base run, ``design_io
run-again`` holds layer D, and a delegated conclusion is refused or written.
The stops of a fix (ADR-0102 8), a break of a declaration up to the analysis
note after the analyst's conclusion, and the page to upload with its scan
come after. Skipped without the ``notebook`` extra (pandas), as the other runs
of a real notebook are.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("pandas")

from tests._tree_page import by_id, parse, squash  # noqa: E402
from tests.integration._check import READ  # noqa: E402
from tests.test_design_io_not_used_yet import _cli  # noqa: E402
from tests.tree_io._support import _judged, _run_cli, _stamped  # noqa: E402

DESIGN_ID = "LIB-H01"
CSV = (
    "hold_id,ready_on,group,wait\n"
    "1,2025-04-01,A,10\n2,2025-05-01,A,12\n3,2025-06-01,A,11\n"
    "4,2025-07-01,B,21\n5,2025-08-01,B,22\n6,2025-09-01,B,20\n"
)
SCOPE = {
    "population": "取り置いた予約",
    "grain": "予約1件",
    "denominator": "取り置いた予約の全件",
    "grain_keys": ["hold_id"],
}
METRICS = [
    {
        "target": "Y",
        "tier": "primary",
        "comparison": "supported at 15 days or more",
        "aggregation": "mean",
    }
]
# The cells of the contract; data_load reads the CSV the precheck read. Two
# draws feed the p value, each seeded or not by its hole; SUPPORT is the line.
NOTEBOOK = """# %% imports
import json
from pathlib import Path

import numpy as np
import pandas as pd

from insight_blueprint.lineage import LineageSession, tracked_pipe

# %% data_load
raw_df = pd.read_csv("data/lib_checked.csv")
session = LineageSession(name="LIB-H01-analysis", design_id="LIB-H01")

# %% data_prep
def keep_all(df):
    return df


df_clean = raw_df.pipe(tracked_pipe(keep_all, reason="keep every row", session=session))
session.mark("denominator")

# %% analysis
def mean_of(rows):
    return {"aggregation": "mean", "total": float(rows["wait"].sum()), "count": int(len(rows))}


first = abs(float(np.random.default_rng(SEED_A).normal(0.0, 0.001)))
second = abs(float(np.random.default_rng(SEED_B).normal(0.0, 0.001)))
value = float(df_clean["wait"].mean())
judgment = "supported" if value >= SUPPORT else "inconclusive"
results = {
    "hypothesis_direction": judgment,
    "metrics": {
        "Y": {
            "value": value,
            "support_line": SUPPORT,
            "reject_line": 1.0,
            "judgment": judgment,
            "p_value": 0.01 + first + second,
            "sample_size": int(len(df_clean)),
            "material": mean_of(df_clean),
            "by": ["group"],
            "groups": [
                {
                    "group": [name],
                    "value": float(rows["wait"].mean()),
                    "sample_size": int(len(rows)),
                    "material": mean_of(rows),
                }
                for name, rows in df_clean.groupby("group")
            ],
        }
    },
}

# %% viz
figure_manifest = []

# %% verdict
verdict = {"conclusion": "c", "metrics": results["metrics"], "figures": figure_manifest}
Path(".insight/notebooks/LIB-H01_verdict.json").write_text(json.dumps(verdict))

# %% lineage
session.close(raw_df=raw_df, df_clean=df_clean, results=results)
"""
MEAN = 'value = float(df_clean["wait"].mean())\n'
SWALLOWED = f"try:\n    {MEAN}except ValueError:\n    value = 0.0\n"
UNSEEDED = {"SEED_A": "", "SEED_B": "", "SUPPORT": "15.0"}
# F2: a seed added to each draw that had none, in one change.
SEEDED = UNSEEDED | {"SEED_A": "7", "SEED_B": "8"}
# What the base reads in the words of the record: the fixable break and the rest held.
BASE_BREAK = {"layer": "B", "kind": "seeded_random", "fixable_by": "F2"}


def _notebook(base: Path, holes: dict[str, str], text: str = NOTEBOOK) -> None:
    for hole, value in holes.items():
        text = text.replace(hole, value)
    notebooks = base / "notebooks"
    notebooks.mkdir(exist_ok=True)
    (notebooks / f"{DESIGN_ID}.py").write_text(text, encoding="utf-8")


def _call(
    base: Path, command: str, *more: str, payload: dict | None = None
) -> subprocess.CompletedProcess[str]:
    return _cli(
        command, "--base-dir", str(base), "--id", DESIGN_ID, *more, payload=payload
    )


def _io(base: Path, command: str, *more: str, payload: dict | None = None) -> dict:
    """``design_io <command> --id LIB-H01`` as the procedures call it; its JSON."""
    done = _call(base, command, *more, payload=payload)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _check(base: Path) -> dict:
    """``design_io check`` as a check agent sends it: it agrees on what it reads."""
    now = _io(base, "checked")
    digests = ("verdict_digest", "design_digest", "notebook_digest")
    payload = {
        "checked_by": "check_agent",
        **{k: now[k] for k in digests},
        "items": [{"subject": s, "result": "agrees"} for s in READ],
    }
    check = _io(base, "check", payload=payload)
    assert check["checked"] is True
    return check


def _invariants(check: dict) -> dict:
    [item] = [i for i in check["items"] if i["subject"] == "invariants"]
    return item


def _outcomes(run: dict, layer: str) -> set[str]:
    return {r["outcome"] for r in run["results"] if r["layer"] == layer}


def _broken(run: dict) -> list[dict]:
    return [{k: b[k] for k in ("layer", "kind", "fixable_by")} for b in run["broken"]]


def _conclude(base: Path) -> subprocess.CompletedProcess[str]:
    judgment_id = _judged(base, "endings", [DESIGN_ID])
    payload = {"content": "B は長く待つ", "delegated": judgment_id}
    return _call(base, "conclude-delegated", payload=payload)


def _put_the_base_back(base: Path) -> None:
    # The procedure copies the notebook of the base run back (ADR-0102 8).
    shutil.copyfile(
        base / "designs" / f"{DESIGN_ID}_runs_base.py",
        base / "notebooks" / f"{DESIGN_ID}.py",
    )


@pytest.fixture
def flow(delegated: Path) -> Path:
    """LIB-H01 delegated, analysing six holds of a local CSV with a notebook whose draws have no seed."""
    # The source the precheck read, now with the six holds the notebook reads.
    (delegated.parent / "data" / "lib_checked.csv").write_text(CSV, encoding="utf-8")
    _io(delegated, "update", payload={"data_scope": SCOPE, "metrics": METRICS})
    _io(delegated, "transition", "--target", "analyzing")
    # The result the journal holds is older than any judgment written here.
    _stamped(delegated, [DESIGN_ID])
    _notebook(delegated, UNSEEDED)
    return delegated


def _base(base: Path) -> dict:
    """Run 1: the break of an unseeded draw makes it the base run."""
    run = _io(base, "run")
    assert run["exit_code"] == 0 and run["closed"] is True
    assert _broken(run) == [BASE_BREAK]
    assert run["base_run"] == 1 and run["standing"] == "broken"
    return run


class TestAFixThatHolds:
    def test_the_layers_are_read_and_a_fix_of_f2_holds_against_the_base(
        self, flow: Path
    ) -> None:
        base = _base(flow)
        # Layer A, C (the grain keys declared) and E held; D waits for a run again.
        assert _outcomes(base, "A") == {"held", "not_checkable"}
        assert _outcomes(base, "C") == {"held", "not_checkable"}
        assert _outcomes(base, "E") == {"held"}
        assert _outcomes(base, "D") == {"not_checkable"}
        assert {s["kind"]: s["count"] for s in base["scan"]}["small_group"] == 2
        # The check reads the break left as a difference, and says so.
        broke = _invariants(_check(flow))
        assert broke["result"] == "differs"
        assert broke["line"].startswith("数の確かめ: 乱数の種: 合わなかった。")

        _notebook(flow, SEEDED)
        fixed = _io(flow, "run")

        assert fixed["diff_from_base"] == ["F2"] and fixed["broken"] == []
        assert fixed["standing"] == "fixed" and fixed["stop_fixing"] == []
        assert fixed["notebook_is_base"] is False
        assert fixed["base_primary"] == fixed["primary"]

    def test_a_delegated_conclusion_waits_for_the_run_again_then_is_written(
        self, flow: Path
    ) -> None:
        _base(flow)
        _notebook(flow, SEEDED)
        _io(flow, "run")
        # The check would run it again first: until then the conclusion waits.
        waiting = _conclude(flow)
        assert waiting.returncode == 1
        assert "実行し直し（最新の実行では、まだしていない）" in waiting.stderr

        again = _io(flow, "run-again")

        assert again["ran_again"] is True and again["run"] == 3
        assert _outcomes(again, "D") == {"held"}
        check = _check(flow)
        item = _invariants(check)
        assert item["result"] == "agrees" and check["has_base_run"] is True
        assert item["note"].startswith(
            "エージェントが直して通った。直す前の分析コードは 1 番目の実行で、"
        )
        written = _conclude(flow)
        assert written.returncode == 0, written.stderr
        assert json.loads(written.stdout)["type"] == "conclude"


class TestTheStopsOfAFix:
    """ADR-0102 8: the command says when to stop and put the base back."""

    def test_a_change_outside_the_kinds_stops_and_the_base_put_back_keeps_the_reasons(
        self, flow: Path
    ) -> None:
        _base(flow)
        # Seeded, but the line moved too and a try now swallows an error.
        _notebook(flow, SEEDED | {"SUPPORT": "20.0"}, NOTEBOOK.replace(MEAN, SWALLOWED))
        moved = _io(flow, "run")
        assert moved["diff_from_base"] == ["F2", "outside"]
        assert moved["stop_fixing"] == ["outside", "primary_moved", "newly_broken"]
        assert moved["notebook_is_base"] is False

        _put_the_base_back(flow)
        back = _io(flow, "run")

        assert back["notebook_is_base"] is True and back["diff_from_base"] == []
        assert back["stop_fixing"] == moved["stop_fixing"]
        assert _broken(back) == [BASE_BREAK]
        assert _invariants(_check(flow))["result"] == "differs"
        refused = _conclude(flow)
        assert refused.returncode == 1
        assert "数の確かめ: 乱数の種: 合わなかった。" in refused.stderr

    def test_a_second_notebook_of_the_same_kind_with_the_break_left_stops(
        self, flow: Path
    ) -> None:
        _base(flow)
        _notebook(flow, UNSEEDED | {"SEED_A": "7"})
        one = _io(flow, "run")
        assert one["diff_from_base"] == ["F2"] and one["stop_fixing"] == []
        assert _broken(one) == [BASE_BREAK]

        _notebook(flow, UNSEEDED | {"SEED_B": "8"})
        two = _io(flow, "run")

        assert two["diff_from_base"] == ["F2"]
        assert two["stop_fixing"] == ["same_kind_twice"]
        _put_the_base_back(flow)
        assert _io(flow, "run")["stop_fixing"] == ["same_kind_twice"]


class TestABreakOfTheDeclaration:
    """Layer C: what the design declares does not match the data (41.3, 41.6, 41.11)."""

    @pytest.fixture
    def declared(self, flow: Path) -> Path:
        scope = SCOPE | {"denominator_count": {"expected": 60, "tolerance": 0.0}}
        _io(flow, "update", payload={"data_scope": scope})
        _notebook(flow, SEEDED)
        run = _io(flow, "run")
        assert [(b["kind"], b["fixable_by"]) for b in run["broken"]] == [
            ("denominator_count", None)
        ]
        assert _io(flow, "run-again")["ran_again"] is True
        return flow

    def test_the_check_says_to_fix_the_design_and_a_delegated_conclusion_is_refused(
        self, declared: Path
    ) -> None:
        item = _invariants(_check(declared))
        assert item["result"] == "differs"
        assert "分析設計の値は /analysis-design で直す。" in item["note"]
        assert "直すまでは「このまま読む」と答えてよい。" in item["note"]

        refused = _conclude(declared)

        assert refused.returncode == 1
        assert item["line"] in refused.stderr

    def test_once_the_analyst_concluded_the_note_leaves_out_the_answer_it_allowed(
        self, declared: Path
    ) -> None:
        _check(declared)
        _io(declared, "transition", "--target", "supported")

        done = _run_cli(declared, "render", "--design", DESIGN_ID)

        assert done.returncode == 0, done.stderr
        page = parse(Path(json.loads(done.stdout)["path"]).read_text("utf-8"))
        text = squash(by_id(page, f"note-{DESIGN_ID}-check").text())
        assert "分析設計の値は /analysis-design で直す。" in text
        assert "「このまま読む」と答えてよい" not in text


def test_the_page_to_upload_lists_the_small_groups_of_the_run(flow: Path) -> None:
    _notebook(flow, SEEDED)
    _io(flow, "run")

    done = _run_cli(flow, "render", "--theme", "LIB", "--upload")

    assert done.returncode == 0, done.stderr
    scan = json.loads(done.stdout)["scan"]
    assert [s["kind"] for s in scan if DESIGN_ID in s["place"]] == ["small_group"] * 2
