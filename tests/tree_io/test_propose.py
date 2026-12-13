"""Tests for ``tree_io propose``: the proposal of a round (Epic 38, Story 38.5).

The command writes the one file the strength screen reads, and only once every
statement in it passed the check ``answer --dry-run`` runs (US-1 AC 4). The tree,
the designs and the journals stay as they were. Synthetic data only: the
``world`` fixture holds LIB-Q02 and LIB-Q03, each with a confirmation that has
no verdict yet and one journal event.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from insight_blueprint.models.proposal import StrengthChoice
from skills._shared import design_journal, proposal_io, tree_io
from skills._shared._atomic import atomic_write_yaml
from skills._shared.tree_proposal import load_proposal, proposal_path, subject_draft
from skills._shared.tree_write import dump_model
from tests.tree_io._support import _finish, _run_cli

E1, E2 = "LIB-H01-E01", "LIB-H02-E01"
SPOKEN = "期限切れのことです。"


def _statement(kind: str, text: str, *cites: str, strength: str | None = None) -> dict:
    statement = {"kind": kind, "text": text, "cites": list(cites or (E1,))}
    return statement | ({"strength": strength} if strength else {})


def _variant(choice: str, text: str, *cites: str) -> dict:
    if choice == "undetermined":
        return {
            "choice": choice,
            "statements": [_statement(choice, text, *cites)],
            "spoken": SPOKEN,
        }
    return {
        "choice": choice,
        "statements": [_statement("claim", text, *cites, strength=choice)],
        "spoken": SPOKEN,
    }


def _sentence(*choices: str, cite: str = E1, **over: object) -> dict:
    words = {
        "stated": "期限切れは152件あった",
        "suggested": "期限切れは152件ほどありそうだ",
        "undetermined": "期限切れが多いかは、まだ言えない",
    }
    chosen = choices or ("suggested", "undetermined")
    return {
        "variants": [_variant(c, words[c], cite) for c in chosen],
        "proposed_strength": chosen[0],
        "reason": "1館の記録しか無い",
    } | over


def _below(node_id: str = "LIB-Q02", cite: str = E1) -> dict:
    return {
        "node_id": node_id,
        "statements": [_statement("claim", "期限切れは152件", cite)],
    }


def _propose(base: Path, **payload: object) -> dict:
    payload.setdefault("sentences", [_sentence()])
    return proposal_io.propose("LIB", base_dir=base, **payload)


def _files(base: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(base)): p.read_bytes()
        for p in sorted(base.rglob("*"))
        if p.is_file() and p.suffix != ".lock"
    }


class TestAProposalThatPasses:
    def test_it_is_written_to_one_file_of_the_theme(self, world: Path) -> None:
        result = _propose(world)

        assert result == {
            "written": True,
            "path": str(world / "themes" / "LIB_proposal.yaml"),
            "round": 0,
            "violations": [],
        }
        assert proposal_path("LIB", world).is_file()

    def test_nothing_else_under_the_base_dir_changes(self, world: Path) -> None:
        before = _files(world)

        _propose(world, answers=[_below()])

        after = _files(world)
        assert after.pop("themes/LIB_proposal.yaml")
        assert after == before

    def test_it_holds_the_round_the_tree_held_when_it_was_written(
        self, world: Path
    ) -> None:
        tree_io.answer("LIB", answers=[_below()], base_dir=world)

        _propose(world)

        proposal = load_proposal("LIB", world)
        assert proposal is not None
        assert proposal.round == 1
        assert proposal.theme_id == "LIB"

    def test_it_reads_back_as_it_was_given(self, world: Path) -> None:
        _propose(world, answers=[_below()])

        proposal = load_proposal("LIB", world)

        assert proposal is not None
        assert [a.node_id for a in proposal.answers] == ["LIB-Q02"]
        (sentence,) = proposal.sentences
        assert sentence.proposed_strength is StrengthChoice.suggested
        assert [v.choice.value for v in sentence.variants] == [
            "suggested",
            "undetermined",
        ]

    def test_the_next_proposal_replaces_it(self, world: Path) -> None:
        _propose(world)

        _propose(world, sentences=[_sentence(reason="別の理由")])

        proposal = load_proposal("LIB", world)
        assert proposal is not None
        assert proposal.sentences[0].reason == "別の理由"

    def test_a_theme_without_a_proposal_reads_as_none(self, world: Path) -> None:
        assert load_proposal("LIB", world) is None


class TestOnlyCheckedStatementsGoIn:
    """US-1 AC 4: a statement that fails the check of a draft is never in the file."""

    @pytest.mark.parametrize("choice", ["suggested", "undetermined"])
    def test_a_number_no_record_holds_in_any_variant_refuses_the_proposal(
        self, world: Path, choice: str
    ) -> None:
        sentence = _sentence()
        index = ["suggested", "undetermined"].index(choice)
        sentence["variants"][index]["statements"][0]["text"] = "期限切れは999件"

        result = _propose(world, sentences=[sentence])

        assert result["written"] is False
        assert "path" not in result
        assert [v["node_id"] for v in result["violations"]] == ["LIB-Q01"]
        assert not proposal_path("LIB", world).exists()

    def test_a_folded_answer_below_is_checked_too(self, world: Path) -> None:
        below = _below()
        below["statements"][0]["text"] = "期限切れは999件"

        result = _propose(world, answers=[below])

        assert result["written"] is False
        assert [v["node_id"] for v in result["violations"]] == ["LIB-Q02"]

    def test_a_violation_is_reported_once_however_many_drafts_hold_it(
        self, world: Path
    ) -> None:
        below = _below()
        below["statements"][0]["text"] = "期限切れは999件"

        result = _propose(world, answers=[below])

        assert len(result["violations"]) == 1

    def test_a_refused_proposal_leaves_the_one_before_it(self, world: Path) -> None:
        _propose(world)
        kept = proposal_path("LIB", world).read_bytes()
        broken = _sentence()
        broken["variants"][0]["statements"][0]["text"] = "期限切れは999件"

        _propose(world, sentences=[broken])

        assert proposal_path("LIB", world).read_bytes() == kept


def _answered(world: Path) -> None:
    """Round 1 of the subject: a claim and a caution."""
    tree_io.answer(
        "LIB",
        answers=[
            {
                "node_id": "LIB-Q01",
                "statements": [
                    _statement("claim", "期限切れは152件"),
                    _statement("weakening", "取消除外後34.6%"),
                ],
            }
        ],
        base_dir=world,
    )


def _question(**over: object) -> dict:
    return {
        "question": "ほかの館でも多いのか",
        "bears_on": 1,
        "answers": {
            "suggested": "ほかの館は、まだ見ていません。",
            "undetermined": "この館で多いかも、まだ言えません。",
        },
        "cites": [E1],
    } | over


def _not_yet(**over: object) -> dict:
    return {
        "text": "ほかの館でも多いか",
        "how_to_find_out": "ほかの館の期限切れを数える",
        "cites": [E1],
        "bears_on": [1],
    } | over


class TestWhatIsSpokenIsChecked:
    """US-6 AC 1: what is spoken goes in only once it passed the check of a draft."""

    def test_a_number_the_cited_records_do_not_hold_refuses_the_proposal(
        self, world: Path
    ) -> None:
        sentence = _sentence()
        sentence["variants"][0]["spoken"] = "期限切れは999件ほどです。"

        result = _propose(world, sentences=[sentence])

        assert result["written"] is False
        assert [(v["kind"], v["text"], v["where"]) for v in result["violations"]] == [
            ("number-not-cited", "999", "sentences[1].variants[suggested].spoken")
        ]
        assert not proposal_path("LIB", world).exists()

    def test_it_rests_only_on_the_records_its_statements_cite(
        self, world: Path
    ) -> None:
        sentence = _sentence()
        sentence["variants"][0]["statements"][0]["text"] = "期限切れは多そうだ"
        design_journal.append_journal_event(
            "LIB-H02", {"type": "evidence", "content": "来館は870人"}, world
        )
        sentence["variants"][0]["spoken"] = "来館は870人でした。"

        result = _propose(world, sentences=[sentence])

        assert [v["text"] for v in result["violations"]] == ["870"]

    def test_the_answer_to_an_expected_question_is_checked(self, world: Path) -> None:
        question = _question()
        question["answers"]["undetermined"] = "ほかの館は999件です。"

        result = _propose(world, expected_questions=[question])

        assert [(v["text"], v["where"]) for v in result["violations"]] == [
            ("999", "expected_questions[1].answers[undetermined]")
        ]

    def test_what_cannot_be_said_yet_is_checked(self, world: Path) -> None:
        result = _propose(world, not_yet=[_not_yet(text="ほかの館の999件")])

        assert [(v["text"], v["where"]) for v in result["violations"]] == [
            ("999", "not_yet[1].text")
        ]

    def test_how_a_kept_statement_is_spoken_is_checked(self, world: Path) -> None:
        _answered(world)

        result = _propose(
            world,
            sentences=[_sentence(replaces="期限切れは152件")],
            spoken_kept={"取消除外後34.6%": "取り消しを除くと99.9%です。"},
        )

        assert [(v["text"], v["where"]) for v in result["violations"]] == [
            ("99.9", "spoken_kept[取消除外後34.6%]")
        ]

    def test_spoken_kept_as_a_list_is_refused_naming_the_field_and_the_shape(
        self, world: Path
    ) -> None:
        """#402: the stored shape [{text, spoken}] is not the input shape."""
        _answered(world)
        before = _files(world)

        with pytest.raises(ValueError, match=r"spoken_kept.*mapping.*\{text: spoken\}"):
            _propose(
                world,
                sentences=[_sentence(replaces="期限切れは152件")],
                spoken_kept=[  # type: ignore[arg-type]
                    {"text": "取消除外後34.6%", "spoken": "取り消しを除くと34.6%です。"}
                ],
            )
        assert _files(world) == before

    def test_what_passes_reads_back_from_the_file(self, world: Path) -> None:
        _answered(world)

        result = _propose(
            world,
            sentences=[_sentence(replaces="期限切れは152件")],
            spoken_kept={"取消除外後34.6%": "取り消しを除くと34.6%です。"},
            expected_questions=[_question()],
            not_yet=[_not_yet()],
        )

        assert result["written"] is True
        proposal = load_proposal("LIB", world)
        assert proposal is not None
        assert proposal.sentences[0].variants[0].spoken == SPOKEN
        assert proposal.spoken_for("取消除外後34.6%") == "取り消しを除くと34.6%です。"
        assert proposal.expected_questions[0].question == "ほかの館でも多いのか"
        assert proposal.not_yet[0].how_to_find_out == "ほかの館の期限切れを数える"


