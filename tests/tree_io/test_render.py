"""Tests of skills/_shared/tree_io.py (Epic 18): ``render``: the generated view of the tree.

tree_io is the only writer of ``.insight/themes/{theme_id}_tree.yaml``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import BaseModel

from insight_blueprint.models.tree import AnswerStatement, StatementKind
from skills._shared import design_io, design_journal, tree_io, tree_read, tree_words
from skills._shared._atomic import atomic_write_yaml
from skills._shared.tree_changes import ChangeKind
from skills._shared.tree_words import SUBJECT, Mark, changes_title, reflection
from tests._tree_page import by_id, mark_word, parse
from tests.tree_io._support import (
    ROOT_QUESTION,
    _add,
    _design,
    _rendered,
    _run_cli,
)


def _tree_text(insight: Path) -> str:
    """The text of the question tree alone: the notes below it list whole journals."""
    page = (insight / "themes" / "LIB_tree.html").read_text(encoding="utf-8")
    return by_id(parse(page), "question-tree").text()


class TestRender:
    def _answered(self, insight: Path) -> str:
        """LIB-Q02 linked to a design and answered with a citation; returns the design id."""
        _add(insight)
        design_id = _design(insight)
        tree_io.link_design("LIB", "LIB-Q02", design_id, base_dir=insight)
        stored = tree_io.load_tree("LIB", base_dir=insight)
        stored["nodes"][1]["answers"] = [
            {
                "round": 1,
                "root_revision": 1,
                "statements": [
                    {
                        "kind": "claim",
                        "text": "取消を除くと期限切れは 346 件",
                        "cites": [f"{design_id}-E01"],
                    }
                ],
            }
        ]
        atomic_write_yaml(insight / "themes" / "LIB_tree.yaml", stored)
        design_journal.write_journal(
            design_id,
            {
                "events": [
                    {
                        "id": f"{design_id}-E01",
                        "type": "evidence",
                        "content": "期限切れは取消除外で 346 件",
                        "metadata": {"direction": "supports"},
                    }
                ]
            },
            base_dir=insight,
        )
        return design_id

    def test_writes_the_html_next_to_the_tree_and_returns_its_path(
        self, tree: Path
    ) -> None:
        result = tree_io.render("LIB", base_dir=tree)

        path = tree / "themes" / "LIB_tree.html"
        assert result == {"path": str(path), "delegated_stated": []}
        text = path.read_text(encoding="utf-8")
        assert ROOT_QUESTION in text
        assert "<script" not in text

    def test_a_saved_tree_keeps_its_keys_and_is_shown_in_the_analysts_words(
        self, tree: Path
    ) -> None:
        """Epic 34 US-5 AC 3: the words change on the page, not in the YAML."""
        self._answered(tree)
        saved = (tree / "themes" / "LIB_tree.yaml").read_text(encoding="utf-8")

        tree_io.render("LIB", base_dir=tree)

        page = (tree / "themes" / "LIB_tree.html").read_text(encoding="utf-8")
        shown = by_id(parse(page), "header").text() + _tree_text(tree)
        assert f"{SUBJECT}: " in shown
        assert tree_words.KIND_WORDS[StatementKind.claim][0] in shown
        after = (tree / "themes" / "LIB_tree.yaml").read_text(encoding="utf-8")
        assert after == saved
        assert "root_revisions:" in after
        assert "kind: claim" in after

    def test_a_stale_answer_that_no_longer_matches_the_record_is_marked(
        self, tree: Path
    ) -> None:
        design_id = self._answered(tree)
        design_journal.write_journal(
            design_id,
            {
                "events": [
                    {"id": f"{design_id}-E01", "type": "evidence", "content": "x"}
                ]
            },
            base_dir=tree,
        )

        shown = _rendered(tree)

        assert f'class="mark">{mark_word(Mark.violating)}' in shown
        assert "number-not-cited" in shown
        stored = tree_io.load_tree("LIB", tree)["nodes"][1]["answers"]
        assert len(stored) == 1  # the answer is marked on the page, never withdrawn

    def test_a_cited_journal_that_is_not_a_mapping_stops_render_naming_the_file(
        self, tree: Path
    ) -> None:
        design_id = self._answered(tree)
        journal = tree / "designs" / f"{design_id}_journal.yaml"
        journal.write_text(f"- id: {design_id}-E01\n", encoding="utf-8")

        done = _run_cli(tree, "render", "--theme", "LIB")

        assert done.returncode == 1
        assert f"{design_id}_journal.yaml is not a mapping" in done.stderr
        assert not (tree / "themes" / "LIB_tree.html").exists()

    def test_an_answer_that_matches_the_record_carries_no_mark(
        self, tree: Path
    ) -> None:
        self._answered(tree)

        shown = _rendered(tree)

        assert "取消を除くと期限切れは 346 件" in shown
        assert "check-notice" not in shown
        assert f'class="mark">{mark_word(Mark.violating)}' not in shown

    def test_a_check_that_cannot_run_still_writes_a_page_that_says_so(
        self, tree: Path
    ) -> None:
        design_id = self._answered(tree)
        event = {"id": f"{design_id}-E01", "type": "evidence", "content": "346 件"}
        design_journal.write_journal(
            design_id, {"events": [event, event]}, base_dir=tree
        )

        shown = _rendered(tree)

        assert 'id="check-notice"' in shown
        assert "appears twice" in shown
        assert "取消を除くと期限切れは 346 件" in shown

    def test_rendering_twice_gives_identical_bytes(self, tree: Path) -> None:
        self._answered(tree)
        tree_io.render("LIB", base_dir=tree)
        first = (tree / "themes" / "LIB_tree.html").read_bytes()

        tree_io.render("LIB", base_dir=tree)

        assert (tree / "themes" / "LIB_tree.html").read_bytes() == first

    def test_shows_the_cited_event_and_the_design_of_the_theme(
        self, tree: Path
    ) -> None:
        design_id = self._answered(tree)

        tree_io.render("LIB", base_dir=tree)

        text = (tree / "themes" / "LIB_tree.html").read_text(encoding="utf-8")
        assert "期限切れは取消除外で 346 件" in text
        assert "direction: supports" in text
        assert f'id="design-{design_id}"' in text

    def test_a_tree_without_answers_or_designs_renders(self, tree: Path) -> None:
        tree_io.render("LIB", base_dir=tree)

        text = (tree / "themes" / "LIB_tree.html").read_text(encoding="utf-8")
        assert "まだ答えていない" in text

    def test_designs_of_another_theme_are_not_shown(self, tree: Path) -> None:
        other = _design(tree, theme_id="FP")

        tree_io.render("LIB", base_dir=tree)

        text = (tree / "themes" / "LIB_tree.html").read_text(encoding="utf-8")
        assert other not in text

    def test_an_event_counts_only_in_the_journal_its_id_names(self, tree: Path) -> None:
        design_id = self._answered(tree)
        other = _design(tree)
        design_journal.write_journal(
            other,
            {
                "events": [
                    {
                        "id": f"{design_id}-E01",
                        "type": "evidence",
                        "content": "別の journal に書いた同じ id",
                    }
                ]
            },
            base_dir=tree,
        )
        design_journal.write_journal(design_id, {"events": []}, base_dir=tree)

        tree_io.render("LIB", base_dir=tree)

        text = _tree_text(tree)
        assert "別の journal に書いた同じ id" not in text
        assert "journal に見つからない出来事" in text

    def test_an_event_id_written_twice_keeps_the_first(self, tree: Path) -> None:
        design_id = self._answered(tree)
        event = {"id": f"{design_id}-E01", "type": "evidence", "content": "二つ目"}
        journal = design_journal.load_journal(design_id, base_dir=tree)
        journal["events"].append(event)
        design_journal.write_journal(design_id, journal, base_dir=tree)

        tree_io.render("LIB", base_dir=tree)

        text = _tree_text(tree)
        assert "期限切れは取消除外で 346 件" in text
        assert "二つ目" not in text

    def test_a_non_text_content_is_shown_as_text(self, tree: Path) -> None:
        design_id = self._answered(tree)
        design_journal.write_journal(
            design_id,
            {
                "events": [
                    {"id": f"{design_id}-E01", "type": "observe", "content": 34.6}
                ]
            },
            base_dir=tree,
        )

        tree_io.render("LIB", base_dir=tree)

        text = (tree / "themes" / "LIB_tree.html").read_text(encoding="utf-8")
        assert "34.6" in text

    def test_a_linked_design_that_disappeared_is_an_error_and_nothing_is_written(
        self, tree: Path
    ) -> None:
        design_id = self._answered(tree)
        (tree / "designs" / f"{design_id}_hypothesis.yaml").unlink()

        with pytest.raises(ValueError, match=design_id):
            tree_io.render("LIB", base_dir=tree)
        assert not (tree / "themes" / "LIB_tree.html").exists()

    def test_a_missing_tree_is_an_error(self, insight: Path) -> None:
        with pytest.raises(ValueError, match="has no question tree"):
            tree_io.render("LIB", base_dir=insight)

    @pytest.mark.parametrize("theme_id", ["../evil", "lib", ""])
    def test_an_invalid_theme_id_is_an_error(
        self, insight: Path, theme_id: str
    ) -> None:
        with pytest.raises(ValueError, match="theme_id"):
            tree_io.render(theme_id, base_dir=insight)

    def test_a_tree_file_that_names_another_theme_is_an_error(self, tree: Path) -> None:
        path = tree / "themes" / "LIB_tree.yaml"
        path.write_text(path.read_text(encoding="utf-8").replace("LIB", "FP"))

        with pytest.raises(ValueError, match="does not match the file name"):
            tree_io.render("LIB", base_dir=tree)
        assert not (tree / "themes" / "LIB_tree.html").exists()

    def test_the_cli_prints_the_path_and_exits_0(self, tree: Path) -> None:
        done = _run_cli(tree, "render", "--theme", "LIB")

        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout) == {
            "path": str(tree / "themes" / "LIB_tree.html"),
            "delegated_stated": [],
        }

    def test_the_cli_exits_1_with_a_message_when_it_cannot_render(
        self, insight: Path
    ) -> None:
        done = _run_cli(insight, "render", "--theme", "LIB")

        assert done.returncode == 1
        assert "has no question tree" in done.stderr

    def test_a_design_is_known_by_its_file_name_not_by_the_id_inside(
        self, tree: Path
    ) -> None:
        """A copied design file still carries the id of the one it was copied from."""
        _add(tree)
        first = _design(tree)
        tree_io.link_design("LIB", "LIB-Q02", first, base_dir=tree)
        copied = dict(design_io.load_design(first, base_dir=tree))
        copied |= {"title": "写した分析設計", "status": "supported"}
        atomic_write_yaml(tree / "designs" / "LIB-H02_hypothesis.yaml", copied)

        page = _rendered(tree)

        assert (
            tree_io.progress("LIB", base_dir=tree)["LIB-Q02"]["progress"]
            == "investigating"
        )
        assert "調べている 1" in page
        assert "分析済み 0" in page
        assert "写した分析設計" in page

    def test_a_design_without_an_id_inside_stops_the_page_naming_the_design(
        self, tree: Path
    ) -> None:
        """Spec change (Epic 28 US-4 AC 1): every design needs a note, and a note needs a valid design."""
        _add(tree)
        design_id = _design(tree)
        tree_io.link_design("LIB", "LIB-Q02", design_id, base_dir=tree)
        stored = dict(design_io.load_design(design_id, base_dir=tree))
        del stored["id"]
        atomic_write_yaml(tree / "designs" / f"{design_id}_hypothesis.yaml", stored)

        with pytest.raises(ValueError, match=f"analysis note of '{design_id}'"):
            tree_io.render("LIB", base_dir=tree)
        assert not (tree / "themes" / "LIB_tree.html").exists()

    def test_a_linked_design_with_an_unknown_status_names_the_design(
        self, tree: Path
    ) -> None:
        _add(tree)
        design_id = _design(tree)
        tree_io.link_design("LIB", "LIB-Q02", design_id, base_dir=tree)
        stored = dict(design_io.load_design(design_id, base_dir=tree))
        stored["status"] = "finished"
        atomic_write_yaml(tree / "designs" / f"{design_id}_hypothesis.yaml", stored)

        with pytest.raises(ValueError, match=f"{design_id}.*finished"):
            tree_io.render("LIB", base_dir=tree)

    def test_a_broken_design_of_another_theme_does_not_stop_the_page(
        self, tree: Path
    ) -> None:
        broken = tree / "designs" / "FP-H01_hypothesis.yaml"
        broken.parent.mkdir(parents=True, exist_ok=True)
        broken.write_text("title: [unclosed\n", encoding="utf-8")

        assert "論点ツリー LIB" in _rendered(tree)

    def test_the_cli_exits_1_with_a_message_when_a_journal_cannot_be_read(
        self, tree: Path
    ) -> None:
        design_id = self._answered(tree)
        journal = tree / "designs" / f"{design_id}_journal.yaml"
        journal.write_text("events: [unclosed\n", encoding="utf-8")

        done = _run_cli(tree, "render", "--theme", "LIB")

        assert done.returncode == 1
        assert done.stderr.startswith("tree_io: ")
        assert "Traceback" not in done.stderr


def _two_rounds(world: Path) -> None:
    """The subject answered in round 1, then again in round 2 with a second result."""
    first = {"kind": "claim", "text": "期限切れは152件", "cites": ["LIB-H01-E01"]}
    tree_io.answer(
        "LIB",
        answers=[{"node_id": "LIB-Q01", "statements": [first]}],
        base_dir=world,
    )
    tree_io.answer(
        "LIB",
        answers=[
            {
                "node_id": "LIB-Q01",
                "statements": [
                    first,
                    {
                        "kind": "weakening",
                        "text": "取消除外後は34.6%",
                        "cites": ["LIB-H02-E01"],
                    },
                ],
            }
        ],
        base_dir=world,
    )


class TestRenderShowsWhatAnAnswerChanged:
    """Epic 34 US-1 AC 3: the change is derived from the files, and never stored."""

    def test_the_page_pairs_each_cited_event_with_its_content_in_the_journal(
        self, world: Path
    ) -> None:
        _two_rounds(world)

        top = by_id(parse(_rendered(world)), "subject-answer")

        (row,) = [r for r in top.walk() if r.tag == "tr" and "LIB-H02-E01" in r.text()]
        cells = [" ".join(c.text().split()) for c in row.children]
        assert cells[0] == tree_words.CHANGE_WORDS[ChangeKind.newly_cited][0]
        assert "LIB-H02 は期限切れ152件、取消除外後34.6%" in cells[1]
        assert cells[2:] == ["根拠にしていなかった", "注意すべきこと 取消除外後は34.6%"]

    def test_rendering_writes_nothing_into_the_tree(self, world: Path) -> None:
        _two_rounds(world)
        path = world / "themes" / "LIB_tree.yaml"
        before = path.read_bytes()

        first = _rendered(world)

        assert path.read_bytes() == before
        assert _rendered(world) == first


class TestChanges:
    """The derived values as JSON, for a skill to show the analyst (Epic 34)."""

    def test_changes_lists_what_each_answer_changed(self, world: Path) -> None:
        _two_rounds(world)

        done = _run_cli(world, "changes", "--theme", "LIB")

        assert done.returncode == 0, done.stderr
        first = {"kind": "claim", "text": "期限切れは152件", "cites": ["LIB-H01-E01"]}
        assert json.loads(done.stdout) == {
            "answer_changes": [
                {
                    "node_id": "LIB-Q01",
                    "round": 2,
                    "previous_round": 1,
                    "evidence": [
                        {
                            "event_id": "LIB-H01-E01",
                            "kind": "unchanged",
                            "before": [first],
                            "after": [first],
                        },
                        {
                            "event_id": "LIB-H02-E01",
                            "kind": "newly_cited",
                            "before": [],
                            "after": [
                                {
                                    "kind": "weakening",
                                    "text": "取消除外後は34.6%",
                                    "cites": ["LIB-H02-E01"],
                                }
                            ],
                        },
                    ],
                }
            ],
            "cited_above": {},
            "uncited_below": {},
            "analysed_since": [],
        }

    def test_a_tree_without_a_second_answer_has_no_change(self, world: Path) -> None:
        assert tree_io.changes("LIB", base_dir=world) == {
            "answer_changes": [],
            "cited_above": {},
            "uncited_below": {},
            "analysed_since": [],
        }

    def test_changes_lists_the_cites_above_and_below_by_node(self, world: Path) -> None:
        subject = {"kind": "claim", "text": "期限切れは152件", "cites": ["LIB-H01-E01"]}
        count = {"kind": "claim", "text": "152件ある", "cites": ["LIB-H01-E01"]}
        friday = {"kind": "claim", "text": "取消除外後34.6%", "cites": ["LIB-H02-E01"]}
        tree_io.answer(
            "LIB",
            answers=[
                {"node_id": "LIB-Q01", "statements": [subject]},
                {"node_id": "LIB-Q02", "statements": [count]},
                {"node_id": "LIB-Q03", "statements": [friday]},
            ],
            base_dir=world,
        )

        found = tree_io.changes("LIB", base_dir=world)

        assert found["cited_above"] == {
            "LIB-Q02": [
                {
                    "event_id": "LIB-H01-E01",
                    "node_id": "LIB-Q01",
                    "round": 1,
                    "statements": [subject],
                    "reworded_in": None,
                }
            ]
        }
        assert found["uncited_below"] == {
            "LIB-Q01": [
                {
                    "event_id": "LIB-H02-E01",
                    "node_id": "LIB-Q03",
                    "round": 1,
                    "statements": [friday],
                    "last_cited_round": None,
                    "cited_instead": [],
                    "shown_before": False,
                }
            ]
        }

    def test_a_marked_statement_is_listed_with_its_mark(self, world: Path) -> None:
        view = {
            "kind": "claim",
            "text": "延長は試す価値がある",
            "cites": ["LIB-H01-E01"],
            "analyst_view": True,
        }
        count = {"kind": "claim", "text": "152件ある", "cites": ["LIB-H01-E01"]}
        tree_io.answer(
            "LIB",
            answers=[
                {"node_id": "LIB-Q01", "statements": [view]},
                {"node_id": "LIB-Q02", "statements": [count]},
            ],
            base_dir=world,
        )

        (above,) = tree_io.changes("LIB", base_dir=world)["cited_above"]["LIB-Q02"]

        assert above["statements"] == [view]

    def test_changes_writes_nothing(self, world: Path) -> None:
        _two_rounds(world)
        path = world / "themes" / "LIB_tree.yaml"
        before = path.read_bytes()

        tree_io.changes("LIB", base_dir=world)

        assert path.read_bytes() == before

    def test_a_theme_without_a_tree_exits_1_with_a_message(self, insight: Path) -> None:
        done = _run_cli(insight, "changes", "--theme", "LIB")

        assert done.returncode == 1
        assert done.stderr.startswith("tree_io: ")


class TestTheChangeThroughTheCommandLine:
    """Epic 34 US-1, end to end: answer twice and render, all through the CLI."""

    def test_the_page_a_skill_writes_opens_with_what_the_subject_changed(
        self, world: Path
    ) -> None:
        first = {"kind": "claim", "text": "期限切れは152件", "cites": ["LIB-H01-E01"]}
        second = {"kind": "claim", "text": "期限切れは152件で、延長の余地がある"}
        for statement in (first, second | {"cites": ["LIB-H01-E01"]}):
            done = _run_cli(
                world,
                "answer",
                "--theme",
                "LIB",
                payload={
                    "answers": [{"node_id": "LIB-Q01", "statements": [statement]}]
                },
            )
            assert done.returncode == 0, done.stderr

        done = _run_cli(world, "render", "--theme", "LIB")

        assert done.returncode == 0, done.stderr
        page = Path(json.loads(done.stdout)["path"]).read_text(encoding="utf-8")
        body = next(e for e in parse(page).walk() if e.tag == "body")
        assert [e.attrs.get("id") for e in body.children][:3] == [
            "header",
            "subject-answer",
            "next-question",
        ]
        top = " ".join(by_id(parse(page), "subject-answer").text().split())
        assert changes_title(1, 2) in top
        assert tree_words.CHANGE_WORDS[ChangeKind.reworded][0] in top
        assert "これまでわかっていること 期限切れは152件で、延長の余地がある" in top


class TestLeftOutAndUsedAboveThroughTheCommandLine:
    """Epic 34 US-2 AC 1, AC 2 and US-3 AC 1, end to end through the CLI."""

    def test_the_page_lists_what_the_subject_leaves_out_and_how_it_uses_a_result(
        self, world: Path
    ) -> None:
        count = {"kind": "claim", "text": "期限切れは152件", "cites": ["LIB-H01-E01"]}
        notice = {
            "kind": "claim",
            "text": "通知の日は効かない",
            "cites": ["LIB-H02-E01"],
        }
        rounds = [
            [
                {"node_id": "LIB-Q01", "statements": [count]},
                {"node_id": "LIB-Q02", "statements": [count]},
                {"node_id": "LIB-Q03", "statements": [notice]},
            ],
            [
                {
                    "node_id": "LIB-Q01",
                    "statements": [
                        count | {"kind": "weakening", "text": "152件は1館だけ"}
                    ],
                }
            ],
        ]
        for answers in rounds:
            done = _run_cli(
                world, "answer", "--theme", "LIB", payload={"answers": answers}
            )
            assert done.returncode == 0, done.stderr

        done = _run_cli(world, "render", "--theme", "LIB")

        assert done.returncode == 0, done.stderr
        page = parse(Path(json.loads(done.stdout)["path"]).read_text(encoding="utf-8"))
        top = " ".join(by_id(page, "subject-answer").text().split())
        assert f"まだ{SUBJECT}への答えに入れていない分析結果" in top
        assert "LIB-H02 は期限切れ152件、取消除外後34.6%" in top
        assert f"論点 LIB-Q03 の{reflection(1)}の答えが" in top
        card = " ".join(by_id(page, "LIB-Q02").text().split())
        assert tree_words.USED_ABOVE_WORDS in card
        assert (
            f"論点 LIB-Q01（{SUBJECT}）の{reflection(2)}の答えが根拠にしている" in card
        )
        assert (
            f"論点 LIB-Q01 の答えは{reflection(2)}から、この分析結果について言っていることを変えた。"
            f"この論点の答えは{reflection(1)}のままで、変わっていない。"
        ) in card


class TestWhatADecisionRestsOn:
    """Epic 34 US-4 AC 3, end to end: a decision's cited result reaches the page."""

    def _decided(self, world: Path) -> None:
        tree_io.decide(
            "LIB", kind="start", node_id="LIB-Q02", reason="まず数える", base_dir=world
        )
        tree_io.decide(
            "LIB",
            kind="return",
            node_id="LIB-Q03",
            reason="数え方が定まったので次を見る",
            cites=["LIB-H01-E01"],
            base_dir=world,
        )

    def test_the_cited_result_no_answer_cites_is_read_and_shown(
        self, world: Path
    ) -> None:
        self._decided(world)

        page = parse(_rendered(world))

        shown = by_id(page, "next-question").text()
        assert "この理由の根拠にした分析結果" in shown
        assert "LIB-H01 は期限切れ152件、取消除外後34.6%" in shown

    def test_an_id_two_events_share_shows_neither_and_stops_no_check(
        self, world: Path
    ) -> None:
        self._decided(world)
        event = {"id": "LIB-H01-E01", "type": "observe", "content": "別の本文"}
        journal = design_journal.load_journal("LIB-H01", base_dir=world)
        journal["events"].append(event)
        design_journal.write_journal("LIB-H01", journal, base_dir=world)

        page = parse(_rendered(world))

        shown = by_id(page, "next-question").text()
        assert "LIB-H01-E01 は記録に2つあり" in shown
        assert "別の本文" not in shown
        assert "LIB-H01 は期限切れ152件" not in shown
        assert "check-notice" not in _rendered(world)


