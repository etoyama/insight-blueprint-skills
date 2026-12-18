# ARCHITECTURE: insight-blueprint-skills

本書は軽量版（target state）アーキテクチャの**正本**。CLAUDE.md は要約とポインタのみを置く。
プロダクト要件は [PRD.md](PRD.md)、個別決定は [docs/adr/](adr/) を参照。

**移行状況**: MCPサーバ / WebUI / SQLite は E1–E4 で除去済み
（[ADR-0001](adr/0001-drop-mcp-server-embed-validation.md)）。本書は現行アーキテクチャを表す。
E5 で解体計画は完結: premortem 自立化（E5a, report-only 化）/ knowledge 抽出強化（E5b,
Claude-native + source-scoped）/ catalog 柔軟化（E5c, open string taxonomy, [ADR-0004](adr/0004-open-string-catalog-taxonomy.md)）。

## 不変条件（invariants）

- **No daemon / No MCP server / No SQLite**。plugin は常駐プロセス・MCP サーバ・SQLite を同梱しない。ホストが持つコネクタは、無くても核が動く任意の機能に限って使ってよい。
  核は PRD の「守る核」とその検証を指す。コネクタを使う skill は、無い環境では何もせずに案内して終わる
  （[ADR-0015](adr/0015-host-connectors-for-optional-features.md)）。
- plugin の命令がデータソースに問い合わせるのは **`design_io probe` だけ**。読み取り専用で開き、返すのは行数と列ごとの集計に限る。`connection` は命令のプロセスの中だけで読み、出力・エラーの文・記録に載せない。ほかの命令と skill は問い合わせを走らせない（[ADR-0094](adr/0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md)）。
- 検証はプロセスではなく**ライブラリ**として埋め込む（SQLite と同じ転換）。
- 分析設計の整合性の**正本は `validate.py` の1箇所**。hook と skill の双方が再利用する。
- リリースは **tag 駆動**。marketplace は `v*` タグの commit を配り、`ci.yml` はタグの push で `check_tag_version` を回してタグと版の一致を確かめる。main へのマージはリリースではない（[ADR-0047](adr/0047-stop-publishing-to-pypi.md)）。

## 構成（E1–E4 完了後）

full（MCP server / WebUI / SQLite）は撤去済み。現行は軽量版のみ。

```mermaid
flowchart LR
    subgraph REMOVED["撤去済み（E1–E4）"]
        mcp["MCP server (FastMCP)"]
        web["WebUI / REST (FastAPI+React)"]
        sql["SQLite (FTS5)"]
    end
    subgraph LIGHT["現行: lightweight"]
        skills["Skill layer (skills/ + _shared/io)"]
        validate["Validation library (validate.py)"]
        hook["pre-write hook"]
        yaml["Skill-managed YAML (.insight/)"]
        notebook["notebook (# %% cells) + lineage"]
    end
    REMOVED -.->|削除| LIGHT
```

## コンテキストマップ

コンテキスト: 仮説駆動の分析（[docs/UBIQUITOUS_LANGUAGE.md](UBIQUITOUS_LANGUAGE.md)）。
境界づけられたコンテキストは1つで、まだ分けていない。分ける基準は UBIQUITOUS_LANGUAGE の「コンテキストを分けるとき」に従う。

## コンポーネントと責務

```mermaid
flowchart TD
    user["分析者"]
    cc["Claude Code"]
    subgraph plugin["insight-blueprint-skills（plugin）"]
        skills["Skill layer（skills/）<br/>分析能力・拡張点"]
        validate["validate.py<br/>純関数検証（単一正本）"]
        hook["pre-write hook<br/>hooks/validate-design.py（plugin 同梱）"]
        notebook["notebook + lineage<br/>notebook 契約・加工透明性"]
    end
    yaml["(.insight/) designs / journals / themes / catalog / knowledge — YAML"]

    user --> cc --> skills
    skills -->|read/write| yaml
    cc -->|Write/Edit/MultiEdit| hook
    hook -->|検証| validate
    hook -->|"対象: *_hypothesis.yaml、*_tree.yaml、*_journal.yaml の印、*_check.yaml、*_runs.yaml"| yaml
    skills --> notebook
```

