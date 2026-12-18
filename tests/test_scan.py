"""The scan of what leaves the machine (Epic 41 US-4).

The scan lists where a text holds the shape of a credential, of personal data or
of a connection value, and where a verdict holds a small group. It never holds
or shows the value it found: a candidate keeps the place, the kind, the count
and the first few characters only (US-4 AC 3).
"""

from __future__ import annotations

import html
import json
import time

import pytest

from insight_blueprint.models.run import CapturedStep, RunCapture, ScanCount, ScanKind
from skills._shared.design_note_read import _verdict_metrics
from skills._shared.notebook_files import Number, parse_verdict
from skills._shared.scan import (
    ScanCandidate,
    counted,
    scan_lines,
    scan_run,
    shown,
    small_groups,
)
from skills._shared.verdict_table import MetricGroup, VerdictMetric

AWS_KEY = "AKIAIOSFODNN7EXAMPLE"
GOOGLE_KEY = "AIza" + "S" * 35
EMAIL = "hanako.yamada@example.co.jp"
# 12 digits whose last digit is the check digit of the individual number.
INDIVIDUAL_NUMBER = "123456789018"


def _kinds(text: str) -> list[ScanKind]:
    return [c.kind for c in scan_lines(text, "f.md")]


class TestCredentials:
    @pytest.mark.parametrize(
        "line",
        [
            f"key = '{AWS_KEY}'",
            f"key = 'ASIA{'B' * 16}'",
            f"api_key={GOOGLE_KEY}",
            "-----BEGIN RSA PRIVATE KEY-----",
            "-----BEGIN PRIVATE KEY-----",
            '{"type": "service_account", "project_id": "p"}',
            "url = 'postgresql://analyst:s3cret@db.example.com:5432/sales'",
        ],
    )
    def test_the_shape_of_a_credential_is_a_secret(self, line: str) -> None:
        assert _kinds(line) == [ScanKind.secret]

    def test_a_connection_string_without_a_password_is_no_secret(self) -> None:
        assert _kinds("url = 'https://example.com/path'") == []


class TestPersonalData:
    @pytest.mark.parametrize(
        "line",
        [
            f"contact {EMAIL}",
            "tel 03-1234-5678",
            "tel 090-1234-5678",
            "tel +81-90-1234-5678",
            f"number {INDIVIDUAL_NUMBER}",
            "number 1234-5678-9018",
        ],
    )
    def test_the_shape_of_personal_data_is_personal(self, line: str) -> None:
        assert _kinds(line) == [ScanKind.personal]

    @pytest.mark.parametrize(
        "line",
        [
            "period 2023-01-15",
            # The same 12 digits with a check digit that does not match.
            "id 123456789012",
            "id 1234567890123",
            "ratio 0.123456789018",
        ],
    )
    def test_a_date_or_an_id_is_not_personal(self, line: str) -> None:
        assert _kinds(line) == []

    def test_the_password_of_a_connection_string_is_no_mail_address(self) -> None:
        assert _kinds("postgresql://analyst:s3cret@db.example.com/sales") == [
            ScanKind.secret
        ]


class TestConnectionValues:
    @pytest.mark.parametrize(
        "line",
        [
            "path = '/Users/hanako/data/sales.csv'",
            "path = '/home/hanako/data/sales.csv'",
            r"path = 'C:\Users\hanako\data\sales.csv'",
            "host = 'warehouse.corp'",
            "host = 'db01.analytics.internal'",
            "host = '10.20.30.40'",
            "host = '192.168.1.5'",
            "host = '172.16.0.9'",
        ],
    )
    def test_a_user_path_or_an_internal_host_is_a_connection_value(
        self, line: str
    ) -> None:
        assert _kinds(line) == [ScanKind.connection]

    @pytest.mark.parametrize(
        "line",
        [
            "path = '.insight/notebooks/LIB-H01_fig01.png'",
            "host = 'www.example.com'",
            "host = '172.32.0.9'",
            "version 1.2.3.4",
        ],
    )
    def test_a_relative_path_or_a_public_host_is_not(self, line: str) -> None:
        assert _kinds(line) == []


class TestCandidates:
    def test_a_candidate_names_the_file_and_the_line(self) -> None:
        (candidate,) = scan_lines(f"a\nb\nkey {AWS_KEY}\n", "reports/LIB.md")
        assert candidate.place == "reports/LIB.md の 3 行目"

    def test_the_mask_shows_at_most_four_characters(self) -> None:
        (candidate,) = scan_lines(AWS_KEY, "f")
        assert candidate.masked == "AKIA…"

    def test_the_mask_shows_at_most_a_quarter_of_a_short_value(self) -> None:
        (candidate,) = scan_lines("ab@cd.jp", "f")
        assert candidate.masked == "ab…"

    def test_the_same_shape_on_one_line_is_counted_once_with_its_count(self) -> None:
        (candidate,) = scan_lines(f"{EMAIL} {EMAIL}", "f")
        assert candidate.count == 2

    def test_no_candidate_holds_the_value(self) -> None:
        text = "\n".join(
            [AWS_KEY, EMAIL, "/Users/hanako/x.csv", "postgresql://a:pw1234@h.jp/d"]
        )
        found = scan_lines(text, "f")
        assert len(found) == 4
        written = json.dumps(shown(found), ensure_ascii=False) + repr(found)
        for value in (AWS_KEY, EMAIL, "hanako", "pw1234"):
            assert value not in written

    def test_a_line_is_read_after_the_unescape_given(self) -> None:
        page = html.escape('{"type": "service_account"}')
        assert scan_lines(page, "f.html", unescape=html.unescape)[0].kind is (
            ScanKind.secret
        )