def _below(text: str, *cites: str) -> dict:
    return {"kind": "claim", "text": text, "cites": list(cites)}


class TestChangesWithTheAnswersAboutToBeWritten:
    """``changes`` over the tree as ``answer`` would leave it, written nowhere (ADR-0069)."""

    FIRST = [
        {"node_id": "LIB-Q01", "statements": [_below("延ばす", "LIB-H01-E01")]},
        {"node_id": "LIB-Q02", "statements": [_below("152件ある", "LIB-H01-E01")]},
        {"node_id": "LIB-Q03", "statements": [_below("34.6%", "LIB-H02-E01")]},
    ]

    def _second_event(self, world: Path) -> None:
        design_journal.append_journal_event(
            "LIB-H01", {"type": "observe", "content": "金曜に多い"}, base_dir=world
        )

    def _shown(self, found: dict, node_id: str = "LIB-Q01") -> dict[str, bool]:
        return {
            u["event_id"]: u["shown_before"] for u in found["uncited_below"][node_id]
        }

    def test_the_list_is_the_one_the_answers_would_leave(self, world: Path) -> None:
        tree_io.answer("LIB", answers=self.FIRST, base_dir=world)
        self._second_event(world)
        drafts = [
            {
                "node_id": "LIB-Q02",
                "statements": [
                    _below("152件、金曜に多い", "LIB-H01-E01", "LIB-H01-E02")
                ],
            }
        ]

        found = tree_io.changes("LIB", answers=drafts, base_dir=world)

        assert self._shown(found) == {"LIB-H01-E02": False, "LIB-H02-E01": True}

    def test_a_draft_of_the_node_itself_takes_its_cites_off_the_list(
        self, world: Path
    ) -> None:
        tree_io.answer("LIB", answers=self.FIRST, base_dir=world)
        drafts = [
            {
                "node_id": "LIB-Q01",
                "statements": [_below("延ばす", "LIB-H01-E01", "LIB-H02-E01")],
            }
        ]

        found = tree_io.changes("LIB", answers=drafts, base_dir=world)

        assert "LIB-Q01" not in found["uncited_below"]
        (change,) = found["answer_changes"]
        assert (change["previous_round"], change["round"]) == (1, 2)

    def test_nothing_is_written(self, world: Path) -> None:
        tree_io.answer("LIB", answers=self.FIRST, base_dir=world)
        path = world / "themes" / "LIB_tree.yaml"
        before = path.read_bytes()

        tree_io.changes(
            "LIB",
            answers=[
                {"node_id": "LIB-Q02", "statements": [_below("別の文", "LIB-H01-E01")]}
            ],
            base_dir=world,
        )

        assert path.read_bytes() == before

    def test_answers_that_change_nothing_give_what_the_tree_gives(
        self, world: Path
    ) -> None:
        tree_io.answer("LIB", answers=self.FIRST, base_dir=world)

        found = tree_io.changes("LIB", answers=self.FIRST, base_dir=world)

        assert found == tree_io.changes("LIB", base_dir=world)

    def test_an_answer_for_a_node_the_tree_does_not_hold_is_an_error(
        self, world: Path
    ) -> None:
        drafts = [{"node_id": "LIB-Q99", "statements": [_below("文", "LIB-H01-E01")]}]

        with pytest.raises(ValueError, match="LIB-Q99"):
            tree_io.changes("LIB", answers=drafts, base_dir=world)

    def test_the_cli_reads_the_answers_from_stdin_when_told_to(
        self, world: Path
    ) -> None:
        tree_io.answer("LIB", answers=self.FIRST, base_dir=world)
        self._second_event(world)
        drafts = [
            {
                "node_id": "LIB-Q02",
                "statements": [
                    _below("152件、金曜に多い", "LIB-H01-E01", "LIB-H01-E02")
                ],
            }
        ]

        done = _run_cli(
            world,
            "changes",
            "--theme",
            "LIB",
            "--with-answers",
            payload={"answers": drafts},
        )

        assert done.returncode == 0, done.stderr
        assert self._shown(json.loads(done.stdout)) == {
            "LIB-H01-E02": False,
            "LIB-H02-E01": True,
        }

    def test_the_cli_without_the_flag_does_not_read_stdin(self, world: Path) -> None:
        tree_io.answer("LIB", answers=self.FIRST, base_dir=world)

        done = _run_cli(world, "changes", "--theme", "LIB", payload={"answers": "x"})

        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout) == tree_io.changes("LIB", base_dir=world)

    @pytest.mark.parametrize("payload", [None, {}, {"answers": None}])
    def test_the_flag_without_answers_on_stdin_is_an_error(
        self, world: Path, payload: dict | None
    ) -> None:
        # Giving what the tree holds instead would pass for the list before writing.
        done = _run_cli(
            world, "changes", "--theme", "LIB", "--with-answers", payload=payload
        )

        assert done.returncode == 1
        assert "--with-answers" in done.stderr
        assert done.stdout == ""

    def test_a_key_other_than_the_answers_is_refused_in_plain_words(
        self, world: Path
    ) -> None:
        done = _run_cli(
            world,
            "changes",
            "--theme",
            "LIB",
            "--with-answers",
            payload={"answers": self.FIRST, "theme": "LIB"},
        )

        assert done.returncode == 1
        assert "theme" in done.stderr and "answers" in done.stderr
        assert "keyword argument" not in done.stderr
        assert done.stdout == ""

    def test_the_flag_belongs_to_changes_only(self, world: Path) -> None:
        done = _run_cli(world, "progress", "--theme", "LIB", "--with-answers")

        assert done.returncode == 1
        assert "--with-answers" in done.stderr


class TestTheChangesKeepTheFieldsAsTheModelsHoldThem:
    """Only the analyst's view is left out where unmarked, as the tree file leaves it."""

    def test_a_default_field_other_than_the_view_is_kept(self) -> None:
        class Entry(BaseModel):
            statements: tuple[AnswerStatement, ...]
            reworded_in: int | None = None

        statement = {"kind": "claim", "text": "延ばす", "cites": ["LIB-H01-E01"]}
        entry = Entry(
            statements=(
                AnswerStatement.model_validate(statement),
                AnswerStatement.model_validate(statement | {"analyst_view": True}),
            )
        )

        assert tree_read._as_json(entry) == {
            "statements": [statement, statement | {"analyst_view": True}],
            "reworded_in": None,
        }
