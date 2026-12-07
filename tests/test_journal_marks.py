"""Which marks an event holds: one reading for the commands and the hook (ADR-0064 8, ADR-0067)."""

from __future__ import annotations

import pytest

from insight_blueprint.models.journal import JOURNAL_MARKS, delegated_of, marks_held

ASKS_ANALYST, ANSWERS, STOPPED, NOT_USED_YET, DELEGATED = JOURNAL_MARKS


class TestMarksHeld:
    @pytest.mark.parametrize("mark", JOURNAL_MARKS)
    def test_a_mark_counts_on_any_type_of_event(self, mark: str) -> None:
        assert marks_held({"type": "observe", "metadata": {mark: False}}) == [mark]

    def test_the_marks_come_in_the_order_of_the_list(self) -> None:
        event = {"metadata": {STOPPED: True, ASKS_ANALYST: True}}
        assert marks_held(event) == [ASKS_ANALYST, STOPPED]

    def test_other_metadata_is_no_mark(self) -> None:
        assert marks_held({"metadata": {"direction": "supports"}}) == []

    @pytest.mark.parametrize(
        "event", [{}, {"metadata": None}, {"metadata": "stopped"}, "stopped", None]
    )
    def test_an_event_without_a_mapping_of_metadata_holds_none(
        self, event: object
    ) -> None:
        assert marks_held(event) == []


class TestDelegatedOf:
    """Epic 39 US-4: the mark of a delegated judgment names the judgment (ADR-0086 5)."""

    def test_the_mark_is_the_last_of_the_list(self) -> None:
        assert JOURNAL_MARKS[-1] == DELEGATED == "delegated"

    @pytest.mark.parametrize("kind", ["conclude", "decide", "observe"])
    def test_it_is_the_judgment_id_on_any_type_of_event(self, kind: str) -> None:
        event = {"type": kind, "metadata": {DELEGATED: "LIB-J01"}}
        assert delegated_of(event) == "LIB-J01"

    @pytest.mark.parametrize(
        "event",
        [
            {},
            {"metadata": None},
            {"metadata": {"direction": "supports"}},
            {"metadata": {"delegated": True}},
            {"metadata": {"delegated": ""}},
        ],
    )
    def test_an_event_without_a_judgment_id_has_none(self, event: dict) -> None:
        assert delegated_of(event) is None
