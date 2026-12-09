"""Tests for the Markdown helpers the structure tests share (tests/skills/_markdown.py)."""

from __future__ import annotations

import pytest

from tests.skills._markdown import bold_item, said_together

LIST = """\
Intro.

- **First** — one line
  wrapped on to a second.
  - a nested bullet stays inside
  - **Nested** — a nested bold bullet stays inside too

  a paragraph indented under the item stays inside
- **Second** — the next sibling ends the first.
Plain text at the margin.

1. A numbered item
   - **Inner** — ends where a line is not indented past its marker
   - **Other** — the sibling
2. The next numbered item
"""


class TestBoldItem:
    def test_the_item_ends_at_its_next_sibling(self) -> None:
        item = bold_item(LIST, "First")
        assert item.startswith("- **First** — one line")
        assert "wrapped on to a second." in item
        assert "**Second**" not in item

    def test_nested_lines_and_indented_paragraphs_stay_inside(self) -> None:
        item = bold_item(LIST, "First")
        assert "- **Nested**" in item
        assert "a paragraph indented under the item stays inside" in item

    def test_a_line_at_the_margin_ends_the_item(self) -> None:
        assert "Plain text" not in bold_item(LIST, "Second")

    def test_an_indented_item_ends_at_a_shallower_line(self) -> None:
        assert "**Other**" not in bold_item(LIST, "Inner")
        assert "The next numbered item" not in bold_item(LIST, "Other")

    def test_the_label_is_matched_literally(self) -> None:
        text = "- **axb** — not this\n- **a.b** — dot\n"
        assert bold_item(text, "a.b") == "- **a.b** — dot\n"

    def test_a_missing_label_fails_the_test(self) -> None:
        with pytest.raises(AssertionError, match="Missing"):
            bold_item(LIST, "Missing")


def test_the_words_of_one_sentence_are_found_in_any_case() -> None:
    assert said_together(
        "Never ask the analyst at a delegated gate.", "never ASK", "gate"
    )


def test_a_sentence_wrapped_over_lines_is_one_sentence() -> None:
    assert said_together(
        "Never ask the\n  analyst at a delegated gate.", "never ask the analyst"
    )


def test_two_sentences_do_not_hold_each_others_words() -> None:
    assert not said_together(
        "Never ask. The gate is delegated.", "never ask", "delegated"
    )


def test_two_items_of_a_list_do_not_hold_each_others_words() -> None:
    prose = "- Ask no review of the result\n- never conclude it\n"

    assert not said_together(prose, "review", "never conclude")


def test_a_line_of_a_fence_is_no_part_of_a_sentence() -> None:
    prose = "Run it:\n\n```bash\necho never\n```\n\nThen ask the analyst.\n"

    assert not said_together(prose, "never", "ask the analyst")


def test_two_rows_of_a_table_do_not_hold_each_others_words() -> None:
    prose = "| a | ask |\n| b | ADR-0088 |\n"

    assert not said_together(prose, "ask", "ADR-0088")
