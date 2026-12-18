"""The words of the precheck on the check before a hand-over (Epic 40).

The record of each design is said in these words on the page and in what
``tree_io handover`` gives the driver for the chat, so the two say a fix and a
reason alike. ``tree_words`` reads the mark and the fixes from here to say a
delegated judgment.
"""

from __future__ import annotations

import json

from insight_blueprint.models.check import CheckSubject
from insight_blueprint.models.precheck import (
    BIGQUERY_READ_SECONDS,
    LOCAL_READ_SECONDS,
    ColumnProfile,
    FieldChange,
    NotProbed,
    NotProbedReason,
    SelfCheckLens,
)
from skills._shared.declared_words import DECLARED_WORDS, NOT_WRITTEN, declared_value
from skills._shared.design_note import SECTION_WORDS
from skills._shared.design_note_check import CHECK_SUBJECT_WORDS
from skills._shared.design_note_words import step_text
from skills._shared.handover import AskWhy, HandoverRow
from skills._shared.handover_words import HANDOVER_ROW_WORDS

PROBE_ROW = "データの確かめ"
SELF_CHECK_ROW = "出す前の読み直し"
SCOPE_CHANGED_MARK = "データに合わせて範囲を直した"
# A design whose precheck is not done shows this in both rows, and no figure.
PRECHECK_STATE_WORDS = {
    "no_record": "エージェントは、この分析設計が読むデータをまだ確かめていない。",
    "no_self_check": (
        "エージェントはデータを確かめたが、分析設計をまだ読み直していない。"
    ),
    "stale": (
        "確かめた後に分析設計かデータの確かめが変わった。"
        "エージェントが確かめ直すまで、結果は出さない。"
    ),
}
PROBE_COLUMN_HEADS = ("列", "最小", "最大", "空の数", "値の種類の数")
NO_VALUE = "無し"
LENS_WORDS = {
    SelfCheckLens.denominator: HANDOVER_ROW_WORDS[HandoverRow.denominator],
    SelfCheckLens.grain: HANDOVER_ROW_WORDS[HandoverRow.grain],
    SelfCheckLens.primary_metric: HANDOVER_ROW_WORDS[HandoverRow.metric],
    SelfCheckLens.data_fit: "読む期間・対象・列がデータにあるか",
    SelfCheckLens.census_inference: "全件のデータに検定や信頼区間を使っていないか",
}
RESULT_WORDS = {
    "agrees": "食い違いなし",
    "fixed": "直した",
    "not_checkable": "確かめられなかった（確かめていないデータソースがある）",
}
CHANGES_HEADS = ("欄", "直す前", "直した後")
CHANGES_CAPTION = "この観点で直した所（エージェントが読み直すたびに足し、消さない）"
PRECHECK_LEAD = (
    f"「{PROBE_ROW}」は、エージェントが分析設計を書いた後に読み取った、"
    "分析設計が読むデータソースの行数と、列ごとの最小・最大・空の数・値の種類の数である。"
    f"「{SELF_CHECK_ROW}」は、エージェントが分析設計をデータと見比べて読み直した結果で、"
    "直した欄は直す前と後を並べる。"
    f"「{SCOPE_CHANGED_MARK}」は、エージェントが「{LENS_WORDS[SelfCheckLens.data_fit]}」を見て"
    "分析設計を直したか、どの点を見たときでもデータソースか、"
    "対象・期間などの読む範囲を直した分析設計に付く。"
    f"直した欄は「{SELF_CHECK_ROW}」の表で読む。"
)
# Why a design waits for the analyst though the check is delegated (handover.AskWhy).
ASK_ANALYST_LEAD = "次の分析設計は、分析を任せる前の確認が任されていても、エージェントが任せずに残し、分析者に聞く。"
ASK_WHY_WORDS = {
    AskWhy.left_for_analyst: (
        "任せる前のレビューが、分母・粒度・主指標か、直した範囲に触れる点を挙げた。"
    ),
    AskWhy.scope_changed: (
        "データに合わせて範囲を直した分析設計で、範囲を直すことは任されていない。"
    ),
}
PRECHECK_WAITING = (
    "エージェントがまだ確かめ終えていない分析設計がある。"
    "確かめ終えるまで、エージェントはこの確認への答えを求めない。"
)
UPLOAD_PROBE_NOTE = (
    "列ごとの最小・最大・空の数・値の種類の数は、アップロードするページには載せない。"
    "手元のページで読む。"
)
CONFIG_FILE = ".insight/config.yaml"
_REASON_WORDS = {
    NotProbedReason.unsupported: "この種類のデータソースは、データの確かめが読めない",
    NotProbedReason.unreadable: "読めなかった。ファイルか表が無いか、開けなかった",
    NotProbedReason.outside_project: (
        "catalog に書かれたファイルが、分析のリポジトリの外にある"
    ),
    NotProbedReason.hidden_file: (
        "catalog に書かれたファイルが、隠しファイルか隠しフォルダの下にある"
    ),
    NotProbedReason.not_a_data_file: (
        "catalog に書かれたファイルの名前が、CSV のもの（.csv、.tsv、.txt）でない"
    ),
    NotProbedReason.no_estimate: "読む量を見積もれなかった",
    NotProbedReason.timed_out: (
        f"読み取りが、時間の上限（手元のデータソースは {LOCAL_READ_SECONDS // 60} 分、"
        f"BigQuery は {BIGQUERY_READ_SECONDS // 60} 分）までに終わらなかった"
    ),
    NotProbedReason.project_not_listed: (
        f"この BigQuery の project は、{CONFIG_FILE} の "
        "probe.bigquery_projects（読んでよい project の一覧）に無い"
    ),
}
_BYTE_UNITS = ("B", "KB", "MB", "GB", "TB", "PB")


