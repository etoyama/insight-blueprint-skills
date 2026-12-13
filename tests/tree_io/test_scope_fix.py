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
- ``ask_analyst`` names a design a review held back as well, each with why;
- the section of the check on the page lists the designs of ``ask_analyst`` with
  why, from the same reading, and lists none when there is none;
- on return the page lists first a judgment that handed over a narrowed design,
  with the values before and after as the check showed them.
Synthetic data only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import design_io, tree_io
from skills._shared.delegation_io import delegate, end_delegation, judge
from skills._shared.handover import AskWhy
from skills._shared.precheck_words import (
    ASK_ANALYST_LEAD,
    ASK_WHY_WORDS,
    SCOPE_CHANGED_MARK,
    change_label,
)
from skills._shared.tree_delegation import load_delegation
from tests._tree_page import Element, by_id, has_class, parse, squash
from tests.tree_io._support import (
    _add,
    _judgment,
    _rendered,
    _run_cli,
    passing_checks,
)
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
    return _prechecked(tree, **NARROWED)


def _prechecked(tree: Path, **fixed_in_second: dict) -> Path:
    """LIB-H01 as written and LIB-H02 with *fixed_in_second*, both prechecked."""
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
    _checked(tree, "LIB-H02", **fixed_in_second)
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

        # Refused as not done before its scope is read: the mark is read from
        # a done precheck only, the one rule the check before a hand-over shows.
        with pytest.raises(ValueError, match="LIB-H02 is not done"):
            _judgment(narrowed, "handover_check", ["LIB-H02"])

    def test_a_new_key_of_the_scope_fixed_under_another_lens_is_refused(
        self, tree: Path
    ) -> None:
        # DataScope takes keys beyond its three, and a fix of one moves what
        # the data has to hold as much as a fix of the population does.
        dated = _prechecked(
            tree,
            grain={
                "result": "fixed",
                "note": "読む期間を書いていなかった",
                "changes": {"data_scope": {**SCOPE, "period": "2025年度"}},
            },
        )
        _delegated(dated, "handover_check")

        with pytest.raises(ValueError, match="LIB-H02.*scope_fix"):
            _judgment(dated, "handover_check", ["LIB-H02"])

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