- **Skill layer（`skills/`）** — すべての分析能力。拡張点。skill の一覧は [README の Skills](../README.md#skills) が正本。分析設計・journal・catalog 等の YAML を直接 read/write する。
- **Validation library（`src/insight_blueprint/validate.py`）** — I/O を持たない純関数。
  Pydantic スキーマ検証（`AnalysisDesign`。`DesignStatus`、空でない `Methodology.method`、両方そろった `DecisionContext` など）+
  状態遷移ガード（`VALID_TRANSITIONS`。例: `analyzing → supported` は許し、`analyzing → revision_requested` は拒む。結果を見た後のレビューで `in_review` へ戻すのは任意（[ADR-0029](adr/0029-analyzing-reaches-conclusion-directly.md)）。terminal status からはどこへも遷移しない）。分析設計の整合性の単一正本。
  遷移は分析設計の形（`DesignForm`。分析の意図と項目から導き、保存しない）を受け取る。結論の状態は形で決まり、探索は `explored` で、検証と旧形式の探索は `supported`・`rejected`・`inconclusive` で終わる。それより前の遷移は形で変わらない（`valid_targets`。[ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md)）。
  検査は2段ある。読むときの検査（`validate_schema`。hook もこれを使う）は、保存済みの旧形式の探索と `mixed` を通す。
  作るときの検査（新しく作るときは `validate_creation` を `design_io create` が、書き換えるときは `validate_update` を `design_io update` が呼ぶ。`validate_update` は遷移も確かめる）は、旧形式の探索と `mixed` を新しく作ることを拒む（[ADR-0049](adr/0049-legacy-exploration-stays-readable-and-is-marked.md)）。
  `validate_update` は分析を始めた分析設計の固定も確かめる（[ADR-0053](adr/0053-a-started-confirmation-keeps-its-hypothesis-criterion-and-intent.md)）。分析を始めたかは `analysis_started` が答える。分析の印（`analysis_started_at`）があるか、状態が `analyzing` か terminal status なら、分析を始めている。印は初めて `analyzing` か terminal status に入る書き込みで `design_io` が付ける。印を消す書き込みと変える書き込みは通らない。印の無い保存済みの分析設計が、印を持たずに `analyzing` から `in_review` へ戻る書き込みも通らない（結論へ進む書き込みは通る）。
  分析を始めた検証・旧形式の探索・`mixed` は、検証仮説と、primary の指標の組（`target` と `comparison`。足す・消す・`tier` の変更を含む）と、意図を変えない。分析を始めた探索は、意図と形を変えない。背景とほかの項目は直せる。
  分析を始めていない検証・旧形式の探索・`mixed` が `analyzing` か `supported`・`rejected` に入る書き込みは、primary の指標があり、どの primary の指標も `comparison` が空でないときだけ通る。基準が無くても `inconclusive` には入れる（分析をせずに閉じる道）。
  `design_io` 経由で書く skill も、書く前に Python 側で同じ検証を通す。tool の書き込み（hook）と
  helper の書き込み（`design_io`）の両方で、読むときの検査が効く。書き換えるときの検査（`validate_update`）は、hook もディスク上の記録が読めるときに行う。読めないときも、生の記録が分析を始めていれば、固定の項目だけを `validate_repair` が確かめる（ADR-0053 の9）。新しく作るときの検査（`validate_creation`）は `design_io` だけが行う。
  論点ツリーの形も同じ場所で検証する（`validate_tree`。[ADR-0024](adr/0024-question-tree-yaml-and-generated-html.md)）。
  主題がちょうど1つあること、論点の親が同じツリーにあって循環しないこと、主題の版が1から1ずつ増えること、論点ツリーの決定が指す論点がツリーにあることを確かめ、モデルに無い項目を拒む。
  書き込む前の正本があれば、主題の版が減っていないことと、今の版より前の版が変わっていないことも確かめる。論点ツリーの決定と現時点の答えは足すことだけができる。
  現時点の答えの引用先が実在するか、文の数が引用先の本文にあるかは、ここでは確かめない。journal を読む必要があるので、ツリーの検査（`tree_check`。[ADR-0025](adr/0025-cited-answers-checked-after-writing.md)）が確かめる。
  現時点の答えは `tree_io answer` で書く。`tree_io answer` は書く前にツリーの検査を呼び、違反があれば何も書かない。
  `tree_io answer --dry-run`（下書きの検査、`check_draft`）は、同じ入力を同じ関数で検査し、論点ツリーを書かない。違反は、書こうとして拒まれるときと同じものが出る。違反が0件のときだけ、書くことになる論点のうち文が変わる論点ごとの文の変化（`StatementChange`）を返す。文の変化は保存せず、`tree_changes` が候補の論点ツリーから導く。分析者に書く前に見せる答えの下書きの文は、この出力からだけ取る（[ADR-0073](adr/0073-a-checked-draft-may-be-shown-before-it-is-written.md)、[ADR-0075](adr/0075-answer-dry-run-checks-without-writing-and-gives-what-is-shown.md)）。
  答えの文は分析者の見立ての印（`analyst_view`）を持てる。印のある文も同じ検査を受け、書いた答えの印は後から変えられない（[ADR-0068](adr/0068-an-answer-statement-may-be-the-analysts-view.md)）。
  主題の「これまでわかっていること」の文は強さの印（`strength`。言える `stated`、示唆まで `suggested`）を持てる。論点の答えの文と、ほかの種類の文が印を持つ論点ツリーは、型が拒む。印の無い文は印の無いまま読む。「言える」の文が引用する、仮説を判定する分析設計は、状態が `supported` か `rejected` でなければならず、破る答えはツリーの検査が拒む（`stated-without-verdict`）。規則は `tree_check.designs_without_verdict` の1か所にある。強さだけが変わる文も新しい振り返りの回として書く。文の変化は、強さの変化を `changed` に、前の回より弱まった文を `weakened` に返す。答えの変化は、強さだけが変わった文を `reworded` に数える（[ADR-0079](adr/0079-an-answer-statement-holds-the-strength-the-analyst-chose.md)）。
  論点ツリーの決定は `tree_io decide` で書く。決定が理由の根拠にした出来事を引用していれば、書く前にツリーの検査を呼び、違反があれば何も書かない。引用を持たない決定は検査しない（[ADR-0058](adr/0058-a-tree-decision-may-cite-the-events-behind-its-reason.md)）。
  進捗は項目に無いので、保存できない。結んだ分析設計の状態から進捗を導く規則は `QuestionTree.progress` にあり、ページ・`tree_io progress`・レポートがこれを呼ぶ。ファイルを読んで渡すのは `tree_read` で、CLI は `tree_io progress` である。
  答えの変化、上の論点での引用、引用していない下の結果も項目に無く、保存しない。`tree_changes` が論点ツリーだけから導き、`tree_io render` の表示に出す。同じ値を `tree_io changes` が JSON で返す（[ADR-0056](adr/0056-answer-changes-are-derived-from-cites-and-shown-on-both-cards.md)）。
  引用していない下の結果は前の回の一覧にもあったか（`shown_before`）も持つ。`tree_io changes --with-answers` は、標準入力の答えを書いた後の論点ツリーとして同じ値を導き、何も書かない（[ADR-0069](adr/0069-evidence-is-recommended-and-results-shown-before-are-folded.md)）。
  計算の点検の記録（`.insight/designs/{id}_check.yaml`）は `design_io check` だけが書く。指標・図・cell の並びは、命令が書くときに分析設計・verdict・notebook を照らして決める。標準入力では、ほかの項目と、読み手が読んだ verdict・分析設計・notebook の名前（`verdict_digest`・`design_digest`・`notebook_digest`）を受け取り、書くときのものと違えば断る。点検が済んでいるかは項目に無く、保存しない。`design_check.check_reading` が、記録が覚えた verdict・分析設計・notebook と、いまのものを比べて導き、`design_io checked` が同じ値を JSON で返す。分析設計の状態も journal も書かない（[ADR-0070](adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)）。
  設計の事前確認の記録（`.insight/designs/{id}_precheck.yaml`）は `design_io probe` と `design_io self-check` だけが書く。`design_io probe` は分析設計の id だけを受け取り、標準入力を読まない。分析設計の `source_ids` のデータソースを1つずつ `source_probe.probe_source` に渡し、返った行数と列の集計、または流さなかった理由を、`design_precheck.record_probe` が記録に書いて同じ内容を JSON で返す。`connection` を読むのは `source_probe` だけで、ドライバの例外の文は捨てる。catalog に書かれたパスは、リンクをたどった先が分析のリポジトリの中にあるときだけ読み、外のファイルは環境変数が指すときだけ読む。隠しファイルと、CSV の名前でないファイルは読まない（[ADR-0096](adr/0096-the-data-probe-reads-local-sources-with-duckdb-as-a-dependency-of-the-plugin.md)）。BigQuery のデータソースは、`config.yaml` の `probe.bigquery_projects` に分析者が書いた project のものだけを読む（一覧に無ければ `bq` を呼ばず、理由 `project_not_listed` を残す）。読むときは分析者の環境の `bq` で、全部の列の集計を1つの問い合わせにまとめ、dry run の読む量（見積もり）が `config.yaml` の `probe.max_bytes_processed` より下のときだけ流す。流すときは同じ値を `--maximum_bytes_billed` にも渡す。上限が無ければ0とみなし、流さない。上限以上なら見積もりと上限を、見積もりを取れなければ理由だけを記録に残す。読み取りには時間の上限があり、手元のデータソースは1つあたり300秒で読み取りを止め、BigQuery の本番の問い合わせは900秒で `bq` を待つのをやめ（job は BigQuery の側で `--maximum_bytes_billed` の上限まで走りうる）、理由 `timed_out` を残す。上限は設定で変えられない（[ADR-0098](adr/0098-the-data-probe-reads-bigquery-through-the-analysts-bq-below-a-limit-of-bytes.md)）。データソースを読む間は `.insight/` の書き込みロックを持たず、書く前に分析設計を読み直す。分析を始めた分析設計には書かない（[ADR-0094](adr/0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md)）。流し直すとデータの確かめだけを置き換え、自己点検と直しは残す。
  実行の記録（`.insight/designs/{id}_runs.yaml`）は `design_io run` と `design_io run-again` だけが書く。命令は分析設計の id だけを受け取り、標準入力を読まない。分析設計の `data_scope` を一時フォルダの `declared.json` に書き、環境変数 `INSIGHT_RUN_DIR` でその場所を渡して、notebook をサブプロセスで走らせる（`uv run --project <plugin> --extra notebook`。notebook が import する名前のうち `rules/package_allowlist.yaml` にあるものの pip 名を `--with` で足す）。notebook の締めの呼び出しは同じフォルダの `capture.json` に段の記録と層 C の結果を返す（`insight_blueprint.lineage.channel`）。実行が終わると、`invariants.evaluate` と `scan.scan_run` を呼び、実行を1件足す。走らせた notebook・書かれた verdict・宣言を読んだ分析設計の名前（digest）、結果、主指標の値を持ち、前の実行は書き換えない。破れが最初に出て、verdict を書いた実行（直す前の実行）の notebook の本文は `{id}_runs_base.py` に写し、後の実行はそれと今の本文を比べて差分の種類を決める。写しの digest が記録と合わなければ、差分は直してよい種類の外と読む。notebook を走らせる間は `.insight/` の書き込みロックを持たない。データソースには問い合わせず、`connection` を読まない（[ADR-0100](adr/0100-the-run-command-alone-writes-the-record-of-the-runs.md)）。
  `design_io run-again` は、分析設計の `source_ids` が全部カタログの CSV か DuckDB で、分析のリポジトリの中のファイルを指す（DuckDB を環境変数 `database_path_env` で指すときは、分析者が指すファイルなのでリポジトリの外でもよい）（`source_probe.is_local_source`。データの確かめと同じ判定）ときだけ、同じ道で notebook をもう1回走らせ、実行を1件足す。今のファイルの verdict と走らせ直した後の verdict を比べた結果を、その実行の層 D の結果にする。最新の実行が読める verdict を書いて今のファイルを指し、走らせ直した実行でないときだけ走らせる。走らせないときは記録を変えず、理由（`not_run_because`。`design_io run` なら止まる場合も `refused`）を終了コード0で出す。`design_io run` の実行は層 D を、手元の分析なら「まだ走らせ直していない」（`not_run_again_yet`）、ほかは「走らせ直さない」（`source_not_local`）と記録する。計算の点検の最初の段がこの命令を呼ぶ（[ADR-0104](adr/0104-the-check-runs-a-notebook-of-local-sources-again-first.md)）。
  `design_io self-check` は、標準入力で5つの観点ごとの結果（`agrees`・`fixed`・`not_checkable`）と、直した観点の文と直し（分析設計の欄と新しい値の対応）を受け取る。直しを `design_io update` と同じ検証に通して分析設計に書き、直す前と後の値を分析設計から読んで、欄ごとに同じ記録に書く。前と後の値、範囲を変えた印は標準入力で受け取らない。前の自己点検の直しは消さずに、観点ごとに足す。データの確かめの記録が無いとき、記録のデータソースが分析設計の今の `source_ids` と違うとき、分析を始めた分析設計には書かない。済んだか・古いか（`state`）と範囲を変えた印（`scope_changed`）は保存しない。`design_precheck.precheck_reading` が、記録と今の分析設計から導く。古いと読むのは、記録のデータソースが分析設計の今の `source_ids` と違うとき（自己点検が無くても古いと読み、先にデータの確かめが要る）、分析設計の `source_ids`・`data_scope`・`metrics`・`methodology` のどれかが自己点検の後に変わったとき、自己点検の後にデータの確かめを流し直したときである。読めない記録は記録が無いと読み、`design_io probe` が置き換える（[ADR-0095](adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md)）。
- **pre-write hook（`hooks/validate-design.py`, plugin 同梱 `hooks/hooks.json`）** —
  `.insight/designs/*_hypothesis.yaml` と `.insight/themes/*_tree.yaml` への Write/Edit/MultiEdit を plugin の uv 環境で `validate.py`
  にかけ、違反を `exit 2` でブロックする I/O 殻。論点ツリーでは、ファイル名のテーマと中身の `theme_id` が同じことも確かめる。
  分析設計の status を変える書き込みは、横の journal を読み、止めた分析設計と分析者の確認を待つ分析設計については `design_io` と同じく断る（#293）。
  この回の案（`.insight/themes/*_proposal.yaml`）も、`RoundProposal` の形とファイル名のテーマを確かめる（#367）。
  守るファイルかどうかは、`..` をたたんだパスとリンクの先のパスを、大文字と小文字を区別せずに照らして決める（#316）。
  `.insight/designs/*_journal.yaml` では、分析者への確認・答え・止めた理由・まだ使わない理由・任された判断の印を持つ出来事が変わらないことだけを確かめる。印は `design_io` の命令が Python から書き、hook を通らない（[ADR-0067](adr/0067-the-hook-keeps-the-journal-marks-of-design-io.md)）。
  `.insight/themes/*_tree.yaml` では、答えの文と論点ツリーの決定が持つ任された判断の印（`delegated`）が、書き込みの前と後で同じことも確かめる。印は `tree_io confirm` と `tree_io decide` だけが書く。この回の案（`*_proposal.yaml`）は印を持てない。印が指す判断が任せた記録にあるかは、ツリーの検査（`tree_check --theme`）が照らす（[ADR-0086](adr/0086-delegation-and-reasons-are-kept-in-one-file-per-theme.md)、[epic-39](design/epic-39-keep-going-when-delegated.md)）。
  `.insight/themes/*_delegation.yaml`（任せた記録）への Write/Edit/MultiEdit も、中身を読まずにすべて止める。記録は `tree_io delegate`・`tree_io end-delegation`・`tree_io judge` だけが Python から書く（[ADR-0086](adr/0086-delegation-and-reasons-are-kept-in-one-file-per-theme.md)）。
  `.insight/designs/*_check.yaml`（計算の点検の記録）への Write/Edit/MultiEdit は、中身を読まずにすべて止める。記録は `design_io check` だけが Python から書く（[ADR-0070](adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)）。利用者の install 先プロジェクトでも効く
  `.insight/designs/*_precheck.yaml`（設計の事前確認の記録）への Write/Edit/MultiEdit も、中身を読まずにすべて止める。記録は `design_io probe` と `design_io self-check` だけが Python から書く（[ADR-0094](adr/0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md)）。
  `.insight/designs/*_runs.yaml`（実行の記録）への Write/Edit/MultiEdit も、中身を読まずにすべて止める。記録は `design_io run` と `design_io run-again` だけが Python から書く。Bash からの書き込みは hook に届かないので止めない。守りの主は、記録が持つ notebook・verdict・分析設計の digest の組である（[ADR-0100](adr/0100-the-run-command-alone-writes-the-record-of-the-runs.md)）。
  （この repo の `.claude/settings.json` は dev 用に同スクリプトを配線）。
- **Skill-managed YAML（`.insight/`）** — designs / journals / themes / catalog / knowledge。skill が直接管理する。
  論点ツリー（`themes/{theme_id}_tree.yaml`）は `tree_io` を通して書く。
  表示（`themes/{theme_id}_tree.html`）は `tree_io render` が正本から作る生成物で、手では書かない。script を持たず、外部を読まない。
- **notebook + lineage（`src/insight_blueprint/lineage/`）** — 分析 notebook は同梱テンプレートでなく、
  **`/analysis-notebook` skill が分析設計の `methodology` から、`# %% <名前>` で区切る7つの cell の契約に沿って生成し、実行の命令 `design_io run` で1段で実行**する
  （`skills/analysis-notebook/references/notebook-contract.md`、[ADR-0045](adr/0045-notebook-is-plain-python-with-percent-cells.md)）。
  `design_io run`（`skills/_shared/design_run.py`）は notebook を `uv run` で走らせ、実行のたびに数の不変条件（層 A〜E）を確かめ、
  実行の記録 `designs/{id}_runs.yaml` に1件足す。実行の記録を書くのは `design_io run` と `design_io run-again` だけで、手書きは pre-write hook が止める（[ADR-0100](adr/0100-the-run-command-alone-writes-the-record-of-the-runs.md)）。`lineage`（`tracked_pipe` / Mermaid export）は
  plugin の env の中で動き（`--extra notebook`）、notebook 内の加工を追跡・可視化する。

### Skill invocation model

**既定は明示・対話型**: 全 skill は frontmatter で `disable-model-invocation: true`（明示 `/command` 起動）
であり、各ステップはユーザーが明示的に起動する。無人バッチ実行は batch-analysis の役割で E3.5 で意図的に撤去された。

**selective autonomy（`/analysis-auto`）**: driver スキル `/analysis-auto` を起動したときに限り、Claude が
既存 skill を順に駆動し、**本物の判断（KEEP ゲート）でだけ停止**する guided autopilot になる。invocation フラグは
大域変更しない（自律性はこの run に限定）。`/analysis-auto` は分析者の入口で、テーマを受けて論点ツリーを作り、
論点ツリーの決定が指す1つ以上の論点を、1回の巡回で調べる（[ADR-0026](adr/0026-analysis-auto-walks-the-question-tree.md)、[ADR-0061](adr/0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md)）。再開する所は `tree_io position` が正本から導く。

KEEP ゲートは次のとおり。

- 着手: 論点ツリーの無いテーマの `design_id` を渡されたときに、ツリーを作るかどうか / `theme_id`・主題・到達点 /
  第一階層の論点と最初に調べる論点 / 主題の版を上げるかどうか。
- 分析設計の4ビート: ① 分析の意図と、探索の問いか検証仮説 / ② 手法・指標（検証では primary の指標の `comparison` に判定の基準）・explanatory の因果役割 /
  ③ データ取得プラン（SQL クエリ or データソースの id + columns + filter, premortem の前。パスは見せない、[ADR-0022](adr/0022-connection-reaches-only-the-notebook.md)） / ④ chart 仕様。
- 実行: データソース登録 / premortem `HARD_BLOCK`・`HIGH` / notebook の非 allowlist・宣言 source 以外の外部通信 / 結論。
- 巡回の終わり: 論点ツリーの決定（深める・親に戻る・区切る、次に調べる論点、理由と、その根拠にした出来事）と、人に聞いてきた答え。主題そのものを見直すと選んだときは、`/analysis-framing` の主題の版を上げる手順を通ってから、同じ場面で決定を聞き直す。
- 外部へ送る前: アップロードで送るファイルの承認（`/tree-upload` が聞く）。`/tree-upload` が送るのは分析ノートを含む論点ツリーの HTML の1ファイルで、承認の文にページに載る中身を書く。Artifact の上限（16MB）を超えるときは、承認を聞く前に止めて何も送らない（[ADR-0037](adr/0037-tree-upload-sends-the-design-notes.md)）。

巡回はレポートを書かない。巡回が止まったら、テーマのレポートを export する skill として `/report-export` の名前を挙げるだけで、始めない
（[ADR-0040](adr/0040-report-export-sends-the-report-to-claude-docs.md)）。
notebook の auto 実行は premortem 通過 + allowlist + 宣言 source 限定のときのみ。詳細は
[ADR-0005](adr/0005-selective-autonomous-chaining.md)（selective autonomy）と
[ADR-0007](adr/0007-upstream-judgment-gates.md)（上流の判断ゲートを design ビートに分割 + data-extraction 新設）。
**「auto mode」は無人ではなく guided autopilot**（対話型・オプトイン）である。

**外部へ送る前の KEEP ゲート**: skill が `.insight/` の中身を外部へ送るときは、送るファイルを列挙して KEEP ゲートで承認を待つ。承認を聞く前に、送るファイルを走査し、認証情報と個人情報の候補と人数の少ない群を承認と同じ画面に並べる。走査は送るものを書き換えず、送るのを止めない。
`/analysis-auto` の中でも自動にしない。承認は1回の実行に限り、覚えない
（[ADR-0016](adr/0016-approval-before-external-send.md)）。今これに当たる skill は `/report-export` と `/tree-upload` である。

## ディレクトリ構成（開発時 vs plugin 利用時）

この plugin は **コードの在処**（plugin 本体）と **データの在処**（利用者の分析成果物 `.insight/`）を
分離する。開発リポジトリでは両者が**同一ツリーに同居**するため混同しやすい。実際、install 先で
動かない不具合（Epic 09）はこの2役割の混同が根本原因だった（cwd 前提・repo レイアウト前提のコマンドが
「コード置き場＝データ置き場」を暗黙に仮定していた）。以下で2つの視点を明確に分ける。
実行時のパス解決の詳細は [ADR-0006](adr/0006-plugin-execution-model.md)。

### 1. 開発リポジトリ上の構成（このリポジトリ）

開発時は **cwd = リポジトリルート** で、plugin コードと自分の分析データ（`.insight/`）が
**同じツリーに同居**する。これが「開発では動くのに install 先で動かない」錯覚を生む。

```
insight-blueprint-skills/          ← リポジトリルート（＝ plugin 配布物の中身）
├── .claude-plugin/                # plugin マニフェスト（plugin.json / marketplace.json）
├── bin/                           # plugin 有効時に PATH に載る: design_io / catalog_io / tree_io / premortem / tree_check ラッパー
│                                  #   + _prelude.sh（5本が読み込む共通部分。実行ビットを付けないので、コマンドにはならない）
├── hooks/                         # plugin 同梱 hook: hooks.json + validate-design.py
├── skills/                        # 全 skill + _shared/（design_io.py / design_journal.py / catalog_io.py / tree_io.py / tree_round.py / tree_write.py / tree_read.py / tree_report.py / tree_changes.py / tree_render.py / tree_render_cards.py / tree_render_parts.py / tree_render_derived.py / tree_render_stage.py / tree_render_handover.py / handover.py / handover_words.py / precheck_words.py / tree_words.py / theme_report.py / tree_check.py / design_check.py / design_precheck.py / source_probe.py / ids.py / config_loader.py / models.py）+ premortem/
├── src/insight_blueprint/         # plugin の env の中でだけ使うライブラリ（配布名 insight-blueprint-lineage）: models/（analysis_stage.py を含む） · validate.py · lineage/
├── tests/  docs/  scripts/
├── pyproject.toml · uv.lock       # ← この uv プロジェクトが「plugin の実行環境」を供給する
├── .claude/                       # dev 専用: settings.json が hook をローカル配線（配布されない）
└── .insight/                      # dev 専用のサンプル作業データ（config.yaml + rules/。このリポジトリ自身の分析ワークスペース）
```

- **配布物** = リポジトリツリーそのもの。install 時これが `${CLAUDE_PLUGIN_ROOT}` に展開される。
- **dev 専用**（配布物ではない）: `.claude/`（ローカル hook 配線）と リポジトリ直下の `.insight/`。
  後者はこのリポジトリを「1人の利用者プロジェクト」として使うときの作業データで、利用者の `.insight/` とは無関係。
- したがって dev では `${CLAUDE_PLUGIN_ROOT}`（コード）と `${CLAUDE_PROJECT_DIR}`（データ）が
  **たまたま同じ**（どちらもリポジトリルート）。install 先ではこれが分離する（下記）。

### 2. plugin 利用者視点の構成

`/plugin marketplace add … && /plugin install …` で導入すると、2つのルートが**物理的に分離**する。

| ルート | 変数 | 実体 | 誰が触る |
|---|---|---|---|
| plugin コード | `${CLAUDE_PLUGIN_ROOT}` | Claude Code の plugin キャッシュ（例 `~/.claude/plugins/cache/…/insight-blueprint-skills/`） | 触らない（読み取り専用の配布物） |
| 利用者データ | `${CLAUDE_PROJECT_DIR}/.insight/` | **自分のプロジェクト直下** | 分析成果物すべてがここに出る |

利用者の分析成果物は**すべて自分のプロジェクトの `.insight/`** に出力される（plugin 側には一切書かない）:

```
<あなたのプロジェクト>/.insight/          ← ${CLAUDE_PROJECT_DIR}/.insight
├── config.yaml                     # 任意: premortem 閾値、データの確かめの上限など（無ければ既定値）
├── rules/
│   └── package_allowlist.yaml      # 任意: 既定の許可リストに足して notebook が使ってよいパッケージ（下記†）
├── designs/
│   ├── {id}_hypothesis.yaml        # design_io create/update（pre-write hook が検証）
│   ├── {id}_journal.yaml           # journal イベント（pre-write hook が印だけ検証）
│   ├── {id}_reviews.yaml           # review バッチ
│   ├── {id}_check.yaml             # 計算の点検の記録。design_io check だけが書く（pre-write hook が手の書き込みを止める）
│   ├── {id}_precheck.yaml          # 設計の事前確認の記録。design_io probe と design_io self-check だけが書く（pre-write hook が手の書き込みを止める）
│   ├── {id}_runs.yaml              # 実行の記録。design_io run と run-again だけが実行を1件ずつ足す（pre-write hook が手の書き込みを止める）
│   ├── {id}_runs_base.py           # 直す前の実行の notebook の写し。design_io run が書く（data_load の cell を含むので、notebook と同じ扱い）
│   └── {id}_revision.yaml          # /analysis-revision の修正追跡
├── themes/
│   ├── {theme_id}_tree.yaml        # 論点ツリーの正本。tree_io が書く（pre-write hook が検証）
│   ├── {theme_id}_proposal.yaml    # この回の案。tree_io propose が書く（pre-write hook が検証）
│   ├── {theme_id}_delegation.yaml  # 任せた記録。tree_io delegate / end-delegation / judge だけが書く（pre-write hook が手の書き込みを止める）
│   ├── {theme_id}_tree.html        # 論点ツリーの表示。下にテーマの分析設計ごとの分析ノートを並べた1ファイル。tree_io render が作る生成物
│   └── {theme_id}_tree_upload.html # /tree-upload が送るページ。話す言葉・想定問答・まだ言えないことを持たない。tree_io render --upload が作る生成物
├── notes/
│   └── {design_id}.html            # 論点ツリーの無いテーマの分析ノート（単独のページ）。tree_io render --design が作る生成物
├── catalog/
│   ├── sources/{id}.yaml           # /catalog-register
│   └── knowledge/{id}.yaml         # /knowledge-extract
├── notebooks/
│   ├── {id}.py                     # /analysis-notebook が生成する notebook（`# %%` で区切る7つの cell の素の Python。`design_io run` が走らせる）
│   ├── {id}_verdict.json           # verdict 副作用（figures[] 含む; skill が読み戻す）
│   └── {id}_fig{NN}.png            # viz cell が保存する図（分析ノートとレポートが載せる）
├── reports/
│   └── {theme_id}.md               # テーマの最終報告のレポート。tree_io report が書く生成物（/report-export が Claude Docs へ export する）
└── lineage/
    └── {id}.mmd                    # lineage の Mermaid 図
```

† `package_allowlist.yaml` の書式（`allowed_packages: import名→pip名`）と、読み取り専用 plugin env への
供給手順（`--with <pip名>` による ephemeral 注入）は
[`skills/analysis-notebook/references/notebook-contract.md`](../skills/analysis-notebook/references/notebook-contract.md)
の「Package allowlist — format & supplying packages」節が正本。
plugin の env に最初から入っている既定の許可リストは、ファイルの有無や中身にかかわらず許し、ファイルはそこにパッケージを足す（[ADR-0021](adr/0021-default-package-allowlist.md)、[ADR-0027](adr/0027-default-allowlist-always-allowed.md)）。中身は `insight_blueprint`・`pandas`・`matplotlib`・`numpy` である（[ADR-0046](adr/0046-marimo-leaves-the-plugin-env-and-the-default-allowlist.md)）。

**notebook はどこに出るか（混乱ポイントの明示回答）**: 利用者プロジェクトの
`${CLAUDE_PROJECT_DIR}/.insight/notebooks/`（および `lineage/`）に出る。**plugin ディレクトリではない**。
理由は下のパス解決機構にある。

### パス解決機構（なぜ同じ `.insight/` に着地するのか）

コードは `${CLAUDE_PLUGIN_ROOT}` にあるのに、出力は `${CLAUDE_PROJECT_DIR}/.insight/` に落ちる。
これを実現する経路は**2種類**あり、着地先は同じでも仕組みが違う。

| 経路 | cwd | パス解決 | 出力先 |
|---|---|---|---|
| `design_io` / `catalog_io` / `tree_io` / `premortem`（bin ラッパー） | plugin のルートに**移動する**（`${CLAUDE_PLUGIN_ROOT}`。無ければラッパー自身の場所から求める） | 絶対パス env `INSIGHT_BASE_DIR=${CLAUDE_PROJECT_DIR}/.insight` で解決（`CLAUDE_PROJECT_DIR` が無ければ cwd） | 利用者 `.insight/` |
| `/analysis-notebook`（notebook の実行） | **利用者プロジェクトのまま**（移動しない） | 相対パス `.insight/notebooks/…`（cwd 基準） | 利用者 `.insight/` |

ポイントは notebook 経路の `uv run --project "${CLAUDE_PLUGIN_ROOT}" --extra notebook …`:
`--project` は **実行環境（pandas/matplotlib/numpy/insight_blueprint を供給する uv 環境）だけを plugin から借りる**
指定で、**cwd は移動しない**。だから notebook 内の相対 `.insight/…` は利用者プロジェクトに解決される。
一方 bin ラッパーは `cd` で plugin へ移動する代わりに、絶対 `INSIGHT_BASE_DIR` でデータ先を指す。
どちらも「コードは plugin・データは利用者プロジェクト」を別の手段で満たしている。

ホストは skill の本文に書いた `${CLAUDE_PLUGIN_ROOT}` を置き換えるが、Bash ツールの環境にはこの変数が来ない。
そのため bin ラッパーは、変数が無ければ自身の場所から plugin のルートを求める
（[ADR-0017](adr/0017-plugin-variables-not-in-bash-env.md)）。

## 代表シーケンス

### 分析設計の書込と検証ガード

`*_hypothesis.yaml` を書くときの検証フロー。skill は `/command` で明示起動され、書込は
pre-write hook が捕捉して検証する。

```mermaid
sequenceDiagram
    actor U as 分析者
    participant CC as Claude Code
    participant SK as Skill (/analysis-design)
    participant H as pre-write hook
    participant V as validate.py
    participant FS as .insight/（YAML）

    U->>CC: /analysis-design（明示起動）
    CC->>SK: skill 実行
    SK->>U: 確認ゲート + 必須項目インタビュー
    U-->>SK: 回答
    SK->>CC: hypothesis.yaml を Write/Edit
    Note over CC,H: *_hypothesis.yaml への書込は PreToolUse で捕捉
    CC->>H: PreToolUse(tool_input)
    H->>V: validate_design_change(new, current)
    alt 違反
        H-->>CC: exit 2（書込ブロック）
        CC-->>U: 検証エラーを提示
    else 合格
        H-->>FS: 書込実行（exit 0, status=in_review）
        SK-->>U: 次アクションを提示
    end
```

### 分析ワークフロー全体（対話型・明示起動）

end-to-end の代表フロー。分析者の入口は `/analysis-auto`（guided autopilot）で、driver がこの同じ経路を
論点ごとの巡回として駆動し、KEEP ゲートでだけ停止する（上記 «Skill invocation model» /
[ADR-0005](adr/0005-selective-autonomous-chaining.md) / [ADR-0026](adr/0026-analysis-auto-walks-the-question-tree.md)）。
下の図は、**各 `/skill` を分析者が明示的に起動する**ときの同じ経路を示す。並びは1回の巡回の順である。**notebook の生成・実行は `/analysis-notebook` が design の
`methodology` から7つの cell の契約に沿って行う**（`skills/analysis-notebook/references/notebook-contract.md`）。
`/analysis-review`・`/premortem`・`/data-lineage`・`/report-export`・`/tree-upload` は任意ステップ。
Claude Docs のコネクタと Artifact はホストが持つ機能で、plugin の外にある（[ADR-0015](adr/0015-host-connectors-for-optional-features.md)）。

```mermaid
sequenceDiagram
    actor U as 分析者
    participant CC as Claude Code
    participant IO as design_io / catalog_io / tree_io
    participant MO as notebook + lineage
    participant FS as .insight/（YAML）
    participant DC as Claude Docs

    Note over U,FS: 各ステップは /command で明示起動（対話型・human-in-the-loop）
    U->>CC: /analysis-framing
    CC->>IO: tree_io create / add-node / decide（論点ツリー、最初に調べる論点と理由）
    IO->>FS: atomic write
    U->>CC: /analysis-design
    CC->>IO: design_io create（hypothesis.yaml, status=in_review）
    IO->>FS: atomic write
    CC->>IO: tree_io link（分析設計を論点に結ぶ）→ tree_io copy-hearing（聞いてきた答えを journal に写す）
    IO->>FS: atomic write

    opt 任意: レビュー / 事前リスク評価
        U->>CC: /analysis-review
        CC->>IO: review-batch（コメント記録 + status 遷移）
        U->>CC: /analysis-revision（revision_requested を消化）
        U->>CC: /premortem（高コストアクセス前の risk report, report-only）
    end

    Note over U,MO: 分析実行: /analysis-notebook が methodology から<br/>7つの cell の notebook を生成・実行（tracked_pipe で lineage 追跡）
    U->>CC: /analysis-notebook
    CC->>MO: notebook 生成 → design_io run で実行 → verdict.json / lineage.mmd
    MO->>FS: designs/{id}_runs.yaml に1件足す（不変条件の層 A〜E の結果）
    MO-->>CC: 結果・図表・破れ（fixable_by）
    opt 破れに直してよい種類（F1〜F3）がある
        CC->>MO: その種類の直しだけを当てて design_io run で走らせ直す
    end
    CC->>IO: verdict を journal に追記（observe/evidence/question）

    U->>CC: /analysis-journal（観察・証拠・決定を記録）
    CC->>IO: journal 追記
    opt 任意: lineage 図出力
        U->>CC: /data-lineage（Mermaid export）
    end
    U->>CC: /analysis-reflection（結論 → status 遷移）
    CC->>IO: design_io run-again（点検の最初の段、層 D。命令が走らせ直すのは手元のデータソースの分析だけ）
    CC->>IO: transition（探索は explored、検証は supported / rejected / inconclusive）
    opt テーマを横断した振り返り（論点ツリーがあるとき）
        U->>CC: /analysis-reflection {theme_id}
        CC->>IO: tree_io answer（論点ごとの現時点の答え。検査を通るまで書かない）
        IO->>FS: atomic write
        CC->>IO: tree_check（書いた後の検査）→ tree_io render
        CC->>IO: tree_io candidates / candidate / hear / decide（次の候補、聞いてきた答え、論点ツリーの決定。引用を持つ決定は検査を通るまで書かない）
        opt 次の論点へ進む
            U->>CC: /analysis-framing {theme_id}（次に設計する論点を聞き、Framing Brief を出す）
        end
    end
    opt 任意: テーマの最終報告（報告できると分析者が判断したとき）
        U->>CC: /report-export {theme_id}
        CC->>IO: tree_io report --theme（論点ツリーと分析設計の記録から Markdown を書く。書けなければ理由を返す）
        IO->>FS: .insight/reports/{theme_id}.md を atomic write
        opt Claude Docs のコネクタがあるとき
            CC->>U: 【KEEP】送るファイル（レポートと図）を列挙し、走査の候補を並べて承認を待つ
            U-->>CC: 承認
            CC->>DC: 新しい Doc を作り、本文と図を送る
            DC-->>CC: Doc の URL
        end
    end
    opt 任意: 知見の永続化
        U->>CC: /knowledge-extract（source-scoped 知見を catalog へ）
    end
```

### guided autopilot（`/analysis-auto`）の詳細シーケンス

分析者の入口。driver `/analysis-auto` がテーマを受けて論点ツリーを作り、論点ごとに巡回する
（[ADR-0026](adr/0026-analysis-auto-walks-the-question-tree.md)）。各 skill を駆動し、**KEEP ゲート**（`【KEEP】`）でだけ停止する
（[ADR-0005](adr/0005-selective-autonomous-chaining.md)）。個々の skill・CLI・premortem・notebook 実行とのやり取りを示す。

図の読み方: 上から下へ時間が進む。矢印は呼び出しと応答で、`【KEEP】` の付いた矢印だけが分析者に聞く。
`alt` は場合分け、`opt` は条件が合うときだけ、`loop` は巡回の繰り返し、`par` は並行で進むことを表す。

```mermaid
sequenceDiagram
    actor U as 分析者
    participant D as /analysis-auto (driver)
    participant IO as design_io / catalog_io / tree_io
    participant H as pre-write hook + validate.py
    participant PM as /premortem
    participant NB as /analysis-notebook + design_io run
    participant W as 実行エージェント（分析設計ごと）
    participant RV as 書いていないエージェント（任せる前のレビュー）
    participant TU as /tree-upload
    participant FS as .insight/
    participant DC as Artifact

    U->>D: /analysis-auto {theme_id | design_id}
    D->>IO: tree_io position（現在地を読む。何も書かない）
    IO-->>D: state（no_tree / no_decision / not_started / in_progress / concluded / closed）

    alt no_tree か no_decision（論点ツリーを作る）
        opt design_id を渡され、そのテーマにツリーが無い
            D->>U: 【KEEP】ツリーを作って巡回に入るか、この分析設計だけを流すか
            Note over D,FS: 分析設計だけを流すなら、下の巡回を1回、ツリーの手順なしで進めて終わる
        end
        opt 研究で、RQ がまだ無い
            D->>D: /rq-problematization → RQ Brief（前提の一覧を確認するかは skill が聞く）
        end
        Note over D,FS: /analysis-framing
        D->>IO: catalog_io list（connection なし）+ 既存 design / 知識の探索
        D->>U: 【KEEP】Data Map を示し、theme_id・主題・到達点を決める
        D->>U: 【KEEP】第一階層の論点、最初に調べる論点と理由、既にある分析設計を結ぶ論点を決める
        D->>IO: tree_io create / add-node / link / decide（start）/ render
        IO->>FS: {theme_id}_tree.yaml、{theme_id}_tree.html
    else not_started / in_progress / concluded / closed（最新の論点ツリーの決定が指す論点から再開する）
        Note over D,FS: in_progress は続きの手順へ、concluded は横断の振り返りへ入る
    end

    loop 論点ごとの巡回（分析者が区切るか、止めると言うまで）
        opt 2巡目以降と再開（not_started か closed）
            D->>IO: /analysis-framing {theme_id}（探索と Framing Brief。not_started なら決定の論点を聞き直さない）
            opt closed
                D->>U: 【KEEP】次に設計する論点（再開する論点）
            end
        end

        opt 決定が2つ以上の論点を指す（まとめて任せる巡回。下の design から分析設計ごとの結論までの代わりに進む）
            D->>IO: design_io create（論点ごとに in_review、データの範囲つき）→ tree_io link（順に）
            D->>IO: tree_io render → tree_io handover（任せる前の確認の節と、分析間の違い、事前確認の済んでいない分析設計）
            loop 事前確認の済んでいない分析設計ごと（precheck_not_done が空になるまで）
                D->>IO: design_io probe（分析設計の id だけ。行数と列ごとの集計、流さなかった理由を記録に書く）
                D->>IO: design_io self-check（5つの観点の結果と直し。直す前と後を記録に書く）
                D->>IO: tree_io render → tree_io handover
            end
            alt 任せる前の確認が任されていない
                D->>U: 【KEEP】分析を任せる前の確認（そのまま任せるか、コメントを返すか、任せない分析設計を止めるか。範囲を直した分析設計は直す前と後を添える）
            else 任せる前の確認が任されている
                D->>RV: design_review（ask_analyst に無い分析設計と、テーマ）
                RV->>FS: 分析設計、設計の事前確認の記録、tree_io handover の scope_changed を読む（何も書かない）
                RV-->>D: 分析設計ごとの点（分母・粒度・主指標・範囲に触れるもの）
                D->>IO: tree_io judge（点をそのまま。範囲を変えた分析設計には直す前と後を記録から写す）
                D->>U: 【KEEP】ask_analyst の分析設計だけを聞く（ほかは答えを待たずに任せる）
            end
            D->>PM: 任せる分析設計の全部を premortem にかける
            D->>IO: design_io transition（in_review→analyzing、順に）
            par 分析設計ごとに並行
                D->>W: 分析設計を1つ渡す
                W->>FS: notebook・verdict
                alt 読んだ内容のまま進められる
                    W->>IO: design_io journal-append（結果を journal に書く）
                else 分析者が読んだ内容を変えないと進めない
                    W->>IO: design_io ask-analyst（分析がデータを読む前に、確認を journal に書く）
                end
                W-->>D: 戻る
            end
            D->>IO: tree_io render → tree_io position（実行エージェントの戻りのたび）
            opt 確認待ちの分析がある（ほかの分析は進んだまま）
                D->>U: 【KEEP】任せた分析の確認に答えるか、その分析を止めるか
                D->>IO: design_io answer-analyst（答えで分析設計が変わるなら design_io update）か design_io stop
                Note over D,W: 答えた分析は、premortem をやり直してから、もう一度渡す
            end
            opt 分析者が、分析を1つ止めると言った
                D->>IO: design_io stop（止めた理由。分析設計の状態は変えない）
            end
            D->>U: 【KEEP】戻った分析のうち、検証の分析と、計算の点検に食い違いがある分析の終え方を、まとめて聞く
            D->>IO: その分析設計ごとに conclude と design_io transition（terminal status、順に）
            D->>IO: tree_io render
        end

        Note over D,FS: design（AUTO: Framing Brief から各フィールドを自動ドラフト → KEEP: ①〜④を順に確認）
        D->>U: 【KEEP①】分析の意図と、探索の問い（question + background）か検証仮説（statement + background）、決定の文脈（任意）を確認
        D->>U: 【KEEP②】手法 + metrics（検証では primary の comparison に判定の基準）+ explanatory の因果役割を確認
        D->>U: 【KEEP③】データ取得プラン（SQL クエリ / データソースの id + columns + filter + 想定行数）を確認
        D->>U: 【KEEP④】chart[] 仕様（intent/type/x/y）を確認
        U-->>D: 各ビートで確定（or 修正）
        D->>IO: design_io create（*_hypothesis.yaml, status=in_review）
        IO->>H: PreToolUse 検証
        H-->>FS: 合格→書込（exit 0）
        D->>IO: tree_io link（分析設計を論点に結ぶ）→ tree_io copy-hearing（聞いてきた答えを journal に写す）

        opt 任意: レビュー
            D->>IO: design_io review-batch
            D->>U: 【KEEP】可否（revision_requested なら /analysis-revision へ）
        end

        Note over D,PM: pre-flight ゲート（高コストデータアクセス前）
        D->>IO: design_io get + catalog_io get-schema + package_allowlist.yaml
        D->>PM: source_checks_map を渡して premortem 実行
        opt HARD_BLOCK / HIGH（未登録/allowlist違反/location/高コスト）
            PM-->>D: risk
            D->>U: 【KEEP】停止しリスク提示（/catalog-register or コスト判断）
        end
        D->>IO: design_io transition（in_review→analyzing, AUTO）
        D->>NB: 7つの cell の notebook 生成（.insight/notebooks/{id}.py）
        alt 宣言 source + allowlist + ローカル計算
            D->>NB: design_io run で実行（AUTO 実行。不変条件を確かめ、F1〜F3 の破れだけを直して走らせ直す）
            NB->>FS: verdict.json / lineage/{id}.mmd / designs/{id}_runs.yaml
            D->>FS: verdict→journal（observe/evidence/question, AUTO 記録）
        else 非allowlist / 宣言 source 以外の外部通信 / 副作用
            D->>U: 【KEEP】実行前に承認要求
        end

        D->>IO: design_io run-again（結論を聞く前の点検の最初の段、層 D。命令が走らせ直すのは手元のデータソースの分析だけ）
        D->>U: 【KEEP】/analysis-reflection {design_id} で結論（検証の分析と、計算の点検に食い違いがある分析だけ。検証は判定で終える。検証仮説を直すときは派生の分析設計を作る。ほかの探索は終え方を聞かず、確定の後に `explored` で終える）+ terminal 遷移
        Note over D,FS: /analysis-reflection {theme_id}（テーマを横断した振り返り。tree_io position の screen が true のとき）
        D->>IO: tree_io propose（この回の案。検査を通るまで書かない）→ render（強さを選ぶ節）
        D->>U: 【KEEP】論点ツリーの HTML のパスを示し、主題への答えの文ごとに、どこまで言い切るかと、次に調べる論点を選んでもらう（まとめた文を受ける。ページを開けないときは tree_io chat の文をそのまま出し、強さを言った後に tree_io chat --with-reply で案を出す。図は番号を言われた1枚だけを会話に出す）
        D->>IO: design_io not-used-yet（まだ使わない分析）→ tree_io confirm（検査を通るまで書かない）→ design_io transition（この回の探索を explored に）→ tree_io decide（返事が次に調べる論点を決めたとき）→ tree_io join（つないだ答え。検査を通ったときだけ持つ）
        D->>IO: tree_check → candidates / candidate → render → tree_io chat（書いた後に言うこと）
        D->>U: 【KEEP】論点ツリーの HTML のパスを示し、論点ツリーの決定（深める・親に戻る・区切る、次の論点、理由）か主題そのものを見直すかと、聞いてきた答えを聞く（画面で答えた回は決定を聞き直さず、聞いてきた答えを1行で促す）
        D->>IO: tree_io hear / decide / render
        D->>IO: tree_io position（次の巡回の現在地）

        opt 分析者が、主題か到達点を変えると言った
            D->>U: 【KEEP】主題の版を上げるかと、その理由（/analysis-framing の再実行）
            D->>IO: tree_io revise-root / render
        end
        opt 分析者が、図を URL で渡したいと言った
            D->>TU: /tree-upload を起動（driver は自分では聞かない）
            alt 論点ツリーの HTML が Artifact の上限（16MB）を超える
                TU-->>U: 上限を超えるので送れない。何も送っていない（承認は聞かない）
            else 上限に収まる
                TU->>U: 【KEEP】Artifact で送るファイル（分析ノートを含む論点ツリーの HTML）と、ページに載る中身と、走査の候補を示して承認を待つ
                TU->>DC: 承認の後に、同じ1ファイルで新しい Artifact を作る（添えるファイルは送らない）
            end
        end
    end
    D-->>U: 実行サマリ（自動進行した所 / 停止した所 / 通った論点と論点ツリーの決定 / ツリーの HTML のパス / 次に再開する論点 / 論点ツリーがあれば、次に使える skill として /report-export の名前）
```

巡回の中で、外部へ送ることを分析者に聞くのは、`/tree-upload` の KEEP ゲート（1回）だけである。driver は「送るか」を別に聞かない
（[ADR-0016](adr/0016-approval-before-external-send.md)）。`/tree-upload` は、分析者が頼んだときにだけ起動する。`/report-export` は巡回の中では起動しない。

決定が2つ以上の論点を指す巡回では、driver が対話エージェントになり、分析設計ごとに実行エージェントへ渡す
（[ADR-0062](adr/0062-only-the-dialogue-agent-writes-shared-records-and-read-to-write-is-locked.md)）。
論点ツリー・分析設計・論点ツリーの HTML を書くのは対話エージェントだけで、HTML は実行エージェントが戻るたびに書き直す。
実行エージェントは自分の notebook・verdict・journal だけを書き、journal は `design_io` の命令を通して書く。
任せた後に分析者に聞くのは、任せた分析の確認（あれば）と、戻った分析の終え方である
（[ADR-0064](adr/0064-a-handed-over-analysis-asks-before-changing-what-was-read-and-can-be-stopped.md)）。
止めた分析は再開せず、状態も変えない。

再開する所は `tree_io position` が導く。最新の論点ツリーの決定が指す全部の論点（次に調べる論点と一緒に任せた論点）を読み、
終わっていない分析設計が1つでもあれば `in_progress`、決定が指す論点のどれかに決定より後の分析設計が無ければ `not_started`（`undesigned_node_ids` がその論点を並べる）、どれにもあって、どれも終わったか、止めたか、まだ使わないなら `concluded` になる。
止めた分析は再開しないので、巡回を待たせない。まだ使わない分析も、巡回を待たせない。終わってはいないので、それを結んだ論点は分析済みにならない（[ADR-0080](adr/0080-an-analysis-not-used-yet-keeps-its-reason-and-does-not-hold-the-walk.md)）。`position` は論点ごとに、結んだ分析設計とその分析の段階も返す（[ADR-0061](adr/0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md)）。決定があるときは、強さを選ぶ画面の前に終え方を1つずつ聞く分析（`ask_first`）と、画面をいま出すか（`screen`）も返す（[ADR-0078](adr/0078-the-theme-reflection-asks-the-strength-of-each-sentence-on-one-screen.md) の 9・10）。最後の決定が区切る決定で、その後に分析設計を起こしていなければ `closed` になる。区切る決定は論点を1つ指し、前の決定が一緒に指した論点も区切る。`position` はその論点を `closed_with_node_ids` で返す。

## Domain Model

`src/insight_blueprint/models/` と `skills/_shared/models.py` のクラスの全体図（[ADR-0011](adr/0011-domain-model-overview-in-architecture.md)）。
Epic の DesignDoc の `## Domain Model` 節はこの図からの差分だけを描く。モデルを変えた PR では、この図も同じ PR で更新する。
図とコードのクラスと enum の値が一致することは `tests/docs/test_canonical_docs.py` が確かめる。

```mermaid
classDiagram
    class AnalysisDesign {
        <<Aggregate Root>>
        id
        title
        exploration_question
        exploration_background
        hypothesis_statement
        hypothesis_background
        status
        analysis_intent
        parent_id
        source_ids
        +form() DesignForm
    }
    class Methodology {
        <<Value Object>>
        method
        package
        reason
    }
    class DecisionContext {
        <<Value Object>>
        decision_maker
        decision
    }
    class DataScope {
        <<Value Object>>
        population
        grain
        denominator
        grain_keys
        denominator_count
        period_column
        period_start
        period_end
        ranges
        max_dropped_share
    }
    class ExpectedCount {
        <<Value Object>>
        expected
        tolerance
    }
    class ValueRange {
        <<Value Object>>
        min
        max
    }
    class MetricMaterial {
        <<Value Object>>
        aggregation
        numerator
        denominator
        total
        count
    }
    class Aggregation {
        <<enumeration>>
        ratio
        mean
        sum
        count
    }
    class Metric {
        <<Value Object>>
        target
        tier
    }
    class ExplanatoryVariable {
        <<Value Object>>
        name
        role
    }
    class ChartSpec {
        <<Value Object>>
        intent
        type
        x
        y
    }
    class DesignStatus {
        <<enumeration>>
        in_review
        revision_requested
        analyzing
        explored
        supported
        rejected
        inconclusive
    }
    class AnalysisIntent {
        <<enumeration>>
        exploratory
        confirmatory
        mixed
    }
    class DesignForm {
        <<enumeration>>
        exploration
        confirmation
        legacy_exploration
    }
    class MetricTier {
        <<enumeration>>
        primary
        secondary
        guardrail
    }
    class VariableRole {
        <<enumeration>>
        treatment
        confounder
        covariate
        instrumental
        mediator
    }
    class ChartIntent {
        <<enumeration>>
        distribution
        correlation
        trend
        comparison
    }
    class ReviewBatch {
        <<Aggregate Root>>
        id
        design_id
        status_after
        reviewer
    }
    class BatchComment {
        <<Value Object>>
        comment
        target_section
        target_content
    }
    class DesignCheck {
        <<Entity>>
        design_id
        verdict_digest
        design_digest
        notebook_digest
        checked_by
        run_number
        is_current(verdict, design, notebook)
        ran_as_now(latest_run)
        differences()
    }
    class CheckItem {
        <<Value Object>>
        subject
        result
        note
        cell
    }
    class CheckSubject {
        <<enumeration>>
        population
        grain
        denominator
        extraction
        metrics
        compared_against
        figures
        criterion
        cells
        invariants
    }
    class CheckResult {
        <<enumeration>>
        agrees
        differs
        not_checkable
    }
    class CheckedBy {
        <<enumeration>>
        check_agent
        same_session
    }
    class RunLog {
        <<Aggregate Root>>
        design_id
        runs
        latest()
        run(number)
        is_current(verdict, notebook, design)
        broken()
        standing()
        appended(...)
    }
    class RunRecord {
        <<Entity>>
        number
        notebook_digest
        verdict_digest
        design_digest
        closed
        results
        base_run
        diff_from_base
        after_answer
        created_at
        primary
        scan
        broken()
    }
    class InvariantResult {
        <<Value Object>>
        layer
        kind
        label
        outcome
        observed
    }
    class InvariantLayer {
        <<enumeration>>
        A
        B
        C
        D
        E
    }
    class InvariantOutcome {
        <<enumeration>>
        held
        broken
        not_checkable
    }
    class DiffKind {
        <<enumeration>>
        F1
        F2
        F3
        outside
    }
    class RunStanding {
        <<enumeration>>
        broken
        untouched
        outside
        unexplained
        primary_moved
        fixed
    }
    class PrimarySnapshot {
        <<Value Object>>
        value
        judgment
        sample_size
    }
    class ScanCount {
        <<Value Object>>
        kind
        count
    }
    class ScanKind {
        <<enumeration>>
        secret
        personal
        connection
        small_group
    }
    class RunCapture {
        <<Value Object>>
        steps
        joins
        declared
        raw_rows
        clean_rows
        hypothesis_direction
    }
    class CapturedStep {
        <<Value Object>>
        rows_before
        rows_after
        function_name
        cell
        table
        expands
        mark
    }
    class JoinRecord {
        <<Value Object>>
        expect
        rows_left
        rows_after
        duplicated_left_keys
        duplicated_right_keys
    }
    class DesignPrecheck {
        <<Entity>>
        design_id
        probe
        self_check
    }
    class PrecheckReading {
        <<Value Object>>
        design_id
        state
        needs_probe
        scope_changed
        precheck
        done
    }
    class DonePrecheck {
        <<Value Object>>
        probe
        self_check
    }
    class SelfCheck {
        <<Value Object>>
        design_digest
        checked_at
        items
    }
    class SelfCheckItem {
        <<Value Object>>
        lens
        result
        note
        changes
    }
    class SelfCheckLens {
        <<enumeration>>
        denominator
        grain
        primary_metric
        data_fit
        census_inference
    }
    class FieldChange {
        <<Value Object>>
        field
        before
        after
    }
    class DataProbe {
        <<Value Object>>
        source_ids
        probed_at
        sources
    }
    class SourceProbe {
        <<Value Object>>
        source_id
        rows
        columns
        not_probed
    }
    class ColumnProfile {
        <<Value Object>>
        name
        min
        max
        nulls
        distinct
        values
        quartiles
    }
    class NotProbed {
        <<Value Object>>
        reason
        estimate
        limit
    }
    class NotProbedReason {
        <<enumeration>>
        unsupported
        unreadable
        outside_project
        hidden_file
        not_a_data_file
        over_limit
        no_estimate
        project_not_listed
        timed_out
    }
    class ReviewComment {
        <<Entity>>
        id
        design_id
        comment
        status_after
    }
    class DataSource {
        <<Aggregate Root>>
        id
        name
        type
        connection
        schema_info
    }
    class ColumnSchema {
        <<Value Object>>
        name
        type
        nullable
    }
    class DomainKnowledge {
        <<Aggregate Root>>
        source_id
    }
    class DomainKnowledgeEntry {
        <<Entity>>
        key
        title
        category
        importance
        affects_columns
    }
    class KnowledgeImportance {
        <<enumeration>>
        high
        medium
        low
    }
    class SourceChecks {
        <<Value Object>>
        source_registered
        location_ok
        allowlist_ok
        estimated_rows
    }
    class PremortemConfig {
        <<Value Object>>
        static_rows_high
        static_rows_medium
    }
    class ProbeConfig {
        <<Value Object>>
        max_bytes_processed
        bigquery_projects
    }
    class RiskDecision {
        <<Value Object>>
        level
        reasons
        flags
    }
    class RiskLevel {
        <<enumeration>>
        HARD_BLOCK
        HIGH
        MEDIUM
        LOW
        SKIP
    }
    class QuestionTree {
        <<Aggregate Root>>
        theme_id
        root_revisions
        nodes
        decisions
    }
    class RootRevision {
        <<Value Object>>
        revision
        question
        aim
        reason
    }
    class Aim {
        <<Value Object>>
        kind
        decision_maker
        decision
        audience
        claim_scope
    }
    class QuestionNode {
        <<Entity>>
        id
        question
        parent_question_id
        contribution
        origin_event_id
        design_ids
        answers
        next_candidate
    }
    class NextCandidate {
        <<Value Object>>
        ask
        changes_if
        known
        answer
        answered_by
        answered_at
    }
    class Answer {
        <<Value Object>>
        round
        root_revision
        statements
    }
    class AnswerStatement {
        <<Value Object>>
        kind
        text
        cites
        analyst_view
        strength
        delegated
    }
    class StatementKind {
        <<enumeration>>
        claim
        undetermined
        weakening
    }
    class Strength {
        <<enumeration>>
        stated
        suggested
    }
    class AnswerDraft {
        <<Value Object>>
        node_id
        statements
    }
    class RoundProposal {
        <<Aggregate Root>>
        theme_id
        round
        decisions
        answers
        left_out
        review_advised
        chosen
        spoken_kept
    }
    class SpokenKept {
        <<Value Object>>
        text
        spoken
    }
    class ExpectedQuestion {
        <<Value Object>>
        question
        bears_on
        answers
        cites
    }
    class NotYet {
        <<Value Object>>
        text
        how_to_find_out
        cites
        bears_on
    }
    class ProposedSentence {
        <<Entity>>
        replaces
        proposed_strength
        reason
        raised_for
    }
    class RaisedFor {
        <<Value Object>>
        kind
        why
    }
    class RaisedKind {
        <<enumeration>>
        analysed_since
        says_more
    }
    class StrengthVariant {
        <<Value Object>>
        choice
        statements
        spoken
    }
    class StrengthChoice {
        <<enumeration>>
        stated
        suggested
        undetermined
    }
    class Delegation {
        <<Aggregate Root>>
        theme_id
        scopes
    }
    class DelegationScope {
        <<Value Object>>
        gates
        until
        started_at
        ended_at
        judgments
    }
    class DelegatedJudgment {
        <<Entity>>
        id
        gate
        targets
        reason
        created_at
        checks
        scope_changes
    }
    class ScopeChanged {
        <<Value Object>>
        target
        changes
    }
    class JudgmentCheck {
        <<Value Object>>
        kind
        target
        points
    }
    class CheckPoint {
        <<Value Object>>
        text
        touches
    }
    class CheckKind {
        <<enumeration>>
        design_review
        result_review
        hole_hunt
    }
    class Counted {
        <<enumeration>>
        denominator
        grain
        primary_metric
        scope
    }
    class JudgmentReason {
        <<Value Object>>
        problem
        options
        deciding_criterion
        cites
    }
    class DelegatedGate {
        <<enumeration>>
        handover_check
        scope_fix
        endings
        strength
        next_question
    }
    class UntilSubjectAnswered {
        <<Value Object>>
        kind
    }
    class UntilRounds {
        <<Value Object>>
        kind
        rounds
    }
    class UntilTime {
        <<Value Object>>
        kind
        at
    }
    class DelegationState {
        <<enumeration>>
        none
        active
        stopped
        finished
    }
    class AimKind {
        <<enumeration>>
        business
        research
    }
    class TreeDecision {
        <<Value Object>>
        round
        kind
        node_id
        with_node_ids
        reason
        cites
        delegated
        +node_ids()
    }
    class TreeDecisionKind {
        <<enumeration>>
        start
        deepen
        return_
        close
    }
    class Progress {
        <<enumeration>>
        not_started
        investigating
        stopped
        analyzed
    }
    class AnalysisStage {
        <<enumeration>>
        before_run
        running
        awaiting_confirmation
        stopped
        not_used_yet
        awaiting_reflection
        finished
    }
    class StageReading {
        <<Value Object>>
        stage
        status
        result_on_record
        asks
        stop_reason
        not_used
        +of(status, events, started_at)
        +takes_a_result
    }
    class Ask {
        <<Value Object>>
        id
        content
    }
    class NotUsed {
        <<Value Object>>
        reason
        delegated
    }

    AnalysisDesign "1" *-- "0..1" Methodology
    AnalysisDesign "1" *-- "0..1" DecisionContext
    AnalysisDesign "1" *-- "0..1" DataScope
    DataScope *-- ExpectedCount
    DataScope *-- ValueRange
    MetricMaterial --> Aggregation
    AnalysisDesign "1" *-- "*" Metric
    AnalysisDesign "1" *-- "*" ExplanatoryVariable
    AnalysisDesign "1" *-- "*" ChartSpec
    AnalysisDesign --> DesignStatus
    AnalysisDesign --> AnalysisIntent
    AnalysisDesign ..> DesignForm : 導く（保存しない）
    AnalysisDesign ..> AnalysisDesign : parent_id
    AnalysisDesign ..> DataSource : source_ids
    Metric --> MetricTier
    ExplanatoryVariable --> VariableRole
    ChartSpec --> ChartIntent
    ReviewBatch "1" *-- "1..*" BatchComment
    ReviewBatch ..> AnalysisDesign : design_id
    ReviewBatch --> DesignStatus : status_after
    ReviewComment ..> AnalysisDesign : design_id
    DesignCheck "1" *-- "8..10" CheckItem
    DesignCheck ..> AnalysisDesign : design_id（分析設計ごとに0か1つ）
    DesignCheck --> CheckedBy
    CheckItem --> CheckSubject
    CheckItem --> CheckResult
    RunLog "1" *-- "0..*" RunRecord : 足すだけ
    RunLog ..> AnalysisDesign : design_id（分析設計ごとに0か1つ）
    RunLog ..> RunStanding : standing() が最新の実行と直す前の実行から導く（保存しない）
    RunRecord "1" *-- "0..*" InvariantResult
    RunRecord "1" *-- "0..*" PrimarySnapshot : 分析設計の主指標の順
    RunRecord "1" *-- "0..*" ScanCount
    RunRecord --> DiffKind : diff_from_base
    InvariantResult --> InvariantLayer
    InvariantResult --> InvariantOutcome
    ScanCount --> ScanKind
    RunCapture "1" *-- "0..*" InvariantResult : declared（層 C の結果）
    RunCapture "1" *-- "0..*" CapturedStep : steps（lineage の段。理由は持たない）
    RunCapture "1" *-- "0..*" JoinRecord : joins
    RunCapture ..> RunRecord : design_io run が results に写す（保存しない）
    DesignPrecheck "1" *-- "1" DataProbe
    DesignPrecheck "1" *-- "0..1" SelfCheck
    SelfCheck "1" *-- "5" SelfCheckItem
    SelfCheckItem --> SelfCheckLens
    SelfCheckItem "1" *-- "0..*" FieldChange
    DesignPrecheck ..> AnalysisDesign : design_id（分析設計ごとに0か1つ）
    DataProbe "1" *-- "1..*" SourceProbe
    PrecheckReading ..> DesignPrecheck : 今の分析設計に照らして読む（保存しない）
    PrecheckReading "1" *-- "0..1" DonePrecheck : 済んだときだけ持つ
    SourceProbe "1" *-- "0..*" ColumnProfile
    SourceProbe "1" *-- "0..1" NotProbed
    NotProbed --> NotProbedReason
    ReviewComment --> DesignStatus : status_after
    DataSource ..> ColumnSchema : schema_info.columns
    DomainKnowledge "1" *-- "*" DomainKnowledgeEntry
    DomainKnowledge ..> DataSource : source_id
    DomainKnowledgeEntry --> KnowledgeImportance
    SourceChecks ..> DataSource : 事前確認の対象
    RiskDecision --> RiskLevel
    QuestionTree "1" *-- "1..*" RootRevision
    QuestionTree "1" *-- "1..*" QuestionNode
    RootRevision "1" *-- "1" Aim
    Aim --> AimKind
    QuestionNode ..> QuestionNode : parent_question_id
    QuestionNode ..> AnalysisDesign : design_ids
    QuestionNode ..> Progress : 導く（保存しない）
    Progress ..> AnalysisStage : 論点ごとに畳む
    AnalysisStage ..> AnalysisDesign : status と analysis_started_at と journal から導く
    StageReading ..> AnalysisStage : 段階に確認・止めた理由・結果があるかを添える
    StageReading "1" *-- "0..*" Ask
    StageReading "1" *-- "0..1" NotUsed
    QuestionNode "1" *-- "*" Answer
    QuestionNode "1" *-- "0..1" NextCandidate
    Answer "1" *-- "1..*" AnswerStatement
    AnswerStatement --> StatementKind
    AnswerStatement --> Strength : 0..1（主題の claim だけ）
    AnswerDraft "1" *-- "1..*" AnswerStatement
    RoundProposal "1" *-- "0..*" AnswerDraft : 論点の答えの案
    RoundProposal "1" *-- "0..*" ProposedSentence
    ProposedSentence "1" *-- "1..3" StrengthVariant
    ProposedSentence --> StrengthChoice : proposed_strength
    ProposedSentence --> RaisedFor : 0..1
    RaisedFor --> RaisedKind
    StrengthVariant --> StrengthChoice
    StrengthVariant "1" *-- "1..*" AnswerStatement : 書くことになる文
    RoundProposal "1" *-- "0..*" SpokenKept
    RoundProposal "1" *-- "0..5" ExpectedQuestion
    RoundProposal "1" *-- "0..*" NotYet
    ExpectedQuestion --> ProposedSentence : bears_on（1つ）
    NotYet --> ProposedSentence : bears_on（1つ以上）
    RoundProposal ..> QuestionTree : 次の回の下書き
    Delegation "1" *-- "1..*" DelegationScope : 最後の1つだけが効く
    DelegationScope --> DelegatedGate : gates（1つ以上）
    DelegationScope "1" *-- "0..*" DelegatedJudgment : 任せた範囲の中で答えた判断
    DelegatedJudgment --> DelegatedGate : gate（範囲の gates のどれか）
    DelegatedJudgment "1" *-- "1" JudgmentReason : 理由なしには書けない
    DelegatedJudgment "1" *-- "0..*" JudgmentCheck : 書いていないエージェントの確かめ
    DelegatedJudgment "1" *-- "0..*" ScopeChanged : 範囲を変えて任せた対象の直し
    ScopeChanged "1" *-- "1..*" FieldChange : 事前確認の記録から judge が写す
    JudgmentCheck --> CheckKind : kind（gate で決まる）
    JudgmentCheck ..> DesignPrecheck : design_review が記録を読む（何も書かない）
    JudgmentCheck "1" *-- "0..*" CheckPoint : 見つけた点
    CheckPoint --> Counted : touches（0個以上。穴探しの点は持たない）
    DelegationScope --> UntilSubjectAnswered : until（3つのうち1つ）
    DelegationScope --> UntilRounds : until
    DelegationScope --> UntilTime : until
    DelegationScope ..> DelegationState : 論点ツリーと時刻から導く
    Delegation ..> QuestionTree : theme_id
    QuestionTree "1" *-- "*" TreeDecision
    TreeDecision --> TreeDecisionKind
    TreeDecision ..> QuestionNode : node_id、with_node_ids
```

図の読み方: 箱は1つのクラスで、上段がクラス名と種類（`<<Aggregate Root>>` など）、下段が主なフィールドか enum の値を表す。
フィールドは主なものだけを載せ、全部はコードを見る。
実線の黒いひし形（`*--`）は「親が子を持つ」で、両端の数字は個数を表す。
実線の矢印（`-->`）は「その enum の値を持つ」を表す。破線の矢印（`..>`）は型で結ばれていない参照で、ラベルが参照に使うフィールドを表す（ID のほか、`schema_info` のように dict に入れた形もある）。
`RiskDecision`・`SourceChecks`・`PremortemConfig` は `/premortem` の入出力で、ファイルには保存しない。`ProbeConfig` は `design_io probe` が `config.yaml` から読む設定で、記録には保存しない（ADR-0098）。
`Progress` も保存しない。論点に結んだ分析設計の分析の段階（`AnalysisStage`）を畳んで導く。
`AnalysisStage` も保存しない。分析設計の `status` と分析の印と journal から導く（[ADR-0061](adr/0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md)）。
`StageReading` も保存しない。分析の段階に、結果が記録にあるか・答えの付いていない確認（`Ask`）・止めた理由・まだ使わない理由（`NotUsed`）を添えて1回で読む。
`DelegationState` も保存しない。任せる範囲のやめた時刻と終わりの条件を、論点ツリーといまの時刻に照らして導く（[epic-39](design/epic-39-keep-going-when-delegated.md)）。
`DesignForm` も保存しない。分析設計の意図と項目から導く（[ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md)）。

| 型 | 種類 | 不変条件 |
|---|---|---|
| `AnalysisDesign` | 集約ルート | `status` は `VALID_TRANSITIONS` の遷移でだけ変わる。`methodology` があれば `method` は空でない。`decision_context` があれば `decision_maker` と `decision` はどちらも空でない（[ADR-0014](adr/0014-analysis-design-decision-context.md)）。探索の問いと検証仮説のどちらか一方だけを持ち、形が1つに決まる。探索は `explored` でだけ終わり、検証と旧形式の探索は判定の3つでだけ終わる（[ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md)、[ADR-0049](adr/0049-legacy-exploration-stays-readable-and-is-marked.md)） |
| `ReviewBatch` | 集約ルート | `comments` は1件以上。1つのバッチは `status_after` への遷移を1回だけ起こす |
| `DesignCheck` | エンティティ | 分析設計ごとに0か1つ。`design_io check` だけが書き、書き直すと前の記録を置き換える。点検の項目は、判定の基準と不変条件を除く8つをちょうど1つずつ持ち、判定の基準は検証の分析設計のときだけ持つ。新しく書く記録は不変条件の項目を必ず持ち、Epic 41 より前に保存した、不変条件の項目の無い記録はそのまま読む。点検した verdict をファイルの中身のハッシュ（`verdict_digest`）で、点検した分析設計を、点検の項目が読む欄のハッシュ（`design_digest`）で、点検した notebook を `{id}.py` の中身のハッシュ（`notebook_digest`）で覚え、どれかがいまのものと違えば済んでいないと読む。不変条件の項目を持つ記録は、点検したときの最新の実行の番号（`run_number`）も覚え、いまの最新の実行の番号と違えば済んでいないと読む。分析設計の状態を変えない（[ADR-0070](adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)） |
| `DesignPrecheck` | エンティティ | 分析設計ごとに0か1つ。`design_io probe` と `design_io self-check` だけが書く。データの確かめを流し直すと、前のデータの確かめだけを置き換える（読めない記録は丸ごと置き換える）。自己点検（`SelfCheck`）は、5つの観点（`SelfCheckLens`）の項目をちょうど1つずつ、決まった順で持つ。項目（`SelfCheckItem`）の結果は `agrees`・`fixed`・`not_checkable` のどれかで、`fixed` は文（`note`）と直し（`FieldChange`）を1つ以上持つ。`not_checkable` を持てるのは `data_fit` と `census_inference` だけで、自己点検がそのデータの確かめを読んだものなら、全部のデータソースを流したときは持てず、1つも流さなかったときは2つとも `not_checkable` である。直しは前と後の値が違い、自己点検をやり直しても、データの確かめを流し直しても消えない（読めない記録を置き換えるときを除く）。範囲を変えた印は保存せず、`data_fit` の直しか、`source_ids`・`data_scope` の直しか、数え方のキー（`data_scope.grain`・`data_scope.denominator`・`data_scope.grain_keys`・`data_scope.denominator_count`）を除く `data_scope` のキー（`population`、期間など）の直しがあれば、変えたと読む（[ADR-0095](adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md)、[ADR-0101](adr/0101-the-data-scope-declares-invariants-in-typed-optional-keys-left-out-of-the-digest.md)）。データの確かめ（`DataProbe`）は、流したときの分析設計のデータソースごとに `SourceProbe` をちょうど1つ、同じ順で持つ。`SourceProbe` は、行数と列の集計を持つか、流さなかった理由（`NotProbed`）を持つか、どちらか一方。列の集計（`ColumnProfile`）は列1つだけから計算した値で、四分位（数の列）と値の一覧（数でない列で、種類が12以下。文字の列でも、値の半分以上が数に読めれば持たない）を両方は持たない。列の名前と文字の値は40字で切る。どの型も知らない項目を拒むので、`connection` の値を持てない。分析を始めた分析設計には書かない（[ADR-0094](adr/0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md)） |
| `CheckItem` | 値オブジェクト | 合っている以外の結果は、文（`note`）を持つ。食い違う項目は、根拠にした cell の名前も持つ（cell の並びと不変条件の項目は除く）。指標・図・cell の並び・不変条件の項目はコードが決め、標準入力では受け取らない。不変条件の項目は実行の記録（`RunLog`）から読み、エージェントが直して通ったときは、合っている項目の文に直した中身を書く |
| `RunLog` | 集約ルート | 分析設計ごとに0か1つ。`design_io run` と `design_io run-again` だけが書く。実行（`RunRecord`）は足すだけで、番号は1から続き、前の実行を書き換えない。`appended` が直す前の実行の番号（`base_run`）と差分の種類（`diff_from_base`）を決める。直す前の実行になるのは、層 D の外に破れがあり、verdict を書いた実行だけである（層 D の破れはエージェントが直す種類でないので数えない。ADR-0104）。直前の実行が直す前の実行を持てば引き継ぎ、分析者が食い違いに答えた後の最初の実行（`after_answer`）は引き継がない。実行は時刻（`created_at`）を持ち、実行の命令は、最新の実行の時刻と同じかそれより後に journal の `reflect` の出来事があれば答えた後と読む（[ADR-0102](adr/0102-the-run-command-tells-the-kinds-an-agent-may-fix.md)）。引き継ぐものが無く、この実行に破れがあれば、この実行が直す前の実行になる。`is_current` は、最新の実行の3つの digest が今の verdict・notebook・分析設計と同じかを答える。`runs_code` は、そのうち notebook と分析設計の2つだけを答える（走らせ直しが verdict を書かなかったときに、点検がファイルの書き換えと分けて言うため。ADR-0104）。`standing` は最新の実行と、その直す前の実行の2件だけを読み、`RunStanding` を返す（[ADR-0100](adr/0100-the-run-command-alone-writes-the-record-of-the-runs.md)） |
| `RunRecord` | エンティティ | 実行の通し番号（`number`）で区別する。`verdict_digest` は、実行が verdict を書かなかったら無い。`design_digest` は `DesignCheck` と同じ関数（`design_digest`）で作る。`closed` は、notebook の締めの呼び出しが `RunCapture` を渡したかである。`base_run` は自分の番号以下で、`diff_from_base` は直す前の実行が自分でないときだけ持ち、同じ種類を2回持たない。`primary` は分析設計の primary の指標ごとに1つ、分析設計の順に持ち、verdict を書かなかった実行では空である。知らない項目を拒む |
| `InvariantResult` | 値オブジェクト | `observed` は名前と有限の数の組だけを持つ。`label` は空か、決めた文字の型（文字・数字・`_`・`.`・`:`・`-` で64字まで）に合うものだけである。知らない項目を拒むので、行の値と lineage の段の理由を持てない。`not_checkable` は破れに数えない |
| `RunStanding` | 列挙 | 保存しない。上から順に当てる。最新の実行に破れが残る（`broken`）。直す前の実行が無い（`untouched`）。差分の種類に `outside` がある（`outside`）。差分の種類が空（`unexplained`）。主指標が直す前の実行と違う（`primary_moved`。比べる規則は同じ名前の関数 `primary_moved`）。どれでもない（`fixed`） |
| `PrimarySnapshot` | 値オブジェクト | 主指標1つの値・判定・標本サイズ。値は有限の数、判定は `supported`・`rejected`・`inconclusive` のどれか、標本サイズは整数で、読めないものと verdict に無いものは持たない |
| `ScanCount` | 値オブジェクト | 走査の候補の種類と件数だけを持つ。場所と値は持たない |
| `RunCapture` | 値オブジェクト | 保存しない。notebook の締めの呼び出し（`LineageSession.close`）が `design_io run` に渡す。層 C の結果（`declared`）は `InvariantResult` の規則を満たす。満たさない capture は、渡されなかったものと読む。`raw_rows` と `clean_rows` は、締めの呼び出しが受けた `raw_df` と `df_clean` の行数 |
| `CapturedStep` | 値オブジェクト | lineage の段1つの、命令に渡す形。行数、段の関数の名前、cell の名前、表の名前、行が増えると宣言したか、段の名前を持つ。段の理由（`reason`）と時刻は持たない。段の名前は `STEP_MARKS` の語（今は `denominator` だけ）か空 |
| `JoinRecord` | 値オブジェクト | `LineageSession.merge` を通った結合1つの件数。期待するカーディナリティ（`1:1`・`m:1`・`m:m`）、左の表の行数、結合の後の行数、左右それぞれでキーがほかの行と重なる行の数を持つ。キーの値は持たない |
| `DataSource` | 集約ルート | `type` は空でない open string（[ADR-0004](adr/0004-open-string-catalog-taxonomy.md)） |
| `DomainKnowledge` | 集約ルート | 1つの `source_id` に属する。`category` は空でない open string |
| `QuestionTree` | 集約ルート | 1テーマに1つ。主題（親を持たない論点）はちょうど1つで、その文は今の主題の版の問いと同じ。論点の親は同じツリーにあり、循環しない。主題の版は1から1ずつ増え、今の版より前の版は書き換えも削除もできない。結ぶ分析設計と発見元は同じテーマのもの。論点ツリーの決定は追記だけで、最初の決定は `start`。決定は次に調べる論点（`node_id`）に加えて、一緒に任せた論点（`with_node_ids`）を持てる。一緒に任せた論点はツリーにあり、互いにも `node_id` とも重ならず、`close` は持てない。種類は直前の決定が指した全部の論点を基準にし、`deepen` はそのどれかの中、`return` はそのどれの外、`close` はそのどれかを指す（[ADR-0061](adr/0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md)）。論点ツリーの決定の引用（`cites`）は0個以上で、id の形は `{theme}-H{nn}-E{nn}`。引用を持たない保存済みの決定は空として読む（[ADR-0058](adr/0058-a-tree-decision-may-cite-the-events-behind-its-reason.md)）。モデルに無い項目を持てない（[epic-18](design/epic-18-question-tree.md)） |
| `Delegation` | 集約ルート | 1テーマに0か1つ。`tree_io delegate` と `tree_io end-delegation` と `tree_io judge` だけが書く。任せる範囲（`DelegationScope`）を1つ以上、始めた時刻の順に持ち、終わっていないのは最後の1つだけ。範囲は任せる判断（`DelegatedGate`）を1つ以上、重ねずに持ち、終わりの条件をちょうど1つ持つ。範囲を直すこと（`scope_fix`）は、任せる前の確認（`handover_check`）を持つ範囲だけが持てる。範囲の直し（`scope_changes`）を持つ判断は、`scope_fix` を持つ範囲だけが持てる。範囲はその中で答えた任された判断（`DelegatedJudgment`）を持てる。判断の id は `{theme}-J{nn}` で、記録全体で重ならない。判断の gate は、それを持つ範囲の gates のどれか。任せられない判断は `DelegatedGate` に無いので、範囲に入らない。論点ツリーには入らず、最初の決定の無いテーマには書けない（[ADR-0085](adr/0085-the-agent-answers-the-gates-the-analyst-delegated.md)、[ADR-0086](adr/0086-delegation-and-reasons-are-kept-in-one-file-per-theme.md)） |
| `DelegatedJudgment` | エンティティ | 任せた範囲の中で、対話エージェントが分析者に代わって答えた判断1つ。`tree_io judge` だけが書く。対象（`targets`）を、空の値も重なりもなく1つ以上持ち、理由（`reason`）を必ず持つ。理由なしの判断は書けない。何が対象になるかは gate ごとに決まり、`judge` が論点ツリーに照らして確かめる。判断の確かめ（`checks`）を対象ごとに0か1つ持ち、種類は gate で決まる（`handover_check` は `design_review`、`endings` は `result_review`、ほかは持たない）。任せる前の確認の判断は、対象の全部に確かめを持つ（[ADR-0088](adr/0088-the-check-before-handing-over-is-delegated-after-a-review.md)）。`scope_fix` を gate にした判断は書けない。任せる前の確認の判断だけが、範囲を変えた印を持つ対象ごとに範囲の直し（`ScopeChanged`）を1つ持てる（[ADR-0095](adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md)） |
| `ScopeChanged` | 値オブジェクト | 任せる前の確認の判断の対象1つ（`target`）と、その分析設計の範囲を変えた直し（`changes`。`FieldChange` を1つ以上）。`tree_io judge` が設計の事前確認の記録から写し、入力からは受け取らない |
| `JudgmentCheck` | 値オブジェクト | 任された判断の対象1つを、その対象を書いていないエージェントが確かめた結果。種類（`kind`）、対象（`target`。判断の対象のどれか）、見つけた点（`points`）を持つ。通ったか（`passed`）は書かず、点から読む。任せる前のレビュー（`design_review`）と結果のレビュー（`result_review`）は分母・粒度・主指標・範囲（`Counted`）に触れる点が無ければ通り、主題への答えの強さの判断が回ごとに必ず持つ答えの下書きの穴探し（`hole_hunt`）は、穴（`touches` を持たない点）が1つも無ければ通る。どれかが通らなかった判断は、後の同じ gate の判断が同じ対象の確かめを通すまで（`Delegation.still_held`）、論点ツリーの HTML の節「任されて決めたこと」で先に並ぶ。任せる前の確認の判断は、通っていてもその後に並び、ほかはたたまれる。任せる前の確認で通らなかった分析設計は任せずに残し（`tree_io handover` の `left_for_analyst`）、結果のレビューで通らなかった分析は結論を書けない（`design_io conclude-delegated` が断る。[ADR-0089](adr/0089-a-delegated-analysis-with-a-flagged-result-is-not-used-yet.md)） |
| `CheckPoint` | 値オブジェクト | 確かめが見つけた点1つ。文（`text`）は空でなく、触れるもの（`touches`）は分母（`denominator`）・粒度（`grain`）・主指標（`primary_metric`）・範囲（`scope`。直した範囲が論点に答えなくなる。任せる前のレビューの点だけ）のうち0個以上。どれに触れるかは確かめたエージェントが書く |
| `JudgmentReason` | 値オブジェクト | 判断の理由。課題（`problem`）と決め手（`deciding_criterion`）は空でなく、比べた案（`options`）は2つ以上で、空も重なりもない。引用（`cites`）は `{theme}-H{nn}-E{nn}` の形で重ならない。理由が述べる数は、引用した journal の出来事にあるものに限る（`tree_check.check_reason`） |
| `StageReading` | 値オブジェクト | 保存しない。`stage` は `AnalysisStage.of` と同じ規則で決まる。`asks` は確認待ちのときだけ、`stop_reason` は止めたときだけ、`not_used` はまだ使わないときだけ持つ。`result_on_record` は段階に従わず、結果のレビューが分析設計を `in_review` に戻している間も真のままで、分析に入っていない分析設計では偽。`takes_a_result` は進行中か、振り返り待ちか、まだ使わないで、かつ `analyzing` のときだけ真 |
| `Ask` | 値オブジェクト | 答えの付いていない分析者への確認1つ。`id` は答えが指す出来事の id |
| `NotUsed` | 値オブジェクト | まだ使わない理由（`reason`）と、任されて結果を外したときの任された判断の id（`delegated`）の組。判断の id は理由と一緒にだけ持つ。分析者が外したときは `delegated` を持たない |

### Python のクラスを持たないファイルの契約

次のファイルは `.insight/` に保存されるが、Python のクラスを持たない。形の正本はリンク先にある。

| ファイル | 中身 | 形の正本 |
|---|---|---|
| `designs/{id}_journal.yaml` | journal（観察・証拠・人に聞いた答え・決定・問い） | [skills/analysis-journal/SKILL.md](../skills/analysis-journal/SKILL.md) |
| `designs/{id}_revision.yaml` | review コメントへの対応の追跡 | [skills/analysis-revision/SKILL.md](../skills/analysis-revision/SKILL.md) |
| `notebooks/{id}_verdict.json` | notebook の verdict と figures manifest（`figures[]`）。指標は任意で効果量・値の区間・標本サイズを持ち、群の行で群ごとの値を持てる。検証の primary の指標は支持の線・棄却の線・指標の判定を持つ（[ADR-0052](adr/0052-verdict-holds-two-lines-a-judgment-an-interval-kind-and-groups.md)） | [notebook-contract.md](../skills/analysis-notebook/references/notebook-contract.md)、[ADR-0008](adr/0008-notebook-figure-manifest.md)、[ADR-0013](adr/0013-verdict-metric-optional-items.md) |
| `rules/package_allowlist.yaml` | notebook が使ってよいパッケージ | [notebook-contract.md](../skills/analysis-notebook/references/notebook-contract.md) |
| `config.yaml` | premortem の閾値（読み込むと `PremortemConfig` になる）と、データの確かめが費用のかかるデータソースを読んでよいバイト数（`probe.max_bytes_processed`）と BigQuery の project（`probe.bigquery_projects`）。`load_probe_config` が読んで `ProbeConfig` になる | [skills/_shared/config_loader.py](../skills/_shared/config_loader.py) |

## Epic マッピング

Epic の一覧と DesignDoc へのリンクは [PRD のロードマップ](PRD.md#ロードマップ) にある。ここには各 Epic が触るコンポーネントだけを書く。

| Epic | 主に触るコンポーネント |
|---|---|
| E1 | WebUI/REST（撤去）— full の縮小 |
| E2 | Validation library + pre-write hook（新設） |
| E3 | Skill layer ↔ Skill-managed YAML（分析設計のライフサイクルの直接 I/O 化、design_io） |
| E3.5 | catalog / premortem / lineage の MCP→YAML 変換 + batch-analysis 撤去（E4 前提） |
| E4 | MCP server（撤去） |
| E5a | premortem（report-only 自立化） |
| E5b | catalog_io（knowledge write/upsert）+ /knowledge-extract（Claude-native 抽出） |
| E5c | models.catalog（open string taxonomy + extra=allow）+ 2 skill 汎用化 |
| Epic 06 | Skill layer（`/analysis-review`）+ `design_io review-batch` |
| Epic 07 | Skill layer（`/analysis-notebook`）+ marimo + lineage（8-cell 契約） |
| Epic 08 | Skill layer（`/analysis-auto` driver）と既存 skill の chaining |
| Epic 09 | plugin 配布（`bin/` ラッパー、`hooks/hooks.json`、パス解決） |
| Epic 10 | Skill layer（`/analysis-report`）+ notebook 契約の `figures[]` |
| Epic 11 | 文書の正本（CLAUDE.md・PRD・本書・UBIQUITOUS_LANGUAGE）と ADR |
| Epic 12 | Skill layer（`/analysis-report` の拡張、`/report-upload` の新設、`/analysis-auto` の配線）+ notebook 契約の verdict の指標 + 分析設計の `DecisionContext` |
| Epic 13 | Skill layer（`/analysis-report` の写す手順）+ `report_check`（できたレポートの検査） |
| Epic 14 | Skill layer（`/analysis-report` のテンプレートの出典・書式・省く条件） |
| Epic 15 | Skill layer（`/analysis-design`・`/analysis-report`・`/analysis-notebook`・`/premortem`・`/analysis-auto` がデータソースを読む場所）+ `catalog_io describe` |
| Epic 16 | Skill layer（`/premortem`・`/analysis-auto` がパッケージ許可リストの無いときに使う既定の許可リスト）+ `risk_evaluator` の `HARD_BLOCK` の理由 |
| Epic 17 | Skill layer（`/analysis-framing`・`/analysis-design`・`/analysis-notebook`・`/analysis-auto`・`/catalog-register` が `connection` を読む場所）+ `catalog_io create`・`update` の認証情報の検査 |
| Epic 18 | Skill layer（`/analysis-framing`・`/analysis-design`・`/analysis-reflection` の論点ツリー、`/analysis-auto` の論点ごとの巡回）+ 論点ツリーのモデルと `validate.py` の検証 + `tree_io`・`tree_check`（Story 18.1 で正本・`tree_io`・hook の対象を、Story 18.2 で `/analysis-framing` と `/analysis-design` の論点ツリーを、Story 18.3 で現時点の答えの型と `tree_check` を実装した。残りは計画中で、シーケンス図への反映は実装の Story で行う） |
| Epic 19 | Validation library（`VALID_TRANSITIONS` の `analyzing` の行）+ Skill layer（`/analysis-design` の Status Flow、`/analysis-reflection` の結論の手順） |
| Epic 26 | Skill layer（`/analysis-reflection` の Step 2 の読むもの） |
| Epic 27 | Skill layer（`/analysis-auto` の report と upload の段。前の実行で書いたレポートも `/report-upload` の KEEP ゲートへ回す） |
| Epic 28 | Skill layer（`/analysis-reflection`・`/analysis-notebook`・`/analysis-auto`・`/tree-upload` が分析ノートを作って示し、送る段）+ `tree_io render` の表示（論点ツリーの HTML の中に並べる分析ノートと、論点ツリーの無いテーマの単独のページ `notes/{design_id}.html`） |
| Epic 29 | Skill layer（`/report-export` の新設、`/analysis-report` と `/report-upload` の削除、`/analysis-auto` の report と upload の段の削除）+ `tree_io report` の出力（テーマの最終報告のレポート `reports/{theme_id}.md`）。Story 29.1〜29.5 で実装した |
| Epic 30 | Skill layer（`/analysis-notebook` の notebook の契約と実行）+ 分析ノートの cell の切り出し + plugin の env（`notebook` extra）と既定の許可リスト |
| Epic 31 | Skill layer（`/data-lineage` の対象と実行の env）+ リリース（PyPI の公開をやめ、タグと版の照合を CI に移す） |
| Epic 32 | Validation library（分析設計の形、`explored`、意図を見る遷移）+ Skill layer（`/analysis-framing`・`/analysis-design`・`/analysis-auto`・`/analysis-review`・`/analysis-notebook`・`/analysis-journal`・`/analysis-reflection`・`/premortem` の意図による分け方）+ `tree_io render` と `tree_io report` の表示（論点の下の分析設計の枝、状態の言葉、定型文） |
| Epic 33 | notebook の契約（verdict の指標の形）+ Validation library（分析の印、分析を始めた後の固定）+ Skill layer（`/analysis-review`・`/analysis-revision` の結果の review）+ `tree_io render` と `tree_io report` の表示（指標の表、レビューの節、review コメントの件数） |
| Epic 34 | Question tree（`tree_io render` の表示: 答えの変化、上の論点での引用、引用していない下の結果、進み具合の数。`tree_check` と `TreeDecision` の引用）+ Skill layer（`/analysis-reflection` の決める場面）+ 引き継ぎの試行（2本目の合成シナリオと6つ目の問い） |
| Epic 35 | Question tree（`TreeDecision` が指す論点の並び、`tree_io position` と進捗が読む分析の段階、`tree_io render` の任せる前に読む節、`tree_check` が数えないもの）+ YAML I/O（`design_io` と `tree_io` の読んでから書くまでのロック、分析設計のデータの範囲、分析者への確認と止める命令）+ Skill layer（`/analysis-auto` のまとめて任せる流れ） |
| Epic 36 | Question tree（`AnswerStatement` の分析者の見立ての印、`tree_io changes` が返す前の回に見せた結果）+ YAML I/O（`design_io check` と計算の点検の記録）+ Skill layer（`/analysis-reflection` の読みを先に聞く問いと根拠の推奨、読む前の計算の点検、`/analysis-review` の結果のレビューの観点、`/analysis-auto` と `/analysis-reflection` の参照ファイル） |
| Epic 37 | Question tree（`tree_io answer --dry-run` と、文ごとの前と後）+ Skill layer（`/analysis-reflection` の、答えを書く前の問いに並べる答えの下書きと、`contradicts` の結果を引く種類の決まり、入口と参照ファイルの長さ） |
| Epic 38 | Question tree（答えの文の強さの印、この回の案、強さを選ぶ節、アップロード用のページ、レポートの強さの印）+ 分析の段階（「まだ使わない」）+ Skill layer（`/analysis-reflection` のテーマの振り返りの順と問い、`/analysis-auto` の巡回、`/tree-upload` が送るページ） |
| Epic 39 | YAML I/O（テーマの任せた記録、journal・答えの文・論点ツリーの決定の任された印）+ 検証 hook（印と任せた記録を手で書くのを止める）+ Skill layer（`/analysis-auto` の巡回が任せた範囲で止まらない、結果のレビューと下書きの穴探しをエージェントが回す） |
| Epic 40 | YAML I/O（分析設計ごとの設計の事前確認の記録）+ 検証 hook（記録を手で書くのを止める）+ Skill layer（`/analysis-auto` のまとめて任せる流れが、任せる前の確認の前にデータの確かめと自己点検を回す。`design_io` の命令がデータソースの列ごとの集計を読む） |
| Epic 41 | YAML I/O（分析設計ごとの実行の記録）+ 検証 hook（記録を手で書くのを止める）+ notebook 契約 & lineage（結合の件数と段の名前を記録し、不変条件の宣言を照らす）+ Skill layer（`design_io` の実行の命令が notebook を走らせ、不変条件と検算を評価する。計算の点検が不変条件を項目に持つ。外へ送る命令が承認の前に走査する） |


## 参照

- [ADR-0001](adr/0001-drop-mcp-server-embed-validation.md) — MCPサーバ廃止・検証の埋め込み化
- [ADR-0002](adr/0002-trunk-based-epic-stacking.md) — トランクベース + stacked Epic
- [ADR-0003](adr/0003-skill-yaml-io-via-design-io.md) — skill の設計書 I/O を design_io に集約
- [ADR-0004](adr/0004-open-string-catalog-taxonomy.md) — catalog の taxonomy を open string に
