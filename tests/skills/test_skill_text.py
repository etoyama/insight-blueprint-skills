"""Tests of the reader the structure tests share: which file a heading is read from.

A moved part leaves its heading with a pointer under it. The reader once took the longest
body of the files that hold the heading, so pasting the part back next to its pointer
went unseen. It now leaves out the pointers the table ``MOVED`` knows and asks for one
holder (gate of Epic 37, F3).
"""

from __future__ import annotations

import pytest

from tests.skills._skill_text import IN_STEP, MOVED, held_section, references

POINTER = "### Step T3: Write\n\nRead [the part](references/part.md) when you reach this step.\n"
PART = "### Step T3: Write\n\nSend the answers.\n"


def _pointers(*where: tuple[str, str]) -> set[tuple[str, str]]:
    return set(where)


class TestWhichFileAHeadingIsReadFrom:
    def test_the_part_is_read_and_its_pointer_is_not(self) -> None:
        texts = {"SKILL.md": POINTER, "references/part.md": PART}
        found = held_section(
            texts, _pointers(("SKILL.md", "### Step T3:")), "### Step T3: "
        )
        assert found.strip() == "Send the answers."

    def test_a_pointer_longer_than_the_part_is_still_not_read(self) -> None:
        long_pointer = (
            POINTER + "Then go on to the next step, and the one after it.\n" * 3
        )
        texts = {"SKILL.md": long_pointer, "references/part.md": PART}
        found = held_section(
            texts, _pointers(("SKILL.md", "### Step T3:")), "### Step T3: "
        )
        assert found.strip() == "Send the answers."

    def test_a_part_pasted_back_into_a_file_that_is_no_pointer_is_refused(self) -> None:
        texts = {
            "SKILL.md": POINTER,
            "references/part.md": PART,
            "references/other.md": PART,
        }
        with pytest.raises(AssertionError, match="held by several files"):
            held_section(
                texts, _pointers(("SKILL.md", "### Step T3:")), "### Step T3: "
            )

    def test_a_step_that_points_from_inside_its_own_text_is_read_where_it_is(
        self,
    ) -> None:
        # Such a step keeps its heading, so its file is no pointer.
        texts = {
            "references/steps.md": PART,
            "references/detail.md": "## Detail\n\nMore.\n",
        }
        found = held_section(texts, _pointers(), "### Step T3: ")
        assert found.strip() == "Send the answers."

    def test_a_pointer_whose_part_lost_its_heading_is_refused(self) -> None:
        # Gate of Epic 37 (F11): renaming the heading in the reference once made the
        # reader fall back to the pointer, without a word.
        texts = {
            "SKILL.md": POINTER,
            "references/part.md": "### Step T3b: Write\n\nSend.\n",
        }
        with pytest.raises(AssertionError, match="only its pointer holds"):
            held_section(
                texts, _pointers(("SKILL.md", "### Step T3:")), "### Step T3: "
            )

    def test_a_heading_no_file_holds_is_refused(self) -> None:
        with pytest.raises(AssertionError, match="no heading"):
            held_section({"SKILL.md": PART}, _pointers(), "### Step T9: ")

    def test_a_prefix_that_names_several_headings_is_refused(self) -> None:
        texts = {
            "SKILL.md": "### Step 3: A\n\nx\n",
            "references/h.md": "### Step 3H: B\n\ny\n",
        }
        with pytest.raises(AssertionError, match="names several headings"):
            held_section(texts, _pointers(), "### Step 3")


def test_the_table_of_moved_parts_names_files_of_a_skill() -> None:
    for skill, name, pointing, heading in MOVED:
        assert skill and name.endswith(".md") and pointing.endswith(".md")
        assert heading.startswith("#")


def test_every_part_moved_with_its_heading_holds_that_heading() -> None:
    """F11: the table says which reference holds a heading, and the files agree."""
    for skill, name, _, heading in MOVED:
        if (skill, name) in IN_STEP:
            continue
        (reference,) = [p for p in references(skill) if p.name == name]
        lines = reference.read_text(encoding="utf-8").splitlines()
        assert any(line.startswith(heading) for line in lines), (skill, name, heading)
