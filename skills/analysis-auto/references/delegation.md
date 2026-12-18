# /analysis-auto — Delegated judgments

*Delegated judgments* of [the /analysis-auto SKILL.md](../SKILL.md), kept here because only a
walk whose analyst leaves judgments to the driver needs it
([ADR-0085](../../../docs/adr/0085-the-agent-answers-the-gates-the-analyst-delegated.md),
[ADR-0086](../../../docs/adr/0086-delegation-and-reasons-are-kept-in-one-file-per-theme.md)).

The analyst may leave some judgments to you and step away. Which judgments, and until when,
is a record of the theme: `tree_io delegate` writes it, `tree_io position` reads it, and
`tree_io end-delegation` ends it. Nothing else delegates a judgment. While a scope is in
force, `tree_io judge` adds to the same record the judgments you make for the analyst, each
with its reason (*Answering a delegated gate*).

### Asking what is delegated

A KEEP gate, asked once. When the analyst says they leave judgments to you (「判断は任せる」,
「進めておいて」, or that they step away), ask before the walk goes on, in a round of one node
and in a round of several nodes alike.

- The theme needs its first decision: `tree_io delegate` refuses a theme without one. When
  `tree_io position` prints `no_tree` or `no_decision`, finish Step 2 first, whose gates are
  the analyst's, and ask right after it.
- Ask one question and wait:

  ```
  私に任せる判断と、どこまで任せるかを決めます。
  任せられる判断は、次の5つです。
  1. 分析を任せる前の確認（今回任せる分析設計を、このまま任せるか）
  2. データに合わせて分析の範囲を直すこと（分析設計が読む期間や対象がデータに無いとき、データにある範囲に直して任せるか）
  3. 分析の終え方（戻った分析を、どの結論で終えるか）
  4. 主題への答えをどこまで言い切るか
  5. 次に調べる論点
  任せると答えると、選んだ判断では止まらずに私が決めて、巡回を続けます。選ばなかった判断では、今までどおり止まって聞きます。
  分析を任せる前の確認を任せると、分析設計を書いていない別のエージェントが、任せる分析設計を並べてレビューしてから任せます。分母・粒度・主指標に触れる指摘が出た分析設計は任せずに残すので、その回は終わらず、次の回へは進みません。
  データに合わせて分析の範囲を直すことを任せると、範囲を直した分析設計も、別のエージェントがレビューしてから任せます。直した分析設計が論点に答えなくなるという指摘が出たら、任せずに残します。任せないと、範囲を直した分析設計は必ず残して、戻ったときに聞きます。2 は、1 を任せたときだけ選べます。
  分析の終え方を任せると、結果も書いていない別のエージェントがレビューしてから決めます。分母・粒度・主指標に触れる指摘が出た分析は、結論を書かずに「まだ使わない」にします。数の確かめが合わなかった分析も、結論を書かずに「まだ使わない」にします。合わなかった所が残るときのほか、分析コードを実行した記録が無いときや、最後に実行した後に分析コードか結果か分析設計が書き換わったときも、合わなかったとします。外へ送ること、コストやリスクが高いときの判定、宣言したデータソースの外への通信、許可していないパッケージを使うこと、データソースの登録、論点を区切ること、主題そのものを見直すこと、任せた分析からの確認は、任せられないので、いつも止まって聞きます。
  任せるのは、いつでもやめられます。
  どの判断を任せますか。あわせて、どこまで任せるかを、次のどれかで答えてください。主題への答えに「まだ決められないこと」が無くなるまで、巡回を何回か終えるまで、決めた時刻まで。
  ```

- Never choose a judgment or an end the analyst did not name: when the reply leaves one
  out, ask for that one again. A reply such as 「全部」 names all five judgments, and names
  no end. A reply that names `scope_fix` without `handover_check` cannot be written: ask
  again whether the check before handing over is delegated too.
- Write the reply, with the judgments in `gates` and the end in `until`:

```bash
echo '{"gates": ["endings", "strength"], "until": {"kind": "rounds", "rounds": 2}}' | tree_io delegate --theme LIB
```

- It prints what `delegation` of `tree_io position` prints (below). When it exits non-zero,
  show stderr and delegate nothing: an end that is already reached is refused, and so is a
  judgment that is never delegated.
- Then tell the analyst what was written, from `gates` and `until` of the output, in the
  words of the two tables:

  ```
  任せる判断を記録しました。任せたのは {gates の言葉} で、{until の言葉} です。任せるのは、いつでもやめられます。
  ```

