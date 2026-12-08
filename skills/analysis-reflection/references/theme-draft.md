# /analysis-reflection — Draft the answers

Step T2 of [the theme reflection](theme-reflection.md), and the part of its Step T3 that
lists the results and checks the drafts. After each of the two, go back to the theme
reflection for what comes next.

### Step T2: Write the statements of each node

Work from the leaves up to the root question. For each node, the source is the journal
events of the designs linked to the node and to the nodes below it. A node whose branch
holds no journal event gets no answer in this round: say so in Step T5 instead.

The draft of the root and of a node with nodes below it does not yet cite an event of a
design linked only to a node below it that its current answer does not cite, other than a
`contradicts` event the rules below make it cite. A statement kept from the current answer
keeps its cites. A new result from below enters an answer above in **The draft** of Step
T3, where you recommend it, and the answer to the subject cites it only once the analyst
chose how far the sentence that cites it is said (ADR-0078 4). The root's draft is
finished there.

Each statement has a `kind`, a `text` and `cites`:

| `kind` | What the statement does |
|---|---|
| `claim` | これまでわかっていること — what the cited events let you say about the node's question |
| `undetermined` | まだ決められないこと — what the cited events leave open, even though the analysis ran |
| `weakening` | 注意すべきこと — a cited event that speaks against a claim, or a limit on how far it reaches |

Rules for every statement:

- Every statement cites one or more journal events (`{design_id}-E{nn}`) in `cites`.
  A sentence you cannot cite is not written.
- The answer of a parent node rests on the events of the designs linked to the nodes
  below it, read again for the parent's question: the source is the journal event, not
  the answer of a child. Never answer a parent from the progress of its children or from
  a count of them ("3つのうち2つが分析済み" is not an answer).
- A number appears only the way a cited event wrote it, sign included. Never compute a
  number: no ratio, difference, sum, average, rounding or unit conversion of recorded
  numbers. When the answer needs such a value, say that it is not recorded; the notebook
  computes it and the journal records it before an answer may state it.
- No date in `text`. The digits of `11月21日` are read as numbers and reported as
  violations. An id of a node, of a design linked to a node or of its event, and the N of
  "N回目の振り返り" up to the current round, are not read as numbers; any other id is.
  Event ids go in `cites`, so an answer rarely needs one in `text`.
- An event of kind `evidence` with `direction: contradicts` that bears on the node is
  always cited, never left out. Its `direction` is the lean against the hypothesis of its
  design, not against the answer of the node, so choose the `kind` by what the answer of
  the node says (ADR-0076). A result that speaks against the answer is cited in a
  `weakening`; one that bears it out may be cited in a `claim`.

A node that already has an answer starts from the statements of its current answer in
`tree_io get`, not from a blank draft. The new results are the journal events recorded
since that answer (for an answer with no `created_at`, the events of the branch it does
not cite). The display compares the two answers word for word: a statement that differs
by one character under the same cite shows as 「言っていることが変わった」 (ADR-0056), and a
rewording the reader cannot tell from a change buries the change that matters.

- A statement whose meaning the new results do not change is sent character for
  character as the current answer has it: the same `kind`, the same `text` and the same
  `cites`. Rewrite only the statements the new results change, and add a statement for
  what a new result says.
- Never restyle a number, a unit or the order of the words of a kept statement, and never
  merge or split kept statements. Move a statement to another `kind` only when its meaning
  changes (a claim that a new result leaves open becomes `undetermined`) or a rule of this
  step requires it.
- A statement no new result bears on is changed only where it breaks a rule of this step
  or where `tree_io answer` or `tree_check` reports a violation of it. Change only that
  part, and name the rule or the violation in Step T5. Reading old results again in other
  words is not a reason to change a statement. A `contradicts` event cited outside a
  `weakening` is no such break: never change the `kind` or the `text` of a kept statement
  for it (ADR-0076).
- A claim of the subject's current answer that no new result bears on and that seems to
  say more than the events it cites is sent as the current answer has it, and a sentence
  of the proposal rewrites it with `raised_for` of kind `says_more`, so the analyst
  chooses on the screen how far it is said, or leaves it (ADR-0078 7). Never weaken or
  drop it on your own. A claim that holds a `strength` and no `delegated` was chosen by the
  analyst, and a claim with `analyst_view` is theirs: neither is raised. A claim that holds
  `delegated` was chosen for the analyst on a delegated judgment: it is raised like any
  other claim that seems to say more, so that the analyst sees it once the screen is
  theirs again. A claim of an answer below the
  subject that seems to say more stays as it is: nothing asks about it, and you never
  weaken it. A claim a new result bears on is rewritten for that result as above, and is
  not raised.
- When the 主題の版 has gone up since a node's answer (`root_revision` is lower than the
  current one), rewrite that answer for the new 主題 where its question asks something new,
  and say so in Step T5. A statement the new 主題 does not change still keeps its words.
- A statement with `analyst_view` is sent character for character in every later round,
  with the mark, as the analyst wrote it (ADR-0068). Where a rule of this step, a new
  result or a new 主題 would change it, ask the analyst in Step T3, before the proposal
  is written: show the sentence and say what would change it. It changes only when the
  analyst says how it now reads, and then it reads exactly as they say.

#### Before writing: results no answer above rests on

**The list.** First apply the rules of Step T2 to the drafts: a `contradicts` event that
bears on a node is cited in its draft, in the `kind` Step T2 gives it, not offered. Write the drafts to a temporary
JSON file in the shape `tree_io answer` takes (`{"answers": [{"node_id": …, "statements": […]}]}`).
Leave out of the file a node whose draft has no statement yet,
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
analyst, who reads the checked drafts on the page of
*Before writing: the question* ([theme-ask.md](theme-ask.md)).

