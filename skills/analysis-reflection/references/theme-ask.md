# /analysis-reflection — Ask before the answers are written

The parts of Step T3 of [the theme reflection](theme-reflection.md) that stop for the
analyst, kept here because they are read only once the statements of every node are
drafted and checked (Step T2 and *Before writing: results no answer above rests on*).
The three parts follow each other. After the last, go back to the theme reflection for
what comes next.

#### Before writing: statements that seem to say more

Asked only when the list below is not empty: every claim of a node's current answer that
seems to say more than the events it cites and that Step T2 keeps as it is. Ask once for
all of them, before the proposal is written. Without such a claim, ask nothing here.
Until the analyst chooses, the draft keeps each of them as it is.

```
前の答えの文のうち、根拠より強く言っているように見える文をどう扱うかを決めます。
文ごとに、その文と、根拠にした分析結果が言っていることを並べます。
選んだとおりに、主題への答えを更新する案に入れます。

根拠より強く言っているように見える、前の答えの文（{N}件）
主題「{question}」
  文1. 「{text}」 ← 根拠は{what its cited events say}
     残す・弱めるから選べます（書かなければ残します）。
  文2. 「{text}」（あなたの見立て） ← 根拠は{what its cited events say}
     残す・弱めるから選べます（書かなければ残します）。弱めるときは、文をあなたの言葉で書いてください。
論点「{question}」
  文3. 「{text}」 ← 根拠は{what its cited events say}
     残す・弱める・落とすから選べます（書かなければ残します）。
```

- Only a claim of the current answer is listed, never a statement this round's draft
  adds. A claim the analyst kept in an earlier round is listed again while it still
  seems to say more: the record keeps no choice.
- A claim with `analyst_view` that seems to say more is listed here with
  （あなたの見立て）, and its line asks for the analyst's words.
- Say what the cited events say in a few words of their content (「冬の3か月の集計1つ」),
  never by their ids. When two or more statements are listed, mark them 文1, 文2, …
  through the whole question; a single one takes no mark.

For each statement, the reply decides (ADR-0069):

- 残す: the statement is sent character for character, as Step T2 says.
- 落とす: the statement is left out of the draft. When it is the last statement of the
  node, the answer cannot be written without it (an answer takes one statement or more,
  and is never withdrawn): say so in the same question and ask whether to keep or weaken
  it. That last statement is never listed as dropped. A statement of the subject is not offered 落とす: the proposal rewrites and adds
  sentences of the subject, and takes none out.
- 弱める: the statement takes the analyst's words, exactly, when they give them, with
  `"analyst_view": true`: the words are theirs (ADR-0068). When they do not, rewrite only
  that statement to say no more than its cited events, under the rules of Step T2, with
  the same `kind` and the same `cites`.
- A listed statement the reply says nothing of is kept: never weaken or drop it on your own.
- Never write a weakened sentence for a statement with `analyst_view` (ADR-0068). When
  the analyst chooses 弱める for a view without saying how it reads, ask for the words:
  it is the same question going on.

Change the drafts as the reply says and check them again as **The draft** of
[theme-draft.md](theme-draft.md) says. A statement weakened or dropped here is checked
with the draft and goes into the proposal, a statement of the subject as a sentence that
rewrites it, so the page shows it before the answers are written. Step T5 names the same
choice in `{reason}`, as 「前の答えの文を、あなたが選んだとおり弱めた」 or
「前の答えの文を、あなたが選んだとおり落とした」, and is never the first place the analyst
reads the sentence (ADR-0074).

#### Before writing: the question

Everything the reflection asks before it writes the answers is asked on one screen: a
section of the tree's HTML where the analyst chooses, for each sentence of the subject
that changes, how far it is said (ADR-0078). The answers below the subject are not
chosen: they say what was measured.

**A round that changes nothing.** When the checked drafts change no statement of any
node (`statement_changes` is empty), show no screen and write no answer, no mark and no
proposal: there is nothing to choose. End every exploration of the round whose result
waits, each design of `design_ids` in `tree_io position` whose `stage` is
`awaiting_reflection`:

```bash
design_io transition --id {design_id} --target explored
```

