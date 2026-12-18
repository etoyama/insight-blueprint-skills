# /analysis-auto — Hand several nodes over together

Step 3H of [the /analysis-auto SKILL.md](../SKILL.md), kept here because only a round of
several nodes needs all of it. A round of one node reads only *Stopping an analysis*.

### Step 3H: Hand several nodes over together

A round of several nodes runs this step in place of **framing brief** to **reflection** of
Step 3. Each design then runs in an execution agent of its own: a subagent you start in this
conversation and hand one design.

You are the dialogue agent. The dialogue agent alone writes the question tree, the designs
and the tree's HTML, one write after another. An execution agent writes only the notebook,
the verdict and the journal of its own design
([ADR-0062](../../../docs/adr/0062-only-the-dialogue-agent-writes-shared-records-and-read-to-write-is-locked.md)).

Which judgments the analyst delegated is read from `delegation` of `tree_io position`, as
[delegation.md](delegation.md) says, and from nothing the chat holds. When the analyst
says here that they leave judgments to you, ask what is delegated as that file says before
the round goes on. At a gate of `handover_check`, `endings`, `strength` or `next_question`
they delegated, never ask: answer it as its *Answering a delegated gate* says.

Go through the items in order, on a first run and on a resumed one. Each names the designs
it acts on by their `stage` in `tree_io position`, and is skipped when there are none.

1. **briefs** (nodes of `undesigned_node_ids`): every node without a design needs one. Run
   `/analysis-framing {theme_id}` and hand it the output of `tree_io position`: its 4d takes
   those nodes as the answer and outputs a Framing Brief for each.
2. **designs** (the same nodes): for each Brief, in the order of `node_ids`, run
   `/analysis-design` through its Step 3: create the design, link it to its node, copy what
   the analyst heard. Draft every field from the Brief. The four beats are not asked: the
   analyst reads what they confirm at **check before handing over**
   ([ADR-0063](../../../docs/adr/0063-designs-to-hand-over-are-saved-then-read-side-by-side-on-the-page.md)).
   Each design states its `data_scope` (population, grain, denominator). The design
   is saved `in_review`. No premortem before the check, and no data but what
   *The precheck of a design* below reads: run no query of your own, read no file of a source,
   profile nothing yourself. Write the designs one after another, never in parallel.
3. **check before handing over** (`before_run`): a KEEP gate, asked once for all the designs.

