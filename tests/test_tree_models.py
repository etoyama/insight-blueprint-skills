"""Unit tests for the question tree models (Epic 18, Story 18.1).

The models hold every invariant one tree file can decide on its own. Checks
that need another file (does the linked design exist, does the cited event
exist) belong to tree_io and tree_check.
"""

from __future__ import annotations

import copy

import pytest
from pydantic import ValidationError
from ruamel.yaml import YAML

from insight_blueprint.models.analysis_stage import AnalysisStage
from insight_blueprint.models.tree import (
    NextCandidate,
    Progress,
    QuestionTree,
    StatementKind,
)
from insight_blueprint.validate import validate_tree
from tests._handover import handed_tree
from tests._tree_page import build

ROOT_QUESTION = "取り置き期限を延ばす試行をするか"


def tree_dict() -> dict:
    """The synthetic scenario (public library holds), right after framing."""
    return {
        "theme_id": "LIB",
        "root_revisions": [
            {
                "revision": 1,
                "question": ROOT_QUESTION,
                "aim": {
                    "kind": "business",
                    "decision_maker": "図書館員",
                    "decision": "取り置き期限を延ばす試行を始めるか",
                },
            }
        ],
        "nodes": [
            {"id": "LIB-Q01", "question": ROOT_QUESTION},
            {
                "id": "LIB-Q02",
                "question": "期限切れを一貫して数えられるか",
                "parent_question_id": "LIB-Q01",
                "contribution": "予約取消が混ざると、延長で改善しうる件数が変わる",
            },
        ],
        "decisions": [
            {
                "round": 0,
                "kind": "start",
                "node_id": "LIB-Q02",
                "reason": "取消が混ざると延長で改善しうる件数が変わるため",
            }
        ],
    }


def errors_of(data: dict) -> str:
    with pytest.raises(ValidationError) as exc:
        QuestionTree.model_validate(data)
    return str(exc.value)


class TestQuestionTree:
    def test_the_synthetic_scenario_is_valid(self) -> None:
        tree = QuestionTree.model_validate(tree_dict())
        assert tree.root().id == "LIB-Q01"
        assert tree.current_revision().revision == 1

    def test_theme_id_must_be_an_upper_case_identifier(self) -> None:
        data = tree_dict()
        data["theme_id"] = "lib"
        assert "theme_id" in errors_of(data)

    def test_a_tree_without_a_root_revision_is_rejected(self) -> None:
        data = tree_dict()
        data["root_revisions"] = []
        assert "root_revisions" in errors_of(data)

    def test_a_tree_without_a_root_question_is_rejected(self) -> None:
        data = tree_dict()
        data["nodes"] = [data["nodes"][1]]
        assert "exactly one root question" in errors_of(data)

    def test_a_second_root_question_is_rejected(self) -> None:
        data = tree_dict()
        data["nodes"].append({"id": "LIB-Q03", "question": "別の根"})
        assert "exactly one root question" in errors_of(data)

    def test_a_parent_outside_the_tree_is_rejected(self) -> None:
        data = tree_dict()
        data["nodes"][1]["parent_question_id"] = "LIB-Q09"
        assert "LIB-Q09" in errors_of(data)

    def test_a_cycle_of_parents_is_rejected(self) -> None:
        data = tree_dict()
        data["nodes"][1]["parent_question_id"] = "LIB-Q03"
        data["nodes"].append(
            {
                "id": "LIB-Q03",
                "question": "循環する論点",
                "parent_question_id": "LIB-Q02",
                "contribution": "循環",
            }
        )
        assert "cycle" in errors_of(data)

    def test_a_duplicated_node_id_is_rejected(self) -> None:
        data = tree_dict()
        data["nodes"].append(copy.deepcopy(data["nodes"][1]))
        assert "duplicated" in errors_of(data)

    def test_a_node_id_of_another_theme_is_rejected(self) -> None:
        data = tree_dict()
        data["nodes"][1]["id"] = "FP-Q02"
        assert "LIB-Q{nn}" in errors_of(data)

    def test_root_revisions_must_count_up_from_one(self) -> None:
        data = tree_dict()
        second = copy.deepcopy(data["root_revisions"][0])
        second |= {"revision": 3, "reason": "到達点が変わった"}
        data["root_revisions"].append(second)
        assert "count up from 1" in errors_of(data)

    def test_the_root_question_must_match_the_current_revision(self) -> None:
        data = tree_dict()
        data["nodes"][0]["question"] = "書き換えた主題"
        assert "current root revision" in errors_of(data)

    def test_an_unknown_field_is_rejected(self) -> None:
        data = tree_dict()
        data["nodes"][1]["status"] = "analyzed"
        assert "status" in errors_of(data)


class TestTreeDecision:
    def test_a_tree_without_decisions_is_valid(self) -> None:
        data = tree_dict()
        del data["decisions"]
        assert QuestionTree.model_validate(data).decisions == []

    def test_a_start_decision_keeps_its_node_and_reason(self) -> None:
        decision = QuestionTree.model_validate(tree_dict()).decisions[0]
        assert decision.node_id == "LIB-Q02"
        assert decision.reason == "取消が混ざると延長で改善しうる件数が変わるため"

    def test_a_decision_on_a_node_outside_the_tree_is_rejected(self) -> None:
        data = tree_dict()
        data["decisions"][0]["node_id"] = "LIB-Q09"
        assert "LIB-Q09" in errors_of(data)

    def test_a_start_decision_belongs_to_round_zero(self) -> None:
        data = tree_dict()
        data["decisions"][0]["round"] = 1
        assert "round 0" in errors_of(data)

    def test_a_decision_needs_a_reason(self) -> None:
        data = tree_dict()
        data["decisions"][0]["reason"] = ""
        assert "reason" in errors_of(data)

    def test_a_kind_outside_the_four_is_rejected(self) -> None:
        data = tree_dict()
        data["decisions"][0]["kind"] = "abandon"
        assert "kind" in errors_of(data)

    def test_the_first_decision_must_be_a_start(self) -> None:
        data = tree_dict()
        data["decisions"][0]["kind"] = "close"
        assert "first decision must be a start" in errors_of(data)

    def test_an_unknown_field_of_a_decision_is_rejected(self) -> None:
        data = tree_dict()
        data["decisions"][0]["status"] = "done"
        assert "status" in errors_of(data)

    def test_a_second_start_decision_is_rejected(self) -> None:
        data = tree_dict()
        data["decisions"].append({**data["decisions"][0], "node_id": "LIB-Q01"})
        assert "at most one start" in errors_of(data)

    def test_a_tree_without_decisions_dumps_no_decisions_key(self) -> None:
        data = tree_dict()
        del data["decisions"]
        dumped = QuestionTree.model_validate(data).model_dump(exclude_defaults=True)
        assert "decisions" not in dumped


