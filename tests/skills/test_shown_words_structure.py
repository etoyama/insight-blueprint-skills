"""Structure tests: a word of the glossary the analyst is not shown stays off the screen.

Epic 38 US-11 AC 2 to 4 (ADR-0083): the words to show have one home, the glossary, and
the files of ``SHOWN_FILES`` show none of the words it says not to use.
"""

from __future__ import annotations

import re

import pytest

from tests.skills._markdown import section, table_rows, unwrap
from tests.skills._shown import (
    REPO_ROOT,
    SHOWN_FILES,
    not_shown_words,
    shown_in_markdown,
    shown_in_python,
    shown_texts,
)

GLOSSARY = REPO_ROOT / "docs/UBIQUITOUS_LANGUAGE.md"
WORDS_SHOWN = "## Words shown to the analyst"


def _glossary() -> str:
    return GLOSSARY.read_text(encoding="utf-8")


class TestAFileOfTheListShowsNoWordTheGlossaryRefuses:
    """AC 3."""

    @pytest.mark.parametrize("rel", SHOWN_FILES)
    def test_no_shown_sentence_holds_a_word_not_to_use(self, rel: str) -> None:
        held = [
            (word, text)
            for text in shown_texts(rel)
            for word in not_shown_words(_glossary())
            if word in text
        ]
        assert held == []

    def test_the_files_of_the_list_show_something(self) -> None:
        """A reader that finds nothing would let every word through.

        Counted over the whole list: a file with few sentences for the analyst, such as
        one that only points to the next step, still belongs to the list (ADR-0082).
        """
        assert sum(len(shown_texts(rel)) for rel in SHOWN_FILES) >= 5 * len(SHOWN_FILES)
        assert any(len(shown_texts(rel)) >= 5 for rel in SHOWN_FILES if ".md" in rel)
        assert any(len(shown_texts(rel)) >= 5 for rel in SHOWN_FILES if ".py" in rel)

    def test_the_list_holds_a_skill_and_the_words_of_the_screen(self) -> None:
        assert any(rel.endswith(".md") for rel in SHOWN_FILES)
        assert "skills/_shared/tree_words.py" in SHOWN_FILES

    @pytest.mark.parametrize(
        "word",
        ["強さ", "この回", "記録に残る文", "記録からの案", "根拠の記録", "主題の版"],
    )
    def test_the_words_the_human_could_not_read_are_not_to_use(self, word: str) -> None:
        """US-9 AC 5 names the first five; the last is a term whose cell says 使わない."""
        assert word in not_shown_words(_glossary())

    def test_a_term_with_words_to_show_is_not_refused(self) -> None:
        assert not {"論点", "計算の点検"} & not_shown_words(_glossary())


class TestWhatTheAnalystIsShownIsReadFromASkill:
    """The instruction around a shown sentence may name a word; the sentence may not."""

    @pytest.mark.parametrize(
        "markdown",
        [
            "Ask 「強さを決めます」 and wait.",
            "Ask 「探索の問い「{q}」に、\n強さは何か」.",
            'Say "強さを決めます".',
            'Say "強さを\n  決めます".',
            "The word is `強さ: {x}`.",
            "```\n── 強さ ──\n```",
            "  ```text\n  強さを決めます\n  ```",
            "The lines then read:\n  強さを決めます。",
            "- 強さを決めます。",
            "> 強さを決めます。",
            "1. 強さを決めます。",
            "**強さ**を決めます。",
            "#### 強さをどう決めるか",
        ],
    )
    def test_a_sentence_for_the_analyst_is_read(self, markdown: str) -> None:
        assert any("強さ" in text for text in shown_in_markdown(markdown))

    @pytest.mark.parametrize(
        "markdown",
        [
            "When the 強さ of a statement changed, rewrite it.",
            '---\ndescription: "強さを決めて"\n---\n',
            '```bash\necho \'{"text": "強さ"}\'\n```',
            "| `strength` | 強さ of the statement |",
        ],
    )
    def test_an_instruction_is_not_read(self, markdown: str) -> None:
        assert not any("強さ" in text for text in shown_in_markdown(markdown))

    def test_a_quote_left_open_does_not_hide_the_next_paragraph(self) -> None:
        text = 'A bare " mark.\n\nSay "強さを決めます".'
        assert "強さを決めます" in shown_in_markdown(text)