- Never write the delegation record yourself, with Write, Edit or a script. The hook refuses
  Write and Edit; a script is not seen by the hook, and is forbidden all the same: a scope
  the analyst did not give is not a scope.

#### The judgments

| `gates` | The judgment | Words for the analyst |
|---|---|---|
| `handover_check` | **check before handing over** (Step 3H) | 分析を任せる前の確認 |
| `scope_fix` | no gate of its own: whether the **check before handing over** also judges a design whose scope the precheck fixed to fit the data | データに合わせて分析の範囲を直すこと |
| `endings` | **reflection** (Step 3), **endings** (Step 3H) | 分析の終え方 |
| `strength` | the choice on the screen of the **theme reflection** | 主題への答えをどこまで言い切るか |
| `next_question` | the tree decision of the **theme reflection** | 次に調べる論点 |

Every other gate of the gate policy has no name here: it is the analyst's whatever the
record says.

#### Where it ends

| `until.kind` | Written as | It ends when | Words for the analyst |
|---|---|---|---|
| `subject_answered` | `{"kind": "subject_answered"}` | the answer to the subject written since holds no 「まだ決められないこと」 | 主題への答えに「まだ決められないこと」が無くなるまで |
| `rounds` | `{"kind": "rounds", "rounds": 2}` | that many tree decisions were written since | 巡回を {rounds} 回終えるまで |
| `time` | `{"kind": "time", "at": "2026-12-08T18:00:00+09:00"}` | that time has come | {at} を月日と時刻で言う。例: 12月8日 18:00 まで |

Write `at` with its date and its offset. A reply that names a time and no date means today,
and the offset is that of the analyst's clock. The sentence after the command says the time
back, so the analyst sees what was written.

### Reading what is delegated

`tree_io position` prints `delegation` with every decision: `state`, `gates` and `until`.
Read it at every position. Never work out yourself whether a scope has ended, from the
decisions, the answers or the clock.

| `state` | What it means | What to do |
|---|---|---|
| `none` | The analyst never delegated a judgment in this theme | every gate is the analyst's |
| `active` | The judgments of `gates` are delegated until `until` | answer a gate of `gates` yourself, as *Answering a delegated gate* says; every other gate is the analyst's |
| `stopped` | The analyst took the judgments back | every gate is the analyst's |
| `finished` | The scope reached its `until` | every gate is the analyst's; say so once |

`gates` is empty unless the `state` is `active`, so a gate is delegated exactly when
`gates` holds it. A position without a decision prints no `delegation`: nothing is
delegated there. For `finished`, say once, before the question of the first gate you stop at:

```
任せる判断は、「{until の言葉}」に着いたので終わりました。ここからの判断は、今までどおり聞きます。
```

The `state` stays `finished`: `tree_io end-delegation` writes nothing for a scope that
reached its `until`, so the record keeps that the scope ran out, and not that the analyst
took the judgments back.

Whenever you tell the plan of Step 1 and the `state` is `active`, name the delegated
judgments and their end in it, in the words of the tables.

### Answering a delegated gate

At a gate of `handover_check`, `endings`, `strength` or `next_question` that
`delegation.gates` holds, never ask the analyst at the delegated gate and never wait there:
answer it yourself, write the answer, and the walk goes on
([ADR-0085](../../../docs/adr/0085-the-agent-answers-the-gates-the-analyst-delegated.md) 4).
A design that a review held back before it was handed over is the exception: it waits for
the analyst (*The check before handing over*).
Read `delegation` of the `tree_io position` you read last before the gate; never take a
gate as delegated from anything else.

Every answer is written in two commands, in this order. Write the judgment and its reason
first, with `tree_io judge`; then pass the `id` it prints as `delegated` to the command of
the answer, which writes the mark on the record of the answer
([ADR-0086](../../../docs/adr/0086-delegation-and-reasons-are-kept-in-one-file-per-theme.md)).

- The reason has the parts of a decision analysis: `problem`, the judgment to make;
  `options`, two or more answers you compared; `deciding_criterion`, what decided it; and
  `cites`, the journal events it rests on. One judgment may hold several `targets` when one
  reason holds for each of them (a bundle): each record of the answer names the same `id`.
  Every number of the `problem`, the `options` and the `deciding_criterion` is checked as a
  number of an answer is: put in `cites` the event that records each number you write.
