"""``tree_io delegate``, ``judge`` and ``handover`` with fixing the scope delegated or not.

Epic 40, Story 40.6. Test list, by the rules of US-4 AC 3 and US-5 AC 1-3 (ADR-0095 4-6):
- ``delegate`` refuses fixing the scope without the check before handing over;
- while fixing the scope is not delegated, ``judge`` refuses a check before handing
  over that names a design whose scope a fix moved, whatever its review found, and
  ``handover`` names that design in ``ask_analyst``;
- while it is delegated, the design is judged after its review, the judgment keeps
  the values before and after from the record, and only a review that touched what
  is counted or the scope holds it back;
- nobody writes the values before and after but the command;
- ``ask_analyst`` names a design a review held back as well, each with why.
Synthetic data only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import design_io, tree_io
from skills._shared.delegation_io import delegate, end_delegation, judge
from skills._shared.tree_delegation import load_delegation
from tests.tree_io._support import _add, _judgment, _run_cli, passing_checks
from tests.tree_io.test_handover_precheck import (
    NARROWED,
    SCOPE,
    _checked,
    _design,
    _source,
)

FIVE_ROUNDS = {"kind": "rounds", "rounds": 5}
BEFORE = SCOPE["population"]
AFTER = NARROWED["data_fit"]["changes"]["data_scope"]["population"]
KEPT = [
    {
        "target": "LIB-H02",
        "changes": [
            {"field": "data_scope.population", "before": BEFORE, "after": AFTER}
        ],
    }
]


@pytest.fixture
def narrowed(tree: Path) -> Path:
    """LIB-H01 as written and LIB-H02 narrowed to the data, both prechecked, to hand over."""
    data = tree.parent / "data"
    data.mkdir()
    (data / "lib_holds.csv").write_text(
        "hold_id,ready_on\n1,2025-04-01\n2,2025-10-01\n3,2026-03-31\n", "utf-8"
    )
    _source(tree, "lib_holds", "data/lib_holds.csv")
    for question in ("予約者の待ち", "曜日ごとの通知時刻"):
        _add(tree, question=question)
    tree_io.decide(
        "LIB",
        kind="start",
        node_id="LIB-Q02",
        with_node_ids=["LIB-Q03"],
        reason="互いの結果を待たない",
        base_dir=tree,
    )
    for node_id in ("LIB-Q02", "LIB-Q03"):
        design_id = _design(tree, f"{node_id} の問い", ["lib_holds"])
        tree_io.link_design("LIB", node_id, design_id, base_dir=tree)
    _checked(tree, "LIB-H01")
    _checked(tree, "LIB-H02", **NARROWED)
    return tree


def _delegated(base: Path, *gates: str) -> None:
    delegate("LIB", gates=list(gates), until=FIVE_ROUNDS, base_dir=base)


def _asked(base: Path) -> list[dict]:
    return tree_io.handover("LIB", base_dir=base)["ask_analyst"]


def _on_the_scope(target: str) -> list[dict]:
    checks = passing_checks("handover_check", ["LIB-H01", "LIB-H02"])
    for check in checks:
        if check["target"] == target:
            check["points"] = [
                {
                    "text": "1年分では、5年の推移を問う論点に答えない",
                    "touches": ["scope"],
                }
            ]
    return checks


class TestFixingTheScopeIsDelegatedOnlyBesideTheCheck:
    """US-5 AC 1."""

    def test_delegating_it_alone_is_refused_and_writes_nothing(
        self, narrowed: Path
    ) -> None:
        with pytest.raises(ValueError, match="scope_fix.*handover_check"):
            _delegated(narrowed, "scope_fix", "endings")

        assert load_delegation("LIB", narrowed) is None

    def test_delegating_it_with_the_check_is_what_the_position_reads(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "endings", "scope_fix", "handover_check")

        gates = tree_io.position("LIB", base_dir=narrowed)["delegation"]["gates"]
        assert gates == ["handover_check", "scope_fix", "endings"]

    def test_no_judgment_is_written_for_it(self, narrowed: Path) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")

        with pytest.raises(ValueError, match="scope_fix"):
            _judgment(narrowed, "scope_fix", ["LIB-H02"], [])


class TestWithoutItANarrowedDesignStaysForTheAnalyst:
    """US-4 AC 3 (ADR-0095 5): whatever the review found."""

    def test_judge_refuses_a_check_that_names_it_and_writes_nothing(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check")

        with pytest.raises(ValueError, match="LIB-H02.*scope_fix"):
            _judgment(narrowed, "handover_check", ["LIB-H01", "LIB-H02"])

        record = load_delegation("LIB", narrowed)
        assert record is not None and record.judgments() == []

    def test_the_design_as_written_is_judged_without_it(self, narrowed: Path) -> None:
        _delegated(narrowed, "handover_check")

        written = _judgment(narrowed, "handover_check", ["LIB-H01"])

        assert written["held_back"] == []
        assert "scope_changes" not in written

    def test_a_narrowed_design_whose_precheck_went_stale_is_refused_too(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check")
        design_io.update_design(
            "LIB-H02", {"methodology": {"method": "中央値の比較"}}, narrowed
        )
        named = tree_io.handover("LIB", base_dir=narrowed)["precheck_not_done"]
        assert [d["design_id"] for d in named] == ["LIB-H02"]

        with pytest.raises(ValueError, match="LIB-H02.*scope_fix"):
            _judgment(narrowed, "handover_check", ["LIB-H02"])

    def test_it_is_refused_again_once_the_analyst_took_fixing_back(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")
        _delegated(narrowed, "handover_check")

        with pytest.raises(ValueError, match="LIB-H02.*scope_fix"):
            _judgment(narrowed, "handover_check", ["LIB-H02"])

    def test_handover_names_it_for_the_analyst(self, narrowed: Path) -> None:
        _delegated(narrowed, "handover_check")

        assert _asked(narrowed) == [{"design_id": "LIB-H02", "why": ["scope_changed"]}]

    def test_handover_names_it_when_nothing_is_delegated(self, narrowed: Path) -> None:
        assert _asked(narrowed) == [{"design_id": "LIB-H02", "why": ["scope_changed"]}]

    def test_handover_names_it_once_the_judgments_were_taken_back(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")
        end_delegation("LIB", base_dir=narrowed)

        assert _asked(narrowed) == [{"design_id": "LIB-H02", "why": ["scope_changed"]}]


class TestWithItANarrowedDesignIsJudgedAfterItsReview:
    """US-5 AC 2, AC 3 (ADR-0095 6)."""

    def test_a_review_that_passed_hands_it_over_with_the_values_kept(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")

        written = _judgment(narrowed, "handover_check", ["LIB-H01", "LIB-H02"])

        assert written["held_back"] == []
        assert written["scope_changes"] == KEPT
        record = load_delegation("LIB", narrowed)
        assert record is not None
        assert record.judgments()[0].model_dump(mode="json")["scope_changes"] == KEPT
        assert _asked(narrowed) == []

    def test_a_review_on_the_scope_holds_it_back_for_the_analyst(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")

        written = _judgment(
            narrowed,
            "handover_check",
            ["LIB-H01", "LIB-H02"],
            _on_the_scope("LIB-H02"),
        )

        assert written["held_back"] == ["LIB-H02"]
        assert _asked(narrowed) == [
            {"design_id": "LIB-H02", "why": ["left_for_analyst"]}
        ]

    def test_a_design_left_by_a_review_stays_named_without_fixing_delegated(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")
        _judgment(
            narrowed,
            "handover_check",
            ["LIB-H01", "LIB-H02"],
            _on_the_scope("LIB-H02"),
        )
        _delegated(narrowed, "handover_check")

        assert _asked(narrowed) == [
            {"design_id": "LIB-H02", "why": ["left_for_analyst", "scope_changed"]}
        ]

    def test_nobody_but_the_command_writes_the_values(self, narrowed: Path) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")
        payload = {
            "gate": "handover_check",
            "targets": ["LIB-H01"],
            "reason": {
                "problem": "任せるか",
                "options": ["任せる", "残す"],
                "deciding_criterion": "レビューが通った",
            },
            "checks": passing_checks("handover_check", ["LIB-H01"]),
            "scope_changes": [{"target": "LIB-H01", "changes": KEPT[0]["changes"]}],
        }

        refused = _run_cli(narrowed, "judge", "--theme", "LIB", payload=payload)

        assert refused.returncode != 0
        record = load_delegation("LIB", narrowed)
        assert record is not None and record.judgments() == []
        with pytest.raises(TypeError):
            judge("LIB", base_dir=narrowed, **payload)


class TestAskAnalystNamesOnlyWhatTheCheckShows:
    def test_a_narrowed_design_whose_precheck_is_not_done_is_not_named(
        self, narrowed: Path
    ) -> None:
        design_io.update_design(
            "LIB-H02", {"methodology": {"method": "中央値の比較"}}, narrowed
        )

        out = tree_io.handover("LIB", base_dir=narrowed)

        assert out["scope_changed"] == []
        assert out["ask_analyst"] == []
