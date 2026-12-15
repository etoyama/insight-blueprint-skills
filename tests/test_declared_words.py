"""The words of the declaration of the invariants (Epic 41, Story 41.11, US-3 AC 6).

Test list: every key of ``DECLARED_KEYS`` has a word; a declaration is said one
key a line, in the order of ``DECLARED_KEYS``, each value in words the analyst
reads (a count with its tolerance as a percent, a range by its ends, a share as a
percent); a key the scope holds but the machine does not read is named, so a key
spelt wrongly is seen; a value in a shape the words do not know is said as
written. The analysis note, the check before a hand-over and a fix of the scope
take their lines from here. Synthetic data only.
"""

from __future__ import annotations

import json

import pytest

from insight_blueprint.models.design import DECLARED_KEYS, DataScope
from skills._shared.declared_words import (
    DECLARED_WORDS,
    NOT_DECLARED,
    declaration,
    declaration_lines,
    declared_value,
    declares,
)

_SENTENCES = {
    "population": "2026年1〜3月の宿泊予約",
    "grain": "予約1件",
    "denominator": "予約の全件",
}


def _scope(**keys: object) -> DataScope:
    return DataScope.model_validate({**_SENTENCES, **keys})


class TestTheWords:
    def test_every_declared_key_has_a_word(self) -> None:
        assert tuple(DECLARED_WORDS) == DECLARED_KEYS

    def test_no_two_keys_share_a_word(self) -> None:
        assert len(set(DECLARED_WORDS.values())) == len(DECLARED_WORDS)


class TestADeclarationIsSaidOneKeyALine:
    def test_every_key_in_the_order_of_the_keys(self) -> None:
        scope = _scope(
            max_dropped_share=0.1,
            ranges={"wait_days": {"min": 0, "max": 30}, "rate": {"min": 0}},
            period_end="2026-03-31",
            period_start="2026-01-01",
            period_column="reserved_on",
            denominator_count={"expected": 12000, "tolerance": 0.05},
            grain_keys=["reservation_id", "guest_id"],
        )

        assert declaration_lines(scope) == (
            "粒度のキー: reservation_id、guest_id",
            "分母の期待件数: 12,000件（許容幅 ±5%）",
            "期間の列: reserved_on",
            "期間の始め: 2026-01-01（この日を含む）",
            "期間の終わり: 2026-03-31（この日を含む）",
            "値域: wait_days は 0 以上 30 以下、rate は 0 以上",
            "落としてよい行の割合の上限: 10%",
        )

    def test_only_the_keys_declared(self) -> None:
        scope = _scope(grain_keys=["reservation_id"])

        assert declaration_lines(scope) == ("粒度のキー: reservation_id",)

    def test_a_range_open_below_says_its_upper_end(self) -> None:
        scope = _scope(ranges={"price": {"max": 99.5}})

        assert declaration_lines(scope) == ("値域: price は 99.5 以下",)

    def test_an_exact_count_says_no_tolerance(self) -> None:
        scope = _scope(denominator_count={"expected": 7, "tolerance": 0})

        assert declaration_lines(scope) == ("分母の期待件数: 7件（許容幅 ±0%）",)

    def test_a_share_with_a_fraction_of_a_percent_keeps_it(self) -> None:
        scope = _scope(max_dropped_share=0.025)

        assert declaration_lines(scope) == ("落としてよい行の割合の上限: 2.5%",)

    def test_a_scope_that_declares_nothing_gives_no_line(self) -> None:
        assert declaration_lines(_scope()) == ()
        assert not declares(_scope())

    def test_a_scope_that_declares_a_key_declares(self) -> None:
        assert declares(_scope(max_dropped_share=0.1))


class TestAKeyTheMachineDoesNotRead:
    """ADR-0101 2: a key spelt wrongly is kept and not read; the note names it."""

    def test_a_key_spelt_wrongly_is_named_after_the_declaration(self) -> None:
        scope = _scope(grain_keys=["reservation_id"], grain_key=["guest_id"])

        assert declaration_lines(scope) == (
            "粒度のキー: reservation_id",
            "数の確かめに使わないキー: grain_key",
        )

    def test_a_key_spelt_wrongly_alone_still_names_it_but_declares_nothing(
        self,
    ) -> None:
        scope = _scope(grain_key=["guest_id"], period="2026年1〜3月")

        assert declaration_lines(scope) == (
            "数の確かめに使わないキー: grain_key、period",
        )
        assert not declares(scope)


class TestAValueOfAFix:
    """A fix of the scope holds the values as the record wrote them."""

    @pytest.mark.parametrize(
        ("key", "value", "said"),
        [
            ("grain_keys", ["a", "b"], "a、b"),
            (
                "denominator_count",
                {"expected": 12000, "tolerance": 0.05},
                "12,000件（許容幅 ±5%）",
            ),
            ("period_start", "2026-01-01", "2026-01-01（この日を含む）"),
            ("ranges", {"x": {"min": -1.5, "max": 2}}, "x は -1.5 以上 2 以下"),
            ("max_dropped_share", 0.1, "10%"),
        ],
    )
    def test_a_value_as_written_in_the_record_is_said_in_words(
        self, key: str, value: object, said: str
    ) -> None:
        assert declared_value(key, value) == said

    @pytest.mark.parametrize(
        ("key", "value"),
        [
            ("denominator_count", {"expected": 3}),
            ("ranges", ["x"]),
            ("max_dropped_share", "一割"),
            ("grain_keys", "a"),
        ],
    )
    def test_a_value_in_a_shape_the_words_do_not_know_is_said_as_written(
        self, key: str, value: object
    ) -> None:
        written = value if isinstance(value, str) else json.dumps(value)

        assert declared_value(key, value) == written


class TestWhatAPlaceShows:
    """The one rule of the note and the check before a hand-over."""

    def test_a_declaration_is_its_lines(self) -> None:
        scope = _scope(grain_keys=["a"])

        assert declaration(scope) == declaration_lines(scope)

    def test_keys_kept_unread_alone_say_nothing_is_declared_first(self) -> None:
        scope = _scope(grain_key=["a"])

        assert declaration(scope) == (
            NOT_DECLARED,
            "数の確かめに使わないキー: grain_key",
        )

    def test_a_scope_with_no_key_at_all_gives_nothing(self) -> None:
        # Each place says it is not written in its own way.
        assert declaration(_scope()) == ()
