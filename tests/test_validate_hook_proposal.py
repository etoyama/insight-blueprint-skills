"""The hook checks the proposal of a round before it is written (#367).

A proposal broken by hand stopped the walk with words that blamed a linked
design. The hook now reads ``.insight/themes/{theme_id}_proposal.yaml`` as a
``RoundProposal``, and a proposal that does not read names its own file when
it is loaded. Synthetic data only (``tests._strength_tree``).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from ruamel.yaml import YAML

from skills._shared.tree_proposal import load_proposal, proposal_path
from tests import _strength_tree as gym
from tests.test_validate_hook import dump_yaml, hook, run_hook, write_tool


@pytest.fixture
def base(tmp_path: Path) -> Path:
    insight = tmp_path / ".insight"
    gym.build_with_proposal(insight)
    return insight


def _saved(base: Path) -> dict:
    return YAML(typ="safe").load(proposal_path(gym.THEME, base).read_text("utf-8"))


def test_the_proposal_is_a_guarded_file() -> None:
    assert hook.is_guarded_file("/p/.insight/themes/GYM_proposal.yaml")
    assert not hook.is_guarded_file("/p/.insight/designs/GYM_proposal.yaml")


def test_writing_the_proposal_as_it_reads_is_allowed(base: Path) -> None:
    result = run_hook(write_tool(proposal_path(gym.THEME, base), _saved(base)))
    assert result.returncode == 0, result.stderr


def test_a_proposal_of_the_wrong_shape_is_blocked(base: Path) -> None:
    broken = _saved(base) | {"round": "first"}

    result = run_hook(write_tool(proposal_path(gym.THEME, base), broken))

    assert result.returncode == 2
    assert "round" in result.stderr


def test_a_proposal_of_another_theme_is_blocked(base: Path) -> None:
    other = _saved(base) | {"theme_id": "LIB"}

    result = run_hook(write_tool(proposal_path(gym.THEME, base), other))

    assert result.returncode == 2
    assert "does not match the file name" in result.stderr


def test_a_proposal_that_does_not_read_names_its_file(base: Path) -> None:
    path = proposal_path(gym.THEME, base)
    path.write_text(dump_yaml(_saved(base) | {"round": "first"}), "utf-8")

    with pytest.raises(ValueError, match=r"GYM_proposal\.yaml"):
        load_proposal(gym.THEME, base)
