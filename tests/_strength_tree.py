"""A synthetic theme with a proposal of a round, for the strength screen (Epic 38).

Every name, sentence and number is made up (a gym that wants fewer members to
leave). ``build`` leaves the tree after round 1 with new results on record;
``propose`` writes the proposal of round 2, three sentences of the subject:

1. rewrites a statement, from the exploration GYM-H01 (a metric with what it
   compares, one without, a figure);
2. adds a statement, from the exploration GYM-H02, whose review is advised;
3. adds a statement, from the confirmation GYM-H03, which has no verdict and
   whose result goes against its hypothesis.

The proposal also holds how each variant and the kept statement are spoken,
what cannot be said yet (one item for sentence 1, one for 2) and three
expected questions: the first cites the record of the item of sentence 1, the
second a record no item cites.

GYM-H04 answers a question no sentence of the subject comes from.

    PYTHONPATH=. python -m tests._strength_tree OUT   # writes OUT and prints the HTML
"""

from __future__ import annotations

import json
import struct
import sys
import zlib
from pathlib import Path

from skills._shared import design_io, design_journal, proposal_io, tree_io
from skills._shared.strength_read import strength_screen_of
from skills._shared.strength_screen import StrengthScreen
from tests._tree_page import Element, by_id, parse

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
        design_journal.append_journal_event(
            design_id,
            {"type": "evidence", "content": content}
            # The confirmation expected a gap: a small gap goes against it.
            | (
                {"metadata": {"direction": "contradicts"}}
                if design_id == "GYM-H03"
                else {}
            ),
            base_dir,
        )


def _claim(text: str, *cites: str, **more: object) -> dict:
    return {"kind": "claim", "text": text, "cites": list(cites)} | more


def _other(kind: str, text: str, *cites: str) -> dict:
    return {"kind": kind, "text": text, "cites": list(cites)}