def _group(name: str, sample_size: str | None) -> MetricGroup:
    return MetricGroup(
        group=(name,),
        value="1.0",
        p=None,
        effect_size=None,
        interval=None,
        sample_size=sample_size,
    )


def _metric(*groups: MetricGroup) -> VerdictMetric:
    return VerdictMetric(
        name="pay_by_team",
        value=None,
        threshold=None,
        p=None,
        passed=None,
        effect_size=None,
        interval=None,
        sample_size=None,
        by=("team",),
        groups=groups,
    )


class TestSmallGroups:
    def test_four_is_under_the_line_and_five_is_not(self) -> None:
        found = small_groups("x", [_metric(_group("a", "4"), _group("b", "5"))])
        assert [c.place for c in found] == [
            "x の指標 pay_by_team の 1 番目の群（標本サイズ 4）"
        ]

    def test_a_huge_size_is_read_at_once(self) -> None:
        started = time.monotonic()
        assert small_groups("x", [_metric(_group("a", "1e999999999"))]) == []
        assert time.monotonic() - started < 5

    def test_a_group_under_the_line_is_a_candidate_without_a_mask(self) -> None:
        found = small_groups(
            "分析設計 HR-H01",
            [_metric(_group("a", "120"), _group("b", "3"), _group("c", "5"))],
        )
        assert found == [
            ScanCandidate(
                kind=ScanKind.small_group,
                place="分析設計 HR-H01 の指標 pay_by_team の 2 番目の群（標本サイズ 3）",
                count=1,
                masked=None,
            )
        ]

    @pytest.mark.parametrize("written", [None, "many", "-1", "NaN", "2.5"])
    def test_a_size_that_is_no_count_is_not_read(self, written: str | None) -> None:
        assert small_groups("x", [_metric(_group("a", written))]) == []

    def test_a_whole_number_written_with_a_point_is_read(self) -> None:
        assert len(small_groups("x", [_metric(_group("a", "3.0"))])) == 1

    def test_the_place_never_holds_the_name_of_the_group(self) -> None:
        (candidate,) = small_groups("x", [_metric(_group("Hanako", "1"))])
        assert "Hanako" not in candidate.place


class TestAMetricNamedWithAValue:
    """A metric whose name holds a shape the scan finds is named by its number."""

    def _named(self, name: str) -> VerdictMetric:
        return VerdictMetric(
            name=name,
            value=None,
            threshold=None,
            p=None,
            passed=None,
            effect_size=None,
            interval=None,
            sample_size=None,
            by=("team",),
            groups=(_group("a", "2"),),
        )

    @pytest.mark.parametrize("name", [f"{EMAIL} の率", "rate_/Users/hanako/x", AWS_KEY])
    def test_the_place_holds_the_number_and_not_the_value(self, name: str) -> None:
        first = self._named("plain")
        (_, candidate) = small_groups("x", [first, self._named(name)])
        assert candidate.place == "x の 2 番目の指標 の 1 番目の群（標本サイズ 2）"
        assert name not in json.dumps(shown([candidate]), ensure_ascii=False)

    def test_the_run_counts_by_the_same_rule(self) -> None:
        verdict = _verdict(
            {
                "metrics": {
                    EMAIL: {"by": ["t"], "groups": [{"group": ["a"], "sample_size": 1}]}
                }
            }
        )
        assert scan_run(verdict, "", None)[3].count == 1


class TestCounted:
    def test_every_kind_is_counted_in_order_even_when_none_was_found(self) -> None:
        found = [
            ScanCandidate(ScanKind.personal, "a", 2, "x…"),
            ScanCandidate(ScanKind.personal, "b", 1, "y…"),
            ScanCandidate(ScanKind.small_group, "c", 1, None),
        ]
        assert counted(found) == [
            ScanCount(kind=ScanKind.secret, count=0),
            ScanCount(kind=ScanKind.personal, count=3),
            ScanCount(kind=ScanKind.connection, count=0),
            ScanCount(kind=ScanKind.small_group, count=1),
        ]


