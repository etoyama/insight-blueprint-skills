# Epic 40: 分析設計を出す前に、エージェントがデータと設計の食い違いを自分で確かめる

## Background

本書がこの Epic の要求と背景の正本（[FLOW-0001](../adr/flow/0001-designdoc-owns-requirements.md)）。
Epic issue（[#433](https://github.com/etoyama/insight-blueprint-skills/issues/433)）には要約と本書へのリンクだけを置く。

- 解く課題: 分析者は `/analysis-auto` に論点をまとめて任せ、席を外す。対話エージェントが書いた分析設計がデータと食い違っていても、
  今は実行の段まで誰も気づかない。実行エージェントはそこで止まり、分析者を呼び戻す。
  - 課題1: データに無い期間や列を読む分析設計に、任せる前に気づく段が無い。Epic 39 の実データの試行（FISCAL）で、分析設計 FISCAL-H13 は
    `silver.budget_formation` の2016〜2026年度を読むと書いた。データには2026年度の42行しか無かった。任せる前のレビューは別の点を指摘して通し、
    実行の段で分析者への確認で止まった（[#400](https://github.com/etoyama/insight-blueprint-skills/issues/400)）。
    catalog のデータソースは期間を持たず、premortem はクエリを流さないので、分析設計、premortem、任せる前のレビューのどれでも気づけない。
  - 課題2: 分析設計の中の食い違いを、書き手が出す前に直す段が無い。同じ試行では、任せる前のレビューが4本とも分析者に残した。
    指摘の多くは分析設計の中の食い違いだった（主指標と `data_scope` で分母が違う、背景と集計で数え方が違う）。
    残した分析設計は、直した後も分析者が読む（[#399](https://github.com/etoyama/insight-blueprint-skills/issues/399)）。任せる効果は、最初の確認（任せる前の確認）でほとんど消えた。
  - 課題3: 全数のデータ（標本ではなく対象の全件）に検定や信頼区間を当てる分析設計を、skill のどこも注意しない
    （[#237](https://github.com/etoyama/insight-blueprint-skills/issues/237) の F15）。
- PRD の要件: [docs/PRD.md](../PRD.md) のコアバリュー「分析設計」と、非機能要件「分析者に届く数と結論は、記録に書いてあるものに限る」。
- 既存手段が不十分な理由:
  - 今の手順は任せる前の確認の前にデータに触らない（`handover.md` の Step 3H の 2、[ADR-0007](../adr/0007-upstream-judgment-gates.md)、
    [ADR-0063](../adr/0063-designs-to-hand-over-are-saved-then-read-side-by-side-on-the-page.md)）。
  - 対話エージェントは `connection` を読めず、データソースへの問い合わせも走らせない
    （[ADR-0018](../adr/0018-catalog-io-omits-connection-by-default.md)、[ADR-0034](../adr/0034-credential-check-joins-nested-keys.md)）。
  - 任せる前のレビュー（[ADR-0088](../adr/0088-the-check-before-handing-over-is-delegated-after-a-review.md)）は分析設計だけを読み、データを見ない。
  - 実行エージェントの確認（[ADR-0064](../adr/0064-a-handed-over-analysis-asks-before-changing-what-was-read-and-can-be-stopped.md)）は食い違いを止めるが、
    止まるのは任せた後で、分析者は席にいない。

### 起票の経緯

親の issue は #400 で、2026-12-09 の人間のコメントで「設計の事前確認」に広げた。#237 の F15 は 2026-12-10 のトリアージで #400 に移した。
人間は 2026-12-13 に、確認の前にデータを見てよい範囲を決めた（[ADR-0093](../adr/0093-the-dialogue-agent-may-see-the-data-before-the-check-but-not-the-answer.md)）。
書き手の自己点検は書いていないエージェントのレビューの代わりにしない（#400 のコメント）。事前確認は呼び戻しを減らすためのもので、任せる前の確認は残す。

## User Stories

AC の正本はここ。AC は守りたい規則で書く（FLOW-0013）。

### US-1: 任せる分析設計が読むデータを、任せる前に確かめてある

分析者として、任せる分析設計が読むデータに、分析設計の前提（期間、対象、列）があるかを、任せる前に確かめておいてほしい。
席を外した後に、データに無い期間のために呼び戻されないようにするためである。

- [x] AC 1: まとめて任せる流れ（Step 3H）では、対話エージェントは任せる前の確認を求める前に、任せる分析設計ごとにデータの確かめを流す。
- [x] AC 2: データの確かめが返すのは、データソースごとの行数と、列ごとの集計だけである。群で分けた集計も、列をまたぐ集計も返さない。
  流す命令は分析設計の id のほかに何も受け取らない（[ADR-0094](../adr/0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md) の 2・3）。
- [x] AC 3: `connection` の値は対話エージェントの文脈に入らない。命令の出力にも、エラーの文にも、記録にも出ない。
- [x] AC 4: データの確かめはデータソースに書き込まない。
- [x] AC 5: 手元のデータソース（DuckDB、CSV）は読む量の上限なしで流す（読む時間には上限がある。ADR-0098 の 8）。費用のかかるデータソースは、流す前の見積もりが上限より下のときだけ流す。
  流さなかったデータソースは、理由が記録に残る。

### US-2: 対話エージェントが、出す前に分析設計を自己点検して直す

分析者として、対話エージェントに、分析設計を出す前に食い違いを自分で探して直してほしい。任せる前のレビューで残る分析設計を減らすためである。

- [x] AC 1: 対話エージェントはデータの確かめの後に、5つの観点で分析設計を自己点検する。観点は、分母、粒度、主指標、データとの照らし合わせ、全数と推測統計である。
  観点が1つでも欠けた自己点検は記録できない。データの確かめが流さなかったデータソースについては、データとの照らし合わせと全数と推測統計を「確かめられない」と記録する。
- [x] AC 2: 自己点検で分析設計を直したら、直した欄ごとに、直す前と後の値が記録に残る。値は命令が書き、対話エージェントは書き写さない。
- [x] AC 3: データとの照らし合わせで分析設計を直したら、その分析設計は範囲を変えた印を持つ。どの観点でも、データソースか範囲（数え方を除く `data_scope` のキー。対象と期間が入る。ADR-0095 の 3）を変える直しは同じ印を持つ。
  印は命令が直しから読み、対話エージェントは書かない。自己点検をやり直しても、印は消えない
  （[ADR-0095](../adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md) の 3）。
- [x] AC 4: 対象がデータの全件で、手法が検定や信頼区間を使う分析設計では、対話エージェントは手法を変えず、何を母集団と見るかを分析設計の手法の欄に書く。
  対象・粒度・分母（`data_scope`）は書き換えない。
- [x] AC 5: 自己点検は、任せる前のレビューの代わりにならない。任された確認では、自己点検の結果に関わらず、書いていないエージェントのレビューを通す。

### US-3: 事前確認の済んでいない分析設計は、任せる前の確認に出ない

分析者として、任せる前の確認に並ぶ分析設計は、どれも事前確認が済んでいてほしい。確かめたものと確かめていないものが、区別なく並ばないようにするためである。

- [x] AC 1: 設計の事前確認の記録が無い分析設計、自己点検の無い分析設計、記録が古い分析設計を、`tree_io handover` が挙げる。
  挙がっている間、対話エージェントは任せる前の確認を求めない。
- [x] AC 2: 記録は、確かめた後に分析設計の確かめに効く欄（データソース、`data_scope`、抽出、指標、手法）が変わると、古いと読む。
- [x] AC 3: 記録を書くのは命令だけである。記録を手で足す・書き換えることは、検証 hook が止める。
- [x] AC 4: 流せなかったデータソースを読む分析設計も、流さなかった理由の記録と自己点検があれば、任せる前の確認に出せる。

### US-4: 分析者と、書いていないエージェントが、確かめた結果を読める

分析者として、任せる前の確認で、何を確かめ、何を直したかを分析設計の横で読みたい。直された分析設計を、元の問いと見比べて任せるかを決めるためである。

- [x] AC 1: 任せる前の確認の節は、分析設計ごとに、データの確かめの数と自己点検の結果を出す。数と値は記録からコードが出す。
  流さなかったデータソースは理由を出す。
- [x] AC 2: 範囲を変えた分析設計は、ページとチャットの確認の文が、直す前と後の値と一緒に示す。
- [x] AC 3: 任せる前の確認が任されていても、範囲を直すことが任されていなければ、範囲を変えた印を持つ分析設計は、レビューの指摘の有無に関わらず、分析者に残る（ADR-0095 の 5）。
- [x] AC 4: 任せる前のレビュー（`design_review`）は、設計の事前確認の記録を読む。データの確かめが返した値と、直す前と後の値を、分析設計と照らす。
  範囲を変えた分析設計では、直した分析設計が、結んだ論点に答えなくなる点を挙げる。

### US-5: 分析者が、データに合わせて範囲を直すことも任せられる

分析者として、データに無い期間を読んでいた分析設計のために回が止まらないよう、範囲を直すことも任せたい。任せるかは自分で選びたい。

- [x] AC 1: 範囲を直すことは、分析者が任せる範囲を聞く問いで名指しで選んだときだけ、任されている。任せる前の確認を任せずに、これだけを任せることはできない（ADR-0095 の 4）。
- [x] AC 2: 範囲を直すことも任されているとき、範囲を変えた印を持つ分析設計は、任せる前のレビューを通して任される。
  論点に答えなくなる点か、分母・粒度・主指標に触れる点が出た分析設計だけが、分析者に残る（ADR-0095 の 6）。
- [x] AC 3: 範囲を変えて任せた分析設計は、任された判断の理由に直す前と後の値を持つ。戻ったときの画面は、その分析設計を先に並べ、直す前と後の値を出す。

## Stories

Story issue と、ユーザーストーリーの対応。同じファイルを触る Story は同じ波に置かない。
40.6 は、戻ったときの画面の行を作る所（`tree_words.judgment_rows`、`skills/_shared/tree_read.py`）が 40.4 と重なるので、波4に置く。それに伴い 40.7 は波5になる。

| Story issue | 波 | User Story | 扱う AC | 前提 |
|---|---|---|---|---|
| #434 40.1 データの確かめを流して記録する（手元のデータソース） | 1 | US-1、US-3 | US-1 AC 2〜4、US-1 AC 5 のうち手元のデータソースと理由の記録、US-3 AC 3 | — |
| #435 40.2 自己点検と直しを記録する | 2 | US-2、US-3 | US-2 AC 1〜3、US-3 AC 2 | 40.1 |
| #436 40.3 費用のかかるデータソースは、見積もりが上限より下のときだけ流す | 2 | US-1 | US-1 AC 5 の残り | 40.1 |
| #437 40.4 `tree_io handover` が事前確認の済んでいない分析設計を挙げ、ページに結果を出す | 3 | US-3、US-4 | US-3 AC 1・4、US-4 AC 1・2 | 40.2 |
| #438 40.5 Step 3H の手順に事前確認を入れる | 3 | US-1、US-2 | US-1 AC 1、US-2 AC 4・5 | 40.2 |
| #439 40.6 範囲を直すことを任せられるようにし、任せていなければ分析者に残す | 4 | US-4、US-5 | US-4 AC 3、US-5 AC 1〜3 | 40.2、40.4 |
| #440 40.7 任せる前のレビューが記録を読む。流れを端から端まで通す | 5 | US-4 | US-4 AC 4 | 40.4、40.5、40.6 |

40.4 は画面を初めて変える Story なので、その後に人間が実物の画面と言い回しの一覧を読む（FLOW-0019）。
40.7 は、合成のテーマで Step 3H の流れ（分析設計を書く、データの確かめ、自己点検、`handover`、レビュー）を端から端まで通すテストを置く
（[ADR-0090](../adr/0090-run-a-flow-across-stories-end-to-end-before-the-gate.md)）。

Story ごとに触る所:

| Story | 触る所 |
|---|---|
| 40.1 | `src/insight_blueprint/models/`（記録の型）、`skills/_shared/` に新しいモジュール（データソースを読む、記録を読み書きする）、`skills/_shared/design_io.py`（命令を足す）、`hooks/validate-design.py` と `validate.py`、`pyproject.toml`（ドライバ） |
| 40.2 | 記録の型とモジュール（自己点検、直し、範囲を変えた印、古さ）、`skills/_shared/design_io.py`（命令を足す） |
| 40.3 | データソースを読むモジュール、`.insight/config.example.yaml`（上限） |
| 40.4 | `skills/_shared/tree_read.py`（`handover`）、`skills/_shared/handover.py`、`tree_render_handover.py`、`tree_words.py`、`docs/UBIQUITOUS_LANGUAGE.md`（分析者に見せる言葉） |
| 40.5 | `skills/analysis-auto/references/handover.md`（Step 3H の 2 と 3、分析者のコメントの後。4 と 7 の「before any data is touched」は、分析がデータに触る前、と読める文に直す）、`skills/analysis-auto/SKILL.md`（Gate policy の check before handing over の行と、その下の説明）、`skills/analysis-design/SKILL.md`（Step 2.6 の Step 3H 向けの段落） |
| 40.6 | `src/insight_blueprint/models/delegation.py`（`DelegatedGate` の5つ目と、レビューの点が触れるもの）、`skills/_shared/delegation_io.py`（`delegate`、`judge`）、`skills/analysis-auto/references/delegation.md`（任せる範囲を聞く問い、The judgments の表、The check before handing over）、`skills/_shared/delegated_words.py` と戻ったときの画面の節を作るモジュール、`docs/UBIQUITOUS_LANGUAGE.md`（任せる範囲、任された判断） |
| 40.7 | `skills/analysis-review/references/delegated-review.md`、`tests/integration/`、`docs/ARCHITECTURE.md`（シーケンス図と Domain Model の全体図）、`docs/UBIQUITOUS_LANGUAGE.md`（分析者への確認、計算の点検、比べ先、任せる前の確認の定義にある「データに触る前」を書き直す） |

## Ubiquitous Language

- 追加: 設計の事前確認、データの確かめ、列の集計、流さなかった理由、自己点検、自己点検の観点、直し、範囲を変えた印
- 変更: 任せる前の確認（事前確認の済んだ分析設計だけを並べる）、判断の確かめ（任せる前のレビューが事前確認の記録を読む。範囲を変えた印でも分析者に残す）、任せる範囲（任せられる判断に、データに合わせて範囲を直すことを足す）
- コード上の名前は Story で入れる。初版の案は Domain Model の図のとおり。
  Story 40.1 が入れた名前: `DesignPrecheck`、`DataProbe`、`SourceProbe`、`ColumnProfile`、`NotProbed`、`NotProbedReason`、`design_io probe`、`{id}_precheck.yaml`。
  Story 40.2 が入れた名前: `SelfCheck`、`SelfCheckItem`、`SelfCheckLens`、`FieldChange`、`design_io self-check`、`DesignPrecheck.scope_changed`、`design_precheck.precheck_reading`。
  Story 40.3 が入れた名前: `over_limit`、`no_estimate`、`project_not_listed`、`probe.max_bytes_processed`、`probe.bigquery_projects`（流さなかった理由の行に足した）。
  Story 40.4 が入れた名前: `precheck_not_done`（`tree_io handover` の出力。`scope_changed`・`not_probed` も同じ出力のキー）、`scope_changes`、`HandoverDesign.precheck`。
  Story 40.6 が入れた名前: `scope_fix`（`DelegatedGate` の5つ目）、`scope`（`Counted`。レビューの点が触れるもの）、`ScopeChanged` と `DelegatedJudgment.scope_changes`（任された判断が持つ範囲の直し）、
  `ask_analyst`（`tree_io handover` の出力）、`AskWhy`、`HandoverDesign.ask`。任された判断の行も足した。
  Story 40.7 が入れた名前: `timed_out`（流さなかった理由の行に足した）。

## Scope

- Epic 範囲内: #400（設計の事前確認）、#237 の F15（自己点検の観点の1つ）、任せられる判断に範囲を直すことを足すこと（ADR-0095）。
  [docs/PRD.md](../PRD.md) のコアバリュー「分析設計」と、[docs/ARCHITECTURE.md](../ARCHITECTURE.md) の `/analysis-auto` の Step 3H、`design_io`、`tree_io handover`、検証 hook を前進させる。
- Epic 範囲外:
  - #399（分析者に残した分析設計を、直した後にレビューし直して任せる流れ）。別の Epic に委ねる。
  - #401（実行エージェントが比べ先を足す）。実行の側の話で、事前確認とは別である。
  - 抽出の絞り込みを掛けた後の行数を確かめること。データの確かめは列ごとの集計だけを返す（ADR-0094）。実行エージェントの確認（ADR-0064）に残る。
  - catalog のデータソースに期間を持たせること（#400 の最初の案。人間が退けた）。
- 触らない所:
  - 論点を1つだけ調べる巡回（`skills/analysis-auto/SKILL.md` の Step 3 の4つの確認）と、単体で起動した `/analysis-design` の流れ
    （理由: 人間が、事前確認を Step 3H だけに入れると決めた。Decision: the-precheck-runs-only-in-step-3h）。
  - premortem の順番と中身（理由: ADR-0093 の 7。premortem は今までどおり任せる前の確認の後に回す）。
  - 実行エージェントのブリーフ（`execution-brief.md`）の「データに触る前に止まる」（理由: ADR-0064 を変えない。任せた後の確認は残す）。
  - `tests/skills/test_connection_guard_structure.py` と `test_connection_boundary_structure.py` が守る規則
    （理由: `--with-connection` を書く skill は増やさない。命令は `connection` をプロセスの中で読む）。

## Architecture

設計の事前確認は、データの確かめと自己点検の2つからなる。どちらも命令が、分析設計ごとに1つの記録に書く。
`tree_io handover` とページ、任せる前のレビューは、その記録を読む。

```mermaid
flowchart TD
    A[対話エージェント<br/>skills/analysis-auto/references/handover.md<br/>Step 3H] -->|1 分析設計を書く| DC[design_io create / update]
    DC --> D[(designs/&#123;id&#125;_hypothesis.yaml)]
    A -->|2 データの確かめ<br/>分析設計の id だけを渡す| P[design_io の命令<br/>データの確かめ]
    P -->|connection を<br/>プロセスの中で読む| C[(catalog/sources/&#123;id&#125;.yaml)]
    P -->|読み取り専用<br/>列ごとの集計だけ| S[(データソース<br/>DuckDB / CSV / 費用のかかるもの)]
    P -->|上限を読む| CF[(config.yaml)]
    P -->|行数と列の集計、<br/>流さなかった理由を書く| R[(designs/&#123;id&#125;_precheck.yaml)]
    P -.->|同じ内容を返す<br/>connection は出さない| A
    A -->|3 自己点検<br/>観点ごとの結果と直し| SC[design_io の命令<br/>自己点検]
    SC -->|直しを分析設計に書く| D
    SC -->|直す前と後、範囲を変えた印、<br/>読んだ欄の digest を書く| R
    A -->|4 任せる前の確認| H[tree_io handover / render]
    H -->|記録が無い・古い分析設計を挙げる<br/>数と直しをページに出す| R
    A -->|任された確認| RV[書いていないエージェント<br/>delegated-review.md]
    RV -->|記録を読む| R
    A --> J[tree_io judge]
    J -->|範囲を変えた印があり、範囲を直すことが<br/>任されていなければ分析者に残す| R
    HK[hooks/validate-design.py] -.手で書くのを止める.-> R
```

## Domain Model

設計の事前確認は、分析設計ごとに1つの記録である。計算の点検の記録（`DesignCheck`）と同じ作りで、命令だけが書く。
クラス名は初版の案で、Story で入れるときに用語集に足す。

```mermaid
classDiagram
    class DesignPrecheck {
        <<Aggregate Root>>
        +design_id
        +probe: DataProbe
        +self_check: SelfCheck 無いことがある
        +reading(design) 済んだ・古い・足りないを読む。書かない
        +scope_changed() 直しから読む。書かない
    }
    class DataProbe {
        <<Value Object>>
        +source_ids 流したときの分析設計のデータソース
        +probed_at
        +sources: SourceProbe[]
    }
    class SourceProbe {
        <<Value Object>>
        +source_id
        +rows 流したとき
        +columns: ColumnProfile[] 流したとき
        +not_probed: NotProbed 流さなかったとき
    }
    class ColumnProfile {
        <<Value Object>>
        +name
        +min
        +max
        +nulls
        +distinct
        +values 数でない列で、種類が少ないとき
        +quartiles 数の列のとき
    }
    class NotProbed {
        <<Value Object>>
        +reason: NotProbedReason
        +estimate 上限を超えたとき
        +limit
    }
    class NotProbedReason {
        <<Value Object>>
        over_limit / no_estimate / project_not_listed / unsupported / unreadable / outside_project / hidden_file / not_a_data_file / timed_out
    }
    class SelfCheck {
        <<Value Object>>
        +design_digest 直した後の、確かめに効く欄
        +checked_at
        +items: SelfCheckItem[] 観点ごとに1つ
    }
    class SelfCheckItem {
        <<Value Object>>
        +lens: SelfCheckLens
        +result: agrees / fixed / not_checkable
        +note
        +changes: FieldChange[] 書き直しても消えない
    }
    class SelfCheckLens {
        <<Value Object>>
        denominator / grain / primary_metric / data_fit / census_inference
    }
    class FieldChange {
        <<Value Object>>
        +field
        +before
        +after
    }
    class AnalysisDesign {
        +source_ids
        +data_scope
        +methodology
        +metrics
    }
    DesignPrecheck "1" *-- "1" DataProbe
    DesignPrecheck "1" *-- "0..1" SelfCheck
    DataProbe "1" *-- "1..*" SourceProbe : データソースごとに1つ
    SourceProbe "1" *-- "0..*" ColumnProfile
    SourceProbe "1" *-- "0..1" NotProbed
    NotProbed --> NotProbedReason
    SelfCheck "1" *-- "5" SelfCheckItem
    SelfCheckItem --> SelfCheckLens
    SelfCheckItem "1" *-- "0..*" FieldChange
    DesignPrecheck ..> AnalysisDesign : id で指す。欄を覚えて古さを読む
```

| 型 | 種類 | 不変条件 |
|---|---|---|
| `DesignPrecheck` | 集約ルート | 分析設計ごとに1つ。命令だけが書く。データの確かめを必ず持ち、自己点検はデータの確かめの後にだけ書ける。済んだと読むのは、データの確かめのデータソースが分析設計の今の `source_ids` と同じで、自己点検の digest が分析設計の今の欄と同じときだけ。書けるのは分析設計が実行前の間だけ |
| `DataProbe` | 値オブジェクト | 分析設計のデータソースごとに `SourceProbe` をちょうど1つ持つ。流し直すと前のものを置き換える |
| `SourceProbe` | 値オブジェクト | 行数と列の集計を持つか、流さなかった理由を持つか、どちらか一方。`connection` の値を持たない |
| `ColumnProfile` | 値オブジェクト | 列1つの集計。ほかの列の値で分けた集計も、ほかの列の値との組も持たない。値の一覧は数でない列だけが持つ |
| `NotProbed` | 値オブジェクト | 理由は、上限を超えた、見積もりを取れない、分析者の config に無い project を指す、対応していない種類、読めなかった、catalog に書かれたパスが分析のリポジトリの外を指す、隠しファイルを指す、CSV として読む名前のファイルでない、読み取りが時間の上限までに終わらなかった、のどれか1つ。上限を超えたときは見積もりと上限を持つ |
| `SelfCheck` | 値オブジェクト | 5つの観点をちょうど1つずつ持つ。自己点検をやり直すと、結果と digest は新しいものに置き換わる。直しは消えず、観点ごとに足される |
| `SelfCheckItem` | 値オブジェクト | 結果は、分析設計どおり、直した、確かめられない、のどれか1つ。直したときは、何が食い違っていたかの文（`note`）が空でなく、直しを1つ以上持つ。確かめられないのは、データの確かめがそのデータソースを流さなかったときの、データとの照らし合わせと全数と推測統計だけである |
| `FieldChange` | 値オブジェクト | 直す前と後の値は、命令が分析設計から読んで書く。前と後は同じでない |

範囲を変えた印は保存せず、直しから読む。次のどちらかの直しを持つ分析設計は、範囲を変えたと読む。

- 観点がデータとの照らし合わせ（`data_fit`）の直し。
- どの観点でも、データソース（`source_ids`）か、数え方（`data_scope.grain`・`data_scope.denominator`）を除く範囲（`data_scope.population`、期間などほかのキー）を変える直し。
  `data_scope` は3つ以外のキーも持てるので、期間を足す直しも範囲を変える（ゲートのレビュー M1 で直した）。

直しは自己点検をやり直しても消えないので、印は分析者がその分析設計を任せるか外すまで残る。

Story 40.2 が足した決まり（図の形は変えていない）:

- 直しの欄の名前（`FieldChange.field`）は、分析設計の欄の名前である。前と後がどちらも対応の形の欄（`data_scope`、`methodology`）は、変わったキーごとに1つの直しにし、
  `data_scope.population` のように書く。範囲を変える直しは、`data_scope.grain`・`data_scope.denominator` を除く `data_scope` のキーの直しか、`data_scope` を丸ごと足す・消す直し（`data_scope`）である。
- 「確かめられない」の決まり（上の表の `SelfCheckItem`）は、自己点検がそのデータの確かめを読んだもの（`checked_at` が `probed_at` より後）のときだけ当てる。
  データの確かめを流し直すと、前の自己点検は残るが、新しいデータの確かめを読んでいないので、記録は古いと読む。
- 済んだ・古い・自己点検が無い・記録が無い（`state`）は `design_precheck.precheck_reading` が返す。40.4 の `tree_io handover` とページはこれを読む。

### 任せた記録の型に足したもの（Story 40.6）

初版の図は、任せた記録の型（`Delegation` とその中の型）を描いていない。Story 40.6 が足したものを、ここに描く。全体は [docs/ARCHITECTURE.md](../ARCHITECTURE.md) の Domain Model の全体図にある。

```mermaid
classDiagram
    class DelegationScope {
        <<Value Object>>
        gates
        fixes_scope() scope_fix を持つか
    }
    class DelegatedGate {
        <<enumeration>>
        handover_check
        scope_fix
        endings
        strength
        next_question
    }
    class DelegatedJudgment {
        <<Entity>>
        gate
        targets
        checks
        scope_changes
    }
    class ScopeChanged {
        <<Value Object>>
        target
        changes
    }
    class CheckPoint {
        <<Value Object>>
        text
        touches
    }
    class Counted {
        <<enumeration>>
        denominator
        grain
        primary_metric
        scope
    }
    class FieldChange {
        <<Value Object>>
        field
        before
        after
    }
    DelegationScope --> DelegatedGate : gates
    DelegationScope "1" *-- "0..*" DelegatedJudgment
    DelegatedJudgment "1" *-- "0..*" ScopeChanged : 範囲を変えて任せた対象の直し
    ScopeChanged "1" *-- "1..*" FieldChange : 事前確認の記録から judge が写す
    CheckPoint --> Counted : touches
```

| 型 | 種類 | 不変条件 |
|---|---|---|
| `DelegationScope` | 値オブジェクト | `scope_fix` は、`handover_check` を持つ範囲だけが持てる。範囲の直しを持つ判断は、`scope_fix` を持つ範囲だけが持てる |
| `DelegatedJudgment` | エンティティ | `scope_fix` を gate にした判断は書けない。範囲の直しを持てるのは任せる前の確認の判断だけで、対象ごとに1つまで |
| `ScopeChanged` | 値オブジェクト | 対象は判断の対象のどれか。直しを1つ以上持つ。値は `tree_io judge` が設計の事前確認の記録から写す |
| `CheckPoint` | 値オブジェクト | `scope` に触れられるのは、任せる前のレビュー（`design_review`）の点だけ |

### State Diagram

設計の事前確認の読み（`reading`）は保存せず、記録と分析設計から導く。

```mermaid
stateDiagram-v2
    [*] --> 記録が無い
    記録が無い --> 自己点検が無い: データの確かめ
    自己点検が無い --> 済んだ: 自己点検
    済んだ --> 古い: 分析設計の確かめに効く欄が変わる
    古い --> 済んだ: 自己点検（データソースが変わったら、先にデータの確かめ）
    済んだ --> [*]: 任せる前の確認に出る
```

## Sequence Diagram

```mermaid
sequenceDiagram
    actor U as 分析者
    participant A as 対話エージェント
    participant D as design_io
    participant S as データソース
    participant T as tree_io
    participant R as 書いていないエージェント
    A->>D: create（分析設計を in_review で保存）
    A->>D: データの確かめ（分析設計の id）
    D->>S: 見積もり（費用のかかるデータソースだけ）
    alt 手元のデータソース、または見積もりが上限より下
        D->>S: 列ごとの集計（読み取り専用）
        S-->>D: 行数、最小、最大、空の数、値の種類
    else 上限を超えた・見積もれない・対応していない
        Note over D: 流さず、理由を記録に書く
    end
    D-->>A: 記録と同じ内容（connection は出ない）
    A->>A: 5つの観点で自己点検
    A->>D: 自己点検（観点ごとの結果と、直しの中身）
    Note over D: 直しを分析設計に書き、直す前と後を記録に書く。<br/>データとの照らし合わせの直しは、範囲を変えたと読む
    A->>T: render / handover
    T-->>A: design_ids、事前確認の済んでいない分析設計、範囲を変えた分析設計
    alt 済んでいない分析設計がある
        A->>D: データの確かめ・自己点検をやり直す
    else 任せる前の確認が任されていない
        A->>U: 【KEEP】任せる前の確認（範囲を変えた分析設計と、直す前と後を確認の文に書く）
        U-->>A: 任せる / コメント / 外す
        Note over A,D: コメントで分析設計を直したら、記録は古くなる。<br/>自己点検をやり直してから、もう一度確認を求める
    else 任せる前の確認が任されている
        A->>R: design_review（分析設計とテーマ。事前確認の記録と handover の scope_changed はレビューが読む）
        R-->>A: 指摘
        A->>T: judge（指摘）
        T-->>A: held_back（分母・粒度・主指標に触れる指摘。範囲を変えた分析設計は、範囲を直すことが<br/>任されていなければ必ず、任されていれば論点に答えなくなる指摘が出たとき）
        A->>U: 残した分析設計だけを、戻ったときに聞く
    end
    A->>A: premortem → 任せる（今までどおり）
```

境界の補足: データソースに触るのは `design_io` のデータの確かめだけで、対話エージェントは結果だけを受け取る。
premortem、分析ノートの実行、実行エージェントの確認は、この図の後に今までどおり続く。

## Decisions

### Cross-epic decisions (links to ADR)

- [ADR-0093: 任せる前の確認の前に、対話エージェントはデータを見てよい。分析設計が答える値だけは計算しない](../adr/0093-the-dialogue-agent-may-see-the-data-before-the-check-but-not-the-answer.md):
  ADR-0007 と ADR-0063 の「確認の前にデータに触らない」を、まとめて任せる流れについて置き換える。
- [ADR-0094: データの確かめは、plugin の命令が `connection` を自分の中で読み、データソースの列ごとの集計だけを返す](../adr/0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md):
  命令は分析設計の id だけを受け取る。費用のかかるデータソースは、見積もりが上限より下のときだけ流す。
- [ADR-0095: データとの食い違いは対話エージェントが直し、範囲を変えた分析設計は、分析者が任せていなければ分析者に残す](../adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md):
  ADR-0088 の 2 に、分析者に残す条件を足す。ADR-0085 の 1 に、任せられる判断（データに合わせて範囲を直すこと）を足す。
- [ADR-0096: データの確かめは手元のデータソースを duckdb で読み、duckdb を plugin の依存に入れる](../adr/0096-the-data-probe-reads-local-sources-with-duckdb-as-a-dependency-of-the-plugin.md):
  CSV も duckdb で読む。命令が読む `connection` の形は、CSV と DuckDB のファイルの2つ。catalog に書かれたパスは分析のリポジトリの中だけを読み、隠しファイルと、CSV の名前でないファイルは読まない（Story 40.1）。
- [ADR-0098: データの確かめは BigQuery を分析者の環境の `bq` で読み、読む量の見積もりがバイトの上限より下のときだけ流す](../adr/0098-the-data-probe-reads-bigquery-through-the-analysts-bq-below-a-limit-of-bytes.md):
  BigQuery の client を依存に入れない。上限は `probe.max_bytes_processed`（バイト）で、無ければ0。読んでよい project は `probe.bigquery_projects` で、無ければ空。全部の列の集計を1つの SELECT にまとめ、その dry run を見積もりにする（Story 40.3）。

### Decision: the-precheck-runs-only-in-step-3h

- What: 設計の事前確認は、まとめて任せる流れ（Step 3H）だけに入れる。論点を1つだけ調べる巡回と、単体の `/analysis-design` は変えない。
- Why: 呼び戻しが起きるのは、分析者が席を外している Step 3H だけである。ほかの2つの流れでは、分析者が4つの確認に1つずつ答え、実行の失敗をその場で読む。
- Criteria: M1 まとめて任せる分析設計は、任せる前の確認の前に事前確認を通る（#400 のコメント）。W1 呼び戻しが減る（高、人間）。
  W2 どの流れで書いた分析設計も同じ確かめを通る（中、Claude の推測）。W3 変える手順とテストの量（中、Claude の推測）。決め手は W3 で、W1 は3案でほぼ同じだった。
- Affected modules: `skills/analysis-auto/references/handover.md`、`skills/analysis-design/SKILL.md` の Step 3H 向けの段落。
- Alternatives considered: 論点を1つだけ調べる巡回にも入れる（4つの確認は `create` の前で、記録を書く相手の id がまだ無い。順番の作り直しが要る）。
  単体の `/analysis-design` にも入れる（[ADR-0005](../adr/0005-selective-autonomous-chaining.md) の「単体の流れは変えない」に触れる）。
- Consequences: 論点を1つだけ調べる巡回と単体の流れで書いた分析設計は、事前確認の記録を持たない。同じ食い違いが起きたら issue にする。
  人間が選んだ（2026-12-13）。

### Decision: the-precheck-is-one-record-per-design-written-by-commands

- What: 確かめた結果は、分析設計ごとに1つの新しい記録（`{id}_precheck.yaml`）に置く。データの確かめを流す命令が、返った値と流さなかった理由を自分で書く。
  自己点検の結果と直しも、命令が同じ記録に書く。検証 hook が手書きを止める。記録は分析設計の欄の digest を持ち、欄が変わると古いと読む。
- Why: 対話エージェントが数を書き写すと、記録に無い数が分析者に届く。分析設計を直した後に、前の確かめが今の分析設計に当たっているかも分からなくなる。
- Criteria: M1 分析者に届く確かめの数は、命令が書いた記録からコードが出す（PRD 非機能要件）。M2 手書きを検証 hook が拒める（[ADR-0086](../adr/0086-delegation-and-reasons-are-kept-in-one-file-per-theme.md) の前例）。
  W1 分析設計を直した後、確かめが古いことが分かる（高、Claude の推測）。W2 レビューが1か所で読める（高、人間）。W3 足す型・命令・hook の量（中、Claude の推測）。決め手は W1 と W2。
- Affected modules: `src/insight_blueprint/models/`、`skills/_shared/design_io.py`、`hooks/validate-design.py`、`validate.py`。
- Alternatives considered: journal の出来事（答えの文が確かめの数を根拠として引用できてしまう）。分析設計の YAML の欄（`design_io update` が同じファイルを書く）。
  catalog のデータソース（分析設計の変更と結びつかず、自己点検の置き場が別に要る）。
- Consequences: 記録の種類が1つ増える。計算の点検の記録（`{id}_check.yaml`）と取り違えないよう、名前と用語を分ける。
  記録が読む欄の外（背景の文など）を直しても、古いとは読まない。人間が選んだ（2026-12-13）。

### Decision: handover-names-the-designs-whose-precheck-is-not-done

- What: `tree_io handover` は、設計の事前確認が済んでいない分析設計（記録が無い、自己点検が無い、古い）を挙げる。`no_data_scope` と同じ扱いで、
  挙がっている間、手順は任せる前の確認を求めない。流さなかった理由の記録と自己点検があれば、済んだと読む。
- Why: 手順の文だけでは、対話エージェントが事前確認を飛ばしても任せる前の確認に進める（ADR-0007 の Negative と同じ弱点）。
- Criteria: M1 流せないデータソースを読む分析設計も、任せる前の確認に出せる（ADR-0093 の 4）。W1 飛ばした分析設計が確認に出ない（高、Claude の推測）。
  W2 コードとテストの量（低、Claude の推測）。決め手は W1。
- Affected modules: `skills/_shared/tree_read.py`、`skills/_shared/handover.py`、`skills/analysis-auto/references/handover.md`。
- Alternatives considered: 手順の文だけにして、ページに「確かめていない」と出す。
- Consequences: 分析者のコメントで分析設計を直すたびに、自己点検のやり直しが要る。`handover` を読まずに `design_io transition` で実行へ移す道は塞がない
  （今の `no_data_scope` と同じ）。人間が選んだ（2026-12-13）。

### Decision: the-self-check-has-five-lenses

- What: 自己点検の観点は5つにする。分母、粒度、主指標（任せる前のレビューが分析設計を残す3つ）、データとの照らし合わせ（対象と期間がデータにあるか、
  使う列があるか、分母の列が0以下にならないか）、全数と推測統計（#237 の F15）。全数と推測統計に当たったら、手法は変えず、何を母集団と見るかを分析設計に書く。
- Why: レビューと同じ観点で先に直せば、残る分析設計が減る。データの確かめで行数が手に入るこの段が、対象が全件かを読める最初の所である。
- Criteria: M1 レビューが分析設計を残す3つの観点を全部持つ（#400 のコメント）。W1 レビューで残る分析設計が減る（高、人間）。
  W2 全数に推測統計を当てる分析設計に、走る前に気づける（中、Claude の推測）。W3 観点が増えて形だけになる（中、Claude の推測）。決め手は W2。
- Affected modules: 記録の型、`skills/analysis-auto/references/handover.md`。
- Alternatives considered: 4つだけにして F15 を issue に戻す。`/analysis-review` の Step 3 の観点を全部見る（書き手がレビューと同じ仕事を2回し、
  書き手の点検をレビューの代わりにしない決定と紛れる）。
- Consequences: 全数と推測統計は、任せる前のレビューの `touches` に入れない。書き手が見落とすと、誰も拾わない。F15 の元の事例は確かめていない。
  人間が選んだ（2026-12-13）。

### Decision: a-column-lists-its-values-only-when-it-is-not-numeric-and-has-twelve-or-fewer

Story 40.1 で決めた。

- What: 列の集計が値の一覧を持つのは、数でない列で、値の種類が12以下のときだけにする。文字の値は、最小・最大・一覧のどれも40字で切り、切った値は末尾に「…」を付ける。
  どちらの数も記録の型（`insight_blueprint.models.precheck` の `MAX_LISTED_VALUES` と `MAX_TEXT_LENGTH`）が持ち、超える記録は型が拒む。
  並べられない型の列（LIST、STRUCT、BLOB など）は、空の数だけを持つ。列の名前も40字で切る。
  文字の列でも、空でない値の半分以上が数に読めるときは値の一覧を持たない（`NUMERIC_TEXT_SHARE`。ADR-0094 の 3 に足した）。
- Why: 値の一覧は、分析設計が絞り込みや群に使う値（段階、区分、年度の文字列）がデータにあるかを照らすために要る。
  一方で、記録は対話エージェントの文脈とページに出る。個人を指す値や長い自由記述が、列の全部の値として記録に残ることは避けたい。
- Criteria: M1 数の列は値を並べない（ADR-0094 の 3）。W1 分析設計が使う区分の値がデータにあるかを照らせる（高、課題1）。
  W2 個人を指す値が記録に残る量（高、PM のブリーフ）。W3 決まりの数（低、YAGNI）。
  比べた案は、12以下で並べる、12以下で並べて値が1度しか出ない列は並べない、catalog の列の印（`pii`）がある列は並べない、の3つ。
  2つ目は、行が群ごとに1つの集計済みの表（civic-insight の `budget_formation` がこの形）で、群の列の値が並ばなくなり、W1 を満たさない。
  3つ目は、catalog にその印の決まりが無く、付け忘れた列を守れない。決め手は W1 で、W2 は40字の上限と12の上限で抑える。
  12 は、月と、都道府県より粗い区分が収まる数で、DesignDoc 初版の試作が使った値である。
- Affected modules: `src/insight_blueprint/models/precheck.py`、`skills/_shared/source_probe.py`。
- Alternatives considered: 値の一覧を返さない（ADR-0094 の 3 が返すと決めている）。
- Consequences: 行が12以下の表では、個人の名前の列も全部の値が記録に残る。文字の列の最小と最大は、種類の数に関わらず2つの値を記録に残す。
  catalog のデータソースが列ごとに例の値を2〜3個持つ（`/catalog-register` の Step 2a）のと同じ程度の露出で、記録は分析のリポジトリの中に留まる。
  個人を指す列を持つデータソースで困ったら issue にする。

### Decision: the-probe-refuses-a-design-it-cannot-probe-at-all

Story 40.1 で決めた。

- What: `design_io probe` は、分析設計が無い、`source_ids` が空、`source_ids` のデータソースが catalog に無い、分析が始まっている、のどれかのときは何も書かずに断る。
  データソースを読む間は `.insight/` の書き込みロックを持たず、書く前に分析設計を読み直して、`source_ids` が変わっていたら断る。
- Why: ADR-0094 の 6 が「失敗にしない」と決めたのは、データソースを流せなかったときである。分析設計の側が欠けているときは、流す相手が決まらない。
  catalog に無い id は、分析設計の書き間違いか登録の漏れで、対話エージェントがその場で直せる。
- Criteria: M1 データの確かめは、分析設計のデータソースごとに結果をちょうど1つ持つ（Domain Model の `DataProbe`）。
  M2 書けるのは分析設計が実行前の間だけ（Domain Model の `DesignPrecheck`）。W1 対話エージェントが、直せる誤りをその場で知る（中、Claude の推測）。
- Affected modules: `skills/_shared/design_precheck.py`。
- Alternatives considered: catalog に無いデータソースを「読めなかった」と記録する（登録の漏れが、ファイルが無いときと区別できない形で記録に残り、任せる前の確認まで進む）。
- Consequences: データソースを1つも持たない分析設計は、設計の事前確認の記録を持てない。Story 40.4 の `tree_io handover` は、その分析設計を挙げ続ける。

### Decision: a-fix-names-a-field-and-its-new-value-and-the-command-reads-before-and-after

Story 40.2 で決めた。

- What: 自己点検を書く命令は `design_io self-check --id <id>` で、標準入力に5つの観点の項目（`lens`、`result`、`note`、`changes`）を受け取る。
  `changes` は、分析設計の欄の名前から新しい値への対応で、`design_io update` の入力と同じ形である。命令は全部の観点の `changes` を1つにまとめ、
  `design_io update` と同じ検証（`design_io._updated`）に通して分析設計を書く。直す前と後の値は、書く前と後の分析設計（検証を通した形）を比べて命令が作る。
  項目は知らないキーを拒むので、`before`・`after`・`field`・範囲を変えた印を入力に書くと断る。`changes` に書ける欄は、分析設計の中身の欄
  （`title`、仮説と探索の問いと背景、`metrics`、`explanatory`、`chart`、`source_ids`、`methodology`、`data_scope`）に限り、`status` や `id` は断る。
  結果が `fixed` でない項目の `changes`、何も変えない `fixed`、2つの観点が同じ欄を直す入力も断る。分析設計と記録は、全部の検証の後に続けて書く（`_write_design` の `written_first`）。
- Why: 対話エージェントが前と後の値を書き写すと、記録の値と分析設計の値がずれても誰も気づけない（US-2 AC 2）。新しい値だけを受け取れば、前の値は分析設計にあるものしか記録に入らない。
- Criteria: M1 前と後の値は命令が分析設計から読む（US-2 AC 2、ADR-0095 の 2）。M2 直しは `design_io update` と同じ検証を通る（PM のブリーフ）。
  W1 対話エージェントが覚える入力の形が少ない（中、Claude の推測）。W2 ページが直す前と後を短く出せる（中、US-4 AC 2）。
  比べた案は、(a) `update` と同じ形の対応を観点ごとに受け取る、(b) `data_scope.population` のような欄の道と値の組を受け取る、(c) 先に `design_io update` で直させ、命令は前の digest との差から直しを読む、の3つ。
  (c) は、直しがどの観点のものかが分からず、最初の自己点検の前の値をどこにも持てないので M1 を満たさない。(b) は `metrics` のような並びの中を指す道の決まりが要る。
  決め手は W1 で、(a) を採った。W2 は、対応の形の欄をキーごとの直しに分けて満たす。
- Affected modules: `skills/_shared/design_io.py`、`skills/_shared/design_precheck.py`、`src/insight_blueprint/models/precheck.py`。
- Alternatives considered: 直しごとに時刻を持たせる（Domain Model の図に無く、使う読み手がまだ無い）。
- Consequences: `metrics` のような並びの欄は、1つの指標の1語を直しても、並び全体の前と後が記録に残る。ページに出すときの切り方は Story 40.4 で決める。
  自己点検の結果の種類（`agrees`・`fixed`・`not_checkable`）は、図のとおり型の中の値にし、別の型（enum）にしていない。
  対話エージェントがデータの確かめを読んだ後に、`design_io self-check` を通さず `design_io update` で範囲を直す道は塞いでいない。
  その直しは記録に残らず、範囲を変えた印も付かない（記録は古いと読むので、自己点検のやり直しは要る）。手順の文（Story 40.5）が、直しは `self-check` で書くと決める。
  分析者のコメントでの直しも `design_io update` を通る（ADR-0095 の 8）ので、命令の側では2つを見分けられない。
  `changes` に書ける欄のうち、digest に入らない欄（題、仮説と探索の問いと背景、説明変数、図の仕様）は、自己点検で直した後に `design_io update` で書き換えても、記録は古いと読まない。
  そのとき、記録の直した後の値は、分析設計の今の値と違う。直しは「自己点検がそのとき何を変えたか」の記録で、今の値は分析設計から読む（ページに出すときの扱いは Story 40.4）。
  指標の中の抽出（`metrics` の `filter` など）だけを狭める直しは、データとの照らし合わせの観点で書けば印が付き、ほかの観点で書けば付かない（初版で人間が承認した条件のとおり）。

### Decision: the-precheck-reads-as-stale-by-four-fields-and-by-the-order-of-its-two-parts

Story 40.2 で決めた。

- What: 記録が持つ分析設計の digest は、`source_ids`・`data_scope`・`metrics`・`methodology` の4つの欄から作る（`precheck_digest`）。
  US-3 AC 2 の「抽出」は `metrics` の中（`data_source`、`filter`、`grouping`）にあり、「指標」と同じ欄である。作り方は計算の点検の `design_digest` と同じで、
  検証を通した形を読むので、省いていた既定値を書き足しただけの書き込みでは変わらない。
  読み（`state`）は4つで、記録が無い（`no_record`）、自己点検が無い（`no_self_check`）、古い（`stale`）、済んだ（`done`）。古いと読むのは、
  データの確かめのデータソースが分析設計の今の `source_ids` と違うとき（先にデータの確かめが要る。`needs_probe`）、自己点検の digest が今の分析設計と違うとき、
  自己点検がデータの確かめより前のときである。`design_io probe` を流し直すと、データの確かめだけを置き換え、自己点検と直しは残す。
  `design_io self-check` は、記録のデータソースが分析設計の `source_ids` と違う間は断る。
- Why: 分析者のコメントで分析設計を直した後に、前の確かめが今の分析設計に当たっているかを読めるようにする（US-3 AC 2）。
  流し直しで自己点検を消すと、直しと範囲を変えた印も消える（US-2 AC 3）。残したまま済んだと読むと、新しいデータを見ていない自己点検が通る。
- Criteria: M1 確かめに効く欄が変わると古いと読む（US-3 AC 2）。M2 直しと印は、やり直しても流し直しても消えない（US-2 AC 3）。
  W1 背景の文を直しただけでは、やり直しを求めない（中、Decision: the-precheck-is-one-record-per-design-written-by-commands の Consequences）。
  W2 Domain Model の図を変えない（中、PM のブリーフ）。比べた案は、流し直しで自己点検を消して直しだけを別の欄に移す（図が変わる）、
  自己点検に読んだデータの確かめの時刻を持たせる（図が変わる）、今ある2つの時刻の順で読む、の3つ。決め手は W2。
- Affected modules: `src/insight_blueprint/models/precheck.py`、`src/insight_blueprint/models/check.py`（digest の作りを `fields_digest` に分けた）、`skills/_shared/design_precheck.py`。
- Alternatives considered: 説明変数（`explanatory`）と図（`chart`）も digest に入れる（AC の欄に無く、自己点検の5つの観点が読まない）。
- Consequences: 説明変数や図の仕様だけを直しても、古いとは読まない。自己点検の直しで `source_ids` を変えると、その自己点検は書けるが、記録はすぐ古いと読む。
  データの確かめと自己点検をもう一度流す（State Diagram の「データソースが変わったら、先にデータの確かめ」）。
  読めない記録は記録が無いと読み、`design_io probe` が丸ごと置き換える。その記録にあった直しと範囲を変えた印は失われる。
  記録は検証 hook が手書きを止め、`design_io self-check` は書く前に、記録がファイルから読み戻せることを確かめる（YAML が変える文字は、ファイルが返す形にしてから比べる）。
  読めなくなるのは、hook の外（シェルからの書き込み）で壊したときと、記録の型が違う版の plugin で読んだときである。

### Decision: the-precheck-runs-at-the-head-of-the-check-while-handover-names-a-design

Story 40.5 で決めた。

- What: Step 3H の事前確認は新しい番号の項目にしない。3 の **check before handing over** の中で、`no_data_scope` の次、任せる前の確認が任されているときの節の前に置く。
  `tree_io handover` の `precheck_not_done` が空でない間は、確認を求めず、レビューにも回さず、挙がった分析設計ごとに事前確認を流してから、2つの命令をもう一度流す。
  手順の中身は `handover.md` の新しい節 `#### The precheck of a design` に書く。2 の **designs** は「確認の前に premortem を回さない。データは事前確認が読むものだけ」と書く。
- Why: 初めての回も、再開した回も、分析者のコメントで分析設計を直した後も、`precheck_not_done` が同じ1つの入口で挙げる（記録が無い、自己点検が無い、古い）。
  手順が出し分ける条件を、コードの出力のキーに限れる（FLOW-0027）。
- Criteria: M1 任せる前の確認を求める前に、任せる分析設計ごとに事前確認を通す（US-1 AC 1）。M2 任された確認でも、レビューの前に事前確認を通す（US-2 AC 5）。
  W1 手順が出し分ける条件がコードの出力にある（高、FLOW-0027）。W2 ほかのファイルが指す項目の番号を変えない（中、Claude の推測。`delegation.md` が「item 3 of Step 3H」と書き、そのファイルは Story 40.6 の領分）。
  比べた案は、(a) 3 の中に置く、(b) 2 と 3 の間に新しい番号の項目を足す、(c) 見本の 6 のとおり「2b.」と書く、の3つ。(b) は W2 を満たさない。(c) は番号の項目を読む構造テストが項目として読まず、Markdown の並びにもならない。決め手は W1 で、(a) を採った。
- Affected modules: `skills/analysis-auto/references/handover.md`、`skills/analysis-auto/SKILL.md`（Gate policy の行と、その下の説明）、`skills/analysis-design/SKILL.md`（Step 2.6）。
- Alternatives considered: 2 の **designs** の終わりで分析設計を書くたびに事前確認を流す（再開した回とコメントの後の流れが別になり、`precheck_not_done` を読む段が結局要る）。
- Consequences: 手順の文は `tree_io handover` のキー `precheck_not_done`・`scope_changed`・`not_probed` を名指しする。キーを足すのは Story 40.4 で、形は 40.4 が決めたものに合わせた（`precheck_not_done` の各要素の `needs_probe` で、`design_io probe` からやり直すか `design_io self-check` だけをやり直すかを分ける）。40.4 が形を変えたら、手順の文も直す。
  チャットの確認の文に、範囲を直した分析設計と、読み取れなかったデータソースの行を足した（見本の 2）。文は `handover` の出力の `label`・`before`・`after` と `why` をそのまま書き、対話エージェントは組み直さない。
  範囲を直すことを任せる判断（`DelegatedGate` の5つ目）はまだ無い。そこで手順の文は、任せる前の確認が任されていても、`scope_changed` の分析設計を任された判断から外し、分析者に聞くと書いた（US-4 AC 3）。
  任され方の中身と、範囲を直すことも任されたときの扱いは、Story 40.6 が `delegation.md` と手順の文に書く。
  `needs_probe` が false でも、その分析設計の `design_io probe` の出力が会話に無ければ（再開した回など）、probe から流し直す。自己点検は probe が出した値を読み、ほかに値を出す命令が無いからである。流し直しても自己点検と直しは残る。
  分析者のコメントが頼んだ変更は、今までどおり `design_io update`（`/analysis-design` の Step 3b）で書く。事前確認で見つけた食い違いの直しだけを self-check の `changes` で書く。
  確認の後に premortem の結果で分析者が抽出や手法を変えた分析設計は、事前確認をやり直さずに分析へ進む（4 は 3 に戻らず、`design_io transition` は事前確認を見ない）。分析者自身の変更なので塞がない。

### Decision: a-source-not-probed-is-left-to-the-analyst

Story 40.5 で決めた。

- What: データの確かめが流さなかったデータソースがあっても、対話エージェントはその分析設計の事前確認を続ける。`.insight/config.yaml`、catalog、分析設計の `source_ids` を、読ませるために変えない。
  確認の文で、そのデータソースと理由を言う。分析者に読ませ方を聞かれたら、手順の文の表のとおり、理由ごとに分析者が直す所を言う（`project_not_listed` は一覧に project を足す、
  `limit` が0の `over_limit` は上限を書く、`limit` が1以上の `over_limit` は上限を上げるか絞ったデータソースにする、`no_estimate` は `bq` が動くか、`outside_project` はファイルを動かすか `database_path_env`、
  `unreadable` はファイルか環境変数があるか、`unsupported`・`hidden_file`・`not_a_data_file` は直す所が無い）。
  自己点検では、全部のデータソースが流れなかったときだけ、`data_fit` と `census_inference` を `not_checkable` にする（命令が求める条件のとおり）。
- Why: 上限と読んでよい project は、分析者が費用と出どころを決める欄である（ADR-0098）。対話エージェントが書き換えると、分析者の知らない読み取りが起きる（ADR-0093 の M2）。
  流せなかったデータソースを読む分析設計も、理由の記録と自己点検があれば任せる前の確認に出せる（US-3 AC 4）。
- Criteria: M1 分析者の知らないうちに大きな読み取りが起きない（ADR-0093 の M2）。W1 分析者が何を直せば読めるかを知れる（中、Story 40.3 の引き継ぎ）。
  W2 手順の文の量（低、Claude の推測）。比べた案は、表を置く、理由だけを言って直し方は言わない、の2つ。決め手は W1。
- Affected modules: `skills/analysis-auto/references/handover.md`。
- Alternatives considered: 流せなかったデータソースを読む分析設計を、事前確認の済んでいない分析設計として止める（US-3 AC 4 に反する）。
- Consequences: 表の `limit` と `estimate` は `design_io probe` の出力から読む。`tree_io handover` の `not_probed` は理由とページの文（`why`）を持ち、`limit` と `estimate` を持たないので、再開した回で直し方を聞かれたら、記録を出す `design_io probe` を流し直すことになる。
  `design_io probe` が分析設計を断ったとき（catalog に無いデータソース、`source_ids` が空）は、前者は `/catalog-register` で登録するか分析設計を外すかを分析者に聞く（登録はファイルの先頭を読むので、分析者を待つ）。
  後者は Brief から `design_io update` で `source_ids` を書いてから流し、Brief が会話に無ければ分析者に聞く。後者は事前確認の前の書き込みなので、「事前確認で見つけた食い違いの直しは self-check で書く」に当たらない。

### Decision: the-check-shows-the-precheck-of-a-design-only-once-it-is-done

Story 40.4 で決めた。

- What: `tree_io handover` の出力に3つのキーを足す。`precheck_not_done` は、記録が無い・自己点検が無い・古い分析設計ごとに `design_id`・`state`・`needs_probe` を持つ。
  `scope_changed` は、範囲を変えた印の元になった直し（`data_fit` の直しと、どの観点でもデータソースか範囲（数え方を除く `data_scope` のキー）を変える直し。`models/precheck.py` の `scope_changes`）を、
  `field`・`label`・`before`・`after` で持つ。`not_probed` は、流さなかったデータソースごとに `source_id`・`reason`・`why` を持つ。`label`・`before`・`after`・`why` はページと同じ文で、`tree_words` が作る。
  `scope_changed` と `not_probed` に出るのは、事前確認が済んだ（`done`）分析設計だけである。
  ページの任せる前の確認の節は、図の行の後に「データの確かめ」と「出す前の読み直し」の2行を足し、範囲を変えた分析設計の列の見出しに「データに合わせて範囲を直した」と付ける。
  済んでいない分析設計は、2行とも済んでいないことの文だけを出し、記録の数も印も出さない。
  直しは記録にある全部を、記録の順に出す（同じ欄を2回直したら2行）。並びの欄（`metrics`、`source_ids`、`methodology.steps`）は、出た項目と入った項目だけを出す。
  列の表は四分位を出さず、最小・最大・空の数・値の種類の数を出す。集計済みの表の主指標の列の最小と最大も、そのまま出す。
- Why: 確かめたものと確かめていないものを区別なく並べない（US-3）。数と値は記録からコードが出し、チャットの確認の文もページと同じ文を書き写す（US-4 AC 1・2）。
  `needs_probe` があれば、手順の文は「probe からやり直すか、self-check だけか」を出力から決められる。
- Criteria: M1 数と値は記録からコードが出す（US-4 AC 1）。M2 済んでいない分析設計は確認を求めない（US-3 AC 1）。W1 チャットとページが同じ文を言う（高、ADR-0063 の 5 の前例）。
  W2 直しの中で変わった所が読める（中、40.2 の引き継ぎ）。W3 見本との違いが少ない（中、人間が承認した見本）。決め手は W1。
- Affected modules: `skills/_shared/tree_read.py`（`handover`、`_handover_designs`）、`skills/_shared/handover.py`（`HandoverDesign.precheck`）、`skills/_shared/tree_render_handover.py`、`skills/_shared/tree_words.py`、`src/insight_blueprint/models/precheck.py`（`scope_changes`）。
- Alternatives considered: `precheck_not_done` を id の並びにする（手順の文がやり直す命令を決めるのに、もう一度記録を読ませることになる）。
  古い記録の数を「古い」と添えて出す（今の分析設計と合わない数が、確かめた数と同じ表に並ぶ）。並びの欄を全体で出す（指標の抽出だけを狭めた直しが、ほかの指標に紛れる）。
  集計済みの表の主指標の列の最小と最大を隠す（読み手は分析者で、値は分析のリポジトリの記録に既にある。隠しても対話エージェントの文脈からは消えない）。
  範囲を変えた印を論点ツリーのカードにも付ける（見本のページにはあったが、確認してほしい点に挙げていない。任せる前の確認の節だけで読める）。
- Consequences: 見本の行の見出し「出す前の自己点検」は、用語集が「自己点検」を分析者に見せないと決めているので「出す前の読み直し」にした（言い回しの一覧で人間が読む）。
  `handover` の出力の文は、日本語の文として手順の文がそのまま書く。BigQuery の上限はバイトで config に書くので、文は人が読む単位（1000 ごと）とバイト数を並べる。
  記録の直した後の値は、digest に入らない欄では分析設計の今の値と違うことがある。ページは直す前と後を記録から、ほかの行を分析設計から読むので、両方が並ぶ。
  レビュー（1巡目）の指摘で2つ足した。`/tree-upload` が送るページ（`render(upload=True)`）は、データの確かめの行に行数と流さなかった理由だけを出し、列ごとの最小・最大・値の一覧は出さない（そのページは分析のリポジトリの外に出るので、「読み手は分析者」の前提が当たらない）。出す前の読み直しの行の理由の文（`note`）と直す前と後は、分析設計の文と同じくそのページにも出る。理由の文に列の最小や最大が書かれていれば、それも出る（エージェントが書く文で、journal の本文と同じ扱い）。
  事前確認が済んでいない分析設計が節にあるときは、節の冒頭に「確かめ終えるまで、エージェントはこの確認への答えを求めない」の文を足す（条件は `precheck_done`。手順の文が読む `precheck_not_done` と同じ読み）。
  US-3 の見出しの「任せる前の確認に出ない」は、確認を求めないこととして読む。節には済んでいない分析設計も並び、済んでいないことだけを書く。

### Decision: fixing-the-scope-is-the-gate-scope-fix-and-it-only-widens-the-check

Story 40.6 で決めた。

- What: 5つ目の任せられる判断を `DelegatedGate.scope_fix` と名付け、`handover_check` の次に置く。分析者に見せる言葉は「データに合わせて分析の範囲を直すこと」（見本の 3）。
  `scope_fix` は自分の判断を持たない。`tree_io judge` に `gate: scope_fix` を渡すと断る。任せる前の確認の判断（`handover_check`）が、範囲を変えた印を持つ分析設計も対象にできるかを決めるだけである。
  `handover_check` を持たずに `scope_fix` を持つ範囲は、型（`DelegationScope`）が拒む。`tree_io delegate` も、手で書いた記録を読む命令も、同じ所で断る。
  4つの判断だけの既存の任せた記録は、書き換えずにそのまま読める（`scope_fix` が無い範囲は、範囲を直すことを任せていないと読む）。
- Why: ADR-0095 の 4 は、任せる前の確認を任せずにこれだけを任せることはできないと決めた。命令の検証だけに置くと、記録を読む側は組み合わせを信じられない。
- Criteria: M1 `handover_check` の無い `scope_fix` は記録に存在しない（US-5 AC 1）。M2 既存の記録が読める（ブリーフ）。W1 判断の種類を増やさない（中、Claude の推測。YAGNI）。
  比べた案は、(a) `DelegatedGate` の値にして判断は書かせない、(b) `DelegationScope` に真偽の欄を足す、(c) `scope_fix` を gate にした判断を別に書かせる、の3つ。
  (b) は ADR-0095 の 4 の「`DelegatedGate` の5つ目」と、分析者が1つの問いでほかの判断と一緒に選ぶ形に合わない。(c) は1つの分析設計を任せるのに判断が2つ要り、どちらの確かめが効くかが分かれる。(a) を採った。
- Affected modules: `src/insight_blueprint/models/delegation.py`、`skills/_shared/delegation_io.py`、`skills/_shared/tree_words.py`（`GATE_WORDS`）、`skills/analysis-auto/references/delegation.md`（問い、The judgments、The delegated gates）、`skills/analysis-auto/SKILL.md`。
- Alternatives considered: `narrow_scope` などの名前（用語集の「範囲を変えた印」「直し」と語を揃え、`scope_changed`・`scope_changes` と並べて読める `scope_fix` にした）。
- Consequences: `delegation.gates` に `scope_fix` が出るが、その名前の gate で止まる所は無い。`delegation.md` の2つの表は、その行に「自分の gate を持たない」と書く。
  断るときの文は pydantic の文がそのまま出る（ほかの範囲の検証と同じ）。

### Decision: judge-refuses-a-narrowed-design-and-handover-names-whom-the-analyst-is-asked-about

Story 40.6 で決めた（`tree_io judge` で断ることは PM の決定）。

- What: `tree_io judge` は、任せる前の確認の判断の対象に、範囲を変えた印を持つ分析設計があり、効いている範囲に `scope_fix` が無ければ、判断を断って何も書かない（`left_for_analyst` の分析設計を断るのと同じ形）。
  印は `precheck_reading(...).scope_changed` で読み、事前確認が古くなった分析設計でも印があれば断る。
  `tree_io judge` は、設計の事前確認が済んでいない分析設計（記録が無い・読めない、自己点検が無い、古い）を対象にした任せる前の確認の判断も断る。`scope_fix` が任されていても同じである。
  読めない記録は記録が無いと読まれ、印も読めなくなるので、済んだ分析設計だけを判断の対象にする（レビュー1巡目の指摘。PM が決めた）。
  `tree_io handover` は新しいキー `ask_analyst` を返す。任せる前の確認が任されていても分析者に聞く分析設計を、理由（`why`）と一緒に挙げる。
  理由は `left_for_analyst`（レビューが止めた）と `scope_changed`（範囲を変えた印を持ち、`scope_fix` がいま効いていない）の2つで、両方のこともある。
  規則は `HandoverDesign.asked` の1か所に置き、`tree_io handover` の出力とページの節が同じ読みを使う。手順の文（`handover.md` の 3、`delegation.md` の The check before handing over）は `ask_analyst` だけを読む。
- Why: US-4 AC 3 を手順の文ではなくコードで守る（FLOW-0027）。手順の文が `scope_changed` と `delegation.gates` を自分で組み合わせると、片方を読み落とした回で、範囲を変えた分析設計がレビューだけで任される。
- Criteria: M1 `scope_fix` が任されていないとき、範囲を変えた分析設計は、分析者を通らずに任された判断で任されない（US-4 AC 3）。M2 手順の文が出し分ける条件がコードの出力にある（FLOW-0027）。
  W1 ページとチャットが同じ分析設計を挙げる（高、ADR-0063 の 5 の前例）。W2 足すキーの数（中、YAGNI）。
  比べた案は、(a) 断る + `ask_analyst`、(b) 初版の案のとおり判断は書かせて `held_back` と `held_for` に入れる、(c) 断るだけで、手順の文が `scope_changed` と `delegation.gates` を組み合わせる、の3つ。
  (b) は、レビューが通った分析設計が `held_back` に入り、通ったかを点から読む今の規則（`JudgmentCheck.passed`）と別の理由が要る。(c) は M2 を満たすが W1 が弱く、ページの節が同じ読みを別に持つ。決め手は M2 と W1 で、(a) を採った。
- Affected modules: `skills/_shared/delegation_io.py`（`judge`）、`skills/_shared/handover.py`（`AskWhy`、`HandoverDesign.ask`・`asked`）、`skills/_shared/tree_read.py`（`_handover_designs`、`handover`）、
  `skills/_shared/tree_render_handover.py`、`skills/analysis-auto/references/handover.md`、`skills/analysis-auto/references/delegation.md`。
- Alternatives considered: `left_for_analyst` に範囲を変えた分析設計も入れる（そのキーは「レビューが止めた」を意味し、`delegation.md` がレビューの点を分析者に言う所で読む）。
- Consequences: `ask_analyst` の `scope_changed` は、事前確認が済んだ分析設計だけを挙げる（`scope_changed` のキーと同じ。済んでいない分析設計は `precheck_not_done` が先に止める）。
  `tree_io judge` はそれより厳しく、古くなった記録の印でも、事前確認が済んでいない分析設計でも断る。Story 40.5 が手順の文で決めた「`precheck_not_done` の間は確認もレビューも求めない」を、判断を書く命令でも守る形になった。
  事前確認を流さずに任せる前の確認を判断していた Epic 39 のテストは、fixture に事前確認を足した（`tests/tree_io/_support.py` の `prechecked`）。確かめる内容は変えていない。任せることをやめた後（`scope_fix` が効いていない）は、範囲を変えた分析設計がまた挙がる。
  ページの節は、任せる前の確認が任されていないテーマでも、範囲を変えた分析設計を「任されていても分析者に聞く」と挙げる（文は条件の形で書いた）。
  Story 40.5 が Decision: the-precheck-runs-at-the-head-of-the-check-while-handover-names-a-design の Consequences に書いた「`scope_changed` の分析設計を任された判断から外す」は、この決定で `ask_analyst` を読む形に置き換えた。
  任せること自体（`design_io transition --target analyzing`）は判断の id を求めない。これは Epic 39 からの作りで、この Story は変えていない。
  塞いでいない穴が2つある。1つ目: `design_io probe` は読めない記録を置き換える（Story 40.2）。置き換えると直しが消え、分析設計はもう狭まっているので、次の自己点検では範囲を変えた印が付かない（#443）。
  2つ目: 判断を書いた後に自己点検で範囲を直すと、判断は範囲の直しを持たないまま、その分析設計を任せられる（#444）。

### Decision: a-point-of-a-design-review-may-touch-the-scope

Story 40.6 で決めた。

- What: レビューの点が触れるもの（`Counted`）に `scope` を足す。分析設計の期間や対象が、結んだ論点に答えなくなる点に付ける（範囲を直した分析設計に限らない）。`scope` に触れられるのは任せる前のレビュー（`design_review`）の点だけで、結果のレビューと穴探しの点に付けると断る。
  `scope` に触れる点がある分析設計は、分母・粒度・主指標に触れる点がある分析設計と同じく通らず、`held_back` と `left_for_analyst` に入る。
- Why: ADR-0095 の 6 は、範囲を直すことも任されたとき、論点に答えなくなる点が出た分析設計を分析者に残すと決めた。通ったかは点の `touches` から読む（ADR-0088 の 5）ので、その点を表す値が要る。
- Criteria: M1 論点に答えなくなる点が出た分析設計が残る（US-5 AC 2）。M2 通ったかを文で決めない（ADR-0088）。W1 結果のレビュー（ADR-0089）の残し方を変えない（高、Epic の範囲外）。
  比べた案は、(a) `Counted` に `scope` を足し `design_review` に限る、(b) `Counted` に足して全部の確かめで使えるようにする、(c) 足さずに `primary_metric` に寄せて書かせる、の3つ。(b) は W1 を満たさない。(c) は範囲の話を主指標と読ませ、戻ったときの画面で理由が分からない。(a) を採った。
- Affected modules: `src/insight_blueprint/models/delegation.py`（`Counted`、`JudgmentCheck`）、`skills/analysis-review/references/delegated-review.md`（`touches` の表）。
- Alternatives considered: `scope` を、範囲を変えた印を持つ分析設計の確かめだけに限る（レビューが、印の無い分析設計の対象や期間が論点に合わないと気づくこともあり、残して困らない）。
- Consequences: レビューのブリーフ（`delegated-review.md`）には `touches` の表の行だけを足した。レビューが事前確認の記録（直す前と後）を読む手順は Story 40.7 が書く。それまでは、レビューは分析設計と論点から `scope` を判断する。

### Decision: the-judgment-keeps-the-fixes-and-the-page-lists-a-narrowed-hand-over-first

Story 40.6 で決めた。

- What: 範囲を変えた印を持つ対象を含む任せる前の確認の判断は、対象ごとに範囲の直し（`scope_changes`。欄、直す前、直した後）を持つ。`tree_io judge` が書くときに設計の事前確認の記録（`models/precheck.py` の `scope_changes`）から写し、入力からは受け取らない。
  戻ったときの画面（節「任されて決めたこと」）は、範囲を直して任せた分析設計（レビューが通ったもの）の判断を最初に並べ、表の上に「{判断の id} {分析設計の id} {欄}: {直す前} → {直した後}」の行を全幅で出す。
  その後は今までどおり、通らなかった判断、任されて任せた分析設計、たたんだ判断の順である。「何を決めたか」の分析設計の id には「（データに合わせて範囲を直した）」と付ける。文は `tree_words.change_label`・`change_texts` で作り、任せる前の確認の節とチャットの確認の文と同じになる。
- Why: US-5 AC 3 と ADR-0095 の 6 は、任された判断の理由に直す前と後の値を書くと決めた。判断の理由の文（`JudgmentReason`）に対話エージェントが書くと、値を書き写すことになり（ADR-0095 の 2 に反する）、文の中の年度が、引用した journal の出来事に無い数として検査に落ちる（`tree_check.check_reason`）。
- Criteria: M1 直す前と後の値を対話エージェントが書かない（ADR-0095 の 2）。M2 戻ったときの画面に直す前と後が出る（US-5 AC 3）。W1 判断を書いた時点の値が残る（高、ADR-0095 の 6 の文）。W2 足す型の量（中、YAGNI）。
  比べた案は、(a) `tree_io judge` が判断に写す、(b) 判断には何も足さず、画面を作るときに事前確認の記録から読む、(c) 理由の文に書かせる、の3つ。(c) は M1 を満たさない。
  (b) は W2 で勝つが、読めなくなった記録を `design_io probe` が置き換えると直しが消え、判断の後の値で画面が変わる。決め手は W1 で、(a) を採った。
- Affected modules: `src/insight_blueprint/models/delegation.py`（`ScopeChanged`、`DelegatedJudgment.scope_changes`）、`skills/_shared/delegation_io.py`、`skills/_shared/tree_words.py`（`judgment_rows`）、`skills/_shared/delegated_words.py`（`JudgmentRow.scope_changes`、`judgments_html`）。
- Alternatives considered: 直す前と後を表の「何を決めたか」のセルに出す（実物の FISCAL のページで試した。ほかの判断の確かめの文が長く、セルの幅が数文字になって読めなかった）。
  通らなかった判断を、範囲を直して任せた判断より先に並べる（範囲を直して任せた分析は、分析者が読んでいない範囲でもう走っている。ADR-0095 の 6 も先に並べると書いている）。
- Consequences: Domain Model に `ScopeChanged` が増えた。範囲の直しを持つ判断は、`scope_fix` を持つ範囲だけが持てる（型が拒む）。
  レビューが止めた分析設計の直す前と後は、戻ったときの画面の一覧には出さない（任せていないので、任せる前の確認の節で読む）。
  報告書の付録の表（`row_cells`）には印の言葉だけが出て、直す前と後は出ない。
  節「任されて決めたこと」の表は、確かめの文が長い判断があると、ほかの列が狭くなる。Epic 39 からの作りで、この Story は直していない。

### Decision: the-review-reads-the-record-and-takes-the-narrowed-designs-from-handover

Story 40.7 で決めた。

- What: 任せる前のレビュー（`delegated-review.md` の `design_review`）は、データの確かめの値と直す前と後の値を、設計の事前確認の記録のファイル（`.insight/designs/{id}_precheck.yaml`）から読む。
  範囲を変えた分析設計がどれかは `tree_io handover --theme` の `scope_changed` から読み、記録の直しから自分で導かない。直した分析設計が結んだ論点に答えなくなる点には `touches: ["scope"]` を付ける。
  記録から分析設計が答える値を計算せず、列の最小・最大・四分位を、どの表でも点の文に書かない（ADR-0093。1行1群の表ではどれも群の値で、表が1行1群かはコードの出力に無い）。レビューの例の JSON に `scope` の点を1つ足し、3つの値を固定していた構造テストを4つに直した。
  対話エージェントはレビューのエージェントに、分析設計に加えてテーマを渡す（`delegation.md` の The check before handing over の 1）。
- Why: US-4 AC 4 は、レビューがデータの確かめの値と直す前と後の値を分析設計と照らすと決めた。`tree_io handover` の出力には列の集計が無く、記録には範囲を変えた印が無い（印は保存せず、直しから読む）。
- Criteria: M1 データの確かめの値と直す前と後の両方を読む（US-4 AC 4）。M2 手順の文が出し分ける条件がコードの出力にある（FLOW-0027）。W1 足す命令の数（中、YAGNI）。
  比べた案は (a) 記録のファイルと `handover` の `scope_changed`、(b) `handover` の出力だけ、(c) 記録を読む命令（`design_io checked` の形）を足す、の3つ。(b) は M1 を満たさない。(c) は W1 で負ける。そのうえ、レビューに要る範囲を変えた印は、命令を足しても `handover` にしか出ない。
  記録のファイルだけを読んで印を導かせる案は M2 を満たさない（印の規則がレビューの文にもう1つできる）。(a) を採った。
- Affected modules: `skills/analysis-review/references/delegated-review.md`、`skills/analysis-auto/references/delegation.md`、`skills/analysis-auto/references/handover.md`（The precheck of a design の最後の箇条）。
- Alternatives considered: レビューのブリーフに記録の値を対話エージェントが書き写して渡す（ADR-0095 の 2 の「値を書き写さない」に反する）。
- Consequences: レビューのエージェントは記録の列の最小・最大を文脈に持つ。集計済みの表では2つの群の値なので、点の文に書かないことを手順の文で止める。コードでは止めていない。
  読んだ記録が古いことは、レビューの前に `precheck_not_done` が空になるまで回さない手順と、`tree_io judge` が済んでいない分析設計を断ることで防ぐ。

### Decision: the-flow-test-chains-the-commands-the-procedure-calls

Story 40.7 で決めた。

- What: 通しのテストは `tests/integration/test_handover_precheck_flow.py` に置く。合成のテーマ lib-handover（LIB-H03〜H05、データソースは CSV）で、手順の文が示す probe と self-check をそのまま流し、`tree_io render`・`handover`・`delegate`・`judge`・`design_io transition` を手順の順につなぐ。
  確かめるのは命令の間でだけ起きる食い違いである: `handover` の `precheck_not_done` と `needs_probe` から事前確認を流すと空になるか、レビューのブリーフが名指す記録の直す前と後が `handover` の `scope_changed` と判断の `scope_changes` と同じか、`ask_analyst` の分析設計が `tree_io judge` が断る分析設計と同じか、レビューのブリーフの例の形の点を `tree_io judge` がそのまま受け取るか、任せた後に記録が古くならないか。`scope_fix` を任せるときと任せないときの両方を通す。
- Why: ADR-0090。Story ごとのテストは命令を1つずつ確かめ、ある命令の出力のキーを次の命令と手順の文が読めるかは確かめていない。
- Criteria: M1 手順が命令を呼ぶ順に呼ぶ（ADR-0090）。W1 Story ごとのテストを繰り返さない（ブリーフ）。W2 手順の文を変えたらテストが落ちる（高、ADR-0010）。
  レビューの点は手順の文の例の JSON から作り、判断の理由は `delegation.md` が示す判断から作る。古いブリーフ（Story 40.7 の前）では2件が落ちることを確かめた。
- Affected modules: `tests/integration/test_handover_precheck_flow.py`。
- Alternatives considered: `tests/tree_io/test_scope_fix.py` の fixture `narrowed` から作る（手順の文の probe と self-check を流さず、命令を直に呼ぶ。手順の文との食い違いを拾えない）。
- Consequences: 対話エージェントが手順の文のとおりに動くかは、このテストでは確かめない。Epic のゲートの実データの段で確かめる。

### Decision: a-read-past-its-time-is-left-unread-as-timed-out

Story 40.7 で決めた（40.3 のレビューの N-4。PM が DA で決めた）。

- What: `design_io probe` は、手元のデータソース（DuckDB・CSV）の読み取りを1つあたり300秒で止める（DuckDB の `interrupt`。文字コードを写す段も同じ締め切りを見る）。BigQuery は今までの `bq` の時間（本番の問い合わせは900秒）のまま、時間切れを同じ理由にする。DuckDB は文の走っていないときに来た `interrupt` を捨てるので、締め切りの後は読み終えるまで `interrupt` を打ち直す。
  時間切れのデータソースは流さず、理由 `timed_out`（`NotProbedReason` に足した）を記録に残す。命令は失敗にしない。上限は固定で、設定にしない（定数は `source_probe.py` の `LOCAL_READ_SECONDS`・`BIGQUERY_READ_SECONDS` の1か所に置き、理由の文の分はこの定数から組む）。
- Why: `bq` には時間の上限があったが、手元のデータソースには無く、大きいファイルで命令が戻らなかった。
- Criteria: M1 命令がいつか戻り、データソースを流さずに理由を残す（N-4、US-1 AC 5）。W1 分析者が読む理由の文と、`handover.md` の理由の表が正しい（高、Claude の推測）。W2 足す型と設定の量（中、YAGNI）。
  上限の決め方は固定と設定（`probe.max_seconds`）を比べ、W2 で固定を採った。流さなくても任せる前の確認に出せる（US-3 AC 4）ので、回は止まらない。
  記録に残す理由では、`timed_out` を足す案と、`unreadable`・`no_estimate` を使い回す案を比べた。使い回すと、理由の文（「ファイルか表が無い」「見積もれなかった」）と理由の表（分析者が直す所）が誤る。決め手は W1。
- Affected modules: `src/insight_blueprint/models/precheck.py`、`skills/_shared/source_probe.py`、`skills/_shared/tree_words.py`、`skills/analysis-auto/references/handover.md`（理由の表）、ADR-0098（決定の 8 を足した）。
- Alternatives considered: 分析設計1つ全体で上限を持つ（データソースの数で待つ時間が変わるが、どのデータソースで止めたかが記録に残らない）。
- Consequences: Domain Model の `NotProbedReason` に `timed_out` が増えた（人間の承認が要る）。BigQuery の本番の問い合わせの時間切れは、今まで `unreadable` だった。
  上限より大きいが正しいデータソースは、毎回流れない。理由の文に分を出すので、分析者には分かる。困る利用者が出たら設定にする。
  dry run と schema の時間切れは、今までどおり `no_estimate` である。BigQuery の時間切れは `bq` のプロセスを止めるだけで、job は BigQuery の側で走り続け、`--maximum_bytes_billed` の上限までは課金されうる。

## Test Design Matrix

| Story \ Layer | Unit | Integration | E2E |
|---|---|---|---|
| Story 40.1 | ✓ | ✓ | —（命令を呼ぶ skill がまだ無い。流れを通すテストは Story 40.7） |
| Story 40.2 | ✓ | ✓ | —（命令を呼ぶ skill がまだ無い。流れを通すテストは Story 40.7） |
| Story 40.3 | ✓ | ✓ | —（命令を呼ぶ skill がまだ無い。実際の BigQuery での確かめは #441 に回した） |
| Story 40.4 | ✓ | ✓ | —（`tree_io handover` を読む手順の文は 40.5。流れを通すテストは Story 40.7） |
| Story 40.5 | ✓ | ✓ | —（手順の文だけを変えた。Step 3H の流れを端から端まで通すテストは Story 40.7） |
| Story 40.6 | ✓ | ✓ | —（合成のテーマと civic-insight の写しで、delegate・judge・handover・ページを命令でつないで確かめた。Step 3H の流れを端から端まで通すテストは Story 40.7） |
| Story 40.7 | ✓ | ✓ | —（手順の文と命令を合成のテーマでつないで確かめた。対話エージェントが手順の文のとおりに動くかは、Epic のゲートの実データの段で確かめる） |
| Story をまたぐ流れ | —（通しテストは Integration に書く） | ✓ | —（`tests/integration/test_handover_precheck_flow.py` が手順の順に命令をつなぐ。対話エージェントを走らせる通しは、Epic のゲートの実データの段で確かめる） |

## Story Timeline

- 2026-12-13 — 初版: 人間が論点を決めた（確認の前に見てよい範囲、確かめを流す方法、流れ、記録の置き場、`handover` の止め方、直す範囲、自己点検の観点）
- 2026-12-13 — 人間が見本を読んだ: 指摘 1 件（今直した 1 件。範囲を変えた分析設計も任せられるよう、任せられる判断を1つ足した。ADR-0095 の 4〜6、US-5、Story 40.6）。Domain Model 図と、範囲を変えた印を付ける条件は承認
- 2026-12-13 — 人間が初版と Domain Model 図を承認した
- 2026-12-13 — Story を起票した（#434〜#440）。40.6 は戻ったときの画面の行が 40.4 と重なるので波4に、40.7 は波5に移した
- 2026-12-13 — Story 40.1 completed: `design_io probe` が、手元のデータソース（DuckDB のファイル、CSV）の行数と列の集計を `{id}_precheck.yaml` に書く。検証 hook が記録への手書きを止める。duckdb を plugin の依存に入れた（ADR-0096）。civic-insight のデータソース `civic-watch-budget-formation` に流し、行数 42 と `fiscal_year` の最小・最大 2026 が記録に出ること、`connection` の値が出力と記録に出ないこと、DuckDB のファイルが変わらないことを確かめた
- 2026-12-13 — Story 40.1: Domain Model 図に `NotProbedReason` を足した（流さなかった理由の種類を、`NotProbed` の中の文字列から別の型に分け、`outside_project`・`hidden_file`・`not_a_data_file` を足した）
- 2026-12-13 — Story 40.1: バグ・セキュリティのレビューの指摘で、ADR-0094 の 3 に、承認の後に1文足した（文字の型に入った数は値の一覧を返さない。返す値を減らす向き）。ADR-0096 の 6〜8 も同じレビューと自動のセキュリティレビューの指摘で足した（PM の判断）
- 2026-12-13 — Story 40.2 completed: `design_io self-check` が、5つの観点の自己点検と直しを `{id}_precheck.yaml` に書く。直しは欄と新しい値だけを受け取り、直す前と後は命令が分析設計から読む。記録の読み（`precheck_reading`）が、済んだ・古い・自己点検が無い・記録が無いと、範囲を変えた印を返す。Domain Model の図の形は変えていない。civic-insight の FISCAL-H01 の写しで、データの確かめ（3つのデータソース）→ 自己点検 → 直しのある自己点検 → やり直し → 流し直しを通し、直しと印が残ること、流し直しの後は古いと読むことを確かめた
- 2026-12-13 — Story 40.2: バグ・セキュリティのレビューの指摘（Low 3件）で、データの確かめの時刻を書き込みのロックの中で取り、読めない記録を `design_io probe` が置き換えるようにし、digest に入らない欄の直しの読み方を Decisions に書いた
- 2026-12-13 — Story 40.2: 2巡目のレビューの指摘（Low 1件）で、`design_io self-check` が、直した値をファイルが返す形にしてから比べ、読み戻せない記録を書く前に断るようにした（YAML が U+0085 を空白に変えるので、命令だけで記録を読めなくできた）
- 2026-12-13 — Story 40.1: 2巡目のレビューで、ADR-0096 と ADR-0094 の Negative を実際の振る舞いに合わせた（全部の列が文字の CSV は1行目を必ず見出しと読む。パーセントと通貨記号の付いた数は値の一覧に出る）
- 2026-12-13 — 人間が Story 40.1 の Domain Model 図の変更（`NotProbedReason`）を承認した
- 2026-12-13 — Story 40.3 completed: `design_io probe` が BigQuery のデータソースを、分析者の環境の `bq` で、dry run の読む量が `probe.max_bytes_processed` より下のときだけ流す。上限以上は見積もりと上限を、見積もりを取れなければ理由を記録に残す（ADR-0098）。`bq` は差し替えのテストだけで確かめた
- 2026-12-13 — Story 40.3: 実データで使ってみる段を省いた（この Mac の gcloud の認証が切れていて、dry run も流せなかった。Epic のゲートの前に、BigQuery を持つ人が公開データセットか自分の表で確かめる。確かめられなければ BigQuery を「対応していない」に戻す）
- 2026-12-13 — Story 40.3: push の後の自動のセキュリティレビューの指摘で、読んでよい BigQuery の project を分析者の config（`probe.bigquery_projects`）に書く形を足した。一覧に無い project は `bq` を呼ばずに `project_not_listed` と記録する。Domain Model 図の `NotProbedReason` に `project_not_listed` を、ARCHITECTURE の全体図に `ProbeConfig`（`PremortemConfig` と同じ置き場）を足した
- 2026-12-13 — 人間が Story 40.3 の Domain Model 図の変更を承認した（`NotProbed` の `estimate` の条件の文を「上限を超えたとき」に直した。`NotProbedReason` に `project_not_listed` を足した）
- 2026-12-13 — 人間が ARCHITECTURE の全体図の `ProbeConfig` の箱を承認した
- 2026-12-13 — 人間が、BigQuery を実際の BigQuery で確かめないまま出すと決めた（確かめる人がいない。ADR-0094 の Negative と ADR-0098 を書き換えた。確かめは #441）
- 2026-12-13 — Story 40.4 completed: `tree_io handover` が、設計の事前確認の済んでいない分析設計（`precheck_not_done`）、範囲を直した分析設計の直す前と後（`scope_changed`）、流さなかったデータソースの理由（`not_probed`）を返す。任せる前の確認の節に、データの確かめと出す前の読み直しの2行と、範囲を直した印を足した。civic-insight の FISCAL の写し（FISCAL-H12・H13）で probe → self-check → handover → ページを通した
- 2026-12-13 — Story 40.4: バグ・セキュリティのレビュー（1巡目、Medium 1件・Low 3件）の指摘で、アップロードするページに列の値を載せず、確かめ終えていない分析設計があることを節の冒頭で言うようにした。2巡目は「マージ可」（Low 2件は同じ Story で直した）
- 2026-12-13 — Story 40.5 completed: Step 3H の check before handing over が、`tree_io handover` の `precheck_not_done` が空になるまで確認もレビューも求めず、新しい節 The precheck of a design が分析設計ごとに `design_io probe` と `design_io self-check` を通す。データの確かめの後の直しは self-check の `changes` で書き、`design_io update` で直さない。設計が答える値は計算しない。全件に検定を使う分析設計は手法を変えずに母集団を書く。自己点検はレビューの代わりにしない。合成のテーマ（LIB、データソースを CSV で登録）で、手順の文が見せる probe と self-check の入力をそのまま流し、`state: done`・`scope_changed: true` と直す前と後が記録に残ること、記録にファイルのパスが出ないことを確かめた。`handover` のキーは Story 40.4 が足すので、`precheck_not_done` で止まることはまだ確かめていない
- 2026-12-13 — Story 40.5: バグ・セキュリティのレビュー（1巡目、Medium 3件・Low 8件）の指摘で、再開した回は probe から流し直す、任された確認でも範囲を直した分析設計は分析者に聞く、コメントの変更は `design_io update` で書き食い違いの直しだけを self-check で書く、と手順の文を直した。流さなかった理由の表を、コードの理由に合わせた
- 2026-12-13 — Story 40.5: 実データで使ってみる段を省いた（変えたのは手順の文だけで、命令は 40.1・40.2 が civic-insight で確かめた。手順の文のとおりに対話エージェントが動くかは、Epic のゲートの前に確かめる）
- 2026-12-13 — Story 40.6 completed: 任せられる判断に `scope_fix`（データに合わせて分析の範囲を直すこと）を足した。任せる前の確認と一緒にだけ任せられる。任されていなければ、`tree_io judge` が範囲を変えた分析設計を断り、`tree_io handover` の `ask_analyst` とページの節が、分析者に聞く分析設計を理由と一緒に挙げる。任されていれば、レビューを通して任せ、判断が直す前と後を持ち、戻ったときの画面が最初に並べる
- 2026-12-13 — Story 40.6: Domain Model に `ScopeChanged`（任された判断が持つ範囲の直し）と、`Counted` の `scope` を足した。初版の図に無い型なので、人間の承認が要る
- 2026-12-13 — Story 40.6: 実データで使ってみた（civic-insight の FISCAL の写し。記録はどちらのリポジトリにも残していない）: 範囲を試しに直した FISCAL-H13 を、`scope_fix` を任せないときと任せたときで delegate・judge・handover・ページまで通した。findings 1 件（Story で直した 1 件: 直す前と後を表のセルに出すと読めなかったので、表の上の一覧にした）。3つの判断だけの既存の任せた記録は、そのまま読めた
- 2026-12-13 — 人間が実物の画面と言い回しの一覧を読んだ: 指摘 0 件（読んだのは任せる前の確認の節。FISCAL の写しと、合成の分析設計で描いた流さなかったデータソースと済んでいない状態、`tree_words.py` の言い回しの一覧）
- 2026-12-13 — 人間が Story 40.6 の Domain Model 図の変更（`DelegatedGate.scope_fix`、`ScopeChanged`、`DelegatedJudgment.scope_changes`、`Counted.scope`）を承認した
- 2026-12-13 — Story 40.7 completed: 任せる前のレビューが設計の事前確認の記録（データの確かめの値と直す前と後）を読み、範囲を変えた分析設計を `tree_io handover` の `scope_changed` から読んで、結んだ論点に答えなくなる点に `touches: ["scope"]` を付ける。Step 3H の流れを事前確認からページまでつなぐ通しのテストを置いた（ADR-0090）。`design_io probe` は時間の上限を超えたデータソースを `timed_out` で流さない（40.3 のレビューの N-4）
- 2026-12-13 — Story 40.7: Domain Model の `NotProbedReason` に `timed_out` を足した（PM が人間の承認を取る）
- 2026-12-13 — Story 40.7: 実データで使ってみた（civic-insight の FISCAL の写し。どちらのリポジトリも変えていない）: 書いていないエージェントにレビューのブリーフだけを渡し、FISCAL-H12・H13 をレビューさせた。記録の `probe.sources` と直しの直す前と後を読み、`scope_changed` から FISCAL-H13 を拾い、直した後の範囲が論点 Q12 に答えるかを判断した。findings 1 件（Story で直した 1 件: 結んだ論点の問いを読む命令がブリーフに無く、エージェントが命令を探した。`tree_io get` の `question` を読むと書いた）
- 2026-12-13 — 人間が Story 40.7 の Domain Model 図の変更（`NotProbedReason` に `timed_out`）を承認した
- 2026-12-13 — Epic のゲート: レビュー2観点の指摘を直した（コード品質 5 件のうち 4(a) まで、バグ M1 の data_scope の道、L3、L4）。methodology と metrics の道は #446、BigQuery の2点は #441 に回した
- 2026-12-13 — 人間が、Epic のゲートの直しで ARCHITECTURE の全体図に足した `PrecheckReading` と `DonePrecheck` を承認した
- 2026-12-13 — Epic のゲート: AC 21 個のチェックを付けた。US-1 AC 5 の文を、Story 40.7 で入れた読む時間の上限（ADR-0098 の 8）に合わせて直した
- 2026-12-13 — 実データで使ってみた（civic-insight の FISCAL。H17・H18 を任せる前に戻し、H17 にデータに無い期間を仕込んだ）: findings 3 件（Epic で直した 0 件。F-1 は手順の文どおりで直さない、F-2 は振り返りの反映の案、F-3 は #448）。通らなかった道: 範囲を直すことを任せたときの judge とレビュー（準備で委任を止めたため）、not_probed の理由（timed_out と BigQuery）