- Exit code 3: `violations` on stdout is not empty and nothing was written: a number of the
  reason is in no cited event. Follow the `fix` of each: cite the event that holds the
  number, or say the reason again the way the record writes it. Never drop a number or the
  `cites` to pass the check.
- Exit code 1: the gate is not delegated now (the scope ended, was taken back, or never
  held this gate), so read `tree_io position` again and ask the analyst at that gate as when
  nothing is delegated; for a `finished` scope, say first what *Reading what is delegated*
  says.
- When the command of the answer exits 1 (the scope ended after the judgment was written,
  or the judgment does not fit what it writes) or exits 3 (`violations`: the answer breaks
  the check), write nothing else for that gate and ask the analyst there, as for a refused
  judgment; the judgment stays in the record without a mark. A refusal this section names
  for one gate is the exception.

#### The delegated gates

| `gates` | The gate | What you answer |
|---|---|---|
| `handover_check` | **check before handing over** (Step 3H) | Which designs are handed over, answered after an agent that did not write them reviewed them; a design the review held back stays for the analyst (*The check before handing over*) |
| `scope_fix` | none of its own: it widens `handover_check` | Nothing by itself, and no judgment is written with the gate `scope_fix`. With it, the judgment of `handover_check` takes a design of `scope_changed` too (*The check before handing over*) |
| `endings` | **reflection** (Step 3), **endings** (Step 3H) | How each analysis of `ask_first` ends (*How an analysis ends*) |
| `strength` | the screen of the **theme reflection** (`/analysis-reflection` T3) | How far each sentence of the subject is said (*How far the answer to the subject is said*) |
| `next_question` | the decision of the **theme reflection** (`/analysis-reflection` T7) | Which node comes next, and why (*The next node*) |

#### The check before handing over

At **check before handing over** of Step 3H, with `handover_check` in `delegation.gates`,
have no design reviewed until `precheck_not_done` is empty: `tree_io judge` refuses a
design of `precheck_not_done`, one whose precheck is not done, so run its precheck first, as
item 3 of Step 3H says. Then ask the analyst nothing about the designs of `design_ids` that
`ask_analyst` of `tree_io handover` does not name: have them reviewed, and hand over the
ones the review did not hold back
([ADR-0088](../../../docs/adr/0088-the-check-before-handing-over-is-delegated-after-a-review.md)).

`ask_analyst` names each design the analyst is asked about even here, with `why`:
`left_for_analyst`, when a review held it back, and `scope_changed`, when its precheck fixed
its scope to fit the data. A design of `scope_changed` is named while `scope_fix` is not in
`delegation.gates`, whatever a review would find
([ADR-0095](../../../docs/adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md) 5).
Never work out yourself which designs these are: `tree_io judge` refuses a judgment that
names a design of `ask_analyst`. Ask the analyst about the designs of `ask_analyst` as item
4 below says, and have the other designs reviewed without waiting for the answer.

With `scope_fix` in `delegation.gates`, a design of `scope_changed` is not named: it is
reviewed and judged with the others (ADR-0095 6). `tree_io judge` keeps the values before
and after of its fixes in `scope_changes` of the judgment, read from the record of its
precheck: never write `scope_changes` yourself, in the judgment or in its reason.

1. Start one review agent for a `design_review`: a subagent that did not write the
   designs, never yourself and never an execution agent. Give it the brief of
   [delegated-review.md](../../analysis-review/references/delegated-review.md) with those
   designs and the theme, so that it reads the record of the precheck of each and the
   `scope_changed` of `tree_io handover` too. It reads them side by side, writes nothing and
   returns the points of each design.
2. Write the judgment with what the agent returned as its `checks`, one `design_review` for
   each design, unchanged: never add, drop or judge points yourself.

```bash
echo '{"gate": "handover_check", "targets": ["LIB-H01", "LIB-H02"], "reason": {"problem": "LIB-H01 と LIB-H02 を任せるか", "options": ["任せる", "任せずに残す"], "deciding_criterion": "書いていないエージェントのレビューが、分母・粒度・主指標に触れる点を挙げたか"}, "checks": [{"kind": "design_review", "target": "LIB-H01", "points": [{"text": "図の縦軸に単位が書かれていない", "touches": []}]}, {"kind": "design_review", "target": "LIB-H02", "points": [{"text": "粒度が予約と本で混ざっている", "touches": ["grain"]}]}]}' | tree_io judge --theme LIB
```

