"""Tests for the proposal of a round (Epic 38, Story 38.5, ADR-0081).

The proposal holds, for each sentence of the subject that changes in a round,
the statements each choice of strength would write. Synthetic data only.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from insight_blueprint.models.proposal import (
    ProposedSentence,
    RoundProposal,
    StrengthChoice,
    StrengthVariant,
)
from insight_blueprint.models.tree import Strength


def _claim(text: str, *cites: str, strength: str | None = None) -> dict:
    statement = {
        "kind": "claim",
        "text": text,
        "cites": list(cites or ("LIB-H01-E01",)),
    }
    return statement | ({"strength": strength} if strength else {})


def _open(text: str, *cites: str) -> dict:
    return {
        "kind": "undetermined",
        "text": text,
        "cites": list(cites or ("LIB-H01-E01",)),
    }


def _variants() -> list[dict]:
    return [
        {"choice": "stated", "statements": [_claim("減った", strength="stated")]},
        {
            "choice": "suggested",
            "statements": [
                _claim("減ったように見える", strength="suggested"),
                {"kind": "weakening", "text": "1館だけ", "cites": ["LIB-H02-E03"]},
            ],
        },
        {"choice": "undetermined", "statements": [_open("減ったかは言えない")]},
    ]


def _sentence(**over: object) -> dict:
    return {
        "variants": _variants(),
        "proposed_strength": "suggested",
        "reason": "1館の記録しか無い",
    } | over


class TestAVariantWritesWhatItsChoiceSays:
    @pytest.mark.parametrize(
        ("choice", "mark"),
        [
            (StrengthChoice.stated, Strength.stated),
            (StrengthChoice.suggested, Strength.suggested),
            (StrengthChoice.undetermined, None),
        ],
    )
    def test_each_choice_names_the_mark_its_claims_carry(
        self, choice: StrengthChoice, mark: Strength | None
    ) -> None:
        assert choice.mark() is mark

    @pytest.mark.parametrize(
        ("choice", "statement"),
        [
            ("stated", _claim("減った", strength="suggested")),
            ("stated", _claim("減った")),
            ("suggested", _claim("減った", strength="stated")),
            ("undetermined", _claim("減った", strength="suggested")),
            ("undetermined", _claim("減った")),
        ],
    )
    def test_a_claim_with_another_mark_than_the_choice_is_refused(
        self, choice: str, statement: dict
    ) -> None:
        with pytest.raises(ValidationError, match="choice"):
            StrengthVariant.model_validate(
                {"choice": choice, "statements": [statement]}
            )

    @pytest.mark.parametrize("choice", ["stated", "suggested"])
    def test_a_choice_that_says_something_needs_a_claim(self, choice: str) -> None:
        with pytest.raises(ValidationError, match="claim"):
            StrengthVariant.model_validate(
                {"choice": choice, "statements": [_open("言えない")]}
            )

    def test_undetermined_writes_an_undetermined_statement(self) -> None:
        caution = {
            "kind": "weakening",
            "text": "1館だけの記録",
            "cites": ["LIB-H01-E01"],
        }

        with pytest.raises(ValidationError, match="undetermined statement"):
            StrengthVariant.model_validate(
                {"choice": "undetermined", "statements": [caution]}
            )

    def test_a_variant_without_a_statement_is_refused(self) -> None:
        with pytest.raises(ValidationError):
            StrengthVariant.model_validate({"choice": "undetermined", "statements": []})


class TestASentenceHoldsOneVariantForEachChoice:
    def test_the_same_choice_twice_is_refused(self) -> None:
        twice = [_variants()[0], _variants()[0]]

        with pytest.raises(ValidationError, match="stated"):
            ProposedSentence.model_validate(_sentence(variants=twice))

    def test_no_variant_is_refused(self) -> None:
        with pytest.raises(ValidationError):
            ProposedSentence.model_validate(_sentence(variants=[]))

    def test_the_proposed_strength_is_one_of_its_variants(self) -> None:
        without_stated = _variants()[1:]

        with pytest.raises(ValidationError, match="proposed_strength"):
            ProposedSentence.model_validate(
                _sentence(variants=without_stated, proposed_strength="stated")
            )

    def test_a_reason_is_required(self) -> None:
        with pytest.raises(ValidationError):
            ProposedSentence.model_validate(_sentence(reason=""))

    def test_the_variant_of_a_choice_it_does_not_hold_is_none(self) -> None:
        sentence = ProposedSentence.model_validate(_sentence(variants=_variants()[1:]))

        assert sentence.variant(StrengthChoice.stated) is None
        held = sentence.variant(StrengthChoice.undetermined)
        assert held is not None and held.statements[0].text == "減ったかは言えない"

    def test_the_designs_are_those_its_statements_cite_in_order(self) -> None:
        # Read from the cites, never written: a design the sentence rests on
        # cannot be missing from the ones that stop it.
        sentence = ProposedSentence.model_validate(_sentence())

        assert sentence.design_ids() == ["LIB-H01", "LIB-H02"]

    def test_a_sentence_may_rewrite_one_of_the_current_answer(self) -> None:
        sentence = ProposedSentence.model_validate(_sentence(replaces="前の文"))

        assert sentence.replaces == "前の文"
        assert ProposedSentence.model_validate(_sentence()).replaces is None


class TestASentenceNamesNoQuestion:
    def test_the_question_is_read_from_the_cites_and_never_stored(self) -> None:
        with pytest.raises(ValidationError, match="node_id"):
            ProposedSentence.model_validate(_sentence(node_id="LIB-Q02"))


class TestTheProposalOfARound:
    def _proposal(self, **over: object) -> dict:
        return {
            "theme_id": "LIB",
            "round": 1,
            "decisions": 2,
            "sentences": [_sentence()],
        } | over

    def test_it_holds_the_round_it_was_written_on_and_its_sentences(self) -> None:
        proposal = RoundProposal.model_validate(self._proposal())

        assert proposal.round == 1
        assert proposal.decisions == 2
        assert proposal.answers == []
        assert proposal.left_out == {}
        assert proposal.review_advised == []

    def test_one_that_changes_only_the_answers_below_holds_no_sentence(self) -> None:
        below = {"node_id": "LIB-Q03", "statements": [_claim("来館は減った", "LIB-H03-E01")]}  # fmt: skip
        proposal = RoundProposal.model_validate(
            self._proposal(sentences=[], answers=[below])
        )

        assert proposal.sentences == []
        assert proposal.design_ids() == ["LIB-H03"]

    def test_one_that_changes_no_answer_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="changes no answer"):
            RoundProposal.model_validate(self._proposal(sentences=[]))

    def test_one_that_does_not_say_which_decision_it_answers_is_refused(self) -> None:
        without = self._proposal()
        del without["decisions"]

        with pytest.raises(ValidationError, match="decisions"):
            RoundProposal.model_validate(without)

    def test_an_unknown_field_is_refused(self) -> None:
        with pytest.raises(ValidationError):
            RoundProposal.model_validate(self._proposal(chosen={}))

    def test_the_designs_are_those_of_its_sentences_then_of_the_answers_below(
        self,
    ) -> None:
        below = {
            "node_id": "LIB-Q03",
            "statements": [_claim("来館は減った", "LIB-H03-E01", "LIB-H01-E02")],
        }
        proposal = RoundProposal.model_validate(self._proposal(answers=[below]))

        assert proposal.design_ids() == ["LIB-H01", "LIB-H02", "LIB-H03"]
