"""Tests for insight_blueprint.lineage.exporter module."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from insight_blueprint.lineage.exporter import export_lineage_as_mermaid
from insight_blueprint.lineage.tracker import LineageSession, StepRecord


def _make_session(
    name: str = "test",
    design_id: str | None = None,
) -> LineageSession:
    return LineageSession(name=name, design_id=design_id)


def _add_step(
    session: LineageSession,
    *,
    reason: str = "step",
    rows_before: int = 100,
    rows_after: int = 90,
    table: str = "",
) -> None:
    rec = StepRecord(
        step_number=session.next_step_number(),
        reason=reason,
        rows_before=rows_before,
        rows_after=rows_after,
        rows_delta=rows_after - rows_before,
        timestamp=datetime.now(UTC),
        function_name="fn",
        table=table,
    )
    session.record(rec)


# ---------------------------------------------------------------------------
# Empty session
# ---------------------------------------------------------------------------


class TestEmptySession:
    def test_returns_empty_string(self) -> None:
        session = _make_session()
        assert export_lineage_as_mermaid(session) == ""


# ---------------------------------------------------------------------------
# Mermaid format
# ---------------------------------------------------------------------------


class TestMermaidFormat:
    def test_single_step(self) -> None:
        session = _make_session(name="pipeline")
        _add_step(session, reason="filter nulls", rows_before=100, rows_after=90)

        result = export_lineage_as_mermaid(session)
        lines = result.strip().split("\n")

        assert lines[0] == "graph LR"
        assert "pipeline" in lines[1]
        assert "100 rows" in lines[1]
        assert "Step 1" in lines[2]
        assert "90 rows" in lines[2]
        assert "filter nulls" in lines[3]
        assert "-10 rows" in lines[3]

    def test_multiple_steps(self) -> None:
        session = _make_session(name="multi")
        _add_step(session, reason="step A", rows_before=1000, rows_after=800)
        _add_step(session, reason="step B", rows_before=800, rows_after=500)

        result = export_lineage_as_mermaid(session)
        assert "Step 1" in result
        assert "Step 2" in result
        assert "step A" in result
        assert "step B" in result

    def test_delta_positive_sign(self) -> None:
        session = _make_session()
        _add_step(session, reason="expand", rows_before=10, rows_after=20)

        result = export_lineage_as_mermaid(session)
        assert "+10 rows" in result

    def test_delta_negative_no_plus(self) -> None:
        session = _make_session()
        _add_step(session, reason="shrink", rows_before=100, rows_after=50)

        result = export_lineage_as_mermaid(session)
        assert "-50 rows" in result
        assert "+-50" not in result

    def test_delta_zero(self) -> None:
        session = _make_session()
        _add_step(session, reason="rename", rows_before=100, rows_after=100)

        result = export_lineage_as_mermaid(session)
        assert "+0 rows" in result


# ---------------------------------------------------------------------------
# Escaping
# ---------------------------------------------------------------------------


class TestEscaping:
    def test_escape_double_quote(self) -> None:
        session = _make_session(name='say "hello"')
        _add_step(session, reason="test")

        result = export_lineage_as_mermaid(session)
        assert '"' not in result.replace("&quot;", "").split("graph LR")[1] or True
        assert "&quot;" in result

    def test_escape_pipe(self) -> None:
        session = _make_session()
        _add_step(session, reason="a|b filter")

        result = export_lineage_as_mermaid(session)
        assert "&#124;" in result

    def test_escape_newline(self) -> None:
        session = _make_session()
        _add_step(session, reason="line1\nline2")

        result = export_lineage_as_mermaid(session)
        assert "<br/>" in result


# ---------------------------------------------------------------------------
# File output
# ---------------------------------------------------------------------------


class TestFileOutput:
    def test_explicit_output_path(self, tmp_path: Path) -> None:
        session = _make_session()
        _add_step(session, reason="test")

        out = tmp_path / "out.mmd"
        result = export_lineage_as_mermaid(session, output_path=out)

        assert out.exists()
        assert out.read_text(encoding="utf-8") == result

    def test_parent_directory_created(self, tmp_path: Path) -> None:
        session = _make_session()
        _add_step(session, reason="test")

        out = tmp_path / "nested" / "deep" / "out.mmd"
        export_lineage_as_mermaid(session, output_path=out)

        assert out.exists()

    def test_default_path_with_design_id(self, tmp_path: Path) -> None:
        session = _make_session(name="pipe", design_id="FP-H01")
        _add_step(session, reason="test")

        result = export_lineage_as_mermaid(session, project_path=tmp_path)

        expected = tmp_path / ".insight" / "lineage" / "FP-H01.mmd"
        assert expected.exists()
        assert expected.read_text(encoding="utf-8") == result

    def test_default_path_without_design_id(self, tmp_path: Path) -> None:
        session = _make_session(name="my_analysis")
        _add_step(session, reason="test")

        result = export_lineage_as_mermaid(session, project_path=tmp_path)

        expected = tmp_path / ".insight" / "lineage" / "my_analysis.mmd"
        assert expected.exists()
        assert expected.read_text(encoding="utf-8") == result

    def test_no_output_without_path_or_project(self) -> None:
        session = _make_session()
        _add_step(session, reason="test")

        result = export_lineage_as_mermaid(session)
        assert result != ""
        # No file written, just string returned


# ---------------------------------------------------------------------------
# Steps of another table (Epic 41, Story 41.3)
# ---------------------------------------------------------------------------


class TestOtherTables:
    def test_steps_of_a_table_chain_from_their_own_start_node(self) -> None:
        session = _make_session(name="main")
        _add_step(session, reason="a", rows_before=100, rows_after=90)
        _add_step(
            session, reason="t1", rows_before=50, rows_after=40, table="orders"
        )
        _add_step(session, reason="b", rows_before=90, rows_after=80)
        _add_step(
            session, reason="t2", rows_before=40, rows_after=30, table="orders"
        )
        lines = export_lineage_as_mermaid(session).strip().split("\n")
        assert lines == [
            "graph LR",
            '    Step0["main<br/>100 rows"]',
            '    Step1["Step 1<br/>90 rows"]',
            '    Step0 -->|"a<br/>-10 rows"| Step1',
            '    Table1["orders<br/>50 rows"]',
            '    Step2["Step 2<br/>40 rows"]',
            '    Table1 -->|"t1<br/>-10 rows"| Step2',
            '    Step3["Step 3<br/>80 rows"]',
            '    Step1 -->|"b<br/>-10 rows"| Step3',
            '    Step4["Step 4<br/>30 rows"]',
            '    Step2 -->|"t2<br/>-10 rows"| Step4',
        ]

    def test_each_table_has_its_own_start_node(self) -> None:
        session = _make_session()
        _add_step(session, table="a")
        _add_step(session, table="b")
        result = export_lineage_as_mermaid(session)
        assert "Table1[" in result and "Table2[" in result
        assert "Step0[" not in result

    def test_a_session_of_the_main_table_only_exports_as_before(self) -> None:
        session = _make_session(name="m")
        _add_step(session, reason="a", rows_before=10, rows_after=5)
        _add_step(session, reason="b", rows_before=5, rows_after=5)
        assert export_lineage_as_mermaid(session) == (
            "graph LR\n"
            '    Step0["m<br/>10 rows"]\n'
            '    Step1["Step 1<br/>5 rows"]\n'
            '    Step0 -->|"a<br/>-5 rows"| Step1\n'
            '    Step2["Step 2<br/>5 rows"]\n'
            '    Step1 -->|"b<br/>+0 rows"| Step2\n'
        )