def branching_tree(*decisions: dict) -> dict:
    """Q01 root; Q02 and Q04 under it; Q03 under Q02; decided to start at Q02."""
    data = tree_dict()
    data["nodes"] += [
        {
            "id": "LIB-Q03",
            "question": "通知は期限の何日前に届くか",
            "parent_question_id": "LIB-Q02",
            "contribution": "通知の遅れが期限切れに混ざる",
        },
        {
            "id": "LIB-Q04",
            "question": "取り置き待ちの人数は何人か",
            "parent_question_id": "LIB-Q01",
            "contribution": "延長で待ち時間が伸びる人数が決まる",
        },
    ]
    data["nodes"][1]["answers"] = [
        {
            "round": 1,
            "root_revision": 1,
            "statements": [
                {"kind": "claim", "text": "取消を除く", "cites": ["LIB-H01-E01"]}
            ],
        }
    ]
    data["decisions"] += list(decisions)
    return data


def decision(kind: str, node_id: str, round: int = 1) -> dict:
    return {"round": round, "kind": kind, "node_id": node_id, "reason": "理由"}


class TestDecisionKinds:
    def test_deepen_stays_on_the_node_or_goes_below_it(self) -> None:
        tree = QuestionTree.model_validate(
            branching_tree(decision("deepen", "LIB-Q02"), decision("deepen", "LIB-Q03"))
        )
        assert tree.decisions[-1].node_id == "LIB-Q03"

    def test_deepen_to_a_node_outside_the_branch_is_rejected(self) -> None:
        data = branching_tree(decision("deepen", "LIB-Q04"))
        assert "deepen goes to LIB-Q02 or below" in errors_of(data)

    def test_return_goes_to_a_node_outside_the_current_branch(self) -> None:
        tree = QuestionTree.model_validate(
            branching_tree(decision("return", "LIB-Q04"))
        )
        assert tree.decisions[-1].node_id == "LIB-Q04"

    def test_return_to_the_same_node_or_below_it_is_rejected(self) -> None:
        for target in ("LIB-Q02", "LIB-Q03"):
            data = branching_tree(decision("return", target))
            assert "return leaves LIB-Q02" in errors_of(data)

    def test_return_to_the_parent_is_outside_the_branch(self) -> None:
        tree = QuestionTree.model_validate(
            branching_tree(decision("return", "LIB-Q01"))
        )
        assert tree.decisions[-1].node_id == "LIB-Q01"

    def test_close_stops_at_the_node_it_was_investigating(self) -> None:
        tree = QuestionTree.model_validate(branching_tree(decision("close", "LIB-Q02")))
        assert tree.decisions[-1].node_id == "LIB-Q02"

    def test_close_on_another_node_is_rejected(self) -> None:
        data = branching_tree(decision("close", "LIB-Q04"))
        assert "close stops at LIB-Q02" in errors_of(data)

    def test_a_decision_round_cannot_pass_the_last_reflection_round(self) -> None:
        data = branching_tree(decision("deepen", "LIB-Q02", round=2))
        assert "past the last reflection round 1" in errors_of(data)

    def test_decision_rounds_never_decrease(self) -> None:
        data = branching_tree(
            decision("deepen", "LIB-Q02", round=1),
            decision("deepen", "LIB-Q02", round=0),
        )
        assert "rounds must not decrease" in errors_of(data)


def handed_over(kind: str, node_id: str, *with_node_ids: str) -> dict:
    return decision(kind, node_id) | {"with_node_ids": list(with_node_ids)}


class TestDecisionHandsOverSeveralQuestions:
    """US-1 AC 1, AC 4: a decision may name questions handed over with its own."""

    def test_a_decision_hands_over_no_other_question_by_default(self) -> None:
        tree = QuestionTree.model_validate(branching_tree())
        assert tree.decisions[0].with_node_ids == []
        assert tree.decisions[0].node_ids() == ["LIB-Q02"]

    def test_the_questions_of_a_decision_start_with_its_own(self) -> None:
        tree = QuestionTree.model_validate(
            branching_tree(handed_over("deepen", "LIB-Q03", "LIB-Q04"))
        )
        assert tree.decisions[-1].node_ids() == ["LIB-Q03", "LIB-Q04"]

    def test_a_question_handed_over_twice_is_rejected(self) -> None:
        data = branching_tree(handed_over("deepen", "LIB-Q03", "LIB-Q04", "LIB-Q04"))
        assert "with_node_ids: LIB-Q04 is named twice" in errors_of(data)

    def test_the_own_question_cannot_be_handed_over_again(self) -> None:
        data = branching_tree(handed_over("deepen", "LIB-Q03", "LIB-Q03"))
        assert "with_node_ids: LIB-Q03 is the node_id of the decision" in errors_of(
            data
        )

    def test_a_close_hands_over_nothing(self) -> None:
        data = branching_tree(handed_over("close", "LIB-Q02", "LIB-Q04"))
        assert "a close decision hands over no other question" in errors_of(data)

    def test_a_question_handed_over_must_be_in_the_tree(self) -> None:
        data = branching_tree(handed_over("deepen", "LIB-Q03", "LIB-Q09"))
        assert "decisions: node 'LIB-Q09' is not in the tree" in errors_of(data)

    def test_deepen_may_go_into_any_question_the_last_decision_named(self) -> None:
        tree = QuestionTree.model_validate(
            branching_tree(
                handed_over("deepen", "LIB-Q02", "LIB-Q04"),
                decision("deepen", "LIB-Q04"),
            )
        )
        assert tree.decisions[-1].node_id == "LIB-Q04"

    def test_deepen_outside_every_question_the_last_decision_named_is_rejected(
        self,
    ) -> None:
        data = branching_tree(
            handed_over("deepen", "LIB-Q03", "LIB-Q04"),
            decision("deepen", "LIB-Q02"),
        )
        assert "deepen goes to LIB-Q03, LIB-Q04 or below" in errors_of(data)

    def test_return_into_a_question_handed_over_is_rejected(self) -> None:
        data = branching_tree(
            handed_over("deepen", "LIB-Q02", "LIB-Q04"),
            decision("return", "LIB-Q04"),
        )
        assert "return leaves LIB-Q02, LIB-Q04" in errors_of(data)

    def test_return_outside_every_question_the_last_decision_named_passes(
        self,
    ) -> None:
        tree = QuestionTree.model_validate(
            branching_tree(
                handed_over("deepen", "LIB-Q03", "LIB-Q04"),
                decision("return", "LIB-Q01"),
            )
        )
        assert tree.decisions[-1].node_id == "LIB-Q01"

    def test_close_may_stop_at_any_question_the_last_decision_named(self) -> None:
        tree = QuestionTree.model_validate(
            branching_tree(
                handed_over("deepen", "LIB-Q02", "LIB-Q04"),
                decision("close", "LIB-Q04"),
            )
        )
        assert tree.decisions[-1].node_id == "LIB-Q04"

    def test_close_on_a_question_the_last_decision_did_not_name_is_rejected(
        self,
    ) -> None:
        data = branching_tree(
            handed_over("deepen", "LIB-Q03", "LIB-Q04"),
            decision("close", "LIB-Q02"),
        )
        assert "close stops at LIB-Q03, LIB-Q04" in errors_of(data)

    def test_a_saved_decision_without_questions_handed_over_dumps_as_it_was(
        self,
    ) -> None:
        data = tree_dict()
        dumped = QuestionTree.model_validate(data).model_dump(
            mode="json", exclude_none=True, exclude_defaults=True
        )
        assert dumped["decisions"] == data["decisions"]