class TestEveryKeptStatementIsSpoken:
    """ADR-0081 9: the statements no sentence rewrites are spoken too, each one."""

    def test_a_kept_statement_without_how_it_is_spoken_is_refused(
        self, world: Path
    ) -> None:
        _answered(world)

        with pytest.raises(ValueError, match="spoken_kept: '取消除外後34.6%'"):
            _propose(world, sentences=[_sentence(replaces="期限切れは152件")])

    def test_a_text_that_is_not_a_kept_statement_is_refused(self, world: Path) -> None:
        _answered(world)

        with pytest.raises(ValueError, match="spoken_kept: '期限切れは152件'"):
            _propose(
                world,
                sentences=[_sentence(replaces="期限切れは152件")],
                spoken_kept={
                    "取消除外後34.6%": "取り消しを除くと34.6%です。",
                    "期限切れは152件": "期限切れは152件です。",
                },
            )

    def test_the_view_of_the_analyst_is_never_reworded(self, world: Path) -> None:
        tree_io.answer(
            "LIB",
            answers=[
                {
                    "node_id": "LIB-Q01",
                    "statements": [
                        _statement("claim", "期限切れは152件"),
                        _statement("claim", "夏に多いと見る") | {"analyst_view": True},
                    ],
                }
            ],
            base_dir=world,
        )

        with pytest.raises(ValueError, match="spoken_kept: '夏に多いと見る'"):
            _propose(
                world,
                sentences=[_sentence(replaces="期限切れは152件")],
                spoken_kept={"夏に多いと見る": "夏に多いようです。"},
            )
        assert _propose(world, sentences=[_sentence(replaces="期限切れは152件")])[
            "written"
        ]

    def test_an_item_cites_an_event_of_the_records(self, world: Path) -> None:
        result = _propose(world, not_yet=[_not_yet(cites=["LIB-H01-E09"])])

        assert [(v["kind"], v["where"]) for v in result["violations"]] == [
            ("missing-event", "not_yet[1].text")
        ]


