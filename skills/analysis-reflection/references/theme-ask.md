# /analysis-reflection — Ask before the answers are written

The two parts of Step T3 of [the theme reflection](theme-reflection.md) that stop
for the analyst, kept here because they are read only once the statements of every node are
drafted (Step T2). After each of the two, go back to the theme reflection for what comes
next: the drafts are finished and checked between them.

#### Before writing: the analyst's view of the subject

The answer of the root starts from how the analyst sees the results (ADR-0068). Ask it
once, after the drafts of the nodes below the root and before the part
*Before writing: the question*. Ask only about the root: never ask it about another node. When you come back to
this step from a violation or from Step T4, do not ask again. When no journal event of the
tree was recorded since the current answer of the root, do not ask: the round has no
result to see, and the root's draft is its kept statements.

```
ここでは、主題の答えを書き直します。
まず、この回に結果が出た分析と、そのときのあなたの結論、主題のいまの答えを並べます。
その後で、この回の結果が主題のいまの答えにどう効くかを、あなたの見立てとして聞きます。見立ては、主題の答えの1文になります。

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
  The analyst sees no statement of a draft here: the drafts are not checked yet
  (ADR-0073).
- When the root has no answer yet, list every design whose journal holds an event, leave
  out いまの答え and the line that names the three directions, and open the question with
  「この回の結果から、主題についていま何が言えますか。あなたの言葉で書いてください。」
  instead of its first two lines. The three lines above the list then read:
  ここでは、主題の答えを初めて書きます。
  まず、結果が出た分析と、そのときのあなたの結論を並べます。
  その後で、この結果から主題についていま何が言えるかを、あなたの見立てとして聞きます。見立ては、主題の答えの1文になります。

Wait for the reply. What happens next depends on it:

- When the analyst writes a view, the view becomes one statement of the root's draft with
  `"analyst_view": true` and a `text` exactly as the analyst wrote it, line breaks included.
  Never reword, shorten, split or merge it, and never correct a number in it. You choose its
  `kind` and the analyst confirms the place in *Before writing: the question*. Its `cites` are the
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
  analyst says the new one replaces it. The part *Before writing: the question* shows both, so the analyst can
  say so there.

#### Before writing: the question

Ask it once, after the reply to the view and before the `tree_io answer` of this reflection.
When you come back to this step from Step T4, do not ask again for the results: check the
new draft of that node as **The draft** of *Before writing: results no answer above rests on*
says and show it under 直した所 before it is sent.

**The question.** Skip the question and send the answers only when `statement_changes`
is empty, no node leaves an event out, the analyst wrote no view,
no statement with `analyst_view` needs asking about (Step T2) and no claim seems to say
more than its cites. Otherwise show one block for the root and for each node with nodes
below it that has a part to show, the root first, then the nodes without nodes below
them under one heading, and ask once for all of them. A node without nodes below it that
has the part **Overstated** takes a block of its own. A block holds these parts in this
order, and a part with nothing in it is left out. An analyst who takes the
recommendation as it stands is stopped twice before the answers are written, for the
view and for this question, when the view passes the check.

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
   seems to say more: the record keeps no choice. Until the analyst chooses, the draft
   keeps each of them as it is, among the statements that stay.
7. **The draft** — the statements of the node that this round adds, changes and takes
   out, from `added`, `reworded` and `removed` of its entry; `kept` is a count and its
   statements are never written out.
8. **Removed** — every statement you removed from the draft of the node because it
   still broke the check after one rewrite: its text and what the violation says, in
   words of the record and never by its `kind`.
9. **The question** — once for all blocks, after the last block.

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

勧めのとおりに書くと、主題の答えはこう変わる
  変える [これまでわかっていること]
     前: 「{before}」
     後: 「{after}」 ← {4} を足す
  足す  [これまでわかっていること]（あなたの見立て）
     「{text}」 ← {1、2}
  足す  [注意すべきこと]
     「{text}」 ← この論点の分析の新しい結果
  外す  [まだ決められないこと] 「{text}」
  変えない文: {N}つ
記録と照らす検査に通らず、書かない文（{N}件）
  「{text}」 — 「{number}」が、根拠にした分析結果のどれにも書かれていない

── 論点「{question}」の答え ──
根拠に入れることを勧める分析結果: 2（{a few words of its content}）、4（{…}）
勧めなかった、この回の分析結果: 3（{a few words of its content}）、5（{…}）— {why not}
根拠より強く言っているように見える、前の答えの文（{N}件）
  文3. 「{text}」 ← 根拠は{what its cited events say}
     残す・弱める・落とすから選べます（書かなければ残します）。
勧めのとおりに書くと、この論点の答えはこう変わる
  {the lines of its draft, as under 主題}

── 下に論点を持たない論点の答え（自分の分析の新しい結果から書く） ──
論点「{question}」
  足す  [これまでわかっていること] 「{text}」
  変えない文: {N}つ
論点「{question}」（初めての答え）
  [これまでわかっていること] 「{text}」

「上に並べた文は、どれも記録と照らす検査を通っています。この文で、答えを書いてよいですか。
 外す番号、足す番号、見立ての言い直し、文の直し、前の答えの文の扱いがあれば、あわせて書いてください。
 直しがあれば、直した文を検査して、変わる所だけをもう一度並べます。」
```