`analysed_since` holds each `undetermined` statement of the subject's current answer
whose question is analysed now: a question event it cites names another node, or is the
origin of one, and that node is analysed (`node_ids`). A sentence of the proposal
rewrites each of them, with `"raised_for": {"kind": "analysed_since"}` when no new
result of this round bears on it, and `tree_io propose` refuses a proposal that leaves
one as it is. Never decide yourself which `undetermined` statement is looked at again:
the list is the command's.

Each entry falls in one of three groups:

- `shown_before` is `false` and `last_cited_round` is `null`: a result new to the list in
  this round, which you recommend for the answer of that node or not.
- `shown_before` is `true`: a result shown in an earlier round that no answer took. It
  is not raised again unless a result of this round changes what it means.
- `shown_before` is `false` and `last_cited_round` is a round: a result an earlier answer
  of the node rested on and the draft does not. Step T5 lists it with that round.

**What you recommend.** Recommend a new result when the answer of the node needs it: for
the root, when it bears out, limits or leaves open what your draft says. A detail of a
result you already recommend, a result that speaks of something the node's question does
not ask, and a candidate for the next analysis are not recommended. Know for each
recommended result the part of the answer it bears on, and whether it goes in as
これまでわかっていること, 注意すべきこと or まだ決められないこと. For each result new to this
round that you do not recommend for the subject, say why not in a few words: the reason
goes into `left_out` of the proposal and the page shows it. Never write a reason into a
statement (ADR-0069).

Raise a result shown before to the recommended ones only when a result of this round
changes what it means: a new result bears it out, speaks against it, or answers what it
left open. Every other result shown before stays out.

**The draft.** Finish the drafts as they read with what you recommend: add or rewrite,
under the rules of Step T2, the statements that rest on a recommended result. A
recommended result that bears out a claim goes into its `cites`; one that limits it or
leaves it open gets a statement of its own, in the `kind` you gave it. Write every draft
to a temporary JSON file in the shape `tree_io answer` takes, and run the command that
checks it the way `tree_io answer` does and writes nothing (ADR-0075):

```bash
tree_io answer --theme {theme_id} --dry-run < {file}
```

- Exit code 3: `violations` is not empty and `statement_changes` is `null`. Fix each
  violation as **A violation** below says (a statement you wrote: one rewrite, then remove
  it and keep a note) and run it again. A statement with `analyst_view` that breaks the
  check is asked about before the proposal is written, in the words given there: never
  rewrite or remove it yourself (ADR-0068).
- Exit code 0: `statement_changes` holds one entry for each node whose statements change:
  `first_answer`, `kept` (how many statements stay) and the statements under `added`,
  `removed` and `reworded` (pairs of `before` and `after`, with what differs under
  `changed`). Exit code 1 is as for `tree_io answer`.

The analyst reads a statement of a draft only on the page, from the proposal, and the
proposal is written only from drafts for which `statement_changes` is not `null`
(ADR-0073, ADR-0081). Never write a statement of a draft into the chat, and never work
out by hand, from the file or from two answers, which statements change: the command
compares them the way `tree_io answer` does (ADR-0072). Every node of
`statement_changes` goes into the proposal, whatever its depth, a node without nodes
below it included (ADR-0074); the page folds the nodes below the subject and opens them
when asked (ADR-0078 3). A node written with the same statements (in another order, or
said again for a new 主題) has no entry there.

**A violation.** What `tree_io answer --dry-run` and `tree_io answer` report is fixed here:

| Violation `kind` | How to fix it |
|---|---|
| `number-not-cited` | The number in `text` is in none of the cited events; the violation's `fix` says so. Rewrite it the way the record wrote it: the same digits and the same sign. When the record states the direction in words ("3.2ポイント減った"), use those words instead of a sign ("−3.2"). If another event of the branch records the number, cite it, a value to compare with ("1を超える") included. If no event records it, the number was computed or remembered: take it out |
| `missing-event` | The cited id is not in the journal of its design. Cite the event you actually read, or take the cite out |
| `unlinked-design` | The cited event belongs to a design that is linked neither to the node nor to a node below it. Cite an event from the node's own branch, or take the cite out |
| `stated-without-verdict` | The statement has `strength` `stated` and cites an event of the design in `text`, which tests a hypothesis that is neither supported nor rejected; the violation's `fix` says so. Write the statement with `strength` `suggested`, or as an `undetermined` statement without a strength. Never change the status of a design to make an answer pass |

Never edit a journal to make an answer pass, and never add a number to a journal that the
analysis did not produce. When a statement you wrote still violates after one rewrite,
remove the statement from the draft and keep a note of its text and the violation, to
say with the question before writing ([theme-ask.md](theme-ask.md), step 3). When every statement of a node is
removed or leaves the draft, send no answer for that node in this round.

A statement with `analyst_view` that violates is never rewritten and never removed by you
(ADR-0068). Show the analyst the violation and the sentence as they wrote it, and ask how
it should read:

```
あなたの見立ての文を、どう直すかを決めます。
見立ての「{the number or the result}」が、根拠にした分析結果のどれにも書かれていません。
直した文か、足す分析結果を答えると、その文と根拠で、もう一度確かめます。答えるまでは、何も書きません。
文をどう直しますか。根拠にする分析結果を足すこともできます。
```

Put what the analyst says into the draft, exactly as they say it and with the mark, and
run `tree_io answer --dry-run` again. Asking this ends no question and writes nothing:
also after Step T4, the answers are written only by the confirmation of
[Send the answers](theme-write.md). When they take the sentence back, leave it out and
list it under Removed statements in Step T5.