# Over 100 characters with half-width spaces and digits: written as a plain YAML
# key, ruamel folds it onto the next line, and the file no longer reads.
LONG_KEPT = " ".join(["取消除外後 34.6% は 期限切れ 152 件 から 見た 割合"] * 3)


class TestALongKeptStatementReadsBack:
    """A kept statement of any length is written so that the file reads back."""

    def _answered_long(self, world: Path) -> None:
        tree_io.answer(
            "LIB",
            answers=[
                {
                    "node_id": "LIB-Q01",
                    "statements": [
                        _statement("claim", "期限切れは152件"),
                        _statement("weakening", LONG_KEPT),
                    ],
                }
            ],
            base_dir=world,
        )

    def test_the_proposal_and_the_page_read_it_back(self, world: Path) -> None:
        self._answered_long(world)
        assert len(LONG_KEPT) > 100

        result = _propose(
            world,
            sentences=[_sentence(replaces="期限切れは152件")],
            spoken_kept={LONG_KEPT: "取り消しを除くと34.6%です。"},
        )

        assert result["written"] is True
        proposal = load_proposal("LIB", world)
        assert proposal is not None
        assert proposal.spoken_for(LONG_KEPT) == "取り消しを除くと34.6%です。"
        page = Path(tree_io.render("LIB", base_dir=world)["path"])
        assert page.is_file()

    def test_the_writer_and_the_reader_give_back_an_equal_proposal(
        self, world: Path
    ) -> None:
        self._answered_long(world)
        _propose(
            world,
            sentences=[_sentence(replaces="期限切れは152件")],
            spoken_kept={LONG_KEPT: "取り消しを除くと34.6%です。"},
        )
        written = load_proposal("LIB", world)
        assert written is not None
        path = proposal_path("LIB", world)

        atomic_write_yaml(path, dump_model(written))

        assert load_proposal("LIB", world) == written


