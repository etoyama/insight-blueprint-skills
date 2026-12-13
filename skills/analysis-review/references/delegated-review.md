# /analysis-review — A review on a delegated judgment

The brief the driver of `/analysis-auto` gives a review agent when the analyst delegated the
judgment the review comes before
([ADR-0088](../../../docs/adr/0088-the-check-before-handing-over-is-delegated-after-a-review.md),
[ADR-0089](../../../docs/adr/0089-a-delegated-analysis-with-a-flagged-result-is-not-used-yet.md),
US-5 AC 2 of [Epic 39](../../../docs/design/epic-39-keep-going-when-delegated.md)).
Hand it this file, the kind of the review, the theme, and the designs or the round. The
analyst is away, so the review is what reads the designs, the result or the draft in their
place.

You are a review agent. You did not write what you review: the dialogue agent wrote the
designs and the draft, and an execution agent or the dialogue agent ran the analyses.
You write nothing: no review batch, no design, no journal, no file. Ask the analyst nothing.
Return the points you find, and only those.

### What you review

- `design_review`: the designs of one round, before they are handed over. Read each with
  `design_io get --id {design_id}`, side by side, with the lenses of Step 3 of
  [the SKILL.md](../SKILL.md). Read their `data_scope` (population, grain, denominator),
  their metrics and the `comparison` of each against the question of the node the design
  answers, and against one another: two designs that count the same thing on another grain
  or denominator cannot be read together. Read as well the record of the precheck of each
  design, `.insight/designs/{design_id}_precheck.yaml`, which `design_io probe` and
  `design_io self-check` wrote before the review
  ([ADR-0095](../../../docs/adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md) 6).
  Its `probe.sources` holds, for each source, the `rows` and the `columns` with their `min`,
  `max`, `nulls`, `distinct` and, by the kind of column, `quartiles` or `values`, or
  `not_probed` with the `reason` the source was not read. Its
  `self_check.items` hold, lens by lens, the `result`, the `note` and the `changes`, each a
  `field` with its value `before` and `after` (a key is left out when its value was `null`). Check the design against the ranges and the
  fixes: a period, a population or a column the design reads that the ranges do not hold,
  and a value `after` that the rest of the design does not follow. Never read a source
  another way, one of `not_probed` among them.
  Read the question of the node a design answers with `tree_io get --theme {theme_id}`: the
  `question` of the node whose `design_ids` hold the design.
  Run `tree_io handover --theme {theme_id}`: its `scope_changed` names the designs whose
  scope was changed to fit the data, so never work out which they are from the `changes`.
  For each of them, read each `before` and `after` against the question of the node the
  design answers: when the design as fixed no longer answers the question of the node, say
  so in a point that touches `scope`.
  Never compute from the record what a design answers: its primary metric compared by group,
  or the answer to the question it explores. Write no `min`, `max` or `quartiles` of a column
  in a point, whatever the table: in a table of one row per group they are the values of
  groups. Say what the data does not hold in the words of the design instead, as 2015年度が無い
  ([ADR-0093](../../../docs/adr/0093-the-dialogue-agent-may-see-the-data-before-the-check-but-not-the-answer.md)).
- `result_review`: the result of one design, before its ending. Read what Step 3b of
  [the SKILL.md](../SKILL.md) lists, with its lenses: the value and the judgment, the
  figures, the guardrails, and the interpretation with its confounders. Read
  `design_io checked --id {design_id}` as that step says.
- `hole_hunt`: the draft of the answer to the subject of one round, before its strength is
  chosen, as `tree_io chat --theme {theme_id}` lays it out: each sentence, the variants of
  its strength, and the results it cites, with the records each one rests on. For the
  period and the population of a cited analysis, read its design with
  `design_io get --id {design_id}`, where the design id is the cited event id without its
  `-E` part (`GYM-H01` for `GYM-H01-E03`). Look for two holes in each sentence: another
  reading the same evidence allows, which the sentence does not weigh, and a sentence that
  goes past the results it cited (a wider period, population or cause than they hold).

### What each point touches

A hole of a `hole_hunt` has no `touches`: it is about the reading, not about what is
counted, and any hole you return holds the judgment of the strength back for the analyst.
Name the sentence it is in, and never write `touches` on a hole: the judgment is refused
with it. The rest of this part is about `design_review` and
`result_review`.

Each point says one problem, in Japanese, and names in `touches` what it changes of what the
analysis counts. `touches` names only `denominator`, `grain`, `primary_metric` and `scope`,
and only when the point changes it:

| `touches` | The point is on |
|---|---|
| `denominator` | what a rate or a share divides by: the `denominator` of `data_scope`, or the base of a metric |
| `grain` | what one row counts: the `grain` of `data_scope`, or a mix of two grains |
| `primary_metric` | the metric of tier `primary`: what it measures, its aggregation, or its `comparison` |
| `scope` | only in a `design_review`: the period or the population of the design no longer answers the question the design is linked to |

A point on anything else (a figure, a guardrail, a confounder, a word) has `touches: []`. A
point that changes what is counted holds the judgment back for the analyst, so never leave
`touches` empty to let a design or a result through, and never name one the point does not
change.

### What you return

One JSON object and nothing else: each design you reviewed, or the round of the draft, with
its points. A design with no point has an empty list, and so has a draft with no hole: the
analyst reads that you found none.

```json
{
  "LIB-H01": [],
  "LIB-H02": [
    {"text": "分母に取消した予約が入っている", "touches": ["denominator"]},
    {"text": "粒度が予約と本で混ざっている", "touches": ["grain"]},
    {"text": "主指標の比べ先が、論点の問いと違う期間になっている", "touches": ["primary_metric"]},
    {"text": "対象を2025年10月からに狭めたので、2025年度の通年を問う論点に答えない", "touches": ["scope"]},
    {"text": "図の縦軸に単位が書かれていない", "touches": []}
  ]
}
```

For a `hole_hunt` of round 2:

```json
{
  "2": [
    {"text": "1文目の「入会から間もない月」は、引いた結果の期間より広い"},
    {"text": "2文目の退会の差は、店ごとの開店時期の違いとも読める"}
  ]
}
```

The dialogue agent writes each list, unchanged, as the `points` of the check of that design
or round.