Ask nothing about them and record no `conclude` event. Then run
`tree_io render --design {design_id}` for each design you ended (after a stop that left
none to end, for each design of `design_ids`), and tell the analyst, with one
`分析ノート:` line for each of them, from the `path` and `anchor` it prints:

```
今回の結果では、主題の答えも論点の答えも変わらない。結果は分析ノートで見られる。
分析ノート: {path}#{anchor}
```

Skip the rest of this part, the next part, *Send the answers* and Step T4, and go to
Step T5. Run again after a stop, it ends what is left and says the same. The question
is skipped only then: a round that changes a statement is asked, even with no result to
recommend.

A statement with `analyst_view` that Step T2 says to ask about is asked about first,
before the proposal is written: show the sentence, say what would change it, and put what
the analyst says into the draft, exactly as they say it.

1. Write the proposal from the drafts that passed the check. It writes nothing but the
   proposal: the tree, the designs and the journals stay as they are (ADR-0081).

```bash
tree_io propose --theme {theme_id} < {file}
```

   The file holds:

   | Field | What it takes |
   |---|---|
   | `answers` | The checked draft of every node but the subject, as `tree_io answer` takes them |
   | `sentences` | One entry for each statement of the subject's draft that `statement_changes` lists under `added` or `reworded`. `replaces` is the `text` of the statement it rewrites (the `before` of the pair), and is left out for an added one. When the subject's draft changes no statement and an answer below does, `sentences` is `[]`: the page asks for no choice of strength, and lays out the answers below with their analyses to set aside |
   | `variants` of a sentence | What each choice would write, as statements with their `cites`: `stated` writes the claim with `"strength": "stated"`; `suggested` writes it with `"strength": "suggested"`, and with it the statement of the draft that limits it or leaves it open, when there is one; `undetermined` writes no claim and one `undetermined` statement that says what cannot be said yet |
   | `proposed_strength`, `reason` | The choice the cited results support, and why, in one sentence of the words of those results. The analyst reads both only after choosing |
   | `spoken` of a variant | How the statements of that variant are said to the customer, in one or two sentences. Every variant holds its `spoken`, so the line is ready whichever choice the analyst makes. It rests on the records those statements cite |
   | `spoken_kept` | For each statement of the subject's current answer that no sentence rewrites, by its `text`: how it is said to the customer. Every such statement has its entry, and the command refuses a missing or an extra one. The analyst's view takes no entry: it is said as the analyst wrote it (ADR-0068) |
   | `expected_questions` | Five at most: questions the customer may ask that are hard to answer from the results. Each holds the `question`, the one sentence it `bears_on` (its number, from 1), the records it `cites`, and `answers`: one answer for each choice that sentence holds, keyed `stated`, `suggested`, `undetermined`. A question on two sentences is written as two |
   | `not_yet` | What the results of this round cannot say yet. Each item holds its `text`, the sentences it `bears_on` (their numbers), the records it `cites`, and `how_to_find_out`: what would have to be looked into for it to be said. The command refuses an item without it |
   | `left_out` | For each result new to this round that an answer below cites and no sentence does, by its event id: why it is not behind the answer to the subject, as **What you recommend** of [theme-draft.md](theme-draft.md) gave it |
   | `review_advised` | The ids of the explorations whose only check of the numbers adds up figures within the data, against no total from outside it (the guide to a review of the result in the design reflection, Step 4) |

   What is spoken says what the statements beside it say, in the words a customer
   hears: never add a cause, an effect or a comparison those statements do not state.
   A statement that says use went on the month after is not spoken as one thing leading
   to the other. A spoken line holds no number the statements beside it do not hold. A
   kept statement holds no strength the analyst chose, so say it as it reads: never more
   surely. An answer to an expected question and an item of `not_yet` follow the same
   rule against the records they cite, and none of them recommends what to do. When
   `sentences` is `[]`, leave out `spoken_kept`, `expected_questions` and `not_yet`: the
   subject keeps its answer, and the command refuses them.

   Never decide yourself whether a warning is shown, and never write one into a
   `reason`: the page and the chat warn from `bears_on` alone, when the analyst states a
   sentence an item bears on, and say items that cite the same record once. A warning
   stops no choice: the analyst may still state the sentence.

   A statement that cites a `contradicts` event outside a `weakening` is followed on the
   page and in the chat by （分析設計の検証仮説には逆らう結果。主題の答えは支える）, or, in an
   answer below, by （分析設計の検証仮説には逆らう結果。この論点の答えは支える）, so that the
   analyst can move it before it is written. An `undetermined` that cites one is followed
   by （分析設計の検証仮説には逆らう結果） alone. The screen reads the `direction` from the
   journal: never write the note into a `text`.

   - Exit code 3: `violations` is not empty and nothing is written. Fix each as
     **A violation** of [theme-draft.md](theme-draft.md) says and run it again. A
     violation with `where` is in a line that is only said: `where` names the field
     that holds it.
   - Exit code 1: the reason is on stderr and names what the proposal lacks (a choice a
     sentence must hold, one it may not hold because a cited confirmation has no
     verdict, a result without its reason in `left_out`). Fix the file and run it again.
   - Never write `.insight/themes/{theme_id}_proposal.yaml` yourself.
