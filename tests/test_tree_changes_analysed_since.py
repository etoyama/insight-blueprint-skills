"""Tests for ``tree_changes.analysed_since`` (Epic 38, Story 38.8, US-7 AC 3).

A statement of the subject left undetermined is raised once the question it
names is analysed: the question event it cites names another node, or is the
origin of one. Synthetic data only (public-library holds, theme LIB).
"""

from __future__ import annotations

import copy

from insight_blueprint.models.tree import QuestionTree
from insight_blueprint.validate import validate_tree_schema
from skills._shared.tree_changes import analysed_since

AIM = {
    "kind": "business",
    "decision_maker": "図書館員",
    "decision": "取り置き期限を延ばす試行を始めるか",
}
ASKED = "LIB-H01-E02"  # a question event of the design of LIB-Q02
OPEN = "取消を除くと何件かは、まだ決められない"


def said(kind: str, text: str, *cites: str) -> dict:
    return {"kind": kind, "text": text, "cites": list(cites)}


def tree_of(*statements: dict, origin: str | None = None) -> QuestionTree:
    """A tree whose root answered with *statements*; LIB-Q03 and LIB-Q10 hang below it."""

    def node(node_id: str, design_id: str, **more: object) -> dict:
        return {
            "id": node_id,
            "question": f"{node_id} の問い",
            "parent_question_id": "LIB-Q01",
            "contribution": "件数が変わる",
            "design_ids": [design_id],
        } | more

    return validate_tree_schema(
        copy.deepcopy(
            {
                "theme_id": "LIB",
                "root_revisions": [
                    {"revision": 1, "question": "試行をするか", "aim": AIM}
                ],
                "nodes": [
                    {
                        "id": "LIB-Q01",
                        "question": "試行をするか",
                        "answers": [
                            {
                                "round": 1,
                                "root_revision": 1,
                                "statements": list(statements),
                            }
                        ]
                        if statements
                        else [],
                    },
                    node("LIB-Q02", "LIB-H01"),
                    node(
                        "LIB-Q03",
                        "LIB-H02",
                        **({"origin_event_id": origin} if origin else {}),
                    ),
                    node("LIB-Q10", "LIB-H03"),
                ],
            }
        )
    )


def raised(tree: QuestionTree, content: str, *analysed: str) -> list[tuple]:
    found = analysed_since(tree, {ASKED: content}, set(analysed))
    return [(r.statement.text, list(r.node_ids)) for r in found]


class TestAStatementThatNamesAnAnalysedQuestion:
    def test_the_question_it_cites_names_a_node_that_is_analysed(self) -> None:
        tree = tree_of(said("undetermined", OPEN, ASKED))

        assert raised(tree, "取消の件数は LIB-Q03 で数える", "LIB-Q03") == [
            (OPEN, ["LIB-Q03"])
        ]

    def test_the_question_it_cites_is_the_origin_of_a_node_that_is_analysed(
        self,
    ) -> None:
        tree = tree_of(said("undetermined", OPEN, ASKED), origin=ASKED)

        assert raised(tree, "取消は月に何件か", "LIB-Q03") == [(OPEN, ["LIB-Q03"])]

    def test_a_node_named_and_also_the_origin_is_given_once(self) -> None:
        tree = tree_of(said("undetermined", OPEN, ASKED), origin=ASKED)

        assert raised(tree, "LIB-Q03 で数える", "LIB-Q03") == [(OPEN, ["LIB-Q03"])]

    def test_every_analysed_node_it_names_is_given_in_the_order_of_the_tree(
        self,
    ) -> None:
        tree = tree_of(said("undetermined", OPEN, ASKED))

        found = raised(tree, "LIB-Q10 と LIB-Q03 で数える", "LIB-Q03", "LIB-Q10")

        assert found == [(OPEN, ["LIB-Q03", "LIB-Q10"])]


class TestAStatementThatIsNotRaised:
    def test_the_node_it_names_is_not_analysed_yet(self) -> None:
        tree = tree_of(said("undetermined", OPEN, ASKED))

        assert raised(tree, "取消の件数は LIB-Q03 で数える") == []

    def test_an_id_that_only_starts_like_a_node_is_not_that_node(self) -> None:
        # LIB-Q1 is not LIB-Q10, and LIB-Q100 is not LIB-Q10.
        tree = tree_of(said("undetermined", OPEN, ASKED))

        assert raised(tree, "LIB-Q1 と LIB-Q100 で数える", "LIB-Q10") == []

    def test_the_subject_itself_is_not_another_question(self) -> None:
        tree = tree_of(said("undetermined", OPEN, ASKED))

        assert raised(tree, "LIB-Q01 に効く", "LIB-Q01") == []

    def test_a_claim_is_not_left_undetermined(self) -> None:
        tree = tree_of(said("claim", "取消は 12 件", ASKED))

        assert raised(tree, "LIB-Q03 で数える", "LIB-Q03") == []

    def test_an_event_that_is_not_a_question_names_nothing(self) -> None:
        # Only the content of question events is given: E01 is not one.
        tree = tree_of(said("undetermined", OPEN, "LIB-H01-E01"))

        assert raised(tree, "LIB-Q03 で数える", "LIB-Q03") == []

    def test_it_already_cites_a_result_of_the_node_it_names(self) -> None:
        # Written with the results of LIB-Q03 in view: not asked again.
        tree = tree_of(said("undetermined", OPEN, ASKED, "LIB-H02-E01"))

        assert raised(tree, "LIB-Q03 で数える", "LIB-Q03") == []

    def test_a_subject_without_an_answer_raises_nothing(self) -> None:
        assert raised(tree_of(), "LIB-Q03 で数える", "LIB-Q03") == []

    def test_only_the_current_answer_of_the_subject_is_read(self) -> None:
        tree = tree_of(said("undetermined", OPEN, ASKED))
        root = tree.root()
        root.answers.append(
            root.answers[0].model_copy(
                update={
                    "round": 2,
                    "statements": [
                        root.answers[0]
                        .statements[0]
                        .model_copy(update={"kind": "claim", "text": "取消は 12 件"})
                    ],
                }
            )
        )

        assert raised(tree, "LIB-Q03 で数える", "LIB-Q03") == []


class TestACitedQuestionIsNotACitedResult:
    """Only a result of the node it names says the statement was written with it in view."""

    def test_a_question_asked_in_the_design_of_the_node_does_not_hide_the_node(
        self,
    ) -> None:
        # LIB-H02-E05 is a question event of the design of LIB-Q03, not a result.
        tree = tree_of(said("undetermined", OPEN, ASKED, "LIB-H02-E05"))

        found = analysed_since(
            tree,
            {ASKED: "LIB-Q03 で数える", "LIB-H02-E05": "返却の遅れはどうか"},
            {"LIB-Q03"},
        )

        assert [list(r.node_ids) for r in found] == [["LIB-Q03"]]

    def test_a_question_that_names_a_node_of_its_own_design_raises_it(self) -> None:
        # The design of LIB-Q03 asked the question and LIB-Q03 answers it.
        tree = tree_of(said("undetermined", OPEN, "LIB-H02-E05"))

        found = analysed_since(tree, {"LIB-H02-E05": "LIB-Q03 で数える"}, {"LIB-Q03"})

        assert [list(r.node_ids) for r in found] == [["LIB-Q03"]]
