"""Structure tests for the direction of a journal evidence event (Epic 32 / ADR-0050).

An exploration answers a question without a prediction, so its evidence cannot lean for or
against anything. The notebook contract once gave exploratory evidence a direction by
whether it matched the prediction. These tests hold the contract and /analysis-journal to
one meaning of `direction`: the lean against the hypothesis of a confirmation.
"""

from __future__ import annotations

import re
from pathlib import Path

from skills._shared import design_io, tree_io
from tests import _wide_tree
from tests.skills._markdown import section, table_row, unwrap
from tests.skills._reflection import reflection_section
from tests.skills.test_skill_structure import SKILLS_DIR, _read_skill

CONTRACT = SKILLS_DIR / "analysis-notebook" / "references" / "notebook-contract.md"


def _mapping() -> str:
    return section(CONTRACT.read_text(encoding="utf-8"), "## verdict → journal events")


class TestAnExplorationsEvidenceHasNoDirection:
    """US-3 AC 2: the verdict of an exploration maps to evidence without a direction."""

    def test_the_exploration_evidence_sets_no_direction(self) -> None:
        rule = unwrap(_mapping())
        assert (
            "exploration: leave `metadata.direction` out of every evidence event"
        ) in rule

    def test_only_the_confirmation_form_sets_a_direction(self) -> None:
        """An old exploration holds a hypothesis, yet its evidence has no direction."""
        rule = unwrap(_mapping())
        assert "only a design of the confirmation form sets it" in rule
        assert "an old exploration with a hypothesis included" in rule

    def test_no_rule_leans_the_evidence_by_a_prediction(self) -> None:
        """A rule like "matches prediction → supports" would bring the guess back."""
        assert not re.search(
            r"predict(ed|ion)", CONTRACT.read_text(encoding="utf-8"), re.I
        )

    def test_the_confirmation_keeps_its_direction(self) -> None:
        rule = unwrap(_mapping())
        assert "confirmation: `supported`→`supports`, `rejected`→`contradicts`" in rule

    def test_an_ambiguous_exploration_still_routes_to_a_question(self) -> None:
        rule = unwrap(_mapping())
        assert '`confidence_level == "ambiguous"` → emit a `question`' in rule


class TestTheJournalSaysWhatDirectionLeansAgainst:
    """US-3 AC 5: `direction` is against the hypothesis; a guess goes to `hypothesize`."""

    def _evidence_row(self) -> str:
        convention = section(
            _read_skill("analysis-journal"), "## InsightType Convention"
        )
        return unwrap(" | ".join(table_row(convention, "`evidence`")))

    def test_direction_is_the_lean_against_the_hypothesis(self) -> None:
        assert "lean against `hypothesis_statement`" in self._evidence_row()

    def test_an_old_exploration_sets_no_direction_either(self) -> None:
        convention = unwrap(
            section(_read_skill("analysis-journal"), "## InsightType Convention")
        )
        assert "only for a design of the confirmation form" in convention
        assert "an exploration saved with a hypothesis included" in convention

    def test_an_explorations_evidence_has_no_direction(self) -> None:
        assert "an exploration's evidence has no `direction`" in self._evidence_row()

    def test_a_guess_during_an_exploration_is_a_hypothesize_event(self) -> None:
        convention = unwrap(
            section(_read_skill("analysis-journal"), "## InsightType Convention")
        )
        assert (
            "A guess formed during an exploration is a `hypothesize` event, "
            "not a `direction`"
        ) in convention


OFFER = "#### Before writing: results no answer above rests on"
AGAINST_THE_HYPOTHESIS = "（分析設計の検証仮説には逆らう結果。この論点の答えは支える）"


def _drafts() -> str:
    return unwrap(reflection_section("### Step T2: "))


def _offer() -> str:
    return unwrap(reflection_section(OFFER))


