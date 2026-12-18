# Notebook contract (7 cells)

The `/analysis-notebook` skill generates a plain Python script that follows this fixed 7-cell
structure. The contract keeps generated notebooks predictable, lineage-tracked, and
machine-readable (the `verdict` cell persists a JSON side-effect that the skill reads back).
The script runs from top to bottom with `python` (see "Execution" below).

## File layout

The file opens with a docstring that holds the design's id, title and intent, and what the
design answers: an exploration writes a `- Question:` line with `exploration_question`, and a design
that holds a hypothesis (a confirmation, or an exploration saved before ADR-0048) writes a
`- Hypothesis:` line with `hypothesis_statement`. Never write both lines.
Inside the docstring, write each `\` as `\\` and each `"` as `\"`, so the text cannot end the
docstring early or turn into an escape sequence. Apply the same escape to the title, the question
and the hypothesis.
Only the docstring comes before the first `# %%` line: no import, no assignment, no other statement.

A cell starts at a `# %% <name>` line written at the start of a line, and runs up to the next
`# %%` line (or the end of the file). The notebook has exactly these seven cells, in this order,
each under its own name: the cells of the table below. Write no other `# %%` line, not even a bare
`# %%` or a `# %% [markdown]`; read a second source inside the `data_load` cell, under no line of
its own. The analysis note shows every cell but `data_load` with its name and leaves `data_load`
out, because that cell holds the connection values (ADR-0022, ADR-0045). A notebook whose cells
differ from the seven (one added, missing, renamed or out of order) shows no code at all.

Assign each contract variable only in the cell that makes it (`raw_df`, `session`, `df_clean`,
`results`, `figure_manifest`, `verdict`; see "Assigns" below). Never reassign another cell's
variable; give an intermediate a fresh name instead.
Put every import in the `imports` cell, the source's client library and the methodology-specific
packages included. An import in `data_load` would be hidden from the analysis note with that cell.
The `imports` cell holds imports and settings only.

Write every `connection` value only in the `data_load` cell: a file path, a table name, a project id,
a host, and the client that takes one (`bigquery.Client(project=...)`). The analysis note hides only
that cell, so a `connection` value in any other cell shows there.

```python
# confirmation
"""H01 — 平日夜の予約は週末より多い

- Design ID: H01
- Hypothesis: 平日夜の予約数は週末の予約数を上回る
- Intent: confirmatory
"""

# %% imports
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from insight_blueprint.lineage import LineageSession, export_lineage_as_mermaid, tracked_pipe

plt.rcParams["figure.figsize"] = (10, 6)

# %% data_load
raw_df = pd.read_csv("data/reservations.csv")
session = LineageSession(name="H01-analysis", design_id="H01")

# %% data_prep
...
```

An exploration opens the same way, with the question in place of the hypothesis. The
`# confirmation` or `# exploration` comment above each example only labels the example; a notebook
starts with its docstring.

```python
# exploration
"""H02 — 分館ごとの待ち日数

- Design ID: H02
- Question: 分館ごとに、予約から受け取りまでの日数はどう分布するか
- Intent: exploratory
"""
```

## Cells

| Name | Assigns | Responsibility |
|------|---------|----------------|
| `imports` | `pd, plt, np, LineageSession, tracked_pipe, export_lineage_as_mermaid, json, Path` | Library imports. Call `matplotlib.use("Agg")` before importing `pyplot`, so a run opens no window; then `plt.rcParams["figure.figsize"] = (10, 6)` |
| `data_load` | `raw_df`, `session` | Load source into `raw_df`. Each `{source:ID}` in `methodology.steps` becomes the location in that source's `connection`: a string literal in Python code, a quoted identifier in a SQL query (ADR-0022); an `ID` not in `source_ids` stops the generation; `session = LineageSession(name="{id}-analysis", design_id="{id}")`. The only cell that assigns `raw_df` |
| `data_prep` | `df_clean` | Methodology-**independent** cleaning (nulls, types, filters). Every transform via `tracked_pipe(...)` |
| `analysis` | `results` | Methodology-**dependent** analysis. Build `results` in the shape of the design's form (see "`results` shape" below) |
| `viz` | `figure_manifest` | Plots; **save each figure** to `.insight/notebooks/{id}_fig{NN:02d}.png`, close it, and build `figure_manifest` (see figures below) |
| `verdict` | `verdict` | Build `verdict` dict (include `figures=figure_manifest`) and **persist it** to `.insight/notebooks/{id}_verdict.json` (the skill reads this) |
| `lineage` | — | `export_lineage_as_mermaid(session, project_path=".")` → `.insight/lineage/{id}.mmd`, then `session.close(raw_df=raw_df, df_clean=df_clean, results=results)` as its last line (see "Lineage calls") |

