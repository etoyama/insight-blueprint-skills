"""The record of a precheck of the data (Epic 40, Story 40.1, ADR-0094).

Test list: a column says only its own figures; a number lists no values; a text
is cut; a source is read or not probed, never both; the probe holds one source
for each source_id, in order.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from pydantic import ValidationError

from insight_blueprint.models.precheck import (
    ELLIPSIS,
    MAX_LISTED_VALUES,
    MAX_TEXT_LENGTH,
    ColumnProfile,
    DataProbe,
    DesignPrecheck,
    DonePrecheck,
    FieldChange,
    NotProbed,
    NotProbedReason,
    PrecheckReading,
    SelfCheck,
    SelfCheckItem,
    SelfCheckLens,
    SourceProbe,
    precheck_digest,
    precheck_json,
    reading_of,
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


# --- Story 40.2 (ADR-0094): the self-check of a design -----------------------
#
# Test list: the lenses are five and in an order; a fixed item says what it did
# and holds a change; a change moves a value; not_checkable is for the two lenses
# that need the data; a self-check holds each lens once; what a self-check may
# say follows from what the probe read; the mark of a scope change follows from
# the changes; the reading follows from the probe, the digest and the times.

LATER = NOW + timedelta(hours=1)
EARLIER = NOW - timedelta(hours=1)


def _not_probed(source_id: str = "src") -> SourceProbe:
    return SourceProbe(
        source_id=source_id, not_probed=NotProbed(reason=NotProbedReason.unreadable)
    )


def _items(**given: SelfCheckItem) -> list[SelfCheckItem]:
    return [
        given.get(lens.value, SelfCheckItem(lens=lens, result="agrees"))
        for lens in SelfCheckLens
    ]


def _precheck(
    sources: list[SourceProbe],
    items: list[SelfCheckItem] | None = None,
    checked_at: datetime = LATER,
) -> DesignPrecheck:
    return DesignPrecheck(
        design_id="LIB-H01",
        probe=DataProbe(
            source_ids=[s.source_id for s in sources],
            probed_at=NOW,
            sources=sources,
        ),
        self_check=None
        if items is None
        else SelfCheck(design_digest="sha256:x", checked_at=checked_at, items=items),
    )


def _fix(lens: SelfCheckLens, field: str = "title") -> SelfCheckItem:
    return SelfCheckItem(
        lens=lens,
        result="fixed",
        note="the data says otherwise",
        changes=[FieldChange(field=field, before="a", after="b")],
    )


class TestTheLenses:
    def test_there_are_five_in_the_order_of_the_record(self) -> None:
        assert [lens.value for lens in SelfCheckLens] == [
            "denominator",
            "grain",
            "primary_metric",
            "data_fit",
            "census_inference",
        ]


class TestAFieldChange:
    def test_a_change_moves_a_value(self) -> None:
        with pytest.raises(ValidationError, match="before"):
            FieldChange(field="title", before="a", after="a")

    def test_a_value_that_was_null_reads_back_from_the_record(self) -> None:
        change = FieldChange(field="data_scope", before=None, after={"grain": "x"})
        dumped = change.model_dump(mode="json", exclude_none=True)
        assert FieldChange.model_validate(dumped) == change

    def test_a_field_the_record_does_not_know_is_refused(self) -> None:
        with pytest.raises(ValidationError):
            FieldChange.model_validate(
                {"field": "title", "before": "a", "after": "b", "why": "x"}
            )


class TestAnItem:
    def test_a_fixed_item_says_what_it_fixed(self) -> None:
        with pytest.raises(ValidationError, match="note"):
            SelfCheckItem(
                lens=SelfCheckLens.grain,
                result="fixed",
                note=" ",
                changes=[FieldChange(field="title", before="a", after="b")],
            )

    def test_a_fixed_item_holds_a_change(self) -> None:
        with pytest.raises(ValidationError, match="changes"):
            SelfCheckItem(lens=SelfCheckLens.grain, result="fixed", note="x")

    def test_an_item_that_agrees_may_hold_changes_kept_from_an_earlier_check(
        self,
    ) -> None:
        item = SelfCheckItem(
            lens=SelfCheckLens.grain,
            result="agrees",
            changes=[FieldChange(field="title", before="a", after="b")],
        )
        assert len(item.changes) == 1

    @pytest.mark.parametrize(
        "lens",
        [SelfCheckLens.denominator, SelfCheckLens.grain, SelfCheckLens.primary_metric],
    )
    def test_the_lenses_that_need_no_data_are_never_not_checkable(
        self, lens: SelfCheckLens
    ) -> None:
        with pytest.raises(ValidationError, match="not_checkable"):
            SelfCheckItem(lens=lens, result="not_checkable", note="x")

    @pytest.mark.parametrize(
        "lens", [SelfCheckLens.data_fit, SelfCheckLens.census_inference]
    )
    def test_the_lenses_that_need_the_data_may_be_not_checkable(
        self, lens: SelfCheckLens
    ) -> None:
        assert SelfCheckItem(lens=lens, result="not_checkable").result == (
            "not_checkable"
        )

    def test_a_result_the_record_does_not_know_is_refused(self) -> None:
        with pytest.raises(ValidationError):
            SelfCheckItem.model_validate({"lens": "grain", "result": "differs"})

    def test_an_item_with_no_note_and_no_change_dumps_compactly(self) -> None:
        precheck = _precheck([_read()], _items())
        item = precheck_json(precheck)["self_check"]["items"][0]
        assert item == {"lens": "denominator", "result": "agrees"}


class TestASelfCheckHoldsEachLensOnce:
    def test_a_lens_that_is_left_out_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="census_inference"):
            SelfCheck(design_digest="sha256:x", checked_at=NOW, items=_items()[:-1])

    def test_a_lens_given_twice_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="grain"):
            SelfCheck(
                design_digest="sha256:x",
                checked_at=NOW,
                items=[*_items(), SelfCheckItem(lens="grain", result="agrees")],
            )

    def test_the_items_are_in_the_order_of_the_lenses(self) -> None:
        with pytest.raises(ValidationError, match="order"):
            SelfCheck(
                design_digest="sha256:x",
                checked_at=NOW,
                items=list(reversed(_items())),
            )


def _not_checkable(lens: SelfCheckLens) -> SelfCheckItem:
    return SelfCheckItem(lens=lens, result="not_checkable", note="no data")


class TestWhatTheSelfCheckMaySayFollowsFromTheProbe:
    def test_with_no_source_read_the_two_lenses_that_need_data_are_not_checkable(
        self,
    ) -> None:
        with pytest.raises(ValidationError, match="data_fit"):
            _precheck([_not_probed()], _items())
        ok = _items(
            data_fit=_not_checkable(SelfCheckLens.data_fit),
            census_inference=_not_checkable(SelfCheckLens.census_inference),
        )
        assert _precheck([_not_probed()], ok).self_check is not None

    def test_with_every_source_read_no_lens_is_not_checkable(self) -> None:
        items = _items(data_fit=_not_checkable(SelfCheckLens.data_fit))
        with pytest.raises(ValidationError, match="not_checkable"):
            _precheck([_read()], items)

    def test_with_some_read_and_some_not_either_is_held(self) -> None:
        sources = [_read("a"), _not_probed("b")]
        both = _items(data_fit=_not_checkable(SelfCheckLens.data_fit))
        assert _precheck(sources, _items()).self_check is not None
        assert _precheck(sources, both).self_check is not None

    def test_a_self_check_made_before_the_probe_is_not_held_to_it(self) -> None:
        # A later probe keeps the self-check, which read the probe before it.
        precheck = _precheck([_not_probed()], _items(), checked_at=EARLIER)
        assert precheck.self_check is not None

    def test_a_record_with_no_self_check_reads(self) -> None:
        assert _precheck([_read()]).self_check is None


class TestTheScopeMark:
    def _marked(self, lens: SelfCheckLens, field: str) -> bool:
        return _precheck(
            [_read()], _items(**{lens.value: _fix(lens, field)})
        ).scope_changed()

    def test_a_record_with_no_self_check_is_not_marked(self) -> None:
        assert not _precheck([_read()]).scope_changed()

    def test_a_self_check_that_changed_nothing_is_not_marked(self) -> None:
        assert not _precheck([_read()], _items()).scope_changed()

    @pytest.mark.parametrize("field", ["title", "metrics", "data_scope.grain"])
    def test_a_fix_under_data_fit_is_marked_whatever_it_changed(
        self, field: str
    ) -> None:
        assert self._marked(SelfCheckLens.data_fit, field)

    @pytest.mark.parametrize(
        "field",
        ["source_ids", "data_scope", "data_scope.population", "data_scope.period"],
    )
    @pytest.mark.parametrize("lens", list(SelfCheckLens)[:3])
    def test_a_fix_of_the_scope_is_marked_under_any_lens(
        self, lens: SelfCheckLens, field: str
    ) -> None:
        assert self._marked(lens, field)

    @pytest.mark.parametrize(
        ("lens", "field"),
        [
            (SelfCheckLens.grain, "data_scope.grain"),
            (SelfCheckLens.denominator, "data_scope.denominator"),
            (SelfCheckLens.primary_metric, "metrics"),
        ],
    )
    def test_a_fix_that_leaves_the_scope_alone_is_not_marked(
        self, lens: SelfCheckLens, field: str
    ) -> None:
        assert not self._marked(lens, field)

    @pytest.mark.parametrize(
        ("lens", "field"),
        [
            (SelfCheckLens.grain, "data_scope.grain_keys"),
            (SelfCheckLens.denominator, "data_scope.denominator_count"),
            (SelfCheckLens.primary_metric, "data_scope.grain_keys"),
        ],
    )
    def test_a_fix_of_a_declared_counting_key_is_not_marked(
        self, lens: SelfCheckLens, field: str
    ) -> None:
        assert not self._marked(lens, field)

    @pytest.mark.parametrize(
        "field", ["data_scope.grain_keys", "data_scope.denominator_count"]
    )
    def test_a_fix_of_a_declared_counting_key_under_data_fit_is_marked(
        self, field: str
    ) -> None:
        assert self._marked(SelfCheckLens.data_fit, field)

    @pytest.mark.parametrize(
        "field",
        [
            "data_scope.period_column",
            "data_scope.period_start",
            "data_scope.period_end",
            "data_scope.ranges",
            "data_scope.max_dropped_share",
        ],
    )
    @pytest.mark.parametrize(
        "lens",
        [
            SelfCheckLens.denominator,
            SelfCheckLens.grain,
            SelfCheckLens.primary_metric,
        ],
    )
    def test_a_fix_of_a_declared_key_that_selects_rows_is_marked_under_a_lens_that_reads_no_data(
        self, lens: SelfCheckLens, field: str
    ) -> None:
        assert self._marked(lens, field)

    def test_a_change_kept_under_an_item_that_agrees_still_marks(self) -> None:
        kept = SelfCheckItem(
            lens=SelfCheckLens.data_fit,
            result="agrees",
            changes=[FieldChange(field="title", before="a", after="b")],
        )
        assert _precheck([_read()], _items(data_fit=kept)).scope_changed()


def _design(**fields: object) -> dict:
    return {
        "id": "LIB-H01",
        "theme_id": "LIB",
        "title": "t",
        "hypothesis_statement": "s",
        "hypothesis_background": "b",
        "source_ids": ["src"],
        **fields,
    }


class TestTheDigest:
    def test_a_field_outside_the_prechecked_ones_does_not_change_it(self) -> None:
        assert precheck_digest(_design(title="a")) == precheck_digest(
            _design(title="b")
        )

    @pytest.mark.parametrize(
        "field, value",
        [
            ("source_ids", ["other"]),
            ("data_scope", {"population": "p", "grain": "g", "denominator": "d"}),
            ("methodology", {"method": "other"}),
            ("metrics", [{"target": "m", "tier": "primary", "comparison": "x"}]),
        ],
    )
    def test_a_prechecked_field_changes_it(self, field: str, value: object) -> None:
        assert precheck_digest(_design(**{field: value})) != precheck_digest(_design())

    def test_it_names_other_fields_than_the_digest_of_a_check(self) -> None:
        from insight_blueprint.models.check import design_digest

        assert precheck_digest(_design()) != design_digest(_design())


class TestTheReading:
    def _done(self, **design: object) -> tuple[DesignPrecheck, dict]:
        file = _design(**design)
        precheck = _precheck([_read()], _items())
        assert precheck.self_check is not None
        precheck.self_check.design_digest = precheck_digest(file)
        return precheck, file

    def test_with_no_self_check_it_is_no_self_check(self) -> None:
        assert _precheck([_read()]).reading(_design()) == "no_self_check"

    def test_a_self_check_of_the_design_as_it_is_is_done(self) -> None:
        precheck, file = self._done()
        assert precheck.reading(file) == "done"

    def test_a_field_outside_the_prechecked_ones_keeps_it_done(self) -> None:
        precheck, file = self._done()
        assert precheck.reading({**file, "title": "another"}) == "done"

    @pytest.mark.parametrize(
        "field, value",
        [
            ("data_scope", {"population": "p", "grain": "g", "denominator": "d"}),
            ("methodology", {"method": "other"}),
            ("metrics", [{"target": "m", "tier": "primary", "comparison": "x"}]),
        ],
    )
    def test_a_prechecked_field_that_changed_makes_it_stale(
        self, field: str, value: object
    ) -> None:
        precheck, file = self._done()
        assert precheck.reading({**file, field: value}) == "stale"

    def test_sources_the_probe_did_not_read_make_it_stale_even_with_no_self_check(
        self,
    ) -> None:
        assert _precheck([_read()]).reading(_design(source_ids=["other"])) == "stale"

    def test_a_source_listed_twice_is_one_source(self) -> None:
        precheck, file = self._done(source_ids=["src", "src"])
        assert precheck.reading(file) == "done"

    def test_the_same_sources_in_another_order_are_stale(self) -> None:
        sources = [_read("a"), _read("b")]
        precheck = _precheck(sources)
        assert precheck.reading(_design(source_ids=["b", "a"])) == "stale"

    def test_a_design_that_does_not_read_is_stale(self) -> None:
        precheck, _ = self._done()
        assert precheck.reading({"id": "x"}) == "stale"

    def test_a_self_check_older_than_the_probe_is_stale(self) -> None:
        file = _design()
        precheck = _precheck([_read()], _items(), checked_at=EARLIER)
        assert precheck.self_check is not None
        precheck.self_check.design_digest = precheck_digest(file)
        assert precheck.reading(file) == "stale"


class TestADoneReadingHoldsWhatWasDone:
    def _record(self) -> tuple[DesignPrecheck, dict]:
        file = _design()
        precheck = _precheck([_read()], _items())
        assert precheck.self_check is not None
        precheck.self_check.design_digest = precheck_digest(file)
        return precheck, file

    def test_a_done_reading_holds_the_probe_and_its_self_check(self) -> None:
        precheck, file = self._record()
        done = reading_of("LIB-H01", file, precheck).done
        assert done == DonePrecheck(precheck.probe, precheck.self_check)

    def test_a_reading_that_is_not_done_holds_none(self) -> None:
        precheck, file = self._record()
        stale = reading_of(
            "LIB-H01", {**file, "methodology": {"method": "x"}}, precheck
        )
        assert stale.state == "stale"
        assert stale.done is None
        assert reading_of("LIB-H01", file, None).done is None

    def test_a_reading_said_done_without_what_was_done_is_refused(self) -> None:
        with pytest.raises(ValueError, match="done"):
            PrecheckReading("LIB-H01", "done", False, False, None)

    def test_a_reading_not_done_with_what_was_done_is_refused(self) -> None:
        precheck, _ = self._record()
        assert precheck.self_check is not None
        done = DonePrecheck(precheck.probe, precheck.self_check)
        with pytest.raises(ValueError, match="done"):
            PrecheckReading("LIB-H01", "stale", False, False, precheck, done)
