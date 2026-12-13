"""``tree_io answer --dry-run``: the check of ``answer`` without the write (Epic 37, ADR-0075).

A skill shows the analyst a draft of the answers before it writes them. What it
may show is what this call gives back, and only when the check found nothing.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from skills._shared import tree_check, tree_io, tree_round
from skills._shared._atomic import write_lock
from tests import _wide_tree as wide
from tests.tree_io._support import _entry, _finish, _run_cli


def _files(base: Path) -> dict[Path, bytes | None]:
    """Every path under *base*: the bytes of a file, ``None`` for a directory."""
    return {p: p.read_bytes() if p.is_file() else None for p in sorted(base.rglob("*"))}


def _dry_run(base: Path, *entries: dict) -> dict:
    return tree_io.check_draft("LIB", answers=list(entries), base_dir=base)


def _statement(text: str, cite: str = "LIB-H01-E01") -> dict:
    return {"kind": "claim", "text": text, "cites": [cite]}


class TestADraftThatPasses:
    def test_nothing_under_the_base_dir_changes(self, world: Path) -> None:
        before = _files(world)

        _dry_run(world, _entry("LIB-Q02", "期限切れは152件"))

        assert _files(world) == before

    def test_it_does_not_wait_for_a_writer_that_holds_the_lock(
        self, world: Path
    ) -> None:
        checked: list[dict] = []
        check = threading.Thread(
            target=lambda: checked.append(
                _dry_run(world, _entry("LIB-Q02", "期限切れは152件"))
            ),
            daemon=True,
        )

        with write_lock(world):
            check.start()
            check.join(timeout=10)

        assert [c["violations"] for c in checked] == [[]]

    def test_the_result_names_what_a_write_would_write_and_keeps_the_round(
        self, world: Path
    ) -> None:
        result = _dry_run(world, _entry("LIB-Q02", "期限切れは152件"))

        assert result == {
            "round": 0,
            "root_revision": 1,
            "written": [
                {"node_id": "LIB-Q02", "previous_round": None, "restated": False}
            ],
            "unchanged": [],
            "violations": [],
            "statement_changes": [
                {
                    "node_id": "LIB-Q02",
                    "first_answer": True,
                    "kept": 0,
                    "added": [_statement("期限切れは152件")],
                    "removed": [],
                    "reworded": [],
                    "weakened": [],
                }
            ],
        }

    def test_the_same_answers_are_then_written_as_the_next_round(
        self, world: Path
    ) -> None:
        entry = _entry("LIB-Q02", "期限切れは152件")
        checked = _dry_run(world, entry)

        written = tree_io.answer("LIB", answers=[entry], base_dir=world)

        assert written["round"] == checked["round"] + 1
        assert written["written"] == checked["written"]
        assert "statement_changes" not in written

    def test_a_statement_is_compared_with_the_current_answer(self, world: Path) -> None:
        kept, old = _statement("期限切れは152件"), _statement("取消除外後は34.6%")
        tree_io.answer(
            "LIB",
            answers=[{"node_id": "LIB-Q02", "statements": [kept, old]}],
            base_dir=world,
        )
        new = _statement("取消を除くと34.6%") | {"analyst_view": True}

        result = _dry_run(world, {"node_id": "LIB-Q02", "statements": [kept, new]})

        assert result["statement_changes"] == [
            {
                "node_id": "LIB-Q02",
                "first_answer": False,
                "kept": 1,
                "added": [],
                "removed": [],
                "reworded": [
                    {
                        "before": old,
                        "after": new,
                        "changed": ["text", "analyst_view_added"],
                    }
                ],
                "weakened": [],
            }
        ]

    def test_only_the_nodes_a_write_would_write_have_a_change(
        self, world: Path
    ) -> None:
        same = _entry("LIB-Q02", "期限切れは152件")
        tree_io.answer("LIB", answers=[same], base_dir=world)

        result = _dry_run(
            world, same, _entry("LIB-Q03", "取消除外後は34.6%", "LIB-H02-E01")
        )

        assert result["unchanged"] == ["LIB-Q02"]
        assert [c["node_id"] for c in result["statement_changes"]] == ["LIB-Q03"]

    def test_a_node_written_in_another_order_only_has_no_change(
        self, world: Path
    ) -> None:
        # Gate of Epic 37 (F8): the step once had to tell such an entry by its `kept`.
        first, second = _statement("期限切れは152件"), _statement("取消除外後は34.6%")
        tree_io.answer(
            "LIB",
            answers=[{"node_id": "LIB-Q02", "statements": [first, second]}],
            base_dir=world,
        )

        result = _dry_run(world, {"node_id": "LIB-Q02", "statements": [second, first]})

        assert [w["node_id"] for w in result["written"]] == ["LIB-Q02"]
        assert result["statement_changes"] == []

    def test_a_node_said_again_for_a_new_subject_has_no_change(
        self, world: Path
    ) -> None:
        same = _entry("LIB-Q02", "期限切れは152件")
        tree_io.answer("LIB", answers=[same], base_dir=world)
        tree_io.revise_root(
            "LIB", question="別の問い", bump=True, reason="問いを絞った", base_dir=world
        )

        result = _dry_run(world, same)

        assert [(w["node_id"], w["restated"]) for w in result["written"]] == [
            ("LIB-Q02", True)
        ]
        assert result["statement_changes"] == []

    def test_only_the_nodes_whose_statements_change_are_listed(
        self, world: Path
    ) -> None:
        first, second = _statement("期限切れは152件"), _statement("取消除外後は34.6%")
        tree_io.answer(
            "LIB",
            answers=[{"node_id": "LIB-Q02", "statements": [first, second]}],
            base_dir=world,
        )

        result = _dry_run(
            world,
            {"node_id": "LIB-Q02", "statements": [second, first]},
            _entry("LIB-Q03", "取消除外後は34.6%", "LIB-H02-E01"),
        )

        assert [w["node_id"] for w in result["written"]] == ["LIB-Q02", "LIB-Q03"]
        assert [c["node_id"] for c in result["statement_changes"]] == ["LIB-Q03"]

    def test_with_nothing_to_write_the_changes_are_empty_not_missing(
        self, world: Path
    ) -> None:
        same = _entry("LIB-Q02", "期限切れは152件")
        tree_io.answer("LIB", answers=[same], base_dir=world)

        result = _dry_run(world, same)

        assert (result["written"], result["statement_changes"]) == ([], [])


class TestADraftThatFails:
    def test_the_result_is_that_of_a_refused_write_without_any_statement(
        self, world: Path
    ) -> None:
        entries = [
            _entry("LIB-Q02", "期限切れは999件"),
            _entry("LIB-Q03", "取消除外後は34.6%", "LIB-H09-E01"),
        ]

        checked = _dry_run(world, *entries)
        refused = tree_io.answer("LIB", answers=entries, base_dir=world)

        assert {v["node_id"] for v in refused["violations"]} == {"LIB-Q02", "LIB-Q03"}
        assert checked == refused | {"statement_changes": None}

    def test_one_bad_node_leaves_no_statement_of_the_good_node_to_show(
        self, world: Path
    ) -> None:
        result = _dry_run(
            world,
            _entry("LIB-Q02", "期限切れは152件"),
            _entry("LIB-Q03", "期限切れは999件", "LIB-H02-E01"),
        )

        assert [v["node_id"] for v in result["violations"]] == ["LIB-Q03"]
        assert result["statement_changes"] is None

    def test_nothing_under_the_base_dir_changes(self, world: Path) -> None:
        before = _files(world)

        _dry_run(world, _entry("LIB-Q02", "期限切れは999件"))

        assert _files(world) == before

    def test_an_entry_that_answer_rejects_is_rejected_the_same_way(
        self, world: Path
    ) -> None:
        with pytest.raises(ValueError, match="LIB-Q09"):
            _dry_run(world, _entry("LIB-Q09", "152件"))


class TestNamesAreNotCountedAsNumbers:
    """#277: an id of the tree and the N of 「N回目の振り返り」 pass both ways."""

    TEXT = "1回目の振り返りで、LIB-Q02 の期限切れは152件"

    def test_a_draft_may_name_its_node_and_the_round(self, world: Path) -> None:
        result = _dry_run(world, _entry("LIB-Q02", self.TEXT))

        assert result["violations"] == []
        assert result["statement_changes"][0]["added"][0]["text"] == self.TEXT

    def test_a_decision_may_give_the_same_sentence_as_its_reason(
        self, world: Path
    ) -> None:
        tree_io.decide(
            "LIB", kind="start", node_id="LIB-Q02", reason="最初", base_dir=world
        )
        tree_io.answer("LIB", answers=[_entry("LIB-Q02", self.TEXT)], base_dir=world)

        decision = tree_io.decide(
            "LIB",
            kind="return",
            node_id="LIB-Q03",
            reason=self.TEXT,
            cites=["LIB-H01-E01"],
            base_dir=world,
        )

        assert "violations" not in decision
        assert decision["reason"] == self.TEXT

    def test_a_round_not_yet_taken_is_refused_in_a_draft_too(self, world: Path) -> None:
        # The draft would be round 1, so round 2 is a number no event records.
        result = _dry_run(world, _entry("LIB-Q02", "2回目の振り返りで152件"))

        assert [(v["kind"], v["text"]) for v in result["violations"]] == [
            ("number-not-cited", "2")
        ]