class TestADelegatedCheckTakesOnlyAPrecheckedDesign:
    """US-4 AC 3: a record that does not read hides the mark, so judge reads none as done."""

    def test_a_narrowed_design_whose_record_does_not_read_is_refused(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check")
        (narrowed / "designs" / "LIB-H02_precheck.yaml").write_text("- no\n", "utf-8")

        with pytest.raises(ValueError, match="precheck of LIB-H02 is not done"):
            _judgment(narrowed, "handover_check", ["LIB-H02"])

        assert load_delegation("LIB", narrowed).judgments() == []

    def test_a_design_without_a_precheck_is_refused_with_fixing_delegated_too(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")
        (narrowed / "designs" / "LIB-H01_precheck.yaml").unlink()

        with pytest.raises(ValueError, match="precheck of LIB-H01 is not done"):
            _judgment(narrowed, "handover_check", ["LIB-H01", "LIB-H02"])

    def test_a_design_whose_precheck_went_stale_is_refused(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")
        design_io.update_design(
            "LIB-H01", {"methodology": {"method": "中央値の比較"}}, narrowed
        )

        with pytest.raises(ValueError, match="precheck of LIB-H01 is not done"):
            _judgment(narrowed, "handover_check", ["LIB-H01"])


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


def _handover_section(base: Path) -> Element:
    return by_id(parse(_rendered(base)), "handover")


def _asked_on_page(base: Path) -> list[str]:
    section = _handover_section(base)
    return [
        squash(item.text())
        for box in section.walk()
        if has_class(box, "ask-analyst")
        for item in box.walk()
        if item.tag == "li"
    ]


class TestThePageListsTheDesignsTheAnalystIsAskedAbout:
    """The section of the check reads what ``ask_analyst`` reads."""

    def test_a_narrowed_design_is_listed_with_why(self, narrowed: Path) -> None:
        _delegated(narrowed, "handover_check")

        (line,) = _asked_on_page(narrowed)

        assert line.startswith("LIB-H02")
        assert ASK_WHY_WORDS[AskWhy.scope_changed] in line
        assert ASK_ANALYST_LEAD in squash(_handover_section(narrowed).text())

    def test_with_fixing_delegated_none_is_listed(self, narrowed: Path) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")

        assert _asked_on_page(narrowed) == []
        assert ASK_ANALYST_LEAD not in squash(_handover_section(narrowed).text())

    def test_a_design_a_review_held_back_is_listed_with_why(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")
        _judgment(
            narrowed,
            "handover_check",
            ["LIB-H01", "LIB-H02"],
            _on_the_scope("LIB-H02"),
        )

        (line,) = _asked_on_page(narrowed)

        assert line.startswith("LIB-H02")
        assert ASK_WHY_WORDS[AskWhy.left_for_analyst] in line
        assert ASK_WHY_WORDS[AskWhy.scope_changed] not in line


def _judgment_rows(base: Path) -> list[list[str]]:
    """The rows of the judgments the analyst reads first, each as the text of its cells."""
    section = by_id(parse(_rendered(base)), "judgments")
    folded = [e for e in section.walk() if e.tag == "details"]
    return [
        [squash(cell.text()) for cell in row.children if cell.tag == "td"]
        for row in section.walk()
        if row.tag == "tr"
        and any(c.tag == "td" for c in row.children)
        and not any(row.is_inside(f) for f in folded)
    ]


def _narrowed(base: Path) -> list[str]:
    """The fixes of the narrowed designs handed over, as the section lists them first."""
    section = by_id(parse(_rendered(base)), "judgments")
    return [
        squash(item.text())
        for box in section.walk()
        if has_class(box, "narrowed")
        for item in box.walk()
        if item.tag == "li"
    ]


_ON_THE_GRAIN = [
    {
        "kind": "design_review",
        "target": "LIB-H01",
        "points": [{"text": "粒度が混ざっている", "touches": ["grain"]}],
    }
]


class TestOnReturnANarrowedDesignHandedOverIsReadFirst:
    """US-5 AC 3 (ADR-0095 6)."""

    def test_its_judgment_shows_the_values_before_and_after(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")
        _judgment(narrowed, "handover_check", ["LIB-H01", "LIB-H02"])

        (row,) = _judgment_rows(narrowed)

        what = row[1]
        assert f"LIB-H02（{SCOPE_CHANGED_MARK}）" in what
        assert f"LIB-H01（{SCOPE_CHANGED_MARK}）" not in what
        label = change_label("data_scope.population")
        assert _narrowed(narrowed) == [f"LIB-J01 LIB-H02 {label}: {BEFORE} → {AFTER}"]

    def test_it_comes_before_a_judgment_a_check_held_back(self, narrowed: Path) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")
        _judgment(narrowed, "handover_check", ["LIB-H01"], _ON_THE_GRAIN)
        _judgment(narrowed, "handover_check", ["LIB-H02"])

        rows = _judgment_rows(narrowed)

        assert [row[0] for row in rows] == ["LIB-J02", "LIB-J01"]

    def test_a_narrowed_design_a_review_held_back_is_not_said_as_handed_over(
        self, narrowed: Path
    ) -> None:
        _delegated(narrowed, "handover_check", "scope_fix")
        _judgment(narrowed, "handover_check", ["LIB-H01"])
        _judgment(narrowed, "handover_check", ["LIB-H02"], _on_the_scope("LIB-H02")[1:])

        rows = _judgment_rows(narrowed)

        # Held first, as before: nothing narrowed was handed over.
        assert [row[0] for row in rows] == ["LIB-J02", "LIB-J01"]
        assert _narrowed(narrowed) == []
        assert f"LIB-H02（{SCOPE_CHANGED_MARK}）" in rows[0][1]
