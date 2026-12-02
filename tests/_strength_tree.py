"""A synthetic theme with a proposal of a round, for the strength screen (Epic 38).

Every name, sentence and number is made up (a gym that wants fewer members to
leave). ``build`` leaves the tree after round 1 with new results on record;
``propose`` writes the proposal of round 2, three sentences of the subject:

1. rewrites a statement, from the exploration GYM-H01 (a metric with what it
   compares, one without, a figure);
2. adds a statement, from the exploration GYM-H02, whose review is advised;
3. adds a statement, from the confirmation GYM-H03, which has no verdict.

GYM-H04 answers a question no sentence of the subject comes from.

    PYTHONPATH=. python -m tests._strength_tree OUT   # writes OUT and prints the HTML
"""

from __future__ import annotations

import json
import struct
import sys
import zlib
from pathlib import Path

from skills._shared import design_io, tree_io

THEME = "GYM"
ROOT = "GYM-Q01"
SUBJECT = "退会を減らす施策を先に試すか"
EARLY = "退会は入会から日の浅い会員に多かった"
KEPT = "利用の頻度が低い会員ほど退会していた"
COMPARED = "入会から3か月以内とそれ以降の、退会の割合の差"
PAUSE = "休会の制度を使った会員は、使わない会員より退会が少なかった"

# node id -> (question, design id, title, whether the design is a confirmation)
NODES = {
    "GYM-Q02": ("退会は入会後のいつに多いか", "GYM-H01", "入会からの月数と退会", False),
    "GYM-Q03": ("スタッフの声かけは利用を保つか", "GYM-H02", "声かけと翌月の利用", False),
    "GYM-Q04": ("料金プランは退会に効くか", "GYM-H03", "料金プランと退会", True),
    "GYM-Q05": ("休会の制度は退会を減らすか", "GYM-H04", "休会の制度と退会", False),
}  # fmt: skip
_BEFORE_ROUND_1 = {
    "GYM-H01": ["入会から3か月以内の退会が、それ以降より多かった", "週に1回より少ない会員の退会が多かった"],
}  # fmt: skip
_NEW = {
    "GYM-H01": [
        "入会から間もない月の退会が、それ以降の月より多かった",
        "季節による偏りは、まだ数えていない",
        "退会の理由の自由記述は集めていない",
    ],
    "GYM-H02": [
        "入会直後に声をかけた会員は、翌月も利用が続いていた",
        "声をかけた店は限られ、店長の違いと分けられない",
    ],
    "GYM-H03": ["料金プランによる退会の差は小さかった"],
    "GYM-H04": ["休会の制度を使った会員は、使わない会員より退会が少なかった"],
}


def _png() -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\x00\x80\x80\x80"))
        + chunk(b"IEND", b"")
    )


def _record(base_dir: Path, design_id: str, contents: list[str]) -> None:
    for content in contents:
        design_io.append_journal_event(
            design_id, {"type": "evidence", "content": content}, base_dir
        )


def _claim(text: str, *cites: str, **more: object) -> dict:
    return {"kind": "claim", "text": text, "cites": list(cites)} | more


def _other(kind: str, text: str, *cites: str) -> dict:
    return {"kind": kind, "text": text, "cites": list(cites)}


