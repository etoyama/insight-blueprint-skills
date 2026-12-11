"""``tree_check`` reconciles every mark with the delegation record (Epic 39 US-4 AC 3, ADR-0086 6).

A mark names a judgment. The check reads the marks of the tree (statements of
any round, decisions) and of the journals of the linked designs, and reports
each one whose judgment the record does not hold for it. The marks here are
written by the commands; the record is then changed from Python, which the
hook does not see.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from ruamel.yaml import YAML

from skills._shared import design_io, design_journal, tree_check, tree_io
from skills._shared._atomic import atomic_write_yaml
from skills._shared.tree_check import MarkViolation, check_marks
from skills._shared.tree_delegation import delegation_path
from skills._shared.tree_read import load_tree_model
from tests.tree_io._support import _entry, _judged, _stamped, passing_checks

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def marked(delegated: Path) -> Path:
    """A conclusion of LIB-H01 (J01) and a decision on LIB-Q03 (J02), both delegated."""
    design_io.transition_status("LIB-H01", "analyzing", delegated)
    _stamped(delegated, ["LIB-H01"])
    design_io.conclude_delegated(
        "LIB-H01",
        "延長を支持する",
        delegated=_judged(delegated, "endings", ["LIB-H01"]),
        base_dir=delegated,
    )
    tree_io.decide(
        "LIB",
        kind="return",
        node_id="LIB-Q03",
        reason="次の問いへ",
        delegated=_judged(delegated, "next_question", ["LIB-Q03"]),
        base_dir=delegated,
    )
    return delegated


def _found(base: Path) -> list[MarkViolation]:
    return check_marks(load_tree_model("LIB", base), base)


def _rewrite_record(base: Path, change) -> None:  # noqa: ANN001
    path = delegation_path("LIB", base)
    record = YAML(typ="safe").load(path.read_text("utf-8"))
    change(record["scopes"][-1]["judgments"])
    atomic_write_yaml(path, record)


class TestEveryMarkNamesAJudgmentOnRecord:
    def test_marks_the_commands_wrote_pass(self, marked: Path) -> None:
        assert _found(marked) == []

    def test_a_tree_without_marks_and_without_a_record_passes(
        self, world: Path
    ) -> None:
        assert _found(world) == []

    def test_without_the_record_every_mark_is_reported(self, marked: Path) -> None:
        delegation_path("LIB", marked).unlink()

        assert _found(marked) == [
            MarkViolation("decision 2", "unknown-judgment", "LIB-J02"),
            MarkViolation("LIB-H01-E02", "unknown-judgment", "LIB-J01"),
        ]

    def test_a_judgment_the_record_no_longer_holds_is_reported(
        self, marked: Path
    ) -> None:
        _rewrite_record(marked, lambda judgments: judgments.pop(0))

        assert _found(marked) == [
            MarkViolation("LIB-H01-E02", "unknown-judgment", "LIB-J01")
        ]

    def test_a_journal_mark_whose_judgment_is_of_another_gate_is_reported(
        self, marked: Path
    ) -> None:
        def to_handover(judgments: list[dict]) -> None:
            judgments[0]["gate"] = "handover_check"
            judgments[0]["checks"] = [
                {"kind": "design_review", "target": t, "points": []}
                for t in judgments[0]["targets"]
            ]

        _rewrite_record(marked, to_handover)

        assert [v.where for v in _found(marked)] == ["LIB-H01-E02"]

    def test_a_journal_mark_whose_judgment_names_another_design_is_reported(
        self, marked: Path
    ) -> None:
        def to_h02(judgments: list[dict]) -> None:
            judgments[0]["targets"] = ["LIB-H02"]
            for check in judgments[0].get("checks", []):
                check["target"] = "LIB-H02"

        _rewrite_record(marked, to_h02)

        assert [v.where for v in _found(marked)] == ["LIB-H01-E02"]

    def test_a_decision_whose_judgment_names_another_question_is_reported(
        self, marked: Path
    ) -> None:
        def to_q02(judgments: list[dict]) -> None:
            judgments[1]["targets"] = ["LIB-Q02"]

        _rewrite_record(marked, to_q02)

        assert [v.where for v in _found(marked)] == ["decision 2"]

    def test_a_not_used_yet_event_is_read_like_a_conclusion(
        self, delegated: Path
    ) -> None:
        design_io.transition_status("LIB-H02", "analyzing", delegated)
        design_io.not_used_yet(
            "LIB-H02",
            "分母に指摘",
            delegated,
            delegated=_judged(delegated, "endings", ["LIB-H02"]),
        )
        assert _found(delegated) == []

        delegation_path("LIB", delegated).unlink()

        assert _found(delegated) == [
            MarkViolation("LIB-H02-E02", "unknown-judgment", "LIB-J01")
        ]

    def test_a_violation_says_that_no_rewrite_repairs_it(self, marked: Path) -> None:
        delegation_path("LIB", marked).unlink()

        shown = tree_check.reported(_found(marked)[0], load_tree_model("LIB", marked))

        assert shown == {
            "where": "decision 2",
            "kind": "unknown-judgment",
            "text": "LIB-J02",
            "fix": tree_check.MARK_FIX,
        }
        assert "analyst" in tree_check.MARK_FIX


class TestTheMarksOfStatements:
    """Statements of the subject marked by ``tree_io confirm`` (GYM, round 2)."""

    @pytest.fixture
    def confirmed(self, tmp_path: Path) -> tuple[Path, str]:
        from skills._shared import proposal_io
        from skills._shared.delegation_io import delegate, judge
        from tests import _strength_tree as gym
        from tests.tree_io.test_confirm_delegated import CHOICES, REASON

        base = tmp_path / ".insight"
        gym.build(base)
        tree_io.decide(
            "GYM", kind="start", node_id="GYM-Q02", reason="最初に", base_dir=base
        )
        delegate(
            "GYM",
            gates=["strength", "endings"],
            until={"kind": "rounds", "rounds": 5},
            base_dir=base,
        )
        assert proposal_io.propose("GYM", base_dir=base, **gym.proposal())["written"]
        judgment_id = judge(
            "GYM",
            gate="strength",
            targets=["2"],
            reason=REASON,
            checks=passing_checks("strength", ["2"]),
            base_dir=base,
        )["id"]
        proposal_io.confirm(
            "GYM", round=2, choices=CHOICES, delegated=judgment_id, base_dir=base
        )
        return base, judgment_id

    def test_statements_the_confirmation_marked_pass(
        self, confirmed: tuple[Path, str]
    ) -> None:
        base, _ = confirmed

        assert check_marks(load_tree_model("GYM", base), base) == []

    def test_each_marked_statement_is_named_by_node_round_and_place(
        self, confirmed: tuple[Path, str]
    ) -> None:
        base, judgment_id = confirmed
        delegation_path("GYM", base).unlink()

        found = check_marks(load_tree_model("GYM", base), base)

        assert found == [
            MarkViolation(
                f"GYM-Q01 round 2 statement {n}", "unknown-judgment", judgment_id
            )
            for n in (1, 2, 4, 5)
        ]

    def test_a_statement_whose_judgment_is_of_another_gate_is_reported(
        self, confirmed: tuple[Path, str]
    ) -> None:
        base, _ = confirmed
        path = delegation_path("GYM", base)
        record = YAML(typ="safe").load(path.read_text("utf-8"))
        record["scopes"][-1]["judgments"][0] |= {
            "gate": "endings",
            "targets": ["GYM-H01"],
            "checks": [],
        }
        atomic_write_yaml(path, record)

        assert len(check_marks(load_tree_model("GYM", base), base)) == 4

    def test_a_marked_statement_of_an_earlier_round_is_still_read(
        self, confirmed: tuple[Path, str]
    ) -> None:
        base, _ = confirmed
        tree = load_tree_model("GYM", base)
        current = tree.root().current_answer()
        assert current is not None
        reworded = [
            s.model_dump(mode="json", exclude_none=True, exclude={"delegated"})
            | {"text": f"{s.text}。"}
            for s in current.statements
        ]
        tree_io.answer(
            "GYM",
            answers=[{"node_id": "GYM-Q01", "statements": reworded}],
            base_dir=base,
        )
        delegation_path("GYM", base).unlink()

        found = check_marks(load_tree_model("GYM", base), base)

        assert [v.where for v in found] == [
            f"GYM-Q01 round 2 statement {n}" for n in (1, 2, 4, 5)
        ]


def _cli(base: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "skills._shared.tree_check"]
        + ["--theme", "LIB", "--base-dir", str(base)],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )


class TestTheCommand:
    def test_a_theme_whose_marks_are_on_record_exits_0(self, marked: Path) -> None:
        done = _cli(marked)

        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout)["violations"] == []

    def test_a_mark_without_its_judgment_exits_1_with_its_fix(
        self, marked: Path
    ) -> None:
        shutil.move(delegation_path("LIB", marked), marked / "moved_away.yaml")

        done = _cli(marked)

        assert done.returncode == 1
        violations = json.loads(done.stdout)["violations"]
        assert [(v["where"], v["kind"]) for v in violations] == [
            ("decision 2", "unknown-judgment"),
            ("LIB-H01-E02", "unknown-judgment"),
        ]
        assert all(v["fix"] == tree_check.MARK_FIX for v in violations)

    def test_the_marks_are_printed_after_the_violations_of_the_answers(
        self, marked: Path
    ) -> None:
        tree_io.answer(
            "LIB", answers=[_entry("LIB-Q02", "期限切れは152件")], base_dir=marked
        )
        design_journal.write_journal(
            "LIB-H01",
            {"events": [{"id": "LIB-H01-E01", "type": "observe", "content": "消えた"}]},
            base_dir=marked,
        )
        delegation_path("LIB", marked).unlink()

        done = _cli(marked)

        kinds = [v["kind"] for v in json.loads(done.stdout)["violations"]]
        assert done.returncode == 1
        assert kinds == ["number-not-cited", "unknown-judgment"]

    def test_a_record_that_does_not_read_exits_2(self, marked: Path) -> None:
        delegation_path("LIB", marked).write_text("scopes: 3\n", "utf-8")

        done = _cli(marked)

        assert done.returncode == 2
        assert "LIB_delegation.yaml" in done.stderr