class TestWhatTheAnalystIsShownIsReadFromAScreen:
    def test_a_string_is_read_and_a_docstring_is_not(self) -> None:
        source = '"""強さの説明"""\nA = "強さを決める"\n\ndef f():\n    """強さ"""\n'
        assert shown_in_python(source) == ["強さを決める"]

    def test_a_word_put_together_from_a_constant_is_read(self) -> None:
        source = 'S = "主題"\nT = f"{S}の版"\nU = f"今の{T}は{n}"\n'
        assert "今の主題の版は{}" in shown_in_python(source)

    def test_strings_joined_with_plus_are_one_sentence(self) -> None:
        source = 'S = "主題"\nT = S + "の版"\n'
        assert "主題の版" in shown_in_python(source)

    def test_a_constant_with_a_type_fills_a_sentence(self) -> None:
        source = 'S: str = "主題"\nT = f"{S}の版"\n'
        assert "主題の版" in shown_in_python(source)

    def test_strings_written_next_to_each_other_are_one_sentence(self) -> None:
        assert shown_in_python('A = (\n    "主題"\n    "の版"\n)\n') == ["主題の版"]


class TestTheGlossaryIsTheOneHome:
    """AC 2, AC 4."""

    @pytest.mark.parametrize(
        ("inner", "shown"),
        [
            (
                "画面の節の見出し（確定の前）",
                "今回の分析結果で、主題への答えをどう更新するか",
            ),
            ("強さごとの文", "主題への答えに書く文、顧客や読者に話すときの言い方"),
        ],
    )
    def test_the_words_of_epic_38_are_in_the_table(
        self, inner: str, shown: str
    ) -> None:
        rows = {r[0]: r[1] for r in table_rows(section(_glossary(), WORDS_SHOWN))[2:]}
        assert rows[inner] == shown

    def test_no_design_doc_from_epic_38_on_holds_a_table_of_its_own(self) -> None:
        """The DesignDocs of Epics 34 to 37 are closed and frozen."""

        def heads(markdown: str) -> list[str]:
            lines = markdown.splitlines()
            return [
                line
                for line, below in zip(lines, lines[1:], strict=False)
                if line.lstrip().startswith("|") and re.match(r"\s*\|\s*:?-", below)
            ]

        holding = [
            path.name
            for path in sorted((REPO_ROOT / "docs/design").glob("epic-*.md"))
            if int(re.findall(r"\d+", path.name)[0]) >= 38
            and any(
                "見せる言葉" in head or "見せる言い方" in head
                for head in heads(path.read_text(encoding="utf-8"))
            )
        ]
        assert holding == []

    def test_the_template_asks_for_the_names_of_the_rows_only(self) -> None:
        template = REPO_ROOT / ".claude/rules/design-doc-template.md"
        language = unwrap(
            section(template.read_text(encoding="utf-8"), "## Ubiquitous Language")
        )
        assert "見せる言葉の表を持たず、足した行の名前だけを書く" in language
        assert "ADR-0083" in language

    @pytest.mark.parametrize(
        "rule",
        [
            "何を何にするのかを省かない",
            "選ばせるものには、選ぶと何を意味するかを添える",
            "初めて出る語は、その場で1回説明する",
        ],
    )
    def test_the_rules_of_a_shown_sentence_are_in_the_glossary(self, rule: str) -> None:
        assert rule in unwrap(section(_glossary(), "### Rules for shown sentences"))

    def test_a_row_is_written_once(self) -> None:
        rows = table_rows(section(_glossary(), WORDS_SHOWN))[2:]
        names = [r[0] for r in rows]
        assert sorted(names) == sorted(set(names))
