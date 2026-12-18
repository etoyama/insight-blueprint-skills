"""The item of the invariants in a check of the computation (Epic 41, Story 41.6).

``design_io check`` decides it from the record of the runs (ADR-0100): a reader
never answers it. The item is read in the order of the table under the State
Diagram of the DesignDoc of Epic 41, top row first:

1. no run on record points at the files as they are now: differs;
2. a break is left, a declaration has no result of layer C, or the base run
   reads as a difference (``RunLog.standing``): differs;
3. the notebook did not reach its closing call, and nothing is declared:
   not_checkable;
4. else agrees, naming what could not be checked and what an agent fixed.

The sentence of the item is the one the screens show as it is: what to do
about it is said in it, so no screen tells one case from another by itself
(FLOW-0027). Pure: no I/O.
"""

from __future__ import annotations

from collections.abc import Mapping

from insight_blueprint.models.check import CheckItem, CheckResult, CheckSubject
from insight_blueprint.models.design import AnalysisDesign
from insight_blueprint.models.run import (
    DECLARED_KINDS,
    DiffKind,
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
    RunLog,
    RunRecord,
    RunStanding,
)
from skills._shared.declared_words import DECLARED_WORDS
from skills._shared.invariants import AgainKind

# What each kind of invariant is called on the screens. A kind not here is
# named as it is written, so a run of a newer plugin still reads.
KIND_WORDS: Mapping[str, str] = {
    # Layer A: the numbers of the verdict.
    "finite_values": "値が数として書かれているか",
    "interval_bounds": "区間の端",
    "p_value_range": "p 値の範囲",
    "judgment_between_lines": "判定と2本の線",
    "hypothesis_direction": "仮説の向きと主指標の判定",
    "sample_size_integer": "標本サイズが整数か",
    # Layer B: the code of the notebook.
    "join_cardinality": "結合で行が増えないかの指定",
    "expanding_steps": "行が増えると書いた段",
    "no_try": "エラーを握りつぶす try",
    "tracked_row_drops": "記録しないで行を落とす呼び出し",
    "seeded_random": "乱数の種",
    # Layer B: the step records and joins the closing call hands over (41.5).
    "step_chain": "段ごとの行数のつながり",
    "rows_grow_when_declared": "行が増えた段が、増えると書いていたか",
    "join_expectation": "結合のキーの重複",
    # Layer E: the primary metric computed again from its material (41.5).
    "material_value": "主指標の値を材料から計算し直した値",
    "groups_add_up": "グループの合計と全体",
    "denominator_rows": "分母と、印を付けた段の行数",
    # Layer C: the declarations of the design.
    "grain_unique": "キーの重複",
    "grain_no_missing": "キーの欠損",
    "period_within": "期間の外の行",
    "value_range": "値域の外の行",
    "dropped_share": "落とした行の割合",
    "denominator_count": "分母の件数",
    "close_reads_the_notebook_tables": "最後に渡した表",
    # Layer D: the same input run again (41.10).
    AgainKind.same_verdict_again: "同じ入力で実行し直した結果（手元のデータソースだけ）",
    AgainKind.not_run_again_yet: "同じ入力での実行し直し（最新の実行では、まだしていない）",
    AgainKind.source_not_local: "同じ入力での実行し直し（手元に無いデータソースを読むので、しない）",
}

