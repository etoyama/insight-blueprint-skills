"""The payload paths never write or drop the mark of a delegated judgment (Epic 39 US-4 AC 2).

``tree_io answer``, ``answer --dry-run`` and ``changes --with-answers`` take
statements from a caller. A statement that holds the mark is refused, and one
said again as the tree holds it keeps the mark the confirmation wrote.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import proposal_io, tree_io
from tests import _strength_tree as gym
from tests.tree_io._delegated_theme import (
    CHOICES,
    FIVE_ROUNDS,
    judged_strength,
    proposed_with,
)
from tests.tree_io._delegated_theme import marks as _marks
from tests.tree_io._support import _run_cli


@pytest.fixture
def marked(tmp_path: Path) -> tuple[Path, str]:
    """GYM after round 2, confirmed under a judgment: four statements hold its mark."""
    proposed = proposed_with(tmp_path, FIVE_ROUNDS)
    judgment_id = judged_strength(proposed)
    proposal_io.confirm(
        gym.THEME, round=2, choices=CHOICES, delegated=judgment_id, base_dir=proposed
    )
    return proposed, judgment_id


def _subject_without_marks(base: Path) -> list[dict]:
    answer = tree_io.load_tree_model(gym.THEME, base).root().current_answer()
    assert answer is not None
    return [
        s.model_dump(mode="json", exclude_none=True, exclude={"delegated"})
        for s in answer.statements
    ]


def _entry(statements: list[dict]) -> list[dict]:
    return [{"node_id": gym.ROOT, "statements": statements}]


class TestAStatementWithTheMarkIsRefused:
    def _with_mark(self, base: Path, judgment_id: str) -> list[dict]:
        statements = _subject_without_marks(base)
        statements[2] |= {"delegated": judgment_id}  # the statement of the analyst
        return _entry(statements)

    def test_answer_refuses_it_and_writes_nothing(
        self, marked: tuple[Path, str]
    ) -> None:
        base, judgment_id = marked
        before = (base / "themes" / "GYM_tree.yaml").read_bytes()

        with pytest.raises(ValueError, match="written only by tree_io confirm"):
            tree_io.answer(
                gym.THEME, answers=self._with_mark(base, judgment_id), base_dir=base
            )
        assert (base / "themes" / "GYM_tree.yaml").read_bytes() == before

    def test_the_check_without_a_write_refuses_it(
        self, marked: tuple[Path, str]
    ) -> None:
        base, judgment_id = marked

        with pytest.raises(ValueError, match="written only by tree_io confirm"):
            tree_io.check_draft(
                gym.THEME, answers=self._with_mark(base, judgment_id), base_dir=base
            )

    def test_changes_with_answers_refuses_it(self, marked: tuple[Path, str]) -> None:
        base, judgment_id = marked

        with pytest.raises(ValueError, match="written only by tree_io confirm"):
            tree_io.changes(
                gym.THEME, answers=self._with_mark(base, judgment_id), base_dir=base
            )

    def test_a_payload_cannot_ask_for_its_marks_to_be_taken(
        self, marked: tuple[Path, str]
    ) -> None:
        base, judgment_id = marked

        done = _run_cli(
            base,
            "answer",
            "--theme",
            gym.THEME,
            payload={
                "answers": self._with_mark(base, judgment_id),
                "marks_given": True,
            },
        )

        assert done.returncode == 1


class TestAStatementSaidAgainKeepsItsMark:
    def test_the_same_answer_again_is_unchanged(self, marked: tuple[Path, str]) -> None:
        base, _ = marked

        result = tree_io.answer(
            gym.THEME, answers=_entry(_subject_without_marks(base)), base_dir=base
        )

        assert result["unchanged"] == [gym.ROOT]
        assert result["round"] == 2

    def test_the_check_without_a_write_sees_no_change(
        self, marked: tuple[Path, str]
    ) -> None:
        base, _ = marked

        check = tree_io.check_draft(
            gym.THEME, answers=_entry(_subject_without_marks(base)), base_dir=base
        )

        assert check["unchanged"] == [gym.ROOT]
        assert check["statement_changes"] == []

    def test_the_answer_as_tree_io_get_prints_it_is_unchanged(
        self, marked: tuple[Path, str]
    ) -> None:
        # A draft starts from tree_io get, which prints the marks on file.
        base, _ = marked
        answer = tree_io.load_tree_model(gym.THEME, base).root().current_answer()
        assert answer is not None
        as_printed = [
            s.model_dump(mode="json", exclude_none=True) for s in answer.statements
        ]
        assert any("delegated" in s for s in as_printed)

        result = tree_io.answer(gym.THEME, answers=_entry(as_printed), base_dir=base)

        assert result["unchanged"] == [gym.ROOT]

    def test_a_mark_on_file_moved_to_a_reworded_statement_is_refused(
        self, marked: tuple[Path, str]
    ) -> None:
        base, judgment_id = marked
        statements = _subject_without_marks(base)
        statements[0] |= {"text": "入会直後の退会が多い", "delegated": judgment_id}

        with pytest.raises(ValueError, match="written only by tree_io confirm"):
            tree_io.answer(gym.THEME, answers=_entry(statements), base_dir=base)

    def test_an_answer_that_rewords_another_statement_keeps_the_marks_of_the_rest(
        self, marked: tuple[Path, str]
    ) -> None:
        base, judgment_id = marked
        before = _marks(base)
        statements = _subject_without_marks(base)
        statements[2]["text"] = "利用の頻度が低い会員ほど、退会していた"

        result = tree_io.answer(gym.THEME, answers=_entry(statements), base_dir=base)

        assert result["round"] == 3, result
        after = _marks(base)
        assert after["利用の頻度が低い会員ほど、退会していた"] is None
        assert {t: m for t, m in after.items() if m} == {
            t: m for t, m in before.items() if m
        }
        assert set(after.values()) == {None, judgment_id}

    def test_a_marked_statement_reworded_loses_the_mark(
        self, marked: tuple[Path, str]
    ) -> None:
        # The words are no longer those the judgment chose.
        base, _ = marked
        statements = _subject_without_marks(base)
        statements[3]["text"] = "入会直後に声をかけた会員は、翌月も利用を続けていた"

        tree_io.answer(gym.THEME, answers=_entry(statements), base_dir=base)

        assert (
            _marks(base)["入会直後に声をかけた会員は、翌月も利用を続けていた"] is None
        )

    def test_changes_with_answers_reads_the_same_answer_as_unchanged(
        self, marked: tuple[Path, str]
    ) -> None:
        base, _ = marked

        with_answers = tree_io.changes(
            gym.THEME, answers=_entry(_subject_without_marks(base)), base_dir=base
        )

        assert with_answers == tree_io.changes(gym.THEME, base_dir=base)


def test_a_proposal_is_written_over_statements_that_hold_marks(
    marked: tuple[Path, str],
) -> None:
    """The kept statements of the next proposal are checked with their marks."""
    base, _ = marked
    tree_io.decide(
        gym.THEME, kind="return", node_id="GYM-Q05", reason="続ける", base_dir=base
    )

    written = proposal_io.propose(
        gym.THEME,
        base_dir=base,
        sentences=[],
        answers=[
            {
                "node_id": "GYM-Q05",
                "statements": [
                    {
                        "kind": "claim",
                        "text": "休会の制度を使う会員は、退会が少ない",
                        "cites": ["GYM-H04-E01"],
                    }
                ],
            }
        ],
    )

    assert written["written"], written
