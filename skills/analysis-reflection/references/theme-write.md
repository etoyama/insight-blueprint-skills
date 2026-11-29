# /analysis-reflection — Write and check the answers

The end of Step T3 and Step T4 of [the theme reflection](theme-reflection.md), kept here
because they are read only once [the question before writing](theme-answers.md) is asked,
or when a check of the draft reports a violation.

#### Send the answers

Send the answers of every node of this reflection in one call. One call is one reflection
round: `tree_io` sets `round` and `root_revision` itself, appends the answers, and leaves
earlier rounds as they are. Send the file that passed `tree_io answer --dry-run` as it is,
the one whose statements the analyst took: never edit it between the check and the call.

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
- Exit code 3: `violations` is not empty and `tree_io` wrote nothing, for any node. The
  file passed the check, so the record changed since: fix each violation of a statement
  you wrote, check the draft again and show 直した所 before you send it.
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
the part **Removed** of the question and for Step T5. When every statement of a node is
removed or leaves the draft, send no answer for that node in this round.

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

Once the answers are written, show no answer to the analyst before `tree_check` has run,
and never show an answer that `tree_check` reports. The draft shown in Step T3 passed the
same check before it was written (ADR-0073).