class TestAContradictingResultIsPlacedByItsDirectionToTheAnswer:
    """Epic 37, US-4 (ADR-0076, #314): `direction` leans against the hypothesis of the
    design, and the answer of a node may be borne out by a hypothesis that failed."""

    def test_the_kind_follows_the_direction_to_the_answer_of_the_node(self) -> None:
        """AC 1."""
        drafts = _drafts()
        assert re.search(
            r"(?i)its `direction` is the lean against the hypothesis of its design, not"
            r" against the answer of the node",
            drafts,
        )
        assert re.search(
            r"(?i)a result that speaks against the answer is cited in a `weakening`;"
            r" one that bears it out may be cited in a `claim`",
            drafts,
        )

    def test_a_contradicting_result_that_bears_on_the_node_is_always_cited(
        self,
    ) -> None:
        """AC 2."""
        assert re.search(
            r"(?i)`direction: contradicts` that bears on the node is always cited, never"
            r" left out",
            _drafts(),
        )
        offer = _offer()
        assert re.search(r"(?i)`contradicts` event[^.]*is cited[^.]*not offered", offer)
        assert re.search(
            r"(?i)other than a `contradicts` event Step T2 makes the node cite", offer
        )

    def test_a_kept_statement_is_not_changed_for_citing_it_outside_a_weakening(
        self,
    ) -> None:
        """AC 3."""
        assert re.search(
            r"(?i)a `contradicts` event cited outside a `weakening` is no such break:"
            r" never change the `kind` or the `text` of a kept statement for it",
            _drafts(),
        )

    def test_no_rule_still_sends_every_contradicting_result_to_a_weakening(
        self,
    ) -> None:
        """AC 1: the kind is decided, so no sentence fixes it to `weakening`."""
        for prose in (_drafts(), _offer()):
            for sentence in re.findall(r"[^.]*`contradicts`[^.]*\.", prose):
                assert not re.search(
                    r"cite[sd]?[^.]*\bin (a|its) `weakening`", sentence
                ), sentence

    def test_the_draft_says_when_a_claim_rests_on_a_result_against_the_hypothesis(
        self,
    ) -> None:
        """AC 4."""
        offer = reflection_section(OFFER)
        assert AGAINST_THE_HYPOTHESIS in offer
        assert "（分析設計の検証仮説には逆らう結果。主題の答えは支える）" in offer
        assert re.search(
            r"(?i)a `claim` that cites a `contradicts` event ends with", unwrap(offer)
        )
        assert re.search(
            r"(?i)so that the analyst can move it before it is written", unwrap(offer)
        )

    def test_an_open_statement_on_such_a_result_does_not_say_it_bears_the_answer_out(
        self,
    ) -> None:
        """AC 4: the note of a claim would be false for a statement that leaves it open."""
        offer = unwrap(reflection_section(OFFER))
        assert re.search(
            r"(?i)an `undetermined` that cites one ends with （分析設計の検証仮説には逆らう結果）"
            r" alone",
            offer,
        )

    def test_the_note_stands_on_the_sentence_that_will_be_written(self) -> None:
        """AC 4: on 足す and on the 後 of 変える, never on a sentence that goes."""
        assert re.search(
            r"(?i)the note stands on a line of 足す and on the 後 line of 変える, after"
            r" what follows ←, and never on 外す",
            unwrap(reflection_section(OFFER)),
        )

    def test_the_direction_is_read_from_the_journal(self) -> None:
        """The output of the check holds the cited ids, not their `direction`."""
        assert re.search(
            r"(?i)the `direction` of a cited event is in the journal read in Step T1",
            unwrap(reflection_section(OFFER)),
        )

    def test_the_tree_check_leaves_the_placing_to_the_step(
        self, tmp_path: Path
    ) -> None:
        """ADR-0076 Negative: the check never refused such a claim and still does not."""
        base = tmp_path / ".insight"
        _wide_tree.build(base)
        against = design_io.append_journal_event(
            "GYM-H02",
            {
                "type": "evidence",
                "content": "利用回数を増やした会員でも退会は減らなかった",
                "direction": "contradicts",
            },
            base,
        )
        tree = tree_io.load_tree(_wide_tree.THEME, base_dir=base)
        (node,) = [n for n in tree["nodes"] if n["id"] == "GYM-Q03"]
        borne_out = {
            "kind": "claim",
            "text": "利用回数を増やすだけでは退会は減らなかった",
            "cites": [against["id"]],
        }
        draft = [
            {
                "node_id": "GYM-Q03",
                "statements": [*node["answers"][-1]["statements"], borne_out],
            }
        ]

        checked = tree_io.check_draft(_wide_tree.THEME, answers=draft, base_dir=base)

        assert checked["violations"] == []
        (change,) = checked["statement_changes"]
        assert [(s["kind"], s["cites"]) for s in change["added"]] == [
            ("claim", [against["id"]])
        ]
