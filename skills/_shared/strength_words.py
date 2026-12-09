"""The words of the strength screen: what the page and the chat say of a ``StrengthScreen``.

Pure: no I/O and no markup. ``strength_screen`` turns the records into the
values a screen holds; every sentence said of them is worded here, so the page
(``tree_render_strength``) and the chat (``strength_chat``) say the same thing
(ADR-0072, ADR-0081 8).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from insight_blueprint.models.analysis_stage import AnalysisStage, NotUsed
from insight_blueprint.models.proposal import ExpectedQuestion, NotYet, StrengthChoice
from insight_blueprint.models.tree import (
    AnswerStatement,
    StatementKind,
    TreeDecisionKind,
)
from skills._shared.delegated_words import delegated_mark, first_said
from skills._shared.tree_changes import BelowChange
from skills._shared.tree_words import (
    CHOICE_WORDS,
    DECISION_LABELS,
    KIND_WORDS,
    NEXT_QUESTION_HEADING,
    NOT_USED_REASON,
    STAGE_WORDS,
    SUBJECT,
    reflection,
    statement_text,
)

if TYPE_CHECKING:
    from skills._shared.strength_screen import (
        AnalysisShown,
        BelowOnly,
        ChangedCount,
        ConfirmedScreen,
        FigureShown,
        NextOption,
        SaidLess,
        SentenceShown,
        SourceShown,
        StrengthScreen,
    )

HEADING = f"今回の分析結果で、{SUBJECT}への答えをどう更新するか"
HEADING_BELOW_ONLY = "今回の分析結果で、論点への答えをどう更新するか"
CHOICES_MEAN = (
    "選び方は3つです。"
    f"「{CHOICE_WORDS[StrengthChoice.stated]}」は言い切ります。"
    f"「{CHOICE_WORDS[StrengthChoice.suggested]}」は、そう見えるというところにとどめます。"
    f"「{CHOICE_WORDS[StrengthChoice.undetermined]}」は、"
    f"答えに「{KIND_WORDS[StatementKind.undetermined][0]}」として書きます。"
)
LAID_OUT = "文ごとに、もとになった分析の記録と結果を並べました。確かめてから選べます。"
SET_ASIDE = "今回はまだ答えに使わない"
ONCE_CHOSEN = (
    f"選ぶと、{SUBJECT}への答えに書く文と、顧客や読者に話すときの言い方が決まります。"
    f"分析の結果そのものに気になる点があれば、「{SET_ASIDE}」を選んでください。"
)
ASK_STRENGTH = "この文を、顧客や読者にどこまで言い切るか"
WRITTEN_HEAD = f"{SUBJECT}への答えに書く文"
SPOKEN_HEAD = "顧客や読者に話すときの言い方"
NOT_YET_HEAD = "今回の分析結果からは、まだ言えないこと"
SPOKEN_ANSWER_HEAD = f"顧客や読者に、{SUBJECT}への答えを話すときの言い方"
# Said on the page only: there the lines wait for a choice pressed above them.
SPOKEN_ANSWER_FILLS = "上で選ぶと、今回の文の言い方がここに入ります。"
ASKED = "顧客や読者に聞かれたら答えに困りそうなこと"
QUESTIONS_HEAD = f"{ASKED}（想定問答）"
QUESTION_SET_ASIDE = (
    "今回は答えに使わない分析結果に関わる問いなので、答えの案を出しません。"
)
NOT_LOOKED_INTO = "まだ調べていないこと"
# ADR-0076 4: said of a statement that cites a result against the hypothesis
# of its design anywhere but in a caution.
AGAINST_THE_HYPOTHESIS = "分析設計の検証仮説には逆らう結果"
BELOW_NOTE = (
    "論点の答えには、調べて分かったことを書きます。"
    f"どこまで言い切るかを選ぶのは、{SUBJECT}の文だけです。"
)
SET_ASIDE_WHY = f"{NOT_USED_REASON}（書いた内容は、この分析の記録に残ります）"
VIEW_LABEL = "あなたの見立て"
VIEW_NOTE = (
    f"（任意）今回の結果が{SUBJECT}への答えにどう効くかを、あなたの言葉で書けます。"
    f"書くと、そのまま{SUBJECT}への答えの1文になります。"
)
GATHER_BUTTON = "選んだ内容を、チャットに貼る文にまとめる"
GATHERED_LABEL = "チャットに貼る文"
ONCE_PASTED = (
    f"まとめた文をチャットに貼ると、選んだとおりに{SUBJECT}への答えを書きます。"
    "貼るまでは、答えも分析の記録も変わりません。"
)
ONCE_PASTED_BELOW_ONLY = (
    "まとめた文をチャットに貼ると、そのとおりに論点への答えを書きます。"
    "貼るまでは、答えも分析の記録も変わりません。"
)
GATHERED_DONE = "下の文をチャットに貼ってください。"
# The words the gathered text is made of. The script holds none of them.
GATHERED_SENTENCE = "の文"
GATHERED_SET_ASIDE = f"の結果は{SET_ASIDE}"
GATHERED_VIEW = "見立て"
NEED_STRENGTH = "の文を、どこまで言い切るかがまだ選ばれていない"
NEED_WHY = "の結果のどこが気になるかがまだ書かれていない"
REVIEW_WHY = (
    "この結果は、先にレビューを受けることを勧めます。"
    "集計した数が正しいかを、同じデータの中で合計が合うかでしか確かめておらず、"
    "公表されている数や別の台帳の数とは比べていないためです。"
    "データを抜き出す期間や条件を間違えていても、この確かめ方では気づけません。"
)
REVIEW_WHAT = (
    "レビューでは、別のエージェントが分析ノート、計算結果、図を読み、"
    "比べ方が問いに合っているか、ほかの説明がつかないかを確かめて、コメントを残します。"
)
REVIEW_FIRST = "先にレビューを受ける"
REVIEW_NOTE = (
    "レビューを受けるので、今回は答えを更新しません。"
    "どこまで言い切るかは、レビューの後にこの画面をもう一度出したときに選びます。"
    "まとめた文を貼ると、レビューが始まります。"
)
GATHERED_REVIEW = "の結果は、答えを更新する前にレビューを受ける"
GATHERED_DONE_REVIEW = f"{GATHERED_DONE}レビューが始まり、答えは更新しません。"
KEPT_NOTE = "今回の分析結果が関わらない文です。"
# Said on the page only: there a statement is taken out by its box.
KEPT_MARK = "答えから外したい文があれば、印を付けてください。"
REMOVE = "答えから外す"
GATHERED_REMOVED = "答えから外す文"
NEED_ONE = "外すと答えの文が1つも残らない"
# Said of a sentence raised for another look: it needs no choice (ADR-0078 15).
RAISED_KEPT = "選ばなければ、いまの答えの文がそのまま残ります。"
UNDO_NOTE = "押した選び方をもう一度押すと、選んでいない状態に戻ります。"
# The next decision, taken in the same reply as the strengths (US-8 AC 5).
NEXT_LABEL = "次にどの論点を調べるか"
NEXT_NOTE = (
    f"いま調べた論点の中へ進むと「{DECISION_LABELS[TreeDecisionKind.deepen]}」、"
    f"ほかの論点へ移ると「{DECISION_LABELS[TreeDecisionKind.return_]}」になります。"
)
NOT_DECIDED = "まだ決めない"
NEXT_WHY_LABEL = "その論点を選ぶ理由"
GATHERED_NEXT = NEXT_QUESTION_HEADING
# The reason goes in brackets after the option, on the page and in the chat.
NEXT_WHY_OPEN = "（理由: "
NEXT_WHY_CLOSE = "）"
NEED_NEXT_WHY = f"{NEXT_QUESTION_HEADING}を選ぶ理由がまだ書かれていない"
# Said once the round is confirmed (US-8 AC 1-3).
CONFIRMED_HEAD = f"確定した{SUBJECT}への答えの話し方"
JOINED_HEAD = f"{SUBJECT}への答えを、ひと続きで話すなら"
WEAKENED_HEAD = "前の回より弱まった文"
REMOVED_HEAD = "答えから外した文"
# What a statement of an answer below does to that answer.
BELOW_CHANGE_WORDS = {
    BelowChange.first: "初めての答えに書く文",
    BelowChange.added: "足す文",
    BelowChange.removed: "外す文",
    BelowChange.before: "書き換える前の文",
    BelowChange.after: "書き換えた後の文",
}


def heading(screen: StrengthScreen) -> str:
    return HEADING if screen.sentences else HEADING_BELOW_ONLY


def once_pasted(screen: StrengthScreen) -> str:
    return ONCE_PASTED if screen.sentences else ONCE_PASTED_BELOW_ONLY


def lead(screen: StrengthScreen) -> str:
    """What the analyst decides here, said before anything is laid out (ADR-0077)."""
    if not screen.sentences:
        return (
            "ここでは、今回の分析結果をもとに、論点への答えを更新します。"
            f"{SUBJECT}「{screen.subject}」への答えの文は、今回は変わりません。"
            "下の、論点の答えに書く文を確かめてください。"
            f"分析の結果そのものに気になる点があれば、「{SET_ASIDE}」を選んでください。"
        )
    return (
        f"ここでは、今回の分析結果をもとに、{SUBJECT}「{screen.subject}」への答えを更新します。"
        f"答えに足す文と書き換える文の案が、下に{len(screen.sentences)}つあります。"
        "それぞれについて、もとになった分析の結果を確かめて、顧客や読者にどこまで言い切れるかを決めてください。"
    )


def source_line(sentence: SentenceShown) -> str:
    """Which question, studied by which analyses, the sentence is written from."""
    designs = "、".join(f"分析 {a.design_id}" for a in sentence.analyses)
    nodes = "と".join(f"論点 {s.node_id}「{s.question}」" for s in sentence.sources)
    return f"{nodes}を調べた、{designs} の結果から書く文です。"


def change_line(sentence: SentenceShown) -> str:
    if sentence.replaces is None:
        return "答えに新しく足す文の案"
    return f"いまの答えの文「{sentence.replaces}」を、この文に書き換える案"


def raised_line(sentence: SentenceShown) -> str:
    """Why the sentence is offered again, and that it may be left unchosen."""
    return f"{sentence.raised}{RAISED_KEPT}"


def kept_summary(screen: StrengthScreen) -> str:
    return f"いまの答えのうち、今回は変えない文 {len(screen.kept)}つ"


def removed_line(text: str) -> str:
    """The line of the reply that takes the kept statement *text* out of the answer."""
    return f"{GATHERED_REMOVED}: 「{text}」"


def shown_before_line(screen: StrengthScreen) -> str:
    return (
        "前の回までの振り返りで確かめたうえで、"
        f"{SUBJECT}の答えのもとにしなかった分析結果が {screen.shown_before} 件あります。"
    )


def records_summary(analysis: AnalysisShown) -> str:
    return (
        "この文のもとになった分析の記録を読む"
        f"（分析 {analysis.design_id} の{len(analysis.records)}件）"
    )


def result_line(analysis: AnalysisShown, result: str) -> str:
    return f"分析 {analysis.design_id} の結果: {result}"


def other_metrics_line(analysis: AnalysisShown) -> str:
    return (
        f"分析 {analysis.design_id} のほかの指標 {analysis.other_metrics} 個は、"
        "分析ノートで見る。"
    )


def figure_line(figure: FigureShown) -> str:
    return (
        f"図 {figure.number}「{figure.title}」。"
        f"軸の説明: {figure.axes}。図の読み方: {figure.how_to_read}"
    )


def note_link(analysis: AnalysisShown) -> str:
    return f"分析 {analysis.design_id} の結果と図を、下の分析ノートで見る"


def verdict_line(analysis: AnalysisShown) -> str:
    """The verdict of a design that judges a hypothesis, next to the sentence that cites it."""
    return f"分析 {analysis.design_id} の判定: {analysis.verdict}"


def capped_line(analysis: AnalysisShown) -> str:
    """Why the sentence cannot be stated: its confirmation has no verdict."""
    stated = CHOICE_WORDS[StrengthChoice.stated]
    return (
        f"この文は「{stated}」を選べません。もとになった分析 {analysis.design_id} は"
        "仮説を検証する分析で、まだ支持とも棄却とも判定していないからです"
        + (f"（いまの判定: {analysis.verdict}）。" if analysis.verdict else "。")
    )


def not_used_line(analysis: AnalysisShown, not_used: NotUsed) -> str:
    """An analysis the analyst set aside before, with the reason as written."""
    word = STAGE_WORDS[AnalysisStage.not_used_yet][0]
    return (
        f"分析 {analysis.design_id} の結果は、前に「{word}」を選んでいます。"
        f"{NOT_USED_REASON}: {not_used.reason}"
        f"{delegated_mark(not_used.delegated)}"
    )


def set_aside_button(analysis: AnalysisShown) -> str:
    return f"分析 {analysis.design_id} の結果は、{SET_ASIDE}"


def set_aside_above(analysis: AnalysisShown) -> str:
    return (
        f"（分析 {analysis.design_id} の結果を今回使わないときは、"
        f"上の {analysis.set_aside_at} の文で選ぶ）"
    )


def set_aside_note(sentence: SentenceShown) -> str:
    """What happens to the sentence once an analysis it rests on is set aside."""
    kept = "いまの答えの文はそのまま残ります。" if sentence.replaces else ""
    return (
        "もとになった分析の結果を今回は使わないので、この文は答えに書きません。"
        f"{kept}その分析は、後から調べ足せます。"
    )


def proposed_line(sentence: SentenceShown, chosen: StrengthChoice) -> str:
    """The proposal from the records, read only after *chosen* was picked (ADR-0078 2)."""
    particle = "も" if chosen is sentence.proposed else "は"
    proposed = (
        f"分析の記録から見ると、エージェントの案{particle}"
        f"「{CHOICE_WORDS[sentence.proposed]}」です。"
    )
    # An item is said once on the line: a warning names what the reason would.
    if chosen is StrengthChoice.stated and sentence.warnings:
        return proposed + "".join(sentence.warnings)
    return f"{proposed}理由: {sentence.reason}"


def against_note(
    against: frozenset[str], statement: AnswerStatement, *, subject: bool
) -> str:
    """What is said after a statement that cites a result in *against*.

    *against* holds the cited events that go against the hypothesis of their
    design (``StrengthScreen.against``).

    Empty for a caution, where such a result belongs, and for a statement that
    cites none (ADR-0076 3, 4). A statement that leaves the matter open does
    not say the result bears the answer out.
    """
    if statement.kind is StatementKind.weakening:
        return ""
    if against.isdisjoint(statement.cites):
        return ""
    if statement.kind is StatementKind.undetermined:
        return f"（{AGAINST_THE_HYPOTHESIS}）"
    answer = f"{SUBJECT}の答え" if subject else "この論点の答え"
    return f"（{AGAINST_THE_HYPOTHESIS}。{answer}は支える）"


def _numbers(numbers: Iterable[int]) -> str:
    return "と".join(str(number) for number in numbers)


def not_yet_line(item: NotYet) -> str:
    return f"{item.text}（上の {_numbers(item.bears_on)} の文に関わる）"


def how_to_find_out_line(item: NotYet) -> str:
    return f"何を調べれば言えるようになるか: {item.how_to_find_out}"


def spoken_answer_lead(subject: str, *, on_page: bool) -> str:
    """What the spoken answer is made of. The page also says how its lines fill in."""
    return (
        f"{SUBJECT}「{subject}」について、これまでの結果を合わせると、"
        f"次のように話せます。{SPOKEN_ANSWER_FILLS if on_page else ''}"
        "新しいことは足していません。"
    )


def spoken_unpicked(number: int) -> str:
    return f"（上の {number} の文をどこまで言い切るか選ぶと、ここに入ります）"


def question_unpicked(question: ExpectedQuestion) -> str:
    return (
        f"上の {question.bears_on} の文をどこまで言い切るか選ぶと、"
        "ここに答えの案が出ます。"
    )


def below_summary(source: SourceShown) -> str:
    return (
        f"この文のもとになった、論点 {source.node_id} の答え"
        "（今回足す文と書き換える文）"
    )


def below_only_summary(screen: StrengthScreen) -> str:
    count = sum(len(below.changes) for below in screen.below_only)
    return f"{SUBJECT}の答えには文が無く、論点の答えにだけ書く文 {count}つ"


def below_only_line(below: BelowOnly) -> str:
    return f"論点 {below.node_id}「{below.question}」の答え"


def left_out_line(reason: str) -> str:
    """Why a result the answer below cites is not behind the answer to the subject."""
    return f"{SUBJECT}の答えのもとにしなかった理由: {reason}"


def gathered_head(screen: StrengthScreen) -> str:
    return (
        f"{screen.theme_id} の{SUBJECT}への答えを更新する案"
        f"（{reflection(screen.round)}）への返事"
    )


def statement_line(statement: AnswerStatement) -> str:
    """A statement as the page lists it: its kind, the analyst's mark, the text, its strength.

    The chat says the statement first, so it holds the delegated mark too.
    """
    kind, mark, said = statement_text(statement)
    return f"{kind}{mark} {said}{first_said(statement)}"


# The words only the chat says: the page takes the same choices by its buttons
# and its gathered text, which the chat cannot hold.
REPLY_HEAD = "返事は、次の形で書いてください。選んだ言葉だけを残します。"
REPLY_SET_ASIDE = (
    f"分析の結果に気になる点があり、{SET_ASIDE}ときは、次の行を足してください。"
    "その結果をもとにする文の行は要りません。"
)
REPLY_REVIEW = (
    "先にレビューを受けるときは、次の1行だけを返事に書いてください。"
    "答えは更新しません。"
)
REPLY_REMOVED = (
    "答えから外す文があれば、文ごとに次の形の行を足してください"
    "（例は、今回は変えない文の1つ目）。"
)
REPLY_VIEW = f"{VIEW_LABEL}を書くときは、次の行を足してください。"
REPLY_NEXT = (
    f"{NEXT_QUESTION_HEADING}を決めるときは、上の一覧から1つ選び、次の形の行を足してください。"
    f"足さなければ、{NOT_DECIDED}ことになります。"
)
ONCE_REPLIED = (
    "返事を受けたら、選んだ文ごとに、分析の記録から見たエージェントの案と、"
    "答えに書く文を出します。答えはまだ書きません。"
)
ONCE_REPLIED_BELOW_ONLY = (
    "返事を受けたら、論点への答えに書く文をもう一度確かめてもらいます。"
    "答えはまだ書きません。"
)
CHOSE = "選んだ言い方"
TO_WRITE_BELOW_ONLY = (
    "このとおりに論点への答えを書いてよければ、そう返事をください。"
    "直すときは、その行を書き直してください。"
)
REVIEW_HELD = (
    "レビューを受けるので、今回は答えを更新しません。"
    "どこまで言い切るかは、レビューの後にもう一度聞きます。"
)
TO_WRITE = (
    f"このとおりに{SUBJECT}への答えを書いてよければ、そう返事をください。"
    "選び直すときは、その文の行を書き直してください。"
)


def reply_choice_line(sentence: SentenceShown) -> str:
    """The line of the reply for *sentence*, offering what the page lets be pressed."""
    offered = " | ".join(
        CHOICE_WORDS[choice] for choice in StrengthChoice if sentence.can_choose(choice)
    )
    return f"{sentence.number} {GATHERED_SENTENCE}: {offered}"


def reply_set_aside_line(design_id: str) -> str:
    return f"{design_id} {GATHERED_SET_ASIDE}: {SET_ASIDE_WHY}"


def reply_review_line(design_id: str) -> str:
    return f"{design_id} {GATHERED_REVIEW}"


def reply_view_line() -> str:
    return f"{GATHERED_VIEW}: {VIEW_LABEL}"


def figure_ask(analysis: AnalysisShown, figure: FigureShown) -> str:
    """How to ask for a figure, by the first one the chat lists."""
    return (
        "図を見たいときは、分析と図の番号を書いてください"
        f"（例: 分析 {analysis.design_id} の図 {figure.number}）。"
        "その1枚だけを、この会話に送ります。"
    )


def before_sending(design_id: str, figure: FigureShown, path: str) -> str:
    """What is said before a figure is sent: which file, and who sees it."""
    return (
        f"分析 {design_id} の図 {figure.number}「{figure.title}」を、この会話に送ります。"
        f"ファイル: {path}。この会話を見られる人には、この図が見えます。"
    )


def chose_line(chosen: StrengthChoice) -> str:
    return f"{CHOSE}: {CHOICE_WORDS[chosen]}"


def next_option_line(option: NextOption) -> str:
    return f"{DECISION_LABELS[option.kind]}: {option.node_id} {option.question}"


def next_option_value(option: NextOption) -> str:
    """How the option is named in the reply: the kind and the question's id."""
    return f"{DECISION_LABELS[option.kind]} {option.node_id}"


