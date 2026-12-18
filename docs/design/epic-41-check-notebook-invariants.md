# Epic 41: notebook を走らせるたびに、数の不変条件と検算を機械で確かめる

## Background

本書がこの Epic の要求と背景の正本（[FLOW-0001](../adr/flow/0001-designdoc-owns-requirements.md)）。
Epic issue（[#462](https://github.com/etoyama/insight-blueprint-skills/issues/462)）には要約と本書へのリンクだけを置く。

- 解く課題: 分析者は、notebook が出した数を分析ノートで読んで結論を出す。分析設計どおりに計算していても、数がもっともらしく間違っている結果は、
  今はどの段も止めない。
  - 課題1: 結合で行が増えた、欠損を黙って落とした、分母に別の集合を置いた、という誤りに気づく段が無い。
    計算の点検は分析設計に書いたことと notebook の計算が同じかだけを見て、数が正しいかは確かめない
    （[ADR-0070](../adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md) の 1）。
    点検エージェントはコードを読むだけで、値を計算し直さない。
  - 課題2: 数を確かめる手段が LLM の読みしか無く、毎回は回らない。結果のレビュー
    （[ADR-0071](../adr/0071-a-difference-is-shown-before-reading-and-the-review-of-a-result-is-narrowed.md)）は分析者が受けると決めたときだけ回る。
    notebook は直すたびに走らせ直すので、確かめは実行のたびに要る。
  - 課題3: 数のズレが見つかっても、直るのは分析者が読んだ後になる。エージェントは食い違いを自動で直さない（ADR-0071 の 5）ので、
    結合に `validate=` を足せば済む誤りでも、分析者が「計算し直させる」と答えるまで残る。
  - 課題4: `.insight/` の中身を外へ送る前に、出力に認証情報や個人情報が混ざっていないかを見るのは人の目だけである。
    今の守りは notebook の契約の「Security」の文と、送る前の承認（[ADR-0016](../adr/0016-approval-before-external-send.md)）しか無い。
- PRD の要件: [docs/PRD.md](../PRD.md) のコアバリュー「notebook 契約 & lineage」と、
  非機能要件「分析者に届く数と結論は、記録に書いてあるものに限る」。
- 既存手段が不十分な理由:
  - `tracked_pipe` は段ごとの `rows_before` と `rows_after` を `StepRecord` に持つ（`src/insight_blueprint/lineage/tracker.py`）。
    ただし `StepRecord` にはどの cell の段かを示す欄が無い。lineage の cell が mermaid に書き出すだけで、行数を機械は読まない。
  - verdict の `sample_size`・`interval`・`groups` は任意の項目で、分析ノートとレポートは並べるだけである
    （[ADR-0013](../adr/0013-verdict-metric-optional-items.md)）。値と区間、値と判定の線が矛盾していても、誰も照らさない。
  - データの確かめ（[ADR-0094](../adr/0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md)）は行数と列の集計を記録に持つ。
    取るのはまとめて任せる流れだけで、分析の後の数とは照らさない。
  - データの範囲は文で書く（[ADR-0066](../adr/0066-a-design-may-state-its-population-grain-and-denominator.md)）。
    機械で確かめられるのは「あるか」「同じ文字か」だけで、文から不変条件は導けない。
  - verdict は notebook の verdict の cell が書く。エージェントが書く notebook が `passed: true` と直接書けるので、
    verdict の中の自己申告は、コードが決める点検の項目にできない。

### 設計の制約

- notebook が import できるのはパッケージ許可リストの中だけである。plugin の `skills/_shared` は命令の側なので、notebook からは呼べない。
  notebook から呼ぶ部品は既定の許可リストに入っている `insight_blueprint`（`src/`）に置く。
- cell は7つのまま足さない（[ADR-0045](../adr/0045-notebook-is-plain-python-with-percent-cells.md)）。

### 起票の経緯

起票前に設計案（[Artifact](https://claude.ai/artifact/QHVwXCLXkKWBB3rPw9M7e5)）を書き、書き手とは別の読み手による敵対的なレビューを2本通した。
人間は 2026-12-15 に、設計案の判断1〜8を推奨どおりに決めた。決めた中身は次のとおりで、本書の AC と Architecture はこれに従う。

| 判断 | 決めたこと |
|---|---|
| 1 | 不変条件が破れても、実行を例外で止めない。結合も例外ではなく件数を記録する |
| 2 | 不変条件の宣言は、分析設計の `data_scope` に機械で読めるキーとして足す。notebook の中では宣言しない |
| 3 | 同じ入力で走らせ直して確かめる（層 D）のは、手元のデータソースだけにする。結論の前に1回だけ回す |
| 4 | 実行時の結果は、`design_io run` だけが書く実行の記録に置く。verdict には置かない |
| 5 | 任せた実行で不変条件が破れた結果は、任されて「まだ使わない」にする。命令がコードで拒む |
| 6 | 走査の候補は並べるだけで、送ることを止めない。走査は毎回の実行でも回す |
| 7 | 実行エージェントは、直してよい種類（決めたときは F1〜F4。下の判断E で F1〜F3 にした）の破れだけを直して走らせ直す。直す前と後を実行の記録に残す |
| 8 | 検算は、値の材料から計算し直す層 E を既定にする。データソースから数え直すことはこの Epic でしない |

初版は、承認の前に4つのモデル（opus、fable、sonnet、haiku）に反論の立場で読ませた（`pstack:interrogate`）。
実際のコードに当てて示せた指摘は25件あり、人間は 2026-12-15 に次の5つを決めた。本書はこの5つも前提にする。

| 判断 | 決めたこと |
|---|---|
| A | 期間を機械で読むキーは新しい名前（`period_column`、`period_start`、`period_end`）にする。`period` は今までどおり文のまま残す |
| B | 層 A は主指標の `sample_size` を必須にしない。書かれていれば整数であることを確かめ、無ければ確かめられないと記録する（ADR-0013 を変えない） |
| C | 新しく記録する点検は、必ず不変条件の項目を持つ。verdict があるのに今の組を指す実行が記録に無ければ食い違い、締めの呼び出しが無い実行は見比べるものが無かった、と読む。分析設計に宣言があるのに締めの呼び出しが無い実行は、US-3 AC 2 のとおり食い違いにする |
| D | 粒度のキーと分母の期待件数を、データに合わせる観点（`data_fit`）で直したときは、ほかの欄と同じく範囲を変えた印が付く |
| E | 直してよい種類から F4（`judgment` の導き直し）を外す。判断7の種類は F1〜F3 の3つになる |

データソースから数え直す独立な検算は ADR-0094 の 7 を改めるので、[#463](https://github.com/etoyama/insight-blueprint-skills/issues/463) に出した。
範囲の印のバグ（#443〜#446）は、この Epic と同じ `COUNTING_KEYS` を触るので、この Epic の後に回す。

## User Stories

AC の正本はここ。AC は守りたい規則で書く（FLOW-0013）。

### US-1: 毎回の実行で、数の不変条件が機械で確かめられる

分析者として、notebook を走らせるたびに、行数・一意性・分母などの不変条件を機械で確かめてほしい。
分析設計どおりでも数が間違っている結果を、読む前に見つけるためである。

- [x] AC 1: notebook の実行は実行の命令を通る。notebook を走らせる手順（`/analysis-notebook`、`/data-lineage`、実行エージェント）は、どれも実行の命令を呼ぶ。
  命令は実行ごとに、notebook の digest、verdict の digest、分析設計の digest、不変条件と検算の結果を、実行の記録に1件ずつ足す。前の実行の記録は消さない。
- [x] AC 2: 実行の記録を書くのは実行の命令だけである。Write と Edit での手書きは、検証 hook が中身を読まずに止める。
  verdict があるのに、今の notebook・verdict・分析設計の組を指す実行が記録に無ければ、計算の点検は不変条件の項目を食い違いにする。
  実行の記録そのものが無いときも同じである。
- [x] AC 3: 不変条件と検算の評価に LLM を使わない。同じ notebook と同じデータでは、結果は何度評価しても同じである。
- [x] AC 4: 不変条件と検算の評価はデータソースを読み直さない。notebook がすでにメモリに持つ表、verdict、lineage の段の記録、notebook のコード、分析設計だけを読む。
- [x] AC 5: 実行の記録が持つのは、不変条件の種類、ラベル、結果、観測した数（行数、重複の数、欠損の数、範囲外の数）だけである。
  行の値（重複したキーの値、範囲外の値、最大値や最小値）は持たない。ラベルは決めた文字の型に合うものだけを記録する。lineage の段の理由は実行の記録に持たない。
- [x] AC 6: 手元のデータソース（DuckDB、CSV）だけを読む分析は、結論を聞く前に1回、同じ入力で走らせ直し、verdict が同じことを確かめる（層 D）。
  費用のかかるデータソースを読む分析は走らせ直さず、確かめられないと記録する。

### US-2: 破れた不変条件は、決めた種類のコードのバグならその場で直り、残りは分析者が読む前に食い違いとして出る

分析者として、数のズレはできるだけ早く、自分が読む前に直っていてほしい。直せないものは計算の点検の食い違いと同じ場所で、読む前に知りたい。
新しい確認の段を増やさないためである。

- [x] AC 1: 破れが1つでも残る結果は、計算の点検が「済んだ・食い違いなし」と読まない。点検の節は破れた不変条件の名前と観測した数を出す。
  エージェントが直して破れが消えた結果は、点検の節に「直して通った」と、直した中身を添えて出す。
- [x] AC 2: 実行エージェントが自分で直してよいのは、notebook の差分が直してよい種類（F1〜F3）だけに当たるときである。
  差分の種類は、実行の命令が直す前の実行（破れが最初に出て、verdict を書いた実行）の notebook と今の notebook を比べて決め、エージェントは申告しない。直す前の実行と分析設計の digest が違う実行は、直してよい種類の外と読む。直す前と後の実行は両方とも実行の記録に残る。
- [x] AC 3: 直してよい種類に当たらない差分（抽出、絞り込み、欠損の扱い、重複の除去、結合のキー、判定の線、宣言、行が増える段の宣言）で破れが消えても、
  直したことにしない。食い違いとして出し、ADR-0071 の「計算し直させる」の道に乗せる。同じ notebook をもう一度走らせても、後で別の破れを直しても、分析者が答えるまで食い違いのままである。
- [x] AC 4: 直すと主指標の `judgment` か、書かれている `sample_size` が変わるとき、同じ種類の直しを2回試したとき、直した実行でほかの不変条件が新しく破れたときは、
  実行エージェントは直しをやめ、notebook を直す前に戻して走らせ直す。破れは食い違いとして出る。
  エージェントが直しをやめずに残しても、主指標の `judgment` か `sample_size` が直す前の実行と違う結果は、点検が食い違いにする。
- [x] AC 5: 不変条件の評価と直しは、実行の途中で分析者を待たない。分析者が決めることは、実行の前（宣言）と最後（直さなかった食い違い）に集まる。
- [x] AC 6: 任せた実行では、破れが残る分析に任された結論を書けない。対話エージェントは任されて「まだ使わない」にし、理由に破れた不変条件を書く。
  結論を書く命令は、破れが残る分析を拒む。

### US-3: 宣言しなくても効く不変条件があり、宣言は分析設計に書く

分析者として、何も書き足さなくても効く不変条件がほしい。宣言が要るものは、分析設計と一緒に読める所に書きたい。
保存済みの分析設計と、単独の流れの手間を増やさないためである。

- [x] AC 1: verdict、lineage の段の記録、notebook のコードだけから導ける不変条件（層 A・B）は、宣言なしで効く。
  段の記録は締めの呼び出しが渡す。締めの呼び出しが無い実行では、段の記録を読む不変条件は確かめられないと記録する。
- [x] AC 2: 宣言が要る不変条件（層 C）は、宣言が無ければ確かめられないと記録し、破れにはしない。
  分析設計に宣言があるのに評価の記録が無ければ、食い違いにする。
- [x] AC 3: 不変条件の宣言は分析設計の `data_scope` に機械で読めるキーで書く。評価する表とキーは宣言から決まり、notebook の引数では選べない。
  宣言を変えると、計算の点検は済んでいないと読み、実行の記録の最新の実行は今の組を指さなくなる。
- [x] AC 4: 実行の記録の無い保存済みの分析設計と、不変条件の項目を持たない保存済みの点検の記録は、そのまま読める。
  `data_scope` にキーを足す前と後で、キーを書いていない分析設計の digest は変わらない。新しく記録する点検は、必ず不変条件の項目を持つ。
- [x] AC 5: 自己点検が粒度か分母の観点で、粒度のキーと分母の期待件数を直しても、範囲を変えた印は付かない。
  データに合わせる観点（`data_fit`）で直したときは、ほかの欄と同じく印が付く
  （[ADR-0095](../adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md) の 3）。
- [x] AC 6: 分析設計に書いた不変条件の宣言は、分析ノートの手法の節と、任せる前の確認に出る。

### US-4: 外へ送る前に、出力に認証情報と個人情報が無いかを機械で見る

分析者として、`.insight/` の中身を外へ送る前に、出力の中の認証情報と個人情報の候補を機械で挙げてほしい。
送る前の承認で、何を見ればよいかを知るためである。

- [x] AC 1: 外へ送る命令（`/tree-upload`、`/report-export`）は、送るファイルの承認を聞く前に走査し、候補を承認と同じ画面に並べる。
- [x] AC 2: 走査は送るものを書き換えない。自動で伏せ字にしない。
- [x] AC 3: 走査の候補は場所、種類、件数、伏せた先頭の数文字だけで出す。候補の値そのものはチャットにも記録にも出さない。
- [x] AC 4: 候補があっても、送ることを止めない。送るかは分析者が承認で決める（ADR-0016）。
- [x] AC 5: 走査は notebook を実行するたびにも回り、候補の種類と件数が実行の記録に残る。

### US-5: 主指標の値が、材料から計算し直して合う

分析者として、主指標の値が記録された分子と分母から計算し直して合うことを機械で確かめてほしい。
集約の取り違えや群の脱落を、読む前に見つけるためである。

- [x] AC 1: 主指標と各群の行は、値の材料（分子、分母または合計、件数、集約の種類）を verdict に持てる。材料の無い指標は確かめられないと記録する。
- [x] AC 2: 実行の後に、値と材料の等式と、群の材料の合計と全体の材料の等式を、LLM もデータソースも使わずに確かめる（層 E）。
- [x] AC 3: 全体の分母は名前を付けた lineage の段の行数と等しい。

## Stories

Story issue と、ユーザーストーリーの対応。Story issue は、人間が初版を承認した後に PM セッションが起票する。
同じファイルを触る Story は同じ波に置かない。`docs/UBIQUITOUS_LANGUAGE.md` と `docs/ARCHITECTURE.md` だけは例外で、同じ波の Story が行を足す。
ぶつかったら、後から積む Story が rebase で解く。

| Story issue | 波 | User Story | 扱う AC | 前提 |
|---|---|---|---|---|
| #464 41.1 実行の命令と実行の記録 | 1 | US-1、US-2 | US-1 AC 1 のうち命令が実行の記録に足す所、US-1 AC 2 のうち命令だけが書く所、US-1 AC 5 のうち実行の記録の型で守る所、US-2 AC 2 のうち直す前の実行の番号と差分の種類を記録に持つ所、US-3 AC 3 のうち宣言を変えると最新の実行が今の組を指さなくなる所 | — |
| #465 41.2 宣言と値の材料の形 | 1 | US-3、US-5 | US-3 AC 3 のうちキーで書く所と点検が済んでいないと読む所、US-3 AC 5、US-3 AC 4 のうちキーを足しても digest が変わらない所、US-5 AC 1 のうち verdict の材料の欄 | — |
| #466 41.3 結合の件数と段の名前を記録し、層 C を評価する | 2 | US-1、US-3 | US-1 AC 4、US-1 AC 3 のうち層 C、US-3 AC 2 のうち宣言が無ければ確かめられないと記録する所、US-3 AC 3 のうち評価する表とキーを notebook の引数で選べない所、US-1 AC 5 のうちこの Story が作る `InvariantResult` の `observed` を決めた語に、ラベルを分析設計にある名前に限る所 | 41.1、41.2 |
| #467 41.4 層 A と、層 B のコードを読む部分 | 2 | US-1、US-3 | US-3 AC 1 のうち verdict と notebook のコードから導く不変条件、US-1 AC 3 のうち層 A・B、US-1 AC 5 のうちこの Story が作る `InvariantResult` の `observed` を決めた語に、ラベルを分析設計にある名前に限る所 | 41.1 |
| #471 41.8 外へ送る前と実行の後の走査 | 2 | US-4 | US-4 AC 1〜5 | 41.1 |
| #468 41.5 層 E と、層 B の段の記録を読む部分 | 3 | US-5、US-3 | US-5 AC 1 の残り、US-5 AC 2・3、US-3 AC 1 のうち段の記録から導く不変条件、US-1 AC 3 のうち層 E、US-1 AC 5 のうちこの Story が作る `InvariantResult` の `observed` を決めた語に、ラベルを分析設計にある名前に限る所 | 41.2、41.3、41.4 |
| #469 41.6 点検の項目に不変条件を足す | 3 | US-2、US-3 | US-2 AC 1、US-2 AC 3 のうち点検が食い違いにする所、US-1 AC 2 のうち点検が食い違いにする所、US-3 AC 2 の残り、US-3 AC 4 の残り | 41.1、41.3、41.4 |
| #470 41.7 直してよい種類だけを直して走らせ直す | 3 | US-2 | US-1 AC 1 のうち走らせる手順が命令を呼ぶ所、US-2 AC 2 の残り、US-2 AC 3 のうち命令が差分の種類を決める所、US-2 AC 4・5 | 41.1、41.3、41.4 |
| #472 41.9 任せた実行で破れた結果を「まだ使わない」にする | 4 | US-2 | US-2 AC 6 | 41.6、41.7 |
| #474 41.11 宣言を分析ノートと任せる前の確認に出す | 4 | US-3 | US-3 AC 6 | 41.2、41.6 |
| #473 41.10 手元のデータソースで走らせ直して確かめる（層 D） | 5 | US-1 | US-1 AC 6 | 41.6、41.9 |

- 41.8 は画面を初めて変える Story なので、その後に人間が実物の画面と言い回しの一覧を読む（FLOW-0019）。
  画面に言葉を出す 41.6・41.7・41.9・41.11 は、その段の後に始める。41.5 は画面に言葉を出さないので待たない。
- 41.3 は千万行の表で層 C の評価にかかる時間とメモリを計測し、結果を本書に書く（複数キーの一意性はメモリが倍になりうる）。
- 41.10 は、任せた実行で層 D を回す所を `skills/analysis-auto/references/delegation.md` に書く。同じファイルを 41.9 が触るので、41.9 の後の波5に置く。
- 最後の波の後、ゲートの前に、合成のテーマで流れ（宣言、実行、直し、点検、任された「まだ使わない」）を端から端まで通すテストを置く
  （[ADR-0090](../adr/0090-run-a-flow-across-stories-end-to-end-before-the-gate.md)）。
- ADR は 0100〜0104 をこの Epic に振った。次の3本は、該当する Story が書く。初版では書かない。
  - 41.1: 実行の命令と実行の記録（ADR-0070 の 6・7 を改める）。
  - 41.2: `data_scope` の機械で読めるキー（ADR-0066 と ADR-0095 に関わる）。
  - 41.7: 実行エージェントが直してよい種類（ADR-0071 の 5 を改める）。

Story ごとに触る所:

| Story | 触る所 |
|---|---|
| 41.1 | `src/insight_blueprint/models/`（実行の記録の型。直す前の実行の番号、直す前の実行との差分の種類、主指標の値、走査の候補の種類と件数の欄まで、形の全部を決める。`RunLog` は `models/check.py` ではなく新しいファイルに置く。`RunLog.standing()` と、その返す値の形（主指標が違う読みも含む）も作る。主指標を比べる規則の中身だけは 41.7 が足す。直す前の実行の番号を決める手順（引き継ぐか、この実行を直す前の実行にするか）は 41.1 が作る。verdict に書く値の材料の形は 41.2 が決める）、`skills/_shared/` に新しいモジュールを3つ（実行の命令の本体、評価のモジュール、走査のモジュール。評価と走査は別のファイルにし、命令が呼ぶ関数だけを中身が空のまま置く）、`skills/_shared/design_io.py`（命令の表に1行足すだけ）、`hooks/validate-design.py` と `hooks/hooks.json`、`docs/ARCHITECTURE.md`（Domain Model の図。`tests/docs/test_canonical_docs.py` が、図と `models/` のクラスが同じことを確かめる） |
| 41.2 | `src/insight_blueprint/models/design.py`（`DataScope` のキー。期待件数と許容幅、列ごとの値域のように形を持つキーにクラスを足すなら、`docs/ARCHITECTURE.md` の Domain Model の図も直す）、`src/insight_blueprint/models/precheck.py`（`COUNTING_KEYS`）、`skills/analysis-notebook/references/notebook-contract.md`（指標の任意の項目に材料を足す）、`skills/analysis-design/`（宣言の書き方） |
| 41.3 | `src/insight_blueprint/lineage/tracker.py`（`LineageSession` に、件数を記録する結合、段に名前を付ける呼び出し、締めの呼び出しを足す。`StepRecord` を広げる。宣言は実行の命令から受け取り、`src/insight_blueprint` の中では分析設計のファイルを探さない）、`skills/analysis-notebook/references/notebook-contract.md`（Lineage calls と cell の規則） |
| 41.4 | 評価のモジュール（層 A と、層 B のうち notebook のコードを読む部分） |
| 41.8 | 走査のモジュール、`skills/tree-upload/SKILL.md` と `skills/report-export/SKILL.md`（Step 3 の KEEP ゲート）、`docs/UBIQUITOUS_LANGUAGE.md`（分析者に見せる言葉） |
| 41.5 | 評価のモジュール（層 E と、層 B のうち段の記録を読む部分） |
| 41.6 | `src/insight_blueprint/models/check.py`（`CheckSubject`、`CODE_SUBJECTS`、`COMPARED_FIELDS`、`required_subjects`、`CheckItem` が食い違いに cell の名前を求める規則）、`docs/ARCHITECTURE.md`（Domain Model の図）、`skills/_shared/design_check.py::code_items`、`skills/_shared/design_note.py` と `skills/_shared/design_note_check.py`（点検の節と点検の1行）、`skills/analysis-reflection/references/computation-check.md`、`skills/analysis-reflection/references/design-ask.md`（不変条件の行に出す文）。点検の状態は、この4か所が同じ値を出している |
| 41.7 | `skills/analysis-notebook/SKILL.md`（Step 4 と Step 5）、`skills/analysis-notebook/references/notebook-contract.md`（直してよい種類）、`skills/analysis-auto/references/execution-brief.md`、`skills/data-lineage/SKILL.md`（Running the notebook）、`tests/skills/_notebook_run.py`、実行の命令（差分の種類を決める所と、分析者が答えた後の実行に印を書く所）、`RunLog.standing()`（主指標を比べる規則。US-2 AC 4 のうち点検が食い違いにする所） |
| 41.9 | `skills/_shared/tree_delegation.py::require_conclusion_mark`（任された結論を拒む所。`design_io.py::conclude_delegated` がこれを渡している）、`skills/analysis-auto/references/delegation.md`、戻ったときの画面の節を作るモジュール（`skills/_shared/delegated_words.py`） |
| 41.11 | `skills/_shared/design_note.py::_data_scope`（手法の節）、`skills/_shared/handover.py::_values`、`skills/_shared/handover_words.py`、`skills/_shared/tree_render_handover.py`（任せる前の確認の行と、その言葉） |
| 41.10 | 実行の命令（走らせ直す道）、`skills/analysis-reflection/SKILL.md`（結論を聞く前に回す所）、`skills/analysis-auto/references/delegation.md`（任せた実行で回す所） |

### Story への申し送り

設計案に無く、初版を書く間に分かった論点。該当する Story が決め、ADR か本書の Decisions に書く。

- 41.1: `hooks/hooks.json` は今 `Write|Edit|MultiEdit` だけを見ている。Bash の書き込みを文字の照合で拒んでも、`python -c` などを取りこぼす
  （[#317](https://github.com/etoyama/insight-blueprint-skills/issues/317) と同じ種類の穴）。
  守りの主は実行の記録が持つ digest の組にする。今の notebook・verdict・分析設計を指さない記録は、計算の点検が食い違いにする（US-1 AC 2）。
  digest を計算して記録を作り直す書き込みは、この守りでも見つけられない。塞ぐ範囲と残る穴は、41.1 の ADR に書く。
- 41.1: `skills/_shared/design_io.py` は762行で、上限の1000行（[ADR-0099](../adr/0099-each-module-of-the-plugin-stays-at-or-under-1000-lines.md)）に近い。
  実行の命令の本体は別のモジュールに置き、`design_io.py` には命令の表の1行だけを足す。
- 41.1: 実行の命令が差分の種類を決めるためと、直しをやめたエージェントが notebook を戻すために、直す前の実行の notebook の本文が要る。
  digest だけでは比べられないので、本文をどこに持つかを決める。
- 41.1: notebook はサブプロセスで走る。次の2つの道を決める。
  - 実行の命令から notebook へ、分析設計の宣言を渡す道。`.insight` の場所を決める関数は `skills/_shared/design_files.py` にあり、
    notebook が import できる `src/insight_blueprint` には無い。締めの呼び出しは分析設計のファイルを自分で探さず、命令から渡された宣言で評価する。
  - notebook から実行の命令へ、層 C の結果と段の記録を渡す道（Domain Model の `RunCapture`）。
  notebook はエージェントが書くので、渡す道に notebook のコードが直接書けることは残る穴になる。41.1 の ADR に書く。
  締めの呼び出しを書かないことは穴にしない。点検の項目が、分析設計に宣言が無ければ「見比べるものが無かった」に、宣言があれば食い違いになる（判断C、US-3 AC 2）。
- 41.1: 実行の命令がどの環境で notebook を走らせるかを決める。`bin/design_io` は `uv run python -m skills._shared.design_io` で、
  `--extra notebook` も `--with` も付けない。dev の dependency group（`pyproject.toml`）に pandas、matplotlib、scikit-learn、statsmodels があるので、これらの import は `--with` が無くても通る。
  group に無い手法のパッケージは入らない。許可リストに書いていなくても dev の group のパッケージが import できることは、パッケージ許可リストの守りの穴として 41.1 の ADR に書く。今の実行は `uv run --project ... --extra notebook [--with <pip名>]` で、`--with` はエージェントが足している
  （`notebook-contract.md` の「Supplying an allowlisted package to the run」）。命令は分析設計の id だけを受け取るので、
  `.insight/rules/package_allowlist.yaml` を読んで `--with` を組むのは命令の側になる。
- 41.1: 波2の 41.3・41.4・41.8 が同じファイルを触らないように、評価のモジュールと走査のモジュールを別のファイルで作り、命令が呼ぶ関数を中身が空のまま置く。
  波2では、評価のモジュールを 41.4 だけが、走査のモジュールを 41.8 だけが書く。
- 41.2: `fields_digest`（`src/insight_blueprint/models/check.py`）は `data_scope` を丸ごと hash する。
  足すキーを既定値つきの欄として `DataScope` に足すと、キーを書いていない保存済みの分析設計の digest が変わり、
  点検と事前確認が全部「済んでいない」になる。キーは、省いたときに digest に入らない形で持つ（US-3 AC 4）。
- 41.2: `DataScope` は `extra="allow"` なので、今は綴りを間違えたキー（`grain_key`）も、型の違う値（文字列の `grain_keys`）も検証を通る。
  足すキーの型と、知らないキーをどう扱うかを決める。文で書く `period` は今までどおり受ける（判断A）。
- 41.2: 層 E が照らす集約の種類は、分析設計の指標の `aggregation`（`Metric.aggregation`。今は自由な文字で、既定は空）である。
  機械で読める値の一覧を決める。
- 41.7: 直す前の実行は、分析者が食い違いに答えるまで引き継ぐ。直してよい種類の外の差分で破れが消えた結果は、それまで食い違いのままである（US-2 AC 3）。
  分析者が答えた後の実行まで引き継ぐと、「計算し直させる」と答えて書き直した実行にも同じ問いが出る（ADR-0071 の 4）。
  そこで、分析者が食い違いに答えた後の最初の実行は、直す前の実行を引き継がない。実行の命令が、その実行の記録に印（`after_answer`）を書く。
  答えた後かどうかは、エージェントの申告ではなく、答えの記録を命令が読んで決める。どの記録を読むか（無ければどこに持つか）を 41.7 が決める。
- 41.7: US-2 AC 4 の直しをやめる条件のうち、点検が読むのは主指標の変化だけである。同じ種類の直しを2回試したかと、直した実行でほかの不変条件が新しく破れたかは、
  点検が読まない（間の実行を読まないため）。この2つは、実行エージェントの手順と、手順の文を確かめる構造テストで守る。
  新しく破れた不変条件が最新の実行に残っていれば、点検は「破れがある」と読む。
- 41.6: 次の3つの実行も、直す前の実行と比べると差分の種類が「外」になり、食い違いとして出る。
  分析者が分析設計の宣言を直して走らせ直した実行、直して通った後に notebook を直してよい種類の外の差分で書き換えた実行、エージェントの書き換えで出た破れを書き換える前の notebook に戻して消した実行である。
  問いの文に、どちらに当たるかを書く。分析者は「このまま読む」と答えて抜ける。
- 41.8: 小さい群と読む件数の線（k）に根拠が無い（判断6）。既定値と、`.insight/config.yaml` で変えられるかを 41.8 が決める。
- 41.9: 実行の命令は、journal の `reflect` の出来事から、分析者が食い違いに答えた後かを読む（ADR-0102 の 7）。まとめて任せた実行で「計算し直させる」と答えた分析を
  実行エージェントに渡し直す前に、対話エージェントが `design_io journal-append` でその答えを `reflect` として書く手順が、`handover.md` と `delegation.md` にまだ無い。
  書かないと、渡し直した実行が直す前の実行を引き継ぎ、同じ問いがもう一度出る。41.9 が足す。
- 41.9: 機械で確かめた破れで任された結論を拒むことは、ADR-0089 の 2（分母・粒度・主指標に触れる指摘が出た分析を「まだ使わない」にする）を広げる。
  ADR にするか本書の Decisions に書くかを 41.9 が決める（ADR-0103・0104 が空いている）。
- 41.9: 戻ったときの画面は、列の見出しに「確かめ」を、任されて決めた判断のレビューの意味で使っている（`delegated_words.py` の `CHECK_HEADER`）。
  不変条件を見せる言葉の案「数の確かめ」と、同じ画面で意味が2つになる。41.9 が見本で確かめ、人間が画面を読む段で決める。
- 41.10: 走らせ直した実行を実行の記録にどう持つか（2回目の実行が図と verdict を書き直すことの扱いを含む）と、任せた実行で誰がいつ回すかを決める。
- 41.6: 見本を作って分かったこと。点検の結果の今の言葉（分析設計どおり、分析設計と違う、見比べるものが無かった）は、不変条件の行に合わない。
  見本では、この行だけ別の言葉（合っている、合わなかった所がある、エージェントが直して通った、確かめるものが無かった）を出した。
  点検の1行と、節の「この点検は、数が正しいか（計算し直していない）…は確かめていない」の文も書き換えが要る。
  見本は今の部品（表と文）で組んだが、`CheckSubject` に値が無いので、`check_section` そのものは通していない。
- 41.6: 食い違いへの問いは今「分析設計どおりに計算し直させますか」と聞く（`skills/analysis-reflection/references/design-ask.md`）。
  不変条件の破れは「分析設計と違う計算」ではない。宣言が実データと合わない破れは、計算し直しても同じ破れに戻る。
  問いの段の数と答えの2択は変えずに、不変条件の行に出す文を 41.6 が見本で確かめる。次の2つの文は必ず入れる。
  - 実行の記録が無い、または今の組を指さない食い違いでは、「実行の命令で走らせ直すと確かめられる」こと。
  - 宣言と実データが合わない破れでは、直すのは分析設計の宣言であること。
- 41.6: 保存済みの9項目の点検の記録は、読むときだけ不変条件の項目が無いことを認める。新しく書く記録は項目を必ず持つ（判断C）。
  `CheckItem` は今、食い違いに notebook の cell の名前を求める。組を指さない食い違いは読んだ cell が無いので、不変条件の項目ではこの規則を外す。
  「直して通った」は `CheckResult` に値を足さず、`agrees` の項目に直した中身を添える形で持つ。
- 41.6: 計算の点検の定義は「数が正しいかは確かめない」と言っている。不変条件の項目を足すと、この文は点検エージェントが読む項目だけの話になる。
  用語集の「計算の点検」「点検の項目」「食い違い」の定義は、41.1 の ADR と一緒に 41.6 が書き直す。

## Ubiquitous Language

- 追加: 不変条件、不変条件の層、検算、値の材料、不変条件の宣言、破れ、実行の命令、実行の記録、直してよい種類、走査、走査の候補、小さい群
- 変更（Story が ADR と一緒に書き直す）: 計算の点検、点検の項目、食い違い（41.6）、データの範囲（41.2）、lineage（41.3）、まだ使わない理由と判断の確かめ（41.9）
- コード上の名前は Story で入れる。初版の案は Domain Model の図のとおり。用語集の行は、名前がコードに入るまで「—」にしておく
  （`tests/docs/test_canonical_docs.py` が、用語集の名前がコードにあることを確かめるため）。
- 見せる言葉の表に足した行（41.6）: 数の確かめの結果（合っている・食い違う・確かめられないの3行）。書き換えた行: 点検の範囲、食い違いの一覧の見出し、点検の1行（分析ノートの状態の欄と論点ツリーのカード）。
- 書き換えた見せる言葉（41.9）: 判断の確かめの列の名前と言葉を「確かめ」から「レビュー」にした（同じページの「数の確かめ」と分けるため。ADR-0103 の 5）。まだ使わない理由に、数の確かめの理由を足した。
- 分析者に見せる言葉は、見本に出した案を用語集の列に書いた。人間が実物の画面を読む段（FLOW-0019）で変わったら、その Story が用語集を直す。画面の言い回し（見出し、行、案内の文）は、画面を作る Story が「Words shown to the analyst」の表に足す。

## Scope

- Epic 範囲内: [docs/PRD.md](../PRD.md) のコアバリュー「notebook 契約 & lineage」を前進させる。
  [docs/ARCHITECTURE.md](../ARCHITECTURE.md) のコンポーネントでは、`design_io`（実行の命令を足す）、`insight_blueprint.lineage`、計算の点検、検証 hook、
  `/analysis-notebook`、`/data-lineage`（notebook を走らせる手順）、`/analysis-auto` の実行エージェント、`/tree-upload` と `/report-export` の KEEP ゲートを前進させる。
- Epic 範囲外:
  - データソースから数え直す独立な検算。ADR-0094 の 7（データソースに問い合わせる命令はデータの確かめだけ）を改めるので、#463 に委ねる。
  - 範囲の印のバグ（#443〜#446）。この Epic の後に回す。
  - 仕様の読み違え。タイムゾーンのずれ、説明変数の時点が結果より後になるリーク、事後の条件で絞った偏り、群に分けると向きが逆になる集計は、
    数どうしの整合を見ても見つからない。任せる前のレビュー（[ADR-0088](../adr/0088-the-check-before-handing-over-is-delegated-after-a-review.md)）と結果のレビュー（ADR-0071）が受け持つ。
  - 図の PNG の走査。画像から文字を読むことは決定的でも軽くもないので、図は人が見る。
  - 日本語の氏名や社員番号を拾うこと。正規表現では拾いにくいので、小さい群の検査と、送る前に人が見ることに頼る。
  - データ経由のプロンプトインジェクション。今の守り（データの確かめが文字の値を40字で切ること、点検エージェントがデータを読まないこと）のままにする。
- 触らない所:
  - cell の数と並び（理由: ADR-0045。締めの呼び出しは verdict の cell の中に置き、cell は足さない）。
  - 点検エージェントが読む項目と、その読み方（理由: 不変条件はコードが決める項目で、点検エージェントの返事では上書きできない。ADR-0070 の 6）。
    `computation-check.md` に足すのは、点検エージェントは不変条件の項目を返さない、という文だけである。
  - `/analysis-reflection` の終え方の問いと、食い違いへの問いの段の数と答えの2択（理由: 不変条件の食い違いは ADR-0071 の 2〜4 の道にそのまま乗る。新しい確認の段を足さない）。
    不変条件の行に出す文だけは 41.6 が足す。
  - 結果のレビューが見るものと、勧める目安（理由: ADR-0071 の 6・7 を変えない）。
  - データの確かめ（`design_io probe`、`skills/_shared/source_probe.py`）（理由: 実行の命令はデータソースに問い合わせない。ADR-0094 の 7 を変えない）。
  - `src/insight_blueprint/models/precheck.py` のうち、`COUNTING_KEYS` に足す2行のほか（理由: #443〜#446 が範囲の印の規則を直す。重なる変更を避ける）。
    `_scope_changes_of` は触らないので、`data_fit` の観点の直しには今までどおり印が付く（判断D）。
  - 分析者への確認（ADR-0064）の条件（理由: 宣言が実データと合わないときも、実行エージェントは宣言を直さず、破れとして記録して最後に出す。途中で聞く点を増やさない）。
  - `tests/skills/test_connection_guard_structure.py` と `test_connection_boundary_structure.py` が守る規則
    （理由: 実行の命令は `connection` を読まない。接続の値を書くのは今までどおり notebook の `data_load` の cell だけである）。

## Architecture

notebook の実行を実行の命令（`design_io run`）に移す。この命令だけが書く実行の記録（`.insight/designs/{id}_runs.yaml`）に、
実行ごとの notebook の digest、verdict の digest、分析設計の digest、不変条件と検算の結果を足す。
`design_io check` は実行の記録を読み、計算の点検の新しい項目（不変条件）1つにまとめる。点検の記録、食い違いの出し方、終え方の問いは今のまま使う。

```mermaid
flowchart TD
    AG["実行エージェント / 同じセッション<br/>skills/analysis-notebook/SKILL.md Step 4・5"] -->|"1 notebook を書く"| NB[("notebooks/&#123;id&#125;.py")]
    AG -->|"2 実行する（分析設計の id だけを渡す）"| RUN["design_io run<br/>実行の命令"]
    D[("designs/&#123;id&#125;_hypothesis.yaml<br/>data_scope の宣言")] -->|"宣言を読む"| RUN
    RUN -->|"サブプロセスで走らせ、宣言を渡す"| NBRUN["notebook の実行<br/>insight_blueprint.lineage"]
    NBRUN -->|"verdict を書く"| V[("notebooks/&#123;id&#125;_verdict.json")]
    NBRUN -->|"段の記録、結合の件数、層 C の結果"| RUN
    RUN -->|"層 A・B・E を評価する<br/>verdict、段の記録、notebook のコード、分析設計を読む"| EV["評価<br/>LLM もデータソースも使わない"]
    RUN -->|"走査する"| SC["走査<br/>verdict の文、図の題、コードの定数"]
    RUN -->|"実行を1件足す"| R[("designs/&#123;id&#125;_runs.yaml<br/>実行の記録")]
    RUN -.->|"破れと差分の種類を返す"| AG
    DL["/data-lineage<br/>skills/data-lineage/SKILL.md"] -->|"実行する"| RUN
    AG -->|"3 直してよい種類だけ直して、もう一度 2"| NB
    AG -->|"4 点検"| CK["design_io check"]
    CK -->|"実行の記録を読み、不変条件の項目を作る"| R
    CK --> C[("designs/&#123;id&#125;_check.yaml")]
    C --> NOTE["分析ノート<br/>点検の節"]
    C --> REF["/analysis-reflection<br/>終え方の問いの冒頭"]
    C --> POS["tree_io position<br/>ask_first"]
    UP["/tree-upload、/report-export<br/>KEEP ゲート"] -->|"送るファイルを走査する"| SC
    HK["hooks/validate-design.py"] -.->|"手で書くのを止める"| R
    JD["design_io conclude-delegated"] -->|"破れが残れば拒む"| R
```

### 不変条件の層

不変条件と検算は5つの層に分ける。層 A・B・E は宣言なしで効き、層 C は分析設計の宣言が要る。層 D は実行をもう1回するので、手元のデータソースのときだけ回す。
層 A・E と、層 B のうち notebook のコードを読む部分は、実行の命令が実行の後に評価する。notebook の書き方では外せない。
段の記録と層 C の結果は、notebook の中の締めの呼び出しが渡す。締めの呼び出しが無い実行では、段の記録を読む層 B と層 C は確かめられないになり、
点検の項目は、分析設計に宣言が無ければ「見比べるものが無かった」に、宣言があれば食い違いになる（判断C、US-3 AC 2）。実行の命令を通さない実行は実行の記録に残らないので、点検の項目は食い違いになる。

| 層 | 不変条件 | 捕まえる誤り | 読むもの | 評価する所 |
|---|---|---|---|---|
| A | 指標の値・判定の線・区間の端が有限である。`sample_size` が 0 の群の欠損だけは許す | 空の群の平均や0除算が NaN で書かれる | verdict | 実行の後 |
| A | `interval` で lower ≤ upper、0 < level < 1。値が区間の外にあれば破れ。点推定を含まないことがある種類の区間は除く | 別の量の区間を写した、端の取り違え | verdict | 実行の後 |
| A | `p_value` が 0 以上 1 以下 | 検定統計量を p の欄に書いた | verdict | 実行の後 |
| A | 値が2本の線の間なら `judgment` は `inconclusive`。`hypothesis_direction` は主指標の `judgment` と同じ | 判定の書き間違い | verdict と、締めの呼び出しが渡す `hypothesis_direction`（verdict には無い） | 実行の後 |
| A | 主指標の `sample_size` は、書かれていれば整数である。無ければ確かめられないと記録する（ADR-0013 のとおり任意） | 件数の欄への文字の混入 | verdict | 実行の後 |
| B | 段の連続: 段は表ごとに連なる（2つ目のデータソースの段は別の列にする）。同じ表で、段 n の `rows_before` は段 n−1 の `rows_after` と同じ。主の表の最初の段は締めの呼び出しが受けた `raw_df` の行数、data_prep の終わりの段は `df_clean` の行数と同じ | `tracked_pipe` を通さずに行を変えた | 段の記録と、締めの呼び出しが渡す `raw_df` の行数 | 実行の後 |
| B | 行数が増える段は、増えることを宣言していて、その段の関数に結合・展開・連結がある | 1対多の結合による重複、理由の無い宣言 | 段の記録と notebook のコード | 実行の後 |
| B | 結合は、件数を記録する結合の呼び出しを通るか、`validate="1:1"` か `"m:1"` を渡す。`m:m` は行が増える段の宣言と組でだけ認める | カーディナリティを決めない結合 | notebook のコード | 実行の後 |
| B | `data_prep` から `verdict` の cell に try が無い。`data_prep` の cell で、行を減らす呼び出し（`drop_duplicates`、`head` など）が `tracked_pipe` の外に無い | 失敗を握りつぶす、重複を黙って消す | notebook のコード | 実行の後 |
| B | 乱数を使う呼び出しは種を渡す | 走らせ直すと値が変わる | notebook のコード | 実行の後 |
| C | 粒度のキーで一意で、キーに欠損が無い | 重複による二重計上、群から黙って漏れる行 | 宣言と `df_clean` | 実行の中（締め） |
| C | 期間と値域（日付の列が期間に収まる、率が 0 以上 1 以下） | 期間のずれ、% と率の取り違え | 宣言と `df_clean` | 実行の中（締め） |
| C | 落とした行の割合が上限以下 | 欠損の除外で対象が偏った | 宣言と段の記録 | 実行の中（締め） |
| C | 分母の件数が、宣言した期待件数と許容幅に収まる。期待件数の無い分析は、確かめられないと記録する | 分母に別の集合を置いた | 宣言、`results` の全体の分母（材料）、名前を付けた段の行数 | 実行の中（締め） |
| E | 主指標と各群で、値が材料から計算し直した値と合う。集約の種類は分析設計の指標の `aggregation` と照らし、verdict の材料が書いた種類と違えば破れにする。分析設計に無ければ、材料が書いた種類で計算し直し、照らせなかったことを記録する | 比の平均と平均の比の取り違え、別の列で割った | verdict と分析設計 | 実行の後 |
| E | 群が分母を分けるとき、群の分子の合計・分母の合計・`sample_size` の合計が、全体と合う | 欠損の群が黙って落ちた、群の重なり、全体の行の混入 | verdict | 実行の後 |
| E | 全体の分母が、名前を付けた段の行数と合う | 分析の cell の絞り込みや結合で分母が変わった | verdict と段の記録 | 実行の後 |
| D | 同じ入力で走らせ直した verdict が同じ | 種の無い乱数、並び順に頼った処理 | 2回目の実行 | 結論を聞く前に1回 |

- 同じ表から両辺を数える照合は分母の集合そのものの誤りを捕まえない（両辺が一緒にずれる）。そのため分母は、宣言した期待件数という notebook の外の数と照らす。
  データの確かめの行数は表全体の行数で、絞り込みのある分母とは比べられない（ADR-0094 の Negative）ので、照らす先にしない。
- 層 E は記録された数を使うだけなので、点検エージェントは計算し直さない（ADR-0070）ことにも、
  対話エージェントが任せる前に答えを計算しない（[ADR-0093](../adr/0093-the-dialogue-agent-may-see-the-data-before-the-check-but-not-the-answer.md)）ことにも触れない。
  回帰の係数のように材料で書けない指標は、層 E の外に置く。
- 同じエージェントにもう1本の式を書かせても、検算にならない。仕様の読み違えは両方の式に同じく入る。
- 手元の DuckDB のファイルでも、中のビューが外の場所を読むなら、層 D の走らせ直しはそこを読む。残る穴として [ADR-0104 の Negative](../adr/0104-the-check-runs-a-notebook-of-local-sources-again-first.md#negative) に書いた。

### 失敗の扱い

どの不変条件も実行を例外で止めない（判断1）。止めると、今の `/analysis-notebook` の Step 5（失敗したら直して走らせ直す）に流れ、
`drop_duplicates` や try で記録を残さずに通す直しになる。結合の `MergeError` も件数を記録する結合の呼び出しに置き換える。

### 直してよい種類

実行エージェントが自分で直してよいのは、notebook の差分が次の3つだけに当たるときである。
差分の種類は、実行の命令が直す前の実行の notebook と今の notebook を比べて決め、実行の記録に残す。
宣言は notebook に無いので、直す前の実行と分析設計の digest が違う実行は、notebook の差分が無くても直してよい種類の外にする。

| 種類 | 直す内容 | 条件 |
|---|---|---|
| F1 | 結合に `validate="1:1"` か `"m:1"` を足す。件数を記録する結合の呼び出しに置き換える | 左右の表、キー、`how` は変えない。件数を記録する結合を pandas の結合に戻さない。直した実行に締めの呼び出しがあり、記録された結合のどれも、右の表のキーの重複が0件で、結合の前後で行数が同じ。重複があれば、どの行を残すかの判断が要るので F1 にしない |
| F2 | 乱数を使う呼び出しに定数の種を足す | 値の流れを変えない。種が無かった所に整数の定数を足すだけで、あった種の値は変えない（通る種を探せるため）。種を置く文は、モジュール直下に、その系統の種を置いていない notebook にだけ足す。置く場所は、その系統の乱数を引く文より上だけ（下に足した種は、引いた乱数に効かない） |
| F3 | `results` や verdict の欄を正す（区間の端の入れ替え、p の欄の取り違え） | 計算の式を変えない。読むのは、`analysis` と `verdict` の cell で `results`・`verdict` という名前そのものへの代入に書き下した辞書の `lower`・`upper`・`p_value`・`level` だけ。値は名前・属性・定数の添字（`float`・`int`・`round` で包んでよい）、`level` は百分率（1 より大きく 100 より小さい数）を 100 で割った数にするだけ。替えた欄の値をどこも読めない notebook に限る。欄のキーがほかの所に定数として出ていれば外、`results`・`verdict` を `verdict`・`lineage` の cell より前で読んでいれば外。関数の中の代入は読まない |

- 実行の命令は実行ごとに、主指標の値・`judgment`・`sample_size` と、直す前の実行の番号、直す前の実行との差分の種類を記録に残す。
  直す前の実行は、次の順で決める。
  1. 直前の実行が直す前の実行を持っていれば、同じ番号を引き継ぐ。破れが消えた後の実行も、途中で止まった実行も引き継ぐ。
  2. 分析者が食い違いに答えた後の最初の実行は、引き継がない。
  3. 引き継ぐものが無く、この実行に破れがあれば、この実行が直す前の実行になる。破れが無ければ、直す前の実行は無い。
  4. 直す前の実行があり、それがこの実行でなければ、直す前の実行の notebook の本文と今の本文を比べ、差分に含まれる種類（F1、F2、F3、外）を全部記録する。
     本文が同じなら、種類は空になる。分析設計の digest が直す前の実行と違えば、「外」を足す。
- 点検は、最新の実行と、その直す前の実行の2件だけを読む（Domain Model の `RunLog.standing()`）。上から順に当てる。
  1. 最新の実行に破れが残っていれば、破れがある。
  2. 直す前の実行が無ければ、直しは無い。
  3. 差分の種類に「外」があれば、食い違い。
  4. 差分の種類が空なら、食い違い。notebook も分析設計も同じなのに破れが消えたので、走らせるたびに結果が変わっている。
  5. 主指標の `judgment` が直す前の実行と違うか、直す前の実行に書かれていた `sample_size` が違うか消えていれば、食い違い。
     直す前の実行が verdict を書く前に止まっていて主指標の値が無いときも、比べられないので食い違い。エージェントが直しをやめずに残したときは、ここで止まる。
  6. どれでもなければ「直して通った」。直した中身は、差分の種類を全部並べる。
- 点検は間の実行を読まない。何回走らせ直しても、直しを戻しても、別の破れを後から直しても、読みは直す前の notebook と今の notebook の差分だけで決まる。
  その代わり、直して通った後に notebook を直してよい種類の外の差分で書き換えると、食い違いになる。
  破れを消したのがどの差分かを機械は分けられないので、分析者に聞く側に倒した。分析者が答えると、次の実行から直す前の実行は無くなる。
  同じ notebook で破れが出たり消えたりする結果（走らせるたびに変わる結果）も、間の実行なので点検は読まない。手元のデータソースでは、層 D の走らせ直しが verdict の違いとして拾う。費用のかかるデータソースと、verdict が変わらない破れの出入りは、誰も拾わない（残る穴）。
  この規則は試作のコードにして、実行の並び27通りで確かめた（Story Timeline）。
- `judgment` が値と判定の線に合わない破れは、直してよい種類に入れない（判断E）。`judgment` を直すと主指標の結論が変わるので、食い違いとして分析者に出す。
- 直しをやめる条件（US-2 AC 4）に当たったら、試した差分と両方の実行を記録に残し、notebook を直す前に戻して、実行の命令でもう一度走らせる。
  走らせ直さないと、verdict と図は捨てた直しの実行のものが残り、最新の実行は今の notebook を指さなくなる。
  戻した後の実行は、notebook が直す前の実行と同じで、破れが残る。点検は「破れがある」と読む。
  任せた実行なら、その分析を「まだ使わない」にして巡回を続ける（[ADR-0080](../adr/0080-an-analysis-not-used-yet-keeps-its-reason-and-does-not-hold-the-walk.md)、
  [ADR-0089](../adr/0089-a-delegated-analysis-with-a-flagged-result-is-not-used-yet.md)）。
- 宣言が実データと合わないときも、実行エージェントは宣言を直さない。宣言を直すことは分析設計の変更で、任せた実行では分析者への確認に当たる（ADR-0064）。
  破れとして記録し、最後に出す。

### 分析者が決める所

| いつ | 分析者が決めること | どこで |
|---|---|---|
| 実行の前 | 不変条件の宣言（粒度のキー、分母の期待件数など） | 宣言は `data_scope` にあるので、分析設計と一緒に読む。分析ノートの手法の節と、任せる前の確認に出す（US-3 AC 6） |
| 実行の後 | 直さなかった食い違いを「計算し直させる」か | 単独の実行では、終え方の問いの冒頭。任せた実行では、戻ったときの画面の「任されて決めたこと」で、「まだ使わない」にした分析が先に並ぶ |
| 実行の途中 | 不変条件のためには足さない | 分析者への確認（ADR-0064）は今のまま残る |

### 走査

走査は実行の命令が実行のたびに回し、外へ送る命令の KEEP ゲートでもう一度、送るファイルに回す。notebook は素の `.py` で出力を保存しないので、
見るのは文字だけである。走査は verdict の文と群の名前、図の題・軸・読み方、分析ノートに載る notebook のコードとコードに書いた定数、
lineage の段の理由、journal の出来事、レポートの本文を見る。

| 種類 | 見つけ方 | 誤検知の見込み |
|---|---|---|
| 認証情報 | 鍵の形の正規表現（クラウドのアクセスキー、秘密鍵のヘッダ、サービスアカウントの JSON、接続の文字列のパスワード） | 少ない |
| 個人情報 | メールアドレス、電話番号、個人番号の形の正規表現 | ある（ID の列や数の列と重なる） |
| 接続の値 | 利用者名を含むパス、内部のホスト名が `data_load` の cell の外に出ていないかを、値を出さずに照らす | 少ない |
| 小さい群 | verdict の群の行で、`sample_size` が決めた件数より小さい行 | 無い（数だけで決まる） |

実行の記録に残すのは、候補の種類と件数だけである（US-4 AC 5）。場所と伏せた先頭の数文字は、承認の画面に出すだけで保存しない。
実行の記録の中身は点検の節に載り、分析ノートごと外へ送られることがあるので、接続の文字列やメールアドレスの先頭を記録に残さないためである。

人事のデータでは、「部署 × 性別 × 年代」で3人の群の平均給与は、名前が無くても個人の値に近い。小さい群は件数だけで決まるので、正規表現のような誤検知が無い。

## Domain Model

実行の記録は、分析設計ごとに1つの記録である。計算の点検の記録（`DesignCheck`）や設計の事前確認の記録（`DesignPrecheck`）と同じ作りで、命令だけが書く。
違うのは、実行ごとに足していき、前の実行を置き換えないことである。
クラス名は初版の案で、Story で入れるときに用語集に足す。既にある型（`DesignCheck`、`CheckSubject`、`DataScope`、`StepRecord`、`LineageSession`）は今の名前のまま書いた。

```mermaid
classDiagram
    class RunLog {
        <<Aggregate Root>>
        +design_id
        +runs: list~RunRecord~ 足すだけ
        +latest() 最新の実行
        +is_current(verdict, notebook, design) 最新の実行が今の組を指すか。書かない。引数は名前で渡す
        +broken() 最新の実行に残る破れ
        +standing() 最新の実行と、その直す前の実行の読み。RunStanding を返す
        +appended(...) 実行を1件足した記録。直す前の実行の番号と差分の種類を決める
    }
    class RunStanding {
        <<enumeration>>
        broken 最新の実行に破れが残る
        untouched 直す前の実行が無い
        outside 差分に直してよい種類の外がある
        unexplained 差分が無いのに破れが消えた
        primary_moved 主指標が直す前の実行と違う
        fixed 直して通った
    }
    class RunRecord {
        <<Entity>>
        +number 実行の通し番号
        +notebook_digest
        +verdict_digest 実行が verdict を書かなかったら無い
        +design_digest 評価に使った分析設計。点検と同じ欄だけを hash する
        +closed 締めの呼び出しがあったか
        +results: list~InvariantResult~
        +base_run 直す前の実行の番号。無いことがある
        +diff_from_base: list~DiffKind~ 直す前の実行との差分の種類
        +after_answer 分析者が食い違いに答えた後の最初の実行か
        +created_at 実行の時刻。journal の reflect の時刻と比べて after_answer を決める
        +primary: list~PrimarySnapshot~ 分析設計の primary の指標ごとに1つ。verdict を書かなかった実行は空
        +scan: list~ScanCount~
    }
    class InvariantResult {
        <<Value Object>>
        +layer: InvariantLayer
        +kind 不変条件の種類
        +label 決めた文字の型だけ
        +outcome: InvariantOutcome
        +observed 数だけ。行の値は持たない
    }
    class InvariantLayer {
        <<enumeration>>
        A verdict の中
        B 段の記録とコード
        C 宣言
        D 走らせ直し
        E 検算
    }
    class InvariantOutcome {
        <<enumeration>>
        held 成り立った
        broken 破れ
        not_checkable 確かめられない
    }
    class PrimarySnapshot {
        <<Value Object>>
        +value 主指標の値
        +judgment
        +sample_size 無いことがある
    }
    class DiffKind {
        <<enumeration>>
        F1 結合のカーディナリティ
        F2 乱数の種
        F3 欄の取り違え
        outside 直してよい種類の外。分析設計が違う実行を含む
    }
    class ScanCount {
        <<Value Object>>
        +kind: ScanKind
        +count
    }
    class ScanCandidate {
        <<Value Object>>
        +kind: ScanKind
        +place ファイルと欄
        +count
        +masked 伏せた先頭の数文字。小さい群は持たない
    }
    class ScanKind {
        <<enumeration>>
        secret 認証情報
        personal 個人情報
        connection 接続の値
        small_group 小さい群
    }
    class RunCapture {
        <<Value Object>>
        +steps: list~CapturedStep~
        +joins: list~JoinRecord~
        +declared: list~InvariantResult~ 層 C の結果
        +raw_rows raw_df の行数
        +clean_rows df_clean の行数（41.3 で足した）
        +hypothesis_direction
    }
    class StepRecord {
        <<Value Object>>
        +rows_before
        +rows_after
        +reason 段の理由。実行の命令には渡さない
        +cell どの cell の段か（足す）
        +table どの表の段か（足す。無ければ主の表）
        +expands 行が増えると宣言したか（足す）
        +mark 段の名前（足す。無いことがある。denominator だけ）
    }
    class CapturedStep {
        <<Value Object>>
        +rows_before
        +rows_after
        +function_name 段の関数の名前
        +cell
        +table
        +expands
        +mark
    }
    class JoinRecord {
        <<Value Object>>
        +expect 1:1 / m:1 / m:m
        +rows_left
        +rows_after
        +duplicated_left_keys 左の表で、キーがほかの行と重なる行の数（41.3 で足した）
        +duplicated_right_keys 右の表で、キーがほかの行と重なる行の数
    }
    class LineageSession {
        +merge(left, right, on, expect, how) 件数を記録し、例外を出さない（足す）
        +mark(name) 直前の段に名前を付ける（足す）
        +close(raw_df, df_clean, results) 渡された宣言で層 C を評価する（足す）
    }
    class DataScope {
        <<Value Object>>
        +population
        +grain
        +denominator
        +grain_keys 粒度のキーの列（足す）
        +denominator_count 分母の期待件数と許容幅（足す）
        +period 文。今のまま
        +period_column 日付の列（足す）
        +period_start 期間の始め（足す）
        +period_end 期間の終わり（足す）
        +ranges 列ごとの値域（足す）
        +max_dropped_share 落としてよい行の割合の上限（足す）
    }
    class ExpectedCount {
        <<Value Object>>
        +expected 期待件数
        +tolerance 許容幅。期待件数に対する割合
    }
    class ValueRange {
        <<Value Object>>
        +min 無いことがある
        +max 無いことがある
    }
    class MetricMaterial {
        <<Value Object>>
        +aggregation: Aggregation 分析設計の指標の aggregation と照らす
        +numerator ratio の分子
        +denominator ratio の分母
        +total mean と sum の合計
        +count mean と count の件数
    }
    class Aggregation {
        <<enumeration>>
        ratio 分子 ÷ 分母
        mean 合計 ÷ 件数
        sum 合計
        count 件数
    }
    class DesignCheck {
        <<Aggregate Root>>
        +items: list~CheckItem~
        +run_number: int | None 点検したときの最新の実行の番号（足す）
    }
    class CheckSubject {
        <<enumeration>>
        ...今の9つ
        invariants 不変条件（足す）
    }
    RunLog "1" *-- "0..*" RunRecord
    RunRecord "1" *-- "0..*" InvariantResult
    RunRecord "1" *-- "0..*" PrimarySnapshot
    RunLog ..> RunStanding : standing() が導く（保存しない）
    RunRecord --> DiffKind
    RunRecord "1" *-- "0..*" ScanCount
    ScanCandidate ..> ScanCount : 実行の記録には種類と件数だけを残す
    InvariantResult --> InvariantLayer
    InvariantResult --> InvariantOutcome
    ScanCandidate --> ScanKind
    ScanCount --> ScanKind
    LineageSession ..> RunCapture : close が渡す
    RunCapture "1" *-- "0..*" CapturedStep
    StepRecord ..> CapturedStep : close が理由と時刻を落として写す
    RunCapture "1" *-- "0..*" JoinRecord
    RunCapture ..> RunRecord : 実行の命令が results に写す
    LineageSession ..> DataScope : close が、実行の命令から渡された宣言で評価する
    MetricMaterial ..> InvariantResult : 層 E が読む
    MetricMaterial --> Aggregation
    DataScope "1" *-- "0..1" ExpectedCount : denominator_count
    DataScope "1" *-- "0..*" ValueRange : ranges
    DesignCheck ..> RunLog : 不変条件の項目は実行の記録から作る
    DesignCheck --> CheckSubject
```

| 型 | 種類 | 不変条件 |
|---|---|---|
| `RunLog` | 集約ルート | 実行の命令だけが書く。実行は足すだけで、前の実行を書き換えない。最新の実行の digest の組が今の notebook・verdict・分析設計と違えば、計算の点検は不変条件の項目を食い違いにする。verdict があるのに記録が無いときも同じである |
| `RunRecord` | エンティティ | 実行の通し番号で区別する。`verdict_digest` が無い実行（途中で止まった実行）と、`closed` が偽の実行（締めの呼び出しが無い実行）は、破れが無くても「成り立った」とは読まない。`design_digest` は点検の記録と同じ関数（`models/check.py::design_digest`。`COMPARED_FIELDS` だけを hash する）で作る。結果のレビューで状態が変わっても、今の組を指さなくはならない。`base_run` は破れが最初に出て、verdict を書いた実行の番号で（verdict を書かずに止まった実行は、破れがあっても直す前の実行にならない。分析者が読みうる数をまだ出していないため。[ADR-0102](../adr/0102-the-run-command-tells-the-kinds-an-agent-may-fix.md) の 8）、分析者が食い違いに答えるまで後の実行が引き継ぐ。`design_digest` が直す前の実行と違う実行は、notebook が同じでも `diff_from_base` に `outside` を持つ |
| `InvariantResult` | 値オブジェクト | `observed` は数だけを持つ。`label` は決めた文字の型に合うものだけを持つ。`not_checkable` は破れに数えない |
| `DiffKind` | 列挙 | 実行の命令が、直す前の実行の notebook の本文と今の本文を比べて決める。エージェントは申告しない。1つの差分に複数の種類が含まれることがある |
| `PrimarySnapshot` | 値オブジェクト | 実行ごとに、分析設計の primary の指標ごとに1つ、分析設計の順に持つ（41.1 で、1つからリストに変えた。ADR-0100 の 9）。`RunLog.standing()` が、直す前の実行と最新の実行のこの値を比べる。verdict を書かなかった実行は持たない |
| `DataScope` | 値オブジェクト | 不変条件の宣言のキーはどれも任意で、型の合わない値は保存の前に拒む。省いたキーは dump に出ず、分析設計の digest に入らない。期間は、列と、始めか終わりの少なくとも片方を組で持つ。知らないキーは残す（ADR-0101） |
| `MetricMaterial` | 値オブジェクト | 集約の種類（`Aggregation`）に要る数を必ず持つ。`ratio` は分子と分母、`mean` は合計と件数、`sum` は合計、`count` は件数。数は有限で、件数は0以上の整数（ADR-0101） |
| `RunLog.standing()` | 集約ルートの問い合わせ | 最新の実行と、その `base_run` の実行の2件だけを読む。読む順は「直してよい種類」の節の1〜6である。間の実行は読まない。返す値は `RunStanding` で、読みの順1〜6に1つずつ当たる（41.1 で足した。ADR-0100 の 9） |

### State Diagram

不変条件の項目の結果は保存した状態ではなく、`design_io check` が実行の記録から読む（`RunLog.standing()`）。直しの流れを合わせて描く。

```mermaid
stateDiagram-v2
    [*] --> 実行した: design_io run
    実行した --> 成り立った: 破れが無く、締めの呼び出しがある
    実行した --> 破れがある: 破れが1つ以上
    破れがある --> 直して実行した: 差分が F1〜F3 だけ
    破れがある --> 食い違い: 直してよい種類に当たらない
    直して実行した --> 直して通った: 破れが消え、主指標の judgment と sample_size が直す前の実行と同じ
    直して実行した --> 破れがある: 破れが残り、直しをやめる条件に当たらない
    直して実行した --> 食い違い: 直しをやめる条件に当たり、直す前に戻して走らせ直した（元の破れが残る）
    直して実行した --> 食い違い: 直しを残したが、主指標が直す前の実行と違う（点検が止める）
    成り立った --> [*]: 点検の項目は agrees
    直して通った --> [*]: 点検の項目は agrees（直した中身を添える）
    食い違い --> [*]: 点検の項目は differs。終え方の問いの冒頭に出る
```

図は、最新の実行が今の組を指していて、締めの呼び出しがある場合の流れである。それ以外の場合を含めた読み方は次の表のとおり（判断C）。上の行ほど先に当てる。

| 最新の実行 | 点検の項目 |
|---|---|
| verdict があるのに、実行の記録が無い。または最新の実行が今の notebook・verdict・分析設計の組を指さない（実行の命令を通さずに走らせた、実行の後に notebook か宣言を書き換えた） | `differs` |
| 破れが1つ以上残る。または、分析設計に宣言があるのに層 C の結果が無い（US-3 AC 2）。または、`RunLog.standing()` が食い違いと読む（直す前の実行との差分に直してよい種類の外がある。US-2 AC 3。差分が無いのに破れが消えた。主指標の `judgment` か `sample_size` が直す前の実行と違う。US-2 AC 4） | `differs` |
| 締めの呼び出しが無く、分析設計に宣言も無い（段の記録を読む層 B が確かめられない） | `not_checkable` |
| 破れが無く、締めの呼び出しがある。宣言や `sample_size` が無くて確かめられなかった不変条件があってもよい | `agrees`。確かめられなかった不変条件を添える。`RunLog.standing()` が「直して通った」と読めば、直した中身（差分の種類の全部）も添える |

宣言は任意なので、宣言が無いことは項目を `not_checkable` にしない。締めの呼び出しは契約が求めるので、無いことは `agrees` にしない。
verdict を書かずに止まった実行は、この表に入らない。verdict のファイルが無ければ点検そのものが無く、古い verdict が残っていれば1行目に当たる。

## Module Responsibilities

Story の実装に合わせて埋める。

| モジュール / 関数 | 責務（する） | 境界（しない → 委譲先） |
|---|---|---|
| `skills/_shared/design_run.py::run_notebook` | 実行の命令の本体。分析設計と notebook を読み、notebook をサブプロセスで走らせ、評価と走査を呼び、実行の記録に実行を1件足す。直す前の実行の notebook の写しを書く | 不変条件を評価しない → `invariants.evaluate`。走査しない → `scan.scan_run`。直す前の実行の番号を決めない → `RunLog.appended`。データソースに問い合わせない |
| `skills/_shared/design_run.py::load_runs` | 実行の記録を読む。無い、読めない、リンク、別の分析設計の記録は「無い」と返す | 点検の項目を作らない → `design_check.code_items`（41.6） |
| `skills/_shared/diff_kinds.py::classify_diff` | 直す前の実行の notebook と今の notebook を `ast` で読み、差分の種類（F1・F2・F3・外）を返す。直せる所の値を抜いた残りの木と、文ごとの cell の並びが同じときだけ F1〜F3 と読む。結合と乱数の呼び出しは `invariants_code` の読み取りで見つける。`fixable_by` は、破れの種類と数から、その破れを直せる種類（F1・F2・F3 か、無し）を返す（[ADR-0102](../adr/0102-the-run-command-tells-the-kinds-an-agent-may-fix.md)） | notebook を走らせない。F1 の実行の条件（右のキーの重複と行数）を見ない → `design_run._diff_against_base` が `RunCapture.joins` で確かめる |
| `skills/_shared/design_run.py::stop_fixing`、`FixStop` | 直しをやめる理由（`outside`・`primary_moved`・`newly_broken`・`same_kind_twice`）を決め、命令の JSON の `stop_fixing` に出す。同じ直す前の実行を持つ実行のどれかで出た理由は、直す前の notebook に戻した後の実行でも出し続ける。走らせ直した実行は材料にしない（ADR-0104 の 4）。`run_json` は `broken` の各行に `fixable_by` を付け、今の notebook が直す前の実行の notebook と同じかを `notebook_is_base` に出す | 記録に書かない。notebook を戻さない → `/analysis-notebook` の Step 5（実行エージェントが写しを置いて走らせ直す） |
| `skills/_shared/design_run.py::_answered_since` | journal の `reflect` の出来事の時刻が最新の実行の時刻以上なら、今回の実行を分析者が答えた後の最初の実行と読む。時刻の無い実行と、読めない journal は答えた後と読まない | journal を書かない → `design_io journal-append`（`/analysis-reflection` の Step 3） |
| `skills/analysis-notebook/SKILL.md` の Step 4・5、`skills/data-lineage/SKILL.md`、`skills/analysis-auto/references/execution-brief.md` | notebook を `design_io run --id <id>` で走らせる。Step 5 は命令の JSON の値（`stop_fixing`・`notebook_is_base`・`base_run`・`exit_code`・`wrote_verdict`・`broken`・`fixable_by`）だけで場合を分け、`fixable_by` が種類を名指しした破れだけを直す | 差分の種類と、直しをやめる条件を自分で決めない → `design_run`。直してよい種類の条件の正本 → `notebook-contract.md` の「What an agent may fix on its own」 |
| `skills/_shared/design_run.py::with_packages` | notebook が import する名前と `package_allowlist.yaml` から、`--with` に渡す pip 名を決める | 許可リストの外の import を止めない → `/premortem` とエージェントの手順（今のまま） |
| `src/insight_blueprint/models/run.py::RunLog` | 実行の記録の形と規則。`appended` が直す前の実行の番号と差分の種類を決め、`standing` が最新の実行と直す前の実行の2件を読む | ファイルを読み書きしない → `design_run`。主指標を比べる規則は `primary_moved`（同じファイル）。差分の種類を読まない → `diff_kinds.classify_diff` |
| `src/insight_blueprint/lineage/channel.py` | 命令と notebook の間で、宣言（`declared.json`）と `RunCapture`（`capture.json`）を渡す。場所は `INSIGHT_RUN_DIR` | 宣言で評価しない → `LineageSession.close`（41.3）。分析設計のファイルを探さない |
| `src/insight_blueprint/lineage/tracker.py::LineageSession` | 段の記録と結合の記録を持つ。`merge` は結合の件数を数え、例外を出さない。`mark` は直前の段に決めた語の名前を付ける。`close` は受けた3つの表から `RunCapture` を組み、`channel.hand_over` で命令に渡す。notebook が別の表を渡したら破れにする | 宣言を評価しない → `lineage/declared.py::evaluate_declared`。結合の件数を期待と照らさない、段の連続を確かめない → `invariants.evaluate`（41.5）。分析設計のファイルを探さない → `channel.declared_scope` |
| `src/insight_blueprint/lineage/declared.py::evaluate_declared` | 層 C を評価する。宣言（`DataScope`）、`df_clean`、`raw_df` の行数、段の記録、`results` の値の材料だけを読み、`DECLARED_KINDS` の順に結果を返す。宣言の無い種類は確かめられない、宣言があるのに確かめる材料が無いものは破れにする | データソースを読まない。例外を外へ出さない。層 A・B・E → `invariants.evaluate`（41.4、41.5）。点検の項目を作らない → `design_check.code_items`（41.6） |
| `src/insight_blueprint/lineage/exporter.py::export_lineage_as_mermaid` | 段の記録から lineage の図を書く。主の表でない表の段は、その表の始めのノードからの別の鎖にする | 行数を確かめない → `invariants.evaluate`（41.5） |
| `skills/_shared/invariants.py::evaluate` | 実行の後に、層 A・B・E を評価する入口。41.1 では空を返す | 中身 → 41.4、41.5。層 C は notebook の中で評価する → `LineageSession.close`（41.3） |
| `skills/_shared/invariants.py::step_results` | 層 B のうち、締めの呼び出しが渡す段の記録と結合の記録を読む3つ（`step_chain`・`rows_grow_when_declared`・`join_expectation`）。主の表の段の連続は、層 C と同じ `models/run.py::steps_from_raw_to_clean` の段だけを連ねる | notebook のコードを読まない → `invariants_code.code_results`（41.4）。締めの呼び出しの無い実行は確かめられないにする |
| `skills/_shared/invariants.py::material_results` | 層 E。主指標ごとに `material_value`・`groups_add_up`・`denominator_rows` を出す。verdict の `material` を `MetricMaterial` で読み、計算は `material.recomputed` に任せる | 主指標でない指標を照らさない。群の名前をラベルにしない。点検の項目を作らない → `design_check.code_items`（41.6） |
| `skills/_shared/scan.py::scan_run` | 実行の後に、verdict の文字、`data_load` 以外の cell、締めの呼び出しの文字と、verdict の群の行を走査し、`ScanKind` の4つの件数を返す（0件も返す）。群の行は分析ノートと同じ規則で読む | 記録に書かない → `RunLog.appended`。場所と伏せた先頭を返さない。journal を読まない（実行の後の走査は実行が作ったものだけを見る） |
| `skills/_shared/scan.py::scan_sent` | 送るファイルの本文（文字参照と escape を戻した行）と、そのファイルに表が載る分析設計の群の行を走査し、場所・種類・件数・伏せた先頭と承認の画面の1行を返す | ファイルを読まない・書き換えない（本文は命令が渡す）。送ることを止めない → 分析者の承認（ADR-0016） |
| `skills/_shared/tree_read.py::render`、`skills/_shared/tree_report.py::report` | `--upload` のページとレポートを書いた後、書いた本文と表が載る分析設計の指標を `scan_sent` に渡し、出力の JSON に `scan` を足す | 走査しない → `scan.py`。`--upload` なしの `render` は走査しない |
| `skills/tree-upload/SKILL.md`、`skills/report-export/SKILL.md` の Step 3 | `scan` の `text` を承認の画面にそのまま並べる | 自分で探さない・数えない・値を出さない。走査で送ることを止めない |
| `hooks/validate-design.py`、`validate.py::validate_runs_write` | `.insight/designs/*_runs.yaml` への Write・Edit・MultiEdit を、中身を読まずに止める | Bash からの書き込みは見ない（ADR-0100 の 2） |
| `src/insight_blueprint/models/design.py::DataScope` | 不変条件の宣言のキーを型で検証する。省いたキーを dump から落とす（`DECLARED_KEYS`） | 宣言を評価しない → `LineageSession.close`（41.3）。宣言を画面に出さない → `design_note.py::_data_scope` と `handover.py::_values`（41.11） |
| `src/insight_blueprint/models/material.py::MetricMaterial`、`recomputed`、`denominator_of`、`figures_of`、`single_denominator` | verdict の `material` の形と、集約の種類ごとの要る欄・値の計算式・分母を数える欄を1か所に定める。指標の分母がちょうど1つの値のときにその値を返す。層 C の分母の件数と層 E は、ここから分母を読む。notebook の契約の例は、構造テストがこの型で確かめる | verdict を読んで検証しない。分析設計の `aggregation` と照らさない、値と計算し直した値を比べない → `invariants.material_results`（41.5） |
| `skills/_shared/check_invariants.py::invariants_item` | 実行の記録と分析設計から、不変条件の項目を State Diagram の下の表の順に読み、結果と、画面がそのまま出す文（破れの名前と数、走らせ直すこと、直すのは分析設計のこと、外の差分の場合、直した中身、確かめるものが無かった種類）を返す | ファイルを読まない → `design_check`。実行の記録を書かない → `design_run`。直す前の実行の読み → `RunLog.standing()` |
| `skills/_shared/design_check.py::record_check`・`check_reading` | 点検を書くときに `load_runs` と `RunLog.is_current` で不変条件の項目を作る。書くときの最新の実行の番号を記録に書き、読むときは今の最新の実行の番号と比べ、違えば済んでいないと読む | 項目の読み方 → `check_invariants`。画面の言葉 → `design_note_check` |
| `src/insight_blueprint/models/precheck.py::COUNTING_KEYS` | 直しても範囲を変えた印が付かないキーを並べる | 印を読む規則は変えない → `_scope_changes_of`・`changes_scope`（#443〜#446） |
| `skills/_shared/design_run.py::run_again` | 手元のデータソースだけを読む分析を、最新の実行が読める verdict を書いて今のファイルを指し、走らせ直した実行でないときだけ、`run_notebook` と同じ道でもう1回走らせ、層 D の結果を足した実行を1件足す。走らせないときは理由（`NotRunBecause`。`design_io run` なら止まる場合も `refused` と理由の文）を終了コード0で出し、記録を変えない | 差分の種類と直す前の実行を決めない → `RunLog.appended`。道を分けない → 手順は出力を読まずに点検へ進む |
| `skills/_shared/design_run.py::reads_locally`、`skills/_shared/source_probe.py::is_local_source` | 分析設計の `source_ids` が全部カタログにあり、全部が手元のファイル（カタログのパスはリポジトリの中、環境変数の DuckDB は分析者が指すファイル）を指す CSV か DuckDB かを答える。判定は `probe_source` が読むファイルを決める関数（`_local_path`）と同じ | データソースを開かない（ファイルがあるかだけを見る）。カタログを書かない |
| `skills/_shared/design_check.py::invariants_before_a_conclusion`、`skills/_shared/check_invariants.py::not_run_again_item` | 任された結論の前に、点検の数の確かめの項目を返す。合っていても、最新の実行の層 D が `not_run_again_yet` なら、走らせ直していないことを食い違いとして返す | 拒まない → `tree_delegation._require_numbers_that_held`。文の頭を付けない → `difference_line` |
| `skills/_shared/invariants.py::again_result`、`not_run_again` | 層 D。2つの verdict を `parse_verdict` の形で比べ、違う指標の数（`metrics_moved`）とほかの違うキーの数（`parts_moved`）を数え、走らせ直した側の verdict が読めなければ破れ（`verdict_unread`）にする。点検の数の確かめは、最新の実行が今のファイルを指さなくても層 D の破れを先に言う（`check_invariants._not_these`）。走らせ直していない実行には、手元の分析なら `not_run_again_yet`、ほかは `source_not_local` の `not_checkable` を返す | ファイルを読まない → `design_run` |
| `skills/analysis-reflection/references/computation-check.md` の段 1 | 点検の最初に `design_io run-again` を呼び、何が出ても（断られても）stderr を読まずに次の段に進む。対話の流れと任せた実行の両方がこの手順を呼ぶ | 走らせるかを決めない → `run_again`。結果を読まない → 点検の数の確かめ |

## Sequence Diagram

単独の `/analysis-notebook` の流れを描く。まとめて任せた実行では、「同じセッション」が実行エージェントになり、
`design_io check` と任された結論は対話エージェントが呼ぶ。

```mermaid
sequenceDiagram
    actor U as 分析者
    participant A as 実行エージェント（単独では同じセッション）
    participant R as design_io run
    participant N as notebook（サブプロセス）
    participant L as 実行の記録
    participant C as design_io check
    participant P as 分析ノート
    U->>A: 分析設計（data_scope に不変条件の宣言）を承認する
    A->>A: notebook を書く（結合は件数を記録する呼び出し、締めは verdict の cell）
    A->>R: run（分析設計の id）
    R->>R: 分析設計から宣言を読む
    R->>N: 走らせる（宣言を渡す）
    N->>N: 締めの呼び出しが、渡された宣言で層 C を評価する
    N-->>R: verdict、段の記録、結合の件数、層 C の結果、raw_df の行数
    R->>R: 層 A・B・E を評価し、走査する（LLM もデータソースも使わない）
    R->>L: 実行を1件足す（digest の組、結果、走査の候補の種類と件数）
    R-->>A: 破れの一覧と、直す前の実行との差分の種類
    alt 破れが無い
        Note over A: そのまま journal に記録する
    else 破れが直してよい種類に当たる
        A->>A: notebook を直す（F1〜F3 だけ）
        A->>R: run（もう一度）
        R->>L: 実行を1件足す（直す前の実行の番号、差分の種類、主指標の値）
        R-->>A: 破れの一覧、差分の種類、直す前の実行と今の主指標の値
        alt 破れが消え、judgment と sample_size が直す前の実行と同じ
            Note over A: 直しを残す。点検が「直して通った」と読む
        else 直しをやめる条件に当たった
            Note over A: 直しをやめる（US-2 AC 4）
            A->>A: notebook を直す前に戻す
            A->>R: run（戻した notebook）
            R->>L: 実行を1件足す（直す前の実行と同じ notebook。破れが残る）
        else 破れが残り、直しをやめる条件に当たらない
            Note over A: 別の種類の直しを試す（同じ種類は2回まで）
        end
    else 破れが直してよい種類に当たらない
        Note over A: 直さない。食い違いとして出る
    end
    A->>C: check（点検エージェントの返事）
    C->>L: 実行の記録を読む（最新の実行が今の組を指すか。直す前の実行との差分の種類と主指標）
    C->>C: 不変条件の項目を作る（コードが決める。返事では上書きできない）
    C-->>A: 点検の1行
    A->>P: 分析ノートを作り直す（点検の節に不変条件の行）
    alt 不変条件の項目が食い違い
        A->>U: 【終え方の問いの冒頭】このまま読むか、計算し直させるか
    else 食い違いなし
        A->>U: 読むものと、点検が済んだことの1行
    end
```

境界の補足: データソースに触るのは notebook の `data_load` の cell だけで、実行の命令も評価もデータソースを読まない。
外へ送る前の走査はこの図の後に、`/tree-upload` と `/report-export` の KEEP ゲートで送るファイルに回る。

## Decisions

Story の実装に合わせて書く。

### Decision: a-fix-of-the-data-scope-passes-the-whole-scope

- What: `data_scope` を直すときは、宣言のキーも入れて丸ごと渡す、と skill の文書（`skills/analysis-auto/references/handover.md`、`skills/analysis-design/SKILL.md`）に書く。`design_io update` と `design_io self-check` が欄を丸ごと置き換える決まりは変えない。
- Why: Story 41.2 のレビューが、3つの文だけで `data_scope` を直すと宣言のキーが消えることを、実際に流して見つけた。`grain_keys` と `denominator_count` だけを宣言した分析設計では、範囲を変えた印も付かない。
- Criteria: この Epic で触るファイルの重なり（`skills/_shared/design_io.py` は波1で 41.1 が触る）と、更新の決まりを変える影響の広さ（`data_scope` 以外の欄も同じ決まりで動く）。決め手は前者。
- Affected modules: `skills/analysis-auto/references/handover.md`、`skills/analysis-design/SKILL.md`、`tests/skills/test_data_scope_declaration_structure.py`
- Alternatives considered: `design_io update` が `data_scope` をキーごとに合わせる（更新の決まりを変えるので ADR が要る。`design_io.py` を 41.1 と同じ波で触ることになる）。消えた宣言のキーに範囲を変えた印を付ける（判断D と US-3 AC 5 に反する）。
- Consequences: 文を読まずに3つの文だけを渡したエージェントは、今も宣言を消せる。消えたことは直しの記録に残る。宣言を画面に出す 41.11 の後に、分析ノートで宣言が消えたことが見えるかを確かめ、足りなければ命令を変える。
- 改めた（2026-12-18、Epic のゲート。Eiji が PM セッションで承認）: 命令を変えた。`design_io update` と `design_io self-check` は、変更の `data_scope` が渡さなかった宣言のキーを今の値のまま残し、`null` で渡したキーを消す（ADR-0101 の 7）。skill の文書は「丸ごと渡す」をやめ、宣言のキーを消すときは `null` で渡すと書く。宣言のキー以外は今までどおり丸ごと置き換える。

### Decision: layer-a-gives-one-result-per-metric-of-the-design

- What: 層 A は、分析設計の指標ごと、不変条件ごとに1行を出す（`finite_values`・`interval_bounds`・`p_value_range` は全部の指標、`judgment_between_lines`・`hypothesis_direction`・`sample_size_integer` は主指標だけ）。行の並びは分析設計だけで決まり、verdict が無い実行も同じ行を `not_checkable` で出す。verdict に無い指標と、確かめる数が1つも無い指標（区間も p 値も書いていない、など）も `not_checkable` にする。分析設計に無い verdict の指標は読まない。判定の細部は次のとおり。
  - 有限であることを読むのは `value`・`support_line`・`reject_line`・`threshold` と、区間の両端である。null、NaN、無限、文字は有限でない。`sample_size` が 0 の群の行は読まない。
  - 区間は、`kind`・`level`・`lower`・`upper` が揃ったものだけを読む（契約が欠けた項目を無いものとして読むのと同じ）。値が区間の中にあることは、`kind` が `confidence` の区間だけで確かめる。
  - 値が2本の線の間（両端を含まない）のときだけ、`judgment` が `inconclusive` であることを確かめる。線の上や外側は、どちら向きの線かが `comparison` の文にしか無いので確かめない。
  - `sample_size` は、notebook が書いた文字が0以上の整数のときだけ成り立つ（`1200.0` は破れ）。主指標の群の行の `sample_size` も読む。
- Why: 41.6 が点検の項目にまとめるとき、どの指標の何が破れたかをラベル（指標の名前）で示せる。行の並びが verdict の中身で変わらないので、同じ分析設計の実行どうしを行ごとに比べられる。群の名前は分析者のデータから来るので、ラベルにしない（US-1 AC 5）。
- Criteria: US-1 AC 5（ラベルは分析設計にある名前だけ）、US-1 AC 3（同じ入力で同じ結果）、DesignDoc の層 A の行の文。決め手は US-1 AC 5。
- Affected modules: `skills/_shared/invariants.py`、`src/insight_blueprint/models/run.py::OBSERVED_NAMES`
- Alternatives considered: 不変条件ごとに1行にまとめる（どの指標が破れたかが分からない）。HDI と ETI の区間にも値が入ることを求める（歪んだ事後分布の HDI は平均を外しうるので、正しい notebook を破れにする）。
- Consequences: 指標が多い分析設計では行が増える（指標あたり3行、主指標は6行）。ADR-0052 より前の `confidence_interval` は読まない（新しい実行は `interval` を書く）。分析設計の指標の名前がラベルの型に合わない（空白を含む、65文字以上）と、ラベルは空になり、そうした指標が2つあると行を見分けられない。

### Decision: nothing-to-read-is-not-checkable-and-nothing-found-holds

- What: 層 A・B の各不変条件は、読んだものを数（`observed`）にし、結果は `skills/_shared/invariant_counts.py::counted` が1か所で決める。読むものが無いとき（verdict が無い、指標が p 値を書いていない、コードが構文を通らない、cell が契約の7つでない）は `not_checkable`。読んで該当が無いとき（merge が1つも無い、try が無い）は `held` で、数は0。判定の書き間違い（線の間の判定、`hypothesis_direction`）も数（`misjudged`）にする。
- Why: レビューが、層 A は「数える物が0個なら `not_checkable`」、層 B は「0個なら `held`」と、同じ「確かめる物が無い」を2通りに出していると見つけた。41.6 が点検の項目に出す前に、コードで1つの決まりにしておかないと、画面の言葉を組む側が「joins が0なら」と自分で分けることになる（FLOW-0027）。verdict の任意の項目は書かなくてよいので、無いことは確かめられなかったことである。コードは全部読めているので、呼び出しが無いことは確かめた結果である。
- Criteria: US-3 AC 1（宣言なしで効く）、FLOW-0027、DesignDoc の層 A の「`sample_size` が無ければ確かめられないと記録する」。決め手は FLOW-0027。
- Affected modules: `skills/_shared/invariant_counts.py`、`skills/_shared/invariants.py`、`skills/_shared/invariants_code.py`、`src/insight_blueprint/models/run.py::OBSERVED_NAMES`（`misjudged`）
- Alternatives considered: どちらも `not_checkable` にする（try の無い notebook が「確かめられない」になり、点検が見比べるものが無かったと読む）。どちらも `held` にする（p 値を書かない指標が「成り立った」と読める）。
- Consequences: 41.5 は層 E と段を読む層 B も、`counted` に数と破れを決める名前を渡す形で書く。

### Decision: the-verdict-numbers-are-read-one-way

- What: verdict の数を読む関数 `finite_number` と `whole_count` を `skills/_shared/notebook_files.py` に置き、層 A と `design_run._snapshot`（`RunRecord.primary`）の両方が使う。負の `sample_size` は、どちらも整数と読まない。
- Why: レビューが、`sample_size: -3` の実行で、層 A は破れにするのに `PrimarySnapshot.sample_size` は -3 を記録すると見つけた。同じ文字を2つの関数が別に読んでいた。
- Criteria: 同じ値を出す所を揃えること（ブリーフ）。決め手はそれ。
- Affected modules: `skills/_shared/notebook_files.py`、`skills/_shared/design_run.py`、`skills/_shared/invariants.py`
- Alternatives considered: 層 A だけ負の数を断る（同じ実行で2つの読みが残る）。
- Consequences: Story 41.1 の出力が変わる。負の `sample_size` を書いた verdict の実行は、`primary` の `sample_size` が null になる。

### Decision: layer-b-reads-the-code-of-the-notebook-without-running-it

- What: 層 B のうちコードを読む5つ（`join_cardinality`・`expanding_steps`・`no_try`・`tracked_row_drops`・`seeded_random`）は、notebook を `ast` で読み、実行しない。ラベルは空にする。読み方は次のとおり。
  - 結合・行が増える段・乱数はファイル全体を読む（`data_load` の結合も `raw_df` を作る）。try は `data_prep` から `verdict` の cell、行を減らす呼び出しは `data_prep` の cell だけを読む。cell が契約の7つでない notebook では、この2つを `not_checkable` にする。読めない（構文が通らない）notebook では5つとも `not_checkable`。
  - 結合は `df.merge(...)` と `pandas.merge(...)` を数え、`validate` が文字の `1:1`・`m:1`（`one_to_one`・`many_to_one`）でなければ破れにする。変数で渡した `validate` も破れ（実行しないと読めない）。`DataFrame.join` は数えない（`str.join` と見分けられない）。
    件数を記録する結合（`LineageSession(...)` を代入した名前の `merge`。41.3）は、`expect` が `1:1`・`m:1` なら成り立つ。
    多対多の結合（`validate="m:m"`、`expect="m:m"`）は、`tracked_pipe(..., expands=True)` で行が増えると宣言した段の関数の中でだけ認める。
  - 行が増えると宣言した段（`expands=True`）は、その段の関数（定義した関数か lambda）に結合・`explode`・`pandas.concat` が無ければ破れ（`expanding_steps`）。notebook が定義していない関数も破れ。宣言の無い段で行が増えることは、段の記録を読む 41.5 が確かめる。
  - 行を減らす呼び出しは `drop_duplicates`・`dropna`・`head`・`tail`・`nlargest`・`nsmallest`・`query` の7つで、`data_prep` の cell だけで数える。`tracked_pipe` に渡した関数（`def`、名前に代入した lambda、`partial` に包んだ関数）と、その関数が名前で呼ぶ notebook の関数の中、`print`・`display` の引数の中、式だけの文（表示のための `raw_df.head()`）は数えない。式だけの文でも `inplace=True` を渡したものは数える。
  - 乱数は、名前を import からたどって読む。`numpy.random.default_rng` と大文字で始まる生成器は引数の種、`numpy.random` の関数は `numpy.random.seed` の呼び出し、標準の `random` の関数は `random.seed` の呼び出し、`DataFrame.sample` は `random_state`、`train_test_split` は `random_state`、`scipy.stats.bootstrap`・`permutation_test`・`monte_carlo_test` は `random_state` か `rng` で種を読む。None の種は種が無いと読む。種を渡して作った生成器のメソッド（`rng.normal`）は数えない。
  - コードを読む部分は `skills/_shared/invariants_code.py` に分け、`invariants.evaluate` が層 A の後に呼ぶ。41.5 は層 E と段の記録を読む層 B を `invariants.py` に足す。
- Why: 評価にデータソースも LLM も使わない（US-1 AC 3・4）。実行すると notebook の副作用が2回起きる。
- Criteria: US-1 AC 3、US-1 AC 4、DesignDoc の層 B の行。決め手は US-1 AC 3。
- Affected modules: `skills/_shared/invariants_code.py`、`skills/_shared/invariants.py`
- Alternatives considered: 行を減らす呼び出しを `sample` まで広げる（ブートストラップの `sample(frac=1, replace=True)` は行を減らさない）。`print` の中も数える（中身を見せるだけの `head()` で破れになる）。行の削減を `data_prep` から `verdict` まで数え、契約に `analysis` でも `tracked_pipe` を通すと書く（`query` での部分集合や t 検定の前の `dropna` を破れにし、41.7 の直しと分析者の手間が増える）。代入した結果が `results` に渡るものだけを数える（データの流れを追う分コードが大きくなる）。
- Consequences: 名前で読むので、別名の関数や `getattr` を通した呼び出しは見えない。
  `analysis` と `viz` の cell の行の削減は数えない（PM が案A に決めた。決め手は正しい notebook を破れにしないこと）。`analysis` の `.dropna()` で分母が変わることは、層 E の「全体の分母が名前を付けた段の行数と合う」が捕まえる。ただしそれは verdict に値の材料があり、名前を付けた段があるときだけで、材料の無い指標ではこの削減を誰も捕まえない。
  契約（`notebook-contract.md`）に「欠損と重複の除外は `data_prep` で `tracked_pipe` を通す」を書くかは 41.3 が決める。
  `data_prep` で件数を数えるだけの式（`raw_df["id"].dropna().nunique()`）も削減と数えて破れにする（代入した結果の行き先は追わない）。
  表示のための `df_clean.sample(5)` も種の無い乱数と数える。直してよい種類の F2（定数の種を足す）で害なく直せるため。
  段の関数は、`tracked_pipe` に渡した関数（`def`、名前に代入した lambda、`functools.partial` に包んだ関数、その場の lambda）と、それが名前で呼ぶ notebook の関数で、行の削減・多対多の結合・行が増える段の3つが同じ読み方を使う。関数を作って返す関数（`tracked_pipe(make(a), ...)`）の段は読めず、段の関数が無いものとして読む。段の関数が呼ぶ補助の関数を段の外からも直接呼ぶと、その中の削減は段の中と読んで数えない（見逃す側の穴）。`random.Random(1).sample(...)` は `DataFrame.sample` と読み違えて種が無いと数える。
### Decision: layer-c-is-evaluated-by-the-closing-call-from-the-declaration-alone

Story 41.3 が「この Story で決めること」として決めた、層 C の判定の細部と、命令に渡す形。

- What:
  1. 締めの呼び出しは `session.close(raw_df=raw_df, df_clean=df_clean, results=results)` で、キーワード引数3つだけを受ける。確かめるキーと列は、命令が渡した宣言（`channel.declared_scope()`）からだけ決まる。`__main__` の `raw_df`・`df_clean` と別の表を渡した実行は、`close_reads_the_notebook_tables` の破れにする。
  2. 層 C の種類と、答える宣言のキーの対応を `models/run.py::DECLARED_KINDS` に持つ。`grain_unique`・`grain_no_missing`（`grain_keys`）、`period_within`（期間の3つのキー）、`value_range`（`ranges`）、`dropped_share`（`max_dropped_share`）、`denominator_count`（`denominator_count`）。`evaluate_declared` は、この順に必ず全部の種類を返す。
  3. 宣言の無い種類は `not_checkable` を1件返す。宣言があるのに確かめる材料が無いもの（宣言した列が `df_clean` に無い、`df_clean` が表でない、分母を数える段も材料も無い、評価の途中で例外が出た）は、`observed` が空の `broken` にする。`not_checkable` にすると、notebook が列の名前を変えるだけで破れが消える。実行の記録の上で「確かめる材料が無かった破れ」を見分ける手がかりは、`observed` が空であることだけである（41.6 が画面の文を分けるなら、これを読む）。
  4. ラベルは宣言にある列の名前（`grain_keys`・`period_column`・`ranges` のキー）を `safe_label` に通したものだけ。型に合わない列の名前（空白を含むなど）は空のラベルになる。段の名前は `STEP_MARKS` の語（`denominator` だけ）に限り、自由な名前を受けない。`observed` の名前は `OBSERVED_NAMES` に限る。
  5. 期間は両端の日を含む。`period_start` の 0:00 以上、`period_end` の翌日の 0:00 未満を期間の中と読む（終わりの日の 23:59:59.999999 は中）。タイムゾーンつきの列は、変換せずに書かれた時刻で比べる。日時の型でない列は ISO 8601 として読み、値ごとにオフセット（`+09:00`、`Z`）を切り落としてから比べる。切り落とすのは `時:分` をコロンで書いた形の後ろのオフセットだけで、コロンの無い基本形式（`20260110T100000+0100`）でオフセットが混ざる列は、数の無い破れになる（夏時間のある地域の列はオフセットが2種類混ざり、pandas がまとめて読むのを断るため）。読めない値は範囲外に数える（`01/02/2026` のように月日の順を推測する形は読まない）。欠損は `missing` に数え、破れにしない。
  6. 値域は両端を含む。数でない列は数に直し、直せない値は範囲外に数える。欠損は `missing` に数え、破れにしない。
  7. 落とした行の割合は、主の表（`table` が空）の段のうち、`df_clean` ができた後の cell（`analysis`・`viz`・`verdict`・`lineage`）の段と、`raw_df` を作るまでの段を除いた全部が減らした行数の合計を、`raw_df` の行数で割る。`raw_df` を作るまでの段とは、`imports` と `data_load` の cell の段のうち、`rows_before` が `raw_df` の行数と同じ段が現れるより前の段である（読み込みのときに絞る段は数えず、`raw_df` を代入した後に同じ cell で落とした行は数える）。上限と同じ値は成り立つ（分数で比べ、浮動小数の誤差で端が動かない）。`raw_df` が 0 行なら割合は 0 とする。
  8. 分母の件数は、`denominator` の名前を付けた段の後の行数を読む。その段が無ければ、`results["metrics"]` の値の材料が示す分母（`ratio` は `denominator`、`mean` と `count` は `count`）がちょうど1つの数のときに、その数を読む（指標ごとに分母が違えば、確かめる材料が無いものとして破れにする）。許容幅は `expected × (1 − tolerance)` 以上 `expected × (1 + tolerance)` 以下で、両端を含み、丸めない。10進で計算する（期待 1000・許容 0.05 で 950 と 1050 は成り立ち、949 と 1051 は破れる）。
  9. 命令に渡す段の形（`CapturedStep`）は、行数、段の関数の名前、cell の名前、表の名前、`expands`、段の名前を持ち、段の理由と時刻を持たない。cell の名前は、段が走ったときの `__main__` の行から、その上の `# %% <名前>` を読んで決める。`RunCapture` に `clean_rows`（`df_clean` の行数）を、`JoinRecord` に `duplicated_left_keys` を足した。
  10. 層 C が読む段は、命令に渡す形（`CapturedStep`）にした後の段である。記録に残る段と、層 C が数えた段は同じになる。種類ごとの検査は `lineage/declared.py::_CHECKS` の1つの表に置き、どの宣言のキーがあれば検査するかは `DECLARED_KINDS` だけが決める。
  11. `session.merge` は pandas の `validate` を使わない。期待（`expect`）と件数を照らして破れにするのは、段の記録を読む層 B（41.5）である。
- Why: US-3 AC 2・AC 3 と US-1 AC 3〜5。判断1（どの不変条件も実行を例外で止めない）。
- Criteria: 破れが notebook の書き方で消えないこと（US-3 AC 3）、実行の記録に行の値が入らないこと（US-1 AC 5）、同じ入力で同じ結果になること（US-1 AC 3）。決め手は1つ目で、3 と 1 の後半はそのために足した。
- Affected modules: `src/insight_blueprint/lineage/tracker.py`、`src/insight_blueprint/lineage/declared.py`、`src/insight_blueprint/lineage/exporter.py`、`src/insight_blueprint/models/run.py`、`skills/analysis-notebook/references/notebook-contract.md`
- Alternatives considered: 宣言があるのに確かめられないものを `not_checkable` にする（列の名前を変えると破れが消える）。段の名前を自由な文字にする（`safe_label` は形しか見ないので、行の値が名前に入る）。`StepRecord` を1つの型のまま命令に渡す（段の理由が `capture.json` に入る。型で落とせない）。落とした行の割合を `raw_df` と `df_clean` の行数の差で出す（行を増やす結合が、落とした行を打ち消す）。文字の日付を形式の推測で読む（最初の値が形式を決め、後の値が読めずに範囲外になる。合成の notebook で実際に起きた）。
- Consequences: 欠損だけの日付の列や値の列は破れにならない（粒度のキーの欠損は `grain_no_missing` が見る）。空白を含む列の名前を2つ以上 `ranges` に宣言すると、結果のラベルが空になり、どの列の結果かを記録から読めない。`1:1` の結合を確かめるために `duplicated_left_keys` を足したが、キーの欠損は数えない。`close` の後に `df_clean` を作り直す notebook は確かめない（`close` は `lineage` の cell の最後に書く、と契約に書いた）。エージェントが `capture.json` を直接書けることは、ADR-0100 の残る穴のままである。レビューで分かった、直さずに残すもの: 年だけの文字（`"2024"`）は1月1日と読まれる。粒度のキーの欠損は、`grain_unique` の重複と `grain_no_missing` の欠損の両方に数えられる。notebook の本体を関数（`main()`）に包むと、段の cell は関数を呼んだ行の cell になる。`# %% <名前>` の形の行が三重引用符の文字列の中にあると、cell の区切りと読む。`close` を関数の中から呼び、その関数のローカルの `df_clean` が `__main__` のものと違うと、`close_reads_the_notebook_tables` が破れになる。値の材料の `ratio` の分母が件数でなく金額のとき、分母の件数は金額を期待件数と照らす。`data_load` の cell の段で行を減らした後に同じ行数まで増やし直してから `raw_df` にすると、その段が落とした行を数える。`data_load` の cell で2つの読み込み元を `table=` を付けずに段で絞ってから結合し、片方の元の行数が `raw_df` の行数とたまたま同じだと、そこから後の `data_load` の段を数える（主の表でない表の段に `table=` を付ける契約の外の書き方）。読み込みのときに絞る notebook（`raw_df` を作る段がある）は、層 B の「主の表の最初の段の `rows_before` は `raw_df` の行数と同じ」と食い違うので、41.5 は、`raw_df` の行数から始まる最初の段をこの規則の「最初の段」にする。`session.record` に手で作った `StepRecord`（負の行数、型に合わない表の名前）を渡した notebook と、`capture.json` を書けない環境では、`close` が例外を出す（どれも契約の外の書き方で、実行は「締めの呼び出しが無い」と記録される）。

#### 千万行の表での計測（Story 41.3、2026-12-15）

層 C の全部の種類（粒度のキー、期間、値域2列、落とした行の割合、分母の件数）を、1000万行・5列（整数2、日時1、小数2。メモリ上で 343 MB）の合成の表で評価した。
Apple M4（メモリ 24 GB）、Python 3.14.0、pandas 3.1.2。表を作った後に `evaluate_declared` を3回続けて呼び、1回ごとの時間と、プロセスの最大のメモリ（`ru_maxrss`）を読んだ。

| 粒度のキー | 1回の時間（1度目の3回） | 1回の時間（2度目の3回） | 評価の前のメモリ | 最大のメモリ |
|---|---|---|---|---|
| 整数の列2つ（`user_id`、`day`） | 1.25 秒、1.15 秒、1.40 秒 | 2.51 秒、2.56 秒、2.55 秒 | 865 MB | 1722 MB、1676 MB |
| 整数の列1つ（`user_id`） | 0.51 秒、0.43 秒、0.40 秒 | 0.81 秒、0.73 秒、0.60 秒 | 867 MB | 939 MB、936 MB |

- 2度目は、レビューの直しの後に同じスクリプトで測った。時間が約2倍になったのは端末の負荷による（2度目の load average は 24。ほかのセッションがテストを回していた）。
  直す前と後の重複の数え方（`frame[keys].duplicated` と `frame.duplicated(subset=keys)`）を同じプロセスで3回ずつ比べると、2.65〜2.98 秒と 2.61〜2.88 秒で差が無かった。時間は「空いた端末で1秒台、混んだ端末で2〜3秒」と読む。メモリは2度とも同じである。
- キーが2つのときに増える約 860 MB は、`DataFrame.duplicated` がキーの組を1つの表に写して hash するためで、表の大きさの約2.5倍である。キーが1つなら約 70 MB しか増えない。
- メモリは、キーが複数の分析で表の2〜3倍の空きが要る。足りずに `MemoryError` が出たときは、notebook を止めずに、`_run` が `grain_unique` を `observed` が空の破れにする（この道は計測では通していない）。
- 測っていないもの: 文字のキー（hash が重く、メモリも増える）、3つ以上のキー、1億行。文字の日付の列（ISO 8601 の解析が入る）。

### Decision: layer-e-computes-the-primary-metric-again-from-one-table-of-formulas

- What: 層 E は主指標ごとに3行を出す。`material_value`（指標と各群の行で、`value` が材料から計算し直した値と合う。集約の種類が分析設計の `aggregation` と合う）、`groups_add_up`（群の材料の合計が全体の材料と合う）、`denominator_rows`（全体の材料の分母が、`denominator` の名前を付けた最後の段の `rows_after` と合う）。ラベルは `safe_label(metric.target)` で、群の名前はラベルにしない。決めたこと:
  1. 計算の表は `models/material.py` の1か所に置いた。集約の種類ごとの要る欄（`_NEEDED_FIELDS`）、分母を数える欄（`_DENOMINATOR_FIELD`。`ratio` は `denominator`、`mean` と `count` は `count`、`sum` は無し）、値の計算式（`recomputed` の `match`）を並べる。`MetricMaterial` の検証、層 E、層 C の分母の件数（`declared._counted_denominator`）が同じ所を読む。値と計算し直した値は、浮動小数の誤差（相対 1e-9、絶対 1e-12）までを同じとみなす。計算し直した値が件数（整数）なら、等しいときだけ合う。丸めた `value` は破れになるので、契約（`notebook-contract.md`）に「材料を持つ指標の `value` は丸めない」と書いた。
  2. 書いてあるのに読めない `material`（型が違う、要る欄が無い、4つでない種類、NaN、浮動小数に収まらない桁の数）は `material_value` の破れ（`unreadable`）にする。材料を書くことは、計算し直せるという主張だからである。層 C の分母の件数は、読めない材料を飛ばして残りから1つの分母を探す（変えていない）。主指標の読めない材料は層 E が破れにする。主指標でない指標の読めない材料は、層 C が飛ばし層 E も見ないので、`denominator_count` を宣言しない分析ではどの層も破れにしない。分母が 0 の `ratio` と件数が 0 の `mean` は値を持たないとし、`value` が有限の数でなければ（NaN か書いていない）合う、有限の数なら合わないとする。
  3. 分析設計の `aggregation` が4つの値のどれとも完全に同じでないとき（空、日本語、`Ratio`）は、材料が書いた種類で計算し直し、その行を `aggregation_unchecked` に数える。破れにはしない。4つのどれかで材料の種類と違えば `aggregation_differs` で破れにする。
  4. 群が全体を分けるとみなすのは、全体と全部の群が、同じ種類の読める材料を持つときだけである。そのとき、種類の要る欄ごとに群の合計が全体と合うかを数え（`sums_off`）、全体と全部の群が `sample_size` を整数で書いていれば、その合計も照らす。重なる群と全体の一部しか持たない群は材料を書かない、材料の無い群があれば合計は照らさない、`sample_size` は全部の行が書いたときだけ照らす、と契約に書いた。分析設計の `aggregation` が自由な文字なら材料の種類で計算し直すことは、`skills/analysis-design/SKILL.md` に書いた。
  5. 照らすのは主指標だけである（層 E の行の「主指標と各群」）。
  6. `denominator_rows` の分母は、verdict の全部の指標（主指標でないものも）の全体の材料から分母を集め、値がちょうど1つのときだけその値を使う（`material.py::single_denominator`）。値が2つ以上に分かれれば、主指標ごとの行は全部 `not_checkable` にする。層 C の分母の件数（`declared._counted_denominator`）も同じ関数を通す。入力の違い（層 C は notebook の中の Python の数、層 E は verdict の文字を JSON として読み直した数）は、関数の手前でそれぞれ `MetricMaterial` に揃える。計画外の判断で、PM が案B（値が1つなら照らす）に決めた。
- Why: 41.2 の申し送り（要る欄と計算を1つの表に寄せる、読めない材料と分母 0 の扱いは 41.5 が決める）。層 C と層 E が別々に「分母を取る種類」を書くと、片方だけ直したときに食い違う（ブリーフの「同じ値を出す所」）。群が分けるかを verdict から機械で見分ける手がかりは材料しか無い。
- Criteria: US-5 AC 1〜3、US-1 AC 5（ラベルは分析設計の名前）、FLOW-0027（出力にある情報だけで出し分ける）。決め手は、同じ数を1つの表から読むこと。
- Affected modules: `src/insight_blueprint/models/material.py`、`src/insight_blueprint/lineage/declared.py`、`skills/_shared/invariants.py`、`skills/_shared/invariant_counts.py`（`Observed` に小数を許した。分母の材料が小数のため）、`src/insight_blueprint/models/run.py::OBSERVED_NAMES`、`skills/analysis-notebook/references/notebook-contract.md`
- Alternatives considered: 分母を、主指標ごとにそれぞれの材料と照らす（分母の違う2つの主指標、例えば訪問の割合と注文あたりの平均で、片方が必ず誤った破れになる）。分母の欄を持つ主指標がちょうど1つのときだけ照らす（分母が同じ2つの指標を、層 C は照らすのに層 E は照らさない）。書かれた桁で丸めて比べる（`1` と書いた値は 0.5 まで違っても合い、比の平均と平均の比の取り違えを見逃す）。読めない材料を `not_checkable` にする（材料の綴りを1つ間違えるだけで検算が消える）。群が分けるかを notebook に宣言させる（契約にキーが1つ増える。材料の有無で足りる）。
- Consequences: verdict の数は書かれた文字のまま読まれるので、層 E は各数を JSON として読み直してから `MetricMaterial` に通す（計画外の判断）。`12.0` と書いた件数は notebook の中と同じく件数と読まない。層 C は notebook の `results`（Python の値）を、層 E は verdict の文字を読むので、読む元は違うが、分母の欄は同じ表から決まる。比較の許容は float64 を前提にしている。float32 の列から作った `mean` と、正と負が打ち消し合う `sum` の群の合計は、誤った破れになりうる。`ratio` の分母が件数でなく金額のとき（売上 ÷ 費用）は、名前を付けた段の行数と照らすと誤った破れになる。その指標では段に名前を付けないか、材料を書かない。分母の材料は `observed` の `count` に入る（層 C の `denominator_count` と同じ名前）。同じ行の材料を3つの検査がそれぞれ読み直すが、費用は小さいので1回にまとめていない。`not_checkable` の `observed` は空なので、`groups_add_up` と `denominator_rows` が確かめられなかった理由（群が無い、群に材料が無い、印の段が無い、材料が `sum`）は出力から見分けられない。41.6 が理由で出し分けるなら、先に出力に理由を足す（FLOW-0027）。群を `groupby` の既定で作ると、欠損のキーの群が落ちて `groups_add_up` が破れになる（意図どおり）。材料の無い指標は、層 E では確かめられないのままである。分析設計に `aggregation` を4つの値で書かない指標は、材料が書いた種類を信じるしかない（`aggregation_unchecked` で読める）。

### Decision: layer-b-reads-the-steps-on-the-chain-layer-c-counts

- What: 段の記録を読む層 B は3行を出す。`step_chain`: 主の表は `steps_from_raw_to_clean` が返す段（層 C が落とした行を数える段）だけを、`raw_rows` から始めて連ね、最後の段の `rows_after` を `clean_rows` と照らす。段が1つも無ければ `raw_rows` と `clean_rows` を照らす。主の表でない表は、表ごとに記録の順に連ねる。`rows_grow_when_declared`: 全部の段のうち行が増えた段で、`expands` の無いものを数える。`join_expectation`: `1:1` は左右、`m:1` は右のキーの重なりが0であること。締めの呼び出しの無い実行は3つとも確かめられない。`raw_rows` か `clean_rows` が分からない実行は `step_chain` だけ確かめられない。
- Why: 41.3 の申し送りのとおり、読み込みのときに絞る notebook（`data_load` で 2000 行を 1000 行にして `raw_df` にする）を破れにしないため、層 C と同じ「最初の段」を使う。`analysis` の cell の段は、`df_clean` の部分集合をそれぞれ全部の行から作ることがある（2つの段が両方 `clean_rows` から始まる）ので、連ねると誤った破れになる。計画外の判断として、主の表の連続を `raw_df` から `df_clean` までに限った。
- Criteria: US-3 AC 1（段の記録から導く不変条件は宣言なしで効く）、DesignDoc の層 B の「段の連続」の行、層 C と食い違わないこと。決め手は、同じ段を層 B と層 C が数えること。
- Affected modules: `skills/_shared/invariants.py`、`src/insight_blueprint/lineage/declared.py`、`src/insight_blueprint/models/run.py`（`steps_from_raw_to_clean` を `declared.py` からここへ移した。`declared.py` は pandas を import するので、実行の命令から読むと pandas の無い環境で `design_io` が import できなくなる）、`OBSERVED_NAMES`
- Alternatives considered: 主の表の全部の段を連ねる（`analysis` の cell の部分集合で誤った破れになる）。最初の段を「主の表の最初の段」とする（読み込みのときに絞る notebook が破れになる）。
- Consequences: `analysis` の cell で `tracked_pipe` を通さずに行を変えても `step_chain` は捕まえない。分母が変わったなら、材料のある主指標では `denominator_rows` が捕まえる（41.4 の残る穴のうち、材料のある指標の分）。`clean_rows` と `JoinRecord.duplicated_left_keys` は、41.3 が足したとおりに使った。結合がどの段の中で呼ばれたかは記録に無いので、増えた行を結合ごとに照らさない。`expands=flag` のように変数で渡すと、コードを読む層 B（`expanding_steps`）はその段を数えない（定数の `True` だけを宣言と読み、破れにしない）。行が増えたかと宣言の実際の値は、段の記録を読む `rows_grow_when_declared` だけが照らす。主の表でない表は cell を問わず記録の順に連ねるので、同じ `table=` の段の列を2回始めると破れになる（契約は `table=` を結合の前に整える別の元データに限っている）。

### Decision: the-line-of-a-small-group-is-five

- What: 小さい群は標本サイズが5より小さい群の行とし、線は定数 `skills/_shared/scan.py::SMALL_GROUP_BELOW` に置く。`.insight/config.yaml` では変えられない。
- Why: 判断6は線を決めずに残した（申し送りの 41.8）。走査の候補に挙げるかどうかが、この線だけで決まる。
- Criteria: 表の小さいセルを出さないときに広く使われる線であること、分析者が設定を書かずに使えること、作るものを増やさないこと（YAGNI。線を変えたいという分析者の声はまだ無い）。走査は並べるだけで送ることを止めない（US-4 AC 4）ので、線が組織の決まりと違っても、見落とすのは数件の候補であり、送る前に分析者が表を見る。決め手は最後の2つ。
- Affected modules: `skills/_shared/scan.py`
- Alternatives considered: 3（群の値から個人の値を戻しやすい線だが、人事のデータで5人の群の平均給与を見逃す）。10（候補が増え、群に分けた探索のほとんどの表が候補になる）。`.insight/config.yaml` の `scan.small_group_below`（読み手が1つしかない設定を先に作ることになる。組織の決まりで線を変えたい声が出たら、キーを足しても今の動きは変わらない）。
- Consequences: 線が10の組織では、5〜9件の群は候補に挙がらない。設定のキーを後で足すときは、`config_loader.py` に読む関数を足し、`scan_run` と `scan_sent` に線を渡す。

### Decision: the-command-that-writes-the-file-to-send-scans-it

- What: 外へ送る前の走査は、送るファイルを書く命令が回す。`tree_io render --upload` と `tree_io report` は、書いた本文と、そのファイルに表が載る分析設計の群の行を走査し、出力の JSON に `scan`（場所・種類・件数・伏せた先頭と、承認の画面に出す1行 `text`）を足す。`/tree-upload` と `/report-export` の Step 3 は、`delegated_stated` と同じく、`scan` の行をそのまま写す。
- Why: US-4 AC 1 は、送るファイルを承認の前に走査し、候補を承認と同じ画面に並べることを求める。
- Criteria: 走査するファイルと送るファイルが同じであること（エージェントが別のファイルを渡す道が無いこと）、画面の行をコードが組むこと（FLOW-0027）、命令を増やさないこと。決め手は1つ目。
- Affected modules: `skills/_shared/scan.py`、`skills/_shared/tree_read.py::render`、`skills/_shared/tree_report.py::report`、`skills/tree-upload/SKILL.md`、`skills/report-export/SKILL.md`
- Alternatives considered: 送るファイルのパスを受ける新しい命令（`scan_io` のような bin を足す。エージェントが渡すパスと送るパスが別になりうる）。エージェントがファイルを読んで探す（値をモデルの文脈に入れることになり、候補の値そのものをチャットに出さない AC 3 を文で守ることになる）。
- Consequences: `tree_io render`（`--upload` なし）は走査しない。手元の図を開くだけで、外へ送らないため。レポートは、答えのある論点に結びついた分析設計の表だけを載せるので、群の行もその分析設計のものだけを見る。図の PNG は走査しない（Scope の範囲外）。

### Decision: the-shapes-the-scan-looks-for

- What: 走査が探す形を次に決める。認証情報は AWS のアクセスキー（`AKIA`・`ASIA`）、Google の API キー（`AIza`）、秘密鍵のヘッダ、サービスアカウントの JSON の `"type": "service_account"`、利用者名とパスワードを含む接続の文字列。個人情報はメールアドレス、0 で始まり `-` で区切った電話番号と `+81` の電話番号、検査用の数字が合う12桁の個人番号。接続の値は `/Users/…/`・`/home/…/`・`C:\Users\…\` のパス、`.internal`・`.corp`・`.lan`・`.intra`・`.intranet`・`.local` で終わるホスト名、プライベートの IPv4 アドレス。HTML は文字参照を戻し、Markdown は `\` の escape を外してから探す。伏せた先頭は、値の先頭から4文字までで、値の長さの4分の1を超えない（最低1文字）。末尾に「…」を付ける。小さい群は伏せた先頭を持たない。小さい群の場所は「分析設計 {id} の指標 {指標の名前} の {n} 番目の群（標本サイズ {k}）」とし、群は名前でなく番号で呼ぶ。指標の名前に、本文と同じ形（`scan.py::_found`）が1つでも当たれば、名前の代わりに「{i} 番目の指標」と呼ぶ（レビューの指摘を受けて PM が案A に決めた）。指標も群も、verdict の `metrics` と `groups` に書かれた順に1から数える。群を持たない指標も番号を1つ取る。実行の記録には、見つからなかった種類も0件で、`ScanKind` の4つを順に残す。
- Why: Architecture の「走査」の表は種類と見つけ方の方向だけを決めていた。誤検知を画面にどう出すかも、ここで決める。
- Criteria: 伏せた先頭から値を戻せないこと（US-4 AC 3。4分の1までなら、8文字のメールアドレスでも2文字しか出ない。AWS のアクセスキーでは決まった頭の `AKIA` だけが出る）、分析者が検索で場所を探せること、誤検知の少なさ（個人番号は検査用の数字で、電話番号は区切りの形で絞る）、値をモデルの文脈に入れないこと、記録で「走査して0件」と「走査していない」（Story 41.8 より前の実行の `scan: []`）を分けられること。
- Affected modules: `skills/_shared/scan.py`、`docs/UBIQUITOUS_LANGUAGE.md`
- Alternatives considered: 区切りの無い10〜11桁の電話番号も探す（ID の列と重なり、候補の多くが誤検知になる）。GitHub や Slack のトークンも探す（今の利用者のデータソースに出ない。出たら形を足す）。見つけた種類だけを記録に残す（0件と走査していない記録を分けられない）。
- Consequences: 承認の画面には、形だけで探すので ID や数の列、0 で始まる日付を個人番号や電話番号と取り違えることがある、と1行添える。区切りの無い電話番号、日本語の氏名、社員番号は候補に挙がらない。画面にもそう書く。レビューで実際に試して、次の誤検知と見落としが残ることを確かめた（探す形は変えない）。誤検知: `01-02-2024` のような 0 で始まる日付、notebook のコードの `X@beta.values`（空白の無い行列積）や `threading.local`。実行の記録の件数が増えるだけで、値は残らない。見落とし: 空白で区切った個人番号（`1234 5678 9018`）、括弧で区切った電話番号、全角の数字。実行の後の走査は verdict の JSON の数を文字として読まないので、数として書いた12桁の値は実行の記録では0件になり、送る前の走査（表に出た文字を読む）で初めて挙がる。正規表現は、文字の並びの途中から読み始めない形にして、長い1行でも行の長さに比例する時間で終わらせる。指数の大きい標本サイズは整数にする前に線と比べる。

### Decision: the-item-of-the-invariants-says-in-its-note-what-to-do

Story 41.6 が「この Story で決めること」として決めた、不変条件の項目の読み方と画面の言葉。

- What:
  1. 不変条件の項目（`CheckSubject.invariants`）は `design_io check` が `skills/_shared/check_invariants.py::invariants_item` で作る。読む順は State Diagram の下の表のとおりで、次の順に当てる。最新の実行が無い、または `RunLog.is_current` が偽なら `differs`。次に、最新の実行の破れ・宣言があるのに層 C の結果が無いこと（`DECLARED_KINDS` のキーが宣言されている種類で、結果が無いか `not_checkable`）・`RunLog.standing()` が `outside`・`unexplained`・`primary_moved` を、全部 `differs` の文に並べる。破れは締めの呼び出しの有無より先に当てる（表の2行目が3行目より上）。どれも無く `closed` が偽なら `not_checkable`。それ以外は `agrees`。`standing()` の前に `is_current` を当てる。
  2. 画面の言葉: 項目の言葉は用語集の見せる言葉「数の確かめ」。結果の言葉は、ほかの項目と分けて「合っている」「合わなかった所がある」「確かめるものが無かった」（`design_note_check.py::INVARIANT_RESULT_WORDS`。初版の見本の言葉）。点検の1行は、今までの文の後ろに「数の確かめ: （結果の言葉）。」を足し、「分析設計と違う所が N つある」の N と「見比べるものが無かった」には数の確かめを数えない。節の `CHECK_LEAVES` は「数が正しいかは、データから数え直しては確かめていない。見ているのは…コードが確かめた結果（数の確かめ）だけである」に書き換えた（論点ツリーの凡例と、チャットの最初の点検の前の2文も同じ定数か同じ文）。破れは「キーの重複: 合わなかった。行数 1000 件、重複 12 件。」の形で、kind と `observed` の名前ごとの言葉（`KIND_WORDS`・`OBSERVED_WORDS`）で出す。知らない kind は書かれたまま出す。実行の番号は「N 番目の実行」と言う（「回目」は論点ツリーのページとレポートが振り返りの回に使う語で、`tree_words.py` だけが綴る）。用語集が使わないと決めた語（直す前の実行、実行の命令、締めの呼び出し）は、それぞれ「直す前の分析コード」「分析コードを実行した」「分析コードが最後まで走っていない」と言う。
  3. 問いの段の数と答えの2択は変えない。DesignDoc が問いに求める2文（記録が無い・組を指さないときは「実行し直すと確かめられる」、層 C の破れでは「直すのは分析設計のほう」）と、外の差分の3つの場合のどれに当たるか（分析設計の digest が違えば分析設計を書き換えた、notebook の digest が違えば直して通った後の書き換えか、戻して消した）と「このまま読んでよい」は、コードが項目の `note` に書く。`design-ask.md` は `note` を書かれたまま出すだけで、場合を自分で分けない（FLOW-0027）。一覧の見出しは「分析設計と違う所」から「点検で見つかった所」に、前置きの文は数の確かめも含む形に変えた。
  4. 「直して通った」は `CheckResult` に値を足さず、`agrees` の項目の `note` に「エージェントが直して通った。直す前の分析コードは N 番目の実行で、直したのは（差分の種類の言葉を全部）。」と書く。保存済みの9項目の記録は、読むとき（`judges` が None）だけ不変条件の項目が無いことを認め、書くとき（`record_check` は必ず `judges` を渡す）は求める。不変条件の項目は `cell` を求めない。
  5. `not_checkable` の理由（41.4 の申し送り）は出し分けない。`agrees` の文の「確かめるものが無かった: （kind の言葉）」の1つの言い方にまとめる。`invariants.py` も `invariants_code.py` も触らない。
  6. 走査の件数（`RunRecord.scan`）は点検の節に出さない。
- Why: US-2 AC 1、US-2 AC 3、US-1 AC 2、US-3 AC 2・AC 4。画面の文がコードの出力に無い条件で出し分けないこと（FLOW-0027）。
- Criteria: AC、FLOW-0027、用語集の見せる言葉（ADR-0083）、DesignDoc の Scope（問いの段と2択を変えない）。決め手は FLOW-0027 で、文を `note` に寄せたのはそのため。
- Affected modules: `src/insight_blueprint/models/check.py`、`skills/_shared/check_invariants.py`、`skills/_shared/design_check.py`、`skills/_shared/design_note_check.py`、`skills/_shared/tree_words.py`（凡例の1文）、`skills/analysis-reflection/references/computation-check.md`・`design-ask.md`・`design-reflection.md`、`docs/UBIQUITOUS_LANGUAGE.md`
- Alternatives considered: `CheckResult` に `fixed` を足す（判断で外した。点検の記録を読む所が全部増える）。`CheckItem` に直した種類の欄を足し、画面が言葉を選ぶ（Domain Model を変える。`note` で足りる）。`not_checkable` の理由を出力に足して出し分ける（41.5 と同じ `invariants.py` を触る。分析者が理由で取る行動が変わらない）。走査の件数を点検の節に出す（候補は送る前の承認の画面に出る。点検は計算を見る節で、件数だけでは分析者がすることが無い）。
- Consequences: 破れの言葉は `KIND_WORDS` に無い kind では内側の名前のまま出る。41.5 が足す kind（層 E と段の記録を読む層 B）は、41.5 の後に `KIND_WORDS` へ足す（`tests/test_check_invariants.py` が、読むもの無しの `invariants.evaluate` が返す kind に言葉があることを確かめるので、足し忘れると落ちる）。`OBSERVED_NAMES` に名前を足すときも `OBSERVED_WORDS` に足す（同じテストが一致を見る）。「合わなかった所がある」は、実行の記録が無いだけの食い違いにも出る（内容の欄が理由を言う）。宣言を1つも書いていない分析設計では、層 C の6つの種類が「確かめるものが無かった」に並ぶ。層 C の破れの note は「直すのは分析設計のほう」と言うが、食い違いへの問いの2択（このまま読む／分析設計どおりに計算し直させる）に分析設計を直す答えは無い。どこで分析設計を直すかは、戻り先を扱う Story（41.9・41.11）で決める（PM に渡した）。

### Decision: a-check-whose-runs-read-otherwise-now-is-not-done

- What: `DesignCheck` に `run_number`（点検したときの最新の実行の番号。実行の記録が無ければ None）を足す。不変条件の項目を持つ記録は、3つの digest が合うときだけ実行の記録を読み、`ran_as_now` で、いまの最新の実行の番号と違えば済んでいないと読む。不変条件の項目を持たない保存済みの記録は、番号を見ない。
- Why: 点検は verdict・分析設計・notebook の digest で済んだかを決める（ADR-0070 の 7）。`design_io run` が同じバイトの verdict を書き直すと、digest は変わらずに実行の記録だけが変わる。「実行の記録が無い」と記録した点検が、実行の後も済んだと読まれる（`tests/test_design_check.py::TestTheCheckReadsTheRecordOfTheRuns`）。実行の記録は足すだけなので、番号と3つの digest が同じなら、不変条件の項目の読みも同じになる。
- Criteria: US-1 AC 2（今の組を指す実行が無ければ食い違い。逆に、指す実行ができたら古い食い違いを出さない）、点検の言い回しを後の版で直しても記録済みの点検が済んだままであること（コード品質のレビューの指摘）。決め手は後者。
- Affected modules: `src/insight_blueprint/models/check.py::DesignCheck`、`skills/_shared/design_check.py::record_check`・`check_reading`
- Alternatives considered: 記録した不変条件の項目を、読むたびに今の実行の記録から作り直して比べる（最初の実装。`CheckItem` の等しさに `note` の文が入るので、言い回しを直した版を配ると記録済みの点検がすべて済んでいないと読まれる。画面を作るたびに分析設計の検証と文の組み立てが走る）。点検の記録に不変条件の項目を持たず、読むたびに作る（判断C は新しい記録が項目を持つと決めた）。
- Consequences: Domain Model の図の `DesignCheck` に欄が1つ増える。点検の後に実行すると、読みが同じでも点検は済んでいないと読む（点検し直せば済む。`/analysis-auto` で何度も実行し直す流れでは点検の回数が増える）。番号は実行の記録が足すだけであることに頼る。シェルで `{id}_runs.yaml` を消すか古い版に戻してから、同じファイルで同じ数だけ実行し直すと、破れのある実行でも前の点検が済んだまま残る（レビューで見つけた。起きる手順がまれなので塞がない。塞ぐなら最新の実行の記録の hash も覚える）。`check_reading` は、3つの digest が合い、記録が不変条件の項目を持つときだけ `{id}_runs.yaml` を読む。`load_runs` は記録の全体を読むので、結果 30 件の実行が 10 件で約 230ms、100 件で約 2.4 秒かかる（2026-12-15 にレビューで計った）。論点ツリーは済んだ点検を持つ分析設計の数だけ読む。遅さが問題になったら、`load_runs` の読み方を変える（`design_run.py` は 41.7 が触るので、この Story では変えない）。

### Decision: the-declaration-is-said-in-one-place-and-not-compared

- What: 不変条件の宣言を見せる言葉を `skills/_shared/declared_words.py` の1か所に置き、分析ノートの手法の節、任せる前の確認の行（見出しは「数の確かめに使う値」）、出す前の読み直しの直しの行（`precheck_words.change_label`・`change_texts`）がそこから取る。キーごとに1行で、`DECLARED_KEYS` の順に出す。何を出すかは `declared_words.declaration` の1か所で決める。宣言が無ければ「数の確かめに使う値: 書かれていない。」と出す（任せる前の確認で、読まないキーも無ければ、ほかの行と同じく「書かれていない。」）。`DataScope` が残す知らないキー（綴りの違う `grain_key`、文の `period` など）は「数の確かめに使わないキー」として名前だけ並べる。任せる前の確認の行は、分析設計の間で比べない。直しの行では、粒度のキーを項目に分けず、分析ノートと同じ1行で出す。`data_scope` を丸ごと直した行は、キーを「。」で区切る（値の中に「、」があるため）。機械が読まないキーは、直しの行でも分析ノートと同じく名前だけで呼ぶ（`period`）。新しいモジュールと比べないことの2つは計画外の判断で、PM が了承した（2026-12-16）。
- Why: US-3 AC 6。41.2 の申し送り（`_CHANGE_LABELS` にキーの語が無く、直しの行に `data_scope.grain_keys` がそのまま出る。綴りを間違えたキーは拒まれない）。宣言が無いことを出すのは、`data_scope` を文だけで渡して宣言が消えた分析設計（Decisions `a-fix-of-the-data-scope-passes-the-whole-scope`）を、分析ノートで見えるようにするためである。
- Criteria: 同じ値を出す所が同じ言葉と同じ決まりで出すこと（FLOW-0027）、ADR-0101 の 2（綴りを間違えたキーを拒まない）を分析者が気づける形で補うこと、ADR-0063 の 4（比べる行は何を数えるかと何から数えるか）。決め手は1つ目。
- Affected modules: `skills/_shared/declared_words.py`（新規）、`design_note.py::_data_scope`、`handover.py`（`HandoverRow.declared`、`_declared`。言葉を持たないモジュールで、この行だけが言葉の層を通した値を持つ）、`handover_words.py`、`precheck_words.py`、`docs/UBIQUITOUS_LANGUAGE.md`
- Alternatives considered: 宣言が無ければ何も出さない（宣言が消えたことが分析ノートで見えない）。読まないキーを出さない（綴りを間違えたキーは黙って確かめられないままになる）。宣言の行を比べる行に入れる（期間や値域は分析設計ごとに違うのが普通で、違いの印が毎回付く）。言葉を `design_note.py` に置く（`handover.py` と `precheck_words.py` から読むと、`design_note.py` の 799 行に足すことになり、言葉だけの葉のモジュールの方が向きが分かりやすい）。
- Consequences: Epic 41 より前の `data_scope` を持つ分析設計は、分析ノートに「数の確かめに使う値: 書かれていない。」が1行増える。文で `period` を書いた分析設計には「数の確かめに使わないキー: period」が出る。新しいプラグインが足したキーも、古いプラグインでは読まないキーとして出る。

### Decision: a-break-of-a-declaration-says-to-fix-it-with-analysis-design

- What: 層 C の破れの文（`check_invariants._FIX_THE_DESIGN`）に、「分析設計の値は /analysis-design で直す。直した後に計算し直させると、直した値で確かめ直す。」を足す。最新の実行の破れが全部、数のある層 C の破れで、確かめた結果が無い宣言も無いときだけ、「数の確かめで合わなかったのは、分析設計に書いた値だけである。分析設計の値のほうが違うなら、直すまでは「このまま読む」と答えてよい。」を続ける（層 C の破れは分析コードのせいでも起きるので、条件を文に残す。破れのある実行は `RunLog.standing()` が broken と読むので、直す前の実行との違いはこのとき出ない）。文に出すキーの名前は `DECLARED_WORDS` から組む。終え方の問い（`design-ask.md`）の2択は変えない。
- Why: 41.6 の残した論点。文は「直すのは分析設計のほう」と言うが、問いの2択に分析設計を直す答えが無かった。PM が「2択の構造は変えず、文で案内する」と決めた。
- Criteria: 画面と手順は `note` をそのまま出し、場合で文を足さない（41.6、FLOW-0027）。`design-ask.md` は「宣言がデータに合わなければ分析設計で直すことと、このまま読んでよい場合を、コードが note に書いた」と既に言っているので、変えない。`design_io update` は分析が始まった後も `data_scope` を直せる（`skills/analysis-design/SKILL.md` が止めるのは検証仮説・主指標・意図だけ）。
- Affected modules: `skills/_shared/check_invariants.py`
- Alternatives considered: 問いに3つ目の答え「分析設計を直す」を足す（問いの段の数と答えの2択を変えない、と DesignDoc の Scope が決めている）。「このまま読む」を条件なしで言う（最初の実装。レビューの指摘で、分析コードを直すべき層 A・B の破れが同じ文に並ぶときにも勧めてしまい、FLOW-0027 に反した）。
- Consequences: 文は点検の記録に残るので、結論を書いた後の分析ノートの点検の表にも「このまま読む」と答えてよい、が出る（問いが開いているかはコードの出力に無い。レビューで見つけ、残した）。ほかの点検の項目（分母など）に食い違いがあるときは、計算し直させる方が合うが、数の確かめの項目はそれを知らない。「このまま読む」と答えて結論を書いた後に宣言を直すと、分析設計の digest が変わり、次の点検で数の確かめは「実行し直すと確かめられる」と出る。

### Decision: a-metric-measured-per-group-holds-the-whole-material-without-a-value

- What: 群で測った指標（`groups` を持つ指標）は、全体の `material` を `value` 無しで `groups` の横に持ってよい。層 E の `material_value` はその全体の `material` を読み、集約の種類を設計と照らすが、値とは照らさない（`invariants.py::_measured_per_group`）。`groups_add_up` と `denominator_rows` はその全体の `material` を読む。
- Why: ゲートで AC を照らしたとき、US-5 AC 2・3 が契約どおりの verdict では働かないと分かった。契約は「1つの指標は `value` か `groups` のどちらかを持ち、両方は持たない」と決めているのに、`_groups_add_up` は `value` のある entry の `material` を全体として読んでいた。全体に `material` だけを書くと `material_value` が破れ、書かなければ `groups_add_up` と `denominator_rows` は `not_checkable` になった。テストは契約に反する形（`value` と `groups` を両方持つ）でしか、この確かめを通していなかった。
- Criteria: AC が約束した確かめが、契約どおりに書く分析者に働くこと（US-5 AC 2・3）。契約の「`value` か `groups` のどちらか」を変えないこと。Eiji が PM セッションで案 A（Epic の中で契約とコードを直す）を選んだ。
- Affected modules: `skills/_shared/invariants.py`、`skills/analysis-notebook/references/notebook-contract.md`
- Alternatives considered: AC 2・3 を一部のまま出し、#490 に回す（出した版では、層 E が群を一度も確かめない）。契約を変えて `value` と `groups` を両方持たせる（分析ノートとレポートが群の行を並べる規則を変えることになる）。
- Consequences: 判定を持つ主指標は契約上 `groups` を持てないので、層 E が群の合計を確かめるのは、判定を持たない主指標（探索の分析など）だけになる。判定を持つ分析の群は主指標でない指標に置かれ、層 E は照らさない（#490 と #496 に残る）。

### Cross-epic decisions (links to ADR)

- [ADR-0100: notebook の実行は実行の命令を通り、実行の記録は命令だけが足す](../adr/0100-the-run-command-alone-writes-the-record-of-the-runs.md):
  hook は Write と Edit を止め、Bash は止めない。直す前の実行の notebook は写し（`{id}_runs_base.py`）に持つ。命令と notebook は一時フォルダで値を渡す。
  `RunRecord.primary` をリストにし、`RunLog.standing()` は `RunStanding` を返す（41.1）
- [ADR-0102: 実行エージェントが直してよい差分の種類は実行の命令が決め、それ以外は食い違いとして分析者に出す](../adr/0102-the-run-command-tells-the-kinds-an-agent-may-fix.md):
  F1〜F3 の読み方（`ast` で骨組みを比べる）、主指標を比べる規則、`RunRecord.created_at` と journal の `reflect` から `after_answer` を決めること、
  命令が `stop_fixing` を出すこと、走らせる手順を `design_io run` に揃えること（41.7。ADR-0071 の 5 を改める）
- [ADR-0101: データの範囲は不変条件の宣言を型つきの任意のキーで持ち、省いたキーは digest に入らない](../adr/0101-the-data-scope-declares-invariants-in-typed-optional-keys-left-out-of-the-digest.md): 宣言のキーの型、知らないキーを残すこと、数え方のキーに2つ足すこと、集約の種類の4つの値、値の材料の形（Story 41.2）
- [ADR-0103: 任された結論は、数の確かめに食い違いが残る分析には書かず、「まだ使わない」にする](../adr/0103-a-delegated-conclusion-waits-for-numbers-that-held.md):
  `design_io conclude-delegated` が `design_check.invariants_now`（点検と同じ `invariants_item`。41.10 で、層 D の走らせ直しも待つ `invariants_before_a_conclusion` に置き換えた）で読んで拒み、理由「数の確かめ: {note}」を返す。
  任された判断では計算し直さない。分析者が「計算し直させる」と答えた分析は、渡し直す前に `reflect` を書く（41.9。ADR-0089 の 2 を広げる）
- [ADR-0104: 計算の点検の最初の段で、手元のデータソースだけを読む notebook を同じ入力でもう1回走らせる](../adr/0104-the-check-runs-a-notebook-of-local-sources-again-first.md):
  `design_io run-again` が、CSV と DuckDB だけを読む分析を1回走らせ直し、verdict の比べを層 D の結果として新しい実行の `results` に入れる。
  記録の型は変えない。`design_io run` は実行ごとに層 D を `not_checkable` と記録し、手元の分析（`not_run_again_yet`）とほかの分析（`source_not_local`）を種類で分ける（41.10。ADR-0070 の 1 を改める）

## Test Design Matrix

| Story \ Layer | Unit | Integration | E2E |
|---|---|---|---|
| Story 41.1 | ✓ | ✓ | —（命令を呼ぶ skill がまだ無い。走らせる手順を命令に切り替えるのは Story 41.7） |
| Story 41.2 | ✓ | ✓ | —（利用者が触る流れを足さない。宣言を評価する 41.3 と、検算の 41.5 の後に、Story をまたぐ流れで通す） |
| Story 41.3 | ✓ | ✓ | —（締めの呼び出しを書く手順を持つ skill は 41.7 が切り替える。Story をまたぐ流れで通す） |
| Story 41.4 | ✓ | ✓ | —（利用者が触る流れを足さない。結果を点検に出すのは 41.6） |
| Story 41.5 | ✓ | ✓ | —（利用者が触る流れを足さない。結果を点検に出すのは 41.6。合成の notebook 6つで `design_io run` を回し、記録に入る行を確かめた） |
| Story 41.6 | ✓ | ✓ | —（skill を走らせる自動テストは無い（ADR-0010）。点検の節と問いの言い回しは、言い回しの一覧を人間が読む段で確かめる） |
| Story 41.7 | ✓ | ✓ | —（skill を走らせる自動テストは無い（ADR-0010）。走らせる手順の文は構造テストで、命令は合成の notebook の実行の並び13通りで確かめた。Story をまたぐ流れで通す） |
| Story 41.8 | ✓ | ✓ | —（skill を走らせる自動テストは無い（ADR-0010）。承認の画面は、人間が実物の画面と言い回しの一覧を読む段で確かめる） |
| Story 41.9 | ✓ | ✓ | —（skill を走らせる自動テストは無い（ADR-0010）。手順の文は構造テストで、命令は合成の主題で、拒む・理由を写して「まだ使わない」にする・破れの無い分析に結論を書く・`reflect` の後の実行で `after_answer` が立つ、を実際に通した） |
| Story 41.10 | ✓ | ✓ | —（skill を走らせる自動テストは無い（ADR-0010）。点検の手順の文は構造テストで、命令は CSV を読む合成の notebook 4通り（同じ数、種の無い乱数、時刻に頼る数、BigQuery を読む分析）を実際に走らせて確かめた） |
| Story 41.11 | ✓ | ✓ | —（skill を走らせる自動テストは無い（ADR-0010）。分析ノートと任せる前の確認の画面は、合成の分析設計4件で `tree_io render` した実物から言い回しの一覧を抜き出し、人間が画面を読む段で確かめる） |
| Story をまたぐ流れ | —（通しテストは Integration に書く） | ✓ | —（skill を走らせる自動テストは無い（ADR-0010）。命令は `tests/tree_io/test_invariants_flow.py` が、手順が呼ぶ順に実物の notebook で通す） |

## Story Timeline

- 2026-12-15 — 初版: 設計案の判断1〜8（人間が 2026-12-15 に決めた）を移し、構成図・Domain Model 図・シーケンス図を足した
- 2026-12-15 — 初版: 見本を Artifact で見せた（分析ノートの点検の節、外へ送る前の承認の文、任されて決めたこと、実行の命令の出力、言い回しの一覧）。小さい群と読む件数は仮に5件未満とした
- 2026-12-15 — 初版のレビュー: 承認の前に `pstack:interrogate`（opus、fable、sonnet、haiku）に読ませた。実際のコードに当てて示せた指摘は25件。人間が判断A〜E を決め、本書を直した（Story を 41.11 まで11本、波を5つにした。直してよい種類は F1〜F3 の3つにした）
- 2026-12-15 — 初版のレビュー: 直した後に、書いた本人ではないレビュアーにもう4巡読ませた（指摘は16件、9件、8件、8件）。後の3巡の指摘は、エージェントの直しを実行の記録からどう読むかに集まった。実行を1件ずつたどる読み方は、巡ごとに別の実行の並びで破れた。そこで、破れが最初に出た実行（直す前の実行）と最新の実行の2件だけを比べる形にした。読み方は試作のコードにして、レビュアーが破った並びを含む27通りで確かめた（コミットしていない）
- 2026-12-15 — 人間が DesignDoc 初版と Domain Model の図を承認した（レビューの後の版。型は `RunLog`・`RunRecord`・`DiffKind`・`PrimarySnapshot`・`ScanCount`）
- 2026-12-15 — Story 41.2 completed: `DataScope` に不変条件の宣言のキー7つを型つきで足し、省いたキーを digest に入れない形にした。`COUNTING_KEYS` に `grain_keys` と `denominator_count` を足した。値の材料（`MetricMaterial`）と集約の種類（`Aggregation`）を足した（ADR-0101）。この端末にある実際の分析設計30件と点検の記録18件を、変更前と変更後のモデルで読み比べ、digest が同じことを確かめた。Domain Model の図に `ExpectedCount`・`ValueRange`・`Aggregation` と、`MetricMaterial` の `total` を足した
- 2026-12-15 — Story 41.1 completed: 実行の命令 `design_io run` と、命令だけが足す実行の記録（`{id}_runs.yaml`、`RunLog`）を足した。評価と走査は空の入口。申し送りの5項目は ADR-0100 に書いた。見本の notebook（`tests/integration/fixtures/sample_notebook.py`）を命令で実際に走らせ、実行の記録に主指標の値（9.0、supported、標本サイズ 3）が残ることを確かめた
- 2026-12-15 — Story 41.1: 承認済みの Domain Model から2点を変えた（`RunRecord.primary` をリストに、`RunLog.standing()` の返す値を `RunStanding` に。ADR-0100 の 9）
- 2026-12-15 — Story 41.1: レビュー（バグ・セキュリティとコード品質）の指摘を直した。同じ分析設計の同時の実行を断る、走らせる間に書き換わった notebook の実行を記録しない、アーカイブの名前の pip 名を断る、ほか。`observed` の名前とラベルを分析設計の名前に限ることは Story 41.3〜41.5 に渡した（ADR-0100 の Negative）
- 2026-12-15 — Eiji が PM セッションで、Story 41.2 の Domain Model の図の変更（`ExpectedCount`・`ValueRange`・`Aggregation` の追加と、`MetricMaterial` の `total`）を承認した
- 2026-12-15 — Story 41.1: 2026-12-15 Eiji が PM セッションで承認した（承認済みの Domain Model から変えた2点。`RunRecord.primary` をリストにすることと、`RunLog.standing()` が `RunStanding` を返すこと）
- 2026-12-15 — Story 41.4 completed: 層 A（verdict の6つ）と、層 B のうち notebook のコードを読む5つを評価した。合成の notebook 6つ（NaN の値、端の入れ替わった区間、`validate` の無い結合、種の無い乱数、try と `tracked_pipe` の外の `head`、どれも無いもの）を `design_io run` で走らせ、`results` の層 A・B の行が期待どおりに出ることを確かめた。`observed` の一覧に層 A・B の数の名前19個を足した
- 2026-12-15 — Story 41.8 completed: 実行の命令が実行のたびに走査し、種類と件数を実行の記録に残す。`tree_io render --upload` と `tree_io report` が書いたファイルと群の行を走査し、`/tree-upload` と `/report-export` の承認の画面に候補を並べる。小さい群の線は5（Decisions `the-line-of-a-small-group-is-five`）
- 2026-12-15 — Story 41.3 completed: `LineageSession` に `merge`・`mark`・`close` を足し、締めの呼び出しが層 C を評価して命令に渡すようにした。`observed` の名前を `OBSERVED_NAMES` に、段の名前を `STEP_MARKS` に限った。千万行の表での計測を Decisions に書いた。Domain Model は `CapturedStep` を足し、`RunCapture.clean_rows` と `JoinRecord.duplicated_left_keys` を足した（人間の承認を待つ）
- 2026-12-15 — Story 41.3: 見本を省いた（利用者に見せる画面を変えない。実行の記録に入る行は、合成の分析設計3つで `design_io run` を回して確かめた）
- 2026-12-15 — Story 41.3: 人間が Domain Model の図の変更を承認した（`CapturedStep` の追加、`RunCapture.clean_rows`、`JoinRecord.duplicated_left_keys`。`LineageSession.merge` の `how` と `hypothesis_direction` の名前も図に写した）
- 2026-12-15 — 人間が 41.8 の画面の言い回しの一覧を読んだ: 指摘 4 件（今直した 4 件、後の Story で直す 0 件）。「機械で」を「機械的に」にし、候補があるときの最初の文から種類を外し、行番号が見えないときに先頭の文字で検索する文を足し、候補が無いときの文を2文に分けた（44b1f6d）
- 2026-12-15 — Story 41.5 completed: 層 B のうち段の記録と結合の記録を読む3つ（`step_chain`・`rows_grow_when_declared`・`join_expectation`）と、層 E の3つ（`material_value`・`groups_add_up`・`denominator_rows`）を足した。計算の表を `material.py` の1つに寄せ、層 C の分母もそこから読む。合成の notebook 6つ（材料が合う、比の平均、群が黙って落ちる、読み込みで絞る、`1:1` で右のキーが重なる、材料が無い）で `design_io run` を回し、記録に入る行を確かめた
- 2026-12-15 — Story 41.5: 見本を省いた（利用者に見せる画面を変えない。結果を点検に出すのは 41.6）
- 2026-12-15 — Story 41.6 completed: 計算の点検に不変条件の項目（数の確かめ）を足した。`design_io check` が実行の記録から作り、State Diagram の下の表の順に読む。合成の分析設計で `design_io run` を回し、実行の記録が無い・組を指さない・締めの呼び出しが無い・宣言があるのに層 C が無い・破れ・直しが無い・外の差分の7つの並びで、点検の1行と数の確かめの行が期待どおりに出ることを確かめた。直して通った並びは実行の記録を手で組み（差分の種類を分けるのは 41.7）、主指標が変わった並びは `_primary_moved` を差し替えた単体テストで確かめた。保存済みの9項目の記録はそのまま済んだと読む
- 2026-12-15 — Story 41.6: レビューの指摘で、点検が済んだかを実行の番号で決めるよう変え、Domain Model の図の `DesignCheck` に `run_number` を足した（人間の承認を待つ）。`_primary_moved` を差し替えた単体テストは、41.7 が規則を書いたら本物の実行の並びで書き直す
- 2026-12-15 — Story 41.6: 2026-12-15 Eiji が PM セッションで承認した（Domain Model の図の `DesignCheck.run_number`）
- 2026-12-15 — Story 41.7 completed: 実行の命令が差分の種類（F1〜F3・外）を `ast` で読んで決め（`diff_kinds.classify_diff`）、主指標を比べ（`primary_moved`）、journal の `reflect` の時刻から `after_answer` を決め、直しをやめる理由を JSON の `stop_fixing` に出す。`/analysis-notebook` の Step 4・5、`/data-lineage`、実行エージェントの brief は `design_io run` を呼ぶ（ADR-0102）。合成の notebook で実行の並び13通りを命令で実際に走らせた。F1（`session.merge` に替える）・F2（`random_state` を足す）・F3（区間の端を入れ替える）は `fixed`、絞り込みを足した直しと、右のキーが重複する結合の直しは `outside`、F1 を2通り試して破れが残ると `same_kind_twice`、p の欄に範囲外の量を入れると `newly_broken`、直す前に戻すと `broken`、`reflect` を書いた後の最初の実行は直す前の実行を持たなかった。初版の試作の27通りは残っていないので、並びは読みの順1〜6から作り直した。`unexplained` と、F1〜F3 だけの差分で `primary_moved` になる並びは、実物では作らず単体テストで確かめた
- 2026-12-15 — Story 41.7: 見本を省いた（分析者が読む画面を変えない。変わるのは実行エージェントの手順と、命令が出す JSON である）
- 2026-12-15 — Story 41.7: Eiji が PM セッションで承認した（PM セッションが伝えた）。承認済みの Domain Model に `RunRecord.created_at`（実行の時刻、任意の欄）を足す
- 2026-12-15 — Story 41.7: 計画外の判断はこの時点で7件（PM に3件目の前と5件目の前に知らせた）。命令の JSON に `stop_fixing` を足す。直す前の実行が verdict を書いていないときは `stop_fixing` を空にする。`stop_fixing` の理由を、直す前の notebook に戻した後の実行にも出し続ける。`broken` の各行に `fixable_by` を付ける。F3 は替えた欄の値をどこも読めない notebook に限る。`level` は百分率だけを割る。種の文は乱数を引く文より上だけ（ADR-0102 の 4・5・8）
- 2026-12-15 — Story 41.7: `pstack:thermos` の3巡目は、コード品質が「マージ可」、バグ・セキュリティが blocker なしで指摘2件。計画外の判断は9件になった（PM に知らせて了承を得た）。Step 5 は直せる破れを全部、1回の変更で直す（差分が直す前の実行からの累積なので、1つずつ直すと2つ目の notebook で `same_kind_twice` が立つため。ADR-0102 の 8）。Step 6 に進むのは、その実行が verdict を書いたときだけにした
- 2026-12-15 — Story 41.7: `pstack:thermos` の2巡目は、コード品質が「マージ可」、バグ・セキュリティが「マージ不可」（blocker なし）。計画外の判断は8件になった（PM に知らせて了承を得た）。F3 が欄として読むのを、名前そのものへの代入に書き下した辞書だけに狭めた（先に作った辞書に添字で入れた欄を、計算が別の名前から読めたため。5件目の中身の差し替え）。命令の JSON に `notebook_is_base` を足し、Step 5 が写しに戻すかどうかをこの値で読む（分析設計だけが変わると、写しに戻しても差分が空にならず、戻す手順から抜けられなかったため）。Step 5 は、verdict を書かなかった実行を例外で止まった実行と同じに直し、直す前の実行がある間は例外を直さない（ADR-0102 の 5・8）
- 2026-12-15 — Story 41.7: `pstack:thermos` の1巡目は2本とも「マージ不可」。直す前の notebook に戻した実行で `stop_fixing` が空に戻ること、区間の端を入れ替えた欄を後ろの行が読んで絞り込む差分が F3 と読まれること、ほか計11件を直した。採らなかった指摘は2件（`FixStop` を `models/run.py` に置く、`created_at` を必須にする。どちらも承認済みの Domain Model を変えるため）
- 2026-12-15 — Story 41.7: 実物で分かったこと。最初の実行が例外で止まり、かつ層 B の破れを持つ notebook は、その実行が直す前の実行になる。例外を直した実行は差分が外になり、必ず食い違いとして出る（読みの順3・5 のとおり。ADR-0102 の Negative）。verdict を書かなかった実行を直す前の実行にしない案は、承認済みの定義を変えるので、Decision Analysis の形で PM に渡した
- 2026-12-15 — Story 41.7: 2026-12-15 Eiji が PM セッションで承認（PM セッションが伝えた）。直す前の実行の定義を「破れが最初に出て、verdict を書いた実行」に変える（US-2 AC 2、Domain Model の表の `RunRecord`、ADR-0102 の 8）。verdict を書かずに止まった notebook は、分析者が読みうる数をまだ出していないので、例外と一緒に直した破れを食い違いにしない。これで、直す前の実行が verdict を書いていないときに `stop_fixing` を空にする特例（計画外の判断の2件目）は要らなくなり、消した。実物では、例外と `validate` の無い結合を持つ notebook を走らせ、両方を直して走らせ直すと、直す前の実行は無く、食い違いも出なかった
- 2026-12-15 — Story 41.11 completed: 不変条件の宣言を、分析ノートの手法の節と、任せる前の確認の行「数の確かめに使う値」に出した。直しの行も同じ言葉にした。宣言が無ければ「書かれていない。」、機械が読まないキーは「数の確かめに使わないキー」と出す。合成の分析設計4件（宣言あり、宣言なし、綴りを間違えたキー、`data_fit` で文だけを渡して宣言が消える直し）で `tree_io render` を回した。宣言が消えた分析設計は、分析ノートに「数の確かめに使う値: 書かれていない。」が出て、直しの表に「粒度のキー: hold_id → 書かれていない。」が出た。命令をキーごとの置き換えにするかはゲートで決める
- 2026-12-16 — Story 41.9: 任された結論を、点検の数の確かめが食い違う分析で拒むようにした（`design_io conclude-delegated`、ADR-0103）。判定は点検と同じ `invariants_item` の1か所で、拒む文の最後に「まだ使わない」の理由「数の確かめ: {note}」を付ける。`delegation.md` と `handover.md` に、数の確かめの食い違いは任されて「まだ使わない」にすることと、「計算し直させる」の答えを渡し直す前に `reflect` として書くことを足した。合成の主題で、拒む、理由を写して「まだ使わない」にする、破れの無い分析に結論を書く、`reflect` の後の実行で `after_answer` が立つ、を命令で実際に通した
- 2026-12-16 — Story 41.9: 計画外の判断は1件（数の確かめの食い違いは、任された判断で計算し直さず、必ず「まだ使わない」にする。ADR-0103 の決め D）
- 2026-12-16 — Story 41.9: 見本で分かったこと。戻ったときの画面の節「任されて決めたこと」は「確かめが通った判断」と言い、同じページの分析の欄は「数の確かめ: 合わなかった所がある」と言う。「確かめ」が2つの意味で出る。数の確かめで「まだ使わない」にした判断は、結果のレビューが通っているので節の中でたたまれる。言葉と並べ方は PM に渡した
- 2026-12-16 — Story 41.9: 計画外の判断2件目（PM が DA で決めた）。節「任されて決めたこと」の言葉を「確かめ」から「レビュー」に揃えた。任されて「まだ使わない」にした判断を、`delegated` の `not_used_yet` の出来事が名指す判断で決めて節の先頭に並べ、後の分析の終え方の判断が同じ分析を名指したらたたむ（ADR-0103 の 5）
- 2026-12-16 — Story 41.9: 計画外の判断3件目（PM が DA で決めた。案Q）。`reflect` を書くのは分析者が「計算し直させる」と答えた分析だけにし、任された計算し直しは journal に何も書かない（印の無い記録を残さない。ADR-0086 の 7、ADR-0103 の 4）。直す前の実行を引き継いだ並びを合成の記録で確かめ、主指標が動けば「まだ使わない」になることを ADR-0103 の Negative に書いた
- 2026-12-16 — Story 41.9: 計画外の判断4件目（PM が DA で決めた。案a）。最新の実行が直す前の実行を引き継いでいる分析は、任された判断で計算し直さず「まだ使わない」にする。`design_io check` の出力に `has_base_run` を足し、手順の文はこの欄で分ける（ADR-0103 の 6）。破れ → F1 で直して通る → 「まだ使わない」の並びを、実際の notebook を走らせるテストで固定した
- 2026-12-16 — Story 41.9: 見本は Epic のゲートでまとめて人間に見せる。直す前と後の言葉を共有ノートの `472-41.9-screen-words.md` に並べた
- 2026-12-16 — Story 41.10 completed: `design_io run-again` を足し、計算の点検の最初の段で、手元のデータソース（CSV、DuckDB）だけを読む分析を同じ入力でもう1回走らせ、verdict が同じかを層 D として記録した。記録の型は変えず、走らせ直しは新しい実行として `RunLog.appended` を通る。`design_io run` は実行ごとに層 D を、手元の分析なら「まだ走らせ直していない」、ほかは「走らせ直さない」と種類を分けて記録する（ADR-0104）
- 2026-12-16 — Story 41.10: 見本を省いた（画面に出る言葉は、点検の数の確かめの破れの文1つと、確かめるものが無かった種類の名前1つで、共有ノートの `473-41.10-screen-words.md` に並べた。人間が画面を読む段はゲートでまとめて行う）
- 2026-12-18 — Epic のゲート: Story をまたぐ流れの通しテスト（`tests/tree_io/test_invariants_flow.py`、ADR-0090）を足した。任された合成の主題で、手元の CSV を読む notebook を `design_io run`・`check`・`run-again`・`conclude-delegated`、`tree_io render`（`--upload` と分析ノート）でつないで通す。届かなかった道は F1・F3 の直し、F の種類の直しだけで主指標が変わる道、`after_answer`、層 D の破れ（41.10 の結合テストにある）
- 2026-12-18 — Epic のゲート: Eiji が PM セッションで承認した言い回しの直し3件（Q6 層 D の破れの原因の例に日付と時刻、Q7 表のセルの「書かれていない」から句点を外す、Q8 結論が書かれた分析設計の点検の表に「このまま読む」と答えてよいの文を出さない。分けるのは分析設計の status）
- 2026-12-18 — Epic のゲートの直し A: `data_scope` の更新は、渡さなかった宣言のキーを今の値のまま残し、`null` で消す（ADR-0101 の 7）
- 2026-12-18 — Epic のゲートの直し B: `/analysis-notebook` の Step 5 の場合5から、直しを足せない破れを残す文を消した（ADR-0102 の 8）
- 2026-12-18 — Epic のゲートの直し C: 深く入れ子にした verdict で `parse_verdict` が `RecursionError` を出さず、読めない verdict として扱う
- 2026-12-18 — Epic のゲートの直し D: `delegation.md` の任せた終え方の文4か所を、`design_io conclude-delegated` が断る範囲と出力の欄に合わせた
- 2026-12-18 — Epic のゲートの直し（2束目）: 1200 段の入れ子の verdict でも実行を記録する（`scan._texts` を再帰からスタックにした）。リンクの輪を指す元データを手元のものと読まない（Python 3.11–3.12 の `RuntimeError`）。`delegation.md` に、走らせ直していない回でも任せた結論は断られると書いた（ADR-0104 の 8）。ADR-0100・0102 の Negative と CHANGELOG に1行ずつ足した
- 2026-12-18 — Epic のゲート: `tests/test_metric_material.py` の Red を、写しの実装を壊して失敗することで確かめた
- 2026-12-18 — Epic のゲート: dc607df の契約の表の構造テストの Red を、写しの文を壊して失敗することで確かめた
- 2026-12-18 — Epic のゲート: ブランチ全体への `pstack:thermos`（レビュー2本）が「マージ可」を返した。yomiyasu の推敲も済んだ（b344c15）
- 2026-12-18 — 実データで使ってみた（civic-insight の議会の採決、テーマ VOTE、分析設計3つ）: findings 17 件。Epic で直したのは1件で、`design_run.with_packages` が allowlist の標準ライブラリ（`os`）を `uv run --with` に渡し、notebook が走らなかった（6bb292f、直した版で VOTE-H01 が閉じることを写しで確かめた）。issue にしたのは #487〜#494。2件（`dropped_share` の破れの扱い、書き戻した後の `stop_fixing`）は決めたとおりの動きだった。通らなかった道: 層 C の `denominator_count` と `value_range` の破れ、層 D の破れと `source_not_local`、F1〜F3 に分類される直しと `same_kind_twice`、ADR-0089 と ADR-0103 による任された結論の拒否、送る前の調べが何かを拾う道、論点を複数まとめて任せる道。層 E は `material_value` だけが通り、`groups_add_up` と `denominator_rows` は確かめられなかった（#490）
- 2026-12-19 — Epic PR #495 のゲートのレビューを2巡回した: 1巡目で直したのは、群で測った指標の全体の `material` を層 E が読まなくなっていた回帰（07bfff6）、リンクの輪を `unreadable` にする場所（53a37f3）、ARCHITECTURE の実行の経路と送る前の走査（be4a19c）。issue にしたのは #496〜#499。2巡目の指摘は 5d0134b で直し、2観点とも「マージ可」の条件を満たした