```bash
tree_io render --theme LIB
tree_io handover --theme LIB
```

   - `handover` lists in `design_ids` the designs the analyst reads, and in `no_data_scope`
     those that state no `data_scope`. When `no_data_scope` is not empty, do not ask for
     the check yet: write the `data_scope` of each with `design_io update`, then run both
     commands again.
   - `handover` lists in `precheck_not_done` the designs whose precheck is not done, each
     with its `state` (`no_record`, `no_self_check` or `stale`) and `needs_probe`. When
     `precheck_not_done` is not empty, do not ask for the check yet and have no design
     reviewed: run *The precheck of a design* for each of them, from `design_io probe` when
     its `needs_probe` is true and from `design_io self-check` when it is false, then run
     both commands again. When `needs_probe` is false but the output of `design_io probe` for
     that design is not in this conversation, as on a resumed run, start from
     `design_io probe` as well: the self-check reads what it printed, and a new probe keeps
     the self-check and its fixes. This holds after a comment as well: a comment that changed
     the sources, the `data_scope`, the metrics or the method of a design names it in
     `precheck_not_done` again.
   - When `handover_check` is in `delegation.gates`, ask nothing about the designs that
     `ask_analyst` does not name: have them reviewed and hand them over as *The check before
     handing over* of [delegation.md](delegation.md) says. `ask_analyst` names, each with
     its `why`, the designs of `left_for_analyst`, which a review held back, and the
     designs of `scope_changed` while `scope_fix` is not in `delegation.gates`, which were
     narrowed to the data. Ask the analyst about the designs of `ask_analyst` alone, with the
     question below. With none, ask nothing here.
   - Show the `path` that `render` printed on a line of its own, right before the question,
     in a form the host opens: a code block `open {path}`, with the full path. A path inside
     a sentence is missed.
   - Ask one question and wait: hand the designs over as they are, comment on a design, or
     leave a design out. Write the summary of `differing` in the question itself, not only
     in the lines before it: for each row its `label`, and the `values` of each design (say
     `not_written` as the page does, 書かれていない). Never compare the values yourself: the
     page marks the same rows as 分析間の違い. When `differing` is empty, say that the page
     marks no difference. Write as well each design of `scope_changed` with each of its
     `changes` as `{label}: {before} → {after}`, and each entry of `not_probed` with its
     design and its `why`, all as `handover` gives them: never word them again yourself.
     Leave out the line of a list that is empty. For comments, the
     analyst writes them on the page, presses コメントをまとめる and pastes the text it makes:

     ```
     今回任せる分析設計を、このまま任せるかを決めます。
     ページの「分析を任せる前の確認」に、任せる分析設計を横に並べました。分析間の違い: {label}（{design_id}: {value}、…）| ページは分析間の違いに印を付けていません。
     データに合わせて範囲を直した分析設計: {design_id}（{label}: {before} → {after}、…）
     データを読み取れなかったデータソース: {source_id}（{design_id}。{why}）
     任せると答えると、分析設計ごとに分析を始めます。コメントした分析設計は直してからもう一度確かめてもらい、外した分析設計は止めます。
     先にページの「分析を任せる前の確認」を開いて読んでから答えてください。このまま任せますか。コメントは、ページで書いて「コメントをまとめる」を押し、できた文をこのチャットに貼ってください。外す分析設計があれば、その id と理由を書いてください。
     ```

   - The pasted text has, under 分析を任せる前の確認へのコメント, one line `{design_id}: {comment}`
     for each design; a line without an id goes on with the comment above it. Record each
     comment on its design, in the analyst's words, change the design as the comment asks,
     and take it back to `in_review`:

```bash
echo '{"comments": [{"comment": "粒度を本1冊にそろえてほしい"}], "reviewer": "analyst"}' | design_io review-batch --id LIB-H03 --status revision_requested
echo '{"data_scope": {"population": "2025年度に取り置いた本", "grain": "本1冊", "denominator": "取り置いた本の全件"}}' | design_io update --id LIB-H03
design_io transition --id LIB-H03 --target in_review
```

`design_io update` keeps each declared key of `data_scope` that the change does not pass, at its
value on file. To remove a declared key, pass it as `null`: `null` removes it from the design.

     `/analysis-design` Step 3b says how a field is changed: a change a comment asks for is
     written with `design_io update`. When a comment does not say what
     to change, ask the analyst before you change anything. A mismatch with the data you find
     after that goes into the self-check of *The precheck of a design*, never into this
     `update`. After the comments are recorded,
     run both commands of this item again and ask the check again, saying what changed. This
     repeats until the analyst hands the designs over.
   - A design the analyst leaves out is stopped, with the reason in the analyst's words, as
     *Stopping an analysis* below says.
   - When every design of the round is stopped, nothing is handed over: go to
     **theme reflection** of Step 3.
4. **premortem** (`before_run` after the check, and `running`): run `/premortem` for each of
   these designs, in the order of `design_ids`. On `HARD_BLOCK`/`HIGH`, surface the risk as
   **premortem** of Step 3 says, whatever was delegated: only that design waits for the
   analyst, and the others go on to **hand over**. Once the analyst has decided, it goes on
   from here, or is stopped (*Stopping an analysis*).
   A design `in_review` or `revision_requested` whose result is on record is
   `awaiting_reflection`, held by a review of its result: it is never moved into the analysis
   here, and it ends as every analysis whose result is on record does (**endings** or the
   theme reflection).
   Then move each `before_run` design into the analysis, all but one whose premortem waits
   for the analyst, one after another, and rebuild the page so that it shows them as 進行中:

```bash
design_io transition --id LIB-H04 --target analyzing
```

   If the transition exits non-zero, show stderr, leave that design where it is and take it
   back to **check before handing over** with what it lacks (a confirmation without the
   criterion of its verdict is refused); the others go on.
   A `running` design whose execution agent you did not start in this conversation has
   none: run its premortem here and hand it over again, and tell the analyst in the plan
   of Step 1 which analyses are handed over again, since the earlier run left no result on
   record. A design whose confirmation the analyst has just answered is `running` with no
   agent at work as well: its premortem runs here again, since the answer may have changed
   its extraction, and it is handed over again.
5. **hand over** (`running`): start one execution agent for each design, all of them in the
   same message so that they run side by side. A design whose premortem waited for the
   analyst is handed over on its own once they have decided, never with a design whose
   agent is at work. Give each the brief of
   [execution-brief.md](execution-brief.md). Start them in the
   background when the host lets you, so that each return reaches you on its own.
6. **return** (a design whose execution agent came back): each time one or more agents
   have returned, without waiting for the others, rebuild the page and read where the round
   stands:

```bash
tree_io render --theme LIB
tree_io position --theme LIB
```

   The dialogue agent alone rebuilds the page; an execution agent never does
   ([ADR-0062](../../../docs/adr/0062-only-the-dialogue-agent-writes-shared-records-and-read-to-write-is-locked.md)).
   Then go by the `stage` of each design that came back:
   - `awaiting_confirmation` → **confirmation**, right away.
   - `awaiting_reflection` → start its check right away, and the design then waits for
     **endings** or for the theme reflection. Ask nothing about it yet: the check asks the
     analyst nothing, and a difference it found is shown at **endings**. Run the check as
     [Run the check of the computation](../../analysis-reflection/references/computation-check.md)
     says, with one check agent for each design, started in the background when the host
     lets you, and never hold back an execution agent, a confirmation or another check for
     a check, except while `design_io run-again`, the first step of the check, runs here:
     everything else waits for it, once for each design that comes back
     ([ADR-0104](../../../docs/adr/0104-the-check-runs-a-notebook-of-local-sources-again-first.md)).
     When its reply arrives, record it. You alone record it with
     `design_io check`: neither a check agent nor an execution agent does.
   - A design handed over again at **endings** stays `awaiting_reflection` whatever its
     agent did, so go by what the agent returned. When it computed again, start its check as
     for any result that came back. When it
     returned without computing again, start no check, tell the analyst what its agent
     reported, and ask at **endings** how that analysis ends, with its differences as
     they were.
   - `running` → it came back without a result. Tell the analyst what its agent reported,
     and hand it over again only if they ask. Say as well that the round stays open until
     this analysis is handed over again or stopped (*Stopping an analysis*).

   This item and **confirmation** repeat until no execution agent is at work and no check
   is at work.
7. **confirmation** (`awaiting_confirmation`): a KEEP gate, asked as soon as an analysis
   waits, for one analysis at a time. Only that analysis waits: never stop or hold back
   another execution agent for it.

```bash
design_io stage --id LIB-H04
```

   - `asks` holds what the analysis asks, each with the `id` an answer names. Never read
     the confirmation out of the journal yourself. Show the analyst the design it belongs
     to and each `content` as written, in one question, and wait: answer it, or stop
     this analysis. Never answer for them, whatever was delegated (ADR-0085 5):

     ```
     分析 {design_id} が聞いていることに答えるか、この分析を止めるかを決めます。
     分析が、続けるために聞いていることを並べます。
     答えると、その答えを記録し、要るときは分析設計を直して、この分析をもう一度任せます。止めると、この分析だけを止め、ほかの分析は続きます。

     {id}: {content}

     どう答えますか。止めるときは、そう書いてください。
     ```

   - The analyst answers → record the answer in the analyst's words:

```bash
echo '{"answers": "LIB-H04-E01", "content": "2025年10月以降の予約に絞ってよい"}' | design_io answer-analyst --id LIB-H04
```

   - When the answer changes the design, write the change with `design_io update` before
     anything runs, and tell the analyst each field you changed, with its value before and
     after. List every field the answer touches and change each of them: not only the
     extraction in `methodology.steps`, but every field that writes the same definition,
     such as the `description` of an `explanatory` variable, `data_scope` and `metrics`.
     Check that every field is changed before you take the analysis back to
     **premortem**. A design that began its analysis keeps its hypothesis and the criterion of its
     verdict: when `update` refuses the change, show stderr and offer to stop this analysis
     and derive a design from it (*Stopping an analysis*).
   - The answered analysis is `running` again, with no agent at work. Take it back to
     **premortem**, which runs again before the analysis reads the data again, and then to
     **hand over**:
     add what it asked and the analyst's answer to the brief of its new agent.
   - The analyst stops it → *Stopping an analysis*.
8. **endings** (`awaiting_reflection`, the designs of `ask_first`): a KEEP gate, asked
   once for all of these designs, when no execution agent is at work, no check is at work and no analysis waits
   for a confirmation. Read `tree_io position` then: `ask_first` holds the confirmations
   whose result is on record and the analyses whose check found a difference.
   Ask nothing about a design that is not in `ask_first`: an exploration whose check found
   no difference is not asked how it ends, and ends after the analyst has confirmed the
   answers of the theme reflection (ADR-0078 9). When `ask_first` is empty and `screen` is
   true, skip this item: run `tree_io render --theme {theme_id}` and go on to
   **theme reflection** of Step 3.
   When `endings` is in `delegation.gates`, ask nothing at this item: answer each design
   as *How an analysis ends* of [delegation.md](delegation.md) says. A design it ended
   through `design_io conclude-delegated` goes through no Step 4: its conclusion and its
   transition are written. A design it computes again goes as the bullet on
   「分析設計どおりに計算し直させる」 below says.
   - For each design, in the order of `design_ids`, run `/analysis-reflection {design_id}`
     through its Step 2: the summary, the 点検 line and 読むもの. Ask nothing yet. That
     Step 2 runs a check only for a design whose check is not done, so a design checked at
     **return** is not checked twice.
   - Show the path of the page on a line of its own, as **check before handing over** does,
     and say which analysis notes to read there: those the page marks
     「計算が終わり、振り返りを待っている」. The page lists finished designs with them.
   - Then ask one question for all of them and wait, in this frame:

     ```
     今回戻った分析のうち、{n} つの終え方を決めます。
     分析設計ごとに見出しを立て、聞くことを並べます。
     答えると、分析設計ごとに、終えるなら結論を記録し、計算し直させるなら計算し直し、調べ足すなら巡回を続けます。

     {a heading for each design, and under it what this item says}

     分析設計ごとに、全部の問いに答えてください。
     ```

     Under a heading for each design, with its id and title, put the three questions of `/analysis-reflection` Step 3 as that step
     words them for the form of the design; the third is この分析設計をどう終えるか, with
     its choices. Add no question of your own, and leave none out. For a design whose
     check found differences, put the differences and their choice above the three
     questions, under the heading of that design, as `/analysis-reflection` Step 3 puts
     them before its questions: never write its words here. Say in the same question
     what Step 4 would ask of a design that ends (a review of its result first, the
     tentative answer of an exploration, the change of its status), so that Step 4 asks
     nothing again. For the review, say what it does and give the suggestion for each
     design, as the guide to a review of the result in `/analysis-reflection` Step 4 says;
     never write the guide here. The analyst answers for all the designs in one reply.
   - Never end a design on an answer the analyst did not give: ask again about each design
     the reply does not cover. A delegated judgment written with `tree_io judge` is the one
     answer they did not give that ends a design.
   - A design the analyst answers 「分析設計どおりに計算し直させる」 for goes to a new execution
     agent, with the differences in its brief, each as written
     ([execution-brief.md](execution-brief.md)), and is not ended on this reply, whatever
     else the reply says of it. No premortem runs again: the extraction does not change. A
     design that a review of its result holds cannot be computed again: say so, and write
     nothing for it. Before you hand any other over, write the answer as a `reflect` event
     with `design_io journal-append`: the next run reads it, and does not take over the run
     before a fix, so the same difference is not asked again (ADR-0102 7). Write the
     `reflect` only for a design the analyst answered in this reply.

     ```bash
     echo '{"events": [{"type": "reflect", "content": "点検で見つかった所を、分析設計どおりに計算し直させる"}]}' | design_io journal-append --id LIB-H01
     ```

     When it returns, go through **return**, which starts its check again when the
     agent computed again, and come back to this item to ask how that analysis ends. The other designs go on with their
     answers meanwhile.
   - Then do what each answer chose, as `/analysis-reflection` says. A design that ends goes
     through its Step 4, one design after another, never in parallel: the `conclude` event,
     then the terminal transition. A design the analyst wants to look into further, or to
     derive from, keeps the round open: carry on with it as its answer says and come back
     to this item. A derived design is a new design on its node, and goes through
     **check before handing over**.
   - When `ask_first` is empty again and `screen` is true, run
     `tree_io render --theme {theme_id}` once more and go on to **theme reflection** of
     Step 3.