3. Its output names in `held_back` the designs whose review touched the denominator, the
   grain, the primary metric or the scope. Hand over every other design of the judgment: move it into
   the analysis as **premortem** of Step 3H says. Never hand over a design of `held_back`:
   it stays before its run, as it is.

```bash
design_io transition --id LIB-H01 --target analyzing
```

4. From then on `tree_io handover` names those designs in `left_for_analyst`, and so in
   `ask_analyst`, whatever is delegated. Every design of `ask_analyst` is the analyst's, those
   of `left_for_analyst` among them: ask the analyst the check before handing over for the
   designs of `ask_analyst` alone, as item 3 of Step 3H does
   when nothing is delegated. For a design of `left_for_analyst`, say the `text` of each
   point the review found, and never review it again on a delegated judgment:
   `tree_io judge` refuses it. Until the analyst answers, the designs handed over go on, and
   the round does not end: `tree_io position` shows no screen while a design of the round
   is before its run, so the walk never reaches the next round.

#### How an analysis ends

For each design of `ask_first`, run `/analysis-reflection {design_id}` through its Step 2.
Before you answer, have the result reviewed as a `result_review` by an agent that did not
write it: one review agent for each design, a subagent that is never yourself and never its
execution agent, with the brief of
[delegated-review.md](../../analysis-review/references/delegated-review.md). Start them in
the background, side by side, when the host lets you. Write the judgment before you choose
the ending, with what each agent returned as the `result_review` of its design in `checks`,
unchanged, and a reason that weighs the review: `held_back` of its output decides for each
design whether it is set aside. Never choose from the points yourself. Then answer its Step 3
yourself for each design `held_back` does not name, from the summary, the check of the
computation and the review. Its answer is one of three, and only these:

- End it on a conclusion: a verdict of a confirmation against the criterion written in its
  design, or 探索を終えた for an exploration. Write the conclusion with
  `design_io conclude-delegated`, then the terminal transition, one design after another.
  For a design that `held_back` does not name, write the points of its review in the
  conclusion as limits of how its result is read.
  `design_io conclude-delegated` refuses a design whose judgment holds no `result_review` of
  it, and one that `held_back` names
  ([ADR-0089](../../../docs/adr/0089-a-delegated-analysis-with-a-flagged-result-is-not-used-yet.md)).
  `design_io conclude-delegated` also refuses a design whose item `invariants` reads as a
  difference now, as the check reads it
  ([ADR-0103](../../../docs/adr/0103-a-delegated-conclusion-waits-for-numbers-that-held.md)).
  It refuses one of local sources whose latest run is not run again yet too, even when the
  `differences` of Step 2 hold no item `invariants`, as after a run again refused by a lock
  or one that ran nothing for `unreadable_verdict`
  ([ADR-0104](../../../docs/adr/0104-the-check-runs-a-notebook-of-local-sources-again-first.md)).
  Either refusal ends with the reason to set it aside with: write a new judgment and set the
  design aside with that reason, as it is.
- Compute it again, for a design whose check found a difference other than the item
  `invariants`, whose `has_base_run` of Step 2 is false, in a round of several nodes only:
  hand it over again as **endings** of Step 3H says. A compute again on a delegated
  judgment writes nothing in the journal: a `reflect` event is written only for a design the
  analyst answered, and the judgment keeps the reason, told by its mark alone (ADR-0086 7).
  How it then ends is a judgment of its own.
