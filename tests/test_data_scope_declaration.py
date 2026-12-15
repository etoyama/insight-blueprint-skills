"""The keys of a data scope a machine reads (Epic 41, Story 41.2).

A design that writes none of them is saved, hashed and read as before: the
digests below were computed before the keys existed and are pinned.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from pydantic import ValidationError

from insight_blueprint.models.check import (
    DesignCheck,
    design_digest,
    file_digest,
)
from insight_blueprint.models.design import DECLARED_KEYS, AnalysisDesign, DataScope
from insight_blueprint.models.precheck import (
    ColumnProfile,
    DataProbe,
    DesignPrecheck,
    SelfCheck,
    SelfCheckItem,
    SelfCheckLens,
    SourceProbe,
    precheck_digest,
)
from tests.test_check_models import _items

_NOW = datetime.fromisoformat("2026-01-01T00:00:00+09:00")
_SCOPE = {"population": "p", "grain": "g", "denominator": "d"}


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


def _scope(**keys: object) -> dict:
    return {**_SCOPE, **keys}


class TestADesignThatDeclaresNothingKeepsItsDigests:
    @pytest.mark.parametrize(
        ("design", "design_name", "precheck_name"),
        [
            (
                _design(),
                "sha256:bb229c553369d4fae9ed455403eb7065fc5a1c23a995ee7970c2461746739887",
                "sha256:ecf9dc473f81c4407ece7d335ff1a7fe3da22f6f41e773cfacc8cd5cdb0db67f",
            ),
            (
                _design(data_scope=_scope()),
                "sha256:830cb38f312fdc712f35d8e8281206c476b346768d87cd4727aa47d82e372513",
                "sha256:fd0c72efc5dda09c49d6efb879eb5f67c8e6c2b26da1a7fe8cc35abac05bfc36",
            ),
            (
                _design(data_scope=_scope(period="2024")),
                "sha256:ddf60fc381ac7cfd110eea16a2022c8a5b320d04c61b604f4c92c942c579ba4a",
                "sha256:2a6f0558e263d77ccf49d7c10f919f66750cee178335516f5186faebb1ac4187",
            ),
        ],
        ids=["no scope", "three sentences", "three sentences and a period"],
    )
    def test_the_digests_are_the_ones_computed_before_the_keys_existed(
        self, design: dict, design_name: str, precheck_name: str
    ) -> None:
        assert design_digest(design) == design_name
        assert precheck_digest(design) == precheck_name

    def test_no_declared_key_is_written_not_even_as_null(self) -> None:
        dumped = AnalysisDesign.model_validate(_design(data_scope=_scope()))
        assert dumped.model_dump(mode="json")["data_scope"] == _SCOPE

    def test_an_explicit_null_is_written_back_without_the_key(self) -> None:
        design = AnalysisDesign.model_validate(
            _design(data_scope=_scope(grain_keys=None, ranges=None))
        )
        assert design.model_dump(mode="json")["data_scope"] == _SCOPE


class TestWhatEachKeyAccepts:
    def test_every_key_declared_reads_back(self) -> None:
        scope = DataScope.model_validate(
            _scope(
                grain_keys=["user_id", "month"],
                denominator_count={"expected": 1200, "tolerance": 0.05},
                period_column="ordered_at",
                period_start="2024-01-01",
                period_end="2024-12-31",
                ranges={"age": {"min": 0, "max": 120}, "score": {"min": 0.0}},
                max_dropped_share=0.1,
            )
        )
        assert scope.model_dump(mode="json") == _scope(
            grain_keys=["user_id", "month"],
            denominator_count={"expected": 1200, "tolerance": 0.05},
            period_column="ordered_at",
            period_start="2024-01-01",
            period_end="2024-12-31",
            ranges={"age": {"min": 0.0, "max": 120.0}, "score": {"min": 0.0}},
            max_dropped_share=0.1,
        )

    def test_the_declared_keys_are_the_optional_fields_of_the_scope(self) -> None:
        optional = {
            name
            for name, field in DataScope.model_fields.items()
            if not field.is_required()
        }
        assert set(DECLARED_KEYS) == optional

    def test_a_key_left_unwritten_is_none(self) -> None:
        scope = DataScope.model_validate(_SCOPE)
        for key in DECLARED_KEYS:
            assert getattr(scope, key) is None

    def test_an_open_end_of_a_range_is_left_out_of_what_is_written(self) -> None:
        scope = DataScope.model_validate(
            _scope(ranges={"low": {"min": 0}, "high": {"max": 9}})
        )
        assert scope.model_dump(mode="json")["ranges"] == {
            "low": {"min": 0.0},
            "high": {"max": 9.0},
        }

    @pytest.mark.parametrize(
        ("keys", "message"),
        [
            ({"grain_keys": "user_id"}, "valid list"),
            ({"grain_keys": []}, "grain_keys: name at least one column"),
            ({"grain_keys": [" "]}, "non-blank text"),
            ({"grain_keys": [""]}, "non-blank text"),
            ({"grain_keys": ["a", "a"]}, "grain_keys: a column is named once"),
            ({"grain_keys": [1]}, "valid string"),
            ({"denominator_count": {"expected": 10}}, "Field required"),
            ({"denominator_count": {"expected": -1, "tolerance": 0.1}}, "greater than"),
            ({"denominator_count": {"expected": True, "tolerance": 0.1}}, "valid int"),
            ({"denominator_count": {"expected": "10", "tolerance": 0.1}}, "valid int"),
            ({"denominator_count": {"expected": 10.5, "tolerance": 0.1}}, "valid int"),
            (
                {"denominator_count": {"expected": 10, "tolerance": -0.1}},
                "greater than",
            ),
            ({"denominator_count": {"expected": 10, "tolerance": 1.5}}, "less than"),
            (
                {"denominator_count": {"expected": 10, "tolerance": 0.1, "x": 1}},
                "Extra inputs are not permitted",
            ),
            ({"period_column": " "}, "non-blank text"),
            ({"period_start": "2024-01-01"}, "period_start and period_end need it"),
            ({"period_end": "2024-01-01"}, "period_start and period_end need it"),
            ({"period_column": "d"}, "period_column needs one"),
            (
                {
                    "period_column": "d",
                    "period_start": "2024-02-01",
                    "period_end": "2024-01-01",
                },
                "it is after period_end",
            ),
            (
                {"period_column": "d", "period_start": "soon"},
                "valid date or datetime",
            ),
            ({"ranges": {}}, "ranges: give at least one column"),
            ({"ranges": {" ": {"min": 0}}}, "non-blank text"),
            ({"ranges": {"a": {}}}, "a range needs min or max, or both"),
            ({"ranges": {"a": {"min": 5, "max": 1}}}, "min 5.0 is above max 1.0"),
            ({"ranges": {"a": {"min": True}}}, "valid number"),
            ({"ranges": {"a": {"min": float("nan")}}}, "finite number"),
            ({"ranges": {"a": {"max": float("inf")}}}, "finite number"),
            (
                {"ranges": {"a": {"min": 0, "extra": 1}}},
                "Extra inputs are not permitted",
            ),
            ({"max_dropped_share": -0.1}, "greater than"),
            ({"max_dropped_share": 1.1}, "less than"),
            ({"max_dropped_share": True}, "valid number"),
        ],
    )
    def test_a_value_the_key_cannot_hold_is_refused(
        self, keys: dict, message: str
    ) -> None:
        with pytest.raises(ValidationError, match=message):
            DataScope.model_validate(_scope(**keys))

    @pytest.mark.parametrize(
        "keys",
        [
            {"period_column": "d", "period_start": "2024-01-01"},
            {"period_column": "d", "period_end": "2024-01-01"},
            {
                "period_column": "d",
                "period_start": "2024-01-01",
                "period_end": "2024-01-01",
            },
            {"ranges": {"a": {"min": 1, "max": 1}}},
            {"denominator_count": {"expected": 0, "tolerance": 0}},
            {"max_dropped_share": 0},
            {"max_dropped_share": 1},
        ],
    )
    def test_the_edges_of_a_rule_are_accepted(self, keys: dict) -> None:
        DataScope.model_validate(_scope(**keys))

    def test_a_key_this_plugin_does_not_know_is_kept_and_written_back(self) -> None:
        design = AnalysisDesign.model_validate(
            _design(data_scope=_scope(grain_key=["user_id"], period="2024"))
        )
        assert design.model_dump(mode="json")["data_scope"] == _scope(
            grain_key=["user_id"], period="2024"
        )


class TestADeclarationMovesTheDigests:
    _KEYS = [
        {"grain_keys": ["user_id"]},
        {"denominator_count": {"expected": 10, "tolerance": 0.1}},
        {"period_column": "d", "period_start": "2024-01-01"},
        {"ranges": {"a": {"min": 0}}},
        {"max_dropped_share": 0.1},
    ]

    @pytest.mark.parametrize("keys", _KEYS)
    def test_a_declared_key_changes_both_digests(self, keys: dict) -> None:
        bare, declared = (
            _design(data_scope=_scope()),
            _design(data_scope=_scope(**keys)),
        )
        assert design_digest(bare) != design_digest(declared)
        assert precheck_digest(bare) != precheck_digest(declared)

    def test_a_changed_value_changes_both_digests(self) -> None:
        a = _design(data_scope=_scope(max_dropped_share=0.1))
        b = _design(data_scope=_scope(max_dropped_share=0.2))
        assert design_digest(a) != design_digest(b)
        assert precheck_digest(a) != precheck_digest(b)

    def test_a_date_written_as_text_or_as_a_date_is_one_digest(self) -> None:
        text = _design(data_scope=_scope(period_column="d", period_start="2024-01-01"))
        made = _design(
            data_scope=_scope(period_column="d", period_start=date(2024, 1, 1))
        )
        assert design_digest(text) == design_digest(made)
        assert precheck_digest(text) == precheck_digest(made)

    def test_a_check_of_the_design_before_the_declaration_is_not_current(self) -> None:
        before = _design(data_scope=_scope())
        after = _design(data_scope=_scope(grain_keys=["user_id"]))
        check = _check(before)
        assert check.is_current(b"{}", before, None, latest_run=lambda: None)
        assert not check.is_current(b"{}", after, None, latest_run=lambda: None)

    def test_a_self_check_of_the_design_before_the_declaration_is_stale(self) -> None:
        before = _design(data_scope=_scope())
        after = _design(data_scope=_scope(grain_keys=["user_id"]))
        precheck = DesignPrecheck(
            design_id="LIB-H01",
            probe=DataProbe(
                source_ids=["src"],
                probed_at=_NOW,
                sources=[
                    SourceProbe(
                        source_id="src",
                        rows=1,
                        columns=[ColumnProfile(name="a", nulls=0)],
                    )
                ],
            ),
            self_check=SelfCheck(
                design_digest=precheck_digest(before),
                checked_at=_NOW + timedelta(hours=1),
                items=[
                    SelfCheckItem(lens=lens, result="agrees") for lens in SelfCheckLens
                ],
            ),
        )
        assert precheck.reading(before) == "done"
        assert precheck.reading(after) == "stale"


def _check(design: dict) -> DesignCheck:
    return DesignCheck.model_validate(
        {
            "design_id": "LIB-H01",
            "verdict_digest": file_digest(b"{}"),
            "design_digest": design_digest(design),
            "notebook_digest": None,
            "checked_by": "check_agent",
            "items": _items(),
        }
    )
