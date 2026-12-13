"""The words a question tree shows the analyst, and what the legend says of them.

A word belongs here when it is said in two places or more: on the page
(``tree_render``) and in the report (``theme_report``), in two sections of the
page, or on the page and in the legend that explains it. So does every phrasing
that counts a reflection round or a revision of the subject. A sentence only
one section says stays with that section and takes its words from here. A word
is then changed in one place (ADR-0055).

Each table holds the word next to what the legend says it means, and the legend
is built here from the same names, so it cannot drift from the page.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from enum import StrEnum

from insight_blueprint.models.analysis_stage import AnalysisStage
from insight_blueprint.models.check import CheckSubject
from insight_blueprint.models.delegation import (
    CheckKind,
    DelegatedGate,
    DelegatedJudgment,
    Delegation,
    JudgmentCheck,
)
from insight_blueprint.models.design import DesignForm, DesignStatus
from insight_blueprint.models.precheck import (
    ColumnProfile,
    FieldChange,
    NotProbed,
    NotProbedReason,
    SelfCheckLens,
)
from insight_blueprint.models.proposal import StrengthChoice
from insight_blueprint.models.tree import (
    AimKind,
    Answer,
    AnswerStatement,
    Progress,
    QuestionTree,
    StatementKind,
    Strength,
    TreeDecision,
    TreeDecisionKind,
)
from skills._shared._html import Html, el, join
from skills._shared.delegated_words import (
    NOT_IN_RECORD,
    NOT_PASSED,
    NOTHING_FOUND,
    JudgmentRow,
    delegated_mark,
)
from skills._shared.design_note import (
    FIGURES_HEADING,
    INTENT_LABEL,
    SCOPE_WORDS,
    SECTION_WORDS,
)
from skills._shared.design_note_check import (
    CHECK_HEADING,
    CHECK_LEAVES,
    CHECK_SUBJECT_WORDS,
    CHECK_WHAT,
)
from skills._shared.design_note_words import (
    EVENT_WORDS,
    intent_words_of,
    status_word,
    step_text,
)
from skills._shared.handover import (
    COMPARED_ROWS,
    Absent,
    AskWhy,
    ChartPlan,
    HandoverRow,
)
from skills._shared.source_probe import BIGQUERY_READ_SECONDS, LOCAL_READ_SECONDS
from skills._shared.tree_changes import ChangeKind

# The words the page says of the subject (ADR-0055); YAML and code say root.
SUBJECT = "主題"


# A reflection round and a revision of the subject, as the analyst counts them:
# the page never says 回 N. "{round}" is a number on a page and "N" in the legend.
_NTH = "{round}回目"
_REFLECTION = f"{_NTH}の振り返り"
_BEFORE_REVISION = f"見直す前の{SUBJECT}への答え"
_THIS_QUESTION = "この論点"

CHANGES_HEADING = "前の振り返りから変わったこと"

# The headings and link texts of the page that the legend names.
COUNTS_HEADING = "進捗の数"
NEXT_QUESTION_HEADING = "次に調べる論点"
NEXT_CANDIDATES_HEADING = "次の候補"
CURRENT_ANSWER_HEADING = "現時点の答え"
DESIGN_TAG = "分析設計・"
OPEN_EVIDENCE = "根拠を開く"
OPEN_NOTE = "分析ノートを開く"
BACK_TO_TREE = "論点ツリーへ戻る"


def reflection(round: int) -> str:
    """A reflection round as the analyst counts it."""
    return _REFLECTION.format(round=round)


def _reflection_named() -> re.Pattern[str]:
    head, tail = _REFLECTION.split("{round}")
    return re.compile(rf"{re.escape(head)}(?<![0-9])(?P<n>\d+){re.escape(tail)}")


# A reflection round named in a sentence in the words of ``reflection``, its N
# as ``n``: the tree check does not count that N as a number (ADR-0065).
REFLECTION_NAMED = _reflection_named()
REFLECTION_OF_N = _REFLECTION.format(round="N")


def changes_title(before: int, now: int) -> str:
    """The heading of what an answer changed, with the two rounds it compares."""
    return f"{CHANGES_HEADING}（{_NTH.format(round=before)} → {reflection(now)}）"


def left_as_written(latest: int, round: int) -> str:
    """That the rounds after *round*, up to *latest*, left an answer as it is."""
    return (
        f"最新の振り返りは{_NTH.format(round=latest)}で、"
        f"{_NTH.format(round=round)}より後の振り返りでは、"
        "この答えを書き直していない。"
    )


def when_decided(round: int) -> str:
    """When a decision was taken: before any reflection, or after one."""
    return "振り返りの前" if round == 0 else f"{reflection(round)}の後"


def whose_answer(subject: bool) -> str:
    """Whose answer a section speaks of: the subject's, or this question's."""
    return f"{SUBJECT}への" if subject else f"{_THIS_QUESTION}の"


def revision_name(revision: int) -> str:
    """Which subject a revision is, counted by the times the subject was revised."""
    if revision == 1:
        return f"最初の{SUBJECT}"
    return f"{_NTH.format(round=revision - 1)}の見直しの後の{SUBJECT}"


def before_revision(tree: QuestionTree, revision: int) -> str | None:
    """What an answer to *revision* of the subject is, when the subject was revised since.

    The page names no revision by number: the analyst counts the times the
    subject was revised, and hears of it only once it was.
    """
    if revision >= tree.current_revision().revision:
        return None
    if len(tree.root_revisions) == 2:
        return _BEFORE_REVISION
    return f"{_NTH.format(round=revision)}の見直しの前の{SUBJECT}への答え"


AIM_LABELS = {
    AimKind.business: (
        ("決める人", "decision_maker"),
        ("決めること", "decision"),
    ),
    AimKind.research: (
        ("想定読者", "audience"),
        ("主張の範囲", "claim_scope"),
    ),
}


# Which marks an answer gets is decided by the page context; the enum lives
# here because the table of its words is keyed by it.
class Mark(StrEnum):
    """What a reader must notice about the current answer of a node."""

    changed = "changed"
    first = "first"
    before_root_change = "before_root_change"
    violating = "violating"


# Each table holds the word shown on the page and what the legend says it means,
# so the legend cannot drift from the page.
PROGRESS_WORDS = {
    Progress.not_started: ("未着手", "分析設計を結んでいない。"),
    Progress.investigating: (
        "調べている",
        "結んだ分析設計に、終わっていないものがある。",
    ),
    Progress.stopped: ("止めた", "結んだ分析設計をすべて止めた。"),
    Progress.analyzed: (
        "分析済み",
        "結んだ分析設計が、止めたものを除いてすべて終わっている。",
    ),
}


# Where each analysis stands (ADR-0061 6), in the words the analyst read in the
# sample of Epic 35 and kept when a person read them on the real page (FLOW-0019).
STAGE_WORDS = {
    AnalysisStage.before_run: (
        "任せる前",
        "分析をエージェントに任せる前で、まだデータに触っていない。",
    ),
    AnalysisStage.running: ("進行中", "エージェントが分析を進めている。"),
    AnalysisStage.awaiting_confirmation: (
        "あなたの確認待ち",
        "エージェントが、あなたに確認したいことを書いて止まっている。"
        "あなたが答えるまで、この分析は進まない。",
    ),
    AnalysisStage.stopped: (
        "止めた",
        "分析を止めた。再開はしない。やり直すときは、別の分析設計を作る。",
    ),
    AnalysisStage.not_used_yet: (
        "まだ使わない",
        "この分析の結果を、まだ答えに使わないとあなたが選んだ。"
        "この分析は、後から調べ足せる。",
    ),
    AnalysisStage.awaiting_reflection: (
        "計算が終わり、振り返りを待っている",
        "notebook の計算が終わり、結果を振り返るのを待っている。",
    ),
    AnalysisStage.finished: ("終わった", "振り返りで、分析設計の結論を出した。"),
}

STAGE_LABEL = "分析の段階"


# The stages a design reaches by a reason the analyst gave, keeping its status.
STAGES_WITH_REASON = (AnalysisStage.stopped, AnalysisStage.not_used_yet)


def note_stage_line(
    stage: AnalysisStage, reason: str | None, delegated: str | None = None
) -> str | None:
    """The line the note adds under the status of a design stopped or not used yet.

    None for any other stage. The status line copies the YAML, and such a
    design keeps its status (ADR-0064 7, ADR-0080): read alone, "分析中" would
    say the analysis still runs. *reason* is the one the stage was given, and
    *delegated* the judgment that gave it when it was delegated (Epic 39).
    """
    if stage not in STAGES_WITH_REASON:
        return None
    word = STAGE_WORDS[stage][0]
    said = f"段階: {word}" if reason is None else f"段階: {word}（{reason}）"
    return f"{said}{delegated_mark(delegated)}"


STOP_REASON = "止めた理由"
# The words of the field the analyst wrote the reason in (the screen of Epic 38).
NOT_USED_REASON = "この結果のどこが気になるか"
CHECK_OPEN = "点検の結果を開く"
WHAT_IS_ASKED = "確認したいこと"
LINKED_NODES = "結んだ論点"
# A design keeps its status while it waits, stops or has its results, so the
# status word goes with these stages only: there it says what the stage does not.
STAGES_WITH_STATUS = (AnalysisStage.before_run, AnalysisStage.finished)
ASKS_LEAD = (
    "次の分析は、あなたの答えを待って止まっている。"
    "この確認には、チャットでエージェントに答える。"
)


def asks_heading(count: int) -> str:
    """The heading of the analyses that wait for the analyst, with how many."""
    return f"{STAGE_WORDS[AnalysisStage.awaiting_confirmation][0]}（{count}件）"


# The check before a hand-over (ADR-0063): the page and tree_io handover name
# the rows in these words, so the chat sums up a row as the page shows it.
HANDOVER_HEADING = "分析を任せる前の確認"
# A row the analysis note also names is named as the note names it.
HANDOVER_ROW_WORDS = {
    HandoverRow.intent: INTENT_LABEL,
    HandoverRow.statement: "何に答えるか",
    HandoverRow.criterion: CHECK_SUBJECT_WORDS[CheckSubject.criterion],
    HandoverRow.population: SCOPE_WORDS["population"],
    HandoverRow.grain: SCOPE_WORDS["grain"],
    HandoverRow.denominator: SCOPE_WORDS["denominator"],
    HandoverRow.sources: SECTION_WORDS["sources"],
    HandoverRow.method: SECTION_WORDS["method"],
    HandoverRow.metric: "主指標",
    HandoverRow.extraction: CHECK_SUBJECT_WORDS[CheckSubject.extraction],
    HandoverRow.chart: FIGURES_HEADING,
}
DIFFERS_WORD = "分析間の違い"
NOT_WRITTEN = "書かれていない。"
NO_CRITERION = "探索は判定しないので、判定の基準は無い。"
ABSENT_WORDS = {Absent.not_written: NOT_WRITTEN, Absent.not_judged: NO_CRITERION}
COMMENT_WORD = "コメント"
GATHER_BUTTON = "コメントをまとめる"
GATHERED_HEAD = f"{HANDOVER_HEADING}への{COMMENT_WORD}"
NO_COMMENT = f"{COMMENT_WORD}は書かれていない。"
HANDOVER_LEAD = (
    "次の分析設計を、エージェントに任せる前に読む。"
    + "・".join(HANDOVER_ROW_WORDS[r] for r in COMPARED_ROWS)
    + f"の値が分析設計の間で違う行には「{DIFFERS_WORD}」と付く。"
    f"直してほしいことは分析設計ごとの{COMMENT_WORD}欄に書き、"
    f"「{GATHER_BUTTON}」を押して、下に出た文をチャットに貼る。"
    "直すことが無ければ、チャットでエージェントに、このまま任せると答える。"
)
GATHERED_NOTE = (
    "まとめた文はこのページの中に出るだけで、どこにも送らない。"
    "コピーして、チャットに貼る。"
)


def chart_text(plan: ChartPlan) -> str:
    """A planned chart in a line: what it shows, its kind and its axes."""
    axes = "、".join(
        f"{name}: {value}" for name, value in (("横", plan.x), ("縦", plan.y)) if value
    )
    detail = "。".join(part for part in (plan.kind, axes) if part)
    return f"{plan.description}（{detail}）" if plan.description else detail


def handover_heading(count: int) -> str:
    """The heading of the check before a hand-over, with how many designs it lays out."""
    return f"{HANDOVER_HEADING}（{count}件）"


# The precheck on the check before a hand-over (Epic 40): the record of each
# design, said in these words on the page and in what tree_io handover gives
# the driver for the chat, so the two say a fix and a reason alike.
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
    "分析設計を直したか、どの点を見たときでもデータソースか対象を直した分析設計に付く。"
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
}


def change_label(field: str) -> str:
    """The field a fix moved, in the analyst's word; a field without one, as written."""
    return _CHANGE_LABELS.get(field, field)