## Lineage calls

Call `LineageSession`, `tracked_pipe` and the three calls on the session exactly as below.
`tracked_pipe` takes the step function first, then `reason` and `session` as **keyword-only**
arguments, and returns a function of one DataFrame — pass it to `.pipe()`. It never takes the
DataFrame itself, and it has no `name`.

```python
# %% data_load
session = LineageSession(name="{id}-analysis", design_id="{id}")

# %% data_prep
# Same shape in the analysis cell; one tracked_pipe per transform.
def drop_nulls(df):
    return df.dropna()

def add_branch(df):
    return session.merge(df, branches, on="branch_id", expect="m:1", how="left")

df_clean = raw_df.pipe(
    tracked_pipe(drop_nulls, reason="drop rows with nulls", session=session)
).pipe(tracked_pipe(add_branch, reason="add the branch of each row", session=session))
session.mark("denominator")

# %% lineage
session.close(raw_df=raw_df, df_clean=df_clean, results=results)
```

- **A join goes through `session.merge`**, inside a step function. It takes the two tables, then
  `on` (a column or a list of columns), `expect` and `how` (default `"inner"`) by keyword.
  `expect` says how the keys should match: `"1:1"`, `"m:1"` (the right table holds each key once)
  or `"m:m"`. It counts the rows of the join and the rows whose key repeats on each side, and it
  never raises a `MergeError`: a join that does not match its `expect` is recorded and read after
  the run, so never pass `validate=` to make it stop.
- **A step says its table and whether it adds rows.** A step on a table other than the one that
  becomes `df_clean` (a second source being cleaned before a join) passes `table=` with a short
  name of that table, so its rows are not read as rows of the main table. A step that may return
  more rows than it took (a one-to-many join, an explode, a concat) passes `expands=True`.
- **Drop missing values and duplicates in `data_prep`, through `tracked_pipe`.** A `dropna`, a
  `drop_duplicates` or a filter that decides which rows the analysis counts is a step of
  `data_prep`, never a bare call in the `analysis` cell: the checks count the rows the steps
  of `data_prep` dropped (and those of a cell this contract does not name, or of `data_load` once
  `raw_df` is made), so rows dropped later change the denominator with no record. When
  the analysis has to narrow the rows itself, that is a `tracked_pipe` step too, and the
  `"denominator"` mark goes after it.
- **Name only the denominator step.** Call `session.mark("denominator")` right after the step whose
  rows are the denominator of the primary metric (often the last step of `data_prep`; a step of the
  `analysis` cell when the analysis narrows the rows first). `"denominator"` is the only name it
  takes. An analysis that measures no share calls no `mark`.
- **Close the session** with `session.close(raw_df=raw_df, df_clean=df_clean, results=results)`, as
  the last line of the `lineage` cell and never in a `try`. Pass the three names as they are: the
  call takes no key, no column and no other table, because what it checks comes from the
  `data_scope` of the design (`grain_keys`, the period, `ranges`, `max_dropped_share`,
  `denominator_count`) and nowhere else. It reads only the tables the notebook already holds and
  the step records; it reads no data source.
- **A break is recorded; it does not stop the run.** The closing call hands the step records, the
  joins and the result of each declared check to `design_io run`, which writes them to the record
  of the runs. A check the design does not declare is recorded as not checkable, not as a break. A
  declared column that `df_clean` does not hold, and a declared `denominator_count` with no
  `"denominator"` step and no single figure to count from (no `material`, or metrics whose
  `material` name different denominators), are breaks. So is a closing call that is handed a
  table other than the notebook's own `raw_df` or `df_clean`. A notebook that never reaches
  the closing call is recorded as a run that was not closed.
- The period column is best a datetime column. A text column is read as ISO 8601
  (`2026-01-31`, `2026-01-31 23:59:00`); a value in another form counts as outside the period.
  A moment is held to the period by its own wall clock: an offset (`+09:00`, `Z`) is not converted.
- Run by hand (without `design_io run`), the three calls still work and hand nothing over.

## `results` shape (`analysis` cell)