class TestDecisionCites:
    """Epic 34, US-4 AC 1 (ADR-0058): a decision may cite the events behind its reason."""

    OLD_FORM = """
theme_id: LIB
root_revisions:
  - revision: 1
    question: 取り置き期限を延ばす試行をするか
    aim: {kind: business, decision_maker: 図書館員, decision: 取り置き期限を延ばす試行を始めるか}
nodes:
  - {id: LIB-Q01, question: 取り置き期限を延ばす試行をするか}
  - id: LIB-Q02
    question: 期限切れを一貫して数えられるか
    parent_question_id: LIB-Q01
    contribution: 予約取消が混ざると、延長で改善しうる件数が変わる
    design_ids: [LIB-H01]
    answers:
      - round: 1
        root_revision: 1
        statements:
          - {kind: claim, text: 取消を除いて比べられた, cites: [LIB-H01-E01]}
decisions:
  - {round: 0, kind: start, node_id: LIB-Q02, reason: 最初に数え方を確かめる}
  - {round: 1, kind: close, node_id: LIB-Q02, reason: 数え方は定まった}
"""

    def test_a_tree_saved_before_cites_existed_reads_with_no_cites(self) -> None:
        tree = QuestionTree.model_validate(YAML(typ="safe").load(self.OLD_FORM))
        assert [d.cites for d in tree.decisions] == [[], []]

    def test_a_decision_without_cites_is_written_as_it_was_before(self) -> None:
        loaded = YAML(typ="safe").load(self.OLD_FORM)
        dumped = QuestionTree.model_validate(loaded).model_dump(
            mode="json", exclude_none=True, exclude_defaults=True
        )
        assert dumped == loaded

    def test_a_decision_keeps_the_events_it_cites_in_order(self) -> None:
        cited = decision("deepen", "LIB-Q02") | {
            "cites": ["LIB-H02-E03", "LIB-H01-E01"]
        }
        tree = QuestionTree.model_validate(branching_tree(cited))
        assert tree.decisions[-1].cites == ["LIB-H02-E03", "LIB-H01-E01"]

    @pytest.mark.parametrize(
        "cite", ["LIB-H01", "OTHER-H01-E01", "../LIB-H01-E01", "LIB-Q02", ""]
    )
    def test_a_cite_that_is_not_an_event_of_the_theme_is_rejected(
        self, cite: str
    ) -> None:
        data = branching_tree(decision("deepen", "LIB-Q02") | {"cites": [cite]})
        assert "must be LIB-H{nn}-E{nn}" in errors_of(data)

    def test_a_decision_cites_an_event_once(self) -> None:
        twice = {"cites": ["LIB-H01-E01", "LIB-H01-E01"]}
        data = branching_tree(decision("deepen", "LIB-Q02") | twice)
        assert "cites the same event twice" in errors_of(data)

    def test_cites_are_a_list_never_one_string(self) -> None:
        data = branching_tree(decision("deepen", "LIB-Q02") | {"cites": "LIB-H01-E01"})
        assert "cites" in errors_of(data)


def deepened_later() -> QuestionTree:
    """branching_tree with LIB-Q05 put under LIB-Q02 after LIB-Q04 was written."""
    data = branching_tree()
    data["nodes"].append(
        {
            "id": "LIB-Q05",
            "question": "取消の理由に偏りはあるか",
            "parent_question_id": "LIB-Q02",
            "contribution": "偏りがあれば、取消を除く根拠が変わる",
        }
    )
    return QuestionTree.model_validate(data)


class TestTheShapeOfATree:
    def test_only_the_node_without_a_parent_is_the_root(self) -> None:
        tree = deepened_later()
        assert [n.id for n in tree.nodes if n.is_root] == ["LIB-Q01"]

    def test_the_children_of_a_node_come_in_the_order_the_tree_holds_them(
        self,
    ) -> None:
        tree = deepened_later()
        assert [n.id for n in tree.children("LIB-Q02")] == ["LIB-Q03", "LIB-Q05"]
        assert tree.children("LIB-Q04") == []

    def test_a_walk_lists_each_node_before_its_children_depth_first(self) -> None:
        assert [n.id for n in deepened_later().walk()] == [
            "LIB-Q01",
            "LIB-Q02",
            "LIB-Q03",
            "LIB-Q05",
            "LIB-Q04",
        ]

    def test_the_ancestors_of_a_node_come_nearest_first(self) -> None:
        tree = deepened_later()
        assert [n.id for n in tree.ancestors("LIB-Q05")] == ["LIB-Q02", "LIB-Q01"]
        assert tree.ancestors("LIB-Q01") == []