- Number the results through the whole question, each once: a result written out under the
  root is not written out again, and the block of another node names it by that number
  with a few words of its content in brackets, so the analyst need not look it up above.
- A `hearing` event is listed as 人に聞いた答え, a `conclude` event as あなたの結論 and a
  `question` event as 問い, each before its content; any other event is 分析結果 and takes no
  word before it.
- A line of the draft is 足す, 変える or 外す, the word of the `kind` in brackets, then
  （あなたの見立て） for a statement with `analyst_view`, and the `text` as the output
  holds it. A node whose `first_answer` is `true` shows （初めての答え） and its statements
  without 足す. A block that recommends no result leaves out 勧めのとおりに書くと、. A
  statement that goes or changes because Step T1 reported it ends with （記録と合わなくなった）.
- A `claim` that cites a `contradicts` event ends with
  （分析設計の検証仮説には逆らう結果。この論点の答えは支える）, in the block of the root with
  （分析設計の検証仮説には逆らう結果。主題の答えは支える）, so that the analyst can move it
  before it is written (ADR-0076). An `undetermined` that cites one ends with
  （分析設計の検証仮説には逆らう結果） alone. The note stands on a line of 足す and on the 後
  line of 変える, after what follows ←, and never on 外す or on a line of 直した所 that
  takes a line back. The `direction` of a cited event is in the journal read in Step T1.
- A pair says what differs by the values of its `changed`, copied into words, never by
  comparing `before` and `after` yourself (ADR-0072):

  | In `changed` | On the line |
  |---|---|
  | `text` | 前: and 後: on two lines; without it the sentence is written once, on the line of 変える |
  | `kind` | both kinds in the brackets, [{前の種類} → {後の種類}]; without it the one kind |
  | `analyst_view_added`, `analyst_view_removed` | （分析者の見立てにした）, （分析者の見立てから外した） at the end |
  | `strength_added`, `strength_removed`, `strength_changed` | （どこまで言い切るか: {前} → {後}） at the end, each side 言える or 示唆まで; a side without a strength is 選んでいない |
  | `cites` | after ←, what it newly rests on with を足す and what it no longer rests on with を外す |
  | `cite_order` alone | （根拠の並び順だけが変わる） at the end; with another value, nothing |

- After ← comes what the statement newly rests on, from its `cites`: the numbers of the
  recommended results, and この論点の分析の新しい結果 for an event of the node's own design.
  A changed statement takes を足す after either, an added one takes neither:
  ← この論点の分析の新しい結果を足す. Under the last heading no line takes ←. A
  `contradicts` event from below that Step T2 makes the node cite has no number: say it
  after ← in a few words of its content.
- Say what the cited events say in a few words of their content (「冬の3か月の集計1つ」),
  never by their ids. When two or more statements are listed, mark them 文1, 文2, … through
  the whole question, so the analyst can name each; a single one takes no mark. Leave out
  、前の答えの文の扱い when no block has the part, 見立ての言い直し、 when no view is shown
  and 外す番号、足す番号、 when no result is listed.