class TestTheChoicesASentenceHolds:
    """US-2 AC 4: a sentence resting on a confirmation without a verdict is never stated."""

    def test_stated_is_refused_while_its_confirmation_has_no_verdict(
        self, world: Path
    ) -> None:
        with pytest.raises(ValueError, match=r"LIB-H01.*stated"):
            _propose(
                world, sentences=[_sentence("stated", "suggested", "undetermined")]
            )

    def test_stated_is_required_once_its_confirmation_has_a_verdict(
        self, world: Path
    ) -> None:
        _finish(world, "LIB-H01")

        with pytest.raises(ValueError, match="stated"):
            _propose(world, sentences=[_sentence("suggested", "undetermined")])

    def test_every_choice_goes_in_once_its_confirmation_has_a_verdict(
        self, world: Path
    ) -> None:
        _finish(world, "LIB-H01")

        result = _propose(
            world, sentences=[_sentence("stated", "suggested", "undetermined")]
        )

        assert result["written"] is True

    @pytest.mark.parametrize("missing", ["suggested", "undetermined"])
    def test_a_choice_the_analyst_could_make_is_never_missing(
        self, world: Path, missing: str
    ) -> None:
        held = [c for c in ("suggested", "undetermined") if c != missing]

        with pytest.raises(ValueError, match=missing):
            _propose(world, sentences=[_sentence(*held)])


