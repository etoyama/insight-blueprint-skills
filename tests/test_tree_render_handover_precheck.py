"""The precheck on the check before a hand-over (Epic 40, Story 40.4, US-4 AC 1, 2).

Test list, by the rules:
- the section shows, design by design, the figures of the probe and the result
  of the self-check, read from the record by the code;
- a source not read shows why;
- a design whose scope changed is marked at its head and shows the values
  before and after its fixes, as the record holds them;
- a design whose precheck is not done shows that, and no figure of an older
  record (what was checked and what was not do not look alike, US-3);
- what the record holds is escaped.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from insight_blueprint.models.design import AnalysisDesign
from insight_blueprint.models.precheck import (
    DesignPrecheck,
    SelfCheckLens,
    precheck_digest,
    reading_of,
)
from skills._shared.handover import HandoverDesign
from skills._shared.precheck_words import (
    LENS_WORDS,
    PRECHECK_STATE_WORDS,
    PROBE_ROW,
    RESULT_WORDS,
    SCOPE_CHANGED_MARK,
    SELF_CHECK_ROW,
    not_probed_text,
)
from tests._handover import confirmation, exploration, handed_tree
from tests._tree_page import Element, by_id, page, parse, render, squash
from tests.test_tree_render_handover import _summaries

PROBED_AT = datetime.fromisoformat("2026-12-13T09:10:00+09:00")


def _probe(*sources: dict) -> dict:
    return {
        "source_ids": [s["source_id"] for s in sources],
        "probed_at": PROBED_AT.isoformat(),
        "sources": list(sources),
    }


HOLDS = {
    "source_id": "lib_holds",
    "rows": 48210,
    "columns": [
        {
            "name": "ready_on",
            "min": "2025-04-01",
            "max": "2026-03-31",
            "nulls": 0,
            "distinct": 365,
        },
        {
            "name": "status",
            "min": "cancelled",
            "max": "picked_up",
            "nulls": 5312,
            "distinct": 3,
            "values": ["cancelled", "expired", "picked_up"],
        },
        {
            "name": "hold_id",
            "min": 1,
            "max": 48210,
            "nulls": 0,
            "distinct": 48210,
            "quartiles": [12053.0, 24105.0, 36158.0],
        },
    ],
}
BRANCHES = {
    "source_id": "lib_branches_bq",
    "not_probed": {
        "reason": "over_limit",
        "estimate": 3_435_973_836,
        "limit": 1_000_000_000,
    },
}


def _items(**over: dict) -> list[dict]:
    return [
        {"lens": lens.value, "result": "agrees", **over.get(lens.value, {})}
        for lens in SelfCheckLens
    ]


def _done(design: AnalysisDesign, *sources: dict, **over: dict) -> HandoverDesign:
    """*design* with a record whose self-check is done for it as it is."""
    dumped = design.model_dump(mode="json")
    record = DesignPrecheck.model_validate(
        {
            "design_id": design.id,
            "probe": _probe(*sources),
            "self_check": {
                "design_digest": precheck_digest(dumped),
                "checked_at": (PROBED_AT + timedelta(minutes=2)).isoformat(),
                "items": _items(**over),
            },
        }
    )
    reading = reading_of(design.id, dumped, record)
    assert reading.state == "done"
    return HandoverDesign.of(design, reading)


def _stale(design: AnalysisDesign) -> HandoverDesign:
    """A record done for another digest: the design changed after its self-check."""
    record = DesignPrecheck.model_validate(
        {
            "design_id": design.id,
            "probe": _probe(HOLDS),
            "self_check": {
                "design_digest": "sha256:another",
                "checked_at": (PROBED_AT + timedelta(minutes=2)).isoformat(),
                "items": _items(),
            },
        }
    )
    reading = reading_of(design.id, design.model_dump(mode="json"), record)
    assert reading.state == "stale"
    return HandoverDesign.of(design, reading)


def _root(*designs: HandoverDesign) -> Element:
    return page(tree=handed_tree(), designs=_summaries(), handover=list(designs))


def _row(root: Element, name: str) -> Element:
    (found,) = [
        e for e in by_id(root, "handover").walk() if e.attrs.get("data-row") == name
    ]
    return found


def _cells(root: Element, name: str) -> list[Element]:
    return [c for c in _row(root, name).children if c.tag == "td"]


def _heads(root: Element) -> list[str]:
    # The first head is the table's; the tables inside a cell have their own.
    head = next(e for e in by_id(root, "handover").walk() if e.tag == "thead")
    return [squash(c.text()) for c in head.walk() if c.tag == "th"]


SCOPE_FIX = {
    "data_fit": {
        "result": "fixed",
        "note": "ready_on は 2025-04-01 からしか無い",
        "changes": [
            {
                "field": "data_scope.population",
                "before": "2021〜2025年度に取り置いた予約",
                "after": "2025年度に取り置いた予約",
            }
        ],
    }
}


class TestTheFiguresOfTheProbe:
    def test_the_rows_of_each_source_are_read_from_the_record(self) -> None:
        root = _root(
            _done(exploration("LIB-H05"), HOLDS), _done(confirmation("LIB-H06"), HOLDS)
        )

        cell = squash(_cells(root, "probe")[0].text())

        assert "lib_holds" in cell
        assert "48,210行" in cell

    def test_each_column_shows_its_range_empties_and_kinds(self) -> None:
        root = _root(
            _done(exploration("LIB-H05"), HOLDS), _done(confirmation("LIB-H06"), HOLDS)
        )

        (table,) = [e for e in _cells(root, "probe")[0].walk() if e.tag == "table"]
        rows = [
            [squash(c.text()) for c in tr.children if c.tag == "td"]
            for tr in table.walk()
            if tr.tag == "tr"
        ][1:]

        assert rows == [
            ["ready_on", "2025-04-01", "2026-03-31", "0", "365"],
            [
                "status",
                "cancelled",
                "picked_up",
                "5,312",
                "3（cancelled、expired、picked_up）",
            ],
            ["hold_id", "1", "48210", "0", "48,210"],
        ]

    def test_a_source_not_read_says_why(self) -> None:
        root = _root(
            _done(exploration("LIB-H05"), HOLDS),
            _done(
                confirmation("LIB-H06", source_ids=["lib_holds", "lib_branches_bq"]),
                HOLDS,
                BRANCHES,
                data_fit={"result": "not_checkable"},
            ),
        )

        cell = squash(_cells(root, "probe")[1].text())

        assert "lib_branches_bq" in cell
        assert squash(not_probed_text(BRANCHES_NOT_PROBED)) in cell


BRANCHES_NOT_PROBED = (
    DesignPrecheck.model_validate({"design_id": "x", "probe": _probe(BRANCHES)})
    .probe.sources[0]
    .not_probed
)


class TestTheSelfCheck:
    def test_every_lens_shows_its_result(self) -> None:
        root = _root(
            _done(exploration("LIB-H05"), HOLDS), _done(confirmation("LIB-H06"), HOLDS)
        )

        cell = squash(_cells(root, "self_check")[0].text())

        for lens in SelfCheckLens:
            assert f"{LENS_WORDS[lens]} {RESULT_WORDS['agrees']}" in cell

    def test_a_fix_shows_what_was_wrong_and_its_values_before_and_after(self) -> None:
        root = _root(
            _done(exploration("LIB-H05"), HOLDS),
            _done(confirmation("LIB-H06"), HOLDS, **SCOPE_FIX),
        )

        cell = squash(_cells(root, "self_check")[1].text())

        assert f"{LENS_WORDS[SelfCheckLens.data_fit]} {RESULT_WORDS['fixed']}" in cell
        assert "ready_on は 2025-04-01 からしか無い" in cell
        (changes,) = [
            e
            for e in _cells(root, "self_check")[1].walk()
            if e.tag == "table" and "changes" in e.attrs.get("class", "")
        ]
        rows = [
            [squash(c.text()) for c in tr.children if c.tag == "td"]
            for tr in changes.walk()
            if tr.tag == "tr"
        ][1:]
        assert rows == [
            ["対象", "2021〜2025年度に取り置いた予約", "2025年度に取り置いた予約"]
        ]

    def test_the_row_names_are_the_analysts_words(self) -> None:
        root = _root(
            _done(exploration("LIB-H05"), HOLDS), _done(confirmation("LIB-H06"), HOLDS)
        )

        assert squash(_row(root, "probe").children[0].text()) == PROBE_ROW
        assert squash(_row(root, "self_check").children[0].text()) == SELF_CHECK_ROW


class TestTheMarkOfAChangedScope:
    def test_a_design_whose_scope_changed_is_marked_at_its_head(self) -> None:
        root = _root(
            _done(exploration("LIB-H05"), HOLDS),
            _done(confirmation("LIB-H06"), HOLDS, **SCOPE_FIX),
        )

        heads = _heads(root)

        assert SCOPE_CHANGED_MARK not in heads[0]
        assert SCOPE_CHANGED_MARK in heads[1]

    def test_a_fix_that_does_not_move_the_scope_is_not_marked(self) -> None:
        fix = {
            "denominator": {
                "result": "fixed",
                "note": "分母を揃えた",
                "changes": [
                    {"field": "metrics", "before": [], "after": [{"target": "x"}]}
                ],
            }
        }
        root = _root(
            _done(exploration("LIB-H05"), HOLDS, **fix),
            _done(confirmation("LIB-H06"), HOLDS),
        )

        assert all(SCOPE_CHANGED_MARK not in head for head in _heads(root))


class TestAPrecheckNotDone:
    def test_a_design_without_a_record_says_so_in_both_rows(self) -> None:
        root = _root(
            HandoverDesign.of(exploration("LIB-H05")),
            _done(confirmation("LIB-H06"), HOLDS),
        )

        for name in ("probe", "self_check"):
            assert (
                squash(_cells(root, name)[0].text())
                == PRECHECK_STATE_WORDS["no_record"]
            )

    def test_a_stale_record_shows_no_figure_and_no_mark(self) -> None:
        root = _root(
            _stale(exploration("LIB-H05")), _done(confirmation("LIB-H06"), HOLDS)
        )

        cell = squash(_cells(root, "probe")[0].text())

        assert cell == PRECHECK_STATE_WORDS["stale"]
        assert "48,210" not in cell
        assert all(SCOPE_CHANGED_MARK not in head for head in _heads(root))

    def test_every_state_not_done_has_its_own_words(self) -> None:
        assert set(PRECHECK_STATE_WORDS) == {"no_record", "no_self_check", "stale"}
        assert len(set(PRECHECK_STATE_WORDS.values())) == 3


class TestWhatTheRecordHoldsIsEscaped:
    def test_a_note_and_a_value_do_not_become_markup(self) -> None:
        fix = {
            "data_fit": {
                "result": "fixed",
                "note": "</p><script>a()</script>",
                "changes": [
                    {
                        "field": "data_scope.population",
                        "before": "<b>x</b>",
                        "after": "<img src=x onerror=b()>",
                    }
                ],
            }
        }
        holds = {
            **HOLDS,
            "columns": [
                {
                    "name": "<i>c</i>",
                    "min": "<s>",
                    "max": "z",
                    "nulls": 0,
                    "distinct": 1,
                }
            ],
        }
        html = render(
            tree=handed_tree(),
            designs=_summaries(),
            handover=[
                _done(exploration("LIB-H05"), holds, **fix),
                _done(confirmation("LIB-H06"), HOLDS),
            ],
        )

        for raw in ("<script>a()", "<b>x</b>", "<img src=x", "<i>c</i>", "<s>"):
            assert raw not in html
        assert "&lt;script&gt;a()" in html


class TestTheLegend:
    def test_the_legend_says_where_the_figures_come_from_and_when_none_are_shown(
        self,
    ) -> None:
        root = _root(
            _done(exploration("LIB-H05"), HOLDS), _done(confirmation("LIB-H06"), HOLDS)
        )

        legend = squash(by_id(root, "legend").text())

        assert f"「{PROBE_ROW}」と「{SELF_CHECK_ROW}」は" in legend
        assert "記録の数を出さない" in legend


class TestThePageToUpload:
    """The page /tree-upload sends shows no value of a column (review of Story 40.4, M1)."""

    def test_it_keeps_the_rows_and_drops_the_figures_of_each_column(self) -> None:
        from skills._shared.precheck_words import (
            UPLOAD_PROBE_NOTE,
        )

        root = parse(
            render(
                tree=handed_tree(),
                designs=_summaries(),
                handover=[
                    _done(exploration("LIB-H05"), HOLDS),
                    _done(confirmation("LIB-H06"), HOLDS),
                ],
                upload=True,
            )
        )

        cell = _cells(root, "probe")[0]
        assert "48,210行" in squash(cell.text())
        assert UPLOAD_PROBE_NOTE in squash(cell.text())
        assert not [e for e in cell.walk() if e.tag == "table"]
        assert "picked_up" not in squash(cell.text())

    def test_it_says_nothing_to_wait_for_and_asks_nothing(self) -> None:
        # The page goes to a client, who answers nothing (ADR-0081 7).
        from skills._shared.precheck_words import ASK_ANALYST_LEAD, PRECHECK_WAITING

        designs = [
            HandoverDesign.of(exploration("LIB-H05")),
            _done(confirmation("LIB-H06"), HOLDS).asked({"LIB-H06"}, False),
        ]
        local = parse(
            render(tree=handed_tree(), designs=_summaries(), handover=designs)
        )
        uploaded = parse(
            render(
                tree=handed_tree(), designs=_summaries(), handover=designs, upload=True
            )
        )

        for notice in (PRECHECK_WAITING, ASK_ANALYST_LEAD):
            assert notice in squash(by_id(local, "handover").text())
            assert notice not in squash(by_id(uploaded, "handover").text())


class TestTheLeadWhileOneIsNotDone:
    def test_it_says_the_check_waits_while_a_design_is_not_done(self) -> None:
        from skills._shared.precheck_words import (
            PRECHECK_WAITING,
        )

        waiting = _root(
            HandoverDesign.of(exploration("LIB-H05")),
            _done(confirmation("LIB-H06"), HOLDS),
        )
        ready = _root(
            _done(exploration("LIB-H05"), HOLDS), _done(confirmation("LIB-H06"), HOLDS)
        )

        assert PRECHECK_WAITING in squash(by_id(waiting, "handover").text())
        assert PRECHECK_WAITING not in squash(by_id(ready, "handover").text())


def test_the_lead_names_the_conditions_of_the_mark() -> None:
    from skills._shared.precheck_words import (
        PRECHECK_LEAD,
    )

    assert LENS_WORDS[SelfCheckLens.data_fit] in PRECHECK_LEAD
    # A period is a key of the scope too: the mark is not only of the population.
    assert "データソースか、対象・期間などの読む範囲" in PRECHECK_LEAD
