"""Structure tests: closing a walk of several questions closes them all (Epic 37, US-6).

A decision of the kind close names one question (ADR-0061). In a round on real data the
step asked "which node or nodes" for a close too, and the agent sent ``with_node_ids``
with it, which the model refuses. The walk was closed as a whole all along; what was
missing was saying so: in the step, in ``tree_io position`` and on the page.
"""

from __future__ import annotations

import re

from tests.skills._auto import auto
from tests.skills._markdown import table_row, unwrap
from tests.skills._reflection import reflection_section
from tests.skills.test_skill_structure import _read_skill

T7 = "### Step T7: "


def _gate() -> str:
    return unwrap(reflection_section(T7))


class TestACloseNamesOneQuestion:
    """AC 1."""

    def test_only_the_kinds_that_go_on_ask_for_several_nodes(self) -> None:
        assert re.search(
            r"(?i)for `deepen` and `return`, ask which node or nodes come next and why",
            _gate(),
        )

    def test_a_close_is_asked_for_no_list_of_nodes(self) -> None:
        gate = _gate()
        assert re.search(
            r"(?i)区切る closes the whole walk: every node the last decision names stops",
            gate,
        )
        assert re.search(
            r"(?i)never ask which nodes to close, and never send `with_node_ids` with a"
            r" `close`",
            gate,
        )

    def test_the_agent_never_picks_the_node_a_close_names(self) -> None:
        # Review: "one of them" left the choice to the agent, against the rule below it.
        assert re.search(
            r"(?i)a `close` takes the `node_id` of `tree_io position`", _gate()
        )

    def test_the_row_of_the_kind_says_the_walk_stops_as_a_whole(self) -> None:
        row = table_row(reflection_section(T7), "`close`")
        assert "区切る" in row[1]
        assert re.search(
            r"(?i)the `node_id` of `tree_io position`; the other current nodes stop with"
            r" it",
            row[2],
        )

    def test_framing_says_a_close_takes_no_other_node_because_it_closes_them_all(
        self,
    ) -> None:
        framing = unwrap(_read_skill("analysis-framing"))
        assert re.search(
            r"(?i)a `close` takes none: it closes every node the decision before it"
            r" named",
            framing,
        )

    def test_framing_resumes_a_closed_node_with_a_deepen(self) -> None:
        # Review: going back to the closed node with the others was sent as a return,
        # which the model refuses.
        framing = unwrap(_read_skill("analysis-framing"))
        assert re.search(
            r"(?i)`kind` is `deepen` when the chosen node is a node the latest decision"
            r" names, or below one, and `return` otherwise",
            framing,
        )
        assert re.search(
            r"(?i)after a `close`, also the nodes that stopped with it"
            r" \(`closed_with_node_ids`\)",
            framing,
        )

    def test_choosing_the_whole_closed_walk_again_is_not_the_same_nodes(self) -> None:
        # Review (F16b): the nodes that stopped with a close are shown, but the latest
        # decision does not name them, so going back to them needs a decision.
        framing = unwrap(_read_skill("analysis-framing"))
        assert re.search(
            r"(?i)the latest decision names \(its `node_ids`, not the"
            r" `closed_with_node_ids` of a `close`\), write no decision",
            framing,
        )

    def test_the_node_of_a_close_is_the_one_node_the_analyst_is_not_asked_for(
        self,
    ) -> None:
        # Review (F16c): "never choose the node yourself" stood against the rule above.
        assert re.search(
            r"(?i)never choose the kind, the node or the reason yourself; the node of a"
            r" `close` alone is not asked for: `tree_io position` gives it",
            _gate(),
        )


class TestTheChatSaysWhichQuestionsStopped:
    """AC 3: read from the position, never worked out by the agent."""

    def test_after_a_close_the_step_reads_the_nodes_that_stopped_from_the_position(
        self,
    ) -> None:
        gate = reflection_section(T7)
        assert "`closed_with_node_ids`" in gate
        assert "一緒に任せた {node ids} も区切った。" in gate
        assert re.search(
            r"(?i)after `close`, run `tree_io position --theme \{theme_id\}` again"
            r".{0,80}when its `closed_with_node_ids` is not empty",
            unwrap(gate),
        )

    def test_the_walk_reads_the_same_key_for_a_closed_state(self) -> None:
        row = table_row(auto(), "`closed`")
        assert "`closed_with_node_ids`" in row[1]
