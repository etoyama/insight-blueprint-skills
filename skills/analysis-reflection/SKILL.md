---
name: analysis-reflection
version: "1.2.0"
description: |
  Guides structured reflection on an analysis design using its Insight Journal.
  Helps say what the results tell, check the open questions, and decide how the design ends:
  a verdict for a confirmation, `explored` for an exploration, or a derived design.
  Given a theme, writes the current answer of each node of its question tree across the
  designs of the theme, citing journal events, and checks it before the analyst sees it.
  Triggers: "振り返り", "reflection", "まとめ", "結論を出す", "分析を振り返る",
  "この仮説どうなった", "wrap up analysis", "テーマの振り返り", "現時点の答え".
disable-model-invocation: true
argument-hint: "[design_id | theme_id]"
---

# /analysis-reflection — Structured Analysis Reflection

Guides the user through a structured reflection on their analysis,
using the Insight Journal as source material. Helps reach a conclusion,
identify remaining gaps, or decide to branch.

## When to Use
- Enough evidence has been gathered and it's time to reflect
- Want to assess open questions and decide next steps
- Ready to end a design (an exploration to `explored`, a confirmation to supported/rejected/inconclusive)
- Want the current answer of each node of a theme's question tree, across its designs

## When NOT to Use
- Still actively investigating (→ /analysis-journal)
- Creating a new design (→ /analysis-design)
- Registering data sources or knowledge (→ /catalog-register)

## Workflow

### Step 0: Pick the reflection

- The argument is a design id (`{theme_id}-H{nn}`, e.g. `LIB-H01`): reflect on that one
  design. Go to [Design Reflection](references/design-reflection.md).
- The argument is a theme id (e.g. `LIB`): reflect across the designs of the theme. Go to
  [Theme Reflection](references/theme-reflection.md).
- No argument: ask which design or theme to reflect on, in these words, and wait:

  ```
  振り返る分析設計かテーマを決めます。
  分析設計の id（例: LIB-H01）を答えると、その分析設計の結論を決める振り返りに進みます。テーマの id（例: LIB）を答えると、主題と論点の答えを書き直す振り返りに進みます。
  どれを振り返りますか。
  ```

## Design Reflection

Read [references/design-reflection.md](references/design-reflection.md) when the
argument is a design id (Step 0), and follow its Steps 1 to 5 there. The `design_io` and
`tree_io` references below hold for it as well.

## Theme Reflection

Read [references/theme-reflection.md](references/theme-reflection.md) when the argument is a
theme id (Step 0), and follow its Steps T1 to T7 there. The `design_io` and `tree_io`
references below hold for it as well.

## design_io Reference

`design_io <command>` (available on PATH via the plugin):

| Command | Used for |
|---------|----------|
| `get --id ID` | Load design details |
| `checked --id ID` | Whether the check of the computation is done for the verdict as it is now, and what differs (read-only) |
| `check --id ID` (stdin JSON) | Record the check of the computation: the reader's items, and the subjects the code decides |
| `transition --id ID --target S` | Terminal status transition (validated against the form) |
| `list` | Find child/sibling designs (filter the JSON by parent_id/theme_id) |

## tree_io / tree_check Reference

Both are on PATH via the plugin. JSON on stdout.

| Command | Used for |
|---------|----------|
| `tree_io get --theme T` | Load the question tree |
| `tree_io progress --theme T` | Progress of each node (its word or `null`) and the counts below it, derived from its designs |
| `tree_io position --theme T` | Where the walk stands: the nodes the last decision names, their designs and the stage of each analysis, the analyses asked first (`ask_first`) and whether the screen of Step T3 is shown (`screen`) |
| `tree_io answer --theme T` (stdin JSON) | Check and append the answers of one reflection round |
| `tree_io answer --theme T --dry-run` (stdin JSON) | Check the same answers and report what they change in `statement_changes`; writes nothing |
| `tree_io propose --theme T` (stdin JSON) | Check and write the proposal of the round, which the page shows as the screen of Step T3; writes nothing else |
| `tree_io confirm --theme T` (stdin JSON) | Write the answers the analyst chose on the screen, as one reflection round, and record the choices in the proposal; `decided` says whether a decision is written since the proposal; `--dry-run` checks and writes nothing |
| `tree_io join --theme T` (stdin JSON) | Keep the connected answer to the subject in the confirmed proposal, once, after checking it; exit 3 keeps nothing |
| `tree_check --theme T` | Check the current answers after writing (read-only) |
| `tree_io changes --theme T` | What each answer changed, and the results the answers above leave out (read-only) |
| `tree_io changes --theme T --with-answers` (stdin JSON) | The same for the answers about to be written, with whether each left-out result was shown before (read-only, Step T3) |
| `tree_io candidates --theme T` | The next candidates: nodes with no design on them or below them |
| `tree_io candidate --theme T --node N` (stdin JSON) | Write the notes of a candidate (`ask`, `changes_if`, `known`) |
| `tree_io hear --theme T --node N` (stdin JSON) | Keep the answer a person gave, with who and when |
| `tree_io decide --theme T` (stdin JSON) | Append the analyst's decision (`deepen`, `return`, `close`), after checking its `cites` |
| `tree_io render --theme T` | Rebuild the HTML of the tree from the canonical file |
| `tree_io render --theme T --upload` | Write the page `/tree-upload` sends, without what is said to the customer |
| `tree_io render --design D` | Rebuild the page that holds the design note of D, and say where the note is |

## Chaining

| From | To | When |
|------|-----|------|
| /analysis-journal | → /analysis-reflection | Evidence gathered |
| /analysis-notebook | → /analysis-reflection | Notebook 実行の結果が揃った: 結論づけへ |
| /analysis-auto | → /analysis-reflection | autopilot が結果到達; 結論はユーザー判断 |
| /analysis-reflection | → /tree-upload | 現時点の答えを書き、図（HTML）を作り直した: "論点ツリーの図を URL で渡すなら /tree-upload" |
| /analysis-reflection | → /analysis-journal | Need more evidence (調べ足す) |
| /analysis-reflection | → /knowledge-extract | Conclusion produced reusable source knowledge |
| /knowledge-extract | → /analysis-reflection | The learning is really a conclusion, not source knowledge |
| /analysis-reflection | → /catalog-register | A new data source needs registering |
| /analysis-reflection | → /analysis-framing | A new question to explore or a new hypothesis to confirm is needed, and the data or the direction comes first: "新しい角度を探すなら /analysis-framing" |
| /analysis-reflection | → /rq-problematization | 検証仮説が棄却されたか結論できなかった、または探索の答えが前提と合わず、前提から問い直したい: "前提から問い直すなら /rq-problematization" |
| /analysis-reflection | → /analysis-design | A derived design is clear (a corrected hypothesis, Step 5, or a tentative answer after an exploration, Step 4): "派生の分析設計を作るなら /analysis-design" |

## Language Rules
- Follow project CLAUDE.md language settings. Default to Japanese if no setting.
- Code, IDs, tool names, and YAML fields always stay in English.
- Reflection content follows the user's language (usually Japanese).
- The Japanese sentences a step gives for the analyst (in a template block, 「」 or quotes)
  are the words the analyst reads: show them as they are written, filling only the `{…}`
  parts. Never reword them to the tone of the conversation or of a CLAUDE.md: that tone is
  for your own sentences.
- Every question that asks the analyst for an answer is given as a template block. Its
  first sentence says what is decided, then what is laid out, when anything is, and what
  answering does; the question comes after them (ADR-0077). Show the whole block: never
  ask the last line alone, unless the step names the part of the block to ask again.
