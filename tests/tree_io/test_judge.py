"""Tests of ``tree_io judge``: the reason of a delegated judgment is written with it.

Epic 39 US-3 (ADR-0086): a judgment the dialogue agent answers for the analyst is
a record with its reason, so the analyst can trace who decided and why. A reason
that states a number no cited event holds is refused. Synthetic data only.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from ruamel.yaml import YAML

from skills._shared import tree_io
from skills._shared.delegation_io import delegate, end_delegation, judge
from skills._shared.tree_check import NUMBER_FIX
from skills._shared.tree_delegation import delegation_path, load_delegation
from tests.tree_io._support import ALL_GATES, _run_cli, passing_checks


def _reason(**over: object) -> dict:
    data: dict = {
        "problem": "取消を含めるか決める",
        "options": ["含める", "除く"],
        "deciding_criterion": "取消後の34.6%で見る",
        "cites": ["LIB-H01-E01"],
    }
    return data | over


def _judge(base: Path, gate: str, targets: list[str], **over: object) -> dict:
    return judge(
        "LIB",
        gate=gate,
        targets=targets,
        reason=_reason(**over),
        checks=passing_checks(gate, targets) if gate != "endings" else [],
        base_dir=base,
    )


def _bytes(base: Path) -> bytes:
    return delegation_path("LIB", base).read_bytes()


class TestAJudgmentIsWrittenWithItsReason:
    def test_the_judgment_is_written_with_the_next_id_and_its_reason(
        self, delegated: Path
    ) -> None:
        written = _judge(delegated, "endings", ["LIB-H01", "LIB-H02"])

        assert written["id"] == "LIB-J01"
        assert (written["gate"], written["targets"]) == (
            "endings",
            ["LIB-H01", "LIB-H02"],
        )
        assert written["reason"] == _reason()

    def test_it_lands_in_the_current_scope_and_reads_back(
        self, delegated: Path
    ) -> None:
        written = _judge(delegated, "endings", ["LIB-H01"])

        record = load_delegation("LIB", delegated)
        assert record is not None
        assert (
            record.current().judgments[0].model_dump(mode="json") | {"held_back": []}
            == written
        )
        assert (
            written["created_at"]
            == record.current().judgments[0].created_at.isoformat()
        )

    def test_ids_count_on_across_scopes(self, delegated: Path) -> None:
        _judge(delegated, "endings", ["LIB-H01"])
        delegate(
            "LIB",
            gates=ALL_GATES,
            until={"kind": "rounds", "rounds": 5},
            base_dir=delegated,
        )

        assert _judge(delegated, "endings", ["LIB-H02"])["id"] == "LIB-J02"

        record = load_delegation("LIB", delegated)
        assert record is not None
        assert [len(s.judgments) for s in record.scopes] == [1, 1]

    def test_a_scope_without_a_judgment_is_saved_as_it_was(
        self, delegated: Path
    ) -> None:
        saved = YAML(typ="safe").load(_bytes(delegated).decode("utf-8"))

        assert "judgments" not in saved["scopes"][0]

    def test_a_reason_whose_numbers_are_all_cited_is_written(
        self, delegated: Path
    ) -> None:
        written = _judge(
            delegated, "endings", ["LIB-H01"], problem="期限切れ152件をどう見るか"
        )

        assert written["id"] == "LIB-J01"


class TestAJudgmentThatIsNotDelegatedIsRefused:
    def test_nothing_delegated(self, world: Path) -> None:
        with pytest.raises(ValueError, match="not delegated"):
            _judge(world, "endings", ["LIB-H01"])
        assert not delegation_path("LIB", world).exists()

    def test_the_analyst_took_the_judgments_back(self, delegated: Path) -> None:
        end_delegation("LIB", base_dir=delegated)
        before = _bytes(delegated)

        with pytest.raises(ValueError, match="asked instead"):
            _judge(delegated, "endings", ["LIB-H01"])
        assert _bytes(delegated) == before

    def test_the_scope_finished(self, world: Path) -> None:
        tree_io.decide(
            "LIB", kind="start", node_id="LIB-Q02", reason="最初に", base_dir=world
        )
        delegate(
            "LIB",
            gates=ALL_GATES,
            until={"kind": "rounds", "rounds": 1},
            base_dir=world,
        )
        tree_io.decide(
            "LIB", kind="deepen", node_id="LIB-Q02", reason="続ける", base_dir=world
        )

        with pytest.raises(ValueError, match="not delegated"):
            _judge(world, "endings", ["LIB-H01"])

    def test_a_gate_the_scope_does_not_hold(self, world: Path) -> None:
        tree_io.decide(
            "LIB", kind="start", node_id="LIB-Q02", reason="最初に", base_dir=world
        )
        delegate(
            "LIB",
            gates=["strength"],
            until={"kind": "rounds", "rounds": 5},
            base_dir=world,
        )

        with pytest.raises(ValueError, match="not delegated"):
            _judge(world, "endings", ["LIB-H01"])

    def test_a_gate_that_is_never_delegated(self, delegated: Path) -> None:
        with pytest.raises(ValueError, match="external_send"):
            _judge(delegated, "external_send", ["LIB-H01"])


class TestTheTargetsFitTheGate:
    @pytest.mark.parametrize("gate", ["handover_check", "endings"])
    def test_a_design_linked_in_the_tree_is_a_target(
        self, delegated: Path, gate: str
    ) -> None:
        assert _judge(delegated, gate, ["LIB-H02"])["targets"] == ["LIB-H02"]

    @pytest.mark.parametrize("gate", ["handover_check", "endings"])
    @pytest.mark.parametrize("target", ["LIB-H09", "LIB-Q02", "3"])
    def test_a_design_not_linked_is_refused(
        self, delegated: Path, gate: str, target: str
    ) -> None:
        with pytest.raises(ValueError, match="targets"):
            _judge(delegated, gate, [target])

    def test_the_round_the_confirmation_writes_is_the_target_of_strength(
        self, delegated: Path
    ) -> None:
        assert _judge(delegated, "strength", ["1"])["targets"] == ["1"]

    @pytest.mark.parametrize("target", ["0", "2", "LIB-Q01", "LIB-H01"])
    def test_any_other_round_is_refused(self, delegated: Path, target: str) -> None:
        with pytest.raises(ValueError, match="targets"):
            _judge(delegated, "strength", [target])

    def test_a_node_of_the_tree_is_the_target_of_next_question(
        self, delegated: Path
    ) -> None:
        assert _judge(delegated, "next_question", ["LIB-Q03"])["targets"] == ["LIB-Q03"]

    @pytest.mark.parametrize("target", ["LIB-Q09", "LIB-H01", "1"])
    def test_a_name_that_is_no_node_is_refused(
        self, delegated: Path, target: str
    ) -> None:
        with pytest.raises(ValueError, match="targets"):
            _judge(delegated, "next_question", [target])

    def test_targets_named_twice_are_refused(self, delegated: Path) -> None:
        with pytest.raises(ValueError, match="twice"):
            _judge(delegated, "endings", ["LIB-H01", "LIB-H01"])


class TestTheReasonIsRequiredAndChecked:
    def test_no_reason_is_refused_and_nothing_is_written(self, delegated: Path) -> None:
        before = _bytes(delegated)

        with pytest.raises(ValueError, match="reason"):
            judge(
                "LIB",
                gate="endings",
                targets=["LIB-H01"],
                reason={},
                base_dir=delegated,
            )
        assert _bytes(delegated) == before

    def test_one_option_is_refused(self, delegated: Path) -> None:
        with pytest.raises(ValueError, match="options"):
            _judge(delegated, "endings", ["LIB-H01"], options=["含める"])

    def test_a_cite_of_another_theme_is_refused_before_any_journal_is_read(
        self, delegated: Path
    ) -> None:
        with pytest.raises(ValueError, match="cite"):
            _judge(delegated, "endings", ["LIB-H01"], cites=["../GYM-H01-E01"])

    def test_a_number_no_cited_event_holds_gives_violations_and_writes_nothing(
        self, delegated: Path
    ) -> None:
        before = _bytes(delegated)

        result = _judge(
            delegated, "endings", ["LIB-H01"], problem="期限切れ999件をどう見るか"
        )

        assert [(v["kind"], v["text"]) for v in result["violations"]] == [
            ("number-not-cited", "999")
        ]
        assert "fix" in result["violations"][0]
        assert _bytes(delegated) == before

    def test_a_cited_event_that_does_not_exist_gives_violations(
        self, delegated: Path
    ) -> None:
        result = _judge(delegated, "endings", ["LIB-H01"], cites=["LIB-H01-E09"])

        # A cite that does not exist holds no number, so the criterion's 34.6 follows.
        assert [(v["kind"], v["text"]) for v in result["violations"]] == [
            ("missing-event", "LIB-H01-E09"),
            ("number-not-cited", "34.6"),
        ]

    def test_a_number_in_a_reason_that_cites_nothing_gives_violations(
        self, delegated: Path
    ) -> None:
        before = _bytes(delegated)

        result = _judge(delegated, "endings", ["LIB-H01"], cites=[])

        assert [(v["kind"], v["text"]) for v in result["violations"]] == [
            ("number-not-cited", "34.6")
        ]
        assert _bytes(delegated) == before

    def test_a_short_id_of_a_linked_design_is_refused_with_its_full_id(
        self, delegated: Path
    ) -> None:
        """#398: the refusal names the full id of this theme, never a placeholder."""
        before = _bytes(delegated)

        result = _judge(
            delegated, "endings", ["LIB-H01"], problem="H02 の結果を取消後で見るか"
        )

        assert [(v["kind"], v["text"]) for v in result["violations"]] == [
            ("number-not-cited", "02")
        ]
        fix = result["violations"][0]["fix"]
        assert "write its full id, LIB-H02" in fix and "<THEME>" not in fix
        assert _bytes(delegated) == before

    def test_the_reason_rewritten_as_the_fix_says_is_written(
        self, delegated: Path
    ) -> None:
        _judge(delegated, "endings", ["LIB-H01"], problem="H02 の結果を取消後で見るか")

        written = _judge(
            delegated, "endings", ["LIB-H01"], problem="LIB-H02 の結果を取消後で見るか"
        )

        assert written["id"] == "LIB-J01"

    def test_a_short_id_of_a_design_not_linked_is_not_told_to_write_it_in_full(
        self, delegated: Path
    ) -> None:
        # LIB-H07 is on no node, so its full id is counted as well (ADR-0065).
        result = _judge(
            delegated, "endings", ["LIB-H01"], problem="H07 の結果を取消後で見るか"
        )
        in_full = _judge(
            delegated, "endings", ["LIB-H01"], problem="LIB-H07 の結果を取消後で見るか"
        )

        assert result["violations"][0]["fix"] == NUMBER_FIX
        assert [(v["kind"], v["text"]) for v in in_full["violations"]] == [
            ("number-not-cited", "07")
        ]

    def test_a_reason_without_a_number_is_written_without_a_cite(
        self, delegated: Path
    ) -> None:
        written = _judge(
            delegated,
            "endings",
            ["LIB-H01"],
            deciding_criterion="取消は延長で変わらない",
            cites=[],
        )

        assert written["reason"]["cites"] == []

    def test_a_number_in_an_option_is_held_to_the_cites_too(
        self, delegated: Path
    ) -> None:
        result = _judge(
            delegated, "endings", ["LIB-H01"], options=["含める", "77件に絞る"]
        )

        assert [v["text"] for v in result["violations"]] == ["77"]


