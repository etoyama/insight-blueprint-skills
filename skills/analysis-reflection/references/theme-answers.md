# /analysis-reflection — Write and check the answers

Steps T3 and T4 of [the theme reflection](theme-reflection.md), kept here because they
are read only once the statements of every node are drafted (Step T2).

### Step T3: Write the answers through tree_io

#### Before writing: the analyst's view of the subject

The answer of the root starts from how the analyst sees the results (ADR-0068). Ask it
once, after the drafts of the nodes below the root and before the question of the next
section. Ask only about the root: never ask it about another node. When you come back to
this step from a violation or from Step T4, do not ask again. When no journal event of the
tree was recorded since the current answer of the root, do not ask: the round has no
result to see, and the root's draft is its kept statements.

```
この回に結果が出た分析（{N}つ）
  {design_id} {title}　あなたの結論: 「{content}」

主題「{question}」
いまの答え（{round}回目の振り返り）
  [これまでわかっていること] {text}
  [注意すべきこと] {text}
  [まだ決められないこと] {text}

「この回の結果は、主題の答えにどう効きますか。
 いまの答えを支える・いまの答えを変える・まだ言えない、のどれに近いかと、そう見る理由を、あなたの言葉で書いてください。
 分析をまたいだ見立てで構いません。根拠にする分析結果は、あなたの見立てを聞いた後に、こちらで探して勧めます。
 見立てを書かずに、エージェントの下書きから始めることもできます。」
```

- この回に結果が出た分析 lists every design whose journal got an event since the current
  answer of the root. あなたの結論 is the content of its `conclude` event; leave it out for
  a design that has none.
- いまの答え is the current answer of the root in `tree_io get`, as an earlier round wrote
  it, with （あなたの見立て） after the word of the kind of a statement with `analyst_view`.
  The analyst sees no statement of a draft here (ADR-0025).
- When the root has no answer yet, list every design whose journal holds an event, leave
  out いまの答え and the line that names the three directions, and open the question with
  「この回の結果から、主題についていま何が言えますか。あなたの言葉で書いてください。」
  instead of its first two lines.

Wait for the reply. What happens next depends on it:

- When the analyst writes a view, the view becomes one statement of the root's draft with
  `"analyst_view": true` and a `text` exactly as the analyst wrote it, line breaks included.
  Never reword, shorten, split or merge it, and never correct a number in it. You choose its
  `kind` and the analyst confirms the place in the next section. Its `cites` are the
  results the analyst confirms there.

  ```json
  {"kind": "claim", "text": "期限切れは分館より曜日で決まると見る", "cites": ["LIB-H04-E02", "LIB-H05-E03"], "analyst_view": true}
  ```

  Then draft the other statements of the root under the rules of Step T2, for what the
  view does not say: a limit on it, a question it leaves open.
- When the analyst starts from the draft, you write the draft of the root under the rules
  of Step T2 and no statement carries `analyst_view`.
- What the analyst writes beside the view (a question to you, an instruction) is not part
  of it. When you cannot tell where the view ends, ask.
- A view of an earlier round stays beside the new one, sent as Step T2 says, unless the
  analyst says the new one replaces it. The next section shows both, so the analyst can
  say so there.

#### Before writing: results no answer above rests on

Ask it once, after the reply to the view and before the first `tree_io answer` of this
reflection. When you come back to this step from a violation or from Step T4, do not ask
again.

**The list.** First apply the rules of Step T2 to the drafts: a `contradicts` event that
bears on a node is cited in its `weakening`, not offered. Write the drafts to a temporary
JSON file in the shape `tree_io answer` takes (below), without the statement of the view,
which has no `cites` yet. Leave out of the file a node whose draft has no statement yet,
as the root's often is in its first round: the command then lists every result below it.
Run:

```bash
tree_io changes --theme {theme_id} --with-answers < {file}
```

