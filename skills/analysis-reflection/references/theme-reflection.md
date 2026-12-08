# /analysis-reflection — Theme Reflection

The reflection across the designs of a theme, from Step 0 of
[the /analysis-reflection SKILL.md](../SKILL.md).

## Theme Reflection

Writes the current answer of each node of the theme's question tree, then shows the next
candidates and records the decision the analyst takes. An answer is a list
of statements, and each statement cites the journal events it rests on. The analyst sees
an answer only after the tree check has passed (ADR-0025). A statement of the root's answer
may be the analyst's view, in the analyst's own words (ADR-0068). What the reflection asks
before it writes is asked on one screen, where the analyst chooses how far each sentence
of the subject is said (ADR-0078). When `/analysis-auto` runs it, a gate whose judgment
`delegation.gates` holds is answered by the driver without asking: the screen of Step T3
(`strength`) and the decision of Step T7 (`next_question`), as
[delegation.md](../../analysis-auto/references/delegation.md) says. With `strength` delegated,
an agent that did not write the draft reads it for holes at Step T3, as a `hole_hunt`,
before the driver replies to the screen. The sentences of its
templates are shown as written (Language Rules of the SKILL.md).

### Step T1: Load the tree, its designs and their journals

1. `tree_io get --theme {theme_id}` — load the question tree (JSON). If it prints `{}`,
   the theme has no tree: "このテーマには論点ツリーがない。/analysis-framing {theme_id} で
   主題と論点を決めよう" → exit.
   If `{path}` in `tree_io: no tree at {path}` on stderr is not under this project's
   `.insight`, run it again from the project directory: never `cd` before, since `tree_io`
   reads the `.insight` of the directory it is run from.
2. `tree_io progress --theme {theme_id}` — the progress of each node, derived from its
   linked designs. Each node has `progress`, its word (`not_started` 未着手,
   `investigating` 調べている, `stopped` 止めた, `analyzed` 分析済み), and `below`, how many nodes under it have
   each word. A node with no design of its own but one below it has `progress` `null` and
   is shown by its `below`, as the page shows it (Step T5).
3. For every design id in the `design_ids` of any node, read
   `.insight/designs/{design_id}_journal.yaml` with the Read tool. A design without a
   journal has no events to cite.
4. `tree_check --theme {theme_id}` — whether the current answers still agree with the
   record. It reads the tree and the journals and writes nothing. Exit code 1: the
   current answer of each node it reports no longer agrees with the record, which changed
   after that answer was written. Give each such node a draft in Step T2 that puts the
   reported statement right, so that it is written by the one `tree_io answer` of this
   reflection and not in a round of its own after Step T4. When a reported node has no
   event left to cite, leave it: an answer cannot be withdrawn. List it under "Stale
   answers" in Step T5 with its violations and show its answer nowhere. A violation of
   the kind `unknown-judgment` names no answer to put right: a record holds the mark of a
   delegated judgment that the delegation record does not hold. Follow its `fix`. Do not
   rewrite the statement, the decision or the event it names, and tell the analyst which
   record it is; go on with the other nodes. Exit code 2: the check could not run (the
   message is on stderr): report the message to the analyst and stop.
5. `tree_io position --theme {theme_id}` — where the walk stands, and whether the screen
   of Step T3 is shown (`screen`). Never work out yourself whether the screen is shown.
   - `ask_first` is not empty: those analyses are asked how they end before the screen.
     Say so and exit: `/analysis-reflection {design_id}` comes first for each.
   - Its `state` is `concluded`, `screen` is false and every design of its `design_ids`
     has the stage `stopped` in `nodes`: the round has no result to answer from. Tell
     the analyst "今回任せた分析はどれも止めたので、新しい結果は無い。" and show each of
     those designs with its 止めた理由, as `design_io stage --id {design_id}` gives it in
     `stop_reason`. Then ask whether the current answers stay as they are, and wait:

     ```
     主題と論点の今の答えを、このまま残すかを決めます。
     上に、今回止めた分析と、止めた理由を並べました。
     残すと答えると、今回は答えを書かずに、次に調べる論点を決める所に進みます。変えると答えると、どの答えをどう変えるかを聞いてから、答えの案を作ります。
     今の答えを、このまま残しますか。理由を読んで変えたい答えがあれば、その答えと理由を書いてください。
     ```

     When they
     stay and the check reported no node, write no answer for this round:
     skip Steps T2 to T5 and go to Step T6. When the analyst wants an answer changed by what a reason
     says, or the check reported a node, go on with Step T2 as usual.
   - Its `state` is `concluded`, `screen` is false and a design of the round is not
     stopped: the round is confirmed already. Write nothing: go to Step T5.
   - `screen` is true: go on with Step T2.
   - Its `state` is `no_decision`: the tree names no node to investigate yet, so no
     round has run. Tell the analyst "最初に調べる論点がまだ決まっていない。/analysis-framing
     {theme_id} で決めよう" and exit.
   - Otherwise the round is not ready: an analysis of `design_ids` is still at work, or
     a node of `undesigned_node_ids` has none. Say which, and exit.
   A design whose stage is `not_used_yet` in `nodes` is never answered from: draft no
   statement on its results. Its reason is `not_used_reason` of `design_io stage`.

### Step T2: Write the statements of each node

Read [theme-draft.md](theme-draft.md) when you reach this step, and follow its Step T2 there.

### Step T3: Write the answers through tree_io

Its four parts come in this order. After each part, come back here for the next one.
Nothing but the proposal and the page is written before the last one.

#### Before writing: results no answer above rests on

Read [theme-draft.md](theme-draft.md) when you reach this part, and follow this part there.

#### Before writing: the question

Read [theme-ask.md](theme-ask.md) when you reach this part, and follow this part there.

#### Before writing: the reply

Read [theme-ask.md](theme-ask.md) when you reach this part, and follow this part there.

#### Send the answers

Read [theme-write.md](theme-write.md) when you reach this part, and follow this part there.

### Step T4: Check the tree after writing

Read [theme-write.md](theme-write.md) when you reach this step, and follow its Step T4 there.

### Step T5: Present the current answers

Read [theme-present.md](theme-present.md) when you reach this step, and follow its Step T5 there.

### Step T6: Show the next candidates

Read [theme-decide.md](theme-decide.md) when you reach this step, and follow its Step T6 there.

### Step T7: Record what the analyst heard and decided (KEEP gate)

Read [theme-decide.md](theme-decide.md) when you reach this step, and follow its Step T7 there.