class TestWhatASentenceNames:
    def test_the_answer_to_the_subject_is_not_given_below(self, world: Path) -> None:
        with pytest.raises(ValueError, match="LIB-Q01"):
            _propose(world, answers=[_below("LIB-Q01")])

    def test_a_sentence_rewrites_only_a_statement_of_the_current_answer(
        self, world: Path
    ) -> None:
        with pytest.raises(ValueError, match="replaces"):
            _propose(world, sentences=[_sentence(replaces="どこにも無い文")])

    def test_two_sentences_do_not_rewrite_the_same_statement(self, world: Path) -> None:
        tree_io.answer("LIB", answers=[_below("LIB-Q01")], base_dir=world)
        twice = [_sentence(replaces="期限切れは152件") for _ in range(2)]

        with pytest.raises(ValueError, match="replaces"):
            _propose(world, sentences=twice)

    def test_a_review_is_advised_only_for_a_design_the_proposal_cites(
        self, world: Path
    ) -> None:
        with pytest.raises(ValueError, match="LIB-H02"):
            _propose(world, review_advised=["LIB-H02"])

    def test_a_review_is_not_advised_for_a_finished_analysis(self, world: Path) -> None:
        # A finished analysis cannot be reviewed (/analysis-review Step 2), so
        # the screen would offer a review the analyst cannot take (real data).
        _finish(world, "LIB-H01")

        every = _sentence("stated", "suggested", "undetermined")

        with pytest.raises(ValueError, match="LIB-H01 is finished"):
            _propose(world, sentences=[every], review_advised=["LIB-H01"])

    def test_a_review_advised_for_a_cited_design_goes_in(self, world: Path) -> None:
        _propose(world, review_advised=["LIB-H01"])

        proposal = load_proposal("LIB", world)
        assert proposal is not None
        assert proposal.review_advised == ["LIB-H01"]


class TestTheNewResultsNoSentenceCites:
    """US-1 AC 3: each new result the subject leaves out is listed with its reason."""

    def test_a_new_result_below_that_no_sentence_cites_needs_its_reason(
        self, world: Path
    ) -> None:
        with pytest.raises(ValueError, match=E2):
            _propose(world, answers=[_below(), _below("LIB-Q03", E2)])

    def test_with_its_reason_the_proposal_is_written(self, world: Path) -> None:
        _propose(
            world,
            answers=[_below(), _below("LIB-Q03", E2)],
            left_out={E2: "主題の文が言うことを測った結果ではない"},
        )

        proposal = load_proposal("LIB", world)
        assert proposal is not None
        assert proposal.left_out == {E2: "主題の文が言うことを測った結果ではない"}

    def test_a_result_some_variant_cites_is_not_left_out(self, world: Path) -> None:
        # Cited by one choice only: the screen shows it under that sentence.
        sentence = _sentence()
        sentence["variants"][0]["statements"].append(
            _statement("weakening", "取消を除いた割合は別の館の記録", E2)
        )

        result = _propose(
            world, sentences=[sentence], answers=[_below(), _below("LIB-Q03", E2)]
        )

        assert result["written"] is True

    def test_a_reason_for_a_result_that_is_not_left_out_is_refused(
        self, world: Path
    ) -> None:
        with pytest.raises(ValueError, match=E1):
            _propose(world, answers=[_below()], left_out={E1: "理由"})

    def test_a_result_shown_in_an_earlier_round_needs_no_reason(
        self, world: Path
    ) -> None:
        # Left out by round 1, so it is not new to the list in this round.
        tree_io.answer(
            "LIB",
            answers=[_below(), _below("LIB-Q03", E2), _below("LIB-Q01")],
            base_dir=world,
        )

        result = _propose(world, sentences=[_sentence(replaces="期限切れは152件")])

        assert result["written"] is True


