"""Structure tests for the review of designs reading the record of their precheck.

Epic 40, Story 40.7, US-4 AC 4 (ADR-0095 6). Test list, by the rules:
- a ``design_review`` reads the record of the precheck of each design, and checks the
  design against the values of the probe and the values before and after of its fixes;
- every name the brief reads in the record is in a record the commands wrote;
- which designs had their scope changed is read from ``tree_io handover``, never worked
  out from the fixes, and the key the brief names is in its output;
- a narrowed design that no longer answers the question of its node gets a point
  that touches ``scope``, and the example the brief shows has one;
- the review computes nothing the design answers from the record, and writes no minimum
  or maximum of a column in a point (ADR-0093);
- the driver hands the review agent the theme, so that it can run ``tree_io handover``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from insight_blueprint.models.precheck import (
    NotProbed,
    NotProbedReason,
    SourceProbe,
    precheck_json,
)
from skills._shared import design_precheck, tree_io
from skills._shared.tree_files import load_tree
from tests.skills._auto import handover_part
from tests.skills._markdown import said_together, unwrap
from tests.skills._shown import run_shown_design_commands, run_shown_design_line
from tests.skills._skill_text import references
from tests.skills.test_handover_precheck_structure import (  # noqa: F401 - a fixture
    PRECHECK,
    SHOWN_DESIGN,
    probed,
)

CHECK = "#### The check before handing over"
# The names the brief reads in the record of a precheck, as paths into it.
RECORD_NAMES = (
    "probe.sources",
    "rows",
    "columns",
    "min",
    "max",
    "not_probed",
    "reason",
    "self_check.items",
    "result",
    "note",
    "changes",
    "field",
    "before",
    "after",
)


def _brief() -> str:
    (path,) = [
        p for p in references("analysis-review") if p.name == "delegated-review.md"
    ]
    return path.read_text(encoding="utf-8")


def _design_review() -> str:
    """The part of the brief on what a ``design_review`` reads."""
    brief = _brief()
    start = brief.index("- `design_review`")
    return brief[start : brief.index("- `result_review`")]


def _paths(value: object, prefix: str = "") -> set[str]:
    """Every key of *value* by its own name and by its dotted path from the top."""
    found: set[str] = set()
    if isinstance(value, dict):
        for key, inner in value.items():
            path = f"{prefix}.{key}" if prefix else key
            found |= {key, path} | _paths(inner, path)
    elif isinstance(value, list):
        for inner in value:
            found |= _paths(inner, prefix)
    return found


@pytest.fixture
def narrowed_record(
    probed: Path,  # noqa: F811 - the fixture imported above
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> Path:
    """The record of LIB-H04 after the probe and the self-check handover.md shows."""
    part = handover_part(PRECHECK)
    assert run_shown_design_line(part, "probe", probed) == 0
    capsys.readouterr()
    run_shown_design_commands(part, probed, monkeypatch, capsys)
    return probed


class TestADesignReviewReadsTheRecordOfThePrecheck:
    """US-4 AC 4: the values of the probe and the values before and after."""

    def test_it_names_the_record_the_commands_wrote(self) -> None:
        review = unwrap(_design_review())

        assert "`.insight/designs/{design_id}_precheck.yaml`" in review
        assert said_together(
            review, "_precheck.yaml", "`design_io probe`", "`design_io self-check`"
        )

    def test_it_checks_the_design_against_the_probe_and_the_fixes(self) -> None:
        review = unwrap(_design_review())

        assert said_together(review, "check the design against", "ranges")
        assert said_together(review, "`before`", "`after`")

    def test_every_name_it_reads_is_in_the_record(self, narrowed_record: Path) -> None:
        review = _design_review()
        on_file = design_precheck.record_path(SHOWN_DESIGN, narrowed_record)
        record = precheck_json(
            design_precheck.load_precheck(SHOWN_DESIGN, narrowed_record)
        )
        assert on_file.name == f"{SHOWN_DESIGN}_precheck.yaml"
        # Every source of the synthetic theme is read: a source the probe did not
        # read is written in the same list, as the model dumps it.
        refused = SourceProbe(
            source_id="lib_branches",
            not_probed=NotProbed(reason=NotProbedReason.unreadable),
        ).model_dump(mode="json", exclude_none=True)
        named = _paths(record) | _paths(refused, "probe.sources")

        for name in RECORD_NAMES:
            assert f"`{name}`" in review, name
            assert name in named, name

    def test_a_source_not_probed_is_not_read_another_way(self) -> None:
        review = unwrap(_design_review())

        assert said_together(review, "never read a source another way", "not_probed")


class TestANarrowedDesignIsReadFromHandover:
    """The mark of a changed scope has one rule, in code (FLOW-0027)."""

    def test_the_brief_reads_scope_changed_from_handover(self) -> None:
        review = unwrap(_design_review())

        assert said_together(
            review, "`tree_io handover --theme {theme_id}`", "`scope_changed`"
        )
        assert said_together(review, "never work out", "`changes`")

    def test_the_key_it_reads_is_in_the_output(self, narrowed_record: Path) -> None:
        tree_io.render("LIB", base_dir=narrowed_record)
        output = tree_io.handover("LIB", base_dir=narrowed_record)

        assert [d["design_id"] for d in output["scope_changed"]] == [SHOWN_DESIGN]
        for name in ("before", "after"):
            assert name in _paths(output["scope_changed"])

    def test_it_says_where_the_question_of_the_node_is_read(
        self, narrowed_record: Path
    ) -> None:
        # The trial on a copy of FISCAL: the reviewer had to guess the command.
        review = unwrap(_design_review())
        tree = load_tree("LIB", base_dir=narrowed_record)
        (node,) = [n for n in tree["nodes"] if SHOWN_DESIGN in n.get("design_ids", [])]

        assert said_together(
            review, "`tree_io get --theme {theme_id}`", "`question`", "`design_ids`"
        )
        assert node["question"]

    def test_a_design_that_no_longer_answers_its_question_touches_the_scope(
        self,
    ) -> None:
        review = unwrap(_design_review())

        assert said_together(
            review, "no longer answers", "question of the node", "`scope`"
        )

    def test_the_example_shows_a_point_on_the_scope(self) -> None:
        (block, _) = re.findall(r"```json\n(.*?)```", _brief(), re.S)

        touched = {
            t for p in json.loads(block).values() for pt in p for t in pt["touches"]
        }
        assert "scope" in touched


class TestTheReviewComputesNoAnswer:
    """ADR-0093: the record is read, not used to compute what the design answers."""

    def test_it_never_computes_what_the_design_answers(self) -> None:
        review = unwrap(_design_review())

        assert said_together(review, "never compute", "record")

    def test_it_writes_no_minimum_or_maximum_in_a_point(self) -> None:
        review = unwrap(_design_review())

        # Whatever the table: whether it holds one row per group is in no output
        # of the code (the second review of Story 40.7).
        assert said_together(
            review, "write no", "`min`", "`max`", "`quartiles`", "point"
        )
        assert said_together(review, "one row per group", "values of groups")
        assert "In a table of one row per group, the `min`" not in review
        assert said_together(review, "write no", "`quartiles`", "whatever the table")
        assert said_together(review, "does not hold", "words of the design")


class TestTheDriverHandsTheReviewTheTheme:
    def test_item_1_hands_the_brief_the_theme_and_the_precheck(self) -> None:
        check = unwrap(handover_part(CHECK))
        item = check[check.index("1. Start one review agent") : check.index("2. Write")]

        assert said_together(item, "brief", "theme", "precheck")