class TestUntouchedNodes:
    def test_a_node_with_no_design_below_it_is_a_next_candidate(self) -> None:
        data = branching_tree()
        data["nodes"][2]["design_ids"] = ["LIB-H01"]
        tree = QuestionTree.model_validate(data)
        assert [n.id for n in tree.untouched_nodes()] == ["LIB-Q04"]

    def test_a_node_whose_descendant_has_a_design_is_touched(self) -> None:
        data = branching_tree()
        data["nodes"][2]["design_ids"] = ["LIB-H01"]
        ids = [n.id for n in QuestionTree.model_validate(data).untouched_nodes()]
        assert "LIB-Q02" not in ids and "LIB-Q01" not in ids

    def test_the_root_is_never_a_candidate(self) -> None:
        tree = QuestionTree.model_validate(tree_dict())
        assert [n.id for n in tree.untouched_nodes()] == ["LIB-Q02"]

    def test_untouched_nodes_come_in_tree_order(self) -> None:
        tree = QuestionTree.model_validate(branching_tree())
        assert [n.id for n in tree.untouched_nodes()] == [
            "LIB-Q02",
            "LIB-Q03",
            "LIB-Q04",
        ]


class TestNextCandidate:
    ASK = "予約取消は、窓口でどれくらい起きますか"

    def test_an_ask_alone_is_a_valid_note(self) -> None:
        assert NextCandidate(ask=self.ASK).answer == ""

    def test_known_alone_is_a_valid_note(self) -> None:
        assert NextCandidate(known="カタログに取消フラグがある").ask == ""

    def test_a_note_with_nothing_in_it_is_rejected(self) -> None:
        with pytest.raises(ValidationError, match="at least one of"):
            NextCandidate()

    def test_changes_if_needs_the_ask(self) -> None:
        with pytest.raises(ValidationError, match="changes_if needs the ask"):
            NextCandidate(known="x", changes_if="延長の可否")

    def test_an_answer_needs_who_and_when(self) -> None:
        with pytest.raises(ValidationError, match="set together"):
            NextCandidate(ask=self.ASK, answer="月に十数件")

    def test_who_and_when_without_an_answer_are_rejected(self) -> None:
        with pytest.raises(ValidationError, match="set together"):
            NextCandidate(ask=self.ASK, answered_by="窓口の職員")

    def test_an_answer_needs_the_ask_it_answers(self) -> None:
        with pytest.raises(ValidationError, match="answer needs the ask"):
            NextCandidate(
                known="x",
                answer="月に十数件",
                answered_by="窓口の職員",
                answered_at="2026-11-21",
            )

    def test_a_heard_answer_keeps_who_and_the_date(self) -> None:
        note = NextCandidate(
            ask=self.ASK,
            answer="月に十数件",
            answered_by="窓口の職員",
            answered_at="2026-11-21",
        )
        assert (note.answered_by, note.answered_at.isoformat()) == (
            "窓口の職員",
            "2026-11-21",
        )

    def test_a_node_keeps_its_note_through_a_dump_and_a_load(self) -> None:
        data = tree_dict()
        data["nodes"][1]["next_candidate"] = {
            "ask": self.ASK,
            "answer": "月に十数件",
            "answered_by": "窓口の職員",
            "answered_at": "2026-11-21",
        }
        tree = QuestionTree.model_validate(data)
        dumped = tree.model_dump(mode="json", exclude_none=True, exclude_defaults=True)
        assert QuestionTree.model_validate(dumped) == tree
        assert dumped["nodes"][1]["next_candidate"]["answered_at"] == "2026-11-21"


def statement(**overrides: object) -> dict:
    return {
        "kind": "claim",
        "text": "状態の履歴から取消を除き、期限を迎えた予約同士を比べられた",
        "cites": ["LIB-H01-E01"],
    } | overrides


def answer(**overrides: object) -> dict:
    return {"round": 1, "root_revision": 1, "statements": [statement()]} | overrides


def tree_with_answers(*answers: dict) -> dict:
    data = tree_dict()
    data["nodes"][1]["answers"] = list(answers)
    return data


class TestAnswer:
    def test_a_node_with_a_cited_answer_is_valid(self) -> None:
        tree = QuestionTree.model_validate(tree_with_answers(answer()))
        stated = tree.nodes[1].answers[0].statements[0]
        assert stated.kind is StatementKind.claim
        assert stated.cites == ["LIB-H01-E01"]

    def test_a_tree_without_answers_dumps_no_answers_key(self) -> None:
        dumped = QuestionTree.model_validate(tree_dict()).model_dump(
            exclude_defaults=True
        )
        assert "answers" not in dumped["nodes"][1]

    def test_the_shape_in_the_design_doc_is_valid(self) -> None:
        text = """
theme_id: LIB
root_revisions:
  - revision: 1
    question: 取り置き期限を延ばす試行をするか
    aim: {kind: business, decision_maker: 図書館員, decision: 取り置き期限を延ばす試行を始めるか}
nodes:
  - {id: LIB-Q01, question: 取り置き期限を延ばす試行をするか}
  - id: LIB-Q02
    question: 期限切れを一貫して数えられるか
    parent_question_id: LIB-Q01
    contribution: 予約取消が混ざると、延長で改善しうる件数が変わる
    design_ids: [LIB-H01]
    answers:
      - round: 1
        root_revision: 1
        statements:
          - {kind: claim, text: 状態の履歴から取消を除き、期限を迎えた予約同士を比べられた, cites: [LIB-H01-E01]}
decisions:
  - {round: 0, kind: start, node_id: LIB-Q02, reason: 取消が混ざると延長で改善しうる件数が変わるため}
"""
        assert validate_tree(YAML(typ="safe").load(text)) == []

    @pytest.mark.parametrize("kind", ["undetermined", "weakening"])
    def test_a_statement_can_say_it_is_undetermined_or_weakening(
        self, kind: str
    ) -> None:
        data = tree_with_answers(answer(statements=[statement(kind=kind)]))
        assert validate_tree(data) == []

    def test_a_statement_kind_outside_the_three_is_rejected(self) -> None:
        data = tree_with_answers(answer(statements=[statement(kind="guess")]))
        assert "kind" in errors_of(data)

    def test_a_statement_without_a_cite_is_rejected(self) -> None:
        data = tree_with_answers(answer(statements=[statement(cites=[])]))
        assert "cites" in errors_of(data)

    def test_a_cite_that_is_not_an_event_id_is_rejected(self) -> None:
        data = tree_with_answers(answer(statements=[statement(cites=["LIB-H01"])]))
        assert "LIB-H01" in errors_of(data)

    def test_a_cite_of_another_theme_is_rejected(self) -> None:
        data = tree_with_answers(answer(statements=[statement(cites=["FP-H01-E01"])]))
        assert "FP-H01-E01" in errors_of(data)

    def test_a_statement_needs_text(self) -> None:
        data = tree_with_answers(answer(statements=[statement(text="")]))
        assert "text" in errors_of(data)

    def test_an_answer_needs_a_statement(self) -> None:
        assert "statements" in errors_of(tree_with_answers(answer(statements=[])))

    @pytest.mark.parametrize("field", ["round", "root_revision"])
    def test_round_and_root_revision_start_at_one(self, field: str) -> None:
        assert field in errors_of(tree_with_answers(answer(**{field: 0})))

    def test_rounds_increase_within_a_node(self) -> None:
        data = tree_with_answers(answer(round=1), answer(round=2))
        assert validate_tree(data) == []

    def test_a_round_that_does_not_increase_is_rejected(self) -> None:
        data = tree_with_answers(answer(round=2), answer(round=2))
        assert "round" in errors_of(data)

    def test_an_answer_to_a_root_revision_that_does_not_exist_yet_is_rejected(
        self,
    ) -> None:
        data = tree_with_answers(answer(root_revision=2))
        assert "root_revision" in errors_of(data)

    def test_an_answer_to_an_earlier_root_revision_is_valid(self) -> None:
        data = tree_with_answers(answer(root_revision=1))
        second = copy.deepcopy(data["root_revisions"][0])
        second |= {"revision": 2, "question": "延長の対象を絞るか", "reason": "x"}
        data["root_revisions"].append(second)
        data["nodes"][0]["question"] = "延長の対象を絞るか"
        assert validate_tree(data) == []

    def test_an_unknown_field_of_an_answer_is_rejected(self) -> None:
        data = tree_with_answers(answer(confidence="high"))
        assert "confidence" in errors_of(data)


