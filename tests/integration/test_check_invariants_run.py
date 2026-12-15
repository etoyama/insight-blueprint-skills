"""The check reads the runs ``design_io run`` recorded (Epic 41, Story 41.6).

A real notebook runs in a real ``uv run`` subprocess, then ``design_io check``
records the check. Skipped when the optional ``notebook`` extra (pandas) is not
installed, as the other runs are.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("pandas")

from insight_blueprint.models.check import CheckResult, CheckSubject  # noqa: E402
from skills._shared import design_check, design_io, design_run  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "sample_notebook.py"
CLOSING_CALL = "\nsession.close(raw_df=raw_df, df_clean=df_clean, results=results)\n"
READ = (
    "population",
    "grain",
    "denominator",
    "extraction",
    "compared_against",
    "criterion",
)


def _project(tmp_path: Path, **declared: object) -> tuple[Path, str]:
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
        data_scope={"population": "rows", "grain": "row", "denominator": "none"}
        | declared,
        base_dir=base,
    )
    design_io.transition_status(made["id"], "analyzing", base)
    text = FIXTURE.read_text(encoding="utf-8") + CLOSING_CALL
    for old, new in (
        (
            'Path("verdict.json")',
            f'Path(".insight/notebooks/{made["id"]}_verdict.json")',
        ),
        ('output_path="lineage.mmd"', 'output_path=".insight/lineage/lineage.mmd"'),
    ):
        text = text.replace(old, new)
    (base / "notebooks" / f"{made['id']}.py").write_text(text, encoding="utf-8")
    return base, made["id"]


def _invariants(base: Path, design_id: str) -> design_check.CheckItem:
    reading = design_check.check_reading(design_id, base)
    payload = {
        "checked_by": "check_agent",
        "verdict_digest": reading.verdict_digest,
        "design_digest": reading.design_digest,
        "notebook_digest": reading.notebook_digest,
        "items": [{"subject": s, "result": "agrees"} for s in READ],
    }
    check = design_check.record_check(design_id, payload, base).check
    assert check is not None
    [item] = [i for i in check.items if i.subject is CheckSubject.invariants]
    return item


def test_a_run_that_held_reads_as_agreeing(tmp_path: Path) -> None:
    base, design_id = _project(tmp_path)
    assert design_run.run_notebook(design_id, base)["closed"] is True
    assert _invariants(base, design_id).result is CheckResult.agrees


def test_a_break_of_a_declaration_reads_as_a_difference(tmp_path: Path) -> None:
    # The sample holds two rows of group A: the key is not unique.
    base, design_id = _project(tmp_path, grain_keys=["group"])
    design_run.run_notebook(design_id, base)
    item = _invariants(base, design_id)
    assert item.result is CheckResult.differs
    assert "キーの重複: 合わなかった。" in item.note


def test_a_notebook_changed_after_its_run_reads_as_not_run(tmp_path: Path) -> None:
    base, design_id = _project(tmp_path)
    design_run.run_notebook(design_id, base)
    notebook = base / "notebooks" / f"{design_id}.py"
    notebook.write_text(notebook.read_text("utf-8") + "\n# by hand\n", "utf-8")
    item = _invariants(base, design_id)
    assert item.result is CheckResult.differs
    assert "実行し直すと確かめられる" in item.note