# What each count of ``OBSERVED_NAMES`` is called on the screens.
OBSERVED_WORDS: Mapping[str, str] = {
    "rows": "行数",
    "duplicated": "重複",
    "missing": "欠損",
    "out_of_range": "範囲外",
    "rows_before": "落とす前の行数",
    "rows_after": "落とした後の行数",
    "share": "割合",
    "count": "分母の件数",
    "numbers": "数",
    "non_finite": "数でない値",
    "intervals": "区間",
    "reversed": "端が逆の区間",
    "level_out_of_range": "水準が 0 と 1 の間に無い区間",
    "value_outside": "値が外にある区間",
    "p_values": "p 値",
    "p_out_of_range": "0 から 1 の外の p 値",
    "sample_sizes": "標本サイズ",
    "not_count": "整数でない標本サイズ",
    "misjudged": "合わない判定",
    "joins": "結合",
    "unvalidated": "対応を指定していない結合",
    "expanding_steps": "行が増えると書いた段",
    "without_expansion": "結合も展開も無い段",
    "try_blocks": "try",
    "untracked_drops": "記録の外で行を落とす呼び出し",
    "random_calls": "乱数の呼び出し",
    "unseeded": "種の無い呼び出し",
    "dropped": "落とした行",
    "steps": "段",
    "gaps": "行数がつながらない所",
    "grown": "行が増えた段",
    "undeclared": "増えると書いていない段",
    "unexpected_duplicates": "キーが重複した結合",
    "materials": "材料",
    "unreadable": "読めない材料",
    "mismatched": "材料から計算した値と合わない値",
    "aggregation_differs": "分析設計と違う集約",
    "aggregation_unchecked": "集約の種類を確かめられない値",
    "groups": "グループ",
    "sums_off": "グループの合計が全体と合わない数",
    "denominator_off": "印を付けた段の行数と合わない分母",
    "metrics_moved": "実行し直して値が変わった指標",
    "parts_moved": "実行し直して変わったほかの欄",
    "verdict_unread": "実行し直して書かれなかったか読めなかった verdict",
}

# What an agent changed, by the kind of difference the command told.
DIFF_WORDS: Mapping[DiffKind, str] = {
    DiffKind.F1: "結合で行が増えないかの指定",
    DiffKind.F2: "乱数の種",
    DiffKind.F3: "結果の欄の取り違え",
    DiffKind.outside: "直してよい種類の外の書き換え",
}

_BROKE = "合わなかった"
_NO_MATERIAL = "確かめる材料が、分析コードの結果に無かった（宣言した列が無い、など）"
_RUN_AGAIN = "分析コードを実行し直すと確かめられる。"
_NO_RUN = (
    f"今の分析コード・結果・分析設計で、分析コードを実行した記録が無い。{_RUN_AGAIN}"
)
_NOT_THESE = (
    "分析コードを実行した記録はあるが、最後に実行した後に、"
    f"分析コードか結果か分析設計が書き換わった。{_RUN_AGAIN}"
)
_NOT_TO_THE_END = "分析コードが最後まで走っていない。"
# The question keeps its two answers (design-ask.md), neither of which fixes
# the design: the note says how, and what running again does after (41.11).
_FIX_THE_DESIGN = (
    "分析設計に書いた"
    + "・".join(
        DECLARED_WORDS[k] for k in ("grain_keys", "denominator_count", "ranges")
    )
    + "などが実際のデータと合わないときは、直すのは分析設計のほうで、"
    "直すまでは計算し直しても同じく合わない。分析設計の値は /analysis-design で直す。"
    "直した後に計算し直させると、直した値で確かめ直す。"
)
# Said only when the code knows the declaration is all that broke (FLOW-0027):
# a break the notebook is to fix asks for running again, not for reading.
_READ_AS_IT_IS = (
    "数の確かめで合わなかったのは、分析設計に書いた値だけである。"
    "分析設計の値のほうが違うなら、直すまでは「このまま読む」と答えてよい。"
)


def note_after_a_conclusion(note: str) -> str:
    """*note* as the analysis note shows it once the design has a conclusion.

    The answer ``_READ_AS_IT_IS`` allows is one to the question before the
    conclusion; the check keeps the note it wrote, so the note drops it here.
    """
    return note.replace(_READ_AS_IT_IS, "")


# What a break of layer D comes of (the table of the layers of the DesignDoc).
_EVERY_RUN_OTHERWISE = (
    "種を渡していない乱数や、行の並び順、今日の日付や時刻に頼った計算があると、"
    "実行するたびに数が変わる。"
)
# The same words as design_note_check.INVARIANT_RESULT_WORDS[not_checkable]:
# this one opens the list in the note, that one is the result of the row.
_NOT_READ = "確かめるものが無かった"


