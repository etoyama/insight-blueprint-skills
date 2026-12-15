"""Structure tests: the gates before sending list what the scan found (Epic 41 US-4 AC 1-4).

``/tree-upload`` and ``/report-export`` show the candidates the command returned
in ``scan``, in the message that asks for the approval. The code builds each line
(``text``), so the skill copies the lines, shows no value and stops nothing. Both
gates show the same lines in the same words.
"""

from __future__ import annotations

import re

import pytest

from skills._shared.scan import _WORDS
from tests.skills._markdown import section, unwrap
from tests.skills.test_skill_structure import _read_skill

SKILLS = ["tree-upload", "report-export"]

LEAD = (
    "送る前に、送るファイルを機械的に調べた。"
    "外に出してはいけない値かもしれない文字と、人数の少ない群が、次の所にある。"
)
LIMITS = (
    "図の画像の中の文字と、日本語の氏名、社員番号、区切りの無い電話番号は調べていない。"
)
NONE_FOUND = (
    "送る前に、送るファイルを機械的に調べ、外に出してはいけない値かもしれない文字と、"
    "人数の少ない群を探したが、見つからなかった。"
    "文字として探したのは、パスワードや API キー、メールアドレス・電話番号・個人番号、"
    "利用者名を含むパスや社内のホスト名の形をした文字だ。"
)


def _step(skill: str, number: int) -> str:
    return unwrap(section(_read_skill(skill), f"### Step {number}:"))


def _message(skill: str) -> list[str]:
    fenced = re.search(
        r"```\n(.*?)\n```", section(_read_skill(skill), "### Step 3:"), re.S
    )
    assert fenced
    return fenced[1].splitlines()


def _scan_lines(skill: str) -> list[str]:
    """The lines of the message from the lead of the scan to the blank line after it."""
    lines = _message(skill)
    start = next(
        i for i, line in enumerate(lines) if line.startswith("送る前に、送るファイル")
    )
    end = lines.index("", start)
    return lines[start:end]


@pytest.mark.parametrize("skill", SKILLS)
class TestTheGateListsTheScan:
    def test_step_1_keeps_the_scan_the_command_returned(self, skill: str) -> None:
        assert "`scan`" in _step(skill, 1)

    def test_the_lines_are_the_lead_the_entries_and_the_limits(
        self, skill: str
    ) -> None:
        lead, entry, limits = _scan_lines(skill)
        assert lead.startswith(LEAD)
        assert entry == "- {text}"
        assert LIMITS in limits

    def test_the_lead_says_only_the_first_characters_are_shown(
        self, skill: str
    ) -> None:
        assert "値はここに出さず、先頭の数文字だけを出す。" in _scan_lines(skill)[0]

    def test_the_limits_say_a_shape_can_be_taken_for_another(self, skill: str) -> None:
        assert (
            "ID や数の列、0 で始まる日付を、個人番号や電話番号と取り違えることがある"
            in _scan_lines(skill)[2]
        )

    def test_the_lead_says_how_to_find_a_place_without_a_line_number(
        self, skill: str
    ) -> None:
        # A browser shows no line numbers of an HTML file.
        assert (
            "行番号が見えないとき（ブラウザで開いた HTML など）は、"
            "先頭の文字で検索して探してほしい。" in _scan_lines(skill)[0]
        )

    def test_the_lead_counts_nothing(self, skill: str) -> None:
        # A line holds one kind of one place: two kinds on one line are two lines.
        assert "{scan_count}" not in "\n".join(_message(skill))

    def test_the_scan_comes_after_the_delegated_sentences_and_before_the_question(
        self, skill: str
    ) -> None:
        lines = _message(skill)
        scan_at = lines.index(_scan_lines(skill)[0])
        assert lines[0].startswith("任されて「言える」と決めた文")
        assert 2 < scan_at < lines.index("送ってよい？")

    def test_the_count_and_the_lines_come_from_the_scan(self, skill: str) -> None:
        step = _step(skill, 3)
        assert "one line per entry of `scan`, in its order, with its `text`" in step
        assert "Never pick, add or drop a line of the scan yourself" in step

    def test_no_value_is_shown(self, skill: str) -> None:
        assert "Never show or repeat a value the scan found" in _step(skill, 3)

    def test_an_empty_scan_says_nothing_was_found(self, skill: str) -> None:
        step = _step(skill, 3)
        assert "When `scan` is empty" in step
        assert f"{NONE_FOUND}{LIMITS}" in step

    def test_an_empty_scan_names_what_was_looked_for(self, skill: str) -> None:
        # With lines, each line names its kind (scan._WORDS) and the lead names no
        # shape of text; without lines, only this sentence says what was looked for.
        empty = re.search(r"When `scan` is empty[^「]*「([^」]*)」", _step(skill, 3))
        assert empty
        for word in _WORDS.values():
            assert word.removesuffix("の形をした文字") in empty[1]

    def test_the_step_quotes_the_lead_as_the_message_says_it(self, skill: str) -> None:
        quoted = re.search(
            r"The lines from the one that starts 「([^」]*)」", _step(skill, 3)
        )
        assert quoted
        assert _scan_lines(skill)[0].startswith(quoted[1])

    def test_the_scan_neither_changes_the_file_nor_stops_the_send(
        self, skill: str
    ) -> None:
        step = _step(skill, 3)
        assert "never change, mask or leave out anything of the file" in step
        assert "Whatever `scan` lists, ask the question" in step


def test_both_gates_show_the_same_lines() -> None:
    upload, export = (_scan_lines(s) for s in SKILLS)
    assert upload == export


def test_both_gates_word_an_empty_scan_alike() -> None:
    def empty(skill: str) -> str:
        found = re.search(r"When `scan` is empty[^「]*「([^」]*)」", _step(skill, 3))
        assert found
        return found[1]

    assert empty("tree-upload") == empty("report-export")