class TestTheCommand:
    def _run(self, base: Path, payload: dict):
        return _run_cli(base, "judge", "--theme", "LIB", payload=payload)

    def _payload(self, **over: object) -> dict:
        return {
            "gate": "endings",
            "targets": ["LIB-H01"],
            "reason": _reason(),
        } | over

    def test_it_prints_the_judgment_written(self, delegated: Path) -> None:
        run = self._run(delegated, self._payload())

        assert run.returncode == 0, run.stderr
        assert json.loads(run.stdout)["id"] == "LIB-J01"

    def test_violations_exit_3_and_write_nothing(self, delegated: Path) -> None:
        before = _bytes(delegated)

        run = self._run(
            delegated,
            self._payload(reason=_reason(problem="期限切れ999件")),
        )

        assert run.returncode == 3
        assert json.loads(run.stdout)["violations"]
        assert _bytes(delegated) == before

    def test_a_short_design_id_exits_3_and_the_fix_names_the_full_id(
        self, delegated: Path
    ) -> None:
        run = self._run(
            delegated, self._payload(reason=_reason(problem="H02 の結果を見るか"))
        )

        assert run.returncode == 3
        fix = json.loads(run.stdout)["violations"][0]["fix"]
        assert "write its full id, LIB-H02" in fix and "<THEME>" not in fix

    def test_a_judgment_not_delegated_exits_1(self, delegated: Path) -> None:
        end_delegation("LIB", base_dir=delegated)

        run = self._run(delegated, self._payload())

        assert run.returncode == 1
        assert "not delegated" in run.stderr

    def test_a_payload_without_a_reason_exits_1(self, delegated: Path) -> None:
        run = self._run(delegated, {"gate": "endings", "targets": ["LIB-H01"]})

        assert run.returncode == 1


