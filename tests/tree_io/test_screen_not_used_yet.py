"""A later round's screen shows an analysis not used yet with its reason (Epic 38 US-3 AC 4).

The analyst set the result of GYM-H02 aside before this proposal cites it
again. The page and the chat say so on that analysis's results, with the
reason as written, read through the same ``StageReading`` the tree card and
the note read (ADR-0080 8). Synthetic data only (``tests._strength_tree``).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import design_io, design_journal, proposal_io
from tests import _strength_tree as gym
from tests._tree_page import Element

_REASON = "声をかけた店は2店だけで、<b>店長</b>の違いと分けられない"
_LINE = (
    "分析 GYM-H02 の結果は、前に「まだ使わない」を選んでいます。"
    f"この結果のどこが気になるか: {_REASON}"
)


def _set_aside_then_propose(base: Path, *reasons: str) -> None:
    gym.build(base)
    for reason in reasons:
        design_journal.not_used_yet("GYM-H02", reason, base_dir=base)
    assert proposal_io.propose(gym.THEME, base_dir=base, **gym.proposal())["written"]


@pytest.fixture
def base(tmp_path: Path) -> Path:
    insight = tmp_path / ".insight"
    _set_aside_then_propose(insight, _REASON)
    return insight


def _analysis(section: Element, design_id: str) -> Element:
    return next(e for e in section.walk() if e.attrs.get("data-analysis") == design_id)


class TestTheScreenSaysTheResultIsNotUsedYet:
    def test_the_page_says_it_with_the_reason_on_the_results_of_that_analysis(
        self, base: Path
    ) -> None:
        assert _LINE in _analysis(gym.section(base), "GYM-H02").text()

    def test_the_chat_says_the_same_line(self, base: Path) -> None:
        assert _LINE in gym.chat(base)["text"].splitlines()

    def test_the_reason_is_escaped_on_the_page(self, base: Path) -> None:
        assert "&lt;b&gt;店長&lt;/b&gt;" in gym.page(base)
        assert "<b>店長</b>" not in gym.page(base)

    def test_an_analysis_awaiting_its_reflection_gets_no_such_line(
        self, base: Path
    ) -> None:
        section = gym.section(base)
        assert "前に「まだ使わない」" not in _analysis(section, "GYM-H01").text()
        assert gym.screen(base).sentences[0].analyses[0].not_used_reason is None

    def test_it_is_not_offered_to_be_set_aside_again_on_the_screen(
        self, base: Path
    ) -> None:
        shown = gym.screen(base).sentences[1].analyses[0]
        assert shown.design_id == "GYM-H02"
        assert shown.set_aside_at is None
        assert "data-set-aside" not in {
            k for e in _analysis(gym.section(base), "GYM-H02").walk() for k in e.attrs
        }

    def test_set_aside_again_the_later_reason_is_shown(self, tmp_path: Path) -> None:
        base = tmp_path / ".insight"
        _set_aside_then_propose(base, "前の理由", _REASON)

        text = _analysis(gym.section(base), "GYM-H02").text()

        assert _LINE in text
        assert "前の理由" not in text


class TestAResultSetAsideWhenDelegatedSaysSo:
    """Epic 39 US-3 AC 2: the line holds the mark, so it does not read as the analyst's."""

    @pytest.fixture
    def delegated(self, tmp_path: Path) -> Path:
        from skills._shared import tree_io
        from skills._shared.delegation_io import delegate, judge
        from tests.tree_io._support import ALL_GATES
        from tests.tree_io.test_confirm_delegated import REASON

        insight = tmp_path / ".insight"
        gym.build(insight)
        tree_io.decide(
            gym.THEME,
            kind="start",
            node_id="GYM-Q02",
            reason="最初に",
            base_dir=insight,
        )
        delegate(
            gym.THEME,
            gates=ALL_GATES,
            until={"kind": "rounds", "rounds": 5},
            base_dir=insight,
        )
        judged = judge(
            gym.THEME,
            gate="endings",
            targets=["GYM-H02"],
            reason=REASON,
            base_dir=insight,
        )
        design_io.not_used_yet(
            "GYM-H02", _REASON, base_dir=insight, delegated=judged["id"]
        )
        assert proposal_io.propose(gym.THEME, base_dir=insight, **gym.proposal())[
            "written"
        ]
        return insight

    def test_the_page_says_the_line_with_the_mark(self, delegated: Path) -> None:
        assert (
            f"{_LINE}（任されて決めた）"
            in _analysis(gym.section(delegated), "GYM-H02").text()
        )

    def test_the_chat_says_the_same_line(self, delegated: Path) -> None:
        assert f"{_LINE}（任されて決めた）" in gym.chat(delegated)["text"].splitlines()