class TestCli:
    @staticmethod
    def _answer(base: Path, text: str, *flags: str):
        return _run_cli(
            base,
            "answer",
            "--theme",
            "LIB",
            *flags,
            payload={"answers": [_entry("LIB-Q02", text)]},
        )

    def test_a_draft_that_passes_exits_0_with_its_statements(self, world: Path) -> None:
        before = _files(world)

        done = self._answer(world, "期限切れは152件", "--dry-run")

        assert done.returncode == 0, done.stderr
        out = json.loads(done.stdout)
        assert (out["round"], out["violations"]) == (0, [])
        assert [c["node_id"] for c in out["statement_changes"]] == ["LIB-Q02"]
        assert _files(world) == before

    def test_a_draft_that_fails_exits_3_with_what_a_write_reports(
        self, world: Path
    ) -> None:
        before = _files(world)

        checked = self._answer(world, "期限切れは999件", "--dry-run")
        refused = self._answer(world, "期限切れは999件")

        assert (checked.returncode, refused.returncode) == (3, 3)
        assert json.loads(checked.stdout) == json.loads(refused.stdout) | {
            "statement_changes": None
        }
        assert _files(world) == before

    def test_a_wrong_entry_exits_1(self, world: Path) -> None:
        done = _run_cli(
            world,
            "answer",
            "--theme",
            "LIB",
            "--dry-run",
            payload={"answers": [_entry("LIB-Q09", "152件")]},
        )

        assert (done.returncode, done.stdout) == (1, "")
        assert "LIB-Q09" in done.stderr

    def test_dry_run_goes_with_answer_and_confirm_only(self, world: Path) -> None:
        done = _run_cli(
            world,
            "decide",
            "--theme",
            "LIB",
            "--dry-run",
            payload={"kind": "start", "node_id": "LIB-Q02", "reason": "最初"},
        )

        assert (done.returncode, done.stdout) == (1, "")
        assert "--dry-run goes with answer and confirm only" in done.stderr
        assert "decisions" not in tree_io.load_tree("LIB", base_dir=world)

    def test_the_payload_cannot_ask_for_a_dry_run(self, world: Path) -> None:
        # Whether the call wrote is told by the flag the caller typed, never by stdin.
        done = _run_cli(
            world,
            "answer",
            "--theme",
            "LIB",
            payload={
                "answers": [_entry("LIB-Q02", "期限切れは152件")],
                "dry_run": True,
            },
        )

        assert (done.returncode, done.stdout) == (1, "")
        assert "nodes" in tree_io.load_tree("LIB", base_dir=world)
        assert tree_io.load_tree_model("LIB", world).current_round() == 0


