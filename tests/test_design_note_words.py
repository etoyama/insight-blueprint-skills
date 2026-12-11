"""Tests of skills/_shared/design_note_words.py: how one step of ``methodology.steps`` reads (#296)."""

from __future__ import annotations

from skills._shared.design_note_words import step_text


def test_a_step_written_as_a_description_reads_as_its_description() -> None:
    assert step_text({"description": "SELECT 1"}) == "SELECT 1"


def test_a_step_written_as_a_text_reads_as_itself() -> None:
    assert step_text("回帰を当てる") == "回帰を当てる"


def test_a_step_whose_description_is_not_a_text_reads_as_written() -> None:
    # Outside the form /analysis-design writes: shown as it is, not guessed at.
    assert step_text({"description": 42}) == "{'description': 42}"


def test_a_step_without_a_description_reads_as_written() -> None:
    assert step_text({"query": "SELECT 1"}) == "{'query': 'SELECT 1'}"