2. Rebuild the page, so that it holds the screen:

```bash
tree_io render --theme {theme_id}
```

3. Show the `path` that `render` printed on a line of its own, in a form the host opens
   (a code block `open {path}`, with the full path), and ask once:

```
今回の分析結果で、主題への答えをどう更新するかを決めます。決めるのは、主題への答えの文ごとに、顧客や読者にどこまで言い切るかです。
論点ツリーのページの「今回の分析結果で、主題への答えをどう更新するか」に、変わる文と、もとになった分析の記録と結果を並べました。
ページで文ごとに選び、「選んだ内容を、チャットに貼る文にまとめる」を押して、できた文をこのチャットに貼ってください。貼ると、選んだとおりに主題への答えを書きます。貼るまでは、答えも分析の記録も変わりません。
ページを開けないときは、そう書いてください。ページと同じ内容をこのチャットに出します。
```

   When `sentences` is `[]`, ask this instead:

```
今回の分析結果で、論点への答えをどう更新するかを確かめます。主題への答えの文は、今回は変わりません。
論点ツリーのページの「今回の分析結果で、論点への答えをどう更新するか」に、論点の答えに書く文と、もとになった分析を並べました。
ページで確かめ、「選んだ内容を、チャットに貼る文にまとめる」を押して、できた文をこのチャットに貼ってください。貼ると、そのとおりに論点への答えを書きます。貼るまでは、答えも分析の記録も変わりません。
ページを開けないときは、そう書いてください。ページと同じ内容をこのチャットに出します。
```

**Without the page.** When the analyst says the page cannot be opened, run:

```bash
tree_io chat --theme {theme_id}
```

Show its `text` as it is: never reword, shorten or reorder it, since the page says
the same sentences from the same screen (ADR-0072). When the analyst names a figure by
its analysis and number, find it in `figures`, show its `before_sending` line, then
send that one file (`path`) with the host's tool to send a file. One figure each time
it is named: never send a figure the analyst did not name. A host that cannot send a
file says nothing more: the text alone holds what each figure shows.

The analyst replies in the shape the text ends with. Read it into the reply: the
reason of each analysis set aside as they wrote it, the ids of a review asked for first,
and the view, when the reply holds one, as the statement *The view* below makes of it:

```json
{"round": 2, "choices": {"1": "stated", "3": "undetermined"}, "set_aside": {"GYM-H02": "声をかけた店が少ない"}}
```

and show what it says, again as it is:

```bash
tree_io chat --theme {theme_id} --with-reply < {file}
```

When `review` is not empty, the reply chooses nothing: go on with **A review first**
below. When the analyst changes a line, the command runs again with the new reply. While
the reply lacks something, `confirm` is null: wait for the missing line. Once `confirm`
is not null and the analyst says the answer may be written, the reply goes on as a reply
pasted from the page: *Before writing: the reply* reads it, *Send the answers* passes
each entry of `not_used_yet` to `design_io not-used-yet` and `confirm` to
`tree_io confirm`, as the output gives them. Never build them yourself from the reply.

Wait for the reply. Until the reply, never run `tree_io answer`, `tree_io confirm`,
`design_io not-used-yet` or `design_io transition`: the analyst has confirmed nothing yet.