- Set it aside with `design_io not-used-yet`, with the reason, when its result cannot carry
  the answers yet. A design that `held_back` of the judgment names is always set aside with
  `design_io not-used-yet`, with the `text` of each of its points as the reason, after
  結果のレビューの指摘:. It is not used until the analyst returns, and the walk goes on.
  A design whose `differences` of Step 2 hold the item `invariants` (数の確かめ) is always set
  aside with `design_io not-used-yet` too, never concluded and never computed again on a delegated judgment, with the
  `line` of that item as the reason: never reword the `line`, and add nothing to it. Write
  the judgment with it as its deciding criterion. The execution agent already fixed what it
  may fix, a declaration that does not fit the data is fixed in the design, which is the
  analyst's (ADR-0064), and any other change of the notebook waits for the analyst's answer.
  Never run the notebook again on a delegated judgment: that run is the analyst's to ask
  for once back, whatever the `line` says. The one run of `design_io run-again`, the
  first step of the check of the computation, is not the run the analyst asks for: it is
  run before the check, and the `line` says what the record holds after it, a run again
  that was refused included.
  A design whose check found a difference other than the item `invariants` is set aside
  too when its `has_base_run` of Step 2 is true, and in a round of one node, where you never
  compute it again. With `has_base_run` true its latest run keeps a run before a fix as its
  base, so a new run would take the notebook back to that run, and the fix with it
  ([ADR-0103](../../../docs/adr/0103-a-delegated-conclusion-waits-for-numbers-that-held.md)); a
  round of one node has no execution agent to hand it to. Its reason is the `line` of each of
  its `differences`, one after another, as they are.
  When a design has both, a reason of its review (the points `held_back` names, or a review the
  analyst asked for that is not done) and a difference of the item `invariants`, write both in
  one reason: the reason of the review first, as this section says it, then the `line` of the
  item, as the check printed it. Never drop one for the other.

When `design_io conclude-delegated` refuses a design because a review of its result holds
it, the review the analyst asked for has not passed: write a new judgment and set the design
aside with `design_io not-used-yet`, saying that the review is not done.

Never derive a design and never look into an analysis further on a delegated judgment:
either adds a design no one checked. Where you would, set the analysis aside and say
why in the reason; the next node (`next_question`) is where the walk goes further.

```bash
echo '{"gate": "endings", "targets": ["LIB-H01"], "reason": {"problem": "LIB-H01 をどの結論で終えるか", "options": ["支持する", "判断を保留する"], "deciding_criterion": "分析設計の判定の基準を満たした", "cites": ["LIB-H01-E01"]}, "checks": [{"kind": "result_review", "target": "LIB-H01", "points": []}]}' | tree_io judge --theme LIB
echo '{"gate": "endings", "targets": ["LIB-H02"], "reason": {"problem": "LIB-H02 の結果を答えに使うか", "options": ["結論を書く", "まだ使わない"], "deciding_criterion": "結果のレビューが分母に触れる点を挙げた", "cites": ["LIB-H02-E01"]}, "checks": [{"kind": "result_review", "target": "LIB-H02", "points": [{"text": "分母に取消した予約が入っている", "touches": ["denominator"]}]}]}' | tree_io judge --theme LIB
echo '{"content": "期限切れの割合が下がったので、延長の試行を支持する", "resolves": [], "delegated": "LIB-J01"}' | design_io conclude-delegated --id LIB-H01
echo '{"content": "結果のレビューの指摘: 分母に取消した予約が入っている", "delegated": "LIB-J02"}' | design_io not-used-yet --id LIB-H02
```

```bash
design_io transition --id LIB-H01 --target supported
```

- `resolves` holds the `question` events the conclusion answers, as Step 4 of
  `/analysis-reflection` says for the analyst's conclusion.
- One judgment writes one ending on a design: to end a design that an earlier judgment
  set aside, or to compute it again, write a new judgment.
- An exploration that is not in `ask_first` ends at the theme reflection, as before.

#### How far the answer to the subject is said

At the screen of the theme reflection, write the proposal and rebuild the page as
`/analysis-reflection` T3 says. Before you reply, have the draft read for holes as a
`hole_hunt` by an agent that did not write it: one subagent, never yourself and never an
execution agent, with the brief of
[delegated-review.md](../../analysis-review/references/delegated-review.md) and the round of
the screen. The round of the screen is one more than `round` of the output of
`tree_io propose`, which names the round last written: pass that number to the agent, as
`round` of the reply and as the target of the judgment.
The agent writes nothing and returns the holes it found, or an empty list. Then reply to
the screen yourself, in place of the analyst, and send no question. The reply holds `round` and, for each sentence of the
screen, its `proposed_strength` in `choices`: the choice the cited results support, which
you wrote with the proposal. It never holds `set_aside`, `removed` or a view: setting an
analysis aside is a judgment of `endings`, taking a statement out is the analyst's, and a
view is the analyst's own words. It holds no next decision either: that is taken when the
answers are sent (*The next node*).

Run `tree_io chat --theme {theme_id} --with-reply` with the reply, then write the judgment,
with the round of the reply as its target and what the agent returned as the `hole_hunt` of
that round in `checks`, unchanged: never add, drop or judge points yourself.