def byte_size(size: int) -> str:
    """*size* bytes in the largest unit of 1000 it reaches, to one decimal place."""
    value, unit = float(size), _BYTE_UNITS[0]
    for unit in _BYTE_UNITS:
        if value < 1000 or unit == _BYTE_UNITS[-1]:
            break
        value /= 1000
    return f"{value:.1f}".removesuffix(".0") + f" {unit}"


def _bytes(size: int) -> str:
    return f"{byte_size(size)}（{size:,} バイト）"


def not_probed_text(not_probed: NotProbed) -> str:
    """Why a source was not read, in a sentence: what is not known, and why."""
    if not_probed.reason is NotProbedReason.over_limit:
        estimate, limit = not_probed.estimate or 0, not_probed.limit or 0
        # A limit of 0 is no limit written: nothing costly is read (ADR-0098).
        why = (
            f"読む量の見積もり {_bytes(estimate)}が、上限 {_bytes(limit)}以上だった"
            if limit
            else f"読む量の見積もりは {_bytes(estimate)}。読んでよい量の上限を "
            f"{CONFIG_FILE} の probe.max_bytes_processed に書いていない"
        )
    else:
        why = _REASON_WORDS[not_probed.reason]
    return f"確かめていない（{why}）。"


def rows_text(rows: int) -> str:
    return f"{rows:,}行"


def columns_summary(count: int) -> str:
    """The fold of the figures of each column, with how many columns."""
    return f"列ごとの最小・最大・空の数・値の種類の数（{count}列）"


def profile_cells(column: ColumnProfile) -> tuple[str, str, str, str, str]:
    """A column of the probe as its row says it, the cells in ``PROBE_COLUMN_HEADS`` order."""

    def shown(value: object) -> str:
        return NO_VALUE if value is None else str(value)

    kinds = NO_VALUE if column.distinct is None else f"{column.distinct:,}"
    if column.values:
        kinds += "（" + "、".join(str(v) for v in column.values) + "）"
    return (
        column.name,
        shown(column.min),
        shown(column.max),
        f"{column.nulls:,}",
        kinds,
    )


