"""Structure tests for the declared keys of the data scope and the material of a metric (Epic 41, Story 41.2).

``/analysis-design`` tells how the keys are written, the notebook contract tells how the
material of a value is written, and the handover procedure tells which keys the scope mark
reads. The examples the prose shows are validated by the models, so an example never drifts
from what the models accept (ADR-0010).
"""

from __future__ import annotations

import re

import pytest
import yaml

from insight_blueprint.models.design import DECLARED_KEYS, DataScope
from insight_blueprint.models.material import Aggregation, MetricMaterial
from tests.skills._markdown import said_together, section, table_row, unwrap
from tests.skills.test_notebook_contract_structure import (
    _contract,
    _results_examples,
)
from tests.skills.test_skill_structure import SKILLS_DIR, _read_skill

HEADING = "#### Declaring the data scope for a machine to read"
HANDOVER = SKILLS_DIR / "analysis-auto" / "references" / "handover.md"


def _declaration() -> str:
    return section(_read_skill("analysis-design"), HEADING)


def _declaration_example() -> dict:
    (block,) = re.findall(r"```yaml\n(.*?)```", _declaration(), re.DOTALL)
    return yaml.safe_load(block)


class TestTheDesignSkillSaysHowToDeclare:
    """US-3 AC 3: the seven keys, their types and an example that validates."""

    @pytest.mark.parametrize("key", DECLARED_KEYS)
    def test_each_key_is_named_with_its_shape(self, key: str) -> None:
        shape, meaning = table_row(_declaration(), f"`{key}`")[1:]
        assert shape and meaning

    def test_the_example_declares_every_key_and_validates(self) -> None:
        scope = _declaration_example()["data_scope"]
        assert set(DECLARED_KEYS) <= set(scope)
        DataScope.model_validate(scope)

    def test_every_key_is_optional_and_the_sentences_stay(self) -> None:
        text = unwrap(_declaration())
        assert said_together(text, "every key", "optional")
        assert said_together(text, "`period`", "sentence", "still")

    def test_a_misspelled_key_is_kept_and_not_read(self) -> None:
        text = unwrap(_declaration())
        assert said_together(text, "does not list", "kept", "not read", "spelling")
        assert said_together(text, "`grain_key`", "declares nothing")
        assert "grain_key" not in DECLARED_KEYS

    def test_a_change_of_the_scope_keeps_the_declared_keys_it_does_not_pass(
        self,
    ) -> None:
        # ADR-0101 7: the command keeps them; null removes one.
        text = unwrap(_declaration())
        assert said_together(
            text, "`design_io update`", "keeps", "declared key", "does not pass"
        )
        assert said_together(text, "`null`", "removes")

    def test_a_changed_declaration_reads_as_not_done(self) -> None:
        assert said_together(
            _declaration(), "declaration", "computation check", "precheck", "not done"
        )

    def test_the_period_rule_and_the_range_rule_are_said(self) -> None:
        text = _declaration()
        assert said_together(text, "`period_column`", "`period_start`", "`period_end`")
        assert said_together(text, "`min`", "`max`")

    def test_the_field_table_points_at_it(self) -> None:
        step = section(_read_skill("analysis-design"), "### Step 2: ")
        row = table_row(step, "`data_scope`")
        assert "Declaring the data scope" in row[2]

    def test_the_kinds_of_aggregation_are_named_in_the_metrics_row(self) -> None:
        step = section(_read_skill("analysis-design"), "### Step 2: ")
        row = unwrap(" ".join(table_row(step, "`metrics`")))
        for kind in Aggregation:
            assert f"`{kind.value}`" in row
        assert "free text" in row

    def test_a_free_text_aggregation_is_computed_by_the_kind_of_its_material(
        self,
    ) -> None:
        # Story 41.5: the run computes the value again whatever the design says.
        step = section(_read_skill("analysis-design"), "### Step 2: ")
        row = unwrap(" ".join(table_row(step, "`metrics`")))
        assert said_together(row, "free text", "material", "not compared")


