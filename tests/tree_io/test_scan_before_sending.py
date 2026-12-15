"""The commands that write a file to send scan it (Epic 41 US-4 AC 1-4).

``tree_io render --upload`` and ``tree_io report`` scan the very text they
wrote, and the groups of the designs they hold, and return the candidates as
``scan``: the gate of ``/tree-upload`` and ``/report-export`` lists them beside
the approval. The scan changes nothing and stops nothing.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from skills._shared import tree_io
from tests.tree_io._support import _entry, _run_cli
from tests.tree_io.test_render_design import _write_verdict
from tests.tree_io.test_report import answered  # noqa: F401 — a fixture

EMAIL = "hanako.yamada@example.co.jp"
VERDICT = {
    "conclusion": "期限切れは減った",
    "metrics": {
        "期限切れ率": {
            "by": ["館"],
            "groups": [
                # A name of a group that went from the data into the tables.
                {"group": [f"本館 {EMAIL}"], "value": 0.1, "sample_size": 300},
                {"group": ["分館"], "value": 0.3, "sample_size": 3},
            ],
        }
    },
    "figures": [],
}


@pytest.fixture
def leaking(answered: Path) -> Path:  # noqa: F811 — the fixture imported above
    _write_verdict(answered, "LIB-H01", VERDICT)
    # The report holds the tables of the designs of answered nodes only.
    result = tree_io.answer(
        "LIB",
        answers=[
            _entry("LIB-Q01", "期限切れは152件"),
            _entry("LIB-Q02", "期限切れは152件"),
        ],
        base_dir=answered,
    )
    assert result["written"], result
    return answered


def _texts(result: dict) -> list[str]:
    return [line["text"] for line in result["scan"]]


class TestThePageToUpload:
    def test_it_lists_the_candidates_of_the_page_and_the_small_groups(
        self, leaking: Path
    ) -> None:
        result = tree_io.render("LIB", upload=True, base_dir=leaking)
        kinds = [line["kind"] for line in result["scan"]]
        assert "personal" in kinds
        assert "small_group" in kinds

    def test_a_place_in_the_page_names_the_file_from_the_project(
        self, leaking: Path
    ) -> None:
        result = tree_io.render("LIB", upload=True, base_dir=leaking)
        (personal,) = [s for s in result["scan"] if s["kind"] == "personal"]
        assert personal["place"].startswith(".insight/themes/LIB_tree_upload.html の ")

    def test_a_small_group_is_named_by_its_design_and_row(self, leaking: Path) -> None:
        result = tree_io.render("LIB", upload=True, base_dir=leaking)
        assert (
            "分析設計 LIB-H01 の指標 期限切れ率 の 2 番目の群（標本サイズ 3）: "
            "人数の少ない群 1 件"
        ) in _texts(result)

    def test_the_value_is_never_returned(self, leaking: Path) -> None:
        result = tree_io.render("LIB", upload=True, base_dir=leaking)
        assert EMAIL not in json.dumps(result, ensure_ascii=False)

    def test_the_page_is_not_changed_by_the_scan(self, leaking: Path) -> None:
        result = tree_io.render("LIB", upload=True, base_dir=leaking)
        assert EMAIL in Path(result["path"]).read_text("utf-8")

    def test_the_page_of_this_machine_is_not_scanned(self, leaking: Path) -> None:
        assert "scan" not in tree_io.render("LIB", base_dir=leaking)

    def test_the_command_prints_the_scan(self, leaking: Path) -> None:
        done = _run_cli(leaking, "render", "--theme", "LIB", "--upload")
        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout)["scan"]


class TestTheReport:
    def test_it_lists_the_candidates_of_the_report_and_the_small_groups(
        self, leaking: Path
    ) -> None:
        result = tree_io.report("LIB", base_dir=leaking)
        assert result["written"], result
        places = [line["place"] for line in result["scan"]]
        assert any(p.startswith(".insight/reports/LIB.md の ") for p in places)
        assert any(p.startswith("分析設計 LIB-H01 の指標") for p in places)

    def test_the_value_is_never_returned_and_the_report_keeps_it(
        self, leaking: Path
    ) -> None:
        result = tree_io.report("LIB", base_dir=leaking)
        assert EMAIL not in json.dumps(result, ensure_ascii=False)
        assert EMAIL in Path(result["path"]).read_text("utf-8")

    def test_a_report_with_nothing_to_list_says_so_with_an_empty_scan(
        self,
        answered: Path,  # noqa: F811 — the fixture imported above
    ) -> None:
        assert tree_io.report("LIB", base_dir=answered)["scan"] == []
