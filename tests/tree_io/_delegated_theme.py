"""A theme whose records hold every mark of a delegated judgment, and its twin without.

Built through the commands only (``tree_io``, ``design_journal``, ``proposal_io``),
so the records are what a delegated walk writes. The twin is decided by the
analyst at the same gates, so a reader can be compared on the two.
Synthetic data (``tests._strength_tree``).
"""

from __future__ import annotations

from pathlib import Path

from skills._shared import design_io, design_journal, proposal_io, tree_io
from skills._shared.delegation_io import delegate
from tests import _strength_tree as gym
from tests._runs import ran
from tests.tree_io._support import ALL_GATES, _judged

CHOICES = {"1": "suggested", "2": "stated", "3": "undetermined"}
REASON = {
    "problem": "各文をどこまで言うか決める",
    "options": ["言い切る", "示唆にとどめる"],
    "deciding_criterion": "記録が支える範囲で言う",
}

CONCLUSION = "入会から間もない月の退会が多い"
NOT_USED = "声をかけた店が少ない"
NEXT_REASON = "休会の制度を見る"


def judged(base: Path, gate: str, target: str) -> str:
    """The id of a judgment of GYM on *target*, written with ``REASON``."""
    return _judged(base, gate, [target], theme=gym.THEME, reason=REASON)


def judged_strength(base: Path, round_: int = 2) -> str:
    """The id of a judgment of how far the sentences of *round_* are said."""
    return judged(base, "strength", str(round_))


def marks(base: Path) -> dict[str, str | None]:
    """The mark each statement of the current answer to the subject holds, by its text."""
    answer = tree_io.load_tree_model(gym.THEME, base).root().current_answer()
    assert answer is not None
    return {s.text: s.delegated for s in answer.statements}


# The scope the tests of the confirmation delegate under, unless one ends sooner.
FIVE_ROUNDS = {"kind": "rounds", "rounds": 5}


def proposed_with(tmp_path: Path, until: dict) -> Path:
    """GYM after round 1, the strength delegated until *until*, and round 2 proposed."""
    base = tmp_path / ".insight"
    gym.build(base)
    tree_io.decide(
        gym.THEME, kind="start", node_id="GYM-Q02", reason="最初に", base_dir=base
    )
    delegate(
        gym.THEME,
        gates=["strength", "next_question"],
        until=until,
        base_dir=base,
    )
    written = proposal_io.propose(gym.THEME, base_dir=base, **gym.proposal())
    assert written["written"], written
    return base


def build(base: Path, *, delegated: bool) -> Path:
    """GYM after round 2, one conclusion, one result not used yet and one decision.

    GYM-H01 is concluded and explored; the first sentence of the subject and
    the last decision cite its conclusion.

    With *delegated*, each of the four was decided when delegated, in this
    order: the conclusion of GYM-H01 (``GYM-J01``), GYM-H02 not used yet
    (``GYM-J02``), the strength (``GYM-J03``) and the next question (``GYM-J04``).
    """
    gym.build(base)
    tree_io.decide(
        gym.THEME, kind="start", node_id="GYM-Q02", reason="最初に", base_dir=base
    )
    if delegated:
        delegate(
            gym.THEME,
            gates=ALL_GATES,
            until={"kind": "rounds", "rounds": 5},
            base_dir=base,
        )

    def mark(gate: str, target: str) -> dict[str, str]:
        return {"delegated": judged(base, gate, target)} if delegated else {}

    if delegated:
        # It ran through design_io run and broke nothing (ADR-0100).
        ran(base, ["GYM-H01"])
        concluded = design_io.conclude_delegated(
            "GYM-H01", CONCLUSION, base_dir=base, **mark("endings", "GYM-H01")
        )
    else:
        concluded = design_journal.append_journal_event(
            "GYM-H01", {"type": "conclude", "content": CONCLUSION}, base
        )
    design_io.not_used_yet("GYM-H02", NOT_USED, base, **mark("endings", "GYM-H02"))
    proposal = gym.proposal()
    # The first sentence rests on the conclusion too, so its evidence quotes it.
    for variant in proposal["sentences"][0]["variants"]:
        variant["statements"][0]["cites"].append(concluded["id"])
    assert proposal_io.propose(gym.THEME, base_dir=base, **proposal)["written"]
    proposal_io.confirm(
        gym.THEME, round=2, choices=CHOICES, base_dir=base, **mark("strength", "2")
    )
    design_io.transition_status("GYM-H01", "explored", base)
    tree_io.decide(
        gym.THEME,
        kind="return",
        node_id="GYM-Q05",
        reason=NEXT_REASON,
        # The decision rests on the conclusion, so a reader quotes that event.
        cites=[concluded["id"]],
        base_dir=base,
        **mark("next_question", "GYM-Q05"),
    )
    return base
