# /analysis-reflection — Design Reflection

The reflection on one analysis design, from Step 0 of
[the /analysis-reflection SKILL.md](../SKILL.md).

## Design Reflection

### Step 1: Load Design + Journal

1. `design_io get --id {design_id}` — load design (JSON)
2. Read `.insight/designs/{design_id}_journal.yaml` using Read tool — load journal
3. Read whether the analysis left a result. Never work it out from the status and the
   journal yourself:

```bash
design_io stage --id {design_id}
```

   - `stage` is `stopped`: the analysis was stopped, so there is no result to reflect on.
     Say so, and suggest deriving a new design with /analysis-design (`parent_id`) → exit
   - `stage` is `awaiting_confirmation`: the analysis waits for the analyst's answer to what
     `asks` holds. Say so → exit
   - `result_on_record` is false: the journal is missing, or holds only what was written
     before the analysis ran (the answer `/analysis-design` copied in as a `hearing`, say):
     "ジャーナルがない。まず /analysis-journal {id} で推論過程を記録してから振り返ろう" → exit

Called on its own, this reflection asks how the design ends, whatever its form: an
analysis whose result is not used yet may be ended here as well. Inside the walk of
`/analysis-auto` it runs only for a design of `ask_first` in `tree_io position`: an
exploration that is not there is not asked here, and ends after the theme reflection
(ADR-0078 9).

### Step 2: Present Analysis Summary

Show structured overview:

```
── Reflection: {design_id} ──
Title: {title}
Question: {exploration_question}       (an exploration)
Hypothesis: {hypothesis_statement}     (a confirmation or a legacy exploration)
Intent: {analysis_intent}
Status: {status}

── Journal Overview ──
Total events: {count}
Phase: {inferred_phase}  (see /analysis-journal Phase Inference rules)
Timeline: {first_event.created_at} → {last_event.created_at}

── Evidence ──
Supporting: {count} items
  - {content} ({created_at})
Contradicting: {count} items
  - {content} ({created_at})
Without a direction: {count} items
  - {content} ({created_at})

── Decisions Made ──
  - {method} ({package}) — {reason}

── Open Questions ──
  - {question_content} ({event_id})

── Branches ──
  - {child_design_id}: {child_title} ({child_status})

── 点検 ──
{check_line}

── 読むもの ──
開くファイル: {path}
分析ノート: {path}#{anchor}
論点: {node_ids}
気づいたことはこのチャットで返せば、journal に残す。
```

Open Questions lists the questions that are open as /analysis-journal defines it (Open
Questions): a confirmation the analyst already answered is not one of them.

An exploration's evidence carries no `direction` (ADR-0050): show it all under
`Without a direction` and leave out the other two lines. A legacy exploration may hold both:
evidence recorded before Epic 32 has a direction, and evidence from a notebook run since has
none. Show each group that is not empty.

To find branches, list designs and filter by parent_id:
```
designs = json(`design_io list`)
children = [d for d in designs if d["parent_id"] == design_id]
```

#### Before 読むもの: the check of the computation

The check of the computation tells whether the notebook computed what the design says
([ADR-0070](../../../docs/adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)).
It is done before the analyst reads, on every way into this step: called on its own, or
from the endings of `/analysis-auto`. It asks the analyst nothing. Before the render of
読むもの, read whether it is done:

```bash
design_io checked --id {design_id}
```

- A design that has ended is not checked: do not run the check for it.
- `checked` is true: the check is done for the verdict and the design as they are now, so
  never run it again.
- `has_verdict` is true and `checked` is false: run the check now, before the block. Read
  [computation-check.md](computation-check.md) when this happens, and
  follow it: it says who reads, what the brief of a check agent holds and how the check is
  recorded. Then go on with what `design_io check` printed.
- `has_verdict` is false: no notebook left a verdict, so there is no computation to check.
  Leave the 点検 block out.
- If the check cannot be recorded, show the stderr and write 「点検できなかった」 with the
  reason as the 点検 line. Step 3 still goes on.

So the render comes after the check, and the design note shows the same result.

Fill `{check_line}` of the 点検 block from that JSON: show its `line` as it is, the line the
design note shows in its status. When `line` is null, leave the 点検 block out: the JSON
decides whether there is a line, as it does for the design note (ADR-0072). When `differences` is not empty, add 「下の問いの前に並べる」
after it: the differences themselves are shown in Step 3, and not here. Never show the
names of the JSON.