class TestTheChecksAreWrittenWithTheJudgment:
    """ADR-0088 5: a review by an agent that did not write the designs is kept on the judgment."""

    _ON_THE_DENOMINATOR = {
        "text": "分母に取消した予約が入っている",
        "touches": ["denominator"],
    }

    def _checks(self, kind: str, flagged: list[str]) -> list[dict]:
        return [
            {
                "kind": kind,
                "target": t,
                "points": [self._ON_THE_DENOMINATOR] if t in flagged else [],
            }
            for t in ["LIB-H01", "LIB-H02"]
        ]

    @pytest.mark.parametrize(
        ("gate", "kind"),
        [("handover_check", "design_review"), ("endings", "result_review")],
    )
    def test_the_targets_a_check_held_back_are_printed(
        self, delegated: Path, gate: str, kind: str
    ) -> None:
        written = judge(
            "LIB",
            gate=gate,
            targets=["LIB-H01", "LIB-H02"],
            reason=_reason(),
            checks=self._checks(kind, ["LIB-H02"]),
            base_dir=delegated,
        )

        assert written["held_back"] == ["LIB-H02"]
        stored = load_delegation("LIB", delegated).judgment(written["id"])
        assert (
            stored.check_of("LIB-H02").points[0].text
            == "分母に取消した予約が入っている"
        )

    def test_nothing_is_held_back_when_every_check_passed(
        self, delegated: Path
    ) -> None:
        written = judge(
            "LIB",
            gate="endings",
            targets=["LIB-H01"],
            reason=_reason(),
            checks=[],
            base_dir=delegated,
        )

        assert written["held_back"] == []

    def test_the_check_before_handing_over_without_a_review_is_refused(
        self, delegated: Path
    ) -> None:
        with pytest.raises(ValueError, match="design_review"):
            judge(
                "LIB",
                gate="handover_check",
                targets=["LIB-H01"],
                reason=_reason(),
                base_dir=delegated,
            )
        assert load_delegation("LIB", delegated).judgments() == []

    def test_checks_run_from_the_command_line(self, delegated: Path) -> None:
        payload = {
            "gate": "handover_check",
            "targets": ["LIB-H01", "LIB-H02"],
            "reason": _reason(),
            "checks": self._checks("design_review", ["LIB-H01"]),
        }

        result = _run_cli(delegated, "judge", "--theme", "LIB", payload=payload)

        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["held_back"] == ["LIB-H01"]