class TestCurrentRound:
    def test_it_is_0_while_no_node_has_an_answer(self) -> None:
        assert QuestionTree.model_validate(tree_dict()).current_round() == 0

    def test_it_is_the_highest_round_across_the_nodes(self) -> None:
        data = tree_with_answers(answer(round=1), answer(round=3))
        data["nodes"][0]["answers"] = [answer(round=2)]
        assert QuestionTree.model_validate(data).current_round() == 3


class TestRootRevision:
    def test_a_later_revision_needs_a_reason(self) -> None:
        data = tree_dict()
        second = copy.deepcopy(data["root_revisions"][0])
        second["revision"] = 2
        data["root_revisions"].append(second)
        assert "reason" in errors_of(data)

    def test_a_later_revision_with_a_reason_becomes_the_current_one(self) -> None:
        data = tree_dict()
        second = copy.deepcopy(data["root_revisions"][0])
        second |= {"revision": 2, "question": "延長の対象を絞るか", "reason": "x"}
        data["root_revisions"].append(second)
        data["nodes"][0]["question"] = "延長の対象を絞るか"
        assert QuestionTree.model_validate(data).current_revision().revision == 2


class TestAim:
    def test_a_business_aim_needs_who_decides_what(self) -> None:
        data = tree_dict()
        del data["root_revisions"][0]["aim"]["decision"]
        assert "decision_maker and decision" in errors_of(data)

    def test_a_research_aim_needs_the_audience_and_the_claim_scope(self) -> None:
        data = tree_dict()
        data["root_revisions"][0]["aim"] = {"kind": "research", "audience": "司書"}
        assert "audience and claim_scope" in errors_of(data)

    def test_a_research_aim_with_both_is_valid(self) -> None:
        data = tree_dict()
        data["root_revisions"][0]["aim"] = {
            "kind": "research",
            "audience": "図書館情報学の研究者",
            "claim_scope": "公共図書館1館の予約本",
        }
        QuestionTree.model_validate(data)


class TestQuestionNode:
    def test_a_child_needs_a_contribution(self) -> None:
        data = tree_dict()
        del data["nodes"][1]["contribution"]
        assert "contribution" in errors_of(data)

    def test_an_origin_must_look_like_a_journal_event_id(self) -> None:
        data = tree_dict()
        data["nodes"][1]["origin_event_id"] = "LIB-H02"
        assert "origin_event_id" in errors_of(data)

    def test_a_promoted_node_keeps_its_origin(self) -> None:
        data = tree_dict()
        data["nodes"][1]["origin_event_id"] = "LIB-H02-E03"
        tree = QuestionTree.model_validate(data)
        assert tree.nodes[1].origin_event_id == "LIB-H02-E03"

    def test_one_design_can_be_linked_to_several_nodes(self) -> None:
        data = tree_dict()
        data["nodes"][0]["design_ids"] = ["LIB-H01"]
        data["nodes"][1]["design_ids"] = ["LIB-H01"]
        QuestionTree.model_validate(data)

    @pytest.mark.parametrize("design_id", ["FP-H01", "../../etc/passwd", "LIB-Q01"])
    def test_a_linked_design_must_be_a_design_id_of_the_theme(
        self, design_id: str
    ) -> None:
        data = tree_dict()
        data["nodes"][1]["design_ids"] = [design_id]
        assert "LIB-H{nn}" in errors_of(data)

    def test_an_origin_in_another_theme_is_rejected(self) -> None:
        data = tree_dict()
        data["nodes"][1]["origin_event_id"] = "FP-H01-E01"
        assert "LIB-H{nn}-E{nn}" in errors_of(data)

    def test_the_same_design_twice_on_one_node_is_rejected(self) -> None:
        data = tree_dict()
        data["nodes"][1]["design_ids"] = ["LIB-H01", "LIB-H01"]
        assert "design_ids" in errors_of(data)


