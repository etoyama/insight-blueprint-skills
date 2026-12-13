"""The check before handing over of Step 3H, run end to end with the precheck (ADR-0090).

Epic 40, Story 40.7. Each command and each procedure was tested on its own by
Stories 40.1-40.6; this file runs them in the order the procedure calls them on one
synthetic theme (lib-handover: LIB-H03, LIB-H04 and LIB-H05, sources as CSV files),
and checks only what can go wrong between them:
- the keys ``handover.md`` reads from ``tree_io handover`` say where the precheck of
  each design starts, and the precheck the procedure shows empties
  ``precheck_not_done``;
- the record the review brief names is the one the commands wrote, and the values
  before and after it holds are those ``tree_io handover`` and ``tree_io judge`` give;
- the designs ``ask_analyst`` names are exactly those ``tree_io judge`` refuses, so the
  procedure that reviews the others and judges them is never refused, with fixing the
  scope delegated and without it;
- what the review agent returns, in the shape the brief shows, is what
  ``tree_io judge`` takes, and a point on the scope holds the design for the analyst;
- handing over moves no record out of date, and the page lists what ``handover`` says.
Synthetic data only.
"""

from __future__ import annotations

import io
import json
import re
from pathlib import Path

import pytest

from skills._shared import design_io, design_precheck, tree_io
from skills._shared.delegated_words import NARROWED_LEAD
from skills._shared.delegation_io import delegate
from skills._shared.design_files import load_design
from skills._shared.precheck_words import (
    ASK_ANALYST_LEAD,
)
from tests.skills._auto import handover_part
from tests.skills._shown import run_shown_design_commands
from tests.skills._skill_text import references
from tests.skills.test_handover_precheck_structure import (  # noqa: F401 - a fixture
    PRECHECK,
    SHOWN_DESIGN,
    probed,
)

CHECK = "#### The check before handing over"
UNTIL = {"kind": "rounds", "rounds": 5}
AGREES = {
    "items": [
        {"lens": lens, "result": "agrees"}
        for lens in (
            "denominator",
            "grain",
            "primary_metric",
            "data_fit",
            "census_inference",
        )
    ]
}


def _brief() -> str:
    (path,) = [
        p for p in references("analysis-review") if p.name == "delegated-review.md"
    ]
    return path.read_text(encoding="utf-8")


def _cli(
    module: object,
    args: list[str],
    base: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    payload: object = None,
) -> tuple[int, dict]:
    """Run a ``*_io`` command as the procedure does; its exit code and its output."""
    stdin = "" if payload is None else json.dumps(payload, ensure_ascii=False)
    monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
    capsys.readouterr()
    code = module._main([*args, "--base-dir", str(base)])  # type: ignore[attr-defined]
    out = capsys.readouterr().out
    return code, (json.loads(out) if code == 0 and out.strip() else {})