def build(
    base_dir: Path, *, verdict_of_h03: str | None = None, raised: bool = False
) -> None:
    """The tree after round 1, each analysis run, and the results found since.

    *verdict_of_h03* ends the confirmation with that status; without it the
    confirmation stays ``inconclusive``. With *raised*, round 1 also wrote the
    two statements ``proposal_raised`` offers for another look: ``OVERSAID``,
    and ``OPEN``, which cites a question that names GYM-Q04.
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
    more: list[dict] = []
    if raised:
        # Its own design, so the ids of the other events stay as they are.
        asked = design_io.create_design(
            theme_id=THEME,
            title="料金プランの下調べ",
            base_dir=base_dir,
            analysis_intent="exploratory",
            exploration_question="料金プランは退会に効くか",
            exploration_background="料金プランはまだ数えていない",
        )
        assert asked["id"] == ASKED_IN, asked["id"]
        tree_io.link_design(THEME, "GYM-Q02", ASKED_IN, base_dir=base_dir)
        design_io.transition_status(ASKED_IN, "analyzing", base_dir=base_dir)
        design_journal.append_journal_event(
            ASKED_IN,
            {"type": "question", "content": "料金プランの影響は GYM-Q04 で調べる"},
            base_dir,
        )
        more = [
            _claim(OVERSAID, "GYM-H01-E02"),
            _other("undetermined", OPEN, f"{ASKED_IN}-E01"),
        ]
    done = tree_io.answer(
        THEME,
        answers=[
            {"node_id": "GYM-Q02", "statements": [_claim(EARLY, "GYM-H01-E01")]},
            {
                "node_id": ROOT,
                "statements": [
                    _claim(EARLY, "GYM-H01-E01"),
                    _claim(KEPT, "GYM-H01-E02"),
                    *more,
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
    spoken: tuple[str, str, str],
    *,
    stated: bool = True,
) -> list[dict]:
    """*spoken* is how the stated, the suggested and the undetermined variant are said."""
    return [
        *(
            [
                {
                    "choice": "stated",
                    "statements": [_claim(said, *cites, strength="stated")],
                    "spoken": spoken[0],
                }
            ]
            if stated
            else []
        ),
        {
            "choice": "suggested",
            "spoken": spoken[1],
            "statements": [
                _claim(said, *cites, strength="suggested"),
                *([limit] if limit else []),
            ],
        },
        {
            "choice": "undetermined",
            "statements": [_other("undetermined", not_yet, *cites)],
            "spoken": spoken[2],
        },
    ]  # fmt: skip


ASKED_IN = "GYM-H05"
OVERSAID = "週に1回より少ない会員は、すぐに退会する"
OVERSAID_WHY = "記録は退会が多かったことまでで、すぐに退会するとは言っていない"
OPEN = "料金プランが退会に効くかは、まだ決められない"
KEPT_SPOKEN = "利用の頻度が低い会員ほど、退会していました。"
SEASON = "季節による偏りを、まだ数えていない"
MANAGER = "声かけの効果か、店長の違いか"
ASKED_SEASON = "季節のせいではないの？"
ASKED_LEAVING = "声かけで退会は減るんだよね？"
ASKED_PRICE = "料金を下げても、退会は減らないということ？"
SMALL_GAP = "料金プランによる退会の差は小さかった"


def _asked(
    question: str,
    bears_on: int,
    cite: str,
    stated: str,
    suggested: str,
    undetermined: str,
    *,
    stated_too: bool = True,
) -> dict:
    answers = {"suggested": suggested, "undetermined": undetermined}
    return {
        "question": question,
        "bears_on": bears_on,
        "answers": ({"stated": stated} if stated_too else {}) | answers,
        "cites": [cite],
    }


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
                "node_id": "GYM-Q04",
                "statements": [_claim(SMALL_GAP, "GYM-H03-E01")],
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
        "spoken_kept": {KEPT: KEPT_SPOKEN},
        "not_yet": [
            {
                "text": SEASON,
                "how_to_find_out": "入会の多い季節と少ない季節に分けて数える",
                "cites": ["GYM-H01-E04"],
                "bears_on": [1],
            },
            {
                "text": MANAGER,
                "how_to_find_out": "同じ店の中で、声をかけた会員とかけない会員を比べる",
                "cites": ["GYM-H02-E02"],
                "bears_on": [2],
            },
        ],
        "expected_questions": [
            _asked(
                ASKED_SEASON,
                1,
                "GYM-H01-E04",
                "季節による偏りは、まだ数えていません。",
                "その可能性は残ります。季節による偏りは、まだ数えていません。",
                "季節による偏りは、まだ数えていません。",
            ),
            _asked(
                ASKED_LEAVING,
                2,
                "GYM-H02-E01",
                "見えているのは、翌月も利用が続いていたところまでです。",
                "見えているのは、翌月も利用が続いていたところまでです。",
                "声かけの後に利用が続くかも、まだ言えません。",
            ),
            _asked(
                ASKED_PRICE,
                3,
                "GYM-H03-E01",
                "分かったのは、料金プランによる退会の差が小さかったことまでです。",
                "分かったのは、料金プランによる退会の差が小さかったことまでです。",
                "料金プランで退会に差があるかは、まだ言えません。",
                stated_too=h03_has_verdict,
            ),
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
                    (
                        "退会は、入会から間もない月に多く起きています。",
                        "退会は、入会から間もない月に多そうです。季節による偏りは、まだ数えていません。",
                        "退会が入会から間もない月に多いかは、まだ言えません。",
                    ),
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
                    (
                        "入会直後に声をかけた会員は、翌月も利用が続いていました。",
                        "入会直後に声をかけた会員は、翌月も利用が続いていたようです。ただ、声をかけた店は限られています。",
                        "声かけの後に利用が続くかは、まだ言えません。",
                    ),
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
                    (
                        "料金プランによる退会の差は、小さいです。",
                        "料金プランによる退会の差は、小さそうです。",
                        "料金プランで退会に差があるかは、まだ言えません。",
                    ),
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


def proposal_raised() -> dict:
    """The payload of ``tree_io propose`` on ``build(raised=True, verdict_of_h03=...)``.

    Sentence 3 rewrites ``OPEN``, whose question is analysed since; sentence 4
    rewrites ``OVERSAID``, which seems to say more than its record.
    """
    payload = proposal(h03_has_verdict=True)
    payload["sentences"][2] |= {
        "replaces": OPEN,
        "raised_for": {"kind": "analysed_since"},
    }
    payload["sentences"].append(
        {
            "replaces": OVERSAID,
            "raised_for": {"kind": "says_more", "why": OVERSAID_WHY},
            "variants": _variants(
                "週に1回より少ない会員は、退会が多い",
                ["GYM-H01-E02"],
                None,
                "週に1回より少ない会員の退会が多いかは、まだ言えない",
                (
                    "週に1回より少ない会員は、退会が多いです。",
                    "週に1回より少ない会員は、退会が多そうです。",
                    "週に1回より少ない会員の退会が多いかは、まだ言えません。",
                ),
            ),
            "proposed_strength": "suggested",
            "reason": "1つの集計だけで、ほかの店では確かめていない。",
        }
    )
    return payload


def proposal_below_only() -> dict:
    """The payload of ``tree_io propose`` for a round that changes no sentence of the subject."""
    return {
        "sentences": [],
        "answers": [
            {"node_id": "GYM-Q05", "statements": [_claim(PAUSE, "GYM-H04-E01")]}
        ],
        "left_out": {"GYM-H04-E01": "休会の制度は、主題の文でまだ扱っていない"},
    }


def page(base_dir: Path) -> str:
    """The tree page of GYM, rendered again."""
    return Path(tree_io.render(THEME, base_dir=base_dir)["path"]).read_text("utf-8")


def section(base_dir: Path, section_id: str = "strength") -> Element:
    """A section of the tree page: the screen, or what is kept once confirmed."""
    return by_id(parse(page(base_dir)), section_id)


def screen(base_dir: Path) -> StrengthScreen:
    shown = strength_screen_of(THEME, base_dir)
    assert shown is not None
    return shown


def chat(base_dir: Path, reply: dict | None = None) -> dict:
    return tree_io.chat(THEME, reply=reply, base_dir=base_dir)


def build_with_proposal(base_dir: Path) -> None:
    build(base_dir)
    written = proposal_io.propose(THEME, base_dir=base_dir, **proposal())
    assert written["written"], written


def build_with_raised(base_dir: Path) -> None:
    build(base_dir, verdict_of_h03="rejected", raised=True)
    written = proposal_io.propose(THEME, base_dir=base_dir, **proposal_raised())
    assert written["written"], written


if __name__ == "__main__":
    out = Path(sys.argv[1])
    build_with_proposal(out)
    print(tree_io.render(THEME, base_dir=out)["path"])