def next_line(option: NextOption | None, why: str = "") -> str:
    """The line of the reply that holds the next decision, or that none is taken."""
    if option is None:
        return f"{GATHERED_NEXT}: {NOT_DECIDED}"
    return f"{GATHERED_NEXT}: {next_option_value(option)}{NEXT_WHY_OPEN}{why}{NEXT_WHY_CLOSE}"


def confirmed_lead(confirmed: ConfirmedScreen) -> str:
    """What the section kept after the confirmation is, and how long it stays."""
    return (
        f"{reflection(confirmed.round)}で確定した、{SUBJECT}「{confirmed.subject}」への答えを、"
        "顧客や読者に話すときの言い方です。次の振り返りで案を書くと、置き換わります。"
    )


def subject_answer_line(confirmed: ConfirmedScreen) -> str:
    held = confirmed.answer_round or confirmed.round
    return f"{SUBJECT}「{confirmed.subject}」への答え（{reflection(held)}）"


def changed_count_line(changed: ChangedCount) -> str:
    """An answer below by how many statements the round changed, and where to read it."""
    return (
        f"論点 {changed.node_id}「{changed.question}」の答え: 変わった文 {changed.count}つ。"
        f"論点ツリーのページの {changed.node_id} で読めます。"
    )


def said_less_answer(confirmed: ConfirmedScreen, said: SaidLess) -> str:
    """Which answer a statement said less strongly is in."""
    if said.node_id == confirmed.root_id:
        return f"{SUBJECT}の答え"
    return f"論点 {said.node_id} の答え"