class TestOverAWideTree:
    @pytest.fixture
    def before_round_2(self, insight: Path) -> tuple[Path, list[dict]]:
        wide.build(insight)
        new_events = wide.add_round_2_events(insight)
        return insight, wide.round_2_answers(insight, new_events)

    def test_the_answers_of_round_2_pass_and_every_node_has_its_change(
        self, before_round_2: tuple[Path, list[dict]]
    ) -> None:
        base, answers = before_round_2
        before = _files(base)

        result = tree_io.check_draft(wide.THEME, answers=answers, base_dir=base)

        assert (result["round"], result["violations"]) == (1, [])
        assert _files(base) == before
        changes = {c["node_id"]: c for c in result["statement_changes"]}
        assert len(changes) == 7
        root = changes[wide.ROOT]
        assert (root["first_answer"], root["kept"]) == (False, len(wide.ROOT_CITES))
        assert root["added"][0]["text"] == wide.ANALYST_VIEW
        assert len(root["added"]) == wide.CHOSEN - 1
        # GYM-Q05 and GYM-Q07 had no result before round 2.
        assert [n for n, c in changes.items() if c["first_answer"]] == [
            "GYM-Q05",
            "GYM-Q07",
        ]

    def test_a_number_no_cited_event_records_is_what_a_write_would_report(
        self, before_round_2: tuple[Path, list[dict]]
    ) -> None:
        base, answers = before_round_2
        answers[-1]["statements"][0]["text"] += "。退会は999人"

        checked = tree_io.check_draft(wide.THEME, answers=answers, base_dir=base)
        refused = tree_io.answer(wide.THEME, answers=answers, base_dir=base)

        assert [(v["kind"], v["text"]) for v in refused["violations"]] == [
            ("number-not-cited", "999")
        ]
        assert refused["violations"][0]["fix"] == tree_check.NUMBER_FIX
        assert checked == refused | {"statement_changes": None}


