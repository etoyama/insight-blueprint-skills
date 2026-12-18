# insight-blueprint

[![CI](https://github.com/etoyama/insight-blueprint-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/etoyama/insight-blueprint-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-ffdd00?logo=buy-me-a-coffee&logoColor=black)](https://buymeacoffee.com/etoyama)

A **Claude Code skills plugin** for hypothesis-driven EDA. Analysis designs, journals,
reviews, and the data catalog live as YAML under `.insight/`; skills read and write them
directly. Integrity is enforced by an **embedded validation library** (`validate.py`) plus
a pre-write hook — **no server, no daemon, no SQLite**. See
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/PRD.md](docs/PRD.md).

## Quickstart

**Prerequisites:** [Claude Code](https://code.claude.com/docs), [uv](https://docs.astral.sh/uv/),
and Python 3.11+. The skills shell out to `uv run …`, which resolves the Python dependencies
automatically — there is nothing to `pip install`.

1. **Install the plugin.** In Claude Code, register this repo as a marketplace and install:
   ```
   /plugin marketplace add etoyama/insight-blueprint-skills
   /plugin install insight-blueprint@insight-blueprint-marketplace
   ```
2. **Register a data source** in your analysis project. The analysis reads only sources
   registered in the catalog:
   ```
   /catalog-register        # register a CSV file, a database table, ...
   ```
3. **Start the analysis.** Either let `/analysis-auto` walk you through a theme, pausing only at
   genuine decisions:
   ```
   /analysis-auto           # single entry: builds the question tree and investigates it node by node
   ```
   or run the steps yourself:
   ```
   /analysis-framing        # explore your data & frame a direction
   /analysis-design         # turn it into a hypothesis design document
   /analysis-notebook       # generate & run the notebook, record the results to the journal
   /analysis-journal        # record reasoning as you investigate
   /analysis-reflection     # conclude (or branch) the hypothesis
   /report-export           # export the theme's final report to Claude Docs (asks before sending)
   /knowledge-extract       # save reusable, source-scoped knowledge
   ```

There is nothing to launch — skills read and write YAML under `.insight/` in your project
(created on first use). Writes to design documents are validated automatically by a pre-write hook.

## Installation

### Claude Code plugin (recommended)

In Claude Code, add this repository as a plugin marketplace and install from it:

```
/plugin marketplace add etoyama/insight-blueprint-skills
/plugin install insight-blueprint@insight-blueprint-marketplace
```

Here `insight-blueprint` is the plugin name and `insight-blueprint-marketplace` is the
marketplace defined in [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json).
The marketplace installs the latest release tag, not the tip of `main`.

### Local clone (for development)

```bash
git clone https://github.com/etoyama/insight-blueprint-skills.git
claude --plugin-dir ./insight-blueprint-skills
```

`--plugin-dir` loads the plugin for the current session only. Add a shell alias to make it stick:

```bash
alias claude-ib='claude --plugin-dir /path/to/insight-blueprint-skills'
```

### What the plugin brings with it

**You do not need to install anything for the skills to work.** The plugin is
self-contained: its bundled uv environment provides `insight_blueprint` (models,
validation, lineage) and `/analysis-notebook` runs pandas/matplotlib/numpy through that same
environment (`--extra notebook`). See [ADR-0006](docs/adr/0006-plugin-execution-model.md).

See [CHANGELOG.md](CHANGELOG.md) for release notes.

### Upgrading

Read the [CHANGELOG](CHANGELOG.md) entry of every version you skip. Changes that need action
on your side are spelled out there. For example, from 0.17.0 a notebook is a plain Python
script cut into `# %% <name>` cells: the analysis note shows no code for a notebook written
before 0.17.0 until you run `/analysis-notebook` again.

## How it works

- **Skills** (`skills/`) drive the workflow and read/write `.insight/` YAML via small
  server-free helpers (`skills/_shared/design_io.py`, `catalog_io.py`).
- **Validation** is centralized in `src/insight_blueprint/validate.py` (Pydantic schema +
  state-transition guard). A **pre-write hook** (`hooks/validate-design.py`, shipped with the
  plugin via `hooks/hooks.json`) calls
  the same library to block invalid writes to `*_hypothesis.yaml` and `*_tree.yaml`.
- **Lineage** (`src/insight_blueprint/lineage/`) records DataFrame transformations and
  exports Mermaid diagrams.
- **Runs**: `design_io run` (`skills/_shared/design_run.py`) runs a notebook, checks its
  invariants, and alone writes the record of the runs (`.insight/designs/*_runs.yaml`); the
  pre-write hook blocks writing that record by hand.

## Skills

- `/rq-problematization` — Generate impactful research questions by problematizing prior-research assumptions (upstream of framing)
- `/analysis-framing` — Explore available data and existing analyses to frame a direction
- `/analysis-design` — Guided creation of hypothesis design documents
- `/analysis-review` — Produce a structured review of a design and record it as a review batch
- `/analysis-notebook` — Generate a plain Python notebook (seven `# %% <name>` cells) from the design's methodology, run it with `design_io run`, and record results to the journal. Each run checks the numbers against invariants (the verdict, the code, the steps of the lineage, what the design declares in `data_scope`, and the value computed again from its material). The agent fixes three kinds of code bug on its own and reruns; any other break is left for you to read at the check of the computation
- `/analysis-journal` — Record reasoning steps during analysis (observations, evidence, decisions, questions)
- `/analysis-reflection` — Structured reflection to draw conclusions or branch hypotheses
- `/report-export` — Export the final report of a theme to Claude Docs as a new Doc, after you approve the files to send. Before it asks, it scans them and lists what may be a credential or personal data, and groups measured on fewer than 5 observations, beside the approval; it changes nothing and sends only if you approve. `tree_io report` writes the report from the question tree; when it cannot (no tree, no answer to the root question, or a violation of the tree check), nothing is sent (needs the host's Claude Docs connector; without it nothing is sent)
- `/tree-upload` — Upload the HTML view of a theme's question tree, with the analysis note of every design under it in the same file, to the host's Artifact as a new page, after you approve the file to send. Before it asks, it scans the file and lists what may be a credential or personal data, and groups measured on fewer than 5 observations, beside the approval; it changes nothing and sends only if you approve (needs the host's Artifact feature; without it, or when the page is over the 16MB limit, nothing is sent)
- `/analysis-revision` — Guided revision workflow for addressing review comments
- `/catalog-register` — Step-by-step data source registration
- `/knowledge-extract` — Extract reusable, source-scoped domain knowledge from a concluded analysis
- `/data-lineage` — Track data transformations and export lineage diagrams (Mermaid)
- `/premortem` — Report-only pre-flight cost/risk evaluation of designs before expensive data access
- `/analysis-auto` — Guided autopilot and single entry: walks the theme's question tree node by node, pausing only at genuine decisions

Skills support both English and Japanese trigger phrases.

## Analysis Workflow

```
/rq-problematization (problematize assumptions → research questions)  ← optional upstream
    ↓ (RQ Brief)
/analysis-framing (explore data, frame direction)
    ↓
/analysis-design (create hypothesis)
    ↓ ↘ /analysis-review (review the design) → /analysis-revision (address comments)
    ↓ ↘ /premortem (optional: cost/risk report before expensive data access)
/analysis-notebook (generate & run a `# %%` notebook from the methodology → record results)
    ↓ ↘ /data-lineage (optional: track transformations, export Mermaid)
/analysis-journal (record reasoning during analysis)
    ↓
/analysis-reflection (reflect → conclude or branch)
    ↓ ↗ back to /analysis-framing (new direction needed)
/report-export (the theme is ready to report → export its final report to Claude Docs; asks before sending)
    ↓
/knowledge-extract (save reusable, source-scoped knowledge)
```

Skills are **invoked explicitly** (`/command`) by default and the flow is **interactive**. The
actual analysis is run by `/analysis-notebook`, which generates a plain Python notebook cut into
`# %% <name>` cells from the design's `methodology`, executes it, and records the results to the journal
(in the plugin env, with `--extra notebook` for the runtime deps).

**Guided autopilot.** `/analysis-auto` is the single entry: give it a theme and it builds the
theme's question tree, then investigates the tree one node per round, resuming where the tree
stands on the next run. It auto-advances the low-friction steps and **pauses only at genuine
decisions**: the root question and its aim, the node to investigate first, confirming the
hypothesis, registering a data source, a `HARD_BLOCK`/`HIGH` premortem, a notebook that would
need out-of-allowlist packages or external communication beyond the declared source, the
conclusion, and the tree decision (deepen, return or close) that ends each round. When the
walk stops, it names `/report-export` for the theme's final report and leaves it to you to start
once you judge the theme ready to report. `/report-export` lists the files it would send to
Claude Docs, with what a scan of them finds, and waits for your approval; nothing leaves your machine without it. It is
opt-in and still interactive — not an unattended pipeline. The individual
skills stay explicit everywhere else. See
[ADR-0005](docs/adr/0005-selective-autonomous-chaining.md).

`/catalog-register` sits upstream (register a data source before you frame against it);
`/knowledge-extract` sits downstream (harvest what a concluded analysis taught you about that source).

Each design has an `analysis_intent` field (`exploratory`, `confirmatory`, or `mixed`).
The Insight Journal (`.insight/designs/{id}_journal.yaml`) tracks your reasoning with event
types mapped to the Narrative Scaffolding framework (Huang+ IUI 2026).

## Designs, status & review

There is no web UI — everything is skill-driven over `.insight/` YAML:

- **Status transitions** are performed by the skills, not by hand. `/analysis-reflection`
  proposes the terminal transition (e.g. `analyzing → supported`) and runs it via
  `design_io transition`; the pre-write hook enforces the allowed transitions.
- **Review** is a producer/consumer pair (no dashboard): `/analysis-review` critiques a
  design and records a review batch under `.insight/designs/{id}_reviews.yaml` (via
  `design_io review-batch`), setting the design to `revision_requested` or `analyzing`.
  `/analysis-revision` then consumes a `revision_requested` batch, walking you through each
  comment — tracking per-comment progress in `.insight/designs/{id}_revision.yaml` — and
  re-submitting for review.

## Capturing knowledge (`/knowledge-extract`)

When an analysis concludes, `/knowledge-extract` reads its journal/reflection/review and
proposes **source-scoped** knowledge entries (a caution, a definition, a methodology note),
which — after you confirm — are persisted to the catalog:

```bash
echo '{"entries": [
  {"key": "pop-null-pre-2019", "title": "population null before 2019",
   "content": "population is null before 2019; start time series at 2019.",
   "category": "caution", "importance": "high", "affects_columns": ["population"]}
]}' | catalog_io add-knowledge --id <source_id>
```

`category` is an open string (conventional values: `methodology` / `caution` / `definition` /
`context`). Analytical conclusions stay in the reflection, not the catalog.

## Pre-flight Risk Evaluation (`/premortem`)

`/premortem` evaluates designs for cost/risk before expensive data access and prints a risk
report (`HARD_BLOCK` / `HIGH` / `MEDIUM` / `LOW` / `SKIP`). It is **report-only** — it issues
no tokens and writes nothing; it advises. It exits non-zero when any design is
`HARD_BLOCK`/`HIGH`, so you can gate a script on it if you want.

## Development

Requires **Python 3.11+** and **uv**.

```bash
git clone https://github.com/etoyama/insight-blueprint-skills.git
cd insight-blueprint-skills
uv sync --all-extras

# Run lint + typecheck + test
uv run poe all
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup, code style, and PRs.
Contributor/architecture docs: [CLAUDE.md](CLAUDE.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md),
[docs/PRD.md](docs/PRD.md).

### Tech Stack

| Tool | Purpose |
|------|---------|
| **uv** | Package management |
| **ruff** | Linting and formatting |
| **ty** | Type checking |
| **pytest** | Testing |

## Support

If you find this project useful, consider buying me a coffee.

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-ffdd00?logo=buy-me-a-coffee&logoColor=black)](https://buymeacoffee.com/etoyama)

## License

MIT
