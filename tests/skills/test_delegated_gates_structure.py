"""Structure tests: inside the delegated scope the walk does not wait for the analyst.

Epic 39 US-2 AC 1-3 (ADR-0085 4-6). At a gate ``delegation.gates`` holds, the
dialogue agent writes the judgment and its reason with ``tree_io judge`` and passes
the id to the command that writes the answer; a refused judgment is asked. A judgment
that is never delegated stops the walk, and only the analysis it concerns waits.
The commands each part shows are run against a synthetic theme, and the rules are
read by their key words in one sentence, not by their wording (#331).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from insight_blueprint.models.delegation import DelegatedGate
from insight_blueprint.validate import validate_delegation_write
from skills._shared import (
    design_io,
    design_journal,
    proposal_io,
    strength_read,
    tree_io,
)
from skills._shared.delegation_io import delegate
from tests import _strength_tree as gym
from tests._runs import ran
from tests.skills._auto import (
    auto_gates,
    gate_row,
    handover_item,
    handover_part,
    round_item,
)
from tests.skills._markdown import said_together, table_rows, unwrap
from tests.skills._shown import (
    run_shown_commands,
    run_shown_design_commands,
    run_shown_design_line,
)
from tests.skills._skill_text import references
from tests.tree_io._support import (
    AIM,
    ALL_GATES,
    ROOT_QUESTION,
    _add,
    _design,
    _stamped,
)

ANSWERING = "### Answering a delegated gate"
ENDINGS = "#### How an analysis ends"
STRENGTH = "#### How far the answer to the subject is said"
NEXT = "#### The next node"
GATES = "#### The delegated gates"
NEVER = "### Judgments never delegated"

# The rows of the gate policy whose judgment no scope delegates (ADR-0085 5).
NEVER_DELEGATED_ROWS = [
    "premortem",
    "notebook",
    "catalog-register",
    "tree-upload",
    "confirmation after handing over",
    "theme reflection",
]


def _reflection(name: str) -> str:
    (path,) = [p for p in references("analysis-reflection") if p.name == name]
    return path.read_text(encoding="utf-8")


def _marked(markdown: str) -> str:
    """The shown lines of *markdown* that write a mark: the examples of a delegated answer."""
    return "\n".join(line for line in markdown.splitlines() if '"delegated"' in line)


def _first_cells(markdown: str) -> list[str]:
    return [row[0].strip("`") for row in table_rows(markdown)[2:]]


@pytest.fixture
def awaiting(tmp_path: Path) -> Path:
    """LIB-H01 on LIB-Q02 and LIB-H02 on LIB-Q03, every gate delegated, both awaiting their reflection."""
    base = tmp_path / ".insight"
    tree_io.create_tree(theme_id="LIB", question=ROOT_QUESTION, aim=AIM, base_dir=base)
    for node_id in ("LIB-Q02", "LIB-Q03"):
        _add(base, question=f"{node_id} の問い")
        design_id = _design(base)
        tree_io.link_design("LIB", node_id, design_id, base_dir=base)
        design_journal.write_journal(
            design_id,
            {
                "events": [
                    {
                        "id": f"{design_id}-E01",
                        "type": "observe",
                        "content": "期限切れの割合が下がった",
                    }
                ]
            },
            base_dir=base,
        )
        design_io.transition_status(design_id, "analyzing", base)
        _stamped(base, [design_id])
        # It ran through design_io run and broke nothing (ADR-0100).
        ran(base, [design_id])
    tree_io.decide(
        "LIB", kind="start", node_id="LIB-Q02", reason="最初に", base_dir=base
    )
    delegate(
        "LIB", gates=ALL_GATES, until={"kind": "rounds", "rounds": 5}, base_dir=base
    )
    return base


@pytest.fixture
def proposed(tmp_path: Path) -> Path:
    """GYM after round 1, strength and next node delegated, round 2 proposed."""
    base = tmp_path / ".insight"
    gym.build(base)
    tree_io.decide(
        gym.THEME, kind="start", node_id="GYM-Q02", reason="最初に", base_dir=base
    )
    delegate(
        gym.THEME,
        gates=["strength", "next_question"],
        until={"kind": "rounds", "rounds": 5},
        base_dir=base,
    )
    assert proposal_io.propose(gym.THEME, base_dir=base, **gym.proposal())["written"]
    return base


class TestADelegatedGateIsAnsweredWithoutWaiting:
    """AC 1."""

    def test_every_gate_that_can_be_delegated_has_its_row(self) -> None:
        assert _first_cells(handover_part(GATES)) == [
            gate.value for gate in DelegatedGate
        ]

    def test_the_reading_of_an_active_scope_says_to_answer(self) -> None:
        rows = {
            row[0].strip("`"): row
            for row in table_rows(handover_part("### Reading what is delegated"))
        }

        assert said_together(rows["active"][2], "answer", "Answering a delegated gate")

    def test_a_delegated_gate_is_never_asked_and_the_walk_goes_on(self) -> None:
        answering = handover_part(ANSWERING)

        assert said_together(answering, "never ask the analyst", "delegated gate")
        assert said_together(answering, "walk goes on")

    def test_the_judgment_is_written_first_and_its_id_is_the_mark(self) -> None:
        answering = handover_part(ANSWERING)

        assert said_together(answering, "`tree_io judge`", "first")
        assert said_together(answering, "`id`", "`delegated`")

    def test_a_refused_judgment_is_asked_as_if_nothing_were_delegated(self) -> None:
        answering = handover_part(ANSWERING)

        assert said_together(answering, "exit code 1", "ask the analyst")

    def test_an_answer_refused_after_its_judgment_is_asked(self) -> None:
        """The scope may end between ``judge`` and the command that writes the mark."""
        answering = handover_part(ANSWERING)

        assert said_together(
            answering, "command of the answer", "exits 1", "ask the analyst"
        )
        assert said_together(
            answering, "command of the answer", "exits 3", "ask the analyst"
        )

    def test_a_reason_that_breaks_the_check_is_said_again_never_stripped(self) -> None:
        answering = handover_part(ANSWERING)

        assert said_together(answering, "exit code 3", "`violations`")
        assert said_together(answering, "never drop", "`cites`")

    def test_the_endings_shown_are_written_with_their_marks(
        self,
        awaiting: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        ending = handover_part(ENDINGS)

        assert run_shown_commands(ending, awaiting, monkeypatch) == ["judge", "judge"]
        # One line each: a payload of a design_io line never runs over a tree_io line.
        design_lines = "\n".join(
            line for line in ending.splitlines() if "| design_io" in line
        )
        written = run_shown_design_commands(design_lines, awaiting, monkeypatch, capsys)
        assert [e["metadata"]["delegated"] for e in written] == ["LIB-J01", "LIB-J02"]
        assert run_shown_design_line(ending, "transition", awaiting) == 0
        assert design_io.load_design("LIB-H01", awaiting)["status"] == "supported"
        stage = design_journal.stage_reading("LIB-H02", awaiting)
        assert stage.stage.value == "not_used_yet"

    def test_an_ending_is_never_a_new_design_or_a_further_look(self) -> None:
        """What would add a design is the analyst's, or the next node's."""
        ending = handover_part(ENDINGS)

        assert said_together(ending, "never", "derive")
        assert said_together(ending, "never", "look into")

    def test_a_design_a_review_holds_is_set_aside(self) -> None:
        """The command refuses the conclusion; the procedure reads that refusal."""
        ending = handover_part(ENDINGS)

        assert said_together(ending, "review", "refuses", "`design_io not-used-yet`")

    def test_a_round_of_one_node_never_computes_again(self) -> None:
        """It has no execution agent to hand the analysis to."""
        assert said_together(
            handover_part(ENDINGS), "round of one node", "never compute"
        )

    def test_the_strength_and_the_next_node_shown_are_written_with_their_marks(
        self, proposed: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        ran = run_shown_commands(handover_part(STRENGTH), proposed, monkeypatch)
        ran += run_shown_commands(handover_part(NEXT), proposed, monkeypatch)
        ran += run_shown_commands(
            _marked(_reflection("theme-write.md")), proposed, monkeypatch
        )

        assert ran == ["judge", "judge", "confirm", "decide"]
        tree = tree_io.load_tree_model(gym.THEME, proposed)
        answer = tree.root().current_answer()
        assert answer is not None
        assert {s.delegated for s in answer.statements} >= {"GYM-J01"}
        assert tree.decisions[-1].delegated == "GYM-J02"

    def test_the_round_of_the_screen_is_read_from_the_proposal(self) -> None:
        """The hunt and the reply take the round the screen asks, not the one last written."""
        assert said_together(
            handover_part(STRENGTH),
            "round of the screen",
            "one more than",
            "`round`",
            "`tree_io propose`",
        )

    def test_the_screen_asks_one_more_than_the_round_propose_prints(
        self, proposed: Path
    ) -> None:
        written = proposal_io.propose(gym.THEME, base_dir=proposed, **gym.proposal())

        said = strength_read.chat(
            gym.THEME,
            reply={"round": written["round"] + 1, "choices": {"1": "suggested"}},
            base_dir=proposed,
        )

        assert said["text"]

    def test_a_number_of_the_reason_is_cited_as_a_number_of_an_answer(self) -> None:
        """``tree_io judge`` checks the problem, the options and the criterion alike."""
        assert said_together(
            handover_part(ANSWERING),
            "number",
            "`deciding_criterion`",
            "`cites`",
            "event",
        )

    def test_the_strength_takes_the_output_of_the_chat_with_the_mark(self) -> None:
        strength = handover_part(STRENGTH)

        assert said_together(strength, "`tree_io chat", "--with-reply`")
        assert said_together(strength, "`delegated`", "`confirm`")
        assert said_together(strength, "`proposed_strength`")
        assert said_together(strength, "never", "`set_aside`")

    def test_a_decision_the_driver_did_not_take_is_asked_at_t7(self) -> None:
        """Without ``next_question`` the driver's reply leaves the decision to the analyst."""
        strength = handover_part(STRENGTH)

        assert said_together(strength, "`next_question`", "Step T7", "ask")

    def test_the_next_decision_is_the_drivers_when_the_reply_holds_none(self) -> None:
        """Read from the output of the reply, never from ``decided`` (it predates the answers)."""
        nxt = handover_part(NEXT)

        assert said_together(nxt, "`decision`", "null", "`tree_io chat --with-reply`")
        assert not said_together(nxt, "`decided`")
        assert said_together(
            _reflection("theme-write.md"), "`decision`", "null", "`next_question`"
        )
        assert said_together(
            gate_row("theme reflection")[1], "left open", "`next_question`"
        )

    def test_the_next_node_never_closes_the_walk(self) -> None:
        nxt = handover_part(NEXT)

        assert said_together(nxt, "`close`", "ask the analyst")
        assert said_together(nxt, "`with_node_ids`", "`targets`")