class TestTheDraftOfTheSubject:
    """What a choice would write: the one path the check and the confirmation share."""

    def _proposed(self, world: Path, *sentences: dict):
        tree_io.answer(
            "LIB",
            answers=[
                {
                    "node_id": "LIB-Q01",
                    "statements": [
                        _statement("claim", "期限切れは152件"),
                        _statement("weakening", "取消除外後34.6%"),
                    ],
                }
            ],
            base_dir=world,
        )
        rewritten = {s.get("replaces") for s in sentences}
        _propose(
            world,
            sentences=list(sentences),
            spoken_kept={
                text: f"{text}です。"
                for text in ("期限切れは152件", "取消除外後34.6%")
                if text not in rewritten
            },
        )
        proposal = load_proposal("LIB", world)
        assert proposal is not None
        return tree_io.load_tree_model("LIB", world), proposal

    def test_a_chosen_variant_takes_the_place_of_the_statement_it_rewrites(
        self, world: Path
    ) -> None:
        tree, proposal = self._proposed(world, _sentence(replaces="期限切れは152件"))

        draft = subject_draft(tree, proposal, [StrengthChoice.suggested])

        assert [s.text for s in draft] == [
            "期限切れは152件ほどありそうだ",
            "取消除外後34.6%",
        ]

    def test_a_chosen_variant_that_rewrites_nothing_is_added_at_the_end(
        self, world: Path
    ) -> None:
        tree, proposal = self._proposed(world, _sentence())

        draft = subject_draft(tree, proposal, [StrengthChoice.undetermined])

        assert [s.text for s in draft] == [
            "期限切れは152件",
            "取消除外後34.6%",
            "期限切れが多いかは、まだ言えない",
        ]

    def test_a_sentence_not_chosen_leaves_the_current_answer_as_it_is(
        self, world: Path
    ) -> None:
        tree, proposal = self._proposed(world, _sentence(replaces="期限切れは152件"))

        draft = subject_draft(tree, proposal, [None])

        assert [s.text for s in draft] == ["期限切れは152件", "取消除外後34.6%"]

    def test_a_choice_the_sentence_does_not_hold_is_refused(self, world: Path) -> None:
        tree, proposal = self._proposed(world, _sentence())

        with pytest.raises(ValueError, match="stated"):
            subject_draft(tree, proposal, [StrengthChoice.stated])

    def test_one_choice_is_given_for_each_sentence(self, world: Path) -> None:
        tree, proposal = self._proposed(world, _sentence())

        with pytest.raises(ValueError, match="one choice"):
            subject_draft(tree, proposal, [])


class TestTheCommand:
    def test_it_writes_the_proposal_and_exits_0(self, world: Path) -> None:
        done = _run_cli(
            world, "propose", "--theme", "LIB", payload={"sentences": [_sentence()]}
        )

        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout)["written"] is True

    def test_a_violation_exits_3_and_writes_nothing(self, world: Path) -> None:
        sentence = _sentence()
        sentence["variants"][0]["statements"][0]["text"] = "期限切れは999件"

        done = _run_cli(
            world, "propose", "--theme", "LIB", payload={"sentences": [sentence]}
        )

        assert done.returncode == 3
        assert json.loads(done.stdout)["violations"]
        assert not proposal_path("LIB", world).exists()

    def test_a_payload_that_is_not_a_proposal_exits_1(self, world: Path) -> None:
        done = _run_cli(world, "propose", "--theme", "LIB", payload={"sentences": []})

        assert done.returncode == 1
        assert "tree_io:" in done.stderr

    def test_spoken_kept_as_a_list_exits_1_without_a_traceback(
        self, world: Path
    ) -> None:
        _answered(world)

        done = _run_cli(
            world,
            "propose",
            "--theme",
            "LIB",
            payload={
                "sentences": [_sentence(replaces="期限切れは152件")],
                "spoken_kept": [{"text": "取消除外後34.6%", "spoken": "x"}],
            },
        )

        assert done.returncode == 1
        assert done.stderr.startswith("tree_io: spoken_kept")
        assert "Traceback" not in done.stderr

    def test_a_journal_is_never_written(self, world: Path) -> None:
        before = design_journal.journal_events("LIB-H01", world)

        _run_cli(
            world, "propose", "--theme", "LIB", payload={"sentences": [_sentence()]}
        )

        assert design_journal.journal_events("LIB-H01", world) == before