#### Before writing: the reply

The reply is the text the page gathers, pasted or written in the same shape:

```
GYM の主題への答えを更新する案（2回目の振り返り）への返事
1 の文: 言える
3 の文: まだ言えない
GYM-H02 の結果は今回はまだ答えに使わない: 声をかけた店が少ない
見立て: 退会は入会直後の数か月で決まると見る
```

- The first line names the round the proposal would write. Pass that number as `round`:
  `tree_io confirm` refuses a reply to another round, and you then show the page again.
- `N の文: {言える | 示唆まで | まだ言えない}` is the choice for sentence N of the screen:
  `stated`, `suggested` or `undetermined`.
- `{design_id} の結果は今回はまだ答えに使わない: {reason}` sets that analysis aside, with
  the reason in the analyst's words. Every sentence that rests on it takes no choice and
  is not written, and no answer of this round cites it (ADR-0080).
- `見立て: {text}` is the analyst's view of the subject, optional.
- A reply to a screen with no sentence of the subject holds no `N の文` line, and
  `choices` is `{}`. It may still set an analysis aside and hold a view.

Never choose for the analyst. When a sentence that rests on no analysis set aside has no
line, or an analysis set aside has no reason, ask for the missing choice and wait: it is
the same question going on, and nothing is written meanwhile. When the analyst corrects
the wording of a sentence instead of choosing, change the drafts, check them, run
`tree_io propose` and `tree_io render` again, say which sentences changed, and ask for
the reply to the new page. However many times the draft is checked and the proposal
written again, it adds no round: only the confirmation writes, once.

**A review first.** A reply that holds a line
`{design_id} の結果は、答えを更新する前にレビューを受ける` chooses nothing: write no answer
and no mark. Run `/analysis-review {design_id}` for each design it names. After the
review, draft and check again, run `tree_io propose` again, since the verdict and the
comments may change what a sentence can say, rebuild the page and ask the question of
the part above again. An analysis that is `in_review` or `revision_requested` and behind
an answer of the round stops the confirmation: `tree_io confirm` refuses it. Have the
review approved, or run `/analysis-revision` for it, before the round is confirmed.

**The view.** Only when the reply holds one. The view becomes one statement of the
subject with `"analyst_view": true` and a `text` exactly as the analyst wrote it. Never reword,
shorten, split or merge it, and never correct a number in it (ADR-0068). You choose its
`kind` and recommend the results it rests on as its `cites`, from the results the screen
showed and never from an analysis the reply sets aside (`tree_io confirm` refuses it). Check it with the choices of the reply, writing nothing:

```bash
tree_io confirm --theme {theme_id} --dry-run < {file}
```

The file is what *Send the answers* sends, with the view:

```json
{"round": 2, "choices": {"1": "stated", "3": "undetermined"}, "set_aside": ["GYM-H02"], "view": {"kind": "claim", "text": "退会は入会直後の数か月で決まると見る", "cites": ["GYM-H01-E01"], "analyst_view": true}}
```

Ask once, before anything is written:

```
あなたの見立てを、主題への答えにどう書くかを確かめます。
見立ての文、答えの中で置く所、根拠にする分析結果を並べます。
よければ、選んだ内容と一緒に主題への答えを書きます。

あなたの見立て（あなたの言葉のまま書く）
  「{the view as written}」
  置く所: {これまでわかっていること | 注意すべきこと | まだ決められないこと}
  根拠にする分析結果
    1. {content}（{design_id}）
       — {reason}

「この置く所と根拠で、書いてよいですか。根拠を足す・外す、見立てを言い直すときは、あわせて書いてください。」
```

- A view that breaks the check is never rewritten or removed by you: ask how it should
  read, as **A violation** of [theme-draft.md](theme-draft.md) says.
- When the analyst says the view again or changes the results it rests on, the
  statement takes the new words exactly and the confirmed results, and is checked again. A view that would
  rest on no result cannot be written: say so and ask which result it rests on.
- A view of an earlier round stays beside the new one: the confirmation adds
  statements of the subject and rewrites them, and takes none out.

Once every sentence has its choice or is set aside, and the view is confirmed, go on to
*Send the answers* ([theme-write.md](theme-write.md)).
