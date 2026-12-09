"""Tests of the delegation record: ``tree_io delegate``, ``end-delegation`` and ``position``.

Epic 39 US-1 (ADR-0085, ADR-0086): the scope the analyst delegated is written by
a command, kept in ``.insight/themes/{theme_id}_delegation.yaml``, and read by
the position of the walk. Synthetic data only.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from ruamel.yaml import YAML

from insight_blueprint.models.common import JST
from skills._shared import delegation_io, tree_delegation, tree_io
from skills._shared.delegation_io import delegate, end_delegation
from skills._shared.tree_delegation import delegation_path, load_delegation
from tests.tree_io._support import _add, _judged, _run_cli

NOT_DELEGATED = {"state": "none", "gates": [], "until": None}
TWO_ROUNDS = {"kind": "rounds", "rounds": 2}


@pytest.fixture
def started(tree: Path) -> Path:
    """LIB-Q02 under the root, named by the start decision."""
    _add(tree)
    tree_io.decide(
        "LIB", kind="start", node_id="LIB-Q02", reason="最初に", base_dir=tree
    )
    return tree


def _delegation(base: Path) -> dict:
    return tree_io.position("LIB", base_dir=base)["delegation"]


def _deepen(base: Path) -> None:
    tree_io.decide(
        "LIB", kind="deepen", node_id="LIB-Q02", reason="続ける", base_dir=base
    )


def _saved(base: Path) -> dict:
    return YAML(typ="safe").load(delegation_path("LIB", base).read_text("utf-8"))


class TestTheScopeIsARecordThePositionReads:
    """AC 3."""

    def test_nothing_is_delegated_until_the_command_wrote_it(
        self, started: Path
    ) -> None:
        """What the chat said is in no file: the position reads none."""
        assert _delegation(started) == NOT_DELEGATED

    def test_the_position_reads_the_gates_in_force(self, started: Path) -> None:
        delegate(
            "LIB", gates=["strength", "endings"], until=TWO_ROUNDS, base_dir=started
        )

        assert _delegation(started) == {
            "state": "active",
            "gates": ["endings", "strength"],
            "until": TWO_ROUNDS,
        }

    def test_the_command_gives_back_what_the_position_reads(
        self, started: Path
    ) -> None:
        written = delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=started)

        assert written == _delegation(started)

    def test_the_record_is_one_file_of_the_theme(self, started: Path) -> None:
        delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=started)

        assert delegation_path("LIB", started) == (
            started / "themes" / "LIB_delegation.yaml"
        )
        saved = _saved(started)
        assert saved["theme_id"] == "LIB"
        assert [s["gates"] for s in saved["scopes"]] == [["endings"]]

    def test_a_theme_without_a_decision_delegates_nothing(self, tree: Path) -> None:
        """No round is walked yet, and the first decision would count as a round."""
        with pytest.raises(ValueError, match="no decision"):
            delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=tree)
        assert not delegation_path("LIB", tree).exists()

    def test_a_theme_without_a_tree_delegates_nothing(self, insight: Path) -> None:
        with pytest.raises(ValueError, match="no question tree"):
            delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=insight)

    @pytest.mark.parametrize(
        ("gates", "until"),
        [
            ([], TWO_ROUNDS),
            (["external_send"], TWO_ROUNDS),
            (["endings"], {"kind": "rounds", "rounds": 0}),
            (["endings"], {"kind": "forever"}),
        ],
    )
    def test_a_scope_that_does_not_read_is_refused_and_nothing_is_written(
        self, started: Path, gates: list[str], until: dict
    ) -> None:
        with pytest.raises(ValueError):
            delegate("LIB", gates=gates, until=until, base_dir=started)
        assert not delegation_path("LIB", started).exists()

    def test_a_record_that_does_not_read_names_its_file(self, started: Path) -> None:
        path = delegation_path("LIB", started)
        path.write_text("theme_id: LIB\nscopes: []\n", "utf-8")

        with pytest.raises(ValueError, match=r"LIB_delegation\.yaml"):
            load_delegation("LIB", started)

    def test_a_record_of_another_theme_is_refused(self, started: Path) -> None:
        delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=started)
        path = delegation_path("LIB", started)
        path.write_text(path.read_text("utf-8").replace("LIB", "GYM"), "utf-8")

        with pytest.raises(ValueError, match="does not match the file name"):
            load_delegation("LIB", started)


class TestTheScopeEnds:
    """AC 2: once the scope ended, no gate is delegated."""

    def test_rounds_end_with_that_many_decisions(self, started: Path) -> None:
        delegate("LIB", gates=["next_question"], until=TWO_ROUNDS, base_dir=started)

        _deepen(started)
        assert _delegation(started)["state"] == "active"
        _deepen(started)

        assert _delegation(started) == {
            "state": "finished",
            "gates": [],
            "until": TWO_ROUNDS,
        }

    def test_a_time_ends_when_it_comes(
        self, started: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        at = datetime.now(tz=JST) + timedelta(hours=3)
        delegate(
            "LIB",
            gates=["endings"],
            until={"kind": "time", "at": at.isoformat()},
            base_dir=started,
        )
        assert _delegation(started)["state"] == "active"

        monkeypatch.setattr(tree_delegation, "now_jst", lambda: at)

        assert (_delegation(started)["state"], _delegation(started)["gates"]) == (
            "finished",
            [],
        )

    def test_an_end_already_reached_delegates_nothing(self, started: Path) -> None:
        past = datetime.now(tz=JST) - timedelta(minutes=1)

        with pytest.raises(ValueError, match="already reached"):
            delegate(
                "LIB",
                gates=["endings"],
                until={"kind": "time", "at": past.isoformat()},
                base_dir=started,
            )
        assert not delegation_path("LIB", started).exists()


class TestTheAnalystTakesTheJudgmentsBack:
    """AC 4."""

    def test_after_the_end_no_gate_is_delegated(self, started: Path) -> None:
        delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=started)

        ended = end_delegation("LIB", base_dir=started)

        assert ended == {"state": "stopped", "gates": [], "until": TWO_ROUNDS}
        assert _delegation(started) == ended

    def test_ending_twice_leaves_the_record_as_it_was(self, started: Path) -> None:
        delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=started)
        end_delegation("LIB", base_dir=started)
        saved = _saved(started)

        assert end_delegation("LIB", base_dir=started)["state"] == "stopped"
        assert _saved(started) == saved

    def test_ending_a_scope_that_reached_its_end_writes_nothing(
        self, started: Path
    ) -> None:
        """The record keeps that the scope ran out, not that the analyst stopped it."""
        delegate(
            "LIB",
            gates=["next_question"],
            until={"kind": "rounds", "rounds": 1},
            base_dir=started,
        )
        judgment_id = _judged(started, "next_question", ["LIB-Q02"])
        tree_io.decide(
            "LIB",
            kind="deepen",
            node_id="LIB-Q02",
            reason="続ける",
            delegated=judgment_id,
            base_dir=started,
        )
        assert _delegation(started)["state"] == "finished"
        saved = _saved(started)

        assert end_delegation("LIB", base_dir=started)["state"] == "finished"
        assert _saved(started) == saved
        assert _delegation(started)["state"] == "finished"

    def test_ending_what_was_never_delegated_writes_nothing(
        self, started: Path
    ) -> None:
        assert end_delegation("LIB", base_dir=started) == NOT_DELEGATED
        assert not delegation_path("LIB", started).exists()

    def test_delegating_again_keeps_the_scope_before(self, started: Path) -> None:
        delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=started)
        end_delegation("LIB", base_dir=started)

        delegate(
            "LIB",
            gates=["strength"],
            until={"kind": "subject_answered"},
            base_dir=started,
        )

        scopes = _saved(started)["scopes"]
        assert [s["gates"] for s in scopes] == [["endings"], ["strength"]]
        assert _delegation(started)["gates"] == ["strength"]

    def test_delegating_anew_ends_the_scope_in_force(self, started: Path) -> None:
        delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=started)

        delegate("LIB", gates=["strength"], until=TWO_ROUNDS, base_dir=started)

        first, second = _saved(started)["scopes"]
        assert first["ended_at"] == second["started_at"]
        assert "ended_at" not in second
        assert _delegation(started)["gates"] == ["strength"]


class TestTheCommandLine:
    def test_delegate_reads_the_scope_from_stdin(self, started: Path) -> None:
        done = _run_cli(
            started,
            "delegate",
            "--theme",
            "LIB",
            payload={"gates": ["endings", "strength"], "until": TWO_ROUNDS},
        )

        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout)["state"] == "active"
        position = _run_cli(started, "position", "--theme", "LIB")
        assert json.loads(position.stdout)["delegation"]["gates"] == [
            "endings",
            "strength",
        ]

    def test_end_delegation_takes_no_payload(self, started: Path) -> None:
        delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=started)

        done = _run_cli(started, "end-delegation", "--theme", "LIB")

        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout) == {
            "state": "stopped",
            "gates": [],
            "until": TWO_ROUNDS,
        }

    def test_a_scope_that_does_not_read_is_an_error_not_a_crash(
        self, started: Path
    ) -> None:
        done = _run_cli(
            started, "delegate", "--theme", "LIB", payload={"gates": ["endings"]}
        )

        assert done.returncode == 1
        assert done.stderr.startswith("tree_io: ")
        assert "Traceback" not in done.stderr


def test_the_writers_hold_the_write_lock(
    started: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0062: a scope written between a read and a write would be lost."""
    held: list[Path] = []
    real = delegation_io.write_lock

    def recording(base_dir: Path):
        held.append(base_dir)
        return real(base_dir)

    monkeypatch.setattr(delegation_io, "write_lock", recording)

    delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=started)
    end_delegation("LIB", base_dir=started)

    assert held == [started, started]


