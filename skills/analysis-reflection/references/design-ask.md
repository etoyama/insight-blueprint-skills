# /analysis-reflection — Ask the three questions

Step 3 of [the reflection on one design](design-reflection.md), kept here because it is
read only once the analyst has read the summary of Step 2.

### Step 3: Guided Reflection (3 Questions)

Read the form of the design first, from `design_io get`:

| Form | How it reads |
|---|---|
| Exploration | `analysis_intent: exploratory` with `exploration_question`. It measures and answers; it never gets a verdict |
| Confirmation | any other intent (`confirmatory`, a saved `mixed`, none). It ends on a verdict against the criterion fixed before the analysis |
| Legacy exploration | `exploratory` with only `hypothesis_statement`, saved before Epic 32. It ends on a verdict like a confirmation (ADR-0049) |

Ask the three questions in order, one at a time, each with its template under the
headings below: the heading names the question, and the template is what the analyst
reads, as written for the form of the design. Never call the questions by a letter and
a number, which reads like the id of a node. Record each answer as a `reflect` event in
the journal. Say what you ask in plain words, with no metaphor: write "答えが出ると
判定が変わる", not a figure of speech for it.

#### Before the questions: what differs from the design

Only when `differences` of Step 2 is not empty. Show the differences at the head of the
first question, above its heading, so that the analyst knows them before answering
([ADR-0071](../../../docs/adr/0071-a-difference-is-shown-before-reading-and-the-review-of-a-result-is-narrowed.md)):
```
結果をこのまま読むか、計算し直させるかを選びます。
点検で見つかった所を並べます。分析コードが分析設計に書いたことと違う計算をしている所と、数の確かめで合わなかった所や、まだ確かめていない所です。
「このまま読む」と答えると、この結果のまま次の問いに進みます。「分析設計どおりに計算し直させる」と答えると、分析コードを直して計算し直し、その結果で問いを聞き直します。
── 点検で見つかった所 ──
- {label}: {note}
このまま読みますか、分析設計どおりに計算し直させますか。
```
- One line for each item of `differences`, with its `label` and `note` as the JSON of Step 2
  gives them. Never reword a `note`, and leave its `cell` out: the design note shows it.
- The item `invariants` (its `label` is 数の確かめ) is shown like any other, with its `note`
  as it is. The code wrote in that note what the analyst needs to choose: that running the
  notebook again checks a result no run is on record for, that a declaration of the design
  that does not fit the data is fixed in the design, and when reading as it is is fine. Add
  nothing of your own to it.
- The choice is 「このまま読む」 or 「分析設計どおりに計算し直させる」. It is asked in the same
  question as 結果から何が言えるか, and adds no question of its own: an answer to the first
  question takes 「このまま読む」.
- 「このまま読む」 → go on with the three questions; the record of the check stays, and the
  design note goes on showing the differences.
