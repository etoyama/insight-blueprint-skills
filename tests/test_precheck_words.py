"""The words of the precheck on the check before a hand-over (Epic 40, Story 40.4).

Test list (US-4 AC 1, 2): a reason a source was not read is said with what the
analyst can do about it, and the figures it holds; over the limit, a limit of 0
says no limit was written and a limit of 1 or more says it was passed; a size
in bytes is said in a unit a person reads, with the bytes the config takes; a
fix names the field in the page's word and says its values as text; a fix of
a list says only the items that moved.
"""

from __future__ import annotations

import pytest

from insight_blueprint.models.design import DECLARED_KEYS
from insight_blueprint.models.precheck import (
    FieldChange,
    NotProbed,
    NotProbedReason,
    SelfCheckLens,
)
from skills._shared.declared_words import DECLARED_WORDS, NOT_WRITTEN
from skills._shared.design_precheck import FIXABLE_FIELDS
from skills._shared.handover import HandoverRow
from skills._shared.handover_words import HANDOVER_ROW_WORDS
from skills._shared.precheck_words import (
    LENS_WORDS,
    RESULT_WORDS,
    byte_size,
    change_label,
    change_texts,
    not_probed_text,
)


class TestWhyASourceWasNotRead:
    @pytest.mark.parametrize("reason", list(NotProbedReason))
    def test_every_reason_says_the_source_was_not_checked_and_why(
        self, reason: NotProbedReason
    ) -> None:
        figures = (
            {"estimate": 5, "limit": 1} if reason is NotProbedReason.over_limit else {}
        )
        text = not_probed_text(NotProbed(reason=reason, **figures))

        assert text.startswith("確かめていない（")
        assert reason.value not in text

    def test_each_reason_has_its_own_words(self) -> None:
        texts = {
            not_probed_text(
                NotProbed(reason=r, estimate=5, limit=1)
                if r is NotProbedReason.over_limit
                else NotProbed(reason=r)
            )
            for r in NotProbedReason
        }

        assert len(texts) == len(NotProbedReason)

    def test_over_a_limit_it_says_the_estimate_and_the_limit(self) -> None:
        text = not_probed_text(
            NotProbed(reason="over_limit", estimate=3_435_973_836, limit=1_000_000_000)
        )

        assert "3.4 GB（3,435,973,836 バイト）" in text
        assert "1 GB（1,000,000,000 バイト）" in text

    def test_a_limit_of_zero_says_no_limit_is_written_and_where(self) -> None:
        text = not_probed_text(
            NotProbed(reason="over_limit", estimate=3_435_973_836, limit=0)
        )

        assert "3.4 GB（3,435,973,836 バイト）" in text
        assert "probe.max_bytes_processed" in text
        assert "0 バイト" not in text

    def test_a_project_not_listed_names_the_list_to_write_it_in(self) -> None:
        text = not_probed_text(NotProbed(reason="project_not_listed"))

        assert "probe.bigquery_projects" in text


class TestASizeInBytes:
    @pytest.mark.parametrize(
        ("size", "said"),
        [
            (0, "0 B"),
            (999, "999 B"),
            (1_000, "1 KB"),
            (52_400_000, "52.4 MB"),
            (1_000_000_000, "1 GB"),
            (3_435_973_836, "3.4 GB"),
            (2_500_000_000_000, "2.5 TB"),
        ],
    )
    def test_it_is_said_in_the_largest_unit_under_it(
        self, size: int, said: str
    ) -> None:
        assert byte_size(size) == said