class TestTheContractAsksForTheMaterial:
    """US-5 AC 1: a metric and a group row may hold the material of their value."""

    def _items(self) -> str:
        return section(_contract(), "## Optional metric items")

    def test_the_items_table_lists_material_with_its_shape(self) -> None:
        row = table_row(self._items(), "`material`")
        for key in ("aggregation", "numerator", "denominator", "total", "count"):
            assert key in row[1], key

    def test_the_four_kinds_and_what_each_needs_are_said(self) -> None:
        text = unwrap(self._items())
        for kind in Aggregation:
            assert f"`{kind.value}`" in text, kind
        assert said_together(text, "`ratio`", "`numerator`", "`denominator`")
        assert said_together(text, "`mean`", "`total`", "`count`")

    def test_the_instruction_is_to_write_every_key_the_kind_needs(self) -> None:
        assert said_together(
            self._items(), "write every key", "the kind needs", "cannot be computed"
        )

    def test_a_metric_and_a_group_row_may_hold_it(self) -> None:
        assert said_together(
            self._items(), "each row of its `groups`", "optional", "four"
        )

    def test_it_is_written_from_the_data_of_the_value(self) -> None:
        assert said_together(self._items(), "`material`", "same data as `value`")

    def test_a_metric_that_cannot_be_computed_again_writes_none(self) -> None:
        assert said_together(self._items(), "`material`", "coefficient", "never")

    def test_a_value_with_a_material_is_written_unrounded(self) -> None:
        # Story 41.5: layer E compares the value with the material up to float error.
        assert said_together(self._items(), "`material`", "round", "as computed")

    def test_groups_that_split_the_whole_add_up_and_overlapping_ones_write_none(
        self,
    ) -> None:
        text = self._items()
        assert said_together(text, "groups", "split", "add up")
        assert said_together(text, "overlap", "no `material`")

    def test_a_metric_measured_per_group_holds_the_whole_material_without_a_value(
        self,
    ) -> None:
        # A metric holds `value` or `groups`, never both: the whole's figures the
        # groups add up to stand in its `material`, and no value is computed again.
        text = self._items()
        assert said_together(
            text, "measured per group", "whole's `material`", "no `value`"
        )
        assert said_together(text, "whole's `material`", "not computed again")

    def test_a_group_without_material_or_size_leaves_the_sum_unchecked(self) -> None:
        text = self._items()
        assert said_together(text, "group", "no `material`", "not checked")
        assert said_together(text, "`sample_size`", "every row", "checked")

    def test_denominators_of_two_values_are_not_compared(self) -> None:
        assert said_together(
            self._items(), "denominator", "more than one value", "not compared"
        )

    def test_a_sum_names_no_denominator(self) -> None:
        assert said_together(self._items(), "`sum`", "no denominator")

    def test_the_denominator_is_the_rows_of_the_marked_step(self) -> None:
        assert said_together(self._items(), "denominator", '`"denominator"`', "rows")

    def test_an_example_of_results_holds_a_material_that_validates(self) -> None:
        materials = [
            metric["material"]
            for example in _results_examples().values()
            for metric in example["metrics"].values()
            if "material" in metric
        ]
        assert materials
        for material in materials:
            MetricMaterial.model_validate(material)


class TestTheHandoverNamesTheFourCountingKeys:
    """The scope mark leaves out a fix of a key that says how a row is counted."""

    def _procedure(self) -> str:
        return unwrap(HANDOVER.read_text(encoding="utf-8"))

    def test_a_fix_of_the_scope_keeps_the_declared_keys_it_does_not_pass(
        self,
    ) -> None:
        text = self._procedure()
        assert said_together(text, "`data_scope`", "keeps", "declared key")
        assert said_together(text, "`null`", "removes")

    def test_the_four_keys_are_named(self) -> None:
        assert said_together(
            self._procedure(),
            "any key but",
            "`grain`",
            "`denominator`",
            "`grain_keys`",
            "`denominator_count`",
            "`scope_changed`",
        )
