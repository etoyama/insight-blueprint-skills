"""Structure tests: a question to the analyst says first what it decides.

Epic 38 US-9 (ADR-0077, ADR-0082): every question of the files of ``SHOWN_FILES`` that
asks the analyst for an answer is a template, and the template says what is decided
before anything else, and what answering does. The gate table of /analysis-auto says
where the walk stops as US-4 AC 1 does, and the procedure has one reading for the four
places #336 found an agent guessing.
"""

from __future__ import annotations

import pytest

from tests.skills._markdown import section, unwrap
from tests.skills._shown import (
    REPO_ROOT,
    SHOWN_FILES,
    asks,
    missing_lead,
    questions_in,
    shown_in_python,
    shown_inline,
    source_of,
    unshaped_skill_files,
)

MARKDOWN = [rel for rel in SHOWN_FILES if ".md" in rel]
REFLECTION = REPO_ROOT / "skills/analysis-reflection/references"
# The sentences for the analyst in the shared code of no file of the list. Words split
# off a listed file go to a file listed too, or they are read nowhere and this grows.
UNLISTED_SHARED_TEXTS = 325


def _read(rel: str) -> str:
    return (REPO_ROOT / rel).read_text(encoding="utf-8")


class TestAQuestionSaysFirstWhatItDecides:
    """AC 1."""

    @pytest.mark.parametrize("rel", MARKDOWN)
    def test_every_question_of_a_template_has_its_lead(self, rel: str) -> None:
        lacking = [
            (missing_lead(q), q.splitlines()[0])
            for q in questions_in(source_of(rel))
            if missing_lead(q)
        ]
        assert lacking == []

    @pytest.mark.parametrize("rel", MARKDOWN)
    def test_no_question_is_asked_outside_a_template(self, rel: str) -> None:
        """A question quoted in the running text would be read without its lead."""
        assert [t for t in shown_inline(source_of(rel)) if asks(t)] == []

    @pytest.mark.parametrize(
        ("rel", "count"),
        [
            ("skills/analysis-reflection/SKILL.md", 1),
            ("skills/analysis-reflection/references/design-reflection.md", 3),
            ("skills/analysis-reflection/references/design-ask.md", 4),
            ("skills/analysis-reflection/references/theme-reflection.md", 1),
            ("skills/analysis-reflection/references/theme-ask.md", 5),
            ("skills/analysis-reflection/references/theme-draft.md", 1),
            ("skills/analysis-reflection/references/theme-decide.md", 3),
            ("skills/analysis-auto/references/handover.md", 3),
            ("skills/analysis-auto/references/delegation.md", 1),
        ],
    )
    def test_the_questions_an_agent_put_together_are_written_out(
        self, rel: str, count: int
    ) -> None:
        """A question with no template escapes the check above (ADR-0077 3)."""
        assert len(questions_in(_read(rel))) >= count


class TestTheLeadIsRead:
    def test_a_question_with_its_lead_passes(self) -> None:
        question = (
            "ここでは、次に調べる論点を決めます。\n"
            "答えると、その論点の分析設計に進みます。\n"
            "どれにしますか。"
        )
        assert missing_lead(question) == []

    def test_a_question_without_what_it_decides_fails(self) -> None:
        question = "答えると、その論点に進みます。\nどれにしますか。"
        assert missing_lead(question) == ["decides"]

    def test_a_question_without_what_answering_does_fails(self) -> None:
        assert missing_lead("次に調べる論点を決めます。\nどれにしますか。") == ["does"]

    @pytest.mark.parametrize(
        "text",
        [
            "どれにしますか。",
            "書いてください。",
            "次に確かめたい仮の答えはあるか（飛ばしてよい）",
            "変更する？",
            "結果から何が言えるか",
        ],
    )
    def test_a_sentence_that_asks_is_found(self, text: str) -> None:
        assert asks(text)

    @pytest.mark.parametrize(
        "text", ["主題への答えを書きます。", "── 分析設計と違う所 ──", "このまま読む"]
    )
    def test_a_sentence_that_tells_is_not_a_question(self, text: str) -> None:
        assert not asks(text)

    def test_a_question_in_running_text_is_found(self) -> None:
        assert shown_inline("Then ask 「結果から何が言えるか」.") == [
            "結果から何が言えるか"
        ]