# The fields a self-check may fix, as the check names them: a row of the check
# by its row's word, the others by what the analysis note calls them.
_CHANGE_LABELS = {
    "title": "題",
    "hypothesis_statement": "検証仮説",
    "hypothesis_background": "検証仮説の背景",
    "exploration_question": "探索の問い",
    "exploration_background": "探索の背景",
    "metrics": CHECK_SUBJECT_WORDS[CheckSubject.metrics],
    "explanatory": SECTION_WORDS["explanatory"],
    "chart": HANDOVER_ROW_WORDS[HandoverRow.chart],
    "source_ids": HANDOVER_ROW_WORDS[HandoverRow.sources],
    "methodology": HANDOVER_ROW_WORDS[HandoverRow.method],
    "methodology.method": HANDOVER_ROW_WORDS[HandoverRow.method],
    "methodology.steps": HANDOVER_ROW_WORDS[HandoverRow.extraction],
    "data_scope": "・".join(
        HANDOVER_ROW_WORDS[r]
        for r in (HandoverRow.population, HandoverRow.grain, HandoverRow.denominator)
    ),
    "data_scope.population": HANDOVER_ROW_WORDS[HandoverRow.population],
    "data_scope.grain": HANDOVER_ROW_WORDS[HandoverRow.grain],
    "data_scope.denominator": HANDOVER_ROW_WORDS[HandoverRow.denominator],
    # A data_fit fix of a declared key (Epic 41 US-3 AC 6), as the note names it.
    **{f"data_scope.{key}": word for key, word in DECLARED_WORDS.items()},
}


def change_label(field: str) -> str:
    """The field a fix moved, in the analyst's word; a field without one, as written.

    A key the scope keeps but the machine does not read is named by itself, as
    the analysis note lists it (declared_words).
    """
    if field in _CHANGE_LABELS:
        return _CHANGE_LABELS[field]
    return field.removeprefix("data_scope.")


def _declared_key(field: str) -> str | None:
    """The declared key a fix of *field* moved, or None for any other field."""
    key = field.removeprefix("data_scope.")
    return key if key != field and key in DECLARED_WORDS else None


def _scope_part(key: str, value: object) -> str:
    # A declared key as the note says it; a sentence as written, without the
    # full stop that parts the keys; anything else as JSON, as the fix rows say it.
    if key in DECLARED_WORDS:
        said = declared_value(key, value)
    elif isinstance(value, str):
        said = value.rstrip("。")
    else:
        said = json.dumps(value, ensure_ascii=False)
    return f"{change_label(f'data_scope.{key}')}: {said}"


def _item_text(field: str, item: object) -> str:
    if field == "methodology.steps":
        return step_text(item)
    if field == "data_scope" and isinstance(item, dict):
        # A value may hold 「、」 itself (two grain keys), so keys part by 「。」.
        return "。".join(_scope_part(key, value) for key, value in item.items())
    if isinstance(item, dict | list):
        return json.dumps(item, ensure_ascii=False)
    return str(item)


def change_texts(change: FieldChange) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The values before and after a fix, each as the lines the page and the chat say.

    A list fixed in some of its items says only the items that left it and those
    that came in, so a metric whose filter narrowed is not lost among the others.
    """
    was, now = change.before, change.after
    key = _declared_key(change.field)
    if key is not None:
        # Said whole, as the note says it: the grain keys are one value.
        def whole(value: object) -> tuple[str, ...]:
            return (NOT_WRITTEN,) if value is None else (declared_value(key, value),)

        return whole(was), whole(now)
    cut = False
    if isinstance(was, list) and isinstance(now, list):
        gone = [i for i in was if i not in now]
        came = [i for i in now if i not in was]
        # Moved only in its order: the order is what changed, so both are said whole.
        if gone or came:
            was, now, cut = gone, came, True

    def lines(value: object) -> tuple[str, ...]:
        if value == [] and cut:
            # Nothing left, or nothing came in, beside the items that stayed.
            return (NO_VALUE,)
        if value is None or value == [] or value == "":
            return (NOT_WRITTEN,)
        items = value if isinstance(value, list) else [value]
        return tuple(_item_text(change.field, i) for i in items)

    return lines(was), lines(now)