It writes nothing. On exit code 1 nothing is listed and the reason is on stderr: fix the
file when it names the payload, and otherwise report the message to the analyst and stop.
For the root and every node with nodes below it, `uncited_below` holds
every event cited by the answer of a node below it (its draft, or its current answer when
it gets none in this round) but not by its own draft. Never build the list by hand: the
command splits it the way `tree_io changes` and the page split it after writing. The
`statements` in its output are drafts that are not checked yet: never show them to the
analyst, who sees each event by its content (ADR-0025).

Each entry falls in one of three groups:

- `shown_before` is `false` and `last_cited_round` is `null`: a result new to the list in
  this round, which you recommend for the answer of that node or not.
- `shown_before` is `true`: a result shown in an earlier round that no answer took, which
  the question gives as a count, not by its content.
- `shown_before` is `false` and `last_cited_round` is a round: a result an earlier answer
  of the node rested on and the draft does not, shown with that round.

**What you recommend.** Recommend a new result when the answer of the node needs it: for
the root, when it bears out, limits or leaves open what the view says (what your draft
says, when the analyst started from the draft). A detail of a result you already
recommend, a result that speaks of something the node's question does not ask, and a
candidate for the next analysis are not recommended. Give each recommended result one line
of reason: the part of the view or of the answer it bears on, and whether it goes in as
これまでわかっていること, 注意すべきこと or まだ決められないこと. For each result you do not
recommend, say why not in a few words. The reason is said here only: never write it into a
statement, and the record keeps none (ADR-0069).

Raise a result shown before to the recommended ones only when a result of this round
changes what it means: a new result bears it out, speaks against it, or answers what it
left open. Its reason names the result of this round that changes it, and its line ends
with （前の回にも見せた）. Every other result shown before stays in the count.

**The question.** Skip the question and send the answers only when no node leaves an event
out, the analyst wrote no view, no statement with `analyst_view` needs asking about
(Step T2) and no claim seems to say more than its cites. Otherwise show one block for
each node that leaves an event out or has a claim that seems to say more than its
cites, the root first, and ask once for all of them. A block holds these parts in this
order, and a part with nothing in it is left out:

1. **The view** — in the block of the root only, when the analyst wrote one: the view as
   written, the `kind` you place it in, and the numbers of the results it will rest on.
   Under it, every statement with `analyst_view` of an earlier round, as written: it stays
   unless the analyst replaces it, and where Step T2 says to ask about it, say what would
   change it.
2. **Recommended** — the results you recommend, each with its reason on the next line.
3. **Not recommended** — the other results new to the list in this round, each with why not.
4. **Shown before** — the count of the results shown before that you did not raise.
5. **Dropped** — the results an earlier answer rested on and the draft does not.
6. **Overstated** — every claim of the node's current answer that seems to say more than
   the events it cites and that Step T2 keeps as it is: the sentence as written and what its
   cited events say. Only a claim of the current answer is listed, never the view of this
   round. A claim with `analyst_view` that seems to say more is listed here with
   （あなたの見立て）, not again under **The view**, and its line asks for the analyst's
   words. A claim the analyst kept in an earlier round is listed again while it still
   seems to say more: the record keeps no choice.
7. **The question** — one sentence for all blocks, after the last block.

```
── 主題「{question}」の答え ──
あなたの見立て（主題の答えに、あなたの言葉のまま書く）
  「{the view as written}」
  置く所: {これまでわかっていること | 注意すべきこと | まだ決められないこと}
  根拠: {the numbers of the results it rests on}{、いまの答えが根拠にしている分析結果 {N}件}
前の回までのあなたの見立て（そのまま残す。置き換えるときは言ってください）
  「{an earlier view as written}」{ — {what would change it}}

根拠に入れることを勧める分析結果（{N}件）
  1. {content}（{design_id}）
     — {reason}
  2. 人に聞いた答え: {content}（{design_id}）
     — {reason}
  3. {content}（{design_id}）（前の回にも見せた）
     — {reason}

勧めなかった、この回の分析結果（{N}件）
  4. {content}（{design_id}）— {why not}

前の回までに見せて、答えに入れなかった分析結果: {N}件（言ってもらえれば全部出す）

前は答えの根拠にしていて、今は外している分析結果
  5. {content}（{round}回目の振り返りの答えまで根拠にしていた）

根拠より強く言っているように見える、前の答えの文（{N}件）
  文1. 「{text}」 ← 根拠は{what its cited events say}
     残す・弱める・落とすから選べます（書かなければ残します）。
  文2. 「{text}」（あなたの見立て） ← 根拠は{what its cited events say}
     残す・弱める・落とすから選べます（書かなければ残します）。弱めるときは、文をあなたの言葉で書いてください。

── 論点「{question}」の答え ──
根拠に入れることを勧める分析結果: 2、4
根拠より強く言っているように見える、前の答えの文（{N}件）
  文3. 「{text}」 ← 根拠は{what its cited events say}
     残す・弱める・落とすから選べます（書かなければ残します）。

「勧めた{N}件を、上に並べた答えの根拠に足して、答えの文をこちらで書いてよいですか。
 外す番号、足す番号、見立ての言い直し、前の答えの文の扱いがあれば、あわせて書いてください。」
```