class TestTheCheckAndTheWriteGiveTheSameKeys:
    """Gate of Epic 37 (F6): one type names what both give back."""

    def test_a_write_gives_the_keys_of_a_round_check(self, tmp_path: Path) -> None:
        base = tmp_path / ".insight"
        wide.build(base)
        answers = wide.round_2_answers(base, wide.add_round_2_events(base))
        written = tree_io.answer(wide.THEME, answers=answers, base_dir=base)
        assert set(written) == set(tree_round.RoundCheck.__annotations__)

    def test_a_check_adds_only_what_may_be_shown(self, tmp_path: Path) -> None:
        base = tmp_path / ".insight"
        wide.build(base)
        answers = wide.round_2_answers(base, wide.add_round_2_events(base))
        checked = tree_io.check_draft(wide.THEME, answers=answers, base_dir=base)
        assert set(checked) - set(tree_round.RoundCheck.__annotations__) == {
            "statement_changes"
        }
        assert issubclass(tree_round.DraftCheck, dict)
        assert set(tree_round.RoundCheck.__annotations__) < set(
            tree_round.DraftCheck.__annotations__
        )


def _subject(*statements: dict) -> dict:
    return {"node_id": "LIB-Q01", "statements": list(statements)}


class TestTheStrengthOfADraft:
    """Epic 38, US-2 AC 3-5: the strength goes the way every other change goes."""

    def test_a_draft_that_only_changes_the_strength_is_a_new_round(
        self, world: Path
    ) -> None:
        plain = _statement("期限切れは152件")
        tree_io.answer("LIB", answers=[_subject(plain)], base_dir=world)
        suggested = plain | {"strength": "suggested"}

        result = _dry_run(world, _subject(suggested))

        assert [w["node_id"] for w in result["written"]] == ["LIB-Q01"]
        assert result["statement_changes"] == [
            {
                "node_id": "LIB-Q01",
                "first_answer": False,
                "kept": 0,
                "added": [],
                "removed": [],
                "reworded": [
                    {"before": plain, "after": suggested, "changed": ["strength_added"]}
                ],
                "weakened": [],
            }
        ]
        written = tree_io.answer("LIB", answers=[_subject(suggested)], base_dir=world)
        assert written["round"] == 2

    def test_a_statement_shows_its_strength_only_where_it_holds_one(
        self, world: Path
    ) -> None:
        plain = _statement("期限切れは152件")

        (change,) = _dry_run(world, _subject(plain))["statement_changes"]

        assert change["added"] == [plain]

    def test_a_weakened_statement_is_named_with_what_took_its_place(
        self, world: Path
    ) -> None:
        _finish(world, "LIB-H01")
        stated = _statement("期限切れは152件") | {"strength": "stated"}
        dropped = _statement("取消除外後は34.6%")
        tree_io.answer("LIB", answers=[_subject(stated, dropped)], base_dir=world)
        suggested = stated | {"strength": "suggested"}

        (change,) = _dry_run(world, _subject(suggested))["statement_changes"]

        assert change["weakened"] == [
            {"before": stated, "after": suggested},
            {"before": dropped, "after": None},
        ]

    def test_a_stated_claim_on_an_analysis_without_a_verdict_is_refused(
        self, world: Path
    ) -> None:
        stated = _statement("期限切れは152件") | {"strength": "stated"}

        result = _dry_run(world, _subject(stated))

        assert result["written"] == []
        assert result["statement_changes"] is None
        (violation,) = result["violations"]
        assert (violation["kind"], violation["text"]) == (
            "stated-without-verdict",
            "LIB-H01",
        )
        assert "fix" in violation

    def test_the_same_claim_is_written_once_the_analysis_has_a_verdict(
        self, world: Path
    ) -> None:
        _finish(world, "LIB-H01")
        stated = _statement("期限切れは152件") | {"strength": "stated"}

        written = tree_io.answer("LIB", answers=[_subject(stated)], base_dir=world)

        assert written["violations"] == []
        saved = tree_io.load_tree("LIB", base_dir=world)["nodes"][0]["answers"]
        assert saved[-1]["statements"] == [stated]

    def test_a_strength_below_the_subject_is_refused_and_nothing_is_written(
        self, world: Path
    ) -> None:
        before = _files(world)
        marked = _statement("期限切れは152件") | {"strength": "suggested"}

        ran = _run_cli(
            world,
            "answer",
            "--theme",
            "LIB",
            payload={"answers": [{"node_id": "LIB-Q02", "statements": [marked]}]},
        )

        assert ran.returncode not in (0, 3)
        assert "strength" in ran.stderr
        assert _files(world) == before