#### The precheck of a design

Before **check before handing over**, see what each design reads and look for what does not
fit, one design after another
([ADR-0093](../../../docs/adr/0093-the-dialogue-agent-may-see-the-data-before-the-check-but-not-the-answer.md),
[ADR-0094](../../../docs/adr/0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md),
[ADR-0095](../../../docs/adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md)).
Only a round of several nodes runs it.

```bash
design_io probe --id LIB-H04
echo '{"items": [{"lens": "denominator", "result": "agrees"}, {"lens": "grain", "result": "agrees"}, {"lens": "primary_metric", "result": "agrees"}, {"lens": "data_fit", "result": "fixed", "note": "lib_holds の ready_on は 2025-10-01 から 2026-03-31 までしか無いので、対象をその期間に直した", "changes": {"data_scope": {"population": "2025年10月から2026年3月までに取り置いた予約", "grain": "本1冊", "denominator": "予約が2件以上ついた本"}}}, {"lens": "census_inference", "result": "agrees"}]}' | design_io self-check --id LIB-H04
```

The example passes the three sentences only: a declared key the design holds stays as it is.

- Run `design_io probe --id {design_id}`. It reads every source of the design in its own
  process and returns, for each, the row count and, column by column, the range of its
  values; it never prints `connection`. Never read a source another way: run no query of
  your own, read no file of a source or of the catalog, and never ask for `connection`.
- Never compute what the design answers: for a confirmation, the primary metric compared as
  its `comparison` says, by group or in any other cut; for an exploration, the answer to the
  question it explores. The probe returns no such value. Whatever the table, write no
  minimum, maximum or quartiles of a column in a `note` or in the question: where a table
  holds one row per group, they are the values of groups.
- When `design_io probe` refuses a design, show stderr. For a source the catalog lacks, ask
  the analyst whether to register it with `/catalog-register` or to leave the design out:
  registering reads the head of the file, so it waits for the analyst. A design without
  `source_ids` takes them from its Brief with `design_io update` before it is ever probed;
  when the Brief is not in the conversation, ask the analyst.
- A source the probe names in `not_probed` was not read: go on without it. The design may
  still be handed over, and the check names that source. Never change
  `.insight/config.yaml`, the catalog or the design's `source_ids` to have it read: that is
  the analyst's. When the analyst asks how to have it read, tell them what this table says
  for the `reason` the probe printed:

  | `reason` | What the analyst can do |
  |---|---|
  | `project_not_listed` | Add the project to `probe.bigquery_projects` in `.insight/config.yaml` |
  | `over_limit`, `limit` 0 | Write `probe.max_bytes_processed` in `.insight/config.yaml`: the source needs `estimate` bytes |
  | `over_limit`, `limit` 1 or more | Raise `probe.max_bytes_processed` above `estimate`, or register a narrower source |
  | `no_estimate` | Check that `bq` runs and is signed in on this machine, and that the table is there and readable to them |
  | `outside_project` | Move the file into the repository; a DuckDB file may instead be named by `database_path_env` |
  | `unreadable` | Check that the file, or the environment variable the source names, is there; for BigQuery, that the query can run |
  | `hidden_file`, `not_a_data_file` | Move the file out of the hidden folder, or name a CSV `.csv`, `.tsv` or `.txt` |
  | `timed_out` | Register a narrower source: the probe stops reading a local source after 5 minutes and stops waiting for a query of BigQuery after 15, and neither can be raised |
  | `unsupported` | Nothing to set: the probe does not read this kind of source |