def _kind(result: InvariantResult) -> str:
    word = KIND_WORDS.get(result.kind, result.kind)
    return f"{word}（{result.label}）" if result.label else word


def _count(name: str, value: float) -> str:
    # The record of the runs refuses a name not in OBSERVED_NAMES.
    word = OBSERVED_WORDS[name]
    return f"{word} {value} 件" if isinstance(value, int) else f"{word} {value}"


# Kinds whose counts alone do not say what broke: the sentence that does.
# The counts that are not 0 follow it in brackets.
_WHY_BROKEN = {
    # lineage/declared.py::handed_another_table: no declaration is involved.
    "close_reads_the_notebook_tables": "確かめに渡した表が、分析コードの中の同じ名前の表と違う",
    AgainKind.same_verdict_again: "同じ分析コードを同じデータで実行し直すと、結果が変わった",
}
# What may have caused a count that is not 0: said once after the counts.
_AFTER_COUNT = {
    "metrics_moved": _EVERY_RUN_OTHERWISE,
    "parts_moved": _EVERY_RUN_OTHERWISE,
}


def _broken(result: InvariantResult) -> str:
    why = _WHY_BROKEN.get(result.kind)
    if why is not None:
        moved = {n: v for n, v in result.observed.items() if v != 0}
        counts = "、".join(_count(n, v) for n, v in moved.items())
        said = f"{why}（{counts}）" if counts else why
        after = "".join(
            dict.fromkeys(_AFTER_COUNT[n] for n in moved if n in _AFTER_COUNT)
        )
        return f"{_kind(result)}: {_BROKE}。{said}。{after}"
    if not result.observed:
        # 41.3: a declaration that had nothing to be checked against breaks.
        return f"{_kind(result)}: {_BROKE}。{_NO_MATERIAL}。"
    counts = "、".join(_count(n, v) for n, v in result.observed.items())
    return f"{_kind(result)}: {_BROKE}。{counts}。"


def _declared_kinds(design: AnalysisDesign) -> list[str]:
    scope = design.data_scope
    if scope is None:
        return []
    return [
        kind
        for kind, keys in DECLARED_KINDS.items()
        if any(getattr(scope, key, None) is not None for key in keys)
    ]


def _unanswered(design: AnalysisDesign, latest: RunRecord) -> list[str]:
    """The declared kinds of layer C the latest run gives no held or broken for."""
    answered = {
        r.kind
        for r in latest.results
        if r.layer is InvariantLayer.C
        and r.outcome is not InvariantOutcome.not_checkable
    }
    return [kind for kind in _declared_kinds(design) if kind not in answered]


def _since(log: RunLog, latest: RunRecord) -> tuple[RunRecord, str]:
    # RunLog.standing names outside, unexplained and primary_moved only for a
    # run that names its base.
    assert latest.base_run is not None
    base = log.run(latest.base_run)
    return base, f"直す前の分析コード（{base.number} 番目の実行）"


def _of_the_base(
    log: RunLog, latest: RunRecord, standing: RunStanding | None
) -> str | None:
    """What the latest run says against the run the first break showed in.

    None when it says nothing beyond its own breaks: a break left is told by
    the breaks, and a fix that held is told by the note of the item itself.
    """
    match standing:
        case RunStanding.unexplained:
            _, since = _since(log, latest)
            return (
                f"{since}と分析コードも分析設計も同じなのに、合わなかった所が消えた。"
                "実行するたびに結果が変わっている。"
            )
        case RunStanding.primary_moved:
            _, since = _since(log, latest)
            return f"主指標の判定か標本サイズが、{since}と違う。直したことで結論が変わった。"
        case RunStanding.outside:
            base, since = _since(log, latest)
            said = f"{since}から、エージェントが直してよい種類の外の書き換えがある。"
            if base.design_digest != latest.design_digest:
                said += "分析設計を書き換えて実行し直した。"
            if base.notebook_digest != latest.notebook_digest:
                said += (
                    "分析コードを書き換えた（直して通った後の書き換えか、"
                    "エージェントの書き換えで出た合わない所を、"
                    "書き換える前の分析コードに戻して消した）。"
                )
            return said + "書き換えたことに問題が無ければ、このまま読んでよい。"
        case _:
            return None


