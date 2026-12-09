"""Tests of the page that is uploaded (Epic 38 US-8 AC 4, ADR-0081 7).

``tree_io render --upload`` writes the page ``/tree-upload`` sends, apart from
the page on this machine. It holds nothing said to the customer and nothing
the customer may ask: no spoken line, no expected question, no warning that
names one, and nothing of what cannot be said yet. Code makes it, so no
step has to remember to take them out.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from skills._shared import proposal_io, tree_io
from skills._shared.strength_words import (
    CONFIRMED_HEAD,
    JOINED_HEAD,
    NOT_YET_HEAD,
    QUESTIONS_HEAD,
    SPOKEN_ANSWER_HEAD,
    SPOKEN_HEAD,
)
from tests import _strength_tree as gym
from tests.tree_io._support import _run_cli

CHOICES = {"1": "suggested", "2": "stated", "3": "undetermined"}
JOINED = "退会を減らす施策を先に試すかは、まだ決めきれません。"


@pytest.fixture
def proposed(tmp_path: Path) -> Path:
    base = tmp_path / ".insight"
    gym.build_with_proposal(base)
    return base


def _upload(base: Path) -> str:
    written = tree_io.render(gym.THEME, upload=True, base_dir=base)
    return Path(written["path"]).read_text("utf-8")


def _said(proposal: dict) -> list[str]:
    """Every line of the proposal that is said to the customer or asked by them."""
    return [
        *(v["spoken"] for s in proposal["sentences"] for v in s["variants"]),
        *proposal["spoken_kept"].values(),
        *(q["question"] for q in proposal["expected_questions"]),
        *(a for q in proposal["expected_questions"] for a in q["answers"].values()),
        *(item["text"] for item in proposal["not_yet"]),
    ]


class TestThePageToUploadIsAnotherFile:
    def test_it_is_written_beside_the_page_of_this_machine(
        self, proposed: Path
    ) -> None:
        here = Path(tree_io.render(gym.THEME, base_dir=proposed)["path"])
        sent = Path(tree_io.render(gym.THEME, upload=True, base_dir=proposed)["path"])

        assert sent != here
        assert sent.parent == here.parent
        assert sent.name == f"{gym.THEME}_tree_upload.html"
        assert SPOKEN_HEAD in here.read_text("utf-8")

    def test_the_command_writes_it_with_upload(self, proposed: Path) -> None:
        done = _run_cli(proposed, "render", "--theme", gym.THEME, "--upload")

        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout)["path"].endswith("_tree_upload.html")

    def test_upload_goes_with_the_page_of_a_theme_only(self, proposed: Path) -> None:
        done = _run_cli(proposed, "render", "--design", "GYM-H01", "--upload")

        assert done.returncode == 1
        assert "--upload" in done.stderr


class TestItHoldsNothingSaidToTheCustomer:
    def test_no_spoken_line_question_or_item_not_said_yet(self, proposed: Path) -> None:
        page = _upload(proposed)

        for line in _said(gym.proposal()):
            assert line not in page
        # As a heading of its own: the lead of the screen still says what a choice sets.
        for heading in (SPOKEN_HEAD, SPOKEN_ANSWER_HEAD, QUESTIONS_HEAD, NOT_YET_HEAD):
            assert f">{heading}<" not in page

    def test_no_warning_and_no_proposal_from_the_records(self, proposed: Path) -> None:
        page = _upload(proposed)

        assert "抵触する可能性" not in page
        assert "エージェントの案" not in page

    def test_the_choices_of_the_screen_stay(self, proposed: Path) -> None:
        page = _upload(proposed)

        assert 'id="strength"' in page
        assert 'data-choice="stated"' in page

    def test_nothing_kept_once_the_round_is_confirmed_is_in_it(
        self, proposed: Path
    ) -> None:
        proposal_io.confirm(gym.THEME, round=2, choices=CHOICES, base_dir=proposed)
        proposal_io.join(gym.THEME, text=JOINED, base_dir=proposed)

        page = _upload(proposed)

        assert CONFIRMED_HEAD not in page
        assert JOINED_HEAD not in page
        assert JOINED not in page
        for line in _said(gym.proposal()):
            assert line not in page