Choose the shape by the form of the design. Use the exploration shape for every design with the
`exploratory` intent, an old exploration with a hypothesis included; use the confirmation shape for
every other design (`confirmatory`, and a saved `mixed` design or one with no intent, which read as a
confirmation).

```python
# confirmation
results = {
    "hypothesis_direction": "supported|rejected|inconclusive",
    "observed_direction": "<observed vs the lines summary>",
    "confidence_level": "high|medium|low|ambiguous",
    "decision_reason": "<where the value fell against the lines>",
    "metrics": {
        # primary — the two lines of the criterion and the judgment
        "wait_days_gap": {
            "value": 1.4, "support_line": 2.0, "reject_line": 1.0,
            "judgment": "inconclusive", "p_value": 0.0001,
            # optional — see "Optional metric items" below
            "effect_size": {"kind": "cohens_d", "value": 0.42},
            "interval": {"kind": "confidence", "level": 0.95, "lower": 0.9, "upper": 1.9},
            "sample_size": 1200,
            "material": {"aggregation": "mean", "total": 1680.0, "count": 1200},
        },
        # secondary or guardrail — one threshold and whether it passed
        "missing_rate": {"value": 0.01, "threshold": 0.05, "pass": True},
        # measured per group — the axes in "by", one row per group
        "wait_days_by_branch": {
            "by": ["branch", "weekday"],
            "groups": [
                {"group": ["main", "Mon"], "value": 3.1, "sample_size": 300},
                {
                    "group": ["annex", "Mon"], "value": 4.9,
                    "interval": {"kind": "hdi", "level": 0.95, "lower": 4.1, "upper": 5.8},
                },
            ],
        },
    },
}
```

- In a confirmation, copy the primary metric's `support_line` and `reject_line`, and each other
  metric's `threshold`, from that metric's own `comparison` in the design's `metrics`, where
  `/analysis-design` writes the criterion before the analysis runs; the notebook never makes up a
  line or a threshold
  ([ADR-0050](../../../docs/adr/0050-exploration-keeps-values-and-confirmation-fixes-its-criterion.md),
  [ADR-0052](../../../docs/adr/0052-verdict-holds-two-lines-a-judgment-an-interval-kind-and-groups.md)).
- In both forms, write each metric of the design's `metrics` under its `target` as its name.
  `design_io check` reads the names: it ties a metric of the verdict to one of the design by its
  name, and reports a metric of the design it does not find, and a metric the design does not
  hold, as a difference the analyst sees before reading the result
  ([ADR-0070](../../../docs/adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)).
  A metric the design does not hold is a change like a comparison it does not hold: ask the user
  before touching the data, and add it only once the design holds it (an execution agent of
  `/analysis-auto` records it with `design_io ask-analyst` and returns). A verdict saved before
  this rule may name a metric otherwise; the check then lists it as a difference.
- The primary metric (`tier: primary`) carries the criterion of the judgment. The primary metric
  holds the criterion as `support_line` and `reject_line`, both numbers, and its `judgment`. Write
  at least one of the two lines; a criterion of one line writes only `support_line`.
- `judgment` is `supported`, `rejected` or `inconclusive`. A value between the two lines is
  `inconclusive`. Never say one of the three judgments with `pass`: a `pass` of false cannot tell
  a rejection from no conclusion. `hypothesis_direction` never disagrees with the `judgment` of the
  primary metric.
- The lines keep only the numbers. Which way a line points, and whether the value or an end of its
  interval is held against it, stays in the `comparison`, which the analysis note shows beside the
  table.
- A secondary or guardrail metric holds one `threshold` and whether it passed (`pass`), and no line
  and no `judgment`. Never write a `threshold` or a `pass` in the primary metric. A secondary or
  guardrail metric whose `comparison` states no criterion is reported with its value and no
  `threshold` or `pass`.
- If the design has no primary metric, or its `comparison` states no criterion, stop rather than
  choosing one: a design that began its analysis cannot take a criterion any more, so suggest
  deriving a new design with /analysis-design (`parent_id`)
  ([ADR-0053](../../../docs/adr/0053-a-started-confirmation-keeps-its-hypothesis-criterion-and-intent.md)).