**After the reply.** The analyst decides. Wait for the answer, and send nothing before it:
once the answers are written, another result or another wording needs another round.

- When the reply changes the draft (a number taken out or added, the view said again, a
  sentence corrected, a statement of **Overstated** weakened or dropped), change the
  file as the points below say, run `tree_io answer --dry-run` again and fix as under
  **The draft** of *Before writing: results no answer above rests on*.
  Then list only the lines that differ from the ones shown before, under
  直した所: a line of the new `statement_changes` that was not shown (a line about a
  statement shown before takes the place of its line), a line shown before that the new output no
  longer holds, as 足すのをやめる, 言い直しをやめる (with the sentence that stays) or
  外すのをやめる, each with why in brackets, and a statement
  removed in this check as 書かない文 and under no other head; the count 変えない文 is not listed again. 直した所 is
  the same question going on, and it ends with its short form.
- A statement of the draft the analyst corrects is changed as 弱める below says: their
  words exactly, with the mark, when they give them, and your rewrite under the rules of
  Step T2 when they do not.
- Send the answers only after the analyst takes the draft as it was last shown. However
  many times the draft is checked, it adds no round: only `tree_io answer` writes, once.

```
直した所（記録と照らす検査は通っている）
主題「{question}」
  足すのをやめる [注意すべきこと] 「{text}」（{3} を外した）
  変える  [これまでわかっていること]
     前: 「{before}」
     後: 「{after}」（あなたが選んだとおり弱めた）
ほかの文は、前に並べたとおり。

「この文で、答えを書いてよいですか。」
```

- Taking the recommendation as it stands confirms it, and the file that passed is sent.
  The analyst may also take numbers out, add numbers from the results you did not
  recommend, and say the view again.
- When the analyst asks for them, list every one by its content, the results shown before
  included, under the numbers that follow, and wait again. It is the same question going
  on: add no second closing question of your own.
- Never cite a result from below that the analyst did not confirm, other than a
  `contradicts` event Step T2 makes the node cite, in any statement of any node. When
  they confirm none, the answers are written without them.
- When the analyst says the view again or changes the results it rests on, the statement
  takes the new words exactly and the confirmed results as its `cites`, and is checked
  again with the draft. For every other confirmed result, add or rewrite the statements
  of the draft that rest on it, under the rules of Step T2. A statement that rests on a
  result the analyst took out leaves the draft.
- The view may also rest on an event the root's current answer already cites; the line
  根拠 of the view says how many. When the view would rest on no confirmed result and on
  no such event, it cannot be written: say so and ask which result it rests on.

For each statement of the part **Overstated**, the reply decides (ADR-0069):

- 残す: the statement is sent character for character, as Step T2 says.
- 落とす: the statement is left out of the draft. Its cites from below may then show in
  Step T5 under 前は答えの根拠にしていて、今は外している分析結果. When it is the last statement
  of the node, the answer cannot be written without it (`tree_io answer` takes one statement
  or more, and an answer is never withdrawn): say so in the same question and ask whether
  to keep or weaken it. That last statement is never listed as dropped.
- 弱める: the statement takes the analyst's words, exactly, when they give them, with
  `"analyst_view": true`: the words are theirs, and a violation of them is asked as for a
  view (ADR-0068). When they do not, rewrite only that statement to say no more than its
  cited events, under the rules of Step T2, with the same `kind` and the same `cites`.
- A listed statement the reply says nothing of is kept: never weaken or drop it on your own.
- Never write a weakened sentence for a statement with `analyst_view` (ADR-0068). When the
  analyst chooses 弱める for a view without saying how it reads, ask for the words: it is
  the same question going on. The view then reads exactly as they say, with the mark.

A statement weakened or dropped here is checked with the draft and shown under 直した所
before the answers are written: a weakened one as 変える with （あなたが選んだとおり弱めた）,
a dropped one as 外す with （あなたが選んだとおり落とした）. Step T5 names the same choice in
`{reason}`, as 「前の答えの文を、あなたが選んだとおり弱めた」 or
「前の答えの文を、あなたが選んだとおり落とした」, and is never the first place the analyst
reads the sentence (ADR-0074).
