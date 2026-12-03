# /analysis-reflection — Present the current answers

Step T5 of [the theme reflection](theme-reflection.md), kept here because it is read only
once the answers are written and checked (Step T4).

### Step T5: Present the current answers

**A round confirmed on the screen.** When `tree_io confirm` wrote the answers of this round
(in this run, or in a run before a stop that Step T1 found confirmed), run
`tree_io chat --theme {theme_id}` after the render of Step T4. Show `text` as it is: never reword, shorten or reorder it (US-8 AC 1, AC 2). It holds the
answer to the subject in full, how to say it as the analyst chose, one line for each
question below whose answer changed with where the page holds it, and every statement
said less surely than before or taken out of an answer, also below the subject. Never
compare the answers yourself and never lay out the answers below the subject: the page
holds them. A confirmation writes every statement of the reply or none, so no statement is
removed when writing: a statement left out of a draft was said before writing, with the
question ([theme-ask.md](theme-ask.md)). Then add, from the layout below, only Stale
answers and the three headings of results the answers leave out, then the `path` and the
line of `/tree-upload`. When `tree_io chat` exits 1, show the layout below instead.

Every other round (one that wrote no answer, or one that wrote none through the screen) is
shown as the layout below:

```
── Theme Reflection: {theme_id}（{round}回目の振り返り{。主題を{n}回見直した}）──
主題: {root question}

{node_id}  {question}
  Progress: {未着手 | 調べている | 止めた | 分析済み}{　この論点の下に置いた論点 {N} つ: 分析済み a、止めた b、調べている c、未着手 d}
  Answer（{round}回目の振り返り{、見直す前の主題への答え}）:
    [これまでわかっていること] {text}  ← {cites}
    [これまでわかっていること]（あなたの見立て）{text}  ← {cites}
    [まだ決められないこと] {text}  ← {cites}
    [注意すべきこと] {text}  ← {cites}

── Changed in this round ──
  - {node_id}: 初めての答え | {previous_round}回目の振り返りから変わった（{reason}） | 主題を見直し、同じ文で書き直した

── Unchanged ──
  - {node_id}

── Not answered ──
  - {node_id}: {引用できる出来事がまだ無い | すべての文を除いた}

── Removed statements ──
  - {node_id}: 「{text}」 — {violation kind}: {violation text}

── Stale answers ──
  - {node_id}: {round}回目の振り返りの答えは記録と合わなくなった — {violation kind}: {violation text}

── まだ答えに入れていない分析結果 ──
  - {node_id}: {content}

── 前の回までに見せて、答えに入れなかった分析結果 ──
  - {node_id}: {N}件（言ってもらえれば全部出す）

── 前は答えの根拠にしていて、今は外している分析結果 ──
  - {node_id}: {content}（{round}回目の振り返りの答えまで根拠にしていた）
```

After the render of Step T4, run `tree_io changes --theme {theme_id}`. It writes nothing and
derives what each answer changed the same way the page of the tree shows it. Take what
changed and the results the answers leave out from the output of `tree_io changes`, never
from the drafts: in Step T3 the answers were not written yet, so the list there came from
the drafts.

- Changed and unchanged nodes come from `written`, `previous_round`, `restated` and
  `unchanged` in the output of `tree_io answer`. For a changed node, show the answer as
  it is written, and never its before and after again: the analyst read them in Step T3,
  before it was written (ADR-0074). A `restated` answer says the same as before: say so
  instead of calling it changed. For a changed node, say what changed it in `{reason}`:
  the new result each rewritten statement rests on (by its content, as 分析結果 or
  人に聞いた答え), the rule of Step T2 or the violation a statement broke, or the new 主題.
  The record keeps no reason, so this is the one place the analyst hears it.
  The results come from `evidence` in the entry of `answer_changes` for that node and this
  round: say each by its content, with the word the page uses for its kind (`newly_cited`
  新しく根拠にした, `dropped` 根拠から外した, `reworded` 言っていることが変わった,
  `view_changed` 分析者の見立てにした・外した). However many there are, say them all
  in the order `evidence` lists them, joined by 、: never group, sort or count them.
- Under the last three headings, take each entry of `uncited_below` under the node it is
  keyed by, and split them as Step T3 did. An entry whose `shown_before` is `true` is a
  count under 前の回までに見せて、答えに入れなかった分析結果, not a line of its own: it was
  shown in an earlier round, and the analyst can ask for all of them. The other entries are
  the results of this round the analyst did not confirm in Step T3: list each by the
  content of its event (a `hearing` event as 人に聞いた答え). Of these, an entry whose
  `last_cited_round` is `null` goes under まだ答えに入れていない分析結果; otherwise it goes
  under 前は答えの根拠にしていて、今は外している分析結果, with `last_cited_round` as `{round}`.
  Leave out a heading with nothing under it. The analyst sees them again here, before the
  decision. When a statement that rests on a result the analyst chose was removed in Step
  T3, say so next to it under Removed statements.
- Show the answer of every node in full, statement by statement, also of a node whose
  draft the analyst read in Step T3. Never give an answer as a count of its statements,
  or as the draft the analyst took: this is where the analyst reads what the tree holds.
- A statement with `analyst_view` shows （あなたの見立て） after the word of its kind,
  whatever its kind, and its text as the analyst wrote it.
- Say the progress the way the page does. The word comes from `progress`. When `below`
  is not empty, add its counts after the word: `この論点の下に置いた論点 {N} つ: 分析済み a、止めた b、調べている c、未着手 d`,
  and `主題の下に置いた論点 {N} つ: 分析済み a、止めた b、調べている c、未着手 d` for the root question.
  `{N}` is their sum, and a word with no count is left out. A node whose `progress` is
  `null` shows the counts alone and is never shown as 未着手: it has no design of its own,
  but one below it (ADR-0057).
- A node under "Stale answers" shows its question and progress, not its answer.
- An answer whose `root_revision` is lower than the current root revision answers an
  earlier root question: mark it "見直す前の主題への答え". After two or more revisions, say
  before which one: "{revision}回目の見直しの前の主題への答え".
- `{n}` in the heading is the number of root revisions minus one. Leave out
  `。主題を{n}回見直した` while it is 0.
- In every sentence for the analyst, call the root question 主題, an answer to an earlier
  root revision 見直す前の主題への答え, and reflection round N N回目の振り返り. Never show the
  word 版 or the number of a root revision: say how many times the 主題 was revised
  (主題を1回見直した), and nothing of it while it was never revised (ADR-0055). The YAML
  keys and `tree_io revise-root` keep the word root.
- List every removed statement with its violation. Never drop one silently: the analyst
  must know what the answer does not say.
- Show the `path` that `tree_io render` printed: the analyst reads the tree there.
  To hand it over by URL, the analyst runs `/tree-upload {theme_id}`, which asks before
  sending. Say so in one line; do not start it.
- Go on to Step T6. The reflection is not finished until the analyst has seen the next
  candidates and has been asked for a decision (Step T7).
