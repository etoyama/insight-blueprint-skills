"""The record of a precheck of the data (Epic 40, Story 40.1, ADR-0094).

Test list: a column says only its own figures; a number lists no values; a text
is cut; a source is read or not probed, never both; the probe holds one source
for each source_id, in order.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from insight_blueprint.models.precheck import (
    ELLIPSIS,
    MAX_LISTED_VALUES,
    MAX_TEXT_LENGTH,
    ColumnProfile,
    DataProbe,
    DesignPrecheck,
    NotProbed,
    NotProbedReason,
    SourceProbe,
)

NOW = datetime.fromisoformat("2026-12-13T10:00:00+09:00")


def _read(source_id: str = "src") -> SourceProbe:
    return SourceProbe(
        source_id=source_id, rows=1, columns=[ColumnProfile(name="a", nulls=0)]
    )


class TestAColumnSaysOnlyItsOwnFigures:
    def test_quartiles_and_values_are_not_held_together(self) -> None:
        with pytest.raises(ValidationError, match="not both"):
            ColumnProfile(name="a", nulls=0, quartiles=(1.0, 2.0, 3.0), values=[1, 2])

    def test_values_up_to_the_limit_are_held(self) -> None:
        values = list(range(MAX_LISTED_VALUES))
        assert ColumnProfile(name="a", nulls=0, values=values).values == values

    def test_values_over_the_limit_are_refused(self) -> None:
        with pytest.raises(ValidationError, match="not listed"):
            ColumnProfile(name="a", nulls=0, values=list(range(MAX_LISTED_VALUES + 1)))

    def test_a_text_of_the_limit_and_the_ellipsis_is_held(self) -> None:
        text = "x" * MAX_TEXT_LENGTH + ELLIPSIS
        assert ColumnProfile(name="a", nulls=0, min=text).min == text

    @pytest.mark.parametrize("field", ["min", "max"])
    def test_a_longer_text_range_is_refused(self, field: str) -> None:
        with pytest.raises(ValidationError, match="is cut"):
            ColumnProfile.model_validate(
                {"name": "a", "nulls": 0, field: "x" * (MAX_TEXT_LENGTH + 2)}
            )

    def test_a_longer_listed_text_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="is cut"):
            ColumnProfile(name="a", nulls=0, values=["x" * (MAX_TEXT_LENGTH + 2)])

    def test_nulls_are_not_negative(self) -> None:
        with pytest.raises(ValidationError):
            ColumnProfile(name="a", nulls=-1)

    def test_a_field_the_record_does_not_know_is_refused(self) -> None:
        with pytest.raises(ValidationError):
            ColumnProfile.model_validate({"name": "a", "nulls": 0, "by_group": {}})


class TestASourceIsReadOrNotProbed:
    def test_rows_and_columns_are_held_together(self) -> None:
        assert _read().rows == 1

    def test_a_reason_alone_is_held(self) -> None:
        probe = SourceProbe(
            source_id="s", not_probed=NotProbed(reason=NotProbedReason.unreadable)
        )
        assert probe.columns is None

    def test_neither_is_refused(self) -> None:
        with pytest.raises(ValidationError):
            SourceProbe(source_id="s")

    def test_both_are_refused(self) -> None:
        with pytest.raises(ValidationError):
            SourceProbe(
                source_id="s",
                rows=1,
                columns=[],
                not_probed=NotProbed(reason=NotProbedReason.unsupported),
            )

    def test_rows_without_columns_are_refused(self) -> None:
        with pytest.raises(ValidationError):
            SourceProbe(source_id="s", rows=1)

    def test_a_reason_carries_nothing_that_names_where_the_source_lives(self) -> None:
        # Beside the reason, only the estimate and the limit, both counts of
        # bytes (Story 40.3, ADR-0098): neither can hold a path or a name.
        assert set(NotProbed.model_fields) == {"reason", "estimate", "limit"}
        for figure in ("estimate", "limit"):
            assert NotProbed.model_fields[figure].annotation == int | None


class TestTheProbeHoldsOneSourceForEachId:
    def test_the_sources_follow_the_ids_in_order(self) -> None:
        probe = DataProbe(
            source_ids=["b", "a"], probed_at=NOW, sources=[_read("b"), _read("a")]
        )
        assert [s.source_id for s in probe.sources] == ["b", "a"]

    def test_another_order_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="in its order"):
            DataProbe(
                source_ids=["b", "a"], probed_at=NOW, sources=[_read("a"), _read("b")]
            )

    def test_a_missing_source_is_refused(self) -> None:
        with pytest.raises(ValidationError):
            DataProbe(source_ids=["a", "b"], probed_at=NOW, sources=[_read("a")])

    def test_no_source_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="at least one"):
            DataProbe(source_ids=[], probed_at=NOW, sources=[])

    def test_an_id_given_twice_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="more than once"):
            DataProbe(
                source_ids=["a", "a"], probed_at=NOW, sources=[_read("a"), _read("a")]
            )

    def test_the_record_round_trips(self) -> None:
        precheck = DesignPrecheck(
            design_id="LIB-H01",
            probe=DataProbe(source_ids=["a"], probed_at=NOW, sources=[_read("a")]),
        )
        dumped = precheck.model_dump(mode="json", exclude_none=True)
        assert DesignPrecheck.model_validate(dumped) == precheck


def test_a_column_name_longer_than_a_text_may_be_is_refused() -> None:
    with pytest.raises(ValueError, match="text"):
        ColumnProfile(name="n" * (MAX_TEXT_LENGTH + 2), nulls=0)