Once in a conversation, before the first 点検 line, say what the check is and what it does
not tell, in these words:
「分析設計どおりに計算したかの点検は、分析設計に書いたことと、分析コードがしている計算が同じかを、エージェントが読み比べることである。
この点検は、分析設計そのものが妥当か、結果の解釈が妥当かは確かめていない。数が正しいかは、データから数え直しては確かめていない。見ているのは、実行のたびに行数のつながり・キーの重複・分母の件数などをコードが確かめた結果（数の確かめ）だけである。」

#### 読むもの

The 読むもの block tells the analyst where to read the evidence before Step 3 asks for a
conclusion: the design note, which holds the method, the metrics, the results, the
figures, the code and the progress of the analysis (ADR-0036).

- Right before you show the block, run `tree_io render --design {design_id}`, whether or
  not the theme has a question tree. It rewrites the page that holds the design note and
  prints JSON: `path` always, and `anchor` and `node_ids` when the note is in the tree page.
- Fill the block from that JSON. `論点:` lists the `node_ids` in their order.
- When `anchor` is not there, the file is the note itself (the theme has no tree). When
  `node_ids` is empty, no question links the design. In either case show only the
  `分析ノート:` line, and leave out `#{anchor}` when there is no `anchor`.
- If the render exits non-zero, show its stderr, say that the design note could not be
  rebuilt, and show no path: the page may be out of date. Step 3 still goes on.
- Do not list the figures, the verdict, the notebook or the metrics in the chat; the
  design note holds them. Do not copy the values of the verdict either, and embed no
  figure in the chat.
- Build the rest of Step 2 from the design, the journal and the verdict, and never read
  the design note: it is made from them for the analyst.
- A reply to Step 3 is recorded as `reflect` and `conclude` events (Steps 3 and 4). Any
  other remark the analyst sends goes in as an event of the types `/analysis-journal`
  records. Add no new type of event.

### Step 3: Guided Reflection (3 Questions)

Read [design-ask.md](design-ask.md) when you reach this step, and follow its Step 3 there.

When `/analysis-auto` runs this with `endings` in `delegation.gates`, an agent that did not
write the result reviews it right after Step 2, as a `result_review`, and Steps 3 and 4 ask
nothing: the driver answers them after that review and writes the conclusion with its mark,
as *How an analysis ends* of [delegation.md](../../analysis-auto/references/delegation.md) says, and
Step 4 then records no `conclude` of its own.

### Step 4: Record Conclusion

When the analyst ends the design:

1. Ask whether to have the result reviewed first. A review of the result with /analysis-review
   is optional, and the analyst decides whether to ask for one. It comes before the conclusion
   is recorded: it moves the design back to `in_review`, and approving it returns the design to
   `analyzing`. Once the design has ended it can no longer be reviewed.
   Ask it in these words, with one line of suggestion for this design by the guide
   below in place of `{suggestion}`:
   ```
   結論を記録する前に、結果のレビューを受けるかを決めます。
   結果のレビューでは、Claude が分析結果を批評し、コメントを残す。見るのは、分析設計と、判定と合わない値、図、guardrail の指標、結果の解釈（ほかの説明がつかないか、どこまで言えるか）。分析設計どおりに計算したかは、レビューでなく点検が見る。
   受けると、結論の記録はレビューの後になります。受けないと、この場で結論を記録し、以後はレビューできません。
   {suggestion}
   レビューを受けますか。
   ```
   **The guide to a review of the result.** Suggest taking the review on either of these two
   grounds, and on no other:

   - the design ends on a verdict (a confirmation, or a legacy exploration);
   - the only check of the numbers adds up figures within the data, against no total from
     outside it.

   For an exploration without the second ground, say it usually does not need one. A
   difference the check of the computation found is not a ground: the analyst answered it
   in Step 3, and a review does not read the computation against the design (ADR-0071 7).
   The analyst decides: the line is a suggestion, and either answer goes on.

   - The analyst takes the review → record no `conclude` yet, and send them to
     `/analysis-review {design_id}`. After the review, `/analysis-reflection {design_id}` comes
     back to this step and records one `conclude` for the design. Do not ask about a review
     again then.
   - The analyst declines → go on.