class TestAFix:
    @pytest.mark.parametrize(
        ("field", "row"),
        [
            ("data_scope.population", HandoverRow.population),
            ("data_scope.grain", HandoverRow.grain),
            ("data_scope.denominator", HandoverRow.denominator),
            ("source_ids", HandoverRow.sources),
            ("methodology.method", HandoverRow.method),
            ("methodology.steps", HandoverRow.extraction),
        ],
    )
    def test_a_field_the_check_shows_is_named_as_its_row(
        self, field: str, row: HandoverRow
    ) -> None:
        assert change_label(field) == HANDOVER_ROW_WORDS[row]

    @pytest.mark.parametrize("field", FIXABLE_FIELDS)
    def test_every_field_a_self_check_fixes_is_named_in_the_analysts_word(
        self, field: str
    ) -> None:
        assert change_label(field) != field

    @pytest.mark.parametrize("key", DECLARED_KEYS)
    def test_a_declared_key_is_named_as_the_note_names_it(self, key: str) -> None:
        # Epic 41 US-3 AC 6: a data_fit fix of a key reads as the note says it.
        assert change_label(f"data_scope.{key}") == DECLARED_WORDS[key]

    def test_a_fix_of_a_declared_key_says_its_values_as_the_note_does(self) -> None:
        change = FieldChange(
            field="data_scope.denominator_count",
            before={"expected": 12000, "tolerance": 0.05},
            after={"expected": 9000, "tolerance": 0.05},
        )

        assert change_texts(change) == (
            ("12,000件（許容幅 ±5%）",),
            ("9,000件（許容幅 ±5%）",),
        )

    def test_a_fix_of_the_whole_scope_names_each_key_a_sentence_apart(
        self,
    ) -> None:
        # A value holds 「、」 itself (two grain keys), so the keys part by 「。」.
        change = FieldChange(
            field="data_scope",
            before={"population": "p", "grain_keys": ["a", "b"], "period": "2024"},
            after={"population": "p", "ranges": {"days": {"min": 0}}},
        )

        assert change_texts(change) == (
            ("対象: p。粒度のキー: a、b。period: 2024",),
            ("対象: p。値域: days は 0 以上",),
        )

    def test_a_sentence_that_ends_its_own_way_is_not_parted_twice(self) -> None:
        change = FieldChange(
            field="data_scope",
            before={"population": "p。", "extra": {"a": 1}},
            after={"population": "q"},
        )

        assert change_texts(change) == (
            ('対象: p。extra: {"a": 1}',),
            ("対象: q",),
        )

    def test_a_key_the_scope_keeps_unread_is_named_as_the_note_names_it(
        self,
    ) -> None:
        assert change_label("data_scope.period") == "period"

    def test_a_fix_of_the_grain_keys_says_them_whole_as_the_note_does(
        self,
    ) -> None:
        change = FieldChange(
            field="data_scope.grain_keys", before=["a"], after=["a", "b"]
        )

        assert change_texts(change) == (("a",), ("a、b",))

    def test_grain_keys_written_first_say_none_were_before(self) -> None:
        change = FieldChange(
            field="data_scope.grain_keys", before=None, after=["a", "b"]
        )

        # A cell of the table of fixes: no full stop.
        assert change_texts(change) == (("書かれていない",), ("a、b",))

    def test_a_field_without_a_word_is_named_as_written(self) -> None:
        assert change_label("methodology.window") == "methodology.window"

    def test_a_text_is_said_as_it_is(self) -> None:
        change = FieldChange(
            field="data_scope.population", before="5年分", after="1年分"
        )

        assert change_texts(change) == (("5年分",), ("1年分",))

    def test_an_empty_side_says_it_was_not_written(self) -> None:
        change = FieldChange(field="data_scope", before=None, after={"population": "x"})

        before, _ = change_texts(change)

        assert before == (NOT_WRITTEN,)

    def test_a_list_says_only_the_items_that_moved(self) -> None:
        change = FieldChange(
            field="source_ids",
            before=["lib_holds", "lib_old"],
            after=["lib_holds", "lib_new"],
        )

        assert change_texts(change) == (("lib_old",), ("lib_new",))

    def test_a_metric_whose_filter_narrowed_is_said_in_full(self) -> None:
        kept = {"target": "待ち日数", "tier": "secondary"}
        was = {"target": "期限切れ率", "tier": "primary", "filter": "2021年度から"}
        now = {"target": "期限切れ率", "tier": "primary", "filter": "2025年度から"}
        change = FieldChange(field="metrics", before=[was, kept], after=[now, kept])

        before, after = change_texts(change)

        assert len(before) == len(after) == 1
        assert "2021年度から" in before[0] and "期限切れ率" in before[0]
        assert "2025年度から" in after[0]
        assert "待ち日数" not in before[0] + after[0]

    def test_a_step_is_said_as_its_query(self) -> None:
        change = FieldChange(
            field="methodology.steps",
            before=[{"description": "SELECT 1 WHERE y >= 2021"}],
            after=[{"description": "SELECT 1 WHERE y >= 2025"}],
        )

        assert change_texts(change) == (
            ("SELECT 1 WHERE y >= 2021",),
            ("SELECT 1 WHERE y >= 2025",),
        )

    def test_a_list_moved_only_in_its_order_is_said_whole(self) -> None:
        change = FieldChange(field="source_ids", before=["a", "b"], after=["b", "a"])

        assert change_texts(change) == (("a", "b"), ("b", "a"))


class TestTheLensesAndResults:
    def test_every_lens_and_result_has_a_word(self) -> None:
        assert set(LENS_WORDS) == set(SelfCheckLens)
        assert set(RESULT_WORDS) == {"agrees", "fixed", "not_checkable"}

    def test_the_two_lenses_that_read_the_data_are_asked_as_a_question(self) -> None:
        assert LENS_WORDS[SelfCheckLens.data_fit].endswith("か")
        assert LENS_WORDS[SelfCheckLens.census_inference].endswith("か")


class TestAListFixedOnOneSide:
    def test_an_item_only_added_says_none_left_it(self) -> None:
        from skills._shared.precheck_words import (
            NO_VALUE,
        )

        change = FieldChange(field="source_ids", before=["a"], after=["a", "b"])

        assert change_texts(change) == ((NO_VALUE,), ("b",))


def test_a_figure_in_brackets_is_followed_by_no_space() -> None:
    text = not_probed_text(NotProbed(reason="over_limit", estimate=5_000, limit=1_000))

    assert "） " not in text


def test_an_empty_text_says_it_was_not_written() -> None:
    change = FieldChange(field="hypothesis_background", before="", after="x")

    assert change_texts(change) == ((NOT_WRITTEN,), ("x",))


def test_the_legend_names_the_design_read_but_not_read_again() -> None:
    from skills._shared.tree_words import legend

    text = str(legend())

    assert "読み直しが無い" in text