class TestTheListIsInOnePlace:
    """AC 2."""

    def test_the_list_holds_every_file_epic_38_shapes(self) -> None:
        listed = {rel.partition("#")[0] for rel in SHOWN_FILES}
        reflection = {
            path.relative_to(REPO_ROOT).as_posix()
            for path in [
                REPO_ROOT / "skills/analysis-reflection/SKILL.md",
                *REFLECTION.glob("*.md"),
            ]
        }
        assert reflection <= listed
        assert "skills/analysis-auto/references/handover.md" in listed
        assert "skills/analysis-auto/SKILL.md#Gate policy" in SHOWN_FILES

    def test_the_words_of_the_shared_code_outside_the_list_do_not_grow(
        self,
    ) -> None:
        listed = {rel.partition("#")[0] for rel in SHOWN_FILES}
        unlisted = [
            path
            for path in REPO_ROOT.glob("skills/_shared/*.py")
            if path.relative_to(REPO_ROOT).as_posix() not in listed
        ]

        count = sum(len(shown_in_python(p.read_text("utf-8"))) for p in unlisted)

        assert count <= UNLISTED_SHARED_TEXTS

    def test_a_listed_file_is_not_counted_as_unshaped(self) -> None:
        unshaped = unshaped_skill_files()
        assert "skills/analysis-reflection/SKILL.md" not in unshaped
        assert "skills/analysis-auto/references/handover.md" not in unshaped

    def test_a_file_shaped_in_part_and_a_reference_are_counted(self) -> None:
        unshaped = unshaped_skill_files()
        assert "skills/analysis-auto/SKILL.md" in unshaped
        assert any("/references/" in rel for rel in unshaped)

    def test_the_count_is_said_at_the_end_of_the_run(self) -> None:
        conftest = _read("tests/conftest.py")
        assert "pytest_terminal_summary" in conftest
        assert "unshaped_skill_files" in conftest


class TestTheGateTableSaysWhereTheWalkStops:
    """AC 3: one reply on the screen; a read-back only for a cited reason or a view."""

    def _row(self) -> str:
        table = section(_read("skills/analysis-auto/SKILL.md"), "## Gate policy")
        return next(
            line for line in table.splitlines() if line.startswith("| theme reflection")
        )

    def test_the_row_names_one_reply_for_the_strengths_and_the_next_decision(
        self,
    ) -> None:
        assert "主題への答えをどこまで言い切るかの選択と次の決定" in self._row()

    def test_the_row_says_when_it_stops_once_more(self) -> None:
        row = unwrap(self._row())
        assert "read back" in row
        assert "does not wait" in row
        assert (
            "only when it was refused; a decision the reply left open stays open" in row
        )
        assert "A round whose analyses were all stopped shows no screen" in row

    def test_the_row_and_t7_agree_on_when_the_decision_is_asked_again(self) -> None:
        """US-8 AC 5: a decision the reply left open is never asked again."""
        decide = unwrap((REFLECTION / "theme-decide.md").read_text(encoding="utf-8"))
        assert "never ask it again (US-8 AC 5)" in decide
        assert (
            "decision again with item 2 of the question of every other round" in decide
        )

    def test_step_3_no_longer_calls_t7_a_gate_of_every_round(self) -> None:
        driver = unwrap(_read("skills/analysis-auto/SKILL.md"))
        assert "Its Steps T3 and T7 are the KEEP gates of the round" not in driver


class TestTheProcedureHasOneReading:
    """AC 4: #336 items 4, 6, 8 and 9."""

    def test_a_view_is_never_sorted_by_what_it_says(self) -> None:
        ask = unwrap((REFLECTION / "theme-ask.md").read_text(encoding="utf-8"))
        assert "never sort a view by what it says" in ask

    def test_the_results_of_a_reason_keep_the_order_of_evidence(self) -> None:
        present = unwrap((REFLECTION / "theme-present.md").read_text(encoding="utf-8"))
        assert "in the order `evidence` lists them" in present

    def test_a_tree_without_a_decision_is_told_at_step_t1(self) -> None:
        reflection = unwrap(
            (REFLECTION / "theme-reflection.md").read_text(encoding="utf-8")
        )
        decide = unwrap((REFLECTION / "theme-decide.md").read_text(encoding="utf-8"))
        assert "`no_decision`" in reflection
        assert "最初に調べる論点がまだ決まっていない" in reflection
        assert "If the tree has no decision yet" not in decide

    def test_no_placeholder_of_the_theme_reflection_names_a_title(self) -> None:
        for name in (
            "theme-ask.md",
            "theme-draft.md",
            "theme-present.md",
            "theme-decide.md",
        ):
            assert "{title}" not in (REFLECTION / name).read_text(encoding="utf-8")
