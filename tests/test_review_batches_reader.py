"""``_reviews.yaml`` has one reader: ``design_io list-reviews`` and the analysis note read the same batches (#254).

Both skip a line they cannot read and order the batches by the ISO text of
``created_at``, newest first, so the command and the note never disagree on
which batches there are or on their order. Synthetic data only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import design_io
from skills._shared.design_note_read import load_design_note

_MIXED = """\
batches:
- id: RB-quoted
  design_id: {id}
  status_after: revision_requested
  created_at: '2026-11-24T10:00:00+09:00'
  comments:
  - comment: 区間が広すぎる
- broken
- id: RB-unquoted
  design_id: {id}
  status_after: in_review
  created_at: 2026-11-22T10:00:00+09:00
  comments:
  - comment: 分母が違う
  - target_section: metrics
- id: RB-no-comment
  comments: []
"""


@pytest.fixture
def design(tmp_path: Path) -> tuple[Path, str]:
    insight = tmp_path / ".insight"
    (insight / "designs").mkdir(parents=True)
    design_id = design_io.create_design(
        theme_id="LIB",
        title="館ごとの期限切れ",
        hypothesis_statement="延ばすと減る",
        hypothesis_background="7日で多い",
        base_dir=insight,
    )["id"]
    path = insight / "designs" / f"{design_id}_reviews.yaml"
    path.write_text(_MIXED.format(id=design_id), encoding="utf-8")
    return insight, design_id


def test_the_command_skips_what_it_cannot_read_and_orders_by_time(
    design: tuple[Path, str],
) -> None:
    insight, design_id = design

    listed = design_io.list_review_batches(design_id, base_dir=insight)

    assert [b["id"] for b in listed] == ["RB-quoted", "RB-unquoted"]
    assert listed[1]["created_at"] == "2026-11-22T10:00:00+09:00"
    assert listed[1]["comments"] == [{"comment": "分母が違う"}]


def test_the_note_reads_the_same_batches_in_the_same_order(
    design: tuple[Path, str],
) -> None:
    insight, design_id = design

    listed = design_io.list_review_batches(design_id, base_dir=insight)
    noted = load_design_note(design_id, base_dir=insight).reviews

    assert [b.id for b in noted] == [b["id"] for b in listed]
    assert [len(b.comments) for b in noted] == [len(b["comments"]) for b in listed]


def test_the_command_reads_no_link(tmp_path: Path, design: tuple[Path, str]) -> None:
    insight, design_id = design
    path = insight / "designs" / f"{design_id}_reviews.yaml"
    outside = tmp_path / "outside.yaml"
    outside.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.unlink()
    path.symlink_to(outside)

    with pytest.raises(ValueError, match="link"):
        design_io.list_review_batches(design_id, base_dir=insight)
