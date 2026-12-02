# /analysis-reflection — Write and check the answers

The end of Step T3 and Step T4 of [the theme reflection](theme-reflection.md), kept here
because they are read only once the analyst has replied to
[the question before writing](theme-ask.md).

#### Send the answers

The confirmation is the one write of the round, done only on the reply the analyst gave
([the reply](theme-ask.md)). It takes three commands, in this order:

1. For each analysis the reply sets aside, write the mark and the reason, in the
   analyst's words. Skip an analysis whose `stage` in `design_io stage --id {design_id}`
   is `not_used_yet` already, with that reason in `not_used_reason`:

```bash
echo '{"content": "声をかけた店が少ない"}' | design_io not-used-yet --id GYM-H02
```

2. Write the answers. One call is one reflection round: `tree_io` builds the answer to
   the subject from the proposal and the choices, leaves out every statement that cites
   an analysis set aside, checks the answers as `tree_io answer` does, appends them and
   records the choices in the proposal. `tree_io` sets `round` and `root_revision` of
   each answer; the `round` of the reply only says which proposal it answers. Earlier
   rounds stay as they are.

```bash
echo '{"round": 2, "choices": {"1": "suggested", "3": "undetermined"}, "set_aside": ["GYM-H02"]}' | tree_io confirm --theme GYM
```

   `round` is the round in the first line of the reply; `choices` holds the choice of
   each sentence by its number; `set_aside` names the analyses of item 1; `view` is the
   statement the analyst confirmed, when the reply held a view.
3. End every exploration of the round whose result waits: each design of `design_ids` in
   `tree_io position` whose `stage` is `awaiting_reflection`, whether or not an answer
   cites it (ADR-0078 9). An analysis not used yet stays as it is.

```bash
design_io transition --id GYM-H01 --target explored
```

   Record no `conclude` event and ask nothing: the analyst chose on the screen, and the
   ending of a confirmation was asked before it.

When any of the three stops halfway, run the three again from the first, with the same
reply: a mark already written is skipped, the same answers are unchanged, the choices are
recorded if they were not, and a design already ended is no longer listed. It adds no
round.

Never write `.insight/themes/{theme_id}_tree.yaml` or the proposal with the Write or
Edit tool: the hook rejects a rewritten answer, and only `tree_io confirm` checks the
answers before they land.

`tree_io confirm` reports on stdout what `tree_io answer` reports:

- Exit code 0: the answers are written. `written` lists the nodes that got an answer in
  this round, each with `previous_round` (`null` for a first answer) and `restated`
  (`true` when the statements are the same as before and only the root revision is newer).
  `unchanged` lists the nodes whose statements equal their current answer under the
  current root revision; nothing is written for them. `round` is the last round the tree
  now holds.
- Exit code 3: `violations` is not empty and `tree_io` wrote nothing, for any node. The
  proposal passed the check, so the record changed since: for each violation, fix it as
  **A violation** of [the draft](theme-draft.md) says, write the proposal again and ask
  for the reply to the new page.
- Exit code 1: nothing was written, and the reason is on stderr. When it names the reply
  (another round, a sentence without a choice, a choice the sentence does not hold, an
  analysis set aside without its mark), put that right, asking the analyst where the
  reply itself lacks it. When it names an analysis a review holds, do as **A review
  first** of [the reply](theme-ask.md) says. When a tree, design or journal file cannot
  be read, report the message to the analyst and stop.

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
and never show an answer that `tree_check` reports. The proposal shown in Step T3 passed
the same check before it was written (ADR-0073).