def build(base_dir: Path, *, verdict_of_h03: str | None = None) -> None:
    """The tree after round 1, each analysis run, and the results found since.

    *verdict_of_h03* ends the confirmation with that status; without it the
    confirmation stays ``inconclusive``.
    """
    tree_io.create_tree(
        theme_id=THEME,
        question=SUBJECT,
        aim={
            "kind": "business",
            "decision_maker": "店長",
            "decision": "退会を減らす施策のどれを先に試すか",
        },
        base_dir=base_dir,
    )
    for node_id, (question, design_id, title, confirms) in NODES.items():
        tree_io.add_node(
            THEME,
            question=question,
            parent_question_id=ROOT,
            contribution=f"{title}が分かると、先に試す施策が変わる",
            base_dir=base_dir,
        )
        form = (
            {
                "hypothesis_statement": "料金プランで退会に差がある",
                "hypothesis_background": "安いプランの会員は来なくなりやすいと聞く",
                "metrics": [
                    {"target": "plan_gap", "comparison": "プランの間の退会の割合の差が 2 ポイント以上"}
                ],
            }
            if confirms
            else {
                "analysis_intent": "exploratory",
                "exploration_question": question,
                "exploration_background": f"{title}はまだ数えていない",
                "metrics": [
                    {"target": "churn_gap", "comparison": COMPARED},
                    {"target": "members"},
                ]
                if design_id == "GYM-H01"
                else [],
            }
        )  # fmt: skip
        created = design_io.create_design(
            theme_id=THEME, title=title, base_dir=base_dir, **form
        )
        assert created["id"] == design_id, created["id"]
        tree_io.link_design(THEME, node_id, design_id, base_dir=base_dir)
        design_io.transition_status(design_id, "analyzing", base_dir=base_dir)
    for design_id, contents in _BEFORE_ROUND_1.items():
        _record(base_dir, design_id, contents)
    done = tree_io.answer(
        THEME,
        answers=[
            {"node_id": "GYM-Q02", "statements": [_claim(EARLY, "GYM-H01-E01")]},
            {
                "node_id": ROOT,
                "statements": [
                    _claim(EARLY, "GYM-H01-E01"),
                    _claim(KEPT, "GYM-H01-E02"),
                ],
            },
        ],
        base_dir=base_dir,
    )
    assert not done["violations"], done
    for design_id, contents in _NEW.items():
        _record(base_dir, design_id, contents)
    design_io.transition_status(
        "GYM-H03", verdict_of_h03 or "inconclusive", base_dir=base_dir
    )
    notebooks = base_dir / "notebooks"
    notebooks.mkdir(parents=True, exist_ok=True)
    (notebooks / "GYM-H01_fig01.png").write_bytes(_png())
    (notebooks / "GYM-H01_verdict.json").write_text(
        json.dumps(
            {
                "metrics": {
                    "churn_gap": {"value": 5.0, "sample_size": 1200},
                    "members": {"value": 3400},
                },
                "figures": [
                    {
                        "file": "GYM-H01_fig01.png",
                        "title": "入会からの月数ごとの退会の割合",
                        "axes": "横: 入会からの月数、縦: 退会の割合（%）",
                        "how_to_read": "左の棒が高いほど、入会直後の退会が多い",
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def _variants(
    said: str,
    cites: list[str],
    limit: dict | None,
    not_yet: str,
    *,
    stated: bool = True,
) -> list[dict]:
    return [
        *(
            [{"choice": "stated", "statements": [_claim(said, *cites, strength="stated")]}]
            if stated
            else []
        ),
        {
            "choice": "suggested",
            "statements": [
                _claim(said, *cites, strength="suggested"),
                *([limit] if limit else []),
            ],
        },
        {
            "choice": "undetermined",
            "statements": [_other("undetermined", not_yet, *cites)],
        },
    ]  # fmt: skip


def proposal(*, h03_has_verdict: bool = False) -> dict:
    """The payload of ``tree_io propose`` for round 2."""
    return {
        "answers": [
            {
                "node_id": "GYM-Q02",
                "statements": [
                    _claim(
                        "入会から間もない月の退会が、それ以降の月より多かった",
                        "GYM-H01-E01",
                        "GYM-H01-E03",
                    ),
                    _other(
                        "undetermined", "季節による偏りは、まだ数えていない", "GYM-H01-E04"
                    ),
                    _other(
                        "weakening", "退会の理由の自由記述は集めていない", "GYM-H01-E05"
                    ),
                ],
            },
            {
                "node_id": "GYM-Q03",
                "statements": [
                    _claim(
                        "入会直後に声をかけた会員は、翌月も利用が続いていた",
                        "GYM-H02-E01",
                    )
                ],
            },
            {
                "node_id": "GYM-Q05",
                "statements": [
                    _claim(
                        "休会の制度を使った会員は、使わない会員より退会が少なかった",
                        "GYM-H04-E01",
                    )
                ],
            },
        ],
        "sentences": [
            {
                "replaces": EARLY,
                "variants": _variants(
                    "入会から間もない月の退会が、それ以降の月より多い",
                    ["GYM-H01-E01", "GYM-H01-E03"],
                    _other(
                        "undetermined", "季節による偏りは、まだ数えていない", "GYM-H01-E04"
                    ),
                    "退会が入会から間もない月に多いかは、まだ言えない",
                ),
                "proposed_strength": "suggested",
                "reason": "季節による偏りを、まだ数えていない。",
            },
            {
                "variants": _variants(
                    "入会直後に声をかけた会員は、翌月も利用が続いていた",
                    ["GYM-H02-E01"],
                    _other(
                        "weakening",
                        "声をかけた店は限られ、店長の違いと分けられない",
                        "GYM-H02-E02",
                    ),
                    "声かけの後に利用が続くかは、まだ言えない",
                ),
                "proposed_strength": "suggested",
                "reason": "声をかけた店は限られ、店長の違いと分けられない。",
            },
            {
                "variants": _variants(
                    "料金プランによる退会の差は小さい",
                    ["GYM-H03-E01"],
                    None,
                    "料金プランで退会に差があるかは、まだ言えない",
                    stated=h03_has_verdict,
                ),
                "proposed_strength": "suggested",
                "reason": "差が小さいことを測った結果はあるが、検証の判定は出ていない。",
            },
        ],
        "left_out": {
            "GYM-H01-E05": "主題の文が言うことを測った結果ではない",
            "GYM-H04-E01": "休会の制度は、主題の文でまだ扱っていない",
        },
        "review_advised": ["GYM-H02"],
    }  # fmt: skip


def proposal_below_only() -> dict:
    """The payload of ``tree_io propose`` for a round that changes no sentence of the subject."""
    return {
        "sentences": [],
        "answers": [
            {"node_id": "GYM-Q05", "statements": [_claim(PAUSE, "GYM-H04-E01")]}
        ],
        "left_out": {"GYM-H04-E01": "休会の制度は、主題の文でまだ扱っていない"},
    }


def build_with_proposal(base_dir: Path) -> None:
    build(base_dir)
    written = tree_io.propose(THEME, base_dir=base_dir, **proposal())
    assert written["written"], written


if __name__ == "__main__":
    out = Path(sys.argv[1])
    build_with_proposal(out)
    print(tree_io.render(THEME, base_dir=out)["path"])