- A metric measured per group holds the names of its axes in `by` and one row per group in
  `groups`. Each row holds as many names in `group` as `by` has axes, its `value`, and any of the
  optional items and a `p_value`. A row holds no `judgment`, no line, no `threshold` and no `pass`:
  a group is measured, and the metric as a whole is judged elsewhere. A metric holds either one
  `value` or `groups`, never both. Never write a group into the name of a metric
  (`wait_days[annex|Mon]`): the analysis note and the report lay the rows out by their axes.

```python
# exploration
results = {
    "observed_direction": "<e.g. moderate positive r=0.47>",
    "confidence_level": "high|medium|low|ambiguous",
    "notable_patterns": [...],
    "metrics": {
        "wait_days_gap": {
            "value": 1.8, "p_value": 0.03,
            # optional — see "Optional metric items" below
            "effect_size": {"kind": "cohens_d", "value": 0.35},
            "interval": {"kind": "confidence", "level": 0.95, "lower": 0.4, "upper": 3.2},
            "sample_size": 840,
        }
    },
}
```

- An exploration answers its question by measuring, so it holds no expectation and judges
  nothing: its `results` have no `hypothesis_direction` and no `decision_reason`, and its metrics
  have no line, no `judgment`, no `threshold` and no `pass`. Put every value it measured in
  `metrics`; a metric measured per group holds `by` and `groups` as in a confirmation.
- An exploration may write a p-value but never a pass or fail, and never calls a value
  significant against a cut-off of its own.

## `verdict` shape (`verdict` cell) — persisted JSON

```python
verdict = {
    "conclusion": "<one line>",
    "evidence_summary": ["...", "..."],
    "open_questions": ["...", "..."],
    "metrics": results.get("metrics", {}),  # both forms: the note and the report tabulate them
    "figures": figure_manifest,  # from the viz cell (may be []); see figures below
}
Path(".insight/notebooks/{id}_verdict.json").write_text(
    json.dumps(verdict, ensure_ascii=False)
)
```

The verdict keeps `metrics` in both forms, so the analysis note and the report lay out what an
exploration measured as well as what a confirmation judged. A verdict saved before these rules may
lack `metrics`, carry a `threshold` and a `pass` in an exploration or in a primary metric, or hold
none of the lines, the `judgment`, the `interval` and the `groups`; the consumers read it as
written.

## Optional metric items (`analysis` cell) — effect size, interval, sample size (ADR-0013, ADR-0052)

Each entry of `results["metrics"]`, and each row of its `groups`, may carry four **optional**
items, so a reader of the report can tell how large and how certain an effect is, not only how it
was judged. The notebook (the producer) computes them; the analysis note and the report
(`tree_io render` and `tree_io report`, read-only consumers) only lay them out and never
compute a missing one ([ADR-0013](../../../docs/adr/0013-verdict-metric-optional-items.md)).

| Key | Shape | Meaning |
|---|---|---|
| `effect_size` | `{"kind": str, "value": float}` | Standardized size of the effect. `kind` names the measure (`cohens_d`, `r`, `odds_ratio`, …) — an open string, because the measure depends on the method |
| `interval` | `{"kind": str, "level": float, "lower": float, "upper": float}` | Interval of **this metric's `value`** (not of the effect size). `kind` names the interval (`confidence`, `hdi`, `eti`, …) — an open string, because the interval depends on the method. `level` is a proportion (`0.95`), `lower <= value <= upper` |
| `sample_size` | `int` | Number of observations the metric was computed from (after data_prep) |
| `material` | `{"aggregation": str, "numerator": float, "denominator": float, "total": float, "count": int}` | The figures `value` was computed from, so a check can compute `value` again. `aggregation` is `ratio`, `mean`, `sum` or `count`; the other keys are the ones that kind needs (below) |

- `material` holds the figures of the aggregation, by kind: a `ratio` holds `numerator` and
  `denominator` (`value` = `numerator` / `denominator`), a `mean` holds `total` and `count`
  (`value` = `total` / `count`), a `sum` holds `total`, and a `count` holds `count`. `count` is a
  whole number of 0 or more; every figure is a finite number. A key the kind does not need may be
  held (a `ratio` may hold the `count` of its rows). Write every key the kind needs: a `material` that lacks one cannot be computed again.
- Write `material` only for a metric that is one of these four aggregations, and write it from the
  same data as `value`, in the same cell. A metric no figure of this shape makes (a regression
  coefficient, a test statistic) has no `material`: never write one, and never fill it with
  made-up figures.
