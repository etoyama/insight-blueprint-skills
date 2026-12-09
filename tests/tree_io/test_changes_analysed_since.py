"""Tests for the ``analysed_since`` of ``tree_io changes`` (Epic 38, Story 38.8, US-7 AC 3).

The command reads the journals and the stages, so a skill never decides by
itself which statement of the subject is looked at again. Synthetic data only.
"""

from __future__ import annotations

import json
from pathlib import Path

from skills._shared import design_journal, tree_io
from tests.tree_io._support import _finish, _run_cli

ASKED = "LIB-H01-E02"
OPEN = "取消を除くと何件かは、まだ決められない"


def _ask(base: Path, content: str) -> None:
    design_journal.append_journal_event(
        "LIB-H01", {"type": "question", "content": content}, base
    )


def _leave_open(base: Path, cite: str = ASKED) -> None:
    done = tree_io.answer(
        "LIB",
        answers=[
            {
                "node_id": "LIB-Q01",
                "statements": [{"kind": "undetermined", "text": OPEN, "cites": [cite]}],
            }
        ],
        base_dir=base,
    )
    assert not done["violations"], done


def _raised(base: Path) -> list[tuple[str, list[str]]]:
    found = tree_io.changes("LIB", base_dir=base)["analysed_since"]
    return [(r["statement"]["text"], r["node_ids"]) for r in found]


class TestAnalysedSince:
    def test_a_statement_is_raised_once_the_question_it_names_is_analysed(
        self, world: Path
    ) -> None:
        _ask(world, "取消の件数は LIB-Q03 で数える")
        _leave_open(world)
        assert _raised(world) == []

        _finish(world, "LIB-H02")

        assert _raised(world) == [(OPEN, ["LIB-Q03"])]

    def test_an_event_of_another_type_that_names_a_node_raises_nothing(
        self, world: Path
    ) -> None:
        design_journal.append_journal_event(
            "LIB-H01", {"type": "observe", "content": "LIB-Q03 で数える"}, world
        )
        _leave_open(world)
        _finish(world, "LIB-H02")

        assert _raised(world) == []

    def test_it_is_read_from_the_answer_on_file_with_drafts_too(
        self, world: Path
    ) -> None:
        # A draft of the subject is not what was left open before.
        _ask(world, "取消の件数は LIB-Q03 で数える")
        _leave_open(world)
        _finish(world, "LIB-H02")
        draft = {
            "node_id": "LIB-Q01",
            "statements": [
                {"kind": "claim", "text": "期限切れは152件", "cites": ["LIB-H01-E01"]}
            ],
        }

        found = tree_io.changes("LIB", answers=[draft], base_dir=world)

        assert [r["statement"]["text"] for r in found["analysed_since"]] == [OPEN]

    def test_a_tree_with_nothing_raised_holds_an_empty_list(self, world: Path) -> None:
        assert tree_io.changes("LIB", base_dir=world)["analysed_since"] == []

    def test_the_command_prints_it(self, world: Path) -> None:
        _ask(world, "取消の件数は LIB-Q03 で数える")
        _leave_open(world)
        _finish(world, "LIB-H02")

        out = _run_cli(world, "changes", "--theme", "LIB")

        assert out.returncode == 0, out.stderr
        assert json.loads(out.stdout)["analysed_since"] == [
            {
                "statement": {"kind": "undetermined", "text": OPEN, "cites": [ASKED]},
                "node_ids": ["LIB-Q03"],
            }
        ]