class TestProgress:
    """US-3 AC 4: progress is folded from the stages of the linked designs, never stored."""

    def test_no_design_means_not_started(self) -> None:
        assert Progress.of([]) is Progress.not_started

    @pytest.mark.parametrize(
        "stage",
        [
            AnalysisStage.before_run,
            AnalysisStage.running,
            AnalysisStage.awaiting_confirmation,
            AnalysisStage.awaiting_reflection,
        ],
    )
    def test_one_unfinished_analysis_means_investigating(
        self, stage: AnalysisStage
    ) -> None:
        assert Progress.of([AnalysisStage.finished, stage]) is Progress.investigating

    def test_only_finished_analyses_mean_analyzed(self) -> None:
        stages = [AnalysisStage.finished, AnalysisStage.finished]
        assert Progress.of(stages) is Progress.analyzed

    def test_only_stopped_analyses_mean_stopped(self) -> None:
        stages = [AnalysisStage.stopped, AnalysisStage.stopped]
        assert Progress.of(stages) is Progress.stopped

    def test_a_stopped_analysis_is_not_counted_beside_a_finished_one(self) -> None:
        stages = [AnalysisStage.stopped, AnalysisStage.finished]
        assert Progress.of(stages) is Progress.analyzed

    def test_a_stopped_analysis_is_not_counted_beside_a_running_one(self) -> None:
        stages = [AnalysisStage.stopped, AnalysisStage.running]
        assert Progress.of(stages) is Progress.investigating

    def test_a_question_with_no_design_on_it_or_below_it_is_not_started(
        self,
    ) -> None:
        # LIB-Q02 has LIB-Q03 under it, and neither links a design (ADR-0057).
        tree = QuestionTree.model_validate(branching_tree())
        progress = tree.progress({})
        assert progress["LIB-Q02"] is Progress.not_started
        assert progress["LIB-Q03"] is Progress.not_started
        assert progress["LIB-Q01"] is Progress.not_started

    def test_a_question_with_a_design_only_below_it_has_no_progress_word(
        self,
    ) -> None:
        data = branching_tree()
        data["nodes"][2]["design_ids"] = ["LIB-H01"]
        tree = QuestionTree.model_validate(data)
        progress = tree.progress({"LIB-H01": AnalysisStage.running})
        assert progress == {
            "LIB-Q03": Progress.investigating,
            "LIB-Q04": Progress.not_started,
        }

    def test_a_question_with_a_design_of_its_own_keeps_its_word(self) -> None:
        data = branching_tree()
        data["nodes"][1]["design_ids"] = ["LIB-H01"]
        data["nodes"][2]["design_ids"] = ["LIB-H02"]
        tree = QuestionTree.model_validate(data)
        progress = tree.progress(
            {"LIB-H01": AnalysisStage.finished, "LIB-H02": AnalysisStage.running}
        )
        assert progress["LIB-Q02"] is Progress.analyzed

    def test_the_progress_below_counts_every_depth_but_a_question_without_a_word(
        self,
    ) -> None:
        data = branching_tree()
        data["nodes"][2]["design_ids"] = ["LIB-H01"]
        tree = QuestionTree.model_validate(data)
        below = tree.progress_below(tree.progress({"LIB-H01": AnalysisStage.running}))
        assert below["LIB-Q01"] == {
            Progress.investigating: 1,
            Progress.not_started: 1,
        }
        assert below["LIB-Q02"] == {Progress.investigating: 1}
        assert below["LIB-Q04"] == {}

    def test_progress_is_not_a_field_of_the_tree(self) -> None:
        data = tree_dict()
        data["nodes"][1]["progress"] = "analyzed"
        assert "progress" in errors_of(data)


class TestValidateTree:
    """validate.py is the one place the hook and tree_io ask about the shape."""

    def test_a_valid_tree_has_no_errors(self) -> None:
        assert validate_tree(tree_dict()) == []

    def test_errors_come_back_as_readable_lines(self) -> None:
        data = tree_dict()
        del data["nodes"][1]["contribution"]
        errors = validate_tree(data)
        assert len(errors) == 1
        assert "contribution" in errors[0]

    def _with_second_revision(self) -> dict:
        data = tree_dict()
        second = copy.deepcopy(data["root_revisions"][0])
        second |= {"revision": 2, "question": "延長の対象を絞るか", "reason": "x"}
        data["root_revisions"].append(second)
        data["nodes"][0]["question"] = "延長の対象を絞るか"
        return data

    def test_appending_a_root_revision_is_allowed(self) -> None:
        assert validate_tree(self._with_second_revision(), current=tree_dict()) == []

    def test_rewording_the_current_root_revision_is_allowed(self) -> None:
        new = self._with_second_revision()
        new["root_revisions"][1]["question"] = new["nodes"][0]["question"] = "絞るか"
        assert validate_tree(new, current=self._with_second_revision()) == []

    def test_dropping_a_root_revision_is_an_error(self) -> None:
        errors = validate_tree(tree_dict(), current=self._with_second_revision())
        assert errors == ["root_revisions: a root revision cannot be removed (2 -> 1)"]

    def test_rewriting_an_earlier_root_revision_is_an_error(self) -> None:
        new = self._with_second_revision()
        new["root_revisions"][0]["question"] = "書き換えた過去の問い"
        errors = validate_tree(new, current=self._with_second_revision())
        assert errors == ["root_revisions: revision 1 is history and cannot change"]

    def test_rewriting_the_current_revision_while_appending_is_an_error(self) -> None:
        new = self._with_second_revision()
        new["root_revisions"][0]["question"] = "書き換えた過去の問い"
        errors = validate_tree(new, current=tree_dict())
        assert errors == ["root_revisions: revision 1 is history and cannot change"]

    def _without_decisions(self) -> dict:
        data = tree_dict()
        del data["decisions"]
        return data

    def test_appending_a_decision_is_allowed(self) -> None:
        assert validate_tree(tree_dict(), current=self._without_decisions()) == []

    def test_dropping_every_decision_is_an_error(self) -> None:
        errors = validate_tree(self._without_decisions(), current=tree_dict())
        assert errors == ["decisions: a decision cannot be removed (1 -> 0)"]

    def test_rewriting_a_decision_is_an_error(self) -> None:
        new = tree_dict()
        new["decisions"][0]["reason"] = "後から書き換えた理由"
        errors = validate_tree(new, current=tree_dict())
        assert errors == ["decisions: decision 1 is history and cannot change"]

    def _answered(self, *rounds: int) -> dict:
        return tree_with_answers(*(answer(round=r) for r in rounds))

    def test_appending_an_answer_is_allowed(self) -> None:
        assert validate_tree(self._answered(1, 2), current=self._answered(1)) == []

    def test_adding_the_first_answer_to_a_node_is_allowed(self) -> None:
        assert validate_tree(self._answered(1), current=tree_dict()) == []

    def test_dropping_an_answer_is_an_error(self) -> None:
        errors = validate_tree(tree_dict(), current=self._answered(1))
        assert errors == ["LIB-Q02.answers: an answer cannot be removed (1 -> 0)"]

    def test_dropping_a_node_that_had_answers_is_an_error(self) -> None:
        new = self._without_decisions()
        del new["nodes"][1]
        on_disk = self._answered(1)
        del on_disk["decisions"]
        errors = validate_tree(new, current=on_disk)
        assert errors == ["LIB-Q02.answers: an answer cannot be removed (1 -> 0)"]

    def test_rewriting_an_answer_is_an_error(self) -> None:
        new = self._answered(1)
        new["nodes"][1]["answers"][0]["statements"][0]["text"] = "書き換えた"
        errors = validate_tree(new, current=self._answered(1))
        assert errors == [
            "LIB-Q02.answers: the answer of round 1 is history and cannot change"
        ]

    def test_rewriting_an_answer_while_appending_is_an_error(self) -> None:
        new = self._answered(1, 2)
        new["nodes"][1]["answers"][0]["statements"][0]["kind"] = "weakening"
        errors = validate_tree(new, current=self._answered(1))
        assert errors == [
            "LIB-Q02.answers: the answer of round 1 is history and cannot change"
        ]

    def test_a_rewritten_answer_is_named_by_its_round_not_its_position(self) -> None:
        new = self._answered(1, 3)
        new["nodes"][1]["answers"][1]["statements"][0]["text"] = "書き換えた"
        errors = validate_tree(new, current=self._answered(1, 3))
        assert errors == [
            "LIB-Q02.answers: the answer of round 3 is history and cannot change"
        ]

    def test_a_broken_file_on_disk_does_not_block_its_repair(self) -> None:
        assert validate_tree(tree_dict(), current={"theme_id": "LIB"}) == []

    def test_a_theme_id_that_differs_from_the_file_name_is_an_error(self) -> None:
        errors = validate_tree(tree_dict(), expected_theme_id="FP")
        assert errors == ["theme_id: 'LIB' does not match the file name (FP_tree.yaml)"]