- Number the results through the whole question, each once: a result written out under the
  root is not written out again, and the block of another node names it by that number.
- A `hearing` event is listed as 人に聞いた答え, a `conclude` event as あなたの結論 and a
  `question` event as 問い, each before its content; any other event is 分析結果 and takes no
  word before it.
- `{N}` in the question is the number of results recommended in all blocks. When you
  recommend none, ask 「どの分析結果も根拠に足さずに、上に並べた答えの文をこちらで書いてよいですか。」 instead of its
  first line.
- Say what the cited events say in a few words of their content (「冬の3か月の集計1つ」),
  never by their ids. When two or more statements are listed, mark them 文1, 文2, … through
  the whole question, so the analyst can name each; a single one takes no mark. Leave out
  、前の答えの文の扱い when no block has the part.

**After the reply.** The analyst decides. Wait for the answer, and send nothing before it:
once the answers are written, taking in another result needs another round.

- Taking the recommendation as it stands confirms it. The analyst may also take numbers
  out, add numbers from the results you did not recommend, and say the view again.
- When the analyst asks for them, list every one by its content, the results shown before
  included, under the numbers that follow, and wait again. It is the same question going
  on: add no second closing question of your own.
- Never cite a result from below that the analyst did not confirm, other than a
  `contradicts` event Step T2 cites in a `weakening`, in any statement of any node. When
  they confirm none, the answers are written without them.
- When the analyst says the view again, the statement takes the new words exactly.
- The statement of the view cites the confirmed results it rests on. For every other
  confirmed result, add or rewrite the statements of the draft that rest on it, under the
  rules of Step T2. Do not ask again for the nodes this changes.
- The view may also rest on an event the root's current answer already cites; the line
  根拠 of the view says how many. When the view would rest on no confirmed result and on
  no such event, it cannot be written: say so and ask which result it rests on.

For each statement of the part **Overstated**, the reply decides (ADR-0069):

- 残す: the statement is sent character for character, as Step T2 says.
- 落とす: the statement is left out of the draft. Its cites from below may then show in
  Step T5 under 前は答えの根拠にしていて、今は外している分析結果. When it is the last statement
  of the node, the answer cannot be written without it (`tree_io answer` takes one statement
  or more, and an answer is never withdrawn): say so in the same question and ask whether
  to keep or weaken it. Never say in Step T5 that it was dropped.
- 弱める: the statement takes the analyst's words, exactly, when they give them, with
  `"analyst_view": true`: the words are theirs, and a violation of them is asked as for a
  view (ADR-0068). When they do not, rewrite only that statement to say no more than its
  cited events, under the rules of Step T2, with the same `kind` and the same `cites`.
- A listed statement the reply says nothing of is kept: never weaken or drop it on your
  own.
- Never write a weakened sentence for a statement with `analyst_view` (ADR-0068). When the
  analyst chooses 弱める for a view without saying how it reads, ask for the words: it is
  the same question going on. The view then reads exactly as they say, with the mark.

A statement weakened or dropped here changes the answer. In Step T5, say so in `{reason}`
as 「前の答えの文を、あなたが選んだとおり弱めた」 or 「前の答えの文を、あなたが選んだとおり落とした」.

#### Send the answers