- A metric that holds `material` writes its `value` as computed; never round it. `design_io run`
  computes the value again from the `material` and compares the two up to the error of a float, so
  a rounded `value` counts as another number.
- Groups that split the whole (each row of the whole falls in exactly one group) each write a
  `material` of the whole's kind, and their figures add up to the whole's. Their `sample_size` is
  checked to add up only when every row (the whole and each group) writes one. Groups that
  overlap, or that leave rows of the whole out, write no `material`: their figures do not add up to
  the whole's. When the whole or any group has no `material` of the whole's kind, the sums are not
  checked.
- A metric measured per group holds `groups` and no `value` of the whole, so it writes the
  whole's `material` beside its `groups` with no `value`: its figures are the ones the groups add
  up to, and the denominator compared with the step. The whole's `material` is not computed again
  into a value, but it is read, and its kind is compared with the design's `aggregation`.
- The denominator of the primary metric's `material` (`denominator` of a `ratio`, `count` of a
  `mean` or a `count`) is the rows of the last step marked `"denominator"`: narrow the rows in
  that step, not after it. A `sum` has no denominator, so its `material` is not compared with
  the step. When the `material` of the metrics name a denominator of more than one value (a share
  of visits and a mean per order), the denominator is not compared with the step; it is not a
  break.
- **Each item is independent and optional.** Some methods define no effect size or no interval —
  then leave that key out. Never write `null`, `0`, or a placeholder for an item you cannot compute.
- **An item is all-or-nothing.** `effect_size` without `kind`, or `interval` without `kind` or
  without `level`, cannot be read correctly, so the consumer treats a partial item as absent.
- Write the interval of a value in `interval`, with its `kind`; never write `confidence_interval`,
  which has no place for the kind, so a Bayesian interval in it would read as a confidence interval
  ([ADR-0052](../../../docs/adr/0052-verdict-holds-two-lines-a-judgment-an-interval-kind-and-groups.md)).
  Name the kind as the method does: `confidence` for a confidence interval, `hdi` for a highest
  density interval, `eti` for an equal-tailed interval.
- Compute them in the `analysis` cell from the same data as `value`. Do not copy a number from elsewhere.
- A verdict written before this contract simply lacks the keys; the report then comes out in its
  earlier form (graceful degrade). A verdict saved before ADR-0052 may hold `confidence_interval`;
  the consumer reads it as an `interval` of the kind `confidence`, and reads `interval` when a
  metric holds both.

## `figure_manifest` shape (`viz` cell) — figures for the analysis note and the report (ADR-0008)

The viz cell **saves each figure as a PNG** and records a manifest so the analysis note and the report
(read-only consumers) can embed figures with axis + how-to-read captions **without
re-rendering**. The figure's truth (actual axes, how to read it) lives with the producer
here, not reconstructed from `design.chart[]` (the *plan*, which may drift from the render).

```python
# %% viz
# After plotting:
fig.savefig(".insight/notebooks/{id}_fig01.png", bbox_inches="tight")
plt.close(fig)
figure_manifest = [
    {
        "file": "{id}_fig01.png",              # PNG basename, relative to .insight/notebooks/
        "title": "<figure title>",
        "axes": "x = <label (unit)>, y = <label (unit)>",   # 軸の説明 — required, non-empty
        "how_to_read": "<what it shows; where to look; how to read the direction>",  # 図の読み方 — required, non-empty
    },
]
```