class TestDesignsNamedByADecision:
    """The designs a decision hands over: one rule for the walk and the check before a hand-over."""

    def test_they_are_those_on_every_question_it_names_in_its_order(self) -> None:
        tree = build(handed_tree())

        assert tree.designs_named_by(tree.decisions[-1]) == ["LIB-H05", "LIB-H06"]

    def test_a_design_on_two_named_questions_is_named_once(self) -> None:
        raw = handed_tree()
        raw["nodes"][4]["design_ids"] = ["LIB-H05", "LIB-H06"]
        tree = build(raw)

        assert tree.designs_named_by(tree.decisions[-1]) == ["LIB-H05", "LIB-H06"]

    def test_a_design_on_a_question_it_does_not_name_is_left_out(self) -> None:
        raw = handed_tree()
        raw["nodes"][1]["design_ids"] = ["LIB-H01"]
        tree = build(raw)

        assert "LIB-H01" not in tree.designs_named_by(tree.decisions[-1])


class TestTheAnalystsView:
    """A statement can be marked as the analyst's own words (ADR-0068)."""

    def test_a_statement_is_not_the_analysts_view_unless_marked(self) -> None:
        tree = QuestionTree.model_validate(tree_with_answers(answer()))

        assert tree.nodes[1].answers[0].statements[0].analyst_view is False

    def test_a_marked_statement_keeps_the_mark(self) -> None:
        marked = answer(statements=[statement(analyst_view=True)])

        tree = QuestionTree.model_validate(tree_with_answers(marked))

        assert tree.nodes[1].answers[0].statements[0].analyst_view is True

    def test_an_unmarked_statement_dumps_no_mark(self) -> None:
        both = answer(statements=[statement(), statement(analyst_view=True)])

        dumped = QuestionTree.model_validate(tree_with_answers(both)).model_dump(
            exclude_defaults=True
        )

        plain, marked = dumped["nodes"][1]["answers"][0]["statements"]
        assert "analyst_view" not in plain
        assert marked["analyst_view"] is True

    def test_a_marked_statement_needs_a_cite_like_any_other(self) -> None:
        uncited = answer(statements=[statement(analyst_view=True, cites=[])])

        with pytest.raises(ValidationError, match="cites"):
            QuestionTree.model_validate(tree_with_answers(uncited))

    def test_the_mark_is_true_or_false_and_nothing_else(self) -> None:
        named = answer(statements=[statement(analyst_view="analyst")])

        with pytest.raises(ValidationError, match="analyst_view"):
            QuestionTree.model_validate(tree_with_answers(named))


class TestTheQuestionsAClosedWalkHeld:
    """Epic 37, US-6: a close names one question, and the walk it closes may hold more."""

    HANDED = decision("return", "LIB-Q04") | {"with_node_ids": ["LIB-Q03"]}

    def test_a_close_stops_the_questions_handed_over_with_its_own(self) -> None:
        tree = build(branching_tree(self.HANDED, decision("close", "LIB-Q04")))

        assert tree.closed_with(tree.decisions[-1]) == ["LIB-Q03"]

    def test_a_close_at_a_question_handed_over_stops_the_first_one_too(self) -> None:
        tree = build(branching_tree(self.HANDED, decision("close", "LIB-Q03")))

        assert tree.closed_with(tree.decisions[-1]) == ["LIB-Q04"]

    def test_a_close_of_a_walk_of_one_question_stops_no_other(self) -> None:
        tree = build(branching_tree(decision("close", "LIB-Q02")))

        assert tree.closed_with(tree.decisions[-1]) == []

    def test_a_close_said_again_still_names_the_walk_the_first_one_stopped(
        self,
    ) -> None:
        # Review: the model takes a close after a close at the same question.
        again = decision("close", "LIB-Q04")
        tree = build(branching_tree(self.HANDED, decision("close", "LIB-Q04"), again))

        assert tree.closed_with(tree.decisions[-1]) == ["LIB-Q03"]

    def test_a_decision_the_tree_does_not_hold_is_refused(self) -> None:
        tree = build(branching_tree(self.HANDED, decision("close", "LIB-Q04")))

        with pytest.raises(ValueError, match="not a decision of this tree"):
            tree.closed_with(tree.decisions[-1].model_copy())

    def test_a_decision_that_is_no_close_stops_none(self) -> None:
        tree = build(branching_tree(self.HANDED))

        assert tree.closed_with(tree.decisions[-1]) == []