class TestAClockThatWentBack:
    """The record a command writes always reads again: nothing else can repair it."""

    @pytest.fixture
    def earlier(self, started: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=started)
        before = datetime.now(tz=JST) - timedelta(minutes=5)
        monkeypatch.setattr(delegation_io, "now_jst", lambda: before)
        return started

    def test_ending_leaves_a_record_that_reads(self, earlier: Path) -> None:
        assert end_delegation("LIB", base_dir=earlier)["state"] == "stopped"
        assert _delegation(earlier)["state"] == "stopped"

    def test_delegating_after_an_end_leaves_a_record_that_reads(
        self, started: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        delegate("LIB", gates=["endings"], until=TWO_ROUNDS, base_dir=started)
        end_delegation("LIB", base_dir=started)
        before = datetime.now(tz=JST) - timedelta(minutes=5)
        monkeypatch.setattr(delegation_io, "now_jst", lambda: before)

        delegate("LIB", gates=["strength"], until=TWO_ROUNDS, base_dir=started)

        assert _delegation(started)["gates"] == ["strength"]

    def test_delegating_anew_leaves_a_record_that_reads(self, earlier: Path) -> None:
        delegate("LIB", gates=["strength"], until=TWO_ROUNDS, base_dir=earlier)

        assert _delegation(earlier)["gates"] == ["strength"]
        assert len(_saved(earlier)["scopes"]) == 2
