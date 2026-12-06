"""Where the screen offers to set a result aside, as a value of its own (#364).

An analysis is set aside once, where it comes first: under the sentence of that
number, or among the answers below no sentence comes from. The second place is
a value of its own, not a number no sentence has. Synthetic data only
(``tests._strength_tree``).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared.strength_screen import BELOW_ONLY
from tests import _strength_tree as gym


@pytest.fixture
def base(tmp_path: Path) -> Path:
    insight = tmp_path / ".insight"
    gym.build_with_proposal(insight)
    return insight


def test_an_analysis_set_aside_below_only_is_placed_there(base: Path) -> None:
    screen = gym.screen(base)

    places = {
        a.design_id: a.set_aside_at for b in screen.below_only for a in b.set_aside
    }

    assert places == {"GYM-H04": BELOW_ONLY}


def test_an_analysis_a_sentence_cites_is_set_aside_at_that_sentence(
    base: Path,
) -> None:
    first = gym.screen(base).sentences[0]

    assert {a.design_id: a.set_aside_at for a in first.analyses} == {"GYM-H01": 1}


def test_the_screen_is_the_same_however_often_it_is_built(base: Path) -> None:
    assert gym.screen(base) == gym.screen(base)
