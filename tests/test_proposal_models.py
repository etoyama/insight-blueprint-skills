"""Tests for the proposal of a round (Epic 38, Story 38.5, ADR-0081).

The proposal holds, for each sentence of the subject that changes in a round,
the statements each choice of strength would write. Synthetic data only.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from insight_blueprint.models.proposal import (
    ExpectedQuestion,
    NotYet,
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
        {
            "choice": "stated",
            "statements": [_claim("減った", strength="stated")],
            "spoken": "減りました。",
        },
        {
            "choice": "suggested",
            "spoken": "減ったように見えます。",
            "statements": [
                _claim("減ったように見える", strength="suggested"),
                {"kind": "weakening", "text": "1館だけ", "cites": ["LIB-H02-E03"]},
            ],
        },
        {
            "choice": "undetermined",
            "statements": [_open("減ったかは言えない")],
            "spoken": "減ったかは、まだ言えません。",
        },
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
                {"choice": choice, "statements": [statement], "spoken": "話す"}
            )

    @pytest.mark.parametrize("choice", ["stated", "suggested"])
    def test_a_choice_that_says_something_needs_a_claim(self, choice: str) -> None:
        with pytest.raises(ValidationError, match="claim"):
            StrengthVariant.model_validate(
                {"choice": choice, "statements": [_open("言えない")], "spoken": "話す"}
            )

    def test_undetermined_writes_an_undetermined_statement(self) -> None:
        caution = {
            "kind": "weakening",
            "text": "1館だけの記録",
            "cites": ["LIB-H01-E01"],
        }

        with pytest.raises(ValidationError, match="undetermined statement"):
            StrengthVariant.model_validate(
                {"choice": "undetermined", "statements": [caution], "spoken": "話す"}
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

    def test_it_writes_the_round_after_the_one_it_was_written_on(self) -> None:
        assert RoundProposal.model_validate(self._proposal()).writes_round == 2

    @pytest.mark.parametrize(
        ("chosen", "tree_round", "wrote"),
        [(["stated"], 2, True), (None, 2, False), (["stated"], 1, False)],
    )
    def test_it_wrote_its_round_only_once_confirmed_and_written(
        self, chosen: list[str] | None, tree_round: int, wrote: bool
    ) -> None:
        proposal = RoundProposal.model_validate(self._proposal(chosen=chosen))

        assert proposal.wrote_its_round(tree_round) is wrote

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


class TestAProposalHoldsNoMarkOfADelegatedJudgment:
    """Epic 39 US-4 AC 2: only the confirmation writes the mark, so no proposal plants one."""

    def _proposal(self, **over: object) -> dict:
        return {
            "theme_id": "LIB",
            "round": 1,
            "decisions": 2,
            "sentences": [_sentence()],
        } | over

    def test_a_variant_whose_statement_holds_the_mark_is_refused(self) -> None:
        variants = _variants()
        variants[0]["statements"][0]["delegated"] = "LIB-J01"

        with pytest.raises(ValidationError, match="delegated"):
            RoundProposal.model_validate(
                self._proposal(sentences=[_sentence(variants=variants)])
            )

    def test_an_answer_below_whose_statement_holds_the_mark_is_refused(self) -> None:
        below = {
            "node_id": "LIB-Q03",
            "statements": [
                _claim("来館は減った", "LIB-H03-E01") | {"delegated": "LIB-J01"}
            ],
        }

        with pytest.raises(ValidationError, match="delegated"):
            RoundProposal.model_validate(self._proposal(answers=[below]))


class TestAVariantIsSpoken:
    """US-6 AC 1: what is said to the customer is made for each choice, before it is chosen."""

    def test_a_variant_holds_how_it_is_spoken(self) -> None:
        variant = StrengthVariant.model_validate(_variants()[0])

        assert variant.spoken == "減りました。"

    @pytest.mark.parametrize("spoken", [None, ""])
    def test_a_variant_without_it_is_refused(self, spoken: str | None) -> None:
        variant = _variants()[0] | {"spoken": spoken}
        if spoken is None:
            del variant["spoken"]

        with pytest.raises(ValidationError, match="spoken"):
            StrengthVariant.model_validate(variant)

    def test_it_rests_on_the_records_its_statements_cite(self) -> None:
        variant = StrengthVariant.model_validate(_variants()[1])

        assert variant.cites() == ["LIB-H01-E01", "LIB-H02-E03"]


def _question(**over: object) -> dict:
    return {
        "question": "ほかの館でも減ったのか",
        "bears_on": 1,
        "answers": {
            "stated": "ほかの館は、まだ見ていません。",
            "suggested": "ほかの館は、まだ見ていません。",
            "undetermined": "この館で減ったかも、まだ言えません。",
        },
        "cites": ["LIB-H02-E03"],
    } | over


def _not_yet(**over: object) -> dict:
    return {
        "text": "ほかの館でも減ったか",
        "how_to_find_out": "ほかの館の期限切れを同じ月で数える",
        "cites": ["LIB-H02-E03"],
        "bears_on": [1],
    } | over


class TestWhatTheCustomerMayAsk:
    """US-6 AC 3, AC 4."""

    def _proposal(self, **over: object) -> dict:
        return {
            "theme_id": "LIB",
            "round": 1,
            "decisions": 2,
            "sentences": [_sentence()],
        } | over

    def test_a_proposal_holds_up_to_five_expected_questions(self) -> None:
        proposal = RoundProposal.model_validate(
            self._proposal(expected_questions=[_question()] * 5)
        )

        assert len(proposal.expected_questions) == 5

    def test_a_sixth_expected_question_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="expected_questions"):
            RoundProposal.model_validate(
                self._proposal(expected_questions=[_question()] * 6)
            )

    def test_an_expected_question_bears_on_one_sentence_of_the_proposal(self) -> None:
        with pytest.raises(ValidationError, match="bears_on: no sentence 2"):
            RoundProposal.model_validate(
                self._proposal(expected_questions=[_question(bears_on=2)])
            )

    def test_it_is_answered_for_each_choice_its_sentence_holds(self) -> None:
        answers = _question()["answers"]
        del answers["suggested"]

        with pytest.raises(ValidationError, match="answers: one for each choice"):
            RoundProposal.model_validate(
                self._proposal(expected_questions=[_question(answers=answers)])
            )

    @pytest.mark.parametrize("model", [ExpectedQuestion, NotYet])
    def test_an_item_cites_a_record(self, model: type) -> None:
        item = _question() if model is ExpectedQuestion else _not_yet()

        with pytest.raises(ValidationError, match="cites"):
            model.model_validate(item | {"cites": []})

    @pytest.mark.parametrize("how", [None, ""])
    def test_what_cannot_be_said_yet_says_how_to_find_out(
        self, how: str | None
    ) -> None:
        item = _not_yet(how_to_find_out=how)
        if how is None:
            del item["how_to_find_out"]

        with pytest.raises(ValidationError, match="how_to_find_out"):
            NotYet.model_validate(item)

    def test_what_cannot_be_said_yet_bears_on_a_sentence(self) -> None:
        with pytest.raises(ValidationError, match="bears_on"):
            NotYet.model_validate(_not_yet(bears_on=[]))

    def test_it_may_bear_on_several_sentences_of_the_proposal(self) -> None:
        proposal = RoundProposal.model_validate(
            self._proposal(
                sentences=[_sentence(), _sentence()],
                not_yet=[_not_yet(bears_on=[1, 2])],
            )
        )

        assert proposal.not_yet[0].bears_on == [1, 2]

    def test_it_bears_only_on_sentences_of_the_proposal(self) -> None:
        with pytest.raises(ValidationError, match="bears_on: no sentence 3"):
            RoundProposal.model_validate(
                self._proposal(not_yet=[_not_yet(bears_on=[1, 3])])
            )

    def test_a_proposal_with_no_sentence_holds_nothing_spoken(self) -> None:
        below = {"node_id": "LIB-Q03", "statements": [_claim("来館は減った")]}

        with pytest.raises(ValidationError, match="spoken_kept"):
            RoundProposal.model_validate(
                self._proposal(
                    sentences=[],
                    answers=[below],
                    spoken_kept=[{"text": "前の文", "spoken": "前の文です。"}],
                )
            )

    def test_a_kept_statement_is_spoken_once(self) -> None:
        kept = {"text": "前の文", "spoken": "前の文です。"}

        with pytest.raises(
            ValidationError, match="spoken_kept: '前の文' is given twice"
        ):
            RoundProposal.model_validate(
                self._proposal(spoken_kept=[kept, kept | {"spoken": "前の文でした。"}])
            )

    def test_how_a_kept_statement_is_spoken_is_found_by_its_text(self) -> None:
        proposal = RoundProposal.model_validate(
            self._proposal(spoken_kept=[{"text": "前の文", "spoken": "前の文です。"}])
        )

        assert proposal.spoken_for("前の文") == "前の文です。"
        assert proposal.spoken_for("別の文") is None


class TestNothingShownIsBlank:
    """What the page shows is never only spaces: it would leave an empty line."""

    def _proposal(self, **over: object) -> dict:
        return {
            "theme_id": "LIB",
            "round": 1,
            "decisions": 2,
            "sentences": [_sentence()],
        } | over

    def test_a_variant_spoken_with_only_spaces_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="spoken"):
            StrengthVariant.model_validate(_variants()[0] | {"spoken": " \n"})

    @pytest.mark.parametrize("field", ["question", "text", "how_to_find_out"])
    def test_an_item_with_only_spaces_is_refused(self, field: str) -> None:
        model, item = (
            (ExpectedQuestion, _question())
            if field == "question"
            else (NotYet, _not_yet())
        )

        with pytest.raises(ValidationError, match=field):
            model.model_validate(item | {field: "　 "})

    def test_an_answer_with_only_spaces_is_refused(self) -> None:
        answers = _question()["answers"] | {"stated": " "}

        with pytest.raises(ValidationError, match="answers"):
            ExpectedQuestion.model_validate(_question(answers=answers))

    def test_a_kept_statement_spoken_with_only_spaces_is_refused(self) -> None:
        with pytest.raises(ValidationError, match="spoken_kept"):
            RoundProposal.model_validate(
                self._proposal(
                    spoken_kept=[{"text": "期限切れは減った", "spoken": " "}]
                )
            )

    def test_what_cannot_be_said_yet_names_a_sentence_once(self) -> None:
        with pytest.raises(
            ValidationError, match="bears_on: sentence 1 is given twice"
        ):
            RoundProposal.model_validate(
                self._proposal(not_yet=[_not_yet(bears_on=[1, 1])])
            )