class TestShown:
    def test_each_candidate_is_one_line_of_the_gate(self) -> None:
        (line,) = shown([ScanCandidate(ScanKind.secret, "r.md の 3 行目", 1, "AKIA…")])
        assert line == {
            "kind": "secret",
            "place": "r.md の 3 行目",
            "count": 1,
            "masked": "AKIA…",
            "text": "r.md の 3 行目: パスワードや API キーの形をした文字 1 件"
            "（先頭は AKIA…）",
        }

    def test_a_small_group_line_has_no_mask(self) -> None:
        (line,) = shown(
            [
                ScanCandidate(
                    ScanKind.small_group,
                    "分析設計 X の指標 m の 1 番目の群（標本サイズ 3）",
                    1,
                    None,
                )
            ]
        )
        assert line["text"] == (
            "分析設計 X の指標 m の 1 番目の群（標本サイズ 3）: 人数の少ない群 1 件"
        )


NOTEBOOK = """\"\"\"Design X\"\"\"

# %% imports
import pandas as pd

# %% data_load
raw_df = pd.read_csv("/Users/hanako/secret.csv")
URL = "postgresql://a:pw@db.corp/x"

# %% data_prep
df = raw_df
OWNER = "hanako.yamada@example.co.jp"

# %% analysis
x = 1

# %% viz
figure_manifest = []

# %% verdict
verdict = {}

# %% lineage
pass
"""


def _verdict(document: dict) -> dict:
    return parse_verdict(json.dumps(document, ensure_ascii=False).encode(), "v")


class TestScanRun:
    def test_nothing_to_read_counts_zero_of_every_kind(self) -> None:
        assert [c.count for c in scan_run(None, "", None)] == [0, 0, 0, 0]

    def test_the_code_of_the_note_is_scanned_without_the_data_load_cell(self) -> None:
        counts = {c.kind: c.count for c in scan_run(None, NOTEBOOK, None)}
        assert counts[ScanKind.personal] == 1
        assert counts[ScanKind.connection] == 0
        assert counts[ScanKind.secret] == 0

    def test_a_notebook_out_of_the_contract_gives_no_code_to_scan(self) -> None:
        assert [c.count for c in scan_run(None, f"x = '{AWS_KEY}'\n", None)] == [
            0,
            0,
            0,
            0,
        ]

    def test_the_text_and_the_small_groups_of_the_verdict_are_scanned(self) -> None:
        verdict = _verdict(
            {
                "conclusion": f"ask {EMAIL}",
                "figures": [{"file": "f.png", "title": "/home/hanako/plot"}],
                "metrics": {
                    "pay": {
                        "by": ["team"],
                        "groups": [
                            {"group": ["a"], "value": 1.0, "sample_size": 3},
                            {"group": ["b"], "value": 1.0, "sample_size": 300},
                        ],
                    }
                },
            }
        )
        counts = {c.kind: c.count for c in scan_run(verdict, "", None)}
        assert counts[ScanKind.personal] == 1
        assert counts[ScanKind.connection] == 1
        assert counts[ScanKind.small_group] == 1

    def test_the_numbers_of_the_verdict_are_not_text(self) -> None:
        verdict = {"metrics": {"m": {"value": Number(INDIVIDUAL_NUMBER)}}}
        assert scan_run(verdict, "", None)[1].count == 0

    def test_the_text_of_the_capture_is_scanned(self) -> None:
        # The capture holds no reason of a step (41.3): the text left in it
        # is the names of the functions, cells and tables.
        capture = RunCapture(
            steps=[CapturedStep(rows_before=2, rows_after=1, function_name=AWS_KEY)],
            joins=[],
            declared=[],
            raw_rows=None,
            hypothesis_direction=None,
        )
        counts = {c.kind: c.count for c in scan_run(None, "", capture)}
        assert counts[ScanKind.secret] == 1


class TestALongLineIsReadInLinearTime:
    @pytest.mark.parametrize("line", ["a." * 50000, "1-" * 50000, "a-" * 50000])
    def test_a_line_of_100_kb_is_read_in_a_second(self, line: str) -> None:
        started = time.monotonic()
        scan_lines(line, "f")
        assert time.monotonic() - started < 5


ODD_GROUPS = [
    # No axes: the note shows no table of groups.
    {"m": {"groups": [{"group": ["a"], "sample_size": 2}]}},
    # A row whose names do not fit the axes voids every row.
    {"m": {"by": ["t"], "groups": [{"group": ["a"], "sample_size": 2}, {"group": []}]}},
    {"m": {"by": ["t"], "groups": [{"group": ["a", "b"], "sample_size": 2}]}},
    {"m": {"by": ["t"], "groups": ["a"]}},
    {"m": {"by": ["t"], "groups": [{"group": ["a"], "sample_size": 2}]}},
    {"m": {"by": ["t", "u"], "groups": [{"group": ["a", 1], "sample_size": 1}]}},
]


@pytest.mark.parametrize("metrics", ODD_GROUPS)
def test_the_run_and_the_note_read_the_same_small_groups(metrics: dict) -> None:
    """The record of the runs counts the small groups the analysis note shows."""
    verdict = _verdict({"metrics": metrics})
    shown_in_note = len(small_groups("x", _verdict_metrics(verdict)))
    assert scan_run(verdict, "", None)[3].count == shown_in_note
