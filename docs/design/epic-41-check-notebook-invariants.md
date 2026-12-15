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

起票前に設計案（[Artifact](https://claude.ai/artifact/QHVwXCLXkKWBB3rPw9M7e5)）を書き、書いていない目による敵対的なレビューを2本通した。
人間は 2026-12-15 に、設計案の判断1〜8を推奨どおりに決めた。決めた中身は次のとおりで、本書の AC と Architecture はこれに従う。

| 判断 | 決めたこと |
|---|---|
| 1 | 不変条件が破れても、実行を例外で止めない。結合も例外ではなく件数を記録する |
| 2 | 不変条件の宣言は、分析設計の `data_scope` に機械で読めるキーとして足す。notebook の中では宣言しない |
| 3 | 同じ入力で走らせ直して確かめる（層 D）のは、手元のデータソースだけにする。結論の前に1回だけ回す |
| 4 | 実行時の結果は、`design_io run` だけが書く実行の記録に置く。verdict には置かない |
| 5 | 任せた実行で不変条件が破れた結果は、任されて「まだ使わない」にする。命令がコードで拒む |
| 6 | 走査の候補は並べるだけで、送ることを止めない。走査は毎回の実行でも回す |
| 7 | 実行エージェントは、直してよい種類（F1〜F4）の破れだけを直して走らせ直す。直す前と後を実行の記録に残す |
| 8 | 検算は、値の材料から計算し直す層 E を既定にする。データソースから数え直すことはこの Epic でしない |

データソースから数え直す独立な検算は ADR-0094 の 7 を改めるので、[#463](https://github.com/etoyama/insight-blueprint-skills/issues/463) に出した。
範囲の印のバグ（#443〜#446）は、この Epic と同じ `COUNTING_KEYS` を触るので、この Epic の後に回す。

## User Stories

AC の正本はここ。AC は守りたい規則で書く（FLOW-0013）。

### US-1: 毎回の実行で、数の不変条件が機械で確かめられる

分析者として、notebook を走らせるたびに、行数・一意性・分母などの不変条件を機械で確かめてほしい。
分析設計どおりでも数が間違っている結果を、読む前に見つけるためである。

- [ ] AC 1: notebook の実行は実行の命令を通る。命令は実行ごとに、notebook の digest、verdict の digest、不変条件と検算の結果を、実行の記録に1件ずつ足す。
  前の実行の記録は消さない。
- [ ] AC 2: 実行の記録を書くのは実行の命令だけである。Write と Edit での手書きは、検証 hook が中身を読まずに止める。
  記録の最新の実行が今の notebook と verdict の組を指さなければ、計算の点検は不変条件の項目を食い違いにする。
- [ ] AC 3: 不変条件と検算の評価に LLM を使わない。同じ notebook と同じデータでは、結果は何度評価しても同じである。
- [ ] AC 4: 不変条件と検算の評価はデータソースを読み直さない。notebook がすでにメモリに持つ表、verdict、lineage の段の記録、notebook のコードだけを読む。
- [ ] AC 5: 実行の記録が持つのは、不変条件の種類、ラベル、結果、観測した数（行数、重複の数、欠損の数、範囲外の数）だけである。
  行の値（重複したキーの値、範囲外の値、最大値や最小値）は持たない。ラベルと lineage の段の理由は決めた文字の型に合うものだけを記録する。
- [ ] AC 6: 手元のデータソース（DuckDB、CSV）だけを読む分析は、結論を聞く前に1回、同じ入力で走らせ直し、verdict が同じことを確かめる（層 D）。
  費用のかかるデータソースを読む分析は走らせ直さず、確かめられないと記録する。

### US-2: 破れた不変条件は、決めた種類のコードのバグならその場で直り、残りは分析者が読む前に食い違いとして出る

分析者として、数のズレはできるだけ早く、自分が読む前に直っていてほしい。直せないものは計算の点検の食い違いと同じ場所で、読む前に知りたい。
新しい確認の段を増やさないためである。

- [ ] AC 1: 破れが1つでも残る結果は、計算の点検が「済んだ・食い違いなし」と読まない。点検の節は破れた不変条件の名前と観測した数を出す。
- [ ] AC 2: 実行エージェントが自分で直してよいのは、notebook の差分が直してよい種類（F1〜F4）だけに当たるときである。
  差分の種類は実行の命令が前の実行の notebook と比べて決め、エージェントは申告しない。直す前と後の実行は両方とも実行の記録に残り、点検の節に「直して通った」と出る。
- [ ] AC 3: 直してよい種類に当たらない差分（抽出、絞り込み、欠損の扱い、重複の除去、結合のキー、判定の線、宣言、行が増える段の宣言）で破れが消えても、
  直したことにしない。食い違いとして出し、ADR-0071 の「計算し直させる」の道に乗せる。
- [ ] AC 4: 直すと主指標の `judgment` か `sample_size` が変わるとき、同じ種類の直しを2回試したとき、直した実行でほかの不変条件が新しく破れたときは、
  実行エージェントは直しをやめ、notebook を直す前に戻す。破れは食い違いとして出る。
- [ ] AC 5: 不変条件の評価と直しは、実行の途中で分析者を待たない。分析者が決めることは、実行の前（宣言）と最後（直さなかった食い違い）に集まる。
- [ ] AC 6: 任せた実行では、破れが残る分析に任された結論を書けない。対話エージェントは任されて「まだ使わない」にし、理由に破れた不変条件を書く。
  結論を書く命令は、破れが残る分析を拒む。

### US-3: 宣言しなくても効く不変条件があり、宣言は分析設計に書く

分析者として、何も書き足さなくても効く不変条件がほしい。宣言が要るものは、分析設計と一緒に読める所に書きたい。
保存済みの分析設計と、単独の流れの手間を増やさないためである。

- [ ] AC 1: verdict、lineage の段の記録、notebook のコードだけから導ける不変条件（層 A・B）は、宣言なしで効く。
- [ ] AC 2: 宣言が要る不変条件（層 C）は、宣言が無ければ確かめられないと記録し、破れにはしない。
  分析設計に宣言があるのに評価の記録が無ければ、食い違いにする。
- [ ] AC 3: 不変条件の宣言は分析設計の `data_scope` に機械で読めるキーで書く。評価する表とキーは宣言から決まり、notebook の引数では選べない。
  宣言を変えると、計算の点検は済んでいないと読む。
- [ ] AC 4: 実行の記録の無い保存済みの分析設計と、不変条件の項目を持たない保存済みの点検の記録は、そのまま読める。
  不変条件の項目が要るのは、実行の記録がある分析設計だけである。
- [ ] AC 5: 自己点検が粒度のキーと分母の期待件数を直しても、範囲を変えた印は付かない
  （[ADR-0095](../adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md) の 3 の数え方と同じ扱い）。

### US-4: 外へ送る前に、出力に認証情報と個人情報が無いかを機械で見る

分析者として、`.insight/` の中身を外へ送る前に、出力の中の認証情報と個人情報の候補を機械で挙げてほしい。
送る前の承認で、何を見ればよいかを知るためである。

- [ ] AC 1: 外へ送る命令（`/tree-upload`、`/report-export`）は、送るファイルの承認を聞く前に走査し、候補を承認と同じ画面に並べる。
- [ ] AC 2: 走査は送るものを書き換えない。自動で伏せ字にしない。
- [ ] AC 3: 走査の候補は場所、種類、件数、伏せた先頭の数文字だけで出す。候補の値そのものはチャットにも記録にも出さない。
- [ ] AC 4: 候補があっても、送ることを止めない。送るかは分析者が承認で決める（ADR-0016）。
- [ ] AC 5: 走査は notebook を実行するたびにも回り、候補の種類と件数が実行の記録に残る。

### US-5: 主指標の値が、材料から計算し直して合う

分析者として、主指標の値が記録された分子と分母から計算し直して合うことを機械で確かめてほしい。
集約の取り違えや群の脱落を、読む前に見つけるためである。

- [ ] AC 1: 主指標と各群の行は、値の材料（分子、分母または合計、件数、集約の種類）を verdict に持てる。材料の無い指標は確かめられないと記録する。
- [ ] AC 2: 実行の後に、値と材料の等式と、群の材料の合計と全体の材料の等式を、LLM もデータソースも使わずに確かめる（層 E）。
- [ ] AC 3: 全体の分母は名前を付けた lineage の段の行数と等しい。

## Stories

Story issue と、ユーザーストーリーの対応。Story issue は、人間が初版を承認した後に PM セッションが起票する。
同じファイルを触る Story は同じ波に置かない。

| Story issue | 波 | User Story | 扱う AC | 前提 |
|---|---|---|---|---|
| 起票前 41.1 実行の命令と実行の記録 | 1 | US-1、US-2 | US-1 AC 1・2・5、US-2 AC 2 のうち直す前と後の実行と差分の種類を記録に持つ所 | — |
| 起票前 41.2 宣言と値の材料の形 | 1 | US-3、US-5 | US-3 AC 3・5、US-5 AC 1 のうち verdict の材料の欄 | — |
| 起票前 41.3 結合の件数と段の名前を記録し、層 C を評価する | 2 | US-1、US-3 | US-1 AC 4、US-1 AC 3 のうち層 C、US-3 AC 2 のうち宣言が無ければ確かめられないと記録する所 | 41.1、41.2 |
| 起票前 41.4 層 A と、層 B のコードを読む部分 | 2 | US-1、US-3 | US-3 AC 1、US-1 AC 3 のうち層 A・B | 41.1 |
| 起票前 41.8 外へ送る前と実行の後の走査 | 2 | US-4 | US-4 AC 1〜5 | 41.1 |
| 起票前 41.5 層 E と、層 B の段の記録を読む部分 | 3 | US-5、US-3 | US-5 AC 1 の残り、US-5 AC 2・3、US-3 AC 1 のうち段の記録から導く不変条件 | 41.2、41.3、41.4 |
| 起票前 41.6 点検の項目に不変条件を足す | 3 | US-2、US-3 | US-2 AC 1、US-3 AC 2 の残り、US-3 AC 4 | 41.3、41.4 |
| 起票前 41.7 直してよい種類だけを直して走らせ直す | 3 | US-2 | US-2 AC 2 の残り、US-2 AC 3・4・5 | 41.3、41.4 |
| 起票前 41.9 任せた実行で破れた結果を「まだ使わない」にする | 4 | US-2 | US-2 AC 6 | 41.6、41.7 |
| 起票前 41.10 手元のデータソースで走らせ直して確かめる（層 D） | 4 | US-1 | US-1 AC 6 | 41.6 |

- 41.8 は画面を初めて変える Story なので、その後に人間が実物の画面と言い回しの一覧を読む（FLOW-0019）。
  画面に言葉を出す 41.6・41.7・41.9 は、その段の後に始める。41.5 は画面に言葉を出さないので待たない。
- 41.3 は千万行の表で層 C の評価にかかる時間とメモリを計測し、結果を本書に書く（複数キーの一意性はメモリが倍になりうる）。
- 最後の波の後、ゲートの前に、合成のテーマで流れ（宣言、実行、直し、点検、任された「まだ使わない」）を端から端まで通すテストを置く
  （[ADR-0090](../adr/0090-run-a-flow-across-stories-end-to-end-before-the-gate.md)）。
- ADR は 0100〜0104 をこの Epic に振った。次の3本は、該当する Story が書く。初版では書かない。
  - 41.1: 実行の命令と実行の記録（ADR-0070 の 6・7 を改める）。
  - 41.2: `data_scope` の機械で読めるキー（ADR-0066 と ADR-0095 に関わる）。
  - 41.7: 実行エージェントが直してよい種類（ADR-0071 の 5 を改める）。

Story ごとに触る所:

| Story | 触る所 |
|---|---|
| 41.1 | `src/insight_blueprint/models/`（実行の記録の型。直す前と後、差分の種類、検算の材料、走査の候補の欄まで、形の全部を決める）、`skills/_shared/` に新しいモジュール（実行の命令の本体、評価を呼ぶ関数と走査を呼ぶ関数。この2つは中身を空で置く）、`skills/_shared/design_io.py`（命令の表に1行足すだけ）、`hooks/validate-design.py` と `hooks/hooks.json` |
| 41.2 | `src/insight_blueprint/models/design.py`（`DataScope` のキー）、`src/insight_blueprint/models/precheck.py`（`COUNTING_KEYS`）、`skills/analysis-notebook/references/notebook-contract.md`（指標の任意の項目に材料を足す）、`skills/analysis-design/`（宣言の書き方） |
| 41.3 | `src/insight_blueprint/lineage/tracker.py`（`LineageSession` に、件数を記録する結合、段に名前を付ける呼び出し、締めの呼び出しを足す。`StepRecord` を広げる）、`skills/analysis-notebook/references/notebook-contract.md`（Lineage calls と cell の規則） |
| 41.4 | 評価のモジュール（層 A と、層 B のうち notebook のコードを読む部分） |
| 41.8 | 走査のモジュール、`skills/tree-upload/SKILL.md` と `skills/report-export/SKILL.md`（Step 3 の KEEP ゲート）、`docs/UBIQUITOUS_LANGUAGE.md`（分析者に見せる言葉） |
| 41.5 | 評価のモジュール（層 E と、層 B のうち段の記録を読む部分） |
| 41.6 | `src/insight_blueprint/models/check.py`（`CheckSubject`、`CODE_SUBJECTS`、`COMPARED_FIELDS`）、`skills/_shared/design_check.py::code_items`、`skills/_shared/design_note.py` と `skills/_shared/design_note_check.py`（点検の節と点検の1行）、`skills/analysis-reflection/references/computation-check.md`。点検の状態は、この4か所が同じ値を出している |
| 41.7 | `skills/analysis-notebook/SKILL.md`（Step 4 と Step 5）、`skills/analysis-notebook/references/notebook-contract.md`（直してよい種類）、`skills/analysis-auto/references/execution-brief.md`、実行の命令（差分の種類を決める所） |
| 41.9 | `skills/_shared/design_journal.py`（任された結論を拒む所）、`skills/analysis-auto/references/delegation.md`、戻ったときの画面の節を作るモジュール（`skills/_shared/delegated_words.py`） |
| 41.10 | 実行の命令（走らせ直す道）、`skills/analysis-reflection/SKILL.md`（結論を聞く前に回す所） |

### Story への申し送り

設計案に無く、初版を書く間に分かった論点。該当する Story が決め、ADR か本書の Decisions に書く。

- 41.1: `hooks/hooks.json` は今 `Write|Edit|MultiEdit` だけを見ている。Bash の書き込みを文字の照合で拒んでも、`python -c` などを取りこぼす
  （[#317](https://github.com/etoyama/insight-blueprint-skills/issues/317) と同じ種類の穴）。
  守りの主は実行の記録が持つ digest の組にする。今の notebook と verdict を指さない記録は、計算の点検が食い違いにする（US-1 AC 2）。
  digest を計算して記録を作り直す書き込みは、この守りでも見つけられない。塞ぐ範囲と残る穴は、41.1 の ADR に書く。
- 41.1: `skills/_shared/design_io.py` は762行で、上限の1000行（[ADR-0099](../adr/0099-each-module-of-the-plugin-stays-at-or-under-1000-lines.md)）に近い。
  実行の命令の本体は別のモジュールに置き、`design_io.py` には命令の表の1行だけを足す。
- 41.1: 実行の命令は差分の種類を決めるためと、直しをやめたときに戻すために、前の実行の notebook の本文が要る。
  digest だけでは比べられないので、本文をどこに持つかを決める。
- 41.1: notebook はサブプロセスで走る。層 C の結果と段の記録を notebook から実行の命令へ渡す道（Domain Model の `RunCapture`）を決める。
  notebook はエージェントが書くので、渡す道に notebook のコードが直接書けることは残る穴になる。41.1 の ADR に書く。
- 41.1: 波2の 41.3・41.4・41.8 が同じファイルを触らないように、評価を呼ぶ関数と走査を呼ぶ関数を、中身が空のまま 41.1 で置く。
- 41.8: 小さい群と読む件数の線（k）に根拠が無い（判断6）。既定値と、`.insight/config.yaml` で変えられるかを 41.8 が決める。
- 41.9: 機械で確かめた破れで任された結論を拒むことは、ADR-0089 の 2（分母・粒度・主指標に触れる指摘が出た分析を「まだ使わない」にする）を広げる。
  ADR にするか本書の Decisions に書くかを 41.9 が決める（ADR-0103・0104 が空いている）。
- 41.10: 走らせ直した実行を実行の記録にどう持つか（2回目の実行が図と verdict を書き直すことの扱いを含む）と、任せた実行で誰がいつ回すかを決める。
- 41.6: 見本を作って分かったこと。点検の結果の今の言葉（分析設計どおり、分析設計と違う、見比べるものが無かった）は、不変条件の行に合わない。
  見本では、この行だけ別の言葉（合っている、合わなかった所がある、エージェントが直して通った、確かめるものが無かった）を出した。
  点検の1行と、節の「この点検は、数が正しいか（計算し直していない）…は確かめていない」の文も書き換えが要る。
  見本は今の部品（表と文）で組んだが、`CheckSubject` に値が無いので、`check_section` そのものは通していない。
- 41.6: 計算の点検の定義は「数が正しいかは確かめない」と言っている。不変条件の項目を足すと、この文は点検エージェントが読む項目だけの話になる。
  用語集の「計算の点検」「点検の項目」「食い違い」の定義は、41.1 の ADR と一緒に 41.6 が書き直す。

## Ubiquitous Language

- 追加: 不変条件、不変条件の層、検算、値の材料、不変条件の宣言、破れ、実行の命令、実行の記録、直してよい種類、走査、走査の候補、小さい群
- 変更（Story が ADR と一緒に書き直す）: 計算の点検、点検の項目、食い違い（41.6）、データの範囲（41.2）、lineage（41.3）、まだ使わない理由と判断の確かめ（41.9）
- コード上の名前は Story で入れる。初版の案は Domain Model の図のとおり。用語集の行は、名前がコードに入るまで「—」にしておく
  （`tests/docs/test_canonical_docs.py` が、用語集の名前がコードにあることを確かめるため）。
- 分析者に見せる言葉は、見本に出した案を用語集の列に書いた。人間が実物の画面を読む段（FLOW-0019）で変わったら、その Story が用語集を直す。画面の言い回し（見出し、行、案内の文）は、画面を作る Story が「Words shown to the analyst」の表に足す。

## Scope

- Epic 範囲内: [docs/PRD.md](../PRD.md) のコアバリュー「notebook 契約 & lineage」を前進させる。
  [docs/ARCHITECTURE.md](../ARCHITECTURE.md) のコンポーネントでは、`design_io`（実行の命令を足す）、`insight_blueprint.lineage`、計算の点検、検証 hook、
  `/analysis-notebook`、`/analysis-auto` の実行エージェント、`/tree-upload` と `/report-export` の KEEP ゲートを前進させる。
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
  - `/analysis-reflection` の終え方の問いと、食い違いへの問い（理由: 不変条件の食い違いは ADR-0071 の 2〜4 の道にそのまま乗る。新しい確認の段を足さない）。
  - 結果のレビューが見るものと、勧める目安（理由: ADR-0071 の 6・7 を変えない）。
  - データの確かめ（`design_io probe`、`skills/_shared/source_probe.py`）（理由: 実行の命令はデータソースに問い合わせない。ADR-0094 の 7 を変えない）。
  - `src/insight_blueprint/models/precheck.py` のうち、`COUNTING_KEYS` に足す2行のほか（理由: #443〜#446 が範囲の印の規則を直す。重なる変更を避ける）。
  - 分析者への確認（ADR-0064）の条件（理由: 宣言が実データと合わないときも、実行エージェントは宣言を直さず、破れとして記録して最後に出す。途中で聞く点を増やさない）。
  - `tests/skills/test_connection_guard_structure.py` と `test_connection_boundary_structure.py` が守る規則
    （理由: 実行の命令は `connection` を読まない。接続の値を書くのは今までどおり notebook の `data_load` の cell だけである）。

## Architecture

notebook の実行を実行の命令（`design_io run`）に移す。この命令だけが書く実行の記録（`.insight/designs/{id}_runs.yaml`）に、
実行ごとの notebook の digest、verdict の digest、不変条件と検算の結果を足す。
`design_io check` は記録の最新の実行を読み、計算の点検の新しい項目（不変条件）1つにまとめる。点検の記録、食い違いの出し方、終え方の問いは今のまま使う。

```mermaid
flowchart TD
    AG["実行エージェント / 同じセッション<br/>skills/analysis-notebook/SKILL.md Step 4・5"] -->|"1 notebook を書く"| NB[("notebooks/&#123;id&#125;.py")]
    AG -->|"2 実行する（分析設計の id だけを渡す）"| RUN["design_io run<br/>実行の命令"]
    RUN -->|"サブプロセスで走らせる"| NBRUN["notebook の実行<br/>insight_blueprint.lineage"]
    D[("designs/&#123;id&#125;_hypothesis.yaml<br/>data_scope の宣言")] -->|"締めの呼び出しが宣言を読む"| NBRUN
    NBRUN -->|"verdict を書く"| V[("notebooks/&#123;id&#125;_verdict.json")]
    NBRUN -->|"段の記録、結合の件数、層 C の結果"| RUN
    RUN -->|"層 A・B・E を評価する<br/>verdict、段の記録、notebook のコードを読む"| EV["評価<br/>LLM もデータソースも使わない"]
    RUN -->|"走査する"| SC["走査<br/>verdict の文、図の題、コードの定数"]
    RUN -->|"実行を1件足す"| R[("designs/&#123;id&#125;_runs.yaml<br/>実行の記録")]
    RUN -.->|"破れと差分の種類を返す"| AG
    AG -->|"3 直してよい種類だけ直して、もう一度 2"| NB
    AG -->|"4 点検"| CK["design_io check"]
    CK -->|"最新の実行を読み、不変条件の項目を作る"| R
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
どの層も、評価するのは実行の命令と、命令が走らせた notebook の中の締めの呼び出しである。エージェントは評価するかどうかを選べない。

| 層 | 不変条件 | 捕まえる誤り | 読むもの | 評価する所 |
|---|---|---|---|---|
| A | 指標の値・判定の線・区間の端が有限である。`sample_size` が 0 の群の欠損だけは許す | 空の群の平均や0除算が NaN で書かれる | verdict | 実行の後 |
| A | `interval` で lower ≤ upper、0 < level < 1。値が区間の外にあれば破れ。点推定を含まないことがある種類の区間は除く | 別の量の区間を写した、端の取り違え | verdict | 実行の後 |
| A | `p_value` が 0 以上 1 以下 | 検定統計量を p の欄に書いた | verdict | 実行の後 |
| A | 値が2本の線の間なら `judgment` は `inconclusive`。`hypothesis_direction` は主指標の `judgment` と同じ | 判定の書き間違い | verdict | 実行の後 |
| A | 主指標の `sample_size` が整数で書かれている | 件数の欄の書き忘れ、文字の混入 | verdict | 実行の後 |
| B | 段の連続: 段 n の `rows_before` は段 n−1 の `rows_after` と同じ。最初の段は `raw_df` の行数、data_prep の終わりの段は `df_clean` の行数と同じ | `tracked_pipe` を通さずに行を変えた | 段の記録 | 実行の後 |
| B | 行数が増える段は、増えることを宣言していて、その段の関数に結合・展開・連結がある | 1対多の結合による重複、理由の無い宣言 | 段の記録と notebook のコード | 実行の後 |
| B | 結合は、件数を記録する結合の呼び出しを通るか、`validate="1:1"` か `"m:1"` を渡す。`m:m` は行が増える段の宣言と組でだけ認める | カーディナリティを決めない結合 | notebook のコード | 実行の後 |
| B | `data_prep` から `verdict` の cell に try が無い。行を減らす呼び出し（`drop_duplicates`、`head` など）が `tracked_pipe` の外に無い | 失敗を握りつぶす、重複を黙って消す | notebook のコード | 実行の後 |
| B | 乱数を使う呼び出しは種を渡す | 走らせ直すと値が変わる | notebook のコード | 実行の後 |
| C | 粒度のキーで一意で、キーに欠損が無い | 重複による二重計上、群から黙って漏れる行 | 宣言と `df_clean` | 実行の中（締め） |
| C | 期間と値域（日付の列が期間に収まる、率が 0 以上 1 以下） | 期間のずれ、% と率の取り違え | 宣言と `df_clean` | 実行の中（締め） |
| C | 落とした行の割合が上限以下 | 欠損の除外で対象が偏った | 宣言と段の記録 | 実行の中（締め） |
| C | 分母の件数が、宣言した期待件数と許容幅に収まる。期待件数の無い分析は、データの確かめの行数と照らす | 分母に別の集合を置いた | 宣言、設計の事前確認の記録 | 実行の後 |
| E | 主指標と各群で、値が材料から計算し直した値と合う（宣言した集約の種類に合わせる） | 比の平均と平均の比の取り違え、別の列で割った | verdict | 実行の後 |
| E | 群が分母を分けるとき、群の分子の合計・分母の合計・`sample_size` の合計が、全体と合う | 欠損の群が黙って落ちた、群の重なり、全体の行の混入 | verdict | 実行の後 |
| E | 全体の分母が、名前を付けた段の行数と合う | 分析の cell の絞り込みや結合で分母が変わった | verdict と段の記録 | 実行の後 |
| D | 同じ入力で走らせ直した verdict が同じ | 種の無い乱数、並び順に頼った処理 | 2回目の実行 | 結論を聞く前に1回 |

- 同じ表から両辺を数える照合は分母の集合そのものの誤りを捕まえない（両辺が一緒にずれる）。そのため分母は、宣言した期待件数かデータの確かめの行数という、
  notebook の外の数と照らす。
- 層 E は記録された数を使うだけなので、点検エージェントは計算し直さない（ADR-0070）ことにも、
  対話エージェントが任せる前に答えを計算しない（[ADR-0093](../adr/0093-the-dialogue-agent-may-see-the-data-before-the-check-but-not-the-answer.md)）ことにも触れない。
  回帰の係数のように材料で書けない指標は、層 E の外に置く。
- 同じエージェントにもう1本の式を書かせても、検算にならない。仕様の読み違えは両方の式に同じく入る。

### 失敗の扱い

どの不変条件も実行を例外で止めない（判断1）。止めると、今の `/analysis-notebook` の Step 5（失敗したら直して走らせ直す）に流れ、
`drop_duplicates` や try で記録を残さずに通す直しになる。結合の `MergeError` も件数を記録する結合の呼び出しに置き換える。

### 直してよい種類

実行エージェントが自分で直してよいのは、notebook の差分が次の4つだけに当たるときである。
差分の種類は、実行の命令が前の実行の notebook と比べて決め、実行の記録に残す。

| 種類 | 直す内容 | 条件 |
|---|---|---|
| F1 | 結合に `validate="1:1"` か `"m:1"` を足す。件数を記録する結合の呼び出しに置き換える | キーと `how` は変えない。直した実行で、右の表のキーの重複が0件で、結合の前後で行数が同じ。重複があれば、どの行を残すかの判断が要るので F1 にしない |
| F2 | 乱数を使う呼び出しに定数の種を足す | 値の流れを変えない |
| F3 | `results` や verdict の欄を正す（区間の端の入れ替え、p の欄の取り違え） | 計算の式を変えない |
| F4 | `judgment` を、値と判定の線から導き直す | 判定の線を変えない |

- 直しをやめる条件（US-2 AC 4）に当たったら、試した差分と両方の実行を記録に残し、notebook を直す前に戻す。
  任せた実行なら、その分析を「まだ使わない」にして巡回を続ける（[ADR-0080](../adr/0080-an-analysis-not-used-yet-keeps-its-reason-and-does-not-hold-the-walk.md)、
  [ADR-0089](../adr/0089-a-delegated-analysis-with-a-flagged-result-is-not-used-yet.md)）。
- 宣言が実データと合わないときも、実行エージェントは宣言を直さない。宣言を直すことは分析設計の変更で、任せた実行では分析者への確認に当たる（ADR-0064）。
  破れとして記録し、最後に出す。

### 分析者が決める所

| いつ | 分析者が決めること | どこで |
|---|---|---|
| 実行の前 | 不変条件の宣言（粒度のキー、分母の期待件数など） | 宣言は `data_scope` にあるので、分析設計と一緒に読む。任せるときは任せる前の確認で読む |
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
        +is_current(verdict, notebook) 最新の実行が今の組を指すか。書かない
        +broken() 最新の実行に残る破れ
    }
    class RunRecord {
        <<Entity>>
        +number 実行の通し番号
        +notebook_digest
        +verdict_digest 実行が verdict を書かなかったら無い
        +results: list~InvariantResult~
        +fix: FixAttempt 無いことがある
        +scan: list~ScanCandidate~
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
    class FixAttempt {
        <<Value Object>>
        +kind: FixKind
        +from_run 直す前の実行の番号
        +primary_before 主指標の値・judgment・sample_size
        +primary_after
        +kept 直しを残したか、戻したか
    }
    class FixKind {
        <<enumeration>>
        F1 結合のカーディナリティ
        F2 乱数の種
        F3 欄の取り違え
        F4 judgment の導き直し
        outside 直してよい種類の外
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
        +steps: list~StepRecord~
        +joins: list~JoinRecord~
        +declared: list~InvariantResult~ 層 C の結果
    }
    class StepRecord {
        <<Value Object>>
        +rows_before
        +rows_after
        +cell どの cell の段か（足す）
        +expands 行が増えると宣言したか（足す）
        +mark 段の名前（足す。無いことがある）
    }
    class JoinRecord {
        <<Value Object>>
        +expect 1:1 / m:1 / m:m
        +rows_left
        +rows_after
        +duplicated_right_keys 右の表で重複したキーの数
    }
    class LineageSession {
        +merge(left, right, on, expect) 件数を記録し、例外を出さない（足す）
        +mark(name) 段に名前を付ける（足す）
        +close(df_clean, results) 宣言を読み、層 C を評価する（足す）
    }
    class DataScope {
        <<Value Object>>
        +population
        +grain
        +denominator
        +grain_keys 粒度のキーの列（足す）
        +denominator_count 分母の期待件数と許容幅（足す）
        +period 日付の列と期間（足す）
        +ranges 列ごとの値域（足す）
        +max_dropped_share 落としてよい行の割合の上限（足す）
    }
    class MetricMaterial {
        <<Value Object>>
        +aggregation 集約の種類
        +numerator
        +denominator
        +count
    }
    class DesignCheck {
        <<Aggregate Root>>
        +items: list~CheckItem~
    }
    class CheckSubject {
        <<enumeration>>
        ...今の9つ
        invariants 不変条件（足す）
    }
    RunLog "1" *-- "0..*" RunRecord
    RunRecord "1" *-- "0..*" InvariantResult
    RunRecord "1" *-- "0..1" FixAttempt
    RunRecord "1" *-- "0..*" ScanCandidate
    InvariantResult --> InvariantLayer
    InvariantResult --> InvariantOutcome
    FixAttempt --> FixKind
    ScanCandidate --> ScanKind
    LineageSession ..> RunCapture : close が渡す
    RunCapture "1" *-- "0..*" StepRecord
    RunCapture "1" *-- "0..*" JoinRecord
    RunCapture ..> RunRecord : 実行の命令が results に写す
    LineageSession ..> DataScope : close が design_id から宣言を読む
    MetricMaterial ..> InvariantResult : 層 E が読む
    DesignCheck ..> RunLog : 不変条件の項目は最新の実行から作る
    DesignCheck --> CheckSubject
```

| 型 | 種類 | 不変条件 |
|---|---|---|
| `RunLog` | 集約ルート | 実行の命令だけが書く。実行は足すだけで、前の実行を書き換えない。最新の実行の digest の組が今の notebook と verdict と違えば、計算の点検は不変条件の項目を食い違いにする |
| `RunRecord` | エンティティ | 実行の通し番号で区別する。`verdict_digest` が無い実行（途中で止まった実行）は、破れが無くても「成り立った」とは読まない |
| `InvariantResult` | 値オブジェクト | `observed` は数だけを持つ。`label` は決めた文字の型に合うものだけを持つ。`not_checkable` は破れに数えない |
| `FixAttempt` | 値オブジェクト | `kind` は実行の命令が notebook の差分から決める。`outside` の差分で破れが消えても、直して通ったとは読まない。`kept` が偽なら、notebook は直す前の中身に戻っている |
| `ScanCandidate` | 値オブジェクト | 候補の値そのものを持たない。`masked` は先頭の数文字だけで、残りは伏せる |
| `RunCapture` | 値オブジェクト | notebook の実行から実行の命令へ1回だけ渡る。保存する形は実行の記録の中だけである |
| `StepRecord` | 値オブジェクト | 今の欄は変えない。足す欄は既定値を持ち、保存済みの notebook はそのまま走る |
| `DataScope` に足すキー | 値オブジェクトの欄 | 対象・粒度・分母の文は今のまま要る。足すキーはどれも任意である。無いキーの不変条件は、確かめられないと記録する。粒度のキーと分母の期待件数は数え方で、変えても範囲を変えた印を付けない |
| `MetricMaterial` | 値オブジェクト | 任意の項目で、あるときは集約の種類と、その集約に要る材料が揃っている。揃わないものは、無いものとして読む（ADR-0013 と同じ） |
| `CheckSubject.invariants` | 列挙の値 | コードが決める項目（`CODE_SUBJECTS`）に入る。実行の記録がある分析設計の点検だけが持つ |

### State Diagram

不変条件の項目の結果は保存した状態ではなく、`design_io check` が実行の記録の最新の実行から読む。直しの流れを合わせて描く。

```mermaid
stateDiagram-v2
    [*] --> 実行した: design_io run
    実行した --> 成り立った: 破れが無い
    実行した --> 破れがある: 破れが1つ以上
    破れがある --> 直して実行した: 差分が F1〜F4 だけ
    破れがある --> 食い違い: 直してよい種類に当たらない
    直して実行した --> 直して通った: 破れが消え、主指標の judgment と sample_size が同じ
    直して実行した --> 食い違い: 直しをやめる条件に当たり、直す前に戻した
    成り立った --> [*]: 点検の項目は agrees
    直して通った --> [*]: 点検の項目は agrees（直した中身を添える）
    食い違い --> [*]: 点検の項目は differs。終え方の問いの冒頭に出る
```

締めの呼び出しの無い保存済みの notebook を走らせた実行は、層 C が確かめられないになる。層 A・B・E に破れが無ければ、項目は `agrees` で、確かめられなかった不変条件を添える。
どの不変条件も確かめられなかった実行（verdict を書かずに止まった実行など）は、項目を `not_checkable` にする。
最新の実行が今の notebook と verdict の組を指さないときは、項目を `differs` にする（実行の命令を通さずに走らせた、実行の後に notebook を書き換えた）。

## Module Responsibilities

Story の実装に合わせて埋める。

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
    R->>N: 走らせる
    N->>N: 締めの呼び出しが宣言を読み、層 C を評価する
    N-->>R: verdict、段の記録、結合の件数、層 C の結果
    R->>R: 層 A・B・E を評価し、走査する（LLM もデータソースも使わない）
    R->>L: 実行を1件足す（digest の組、結果、走査の候補）
    R-->>A: 破れの一覧と、前の実行との差分の種類
    alt 破れが無い
        Note over A: そのまま journal に記録する
    else 破れが直してよい種類に当たる
        A->>A: notebook を直す（F1〜F4 だけ）
        A->>R: run（もう一度）
        R->>L: 実行を1件足す（差分の種類、主指標の前後）
        alt 破れが消え、judgment と sample_size が同じ
            R-->>A: 直して通った
        else 直しをやめる条件に当たった
            R-->>A: 直しをやめる
            A->>A: notebook を直す前に戻す
        end
    else 破れが直してよい種類に当たらない
        Note over A: 直さない。食い違いとして出る
    end
    A->>C: check（点検エージェントの返事）
    C->>L: 最新の実行を読む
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

### Cross-epic decisions (links to ADR)

## Test Design Matrix

| Story \ Layer | Unit | Integration | E2E |
|---|---|---|---|
| Story 41.1 | ☐ | ☐ | ☐ |
| Story 41.2 | ☐ | ☐ | ☐ |
| Story 41.3 | ☐ | ☐ | ☐ |
| Story 41.4 | ☐ | ☐ | ☐ |
| Story 41.5 | ☐ | ☐ | ☐ |
| Story 41.6 | ☐ | ☐ | ☐ |
| Story 41.7 | ☐ | ☐ | ☐ |
| Story 41.8 | ☐ | ☐ | ☐ |
| Story 41.9 | ☐ | ☐ | ☐ |
| Story 41.10 | ☐ | ☐ | ☐ |
| Story をまたぐ流れ | —（通しテストは Integration に書く） | ☐ | ☐ |

## Story Timeline

- 2026-12-15 — 初版: 設計案の判断1〜8（人間が 2026-12-15 に決めた）を移し、構成図・Domain Model 図・シーケンス図を足した
- 2026-12-15 — 初版: 見本を Artifact で見せた（分析ノートの点検の節、外へ送る前の承認の文、任されて決めたこと、実行の命令の出力、言い回しの一覧）。小さい群と読む件数は仮に5件未満とした