2. Record `conclude` event in journal:
   ```yaml
   - id: "{design_id}-E{nn}"
     type: conclude
     content: "{user's conclusion statement}"
     metadata:
       resolves: ["{question_event_ids that are now resolved}"]
     created_at: "{now}"
   ```

3. Suggest the status transition (via design_io transition). Without a review the design ends
   right after its analysis, as each form below shows (validated by VALID_TRANSITIONS).
   Ask it last (an exploration after its tentative answer), with the verdict or 探索を終えた:
   ```
   この分析設計を終えて、ステータスを「{status}」に変えるかを決めます。
   変えると答えると、この分析設計は終わります。以後、結果は変えられません。
   {判定が出ました | 探索を終えます}。ステータスを変更しますか。
   ```

   - **Confirmation** (and a legacy exploration) — ask the question above.
     - supported: `design_io transition --id {design_id} --target supported`
     - rejected: `design_io transition --id {design_id} --target rejected`
     - inconclusive: `design_io transition --id {design_id} --target inconclusive`
     - Without a review it closes straight from its analysis (`analyzing → supported`).
     - A design whose analysis never started (still `in_review` or `revision_requested`, no
       `analysis_started_at`) and that has no criterion (no `primary` metric, or an empty
       `comparison`) is refused `supported` and `rejected`
       ([ADR-0053](../../../docs/adr/0053-a-started-confirmation-keeps-its-hypothesis-criterion-and-intent.md)).
       Check for this before recording `conclude` in item 2. The refusal names
       `/analysis-design`, but the result is known here, so do not write a criterion now.
       Tell the analyst the hypothesis has no criterion fixed before the result, and offer
       the two ways on: close the design as `inconclusive`, or derive a design that fixes its
       criterion first (Step 5).
   - **Exploration** — before the transition, ask:
     ```
     探索を終える前に、次に確かめたい仮の答えを残すかを決めます。
     書くと、その仮の答えを、あなたの言葉のまま分析の記録に残します。後で検証の分析設計を起こすときのもとになります。
     次に確かめたい仮の答えはありますか（飛ばしてよい）。
     ```
     When the analyst gives one, record it as a `hypothesize` event in this journal, in the
     analyst's words: the journal is the record the design ends on. The analyst may skip the
     question: then record nothing. Then ask the question of this item, and on a yes run
     `design_io transition --id {design_id} --target explored`. It refuses the three verdicts.
     Without a review it closes straight from its analysis (`analyzing → explored`).
     With a tentative answer, say 「検証の分析設計を派生で起こすなら /analysis-design（`parent_id` に {design_id}）」.
     When the analyst does, link it and record it as Step 5 items 3 and 4 do; the journal
     gets the `branch` event as the link to the new design.

4. Show final summary and suggest:
   - "この分析で分かったソースの再利用知識を残すなら /knowledge-extract"
   - "新しいデータソース自体を登録するなら /catalog-register"
   - "派生の分析設計を立てるなら /analysis-design"

   Note: その分析でわかったこと（finding）はここ（journal/reflection）に残す。/knowledge-extract は
   データソースに紐づく再利用可能な知見だけを抽出する。

### Step 5: Derive a Design (when the hypothesis changes)

When the analyst corrects the hypothesis or sets another one, the change goes into a new
design derived from this one. The hypothesis of this design was fixed before its analysis
ran (ADR-0048).

1. Record a `hypothesize` event in this journal: the corrected or new hypothesis and what
   in the results led to it.
2. Run /analysis-design with `parent_id` set to {design_id}, the same `theme_id`, and the
   hypothesis of step 1 as the draft. It asks the intent first and fixes the criterion of a
   confirmation before the new analysis.
3. With the id it returns, link the new design to the nodes of this one with
   `tree_io link-derived --theme {theme_id} --design {new_design_id}`, record a `branch` event
   in this journal, and start the new design's journal with a `hypothesize` event that has
   `forked_from: {design_id}`, as /analysis-journal Step 4 does (items 3, 4 and 5).
4. This design stays as it is, at `analyzing`. It may end later in its own reflection.

Never rewrite the hypothesis of this design to refine it. Once the analysis has started,
`design_io` refuses a change of the hypothesis, of the criterion (the `primary` metrics) and
of the intent, also after a review of the result has sent the design back to `in_review`
([ADR-0053](../../../docs/adr/0053-a-started-confirmation-keeps-its-hypothesis-criterion-and-intent.md)).
The background and the other fields can still be edited.
