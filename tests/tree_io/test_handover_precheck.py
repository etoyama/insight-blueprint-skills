"""``tree_io handover`` and the page read the precheck (Epic 40, Story 40.4).

Test list, by the rules of US-3 AC 1, 4 and US-4 AC 1, 2:
- while the record of a design to hand over is missing, has no self-check or is
  stale, ``handover`` names it in ``precheck_not_done``, with what to run again;
- a design whose source could not be read is done with the reason and a
  self-check (US-3 AC 4), and ``not_probed`` gives the reason in the page's words;
- a design whose scope changed is in ``scope_changed`` with the values before and
  after, in the page's words, read from the record;
- neither names a design whose precheck is not done;
- the page and the command read the same record (the figures come from code).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from insight_blueprint.models.delegation import DelegatedGate
from insight_blueprint.models.precheck import NotProbed, SelfCheckLens
from skills._shared import catalog_io, design_io, design_precheck, tree_io
from skills._shared.precheck_words import (
    SCOPE_CHANGED_MARK,
    not_probed_text,
)
from tests._tree_page import by_id, parse, squash
from tests.tree_io._support import _add, _rendered, _run_cli

SQL = (
    "SELECT hold_id, ready_on\nFROM {source:lib_holds}\nWHERE ready_on >= '2021-04-01'"
)
SCOPE = {
    "population": "2021〜2025年度に取り置いた予約",
    "grain": "予約1件",
    "denominator": "取り置いた予約の全件",
}


def _source(insight: Path, source_id: str, file_path: str) -> None:
    catalog_io.create_source(
        id=source_id,
        name=source_id,
        type="csv",
        description="a synthetic source",
        connection={"type": "csv", "file_path": file_path},
        base_dir=insight,
    )


def _design(base: Path, question: str, source_ids: list[str]) -> str:
    return design_io.create_design(
        theme_id="LIB",
        title=question,
        analysis_intent="exploratory",
        exploration_question=question,
        exploration_background="背景",
        methodology={"method": "集計", "steps": [{"description": SQL}]},
        data_scope=SCOPE,
        source_ids=source_ids,
        base_dir=base,
    )["id"]


@pytest.fixture
def handed(tree: Path) -> tuple[Path, str, str]:
    """Two designs to hand over: the first reads lib_holds, the second lib_gone too."""
    data = tree.parent / "data"
    data.mkdir()
    (data / "lib_holds.csv").write_text(
        "hold_id,ready_on\n1,2025-04-01\n2,2025-10-01\n3,2026-03-31\n", "utf-8"
    )
    _source(tree, "lib_holds", "data/lib_holds.csv")
    _source(tree, "lib_gone", "data/lib_gone.csv")  # no such file: not read
    for question in ("予約者の待ち", "曜日ごとの通知時刻"):
        _add(tree, question=question)
    tree_io.decide(
        "LIB",
        kind="start",
        node_id="LIB-Q02",
        with_node_ids=["LIB-Q03"],
        reason="互いの結果を待たない",
        base_dir=tree,
    )
    ids = []
    for node_id, sources in (
        ("LIB-Q02", ["lib_holds"]),
        ("LIB-Q03", ["lib_holds", "lib_gone"]),
    ):
        design_id = _design(tree, f"{node_id} の問い", sources)
        tree_io.link_design("LIB", node_id, design_id, base_dir=tree)
        ids.append(design_id)
    return tree, ids[0], ids[1]


def _payload(**given: dict) -> dict:
    return {
        "items": [
            {"lens": lens.value, "result": "agrees", **given.get(lens.value, {})}
            for lens in SelfCheckLens
        ]
    }


PARTLY_READ = {
    "data_fit": {"result": "not_checkable"},
    "census_inference": {"result": "not_checkable"},
}
NARROWED = {
    "data_fit": {
        "result": "fixed",
        "note": "ready_on は 2025-04-01 からしか無い",
        "changes": {"data_scope": {**SCOPE, "population": "2025年度に取り置いた予約"}},
    }
}


def _checked(base: Path, design_id: str, **given: dict) -> None:
    design_precheck.record_probe(design_id, base)
    design_io.self_check_design(design_id, _payload(**given), base)


class TestTheDesignsWhosePrecheckIsNotDone:
    def test_a_design_without_a_record_is_named_and_needs_a_probe(self, handed) -> None:
        base, first, second = handed

        named = tree_io.handover("LIB", base_dir=base)["precheck_not_done"]

        assert named == [
            {"design_id": first, "state": "no_record", "needs_probe": True},
            {"design_id": second, "state": "no_record", "needs_probe": True},
        ]

    def test_a_probed_design_needs_its_self_check_only(self, handed) -> None:
        base, first, second = handed
        design_precheck.record_probe(first, base)
        _checked(base, second, **PARTLY_READ)

        named = tree_io.handover("LIB", base_dir=base)["precheck_not_done"]

        assert named == [
            {"design_id": first, "state": "no_self_check", "needs_probe": False}
        ]

    def test_a_design_changed_after_its_self_check_is_named_again(self, handed) -> None:
        base, first, second = handed
        _checked(base, first)
        _checked(base, second, **PARTLY_READ)
        design_io.update_design(
            first, {"data_scope": {**SCOPE, "grain": "本1冊"}}, base
        )

        named = tree_io.handover("LIB", base_dir=base)["precheck_not_done"]

        assert named == [{"design_id": first, "state": "stale", "needs_probe": False}]

    def test_a_design_whose_sources_changed_needs_a_probe_again(self, handed) -> None:
        base, first, second = handed
        _checked(base, first)
        _checked(base, second, **PARTLY_READ)
        design_io.update_design(second, {"source_ids": ["lib_holds"]}, base)

        named = tree_io.handover("LIB", base_dir=base)["precheck_not_done"]

        assert named == [{"design_id": second, "state": "stale", "needs_probe": True}]

    def test_a_source_not_read_does_not_keep_a_design_from_the_check(
        self, handed
    ) -> None:
        base, first, second = handed
        _checked(base, first)
        _checked(base, second, **PARTLY_READ)

        out = tree_io.handover("LIB", base_dir=base)

        assert out["precheck_not_done"] == []
        reason = NotProbed(reason="unreadable")
        assert out["not_probed"] == [
            {
                "design_id": second,
                "source_id": "lib_gone",
                "reason": "unreadable",
                "why": not_probed_text(reason),
            }
        ]


class TestTheDesignsWhoseScopeChanged:
    def test_the_values_before_and_after_are_read_from_the_record(self, handed) -> None:
        base, first, second = handed
        _checked(base, first, **NARROWED)
        _checked(base, second, **PARTLY_READ)

        out = tree_io.handover("LIB", base_dir=base)

        assert out["scope_changed"] == [
            {
                "design_id": first,
                "changes": [
                    {
                        "field": "data_scope.population",
                        "label": "対象",
                        "before": "2021〜2025年度に取り置いた予約",
                        "after": "2025年度に取り置いた予約",
                    }
                ],
            }
        ]

    def test_a_value_of_several_lines_stays_on_one_line(self, handed) -> None:
        # The chat says a fix as one line, label: before → after (handover.md).
        base, first, second = handed
        steps = [{"description": "期間を絞る"}, {"description": "予約を数える"}]
        _checked(
            base,
            first,
            data_fit={
                "result": "fixed",
                "note": "ready_on は 2025-04-01 からしか無い",
                "changes": {"methodology": {"method": "集計", "steps": steps}},
            },
        )
        _checked(base, second, **PARTLY_READ)

        (changed,) = tree_io.handover("LIB", base_dir=base)["scope_changed"]

        (change,) = changed["changes"]
        assert change["field"] == "methodology.steps"
        assert change["after"] == "期間を絞る／予約を数える"

    def test_a_design_not_done_is_named_only_as_not_done(self, handed) -> None:
        base, first, second = handed
        _checked(base, first, **NARROWED)
        _checked(base, second, **PARTLY_READ)
        design_io.update_design(
            first, {"data_scope": {**SCOPE, "grain": "本1冊"}}, base
        )
        design_io.update_design(
            second, {"data_scope": {**SCOPE, "grain": "本1冊"}}, base
        )

        out = tree_io.handover("LIB", base_dir=base)

        assert [d["design_id"] for d in out["precheck_not_done"]] == [first, second]
        assert out["scope_changed"] == []
        assert out["not_probed"] == []


class TestThePageReadsTheSameRecord:
    def test_the_page_shows_the_rows_reason_and_mark_of_the_record(
        self, handed
    ) -> None:
        base, first, second = handed
        _checked(base, first, **NARROWED)
        _checked(base, second, **PARTLY_READ)

        section = by_id(parse(_rendered(base)), "handover")
        text = squash(section.text())

        assert "3行" in text
        assert squash(not_probed_text(NotProbed(reason="unreadable"))) in text
        (marked,) = [
            squash(th.text())
            for th in section.walk()
            if th.tag == "th" and SCOPE_CHANGED_MARK in squash(th.text())
        ]
        assert first in marked

    def test_the_command_line_gives_the_same_keys(self, handed) -> None:
        base, _, _ = handed

        result = _run_cli(base, "handover", "--theme", "LIB")

        assert result.returncode == 0, result.stderr
        out = json.loads(result.stdout)
        assert {"precheck_not_done", "scope_changed", "not_probed"} <= set(out)


HANDOVER_MD = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "analysis-auto"
    / "references"
    / "handover.md"
)
PRECHECK_KEYS = ("precheck_not_done", "scope_changed", "not_probed", "ask_analyst")
# Named in the same sentences, but not read from the output of handover: the
# command itself, the gates of the delegation and a field of the design.
NOT_OUTPUT = {"handover", "data_scope"} | {gate.value for gate in DelegatedGate}


def _names_the_procedure_reads() -> set[str]:
    """Every key or value spelled in code in the sentences of the check that name a precheck key."""
    text = HANDOVER_MD.read_text(encoding="utf-8")
    # The step that runs handover and asks the check; the precheck section reads
    # the output of design_io probe, not of handover.
    step = re.search(
        r"^3\. \*\*check before handing over\*\*.*?(?=^4\. )", text, re.S | re.M
    )
    assert step is not None
    # Sentence by sentence: a bullet also sums up differing, which is not the precheck's.
    sentences = re.split(r"(?<=[.:])\s+(?=[A-Z])", step.group(0))
    spans = [
        span
        for sentence in sentences
        if any(f"`{key}`" in sentence for key in PRECHECK_KEYS)
        for span in re.findall(r"`([^`]+)`", sentence)
    ]
    names = {s for s in spans if re.fullmatch(r"[a-z_]+", s)}
    names |= {n for s in spans for n in re.findall(r"\{([a-z_]+)\}", s)}
    return names - NOT_OUTPUT


def _keys_and_values(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {
            found for v in value.values() for found in _keys_and_values(v)
        }
    if isinstance(value, list):
        return {found for v in value for found in _keys_and_values(v)}
    return {value} if isinstance(value, str) else set()


def test_every_key_the_procedure_names_is_in_the_output(handed) -> None:
    base, first, second = handed
    shown = _keys_and_values(tree_io.handover("LIB", base_dir=base))
    design_precheck.record_probe(first, base)
    shown |= _keys_and_values(tree_io.handover("LIB", base_dir=base))
    design_io.self_check_design(first, _payload(**NARROWED), base)
    _checked(base, second, **PARTLY_READ)
    shown |= _keys_and_values(tree_io.handover("LIB", base_dir=base))
    design_io.update_design(first, {"data_scope": {**SCOPE, "grain": "本1冊"}}, base)
    shown |= _keys_and_values(tree_io.handover("LIB", base_dir=base))

    named = _names_the_procedure_reads()

    assert {"state", "needs_probe", "label", "before", "after", "why"} <= named
    assert {"ask_analyst", "left_for_analyst"} <= named
    assert named - shown == set()


# A line of the question the chat writes, and the list of the output whose
# items it fills in: each name in braces is a key of an item of that list.
TEMPLATE_LINES = {
    "データに合わせて範囲を直した分析設計:": ("scope_changed", "changes"),
    "データを読み取れなかったデータソース:": ("not_probed", None),
}


def test_each_line_of_the_question_reads_the_keys_of_its_own_list(handed) -> None:
    base, first, second = handed
    _checked(base, first, **NARROWED)
    _checked(base, second, **PARTLY_READ)
    out = tree_io.handover("LIB", base_dir=base)
    text = HANDOVER_MD.read_text(encoding="utf-8")

    for head, (key, inner) in TEMPLATE_LINES.items():
        (line,) = [ln for ln in text.splitlines() if ln.strip().startswith(head)]
        names = set(re.findall(r"\{([a-z_]+)\}", line))
        item = out[key][0]
        keys = set(item) | (set(item[inner][0]) if inner else set())

        assert names, head
        assert names - keys == set(), head