class TestAJudgmentNeverDelegatedStops:
    """AC 2."""

    def test_its_rows_are_steps_of_the_gate_policy(self) -> None:
        rows = _first_cells(handover_part(NEVER))

        assert rows == NEVER_DELEGATED_ROWS
        for step in rows:
            gate_row(step)

    def test_it_names_every_judgment_the_policy_keeps(self) -> None:
        never = unwrap(handover_part(NEVER))

        for words in (
            "ADR-0016",
            "`HARD_BLOCK`",
            "`HIGH`",
            "declared source",
            "allowlist",
            "registering a data source",
            "`close`",
            "主題そのものを見直す",
            "ADR-0064",
        ):
            assert words in never, words

    def test_it_is_asked_whatever_was_delegated(self) -> None:
        assert said_together(handover_part(NEVER), "whatever", "delegat", "ask")

    def test_the_gate_policy_says_which_gates_the_driver_answers(self) -> None:
        gates = auto_gates()

        assert said_together(gates, "`delegation.gates`", "without asking")
        assert said_together(gates, "Ask the analyst nothing", "KEEP column")


class TestTheOthersGoOnWhileOneWaits:
    """AC 3."""

    def test_only_the_analysis_it_concerns_waits(self) -> None:
        never = handover_part(NEVER)

        assert said_together(never, "only", "waits")
        assert said_together(never, "others go on")

    def test_a_risk_of_one_design_holds_back_no_other(self) -> None:
        premortem = handover_item("premortem")

        assert said_together(premortem, "`HARD_BLOCK`", "only that design")
        assert said_together(premortem, "others", "go on")
        assert said_together(premortem, "`before_run`", "but one whose premortem waits")

    def test_the_design_that_waited_is_handed_over_on_its_own(self) -> None:
        assert said_together(handover_item("hand over"), "premortem", "on its own")