def _check_round(
    base: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> dict:
    """``tree_io render`` and ``tree_io handover``, as item 3 of Step 3H runs both."""
    assert (
        _cli(tree_io, ["render", "--theme", "LIB"], base, monkeypatch, capsys)[0] == 0
    )
    code, output = _cli(
        tree_io, ["handover", "--theme", "LIB"], base, monkeypatch, capsys
    )
    assert code == 0
    return output


def _shown_judgment() -> dict:
    """The judgment ``delegation.md`` shows, whose reason the flow reuses."""
    shown = re.search(
        r"echo '(\{\"gate\": \"handover_check\".*?\})' \| tree_io judge",
        handover_part(CHECK),
        re.S,
    )
    assert shown
    return json.loads(shown[1])


def _returned(designs: list[str], held: str | None = None) -> dict[str, list]:
    """What a review agent returns, in the shape of the first example of the brief.

    The example's design with no point stands for every design; *held* takes only
    the example's point on the scope, so that this point alone holds it back.
    """
    (block, _) = re.findall(r"```json\n(.*?)```", _brief(), re.S)
    clean, flagged = json.loads(block).values()
    on_scope = [p for p in flagged if p["touches"] == ["scope"]]
    assert held is None or on_scope, "the example shows no point on the scope"
    return {d: (on_scope if d == held else clean) for d in designs}


def _judge(
    base: Path,
    returned: dict[str, list],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> tuple[int, dict]:
    """``tree_io judge`` with the points unchanged, as item 2 of the check says."""
    payload = _shown_judgment() | {
        "targets": list(returned),
        "checks": [
            {"kind": "design_review", "target": d, "points": points}
            for d, points in returned.items()
        ],
    }
    return _cli(
        tree_io, ["judge", "--theme", "LIB"], base, monkeypatch, capsys, payload
    )


@pytest.fixture
def prechecked(
    probed: Path,  # noqa: F811 - the fixture imported above
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> Path:
    """The theme after the precheck of item 3 of Step 3H, run as the procedure says.

    LIB-H04 takes the self-check *The precheck of a design* shows, which narrows its
    population to the data; the other designs agree on every lens.
    """
    first = _check_round(probed, monkeypatch, capsys)
    waiting = {d["design_id"]: d for d in first["precheck_not_done"]}
    assert sorted(waiting) == sorted(first["design_ids"])
    shown = handover_part(PRECHECK)
    for design_id, entry in waiting.items():
        # needs_probe says where the precheck starts; nothing was probed yet.
        assert entry["needs_probe"] is True
        args = ["probe", "--id", design_id]
        assert _cli(design_io, args, probed, monkeypatch, capsys)[0] == 0
        if design_id == SHOWN_DESIGN:
            run_shown_design_commands(shown, probed, monkeypatch, capsys)
            continue
        code, _ = _cli(
            design_io,
            ["self-check", "--id", design_id],
            probed,
            monkeypatch,
            capsys,
            AGREES,
        )
        assert code == 0
    return probed


class TestThePrecheckEmptiesWhatHandoverWaitsOn:
    def test_after_the_precheck_handover_waits_on_nothing(
        self,
        prechecked: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        output = _check_round(prechecked, monkeypatch, capsys)

        assert output["precheck_not_done"] == []
        assert [d["design_id"] for d in output["scope_changed"]] == [SHOWN_DESIGN]


class TestTheReviewReadsWhatTheCommandsWrote:
    def test_the_record_the_brief_names_holds_the_fixes_handover_gives(
        self,
        prechecked: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        named = re.search(
            r"`\.insight/(designs/\{design_id\}_precheck\.yaml)`", _brief()
        )
        assert named
        on_file = prechecked / named[1].format(design_id=SHOWN_DESIGN)
        record = design_precheck.load_precheck(SHOWN_DESIGN, prechecked)
        assert on_file == design_precheck.record_path(SHOWN_DESIGN, prechecked)
        fixes = [
            (c.field, c.before, c.after)
            for item in record.self_check.items  # type: ignore[union-attr]
            for c in item.changes
        ]

        output = _check_round(prechecked, monkeypatch, capsys)
        (changed,) = output["scope_changed"]

        assert fixes == [
            (c["field"], c["before"], c["after"]) for c in changed["changes"]
        ]


class TestWithoutFixingTheScopeDelegated:
    """US-4 AC 3: the narrowed design is the analyst's, whatever the review found."""

    @pytest.fixture
    def delegated(self, prechecked: Path) -> Path:
        delegate("LIB", gates=["handover_check"], until=UNTIL, base_dir=prechecked)
        return prechecked

    def test_judge_refuses_what_ask_analyst_names_and_takes_the_others(
        self,
        delegated: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        output = _check_round(delegated, monkeypatch, capsys)
        asked = [d["design_id"] for d in output["ask_analyst"]]
        assert output["ask_analyst"] == [
            {"design_id": SHOWN_DESIGN, "why": ["scope_changed"]}
        ]
        others = [d for d in output["design_ids"] if d not in asked]

        refused, _ = _judge(
            delegated, _returned(output["design_ids"]), monkeypatch, capsys
        )
        code, judgment = _judge(delegated, _returned(others), monkeypatch, capsys)

        assert refused != 0
        assert code == 0
        assert judgment["held_back"] == []
        assert "scope_changes" not in judgment or not judgment["scope_changes"]

    def test_handing_over_the_others_moves_no_record_out_of_date(
        self,
        delegated: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        output = _check_round(delegated, monkeypatch, capsys)
        others = [d for d in output["design_ids"] if d != SHOWN_DESIGN]
        assert _judge(delegated, _returned(others), monkeypatch, capsys)[0] == 0

        for design_id in others:
            args = ["transition", "--id", design_id, "--target", "analyzing"]
            assert _cli(design_io, args, delegated, monkeypatch, capsys)[0] == 0
        after = _check_round(delegated, monkeypatch, capsys)

        for design_id in others:
            reading = design_precheck.precheck_reading(design_id, delegated)
            assert reading.state == "done", design_id
        assert after["precheck_not_done"] == []
        assert after["ask_analyst"] == output["ask_analyst"]
        page = (delegated / "themes" / "LIB_tree.html").read_text("utf-8")
        assert ASK_ANALYST_LEAD in page
        assert load_design(SHOWN_DESIGN, delegated)["status"] == "in_review"


class TestWithFixingTheScopeDelegated:
    """US-5 AC 2 and 3: the narrowed design is reviewed and judged with the others."""

    @pytest.fixture
    def delegated(self, prechecked: Path) -> Path:
        delegate(
            "LIB",
            gates=["handover_check", "scope_fix"],
            until=UNTIL,
            base_dir=prechecked,
        )
        return prechecked

    def test_the_judgment_keeps_the_fixes_handover_showed(
        self,
        delegated: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        output = _check_round(delegated, monkeypatch, capsys)
        assert output["ask_analyst"] == []

        code, judgment = _judge(
            delegated, _returned(output["design_ids"]), monkeypatch, capsys
        )

        assert code == 0
        assert judgment["held_back"] == []
        (kept,) = judgment["scope_changes"]
        (shown,) = output["scope_changed"]
        assert kept["target"] == shown["design_id"] == SHOWN_DESIGN
        assert [(c["field"], c["before"], c["after"]) for c in kept["changes"]] == [
            (c["field"], c["before"], c["after"]) for c in shown["changes"]
        ]

    def test_the_page_on_return_lists_the_narrowed_hand_over(
        self,
        delegated: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        output = _check_round(delegated, monkeypatch, capsys)
        assert (
            _judge(delegated, _returned(output["design_ids"]), monkeypatch, capsys)[0]
            == 0
        )
        for design_id in output["design_ids"]:
            args = ["transition", "--id", design_id, "--target", "analyzing"]
            assert _cli(design_io, args, delegated, monkeypatch, capsys)[0] == 0

        after = _check_round(delegated, monkeypatch, capsys)

        assert after["precheck_not_done"] == []
        page = (delegated / "themes" / "LIB_tree.html").read_text("utf-8")
        assert NARROWED_LEAD in page

    def test_a_point_on_the_scope_holds_the_design_for_the_analyst(
        self,
        delegated: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        output = _check_round(delegated, monkeypatch, capsys)
        returned = _returned(output["design_ids"], held=SHOWN_DESIGN)

        code, judgment = _judge(delegated, returned, monkeypatch, capsys)
        after = _check_round(delegated, monkeypatch, capsys)
        again, _ = _judge(
            delegated, {SHOWN_DESIGN: returned[SHOWN_DESIGN]}, monkeypatch, capsys
        )

        assert code == 0
        assert judgment["held_back"] == [SHOWN_DESIGN]
        assert after["ask_analyst"] == [
            {"design_id": SHOWN_DESIGN, "why": ["left_for_analyst"]}
        ]
        assert again != 0