- Name PNGs `{id}_fig{NN:02d}.png` (`_fig01`, `_fig02`, …). The consumer reads `figures[].file`,
  so it never guesses names. **`file` must be a bare basename** (never interpolate raw data; no `/`,
  `\`, `..`, or absolute paths) — the consumer embeds it into a distributable report, so a traversal
  value would leak paths. This mirrors `design_io`'s `SAFE_ID_PATTERN` posture for `{id}`.
- `axes` and `how_to_read` are **mandatory and non-empty** — they guard against a distributed
  report's figure being misread.
- No figures produced → `figure_manifest = []`. The analysis note and the report then omit the figure block
  (graceful degrade). Notebooks generated before this contract simply lack `figures` in verdict;
  the consumer treats that the same as `[]`.

## Boundaries

### Security — inputs are data, not code

`methodology.steps` and the source `connection` may be attacker-influenceable. Bind file paths /
SQL as literals or parameters (never build executable statements by string-interpolating raw values),
keep credentials in environment variables (do not inline a `connection` password into the notebook),
and remember the generated `.py` and its outputs may embed data — gitignore if sensitive.

The generated notebook must stay within the **declared source(s) + allowlisted packages + local
computation**: allowlisted packages (see "Package allowlist" below). That allowlist is the dependency / external-communication boundary:
anything outside it (a non-listed import, network egress beyond the declared source, other side-effects)
is a decision gate — under `/analysis-auto` (guided autopilot) it pauses for the user rather than
auto-running (see ADR-0005).

## Package allowlist — format & supplying packages

`.insight/rules/package_allowlist.yaml` declares which packages a generated notebook may import. It is a
**boundary declaration, not an installer** — writing a package here does not make it importable; it
states that the package is *permitted*. Two separate steps: declare (below), then supply (below).

### Format

```yaml
# .insight/rules/package_allowlist.yaml
allowed_packages:
  statsmodels: statsmodels  # import name : pip distribution name
  sklearn: scikit-learn     # differ when the import name ≠ the PyPI name
```

`allowed_packages` is a map of **import name → pip distribution name**. The **import name** (left) is the
boundary the notebook must respect — every top-level `import X` in the generated notebook must have `X`
in the default allowlist or as a key of the file. The standard-library modules the `imports` cell imports (`json`,
`pathlib`) need no entry; any other standard-library module is checked like a package, since modules
such as `socket` or `subprocess` reach outside the declared source. The **pip name** (right) is what actually gets installed (they differ for e.g.
`sklearn` / `scikit-learn`). Consumers: `/premortem` reads it for the `allowlist_ok` pre-flight check,
and `/analysis-auto` treats an import outside it as a KEEP gate (pause) rather than auto-running.

### Default allowlist

The default allowlist is always allowed, whether or not the file exists and whatever the file lists;
the file adds packages to it. It is every package the `imports` cell imports (`pd`, `plt`, `np` and
`LineageSession`), and those are exactly the packages the plugin env ships (the `notebook` extra of
the plugin's `pyproject.toml` and the plugin's own `insight_blueprint`). Leaving one of them out
would stop every notebook and protect nothing (ADR-0021, ADR-0027, ADR-0046).

```yaml
# default allowlist (always allowed)
allowed_packages:
  insight_blueprint: insight-blueprint-lineage
  pandas: pandas
  matplotlib: matplotlib
  numpy: numpy
```

A file that exists but cannot be read (invalid YAML, no `allowed_packages`) is an error, not a
fallback to the default. An empty `allowed_packages` is readable and adds nothing. To allow one more
package, list only that package in the file.

### Supplying an allowlisted package to the run

The plugin env (`${CLAUDE_PLUGIN_ROOT}`) is a **read-only distributed artifact** — do not mutate it, and
a plugin update would drop any in-place `uv add`. The packages of the default allowlist above already
ship in the plugin env. `design_io run` reads `.insight/rules/package_allowlist.yaml` and passes
`--with <pip-name>` itself for each package of the file that the notebook imports, which layers it
onto the run without touching the cached env. It never passes a default-allowlist package such as
`insight_blueprint` (`--with insight-blueprint-lineage` would layer a published copy over the plugin's
own source). Your part is only to have the package in the file; pass no `--with` yourself, and never
run the notebook another way. Packages used by *every* analysis belong in the `notebook` extra of
`pyproject.toml` instead (a repo change), not in the file.

## What an agent may fix on its own

When a run records a break, the agent that wrote the notebook may change the notebook, and only in the
three kinds below. `design_io run` compares the notebook of the run with the notebook of the base run
(the first run that showed a break and wrote its verdict) and prints every kind it finds in `diff_from_base`. The command, not
the agent, tells the kind: a difference that is none of the three is `outside`. The command reads the
joins the way the check of the computation does, so the rules below are the ones it applies.

| Kind | What may change | Rule |
|---|---|---|
| F1 | The check of a join: add `validate="1:1"` or `validate="m:1"` (pandas also reads `"one_to_one"` and `"many_to_one"`) to `df.merge` or `pd.merge`, or change `expect` of `session.merge` to `"1:1"` or `"m:1"`. Replacing a `merge` of the first two forms with `session.merge(left, right, on=..., expect=..., how=...)` is F1 too; replacing a `session.merge` with a pandas `merge`, or calling it on another session, is `outside` | The tables, every key (`on`, `left_on`, `right_on`) and `how` stay as they are. Write `"1:1"` or `"m:1"` as a constant, never `"m:m"` or an expression. The run counts as F1 only when the closing call was reached and no join it records has a `duplicated_right_keys` other than 0 or a row count after the join other than the rows of the left table. A repeated key needs a decision about which row stays, so it is `outside` |
| F2 | A seed: add a constant integer seed to a call that uses random numbers (`random_state=`, `numpy.random.default_rng(...)`, or a `numpy.random.seed(...)` or `random.seed(...)` statement of its own, outside any function, loop or `if`). It applies to only the calls the invariant `seeded_random` counts as draws; a `random_state=` added to another call is `outside` | A seed is added where there was none and never changes: a seed that is already there, a seed taken out, and a seed that is no integer constant are `outside` (a seed is not searched for a value that passes). A seed statement is added only when the notebook has none for that module (`numpy.random` or `random`), and it goes above every statement that draws from that module (a function that draws counts from its `def`): a seed below a draw seeds nothing the draw used |
| F3 | A field that was put in the wrong place, in a dict written out where `results` or `verdict` is assigned (`results = {...}`) in the `analysis` and `verdict` cells: `lower` and `upper` of an interval swapped, `p_value` taken from the wrong name, `level` | `lower`, `upper` and `p_value` take a name, an attribute chain, an index by constant, or one of these inside `float(...)`, `int(...)` or `round(..., <constant>)`; a value with arithmetic, another call or a number written in it is `outside`. `level` written as a percent, a number over 1 and under 100, becomes the fraction (`95` to `0.95`); any other change of `level` is `outside`. Every other field keeps its value, and no statement is added. F3 is only a field nothing else can read: its key is written nowhere else in the notebook as a constant (an index, a `get`, a column of the same name), and `results` and `verdict` are read only in the `verdict` and `lineage` cells. A notebook that prints `results` in the `analysis` cell, or draws a figure from it, has no F3: the change is `outside`. A dict assigned inside a function is no field, and neither is an item written after the dict was made (`results["metrics"]["m"]["p_value"] = p`): a change there is `outside` |

What is always `outside`: the extraction, a filter, the handling of missing values, removing
duplicates, join keys, the lines of the verdict (`support_line`, `reject_line`, `threshold`),
`judgment`, `value`, `sample_size`, a declaration of the design (`data_scope`, ADR-0064), `expands=True`
on a step, and moving code between cells. A difference of the design itself (its digest differs from
that of the base run) is `outside` too, even when the notebook is the same.

## Execution (non-interactive)

One command runs the notebook from top to bottom:

```bash
# Run from the project directory; the command runs the cells in the plugin env, which supplies
# pandas, matplotlib, numpy and insight_blueprint.
design_io run --id {id}
```

The run executes the cells in file order, so the verdict cell writes
`.insight/notebooks/{id}_verdict.json` and the lineage cell writes `.insight/lineage/{id}.mmd`.
The command prints one JSON object on stdout and appends one run to `.insight/designs/{id}_runs.yaml`.
The skill then reads `{id}_verdict.json` to build journal events. When the notebook stops on an
exception, the traceback is on stderr and names the line; Step 5 of the skill says what to fix and
when.

## verdict → journal events

Map the verdict into `observe` / `evidence` / `question` events appended to
`.insight/designs/{id}_journal.yaml` (never `conclude` — concluding is `/analysis-reflection`):

- `observe` — data characteristics (from the `data_load` and `data_prep` cells).
- `evidence` — each item of `evidence_summary`. `metadata.direction` is the lean against the
  design's `hypothesis_statement`, and only a design of the confirmation form sets it (an
  exploration never does, an old exploration with a hypothesis included):
  - confirmation: `supported`→`supports`, `rejected`→`contradicts`, `inconclusive`→(question)
  - exploration: leave `metadata.direction` out of every evidence event. An exploration has no
    hypothesis for the evidence to lean against; a guess formed along the way is a `hypothesize`
    event of `/analysis-journal`
  - `confidence_level == "ambiguous"` → emit a `question` instead of `evidence`, in both forms.
- `question` — each item of `open_questions`. When `inconclusive`/`ambiguous` above already routed the
  evidence to a question, do not duplicate it — emit one question per distinct point.

Append them with `design_io journal-append --id {id}` (SKILL.md, Step 6): it continues the
event ids from the existing max in the journal (`{id}-E{nn}`) and sets each `created_at`.