class TestEveryPlaceSaysTheSameRule:
    """The places that said 'never answer for the analyst' now say when the driver does."""

    def test_the_round_of_one_node_answers_a_delegated_reflection(self) -> None:
        assert said_together(round_item("reflection"), "`endings`", "delegation.md")

    def test_the_theme_reflection_answers_a_delegated_screen(self) -> None:
        assert said_together(
            round_item("theme reflection"), "`strength`", "delegation.md"
        )

    def test_the_endings_of_several_nodes_answer_a_delegated_gate(self) -> None:
        endings = handover_item("endings")

        assert said_together(endings, "`endings`", "delegation.md")
        assert said_together(endings, "`design_io conclude-delegated`", "no step 4")

    def test_the_reflection_of_a_design_points_to_the_driver(self) -> None:
        reflection = _reflection("design-reflection.md")

        assert said_together(reflection, "`endings`", "delegation.md")
        assert said_together(reflection, "step 4", "no `conclude` of its own")

    def test_the_question_before_writing_points_to_the_driver(self) -> None:
        ask = _reflection("theme-ask.md")

        assert said_together(ask, "`strength`", "delegation.md")
        assert said_together(ask, "never choose for the analyst", "`delegation.gates`")

    def test_the_decision_points_to_the_driver(self) -> None:
        assert said_together(
            _reflection("theme-decide.md"), "`next_question`", "delegation.md"
        )

    def test_the_answers_are_sent_on_the_drivers_reply_with_its_mark(self) -> None:
        assert said_together(_reflection("theme-write.md"), "`delegated`", "`strength`")

    def test_the_theme_reflection_points_to_the_driver(self) -> None:
        assert said_together(
            _reflection("theme-reflection.md"), "delegation.gates", "delegation.md"
        )

    def test_a_strength_chosen_for_the_analyst_is_raised_again(self) -> None:
        """A claim that holds ``strength`` and ``delegated`` was not the analyst's choice."""
        drafts = _reflection("theme-draft.md")

        assert said_together(
            drafts, "`strength`", "no `delegated`", "chosen by the analyst"
        )
        assert said_together(drafts, "`delegated`", "raised")

    def test_the_record_names_every_command_that_writes_it(self) -> None:
        intro = handover_part("# /analysis-auto — Delegated judgments")

        assert said_together(intro, "`tree_io judge`", "judgments")

    def test_the_hook_names_who_writes_the_judgments(self) -> None:
        (message,) = validate_delegation_write()

        assert said_together(message, "tree_io judge", "delegated gate")