```bash
echo '{"gate": "strength", "targets": ["2"], "reason": {"problem": "主題への答えの文を、どこまで言い切るか", "options": ["言える", "示唆まで", "まだ言えない"], "deciding_criterion": "引いた分析結果が支える強さを選ぶ", "cites": ["GYM-H01-E03"]}, "checks": [{"kind": "hole_hunt", "target": "2", "points": [{"text": "1文目の「入会から間もない月」は、引いた結果の期間より広い"}]}]}' | tree_io judge --theme GYM
```

- A hole changes neither the reply nor the draft, and the walk goes on. `tree_io judge`
  refuses a strength judgment without its `hole_hunt`, and the tree page lists a judgment
  whose hunt found a hole above the judgments whose checks passed, for the analyst to read
  first on return.

- Then send the answers as *Send the answers* of `/analysis-reflection` says, with
  `delegated` added to `confirm` of the output of `tree_io chat --with-reply`.
- Without `next_question` in `gates`, the decision is the analyst's: after the answers are
  sent, ask it at Step T7 with item 2 of its question, and wait.

#### The next node

When the answers are sent (item 4 of *Send the answers* of `/analysis-reflection`) and
`decision` of the output of `tree_io chat --with-reply` is null, choose the next decision
yourself: `deepen` or `return`, its node, and the reason. A reply of the analyst that
leaves the decision open leaves it to you as well: they delegated it. Write the judgment
with every node of the decision in `targets`, then the decision with `delegated`, as
*Answers written on a delegated judgment* of `/analysis-reflection` shows.
A decision that hands several nodes over names the other nodes in `with_node_ids`, and
each of them is in `targets` as well.

```bash
echo '{"gate": "next_question", "targets": ["GYM-Q02"], "reason": {"problem": "次にどの論点を調べるか", "options": ["GYM-Q02 を深める", "GYM-Q03 に移る"], "deciding_criterion": "入会から間もない会員の退会を、まだ分けて数えていない", "cites": ["GYM-H01-E03"]}}' | tree_io judge --theme GYM
```

- Read nothing back and wait for nothing: the reason was checked by `tree_io judge`, and
  the `cites` of the decision are checked again when it is written (exit code 3, as Step T7
  says).
- When the walk would close or the subject would be reviewed, never decide it: `close`
  and 主題そのものを見直す are never delegated, so ask the analyst at Step T7, as when
  nothing is delegated.
- After the decision the walk goes on at the next round, as **next round** of Step 3 says.

### Judgments never delegated

Some judgments are the analyst's whatever was delegated, and each stops the walk as its
row of the gate policy says
([ADR-0085](../../../docs/adr/0085-the-agent-answers-the-gates-the-analyst-delegated.md) 5).
Ask them whatever `delegation.gates` holds, and never write `tree_io judge` for them.

| Gate policy row | The judgment |
|---|---|
| `premortem` | a result of `HARD_BLOCK` or `HIGH` |
| `notebook` | a package outside the allowlist, a call beyond the declared source, or another side effect |
| `catalog-register` | registering a data source |
| `tree-upload` | sending anything outside this machine ([ADR-0016](../../../docs/adr/0016-approval-before-external-send.md)) |
| `confirmation after handing over` | what a handed-over analysis cannot go on without changing ([ADR-0064](../../../docs/adr/0064-a-handed-over-analysis-asks-before-changing-what-was-read-and-can-be-stopped.md)) |
| `theme reflection` | `close` (区切る), and 主題そのものを見直す |

While one of them waits, only the analysis it concerns waits: the others go on, with their
execution agents, their checks and their delegated gates, as a confirmation after handing
over lets them (ADR-0064). When nothing else is left to run, the walk waits for the analyst.

### Taking the judgments back

The analyst may take the judgments back at any point of the walk, in any words (「任せるのを
やめる」, 「ここからは自分で決める」). Do not ask why.

```bash
tree_io end-delegation --theme LIB
```

- After it the `state` is `stopped`: ask every gate as before, from the next gate on. What
  was written while the judgments were delegated stays as it is.
- Tell the analyst:

  ```
  任せるのをやめました。ここからの判断は、今までどおり聞きます。
  ```

- To change the judgments or the end, ask the question of *Asking what is delegated* again
  and run `tree_io delegate`: it ends the scope in force and writes the new one. Never
  widen a scope yourself.
- Ending a scope that was taken back or that reached its `until` writes nothing and exits 0.