Send the answers of every node of this reflection in one call. One call is one reflection
round: `tree_io` sets `round` and `root_revision` itself, appends the answers, and leaves
earlier rounds as they are.

```bash
echo '{"answers": [
  {"node_id": "LIB-Q02", "statements": [
    {"kind": "claim", "text": "状態の履歴から取消を除き、期限を迎えた予約同士を比べられた", "cites": ["LIB-H01-E01"]}
  ]}
]}' | tree_io answer --theme LIB
```

A long payload may not pass the shell as an inline string. Write it to a temporary JSON
file and run `tree_io answer --theme {theme_id} < {file}` instead.

Never write `.insight/themes/{theme_id}_tree.yaml` with the Write or Edit tool: the hook
rejects a rewritten answer, and only `tree_io answer` checks the answer before it lands.

`tree_io answer` checks the answers first and reports on stdout:

- Exit code 0: the answers are written. `written` lists the nodes that got an answer in
  this round, each with `previous_round` (`null` for a first answer) and `restated`
  (`true` when the statements are the same as before and only the root revision is newer).
  `unchanged` lists the nodes whose statements equal their current answer under the
  current root revision; nothing is written for them. `round` is the last round the tree
  now holds.
- Exit code 3: `violations` is not empty and `tree_io` wrote nothing, for any node. Fix
  each violation of a statement you wrote and send the whole call again.
- Exit code 1: nothing was written, and the reason is on stderr. When it names the
  payload (unknown node, a missing field, JSON that does not parse), fix the payload and
  send it again. When a tree, design or journal file cannot be read or holds the same
  event id twice, rewriting the answer cannot help: report the message to the analyst and stop.

| Violation `kind` | How to fix it |
|---|---|
| `number-not-cited` | The number in `text` is in none of the cited events; the violation's `fix` says so. Rewrite it the way the record wrote it: the same digits and the same sign. When the record states the direction in words ("3.2ポイント減った"), use those words instead of a sign ("−3.2"). If another event of the branch records the number, cite it, a value to compare with ("1を超える") included. If no event records it, the number was computed or remembered: take it out |
| `missing-event` | The cited id is not in the journal of its design. Cite the event you actually read, or take the cite out |
| `unlinked-design` | The cited event belongs to a design that is linked neither to the node nor to a node below it. Cite an event from the node's own branch, or take the cite out |

Never edit a journal to make an answer pass, and never add a number to a journal that the
analysis did not produce. When a statement you wrote still violates after one rewrite,
remove the statement from the draft and keep a note of its text and the violation for
Step T5. When every statement of a node is removed, send no answer for that node in this round.

A statement with `analyst_view` that violates is never rewritten and never removed by you
(ADR-0068). Show the analyst the violation and the sentence as they wrote it, and ask how
it should read: 「あなたの見立ての「{the number or the result}」が、根拠にした分析結果の
どれにも書かれていません。文をどう直しますか。根拠にする分析結果を足すこともできます。」
Send what the analyst says, exactly as they say it, with the mark. When they take the
sentence back, leave it out and list it under Removed statements in Step T5.

### Step T4: Check the tree after writing

Run `tree_check --theme {theme_id}`. It reads the tree and the journals and writes nothing.

- Exit code 0: no violation.
- Exit code 1: the current answer of some node violates. `tree_io answer` already stopped
  the answers of this round, so this is an answer from an earlier round whose journal has
  changed since. Write a new answer for that node (Steps T2 and T3) and check again, once.
  When the node has no event left to cite, or the check still reports it, leave the node:
  an answer cannot be withdrawn. List it under "Stale answers" in Step T5 with its
  violations, show its answer nowhere, and go on with the other nodes.
- Exit code 2: the check could not run (the message is on stderr). Do not rewrite any
  answer: nothing is known to be wrong with them. Report the message to the analyst and stop.

Before Step T5, run `tree_io render --theme {theme_id}` so that the HTML of the tree shows
the new answers. With a stale answer left, tell the analyst that the HTML still shows it.

Show no answer to the analyst before `tree_check` has run, and never show an answer that
`tree_check` reports.