- Then read the design against what came back and against itself, lens by lens:
  `denominator`, `grain`, `primary_metric`, `data_fit` (whether the period, the population
  and the columns the design reads are in the data, and whether the column of a denominator
  stays above zero) and `census_inference` (whether the design applies a test or an interval
  to every row of its population). Record every lens with
  `design_io self-check --id {design_id}`: `agrees`; `fixed`, with a `note` that says what did
  not fit and the `changes`; or `not_checkable`. Only `data_fit` and `census_inference` take
  `not_checkable`, and both take it when no source of the design was probed.
- A fix of a mismatch the precheck found goes into the `changes` of `design_io self-check`,
  as each field and its new value: the command changes the design and keeps the value before
  and after. Never write such a fix with `design_io update`: the record would keep nothing of it,
  and no mark would show that the scope changed. Never write a value before or after, or a
  mark, yourself.
- A fix of `data_scope` passes the three sentences and the keys it changes: the command keeps each
  declared key (`grain_keys`, `period_column`, `ranges` and the others) it does not pass. To remove
  a declared key, pass it as `null`: `null` removes it from the design, recorded as a fix.
- A period, a population or a column the data does not hold is fixed under `data_fit`:
  narrow the design to what the data holds. The command marks such a design, and a design
  whose sources or `data_scope` a fix changed (any key but the four that say how a row is
  counted: `grain`, `denominator`, `grain_keys` and `denominator_count`; a period too), as
  `scope_changed`, and the mark stays when the self-check runs again. The analyst reads a design of `scope_changed` before it runs,
  unless `scope_fix` is in `delegation.gates`: then a delegated check has it reviewed and
  judges it with the others, as [delegation.md](delegation.md) says. Which designs wait is
  read from `ask_analyst` of `tree_io handover`, never worked out from the two.
- A design that applies a test or an interval to every row of its population keeps its
  method under `census_inference`: write in `methodology` what the rows are taken as a sample
  of, and leave `data_scope` as it is.
- When the output of `design_io self-check` says `needs_probe` (a fix changed `source_ids`),
  run `design_io probe` and the self-check again. When it refuses, show stderr, put the
  input right and run it again.
- This self-check never stands in for the review of an agent that did not write the
  designs: a delegated check has every design of its judgment reviewed as
  [delegation.md](delegation.md) says, whatever the self-check found. That review reads
  the record this precheck wrote, the values before and after of its fixes among them.

#### Stopping an analysis

The analyst may stop one analysis at any point: at the check before handing over, while it
runs, or while it waits for their answer. Stop only the one they name: the others go on.

```bash
echo '{"content": "先に予約の数え方を確かめたいので、今回は任せない"}' | design_io stop --id LIB-H05
```

- The reason is in the analyst's words. Ask for it when they gave none.
- When its execution agent is still at work, stop that agent as well if the host lets you.
  The stop holds either way: `design_io journal-append` refuses a stopped analysis, so its
  agent records nothing more and returns.
- `stop` refuses an analysis whose result is on record (`awaiting_reflection`): say so, and
  that it ends at **endings** or with the theme reflection.
- Never delete the design or unlink it from its node, and never move it: the page shows it
  as 止めた, with the reason, and `design_io transition` refuses a stopped design.
- A stopped analysis is not resumed. To try again, derive a design from it with
  `/analysis-design` (`parent_id`): a new design on the same node, which goes through
  **check before handing over** before it runs.
- Rebuild the page after a stop (`tree_io render --theme {theme_id}`).
