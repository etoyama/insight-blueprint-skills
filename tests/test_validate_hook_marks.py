"""The hook keeps the marks of a delegated judgment as the commands wrote them (Epic 39 US-4 AC 2).

ADR-0086 5: ``delegated`` on a tree decision, on a statement of the answer to
the subject and on a journal event is written only by a command. A Write or an
Edit that adds, removes or changes one is blocked; everything else a hand may
write stays free. Each case goes through the real hook script.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from tests import _strength_tree as gym
from tests.test_validate_hook import dump_yaml, run_hook, tree_path, write_tool

QUESTION = "取り置き期限を延ばす試行をするか"


def _statement(text: str, **more: object) -> dict:
    return {"kind": "claim", "text": text, "cites": ["LIB-H01-E01"]} | more


def _tree(*, marked: bool) -> dict:
    """A tree with one answer to the subject and two decisions, marked or not."""
    mark = {"delegated": "LIB-J01"} if marked else {}
    return {
        "theme_id": "LIB",
        "root_revisions": [
            {
                "revision": 1,
                "question": QUESTION,
                "aim": {
                    "kind": "business",
                    "decision_maker": "図書館員",
                    "decision": "取り置き期限を延ばす試行を始めるか",
                },
            }
        ],
        "nodes": [
            {
                "id": "LIB-Q01",
                "question": QUESTION,
                "design_ids": ["LIB-H01"],
                "answers": [
                    {
                        "round": 1,
                        "root_revision": 1,
                        "statements": [
                            _statement("期限切れは多い", **mark),
                            _statement("取消は少ない"),
                        ],
                    }
                ],
            }
        ],
        "decisions": [
            {"round": 0, "kind": "start", "node_id": "LIB-Q01", "reason": "最初に"},
            {"round": 1, "kind": "deepen", "node_id": "LIB-Q01", "reason": "続ける"}
            | mark,
        ],
    }


def _on_disk(tmp_path: Path, data: dict) -> Path:
    path = tree_path(tmp_path)
    path.write_text(dump_yaml(data), encoding="utf-8")
    return path


def _blocked(result) -> None:  # noqa: ANN001
    assert result.returncode == 2, result.stderr
    assert "tree_io confirm" in result.stderr
    assert "tree_io decide" in result.stderr


NEXT_DECISION = {"round": 1, "kind": "deepen", "node_id": "LIB-Q01", "reason": "次へ"}
NEXT_ANSWER = {
    "round": 2,
    "root_revision": 1,
    "statements": [_statement("期限切れは多い"), _statement("取消は増えた")],
}


class TestAMarkOfTheTreeIsNeverWrittenByHand:
    def test_appending_a_decision_with_a_mark_is_blocked(self, tmp_path: Path) -> None:
        path = _on_disk(tmp_path, _tree(marked=False))
        written = _tree(marked=False)
        written["decisions"].append(NEXT_DECISION | {"delegated": "LIB-J01"})

        _blocked(run_hook(write_tool(path, written)))

    def test_appending_an_answer_with_a_mark_is_blocked(self, tmp_path: Path) -> None:
        path = _on_disk(tmp_path, _tree(marked=False))
        written = _tree(marked=False)
        answer = copy.deepcopy(NEXT_ANSWER)
        answer["statements"][1]["delegated"] = "LIB-J01"
        written["nodes"][0]["answers"].append(answer)

        _blocked(run_hook(write_tool(path, written)))

    def test_giving_a_mark_to_a_statement_on_file_is_blocked(
        self, tmp_path: Path
    ) -> None:
        path = _on_disk(tmp_path, _tree(marked=False))

        _blocked(run_hook(write_tool(path, _tree(marked=True))))

    def test_taking_the_marks_off_is_blocked(self, tmp_path: Path) -> None:
        path = _on_disk(tmp_path, _tree(marked=True))

        _blocked(run_hook(write_tool(path, _tree(marked=False))))

    def test_naming_another_judgment_on_a_decision_is_blocked(
        self, tmp_path: Path
    ) -> None:
        path = _on_disk(tmp_path, _tree(marked=True))
        written = _tree(marked=True)
        written["decisions"][1]["delegated"] = "LIB-J02"

        _blocked(run_hook(write_tool(path, written)))

    def test_naming_another_judgment_on_a_statement_is_blocked(
        self, tmp_path: Path
    ) -> None:
        path = _on_disk(tmp_path, _tree(marked=True))
        written = _tree(marked=True)
        written["nodes"][0]["answers"][0]["statements"][0]["delegated"] = "LIB-J02"

        _blocked(run_hook(write_tool(path, written)))

    def test_moving_a_mark_to_another_statement_is_blocked(
        self, tmp_path: Path
    ) -> None:
        path = _on_disk(tmp_path, _tree(marked=True))
        written = _tree(marked=True)
        first, second = written["nodes"][0]["answers"][0]["statements"]
        del first["delegated"]
        second["delegated"] = "LIB-J01"

        _blocked(run_hook(write_tool(path, written)))

    def test_a_new_tree_with_a_mark_is_blocked(self, tmp_path: Path) -> None:
        _blocked(run_hook(write_tool(tree_path(tmp_path), _tree(marked=True))))

    def test_a_mark_is_blocked_when_the_tree_on_file_does_not_read(
        self, tmp_path: Path
    ) -> None:
        broken = _tree(marked=False) | {"progress": "stored by mistake"}
        path = _on_disk(tmp_path, broken)

        _blocked(run_hook(write_tool(path, _tree(marked=True))))

    def test_an_edit_that_adds_a_mark_is_blocked(self, tmp_path: Path) -> None:
        path = _on_disk(tmp_path, _tree(marked=False))
        edit = {
            "tool_name": "Edit",
            "tool_input": {
                "file_path": str(path),
                "old_string": "reason: 続ける",
                "new_string": "reason: 続ける\n  delegated: LIB-J01",
            },
        }

        _blocked(run_hook(edit))


class TestWhatAHandMayStillWrite:
    def test_writing_a_marked_tree_as_it_is_passes(self, tmp_path: Path) -> None:
        path = _on_disk(tmp_path, _tree(marked=True))

        result = run_hook(write_tool(path, _tree(marked=True)))

        assert result.returncode == 0, result.stderr

    def test_appending_a_decision_without_a_mark_passes(self, tmp_path: Path) -> None:
        path = _on_disk(tmp_path, _tree(marked=True))
        written = _tree(marked=True)
        written["decisions"].append(NEXT_DECISION)

        result = run_hook(write_tool(path, written))

        assert result.returncode == 0, result.stderr

    def test_appending_an_answer_without_a_mark_passes(self, tmp_path: Path) -> None:
        path = _on_disk(tmp_path, _tree(marked=True))
        written = _tree(marked=True)
        written["nodes"][0]["answers"].append(NEXT_ANSWER)

        result = run_hook(write_tool(path, written))

        assert result.returncode == 0, result.stderr

    def test_repairing_a_marked_tree_that_does_not_read_passes(
        self, tmp_path: Path
    ) -> None:
        broken = _tree(marked=True) | {"progress": "stored by mistake"}
        path = _on_disk(tmp_path, broken)

        result = run_hook(write_tool(path, _tree(marked=True)))

        assert result.returncode == 0, result.stderr


JUDGED = {
    "id": "LIB-H01-E02",
    "type": "conclude",
    "content": "延長を支持する",
    "metadata": {"resolves": [], "delegated": "LIB-J01"},
    "created_at": "2026-12-08T10:00:00+09:00",
}
OBSERVED = {
    "id": "LIB-H01-E01",
    "type": "observe",
    "content": "期限切れは152件",
    "metadata": {},
    "created_at": "2026-12-08T09:00:00+09:00",
}


def _journal(*events: dict) -> dict:
    return {"metadata": {"design_id": "LIB-H01"}, "events": list(events)}


def _journal_on_disk(tmp_path: Path, data: dict) -> Path:
    designs = tmp_path / ".insight" / "designs"
    designs.mkdir(parents=True, exist_ok=True)
    path = designs / "LIB-H01_journal.yaml"
    path.write_text(dump_yaml(data), encoding="utf-8")
    return path


class TestAMarkOfTheJournalIsNeverWrittenByHand:
    @pytest.mark.parametrize(
        "written",
        [
            pytest.param(_journal(OBSERVED), id="removed"),
            pytest.param(
                _journal(OBSERVED, JUDGED | {"content": "別の結論"}), id="reworded"
            ),
            pytest.param(
                _journal(OBSERVED, JUDGED | {"metadata": {"resolves": []}}),
                id="mark taken off",
            ),
            pytest.param(
                _journal(
                    OBSERVED,
                    JUDGED | {"metadata": {"resolves": [], "delegated": "LIB-J02"}},
                ),
                id="another judgment",
            ),
        ],
    )
    def test_changing_the_event_that_holds_the_mark_is_blocked(
        self, tmp_path: Path, written: dict
    ) -> None:
        path = _journal_on_disk(tmp_path, _journal(OBSERVED, JUDGED))

        result = run_hook(write_tool(path, written))

        assert result.returncode == 2
        assert "conclude-delegated" in result.stderr

    def test_adding_an_event_with_the_mark_is_blocked(self, tmp_path: Path) -> None:
        path = _journal_on_disk(tmp_path, _journal(OBSERVED))

        result = run_hook(write_tool(path, _journal(OBSERVED, JUDGED)))

        assert result.returncode == 2
        assert "delegated" in result.stderr

    def test_appending_an_event_without_a_mark_passes(self, tmp_path: Path) -> None:
        path = _journal_on_disk(tmp_path, _journal(OBSERVED, JUDGED))
        later = OBSERVED | {"id": "LIB-H01-E03", "content": "取消は少ない"}

        result = run_hook(write_tool(path, _journal(OBSERVED, JUDGED, later)))

        assert result.returncode == 0, result.stderr


def test_a_proposal_with_a_mark_is_blocked(tmp_path: Path) -> None:
    from ruamel.yaml import YAML

    from skills._shared.tree_proposal import proposal_path

    base = tmp_path / ".insight"
    gym.build_with_proposal(base)
    path = proposal_path(gym.THEME, base)
    saved = YAML(typ="safe").load(path.read_text("utf-8"))
    saved["sentences"][0]["variants"][0]["statements"][0]["delegated"] = "GYM-J01"

    result = run_hook(write_tool(path, saved))

    assert result.returncode == 2
    assert "tree_io confirm" in result.stderr