def _not_these(latest: RunRecord, *, code_current: bool) -> CheckItem:
    """The item for files the latest run did not run all of.

    A run again that wrote no verdict leaves the verdict of the run before
    on file: its break of layer D is said, and the files are said rewritten
    only when the code differs or the run wrote a verdict of its own.
    """
    again = [r for r in latest.broken() if r.layer is InvariantLayer.D]
    if not again:
        return _differs(_NOT_THESE)
    said = "".join(_broken(r) for r in again)
    if not code_current or latest.verdict_digest is not None:
        said += _NOT_THESE
    return _differs(said)


def not_run_again_item(log: RunLog | None) -> CheckItem | None:
    """The difference a conclusion waits on while layer D is not run again yet (US-1 AC 6).

    Read from the kind the latest run holds: a design of local sources whose
    latest run is no run again. None otherwise, a record older than layer D
    included.
    """
    latest = None if log is None else log.latest()
    if latest is None or not any(
        r.kind == AgainKind.not_run_again_yet for r in latest.results
    ):
        return None
    return _differs(
        f"{KIND_WORDS[AgainKind.not_run_again_yet]}。"
        "結論の前に、計算の点検の最初の段で実行し直す。"
    )


def _differs(note: str) -> CheckItem:
    return CheckItem(
        subject=CheckSubject.invariants, result=CheckResult.differs, note=note
    )


def invariants_item(
    design: AnalysisDesign, log: RunLog | None, *, current: bool, code_current: bool
) -> CheckItem:
    """The item of the invariants, from the record of the runs as it is now.

    *log* is ``design_run.load_runs``; *current* is whether its latest run
    points at the verdict, the notebook and the design as they are now
    (``RunLog.is_current``). It is asked before ``standing``: a run that wrote
    no verdict and broke nothing would read as fixed or untouched.
    """
    latest = None if log is None else log.latest()
    if log is None or latest is None:
        return _differs(_NO_RUN)
    if not current:
        return _not_these(latest, code_current=code_current)
    standing = log.standing()
    broken = latest.broken()
    said = [_broken(r) for r in broken]
    of_the_data = [r.layer is InvariantLayer.C and bool(r.observed) for r in broken]
    unanswered = _unanswered(design, latest)
    against_the_base = _of_the_base(log, latest, standing)
    if any(of_the_data):
        said.append(_FIX_THE_DESIGN)
        # A run with a break stands as broken, so against_the_base is None here.
        if all(of_the_data) and not unanswered:
            said.append(_READ_AS_IT_IS)
    if unanswered:
        words = "、".join(KIND_WORDS.get(k, k) for k in unanswered)
        said.append(f"分析設計に書いた{words}を確かめた結果が無い。")
        if not latest.closed:
            said.append(_NOT_TO_THE_END)
    if against_the_base is not None:
        said.append(against_the_base)
    if said:
        return _differs("".join(said))
    note = ""
    if standing is RunStanding.fixed:
        fixed = "、".join(DIFF_WORDS[k] for k in latest.diff_from_base)
        note += (
            "エージェントが直して通った。"
            f"直す前の分析コードは {latest.base_run} 番目の実行で、直したのは{fixed}。"
        )
    if not latest.closed:
        # The fix is told here too: the run that held after it is on record.
        return CheckItem(
            subject=CheckSubject.invariants,
            result=CheckResult.not_checkable,
            note=f"{note}{_NOT_TO_THE_END}段ごとの行数を読む確かめをしていない。",
        )
    unread = list(
        dict.fromkeys(
            _kind(r)
            for r in latest.results
            if r.outcome is InvariantOutcome.not_checkable
        )
    )
    if unread:
        note += f"{_NOT_READ}: {'、'.join(unread)}。"
    return CheckItem(
        subject=CheckSubject.invariants, result=CheckResult.agrees, note=note
    )
