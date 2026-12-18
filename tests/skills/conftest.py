"""Fixtures shared by the structure tests of the skills."""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import design_io, design_journal, tree_io
from skills._shared.delegation_io import delegate
from tests._runs import ran
from tests.tree_io._support import (
    AIM,
    ALL_GATES,
    ROOT_QUESTION,
    _add,
    _design,
    _stamped,
)


@pytest.fixture
def awaiting(tmp_path: Path) -> Path:
    """LIB-H01 on LIB-Q02 and LIB-H02 on LIB-Q03, every gate delegated, both awaiting their reflection."""
    base = tmp_path / ".insight"
    tree_io.create_tree(theme_id="LIB", question=ROOT_QUESTION, aim=AIM, base_dir=base)
    for node_id in ("LIB-Q02", "LIB-Q03"):
        _add(base, question=f"{node_id} の問い")
        design_id = _design(base)
        tree_io.link_design("LIB", node_id, design_id, base_dir=base)
        design_journal.write_journal(
            design_id,
            {
                "events": [
                    {
                        "id": f"{design_id}-E01",
                        "type": "observe",
                        "content": "期限切れの割合が下がった",
                    }
                ]
            },
            base_dir=base,
        )
        design_io.transition_status(design_id, "analyzing", base)
        _stamped(base, [design_id])
        # It ran through design_io run and broke nothing (ADR-0100).
        ran(base, [design_id])
    tree_io.decide(
        "LIB", kind="start", node_id="LIB-Q02", reason="最初に", base_dir=base
    )
    delegate(
        "LIB", gates=ALL_GATES, until={"kind": "rounds", "rounds": 5}, base_dir=base
    )
    return base