- 「分析設計どおりに計算し直させる」 → ask the analyst to run `/analysis-notebook {design_id}`, with the
  differences as what to put right (the skill refuses to be run by Claude; under `/analysis-auto`,
  the driver follows that skill's file instead): the notebook is changed to compute as the design says,
  run, and its verdict recorded again, and no premortem runs again, since the extraction does not change.
  Then the analyst runs `/analysis-reflection {design_id}` again (the driver comes back to it): Step 2 checks
  the new verdict before 読むもの, the three questions follow, and differences that remain are asked alike.
- A design that a review of its result holds (`in_review` or `revision_requested`) takes
  no new result, so it cannot be computed again until the review returns it to
  `analyzing`: say so, and offer 「このまま読む」 alone.
- Never fix a difference on your own, and never choose for the analyst (ADR-0071). When
  the notebook cannot compute as the design says without changing something the design
  writes, say what and ask the analyst before any data is touched.

#### 結果から何が言えるか

- **Confirmation** — first show the criterion fixed before the analysis: the `comparison`
  of the primary metric (`tier: primary`), as the design writes it. With more than one
  primary metric, show the `comparison` of each. A confirmation saved before Epic 32 may
  have no primary metric or an empty `comparison`: then say
  「分析の前に固定した基準は無い。判定は、結果を検証仮説に照らした読みで決まる」 and ask with
  the hypothesis alone. Never write a criterion yourself after the result is known. Then ask
  the template of this heading below with the confirmation's lines.
  - The results meet the criterion → toward `supported`
  - The results go against it → toward `rejected`
  - The results cannot tell → toward `inconclusive`, or more investigation
- **Legacy exploration** — its hypothesis was written without a criterion fixed before the
  analysis. When the `comparison` of its primary metric writes none, say
  「分析の前に固定した基準は無い。判定は、結果を検証仮説に照らした読みで決まる」 and ask as
  for a confirmation with the hypothesis alone. Evidence without a `direction` is a measured
  value, not a reading: show each item and ask whether it speaks for the hypothesis, against it,
  or neither. Never give it a direction yourself, and never count the items to choose the verdict.
- **Exploration** — ask the template below with the exploration's lines.
  The answer is what was measured and what it shows, in the analyst's words. When the answer
  states no measured value (「特になし」, say), show the measured values of the journal's
  `evidence` events and ask the template below once more, with the measured values
  above its last line.
  Keep the analyst's words as the answer, and do not write one for them. Offer no verdict
  and no direction toward one: an exploration has no verdict. Show the line of the
  form of the design below, unlabelled; without a criterion, leave out the braces part.
```
結果から何が言えるかを決めます。3つのうち1つ目の問いです。答えると、あなたの言葉のまま分析の記録に残り、{判定 | 探索の問いへの答え}のもとになります。
検証: {分析の前に固定した基準「{criterion}」に照らすと、}検証仮説「{hypothesis_statement}」について、結果から何が言えますか。
探索: 探索の問い「{exploration_question}」に、結果から何が言えますか。
```

#### まだ答えの出ていない問いで、判定は変わるか

An exploration reads 判定 as 答え in this question and its template.

Before you ask, say what the question covers and what it asks about:

- The questions are the `question` events of this design's journal that no `conclude`
  event lists in `resolves`: not the questions of the theme or of the root question.
- 判定 is this design's verdict: `supported`, `rejected` or `inconclusive` against the
  criterion of the first question. For an exploration, 答え is the answer to the first
  question.

For each open question, show the question and what its answer would change, then ask:

```
── まだ答えの出ていない問い ──
- {question_content} ({event_id})
  答えが {A} なら判定は {X} に変わる。{B} なら変わらない。
- {question_content} ({event_id})
  どう答えても判定は変わらない。
```

For an exploration, write 答え for 判定 in every line, and {X} is how the answer to the
first question would read: never `supported`, `rejected` or `inconclusive`.

Then ask:
```
まだ答えの出ていない問いで、{判定 | 答え}が変わるかを確かめます。3つのうち2つ目の問いです。「ある」と答えると、この分析設計を終える前に調べ足すことを勧めます。「ない」と答えると、3つ目の問いに進みます。
この中に、答えが出ると{判定 | 答え}が変わる問いはありますか。
```
- When there is no open question, say so and go to the next question.
- ある → recommend more investigation (→ /analysis-journal) before the design ends.
- ない → go on to the next question.
- A question whose answer changes no verdict is not dropped. Say that it is kept, and that the
  theme reflection (`/analysis-reflection {theme_id}`) writes it into the answers as
  まだ決められないこと or 注意すべきこと, for example:
  「この問いは捨てない。テーマの振り返りで、主題への答えに、まだ決められないこと か 注意すべきこと として書く。」

#### この分析設計をどう終えるか

Ask it with its choices:
```
この分析設計をどう終えるかを選びます。3つのうち3つ目の問いです。ふつうは1つ目の答えのとおりに終えます。変わるのは、2つ目で「ある」と答えたときだけです。
選ぶと、終えるなら結論を記録する所へ、調べ足すなら分析の記録を足す所へ進みます。
どれにしますか。
{the choices of the form of the design, below}
```
- **Confirmation** (and a legacy exploration) — the choices:
  - 「判定を出して終える」 (`supported` / `rejected` / `inconclusive`) → Step 4
  - 「調べ足す」 → /analysis-journal
  - 「検証仮説を直すか別の仮説を立てて、派生の分析設計で調べ直す」 → Step 5
- **Exploration** — the choices are 「探索を終える」 (→ Step 4) and 「調べ足す」
  (→ /analysis-journal). Offer no verdict.

The choice of the third question decides what comes next: go back to
[the reflection on one design](design-reflection.md) for Step 4 or Step 5.