def tree_with_root_answers(*answers: dict) -> dict:
    data = tree_dict()
    data["nodes"][0]["answers"] = list(answers)
    return data


class TestTheStrengthOfAStatement:
    """Epic 38, US-2 AC 1: only a claim of the subject holds a strength (ADR-0079)."""

    @pytest.mark.parametrize("strength", ["stated", "suggested"])
    def test_a_claim_of_the_subject_keeps_the_strength_it_was_given(
        self, strength: str
    ) -> None:
        marked = answer(statements=[statement(strength=strength)])

        tree = QuestionTree.model_validate(tree_with_root_answers(marked))

        assert tree.root().answers[0].statements[0].strength == strength

    def test_a_statement_holds_no_strength_unless_given_one(self) -> None:
        tree = QuestionTree.model_validate(tree_with_root_answers(answer()))

        assert tree.root().answers[0].statements[0].strength is None

    def test_a_statement_without_a_strength_is_written_back_without_the_key(
        self,
    ) -> None:
        both = answer(statements=[statement(), statement(strength="suggested")])

        dumped = QuestionTree.model_validate(tree_with_root_answers(both)).model_dump(
            mode="json", exclude_none=True, exclude_defaults=True
        )

        plain, marked = dumped["nodes"][0]["answers"][0]["statements"]
        assert "strength" not in plain
        assert marked["strength"] == "suggested"

    @pytest.mark.parametrize("kind", ["undetermined", "weakening"])
    def test_a_statement_that_is_not_a_claim_holds_no_strength(self, kind: str) -> None:
        marked = answer(statements=[statement(kind=kind, strength="suggested")])

        with pytest.raises(ValidationError, match="strength"):
            QuestionTree.model_validate(tree_with_root_answers(marked))

    def test_a_statement_below_the_subject_holds_no_strength(self) -> None:
        marked = answer(statements=[statement(strength="stated")])

        with pytest.raises(ValidationError, match="strength"):
            QuestionTree.model_validate(tree_with_answers(marked))

    def test_an_earlier_answer_below_the_subject_holds_no_strength_either(
        self,
    ) -> None:
        marked = answer(statements=[statement(strength="stated")])

        with pytest.raises(ValidationError, match="strength"):
            QuestionTree.model_validate(tree_with_answers(marked, answer(round=2)))

    def test_cannot_say_yet_is_not_a_strength(self) -> None:
        marked = answer(statements=[statement(strength="undetermined")])

        with pytest.raises(ValidationError, match="strength"):
            QuestionTree.model_validate(tree_with_root_answers(marked))


class TestTheMarkOfADelegatedJudgment:
    """Epic 39 US-4 AC 1: a statement and a decision name the judgment they came from (ADR-0086 5)."""

    def test_a_statement_of_the_subject_keeps_the_judgment_it_names(self) -> None:
        marked = answer(statements=[statement(delegated="LIB-J01")])

        tree = QuestionTree.model_validate(tree_with_root_answers(marked))

        assert tree.root().answers[0].statements[0].delegated == "LIB-J01"

    def test_a_decision_keeps_the_judgment_it_names(self) -> None:
        data = tree_dict()
        data["decisions"][0]["delegated"] = "LIB-J02"

        assert QuestionTree.model_validate(data).decisions[0].delegated == "LIB-J02"

    def test_a_record_without_a_mark_is_written_back_without_the_key(self) -> None:
        data = tree_with_root_answers(
            answer(statements=[statement(), statement(delegated="LIB-J01")])
        )

        dumped = QuestionTree.model_validate(data).model_dump(
            mode="json", exclude_none=True, exclude_defaults=True
        )

        plain, marked = dumped["nodes"][0]["answers"][0]["statements"]
        assert "delegated" not in plain
        assert marked["delegated"] == "LIB-J01"
        assert "delegated" not in dumped["decisions"][0]

    def test_the_marks_are_the_statements_of_every_round_then_the_decisions(
        self,
    ) -> None:
        data = tree_with_root_answers(
            answer(statements=[statement(), statement(delegated="LIB-J01")]),
            answer(round=2, statements=[statement(delegated="LIB-J03")]),
        )
        data["decisions"][0]["delegated"] = "LIB-J02"
        tree = QuestionTree.model_validate(data)

        assert list(tree.marks()) == [
            ("LIB-Q01 round 1 statement 2", "LIB-J01", None),
            ("LIB-Q01 round 2 statement 1", "LIB-J03", None),
            ("decision 1", "LIB-J02", tree.decisions[0]),
        ]

    def test_a_tree_without_a_mark_holds_none(self) -> None:
        assert list(QuestionTree.model_validate(tree_dict()).marks()) == []

    @pytest.mark.parametrize("judgment_id", ["GYM-J01", "LIB-J1", "LIB-H01", "", "J01"])
    def test_a_statement_names_a_judgment_of_its_theme(self, judgment_id: str) -> None:
        marked = answer(statements=[statement(delegated=judgment_id)])

        with pytest.raises(ValidationError, match="delegated"):
            QuestionTree.model_validate(tree_with_root_answers(marked))

    @pytest.mark.parametrize("judgment_id", ["GYM-J01", "LIB-J1", ""])
    def test_a_decision_names_a_judgment_of_its_theme(self, judgment_id: str) -> None:
        data = tree_dict()
        data["decisions"][0]["delegated"] = judgment_id

        with pytest.raises(ValidationError, match="delegated"):
            QuestionTree.model_validate(data)

    def test_a_statement_below_the_subject_holds_no_mark(self) -> None:
        marked = answer(statements=[statement(delegated="LIB-J01")])

        with pytest.raises(ValidationError, match="delegated"):
            QuestionTree.model_validate(tree_with_answers(marked))

    @pytest.mark.parametrize("kind", ["claim", "undetermined", "weakening"])
    def test_a_statement_of_any_kind_may_hold_the_mark(self, kind: str) -> None:
        # A chosen variant writes a claim with its weakening, or an undetermined one.
        marked = answer(statements=[statement(kind=kind, delegated="LIB-J01")])

        QuestionTree.model_validate(tree_with_root_answers(marked))