def _item_text(field: str, item: object) -> str:
    if field == "methodology.steps":
        return step_text(item)
    if field == "data_scope" and isinstance(item, dict):
        return "、".join(
            f"{change_label(f'data_scope.{key}')}: {value}"
            for key, value in item.items()
        )
    if isinstance(item, dict | list):
        return json.dumps(item, ensure_ascii=False)
    return str(item)


def change_texts(change: FieldChange) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The values before and after a fix, each as the lines the page and the chat say.

    A list fixed in some of its items says only the items that left it and those
    that came in, so a metric whose filter narrowed is not lost among the others.
    """
    was, now = change.before, change.after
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


# The words shown to the analyst are not the glossary's terms (ADR-0055): the
# kinds keep their YAML values, the page says what each one tells the analyst.
KIND_WORDS = {
    StatementKind.claim: (
        "これまでわかっていること",
        "根拠にした分析結果から言えること。",
    ),
    StatementKind.undetermined: (
        "まだ決められないこと",
        "分析をしても、分析結果からは決められないこと。",
    ),
    StatementKind.weakening: (
        "注意すべきこと",
        "これまでわかっていることを弱める分析結果や、言える範囲を狭める条件。",
    ),
}


# The mark of a statement the analyst said in their own words (ADR-0068). The
# chat says あなたの見立て to the analyst; the page and the report say whose it is.
VIEW_WORD = "分析者の見立て"
VIEW_MEANING = (
    f"種類の言葉の後ろの「（{VIEW_WORD}）」は、分析者が自分の言葉で言った文に付ける。"
    "エージェントは言い換えていない。ほかの文と同じく journal の出来事を引用し、"
    "記録と照らして確かめる。"
)


def view_mark(statement: AnswerStatement) -> str:
    """The mark after the kind of *statement*; empty for one the analyst did not say."""
    return f"（{VIEW_WORD}）" if statement.analyst_view else ""


# How far the analyst chose to say a claim of the subject (ADR-0079). A
# statement without a strength gets no word: it is never read as stated.
STRENGTH_WORDS = {Strength.stated: "言える", Strength.suggested: "示唆まで"}
STRENGTH_MEANING = (
    f"{SUBJECT}の「{KIND_WORDS[StatementKind.claim][0]}」の文の終わりの"
    f"「（{STRENGTH_WORDS[Strength.stated]}）」と「（{STRENGTH_WORDS[Strength.suggested]}）」は、"
    "分析者が、顧客や読者にどこまで言い切るかを選んだ文に付ける。"
    f"「{STRENGTH_WORDS[Strength.stated]}」は言い切る文、"
    f"「{STRENGTH_WORDS[Strength.suggested]}」はそう見えるというところにとどめる文。"
    "選んでいない文には何も付けない。"
)


# What the analyst may choose for a sentence of the subject (ADR-0078 1): the
# two strengths in their own words, and the choice that writes no claim.
CHOICE_WORDS = {
    StrengthChoice.stated: STRENGTH_WORDS[Strength.stated],
    StrengthChoice.suggested: STRENGTH_WORDS[Strength.suggested],
    StrengthChoice.undetermined: "まだ言えない",
}


def strength_mark(statement: AnswerStatement) -> str:
    """The mark at the end of *statement*; empty for one whose strength nobody chose."""
    if statement.strength is None:
        return ""
    return f"（{STRENGTH_WORDS[statement.strength]}）"


def statement_text(statement: AnswerStatement) -> tuple[str, str, str]:
    """How a list says *statement*: its kind, the analyst's mark, the text with its strength.

    The page puts each in its own element and the chat joins them, so both say
    the same words (``tree_render_parts.statement_item``, ``strength_words.statement_line``).
    The delegated mark is said only where the record first appears, which asks
    ``delegated_words.first_said`` for it.
    """
    said = f"{statement.text}{strength_mark(statement)}"
    return KIND_WORDS[statement.kind][0], view_mark(statement), said


MARK_WORDS = {
    Mark.changed: (
        f"{_REFLECTION}で変わったこと",
        "最も新しい振り返り（N回目）で、前の振り返りから書き換わった答え。",
    ),
    Mark.first: (
        f"{_REFLECTION}で初めて答えたこと",
        "最も新しい振り返り（N回目）で、初めて書いた答え。",
    ),
    Mark.before_root_change: (
        _BEFORE_REVISION,
        f"{SUBJECT}か到達点を見直す前の{SUBJECT}に対して書いた答え。"
        f"2回以上見直したときは、この言葉の代わりに、何回目の見直しの前の{SUBJECT}"
        "への答えかを言う。",
    ),
    Mark.violating: (
        "記録と合わない答え",
        "引用した出来事が journal に無い、結んでいない分析設計の出来事を引いている、"
        "引用に無い数字を書いている、判定の出ていない検証の分析を引いて"
        f"「{STRENGTH_WORDS[Strength.stated]}」としている、"
        "のどれかの答え。答えの文は閉じた中に畳む。",
    ),
}


# How the last answer of a node uses an analysis result, next to the answer
# before it. The page says only what the cites show (ADR-0056): it never says
# that a result moved the answer or that a claim was withdrawn.
CHANGE_WORDS = {
    ChangeKind.newly_cited: (
        "新しく根拠にした",
        "前の回の答えでは根拠にしていなかった分析結果を、この答えで根拠にした。",
    ),
    ChangeKind.dropped: (
        "根拠から外した",
        "前の回の答えでは根拠にしていた分析結果を、この答えでは根拠にしていない。",
    ),
    ChangeKind.reworded: (
        "言っていることが変わった",
        "同じ分析結果を根拠にしたまま、その分析結果について言っている文か、"
        "文の種類か、どこまで言い切るか（言える・示唆まで）が変わった。"
        "言い回しを変えただけでも、ここに出る。",
    ),
    # The human read the page: "印" is not a word the analyst uses for this.
    ChangeKind.view_changed: (
        f"{VIEW_WORD}にした・外した",
        f"同じ分析結果について同じ文を言っているが、その文を「{VIEW_WORD}」にしたか、"
        "見立てから外した。",
    ),
    ChangeKind.unchanged: (
        "変わっていない",
        "同じ分析結果について、同じ文を言っている。表では畳んで出す。",
    ),
}


# The results an answer leaves out, and the answers above that rest on a
# result (ADR-0056). "{whose}" names the answer: the subject's, this node's, or
# none in the legend. The analyst never reads "below", "cite" or "event" (US-5).
NOT_YET_WORDS = "まだ{whose}答えに入れていない分析結果"
NO_LONGER_WORDS = "前は{whose}答えの根拠にしていて、今は外している分析結果"
USED_ABOVE_WORDS = f"{_THIS_QUESTION}の分析結果を根拠にしている答え"

# What an answer rests on, in the analyst's words: an event of the data, or what
# a person said (a hearing event is not called an analysis result, US-5 AC 5).
RESULT_WORD = "分析結果"


HEARD_RESULT_WORD = EVENT_WORDS["hearing"]


HEARD_WORD = f"（{HEARD_RESULT_WORD}による）"


VIOLATION_WORDS = {
    "missing-event": "journal に無い出来事",
    "unlinked-design": "この論点に結んでいない分析設計の出来事",
    "number-not-cited": "引用した出来事に無い数字",
    "stated-without-verdict": (
        f"「{STRENGTH_WORDS[Strength.stated]}」とした文が引く、"
        "支持とも棄却とも判定していない検証の分析設計"
    ),
}


DECISION_LABELS = {
    TreeDecisionKind.start: "最初の論点を選ぶ",
    TreeDecisionKind.deepen: "深める",
    TreeDecisionKind.return_: "親に戻る",
    TreeDecisionKind.close: "区切る",
}


# A gate as the question that delegates it names it (references/delegation.md).
GATE_WORDS = {
    DelegatedGate.handover_check: "分析を任せる前の確認",
    DelegatedGate.scope_fix: "データに合わせて分析の範囲を直すこと",
    DelegatedGate.endings: "分析の終え方",
    DelegatedGate.strength: f"{SUBJECT}への答えをどこまで言い切るか",
    DelegatedGate.next_question: NEXT_QUESTION_HEADING,
}


# A check as the tree page names it (US-5 AC 2, AC 3).
CHECK_KIND_WORDS = {
    CheckKind.design_review: "任せる前のレビュー",
    CheckKind.result_review: "結果のレビュー",
    CheckKind.hole_hunt: f"{SUBJECT}への答えを更新する案の穴探し",
}


def _target(gate: DelegatedGate, target: str) -> str:
    # A strength judgment targets the round its confirmation writes; a target
    # written by hand may not be a number, and is said as written.
    if gate is DelegatedGate.strength and target.isdigit():
        return reflection(int(target))
    return target


def _check_line(gate: DelegatedGate, check: JudgmentCheck) -> str:
    found = "／".join(p.text for p in check.points) or NOTHING_FOUND
    failed = "" if check.passed else NOT_PASSED
    target = _target(gate, check.target)
    return f"{CHECK_KIND_WORDS[check.kind]} {target}{failed}: {found}"


def _judged(judgment: DelegatedJudgment) -> str:
    narrowed = {changed.target for changed in judgment.scope_changes}
    targets = (
        _target(judgment.gate, t)
        + (f"（{SCOPE_CHANGED_MARK}）" if t in narrowed else "")
        for t in judgment.targets
    )
    return f"{GATE_WORDS[judgment.gate]}: {'、'.join(targets)}"


def _scope_change_lines(judgment: DelegatedJudgment) -> tuple[str, ...]:
    """The fixes of each narrowed design *judgment* handed over: its review passed.

    In the words of the check before the hand-over (change_label, change_texts)
    and the form the chat says a fix: label, before, after.
    """
    return tuple(
        f"{changed.target} {change_label(change.field)}: "
        f"{'／'.join(before)} → {'／'.join(after)}"
        for changed in judgment.scope_changes
        if (check := judgment.check_of(changed.target)) is not None and check.passed
        for change in changed.changes
        for before, after in [change_texts(change)]
    )


def judgment_rows(
    record: Delegation | None, ids: Iterable[str]
) -> tuple[JudgmentRow, ...]:
    """A row for each id of *ids*, once, in the order first named.

    An id the record does not hold is a mark whose judgment was removed by
    hand: it is listed and says so, as ``tree_check.check_marks`` reports it.
    """
    rows: list[JudgmentRow] = []
    for judgment_id in dict.fromkeys(ids):
        judgment = None if record is None else record.judgment(judgment_id)
        if judgment is None:
            rows.append(JudgmentRow(judgment_id, NOT_IN_RECORD, None))
            continue
        checks = tuple(_check_line(judgment.gate, c) for c in judgment.checks)
        held = record is not None and record.still_held(judgment)
        rows.append(
            JudgmentRow(
                judgment_id,
                _judged(judgment),
                judgment,
                checks,
                held,
                _scope_change_lines(judgment),
            )
        )
    return tuple(rows)


def closed_text(decision: TreeDecision, node_id: str) -> str:
    """What the card of a closed question says: when, with which question, and why."""
    beside = "" if node_id == decision.node_id else f"、{decision.node_id} と一緒に"
    return f"{when_decided(decision.round)}に{beside}区切った。理由: {decision.reason}"


def closed_with_text(node_ids: Sequence[str]) -> str:
    """The questions a close stopped beside its own (Epic 37, US-6)."""
    return f"一緒に任せた {'、'.join(node_ids)} も区切った。"


# How far the questions under a question have come (ADR-0057). "{whose}" is
# the subject or this question; the analyst never reads "below" alone (US-5).
BELOW_WORDS = "{whose}の下に置いた論点 {count} つ: "


def below_text(subject: bool, found: Counter[Progress]) -> str:
    """The progress below a node in words, as the page and the report say it."""
    whose = SUBJECT if subject else _THIS_QUESTION
    # The furthest first, as in the sample the analyst read (分析済み 3、未着手 1).
    counts = "、".join(
        f"{PROGRESS_WORDS[p][0]} {found[p]}" for p in reversed(Progress) if found[p]
    )
    return BELOW_WORDS.format(whose=whose, count=found.total()) + counts


# What a decision's reason rests on (ADR-0058). "{word}" is the word for what it
# cites: an analysis result, what a person said, or both.
GROUNDS_WORDS = "この理由の根拠にした{word}"
NO_GROUNDS_WORDS = "この理由は、根拠にした分析結果を挙げていない。"
SHARED_ID_WORDS = "{event_id} は記録に2つあり、どちらを根拠にしたかは分からない。"


NOTE_LABELS = (
    ("ask", "人に聞く問い"),
    ("changes_if", "その答えで変わる判断"),
    ("known", "分かっていること"),
)


def mark_text(tree: QuestionTree, mark: Mark, answer: Answer) -> str:
    if mark is Mark.before_root_change:
        before = before_revision(tree, answer.root_revision)
        assert before is not None  # the mark is given to such an answer only
        return before
    return MARK_WORDS[mark][0].format(round=answer.round)


def _word_list(words: Iterable[tuple[str, str]]) -> Html:
    return el("ul", join(el("li", f"{word}: {meaning}") for word, meaning in words))


def legend() -> Html:
    return el(
        "details",
        el("summary", "読み方"),
        el(
            "p",
            f"ページの冒頭には、{SUBJECT}への{CURRENT_ANSWER_HEADING}、前の回から変わったこと、"
            f"{NEXT_QUESTION_HEADING}を出す。あなたの確認を待つ分析があれば、"
            f"それらより前に抜き出す。その次に、任せる前に読む分析設計があれば、"
            f"「{HANDOVER_HEADING}」を出す。その下に、論点ごとのカードを並べる。",
        ),
        el(
            "p",
            f"「{CHANGES_HEADING}」は、答えと、その1つ前の答えを比べて、根拠にした"
            f"{RESULT_WORD}ごとに1行で出す。分け方は、根拠にしたかどうかと、文が同じか"
            "どうかだけで決まる。なぜ変えたかは記録に無いので、出さない。",
        ),
        el(
            "p",
            "記録と照らして確かめるのは、それぞれの論点の今の答えだけである。"
            "表に並べる前の振り返りの文は、今の記録と照らし直していない。",
        ),
        _word_list(CHANGE_WORDS.values()),
        el(
            "p",
            f"「{NOT_YET_WORDS.format(whose='')}」は、論点の答えが一度も根拠にして"
            f"いない{RESULT_WORD}を、その{RESULT_WORD}を根拠にした論点の答えと並べて出す。"
            "差が出なかった分析の結果も、ここに出る。"
            f"「{NO_LONGER_WORDS.format(whose='')}」は、最後に根拠にした振り返りと、"
            f"その次の答えで新しく根拠にした{RESULT_WORD}を添えて、畳んで出す。"
            "外した理由は記録に無いので、出さない。",
        ),
        el(
            "p",
            f"「{USED_ABOVE_WORDS}」は、論点の{RESULT_WORD}を、上の論点の答えが"
            "どう使っているかを出す。上の論点が、この論点の答えより後の振り返りで、"
            f"その{RESULT_WORD}について言っていることを変えていれば、変えた振り返りを書く。",
        ),
        el(
            "p",
            "進捗は、論点に結んだ分析設計がどこまで進んだかから導いた言葉。色は添えただけで、"
            "意味は言葉が持つ。",
        ),
        _word_list(PROGRESS_WORDS.values()),
        el(
            "p",
            "自分にも、下に置いた論点にも、分析設計を結んでいない論点は"
            f"「{PROGRESS_WORDS[Progress.not_started][0]}」と出し、"
            f"「{COUNTS_HEADING}」にも数える。自分には分析設計を結ばず、下に置いた論点のどれかに"
            "結んでいる論点は、進捗の言葉を出さず、下に置いた論点の進捗を、言葉ごとの数で"
            f"出す。「{COUNTS_HEADING}」は、その論点を数えない。分析設計を結んだ論点の下に論点を"
            "置いたときは、進捗の言葉の後ろに、下に置いた論点の数を添える。",
        ),
        el(
            "p",
            f"{STAGE_LABEL}は、論点に結んだ分析設計ごとに、分析設計の状態と journal "
            "から導いた言葉。進捗は論点ごとに、分析の段階は分析設計ごとに出す。"
            "色は添えただけで、意味は言葉が持つ。",
        ),
        _word_list(STAGE_WORDS.values()),
        el(
            "p",
            f"「{STAGE_WORDS[AnalysisStage.awaiting_confirmation][0]}」の分析は、"
            f"ページの冒頭にも抜き出す。止めた分析には{STOP_REASON}を、確認待ちの分析には"
            f"{WHAT_IS_ASKED}を、"
            f"「{STAGE_WORDS[AnalysisStage.not_used_yet][0]}」の"
            f"分析には「{NOT_USED_REASON}」を添える。分析設計の状態の言葉は、"
            + "と".join(f"「{STAGE_WORDS[s][0]}」" for s in STAGES_WITH_STATUS)
            + "の分析設計にだけ添える。",
        ),
        el(
            "p",
            f"「{HANDOVER_HEADING}」は、最新の論点ツリーの決定が指す論点に結んだ、"
            f"「{STAGE_WORDS[AnalysisStage.before_run][0]}」の分析設計を列に並べる。"
            "最新の決定が区切るなら、並べない。"
            f"「{DIFFERS_WORD}」は、値の文字が分析設計の間で違えば付く。"
            "同じ意味を違う言葉で書いた行にも付く。"
            f"{COMMENT_WORD}欄に書いた文は、ボタンでこのページの中にまとめて出すだけで、"
            "どこにも送らない。"
            f"「{PROBE_ROW}」と「{SELF_CHECK_ROW}」は、エージェントが確かめた結果を"
            "命令が書いた記録から出す。エージェントが確かめ終えていない分析設計"
            "（データの確かめが無い、読み直しが無い、確かめた後に変わった）は、"
            "記録の数を出さない。"
            "確かめていないデータソースには、確かめていない理由を書く。",
        ),
        el(
            "p",
            f"論点ツリーの決定の理由の下には、理由の根拠にした{RESULT_WORD}を出す。"
            "根拠を挙げていない理由は、そのことを書く。区切った論点のカードには、"
            "区切った回と理由を出す。",
        ),
        el("p", f"{CURRENT_ANSWER_HEADING}は、文ごとに種類の言葉を付けて並べる。"),
        _word_list(KIND_WORDS.values()),
        el("p", VIEW_MEANING),
        el("p", STRENGTH_MEANING),
        el("p", "答えの上に出す印。"),
        _word_list(
            (word.format(round="N"), meaning) for word, meaning in MARK_WORDS.values()
        ),
        el(
            "p",
            "振り返りは、テーマの答えを書き直したひと区切り。1回目、2回目と数える。",
        ),
        el(
            "p",
            f"文の後ろの「{HEARD_WORD}」は、引用した出来事がすべて{HEARD_RESULT_WORD}"
            "（hearing）で、データの出来事が1つも無い文に付ける。",
        ),
        el(
            "p",
            f"まだ分析設計を結んでいない論点は「{NEXT_CANDIDATES_HEADING}」に並べる。",
        ),
        el(
            "p",
            "論点の下には、その論点に結んだ分析設計を、子の論点より先に並べる。"
            f"分析設計のカードは破線の枠で、「{DESIGN_TAG}」と意図の言葉で始まる。"
            "同じ分析設計を2つ目の論点からは、id、状態の言葉、最初に出た論点への"
            "リンクだけの短い行で出す。",
        ),
        el(
            "p",
            "分析設計の状態は、次の言葉で出す。判定は分析設計の検証仮説（旧形式では"
            "仮説）に対するもので、論点の答えではない。論点の答えは、論点のカードの"
            f"「{CURRENT_ANSWER_HEADING}」に書く。",
        ),
        _status_table(),
        el(
            "p",
            f"各論点の「{OPEN_EVIDENCE}」を押すと、引用した journal の出来事と、"
            "前の振り返りの答えが開く。",
        ),
        el(
            "p",
            f"分析設計のカードには、「{CHECK_HEADING}」がどうなったかを1行で出す。"
            f"{CHECK_WHAT}{CHECK_LEAVES}分析設計と違う点があれば、点検が書いた文のまま"
            "その下に並べる。notebook をまだ実行していない分析設計には出さない。",
        ),
        el("p", "論点の親子と分析設計の派生は別の構造なので、2つの節に分けて並べる。"),
        el(
            "p",
            f"「{OPEN_NOTE}」は、その分析設計の分析ノートへ飛ぶ。分析ノートはこの"
            "ページの下に、分析設計ごとに並べてある。分析ノートの冒頭と末尾の"
            f"「{BACK_TO_TREE}」で、論点ツリーの節へ戻る。",
        ),
        class_="legend",
        id="legend",
    )


def _status_rows() -> list[tuple[str, DesignStatus, list[str]]]:
    """(word, YAML value, intent words) for each status a form can take."""
    rows: dict[str, tuple[DesignStatus, list[str]]] = {}
    for status in DesignStatus:
        for form in DesignForm:
            if not form.allows(status):
                continue
            word = status_word(form, status)
            rows.setdefault(word, (status, []))[1].extend(intent_words_of(form))
    return [(word, status, intents) for word, (status, intents) in rows.items()]


def _status_table() -> Html:
    head = el(
        "tr", join(el("th", h) for h in ("表示の言葉", "YAML の status", INTENT_LABEL))
    )
    body = join(
        el("tr", el("td", word), el("td", status.value), el("td", "、".join(intents)))
        for word, status, intents in _status_rows()
    )
    return el("table", el("thead", head), el("tbody", body), id="status-words")
