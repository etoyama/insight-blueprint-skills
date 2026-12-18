# ADR-0104: 計算の点検の最初の段で、手元のデータソースだけを読む notebook を同じ入力でもう1回走らせる

## Status

Accepted

## Context

Epic 41（[#462](https://github.com/etoyama/insight-blueprint-skills/issues/462)、[DesignDoc](../design/epic-41-check-notebook-invariants.md)）の
Story 41.10（[#473](https://github.com/etoyama/insight-blueprint-skills/issues/473)）で決めた。

US-1 AC 6 は、手元のデータソース（DuckDB、CSV）だけを読む分析を、結論を聞く前に1回、同じ入力で走らせ直し、verdict が同じことを確かめる（層 D）ことを求める。
費用のかかるデータソースを読む分析は走らせ直さず、確かめられないと記録する。
[ADR-0070](0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md) の 1 は、計算の点検を「データには触らない」と決めた。
この ADR は、点検の最初の段に実行の命令での走らせ直しを置くので、ADR-0070 の 1 を改める。

比較の土台にした事実（`epic/462-check-notebook-invariants` の 30b56c0 を読んで確かめた）。

- 結論を聞く前に必ず通る段は、計算の点検（`skills/analysis-reflection/references/computation-check.md`）である。
  対話の流れでは `/analysis-reflection` の Step 2 が、まとめて任せた実行では `skills/analysis-auto/references/handover.md` の item 6 が、結果が戻るたびにこの手順を呼ぶ。
- 点検の記録は、点検したときの最新の実行の番号を覚える（`DesignCheck.run_number`、41.6）。点検の後に実行を1件足すと、点検は済んでいないと読む。
- 実行の記録（`RunLog`）は、実行の命令だけが足す。直す前の実行の番号・差分の種類・`after_answer` は `RunLog.appended` が決める（ADR-0100、ADR-0102）。
- データソースの種類の正本は `skills/_shared/source_probe.py` で、CSV（`type: csv` と `file_path`）と DuckDB（`provider: duckdb` と `table`）を手元の種類として読む。
- verdict は時刻を持たない（`notebook-contract.md` の「`verdict` shape」）。同じ notebook と同じデータで計算が決まっていれば、同じ verdict になる。

## Problem

- 課題1: 種を渡さない乱数のほかにも、時刻や行の並び順に頼った計算は、実行するたびに数が変わる。層 B はコードの乱数の呼び出ししか見ないので、ほかは誰も拾わない。
- 課題2: 走らせ直す所を対話の流れと任せた実行で別に書くと、片方だけが変わったときに、層 D を回さずに結論を聞く経路ができる。
- 課題3: 点検の後に走らせ直すと、点検が古くなり、点検をもう1回走らせることになる。
- 課題4: 走らせ直した実行を記録に持つ形を新しく作ると、記録の型（Domain Model）と、点検・任された結論を拒む判定の読み口が増える。

扱わない範囲: 費用のかかるデータソースを読む分析の走らせ直し。verdict が変わらない破れの出入り（DesignDoc の「直してよい種類」の残る穴）。

## Decision Analysis

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 手元のデータソースだけを読む分析は、対話の流れでも任せた実行でも、結論を聞く前に1回走らせ直す | Must | - | - | US-1 AC 6、課題2 |
| M2 | 走らせ直した結果を、点検と任された結論を拒む判定が、今の読み口（`RunRecord.results`）で読む | Must | - | - | 課題4、ブリーフの 5 |
| W1 | 走らせ直す所の決まりが1か所にある | Want | 解決 | 高（ブリーフ、FLOW-0027） | 課題2 |
| W2 | 点検が古くならない | Want | 解決 | 中（Claude の推測） | 課題3 |
| W3 | 任せた実行で、対話エージェントが notebook の実行を待たない | Want | 費用 | 低（Claude の推測） | handover.md item 6（点検を待って誰も止めない） |

走らせ直す所の案。

| Must | A: 点検の最初の段（`computation-check.md`） | B: `/analysis-reflection` Step 2 と `handover.md` item 6 に別に書く | C: 実行エージェントが最後の実行の後に（`/analysis-notebook` Step 5） | 何もしない |
|---|---|---|---|---|
| M1 | 満たす（両方の流れが同じ手順を呼ぶ） | 満たす | 対話の流れで、分析者が `/analysis-notebook` を通らずに notebook を書いた分析を拾わない | 満たさない |
| M2 | 満たす | 満たす | 満たす | — |

| Want | A | B | C |
|---|---|---|---|
| W1 | 1か所 | 2か所 | 1か所だが、結論を聞く前の段ではない |
| W2 | 点検の前に走らせるので古くならない | 書く順しだい | 後で直すと、走らせ直した実行は最新でなくなる |
| W3 | 任せた実行では、対話エージェントが、手元のデータで1回走らせ終えるまで待つ | A と同じ | 待たない |

走らせ直した実行の持ち方の案。

| Must | D: 新しい `RunRecord` を `RunLog.appended` で足し、層 D の結果をその `results` に入れる | E: 1回目の実行の層 D の欄に、2回目の verdict の digest を持つ |
|---|---|---|
| M2 | 満たす（型を変えない） | `RunRecord` に欄を足す（Domain Model の変更）。2回目の verdict と図がファイルに残るのに、最新の実行がそれを指さなくなる |

- 差がつく基準: W1（A と B）、M1（A と C）、M2（D と E）。
- 感度: W3 の重みが高く、手元のデータでも1回の実行が長い分析が多いと分かれば、A の段を実行エージェントに回す案（C に近い）が勝つ。実データで使う段で見る。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| A | 点検を呼ぶたびに notebook を走らせる | 命令は、最新の実行が走らせ直した実行で、ファイルが変わっていなければ走らせない（`not_run_because: ran_again`）。今の verdict が読めないときも、比べるものが無いので走らせない（`unreadable_verdict`） |
| D | 層 D の破れの後に普通の実行を回すと、最新の実行の層 D は `not_run_again_yet` になり、破れが記録の上から見えなくなる | 層 D の破れは直す前の実行にしない（4）。任された結論は、最新の実行の層 D が `not_run_again_yet` なら拒む（8） |

## Decision

A と D を採る。決め手は W1、M1、M2 である。

1. 実行の命令に `design_io run-again --id <id>` を足す。分析設計の `source_ids` が全部カタログにあり、全部が手元のデータソース（`source_probe.is_local_source`。データの確かめが読むのと同じ関数 `_local_path` で、分析のリポジトリの中のファイルに行き着く CSV と DuckDB。環境変数 `database_path_env` で指す DuckDB は、分析者が指すファイルなのでリポジトリの外でもよい。`s3://`・`https://` の CSV、`md:` の DuckDB、リポジトリの外のファイル、無いファイルは手元と読まない）のときだけ、
   notebook を `design_io run` と同じ道でもう1回走らせ、実行を1件足す。`source_ids` が空、カタログに無いデータソースがある、ほかの種類を読む分析は、手元と読まない。
2. 走らせ直すのは、最新の実行が verdict を書き、今の notebook・verdict・分析設計を指し、その verdict が読めて、最新の実行が走らせ直した実行（層 D の種類 `same_verdict_again` を持つ）でないときだけである。
   走らせないときは実行を足さず、記録を変えず、`{"ran_again": false, "not_run_because": ...}` を出す（`design_run.NotRunBecause`: `not_local`・`not_current`・`unreadable_verdict`・`ran_again`）。
   `design_io run` なら止まる場合（ほかの実行が走っている、notebook が UTF-8 でない、など）も、終了コード0で `not_run_because: refused` と、理由の文 `refused` を出す。
   手順はこの値で道を分けず、stderr も読まない。
3. 層 D の結果（種類 `same_verdict_again`）は、走らせ直した実行の `RunRecord.results` に入れる。今のファイルの verdict と、走らせ直した後の verdict を
   `notebook_files.parse_verdict` で読んで比べる。数は書かれた文字のまま比べ、キーの順は差にしない。違う指標の数（`metrics_moved`）と、`metrics` のほかに違うキーの数（`parts_moved`）を数え、
   どちらかが 0 でなければ破れ。2回目が読める verdict を書かなければ、同じ入力で同じ verdict が出なかったので破れ（`verdict_unread` が 1）。
   このときディスクには1回目の verdict が残り、最新の実行は今のファイルを指さない。点検の数の確かめは、最新の実行の層 D の破れを先に言い、
   「ファイルが書き換わった」とは、notebook か分析設計が最新の実行と違うとき（`RunLog.runs_code`）か、最新の実行が自分の verdict を書いたときだけ言う。記録の型は変えない（`OBSERVED_NAMES` に名前を3つ足すだけ）。
4. 走らせ直した実行も `RunLog.appended` を通る。直す前の実行の引き継ぎ、差分の種類、`after_answer` は、ほかの実行と同じ規則で決まる。
   ただし層 D の破れは、直す前の実行を立てない（`RunLog.appended` は層 D の外の破れだけを見る）。層 D はエージェントが直す種類ではなく（`fixable_by` が null）、次の点検の最初の段がもう一度走らせて拾う。
   層 D の破れを直す前の実行にすると、その後の普通の実行で `standing` が層 D を「消えた」「直った」と読む。
   同じ理由で、直しをやめる理由（`design_run.stop_fixing`）は、走らせ直した実行（層 D の種類 `same_verdict_again` を持つ実行）を材料にしない。走らせ直した実行は直前の実行と同じ notebook と分析設計を走らせただけで、直しを含まない。材料にすると、層 D の破れが `newly_broken` になり、エージェントが通った直しを捨てて直す前の notebook に戻す。図と verdict は2回目の実行が書いたものが残り、最新の実行はそれを指す。
5. `design_io run` の実行は、層 D を毎回 `not_checkable` と記録し、種類で場合を分ける。手元のデータソースだけを読む分析は `not_run_again_yet`（まだ走らせ直していない。点検の最初の段でする）、
   ほかの分析は `source_not_local`（走らせ直さない）。点検は「確かめるものが無かった」に、種類ごとの別の言葉を並べる。
   文は種類で選び、出力に無い条件で分けない（FLOW-0027）。
6. 計算の点検の手順（`computation-check.md`）の最初の段で `design_io run-again` を呼び、何が出ても次の段（`design_io checked`）に進む。
   段1は対話の会話で回すので、まとめて任せた実行（`handover.md` の item 6）でも、戻った分析ごとに、ほかの作業はこの実行が終わるのを待つ。
   ADR-0070 の 1 の「データには触らない」は、読み手（点検エージェント）がデータに触らないことに改める。最初の段だけが実行の命令を通して手元のデータソースを読む。
7. まとめて任せた実行の「任された判断では notebook を走らせ直さない」（`delegation.md`）は、点検の最初の段の走らせ直しを含まない。
8. 任された結論（`design_io conclude-delegated`）は、点検の数の確かめが合っていても、最新の実行の層 D が `not_run_again_yet` なら拒む（`design_check.invariants_before_a_conclusion`）。
   US-1 AC 6 の「結論を聞く前に1回走らせ直す」を、記録の kind で守らせる。理由の文は `difference_line` で作り、「数の確かめ: 同じ入力での実行し直し（最新の実行では、まだしていない）。結論の前に、計算の点検の最初の段で実行し直す。」になる。
   点検はこの場合を「確かめるものが無かった」に同じ言葉で並べるので、点検の文と食い違わない。手元でない分析（`source_not_local`）と、層 D を持たない古い記録は今までどおり通す。
   層 D の破れの後に点検を通さずに普通の実行を回し、任された結論を書こうとすると、この理由で拒まれる（テストで固定した）。拒まれた分析は、ほかの理由と同じく「まだ使わない」にする。

## Consequences

### Positive

- 時刻や行の並び順に頼った計算のように、層 B が拾わない、実行するたびに変わる数を、結論を聞く前に拾う。
- 走らせ直す所は点検の1か所で、対話の流れと任せた実行で同じになる。点検は走らせ直した実行を読むので、古くならない。
- 層 D の破れは、ほかの層と同じく点検の数の確かめと、任された結論を拒む判定（ADR-0103）に入る。

### Negative

- 任せた実行では、対話エージェントは戻った分析ごとに、手元のデータで notebook を1回走らせ終えるまで待つ。
- Epic 41 より前に点検した分析は、次に点検を呼ぶと走らせ直し、点検がもう1回要る。
- 手元でないデータソースを読む分析と、`source_ids` が空の分析は、点検が合っているときの文に「確かめるものが無かった: 同じ入力での実行し直し（手元に無いデータソースを読むので、しない）」が増える。
- 走らせ直しの後に notebook を直すと、最新の実行の層 D は `not_run_again_yet` になる。次の点検の最初の段がもう1回走らせる。
- 1回目の verdict は、2回目の実行が上書きする。比べた後の記録には、2回目の verdict の digest だけが残る（1回目の digest は1回目の実行にある）。
- 走らせ直しが断られる（`refused`）と、記録は変わらず、点検は層 D を確かめないまま進む。数の確かめは、層 D を「同じ入力での実行し直し（最新の実行では、まだしていない）」として確かめるものが無かった所に並べ、ほかが合っていれば合っていると言う。
- 層 D は2回の実行を比べるだけなので、たまにしか揺れない計算は、破れた後の次の点検の走らせ直しで同じ verdict を出し、点検も任された結論も通ることがある。過去の層 D の破れは、直す前の実行にもならず、記録の上で引き継がれない（引き継ぐかは別に決める）。
- 手元かどうかは、命令を呼んだ時点でファイルがあるかで決まる。CSV が一時的に無いときに `design_io run` を回すと、その実行は `source_not_local` と記録される。逆に、`design_io run` の時は手元で、走らせ直しを呼んだ時に手元でない（CSV が動いた、`database_path_env` の環境変数が無いシェルから点検を呼んだ）と、走らせ直しは `not_local` で何もせず、記録は `not_run_again_yet` のまま残る。任された結論は拒まれ続け、普通の `design_io run` を1回回すと `source_not_local` が記録され、走らせ直しを待つ拒否は外れる（その実行がほかの不変条件を破れば、結論はその理由で拒まれる）。
- データの確かめは DuckDB を外への読み取りを止めて開くが、notebook の実行は止めない。DuckDB のファイルの中のビューが外の場所を指していれば、走らせ直しはそこを読む。
- CSV の `file_path` と DuckDB のファイルは、notebook が実際に読むファイルと同じかを確かめない。カタログがリポジトリの中のファイルを指せば、手元と読む。

## Alternatives considered

- **`design_io run` に `--again` の引数を足す** — `design_io` の引数はどの命令にも共通で、ほかの命令が受けない引数が増える。命令の表に1行足すほうが、受けない引数を断る所が要らない。
- **手元の分析の普通の実行では層 D を書かない** — 層 D が破れた後の普通の実行が、層 D の破れを「消えた」と読ませる。走らせ直しが止まったときに、点検が層 D に触れないまま合っていると言う。

## Related

- Epic: [docs/design/epic-41-check-notebook-invariants.md](../design/epic-41-check-notebook-invariants.md)
- Stories: #473
- 改める: [ADR-0070](0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md) の 1（「データには触らない」）
- 関係: [ADR-0100](0100-the-run-command-alone-writes-the-record-of-the-runs.md)、[ADR-0102](0102-the-run-command-tells-the-kinds-an-agent-may-fix.md)、[ADR-0103](0103-a-delegated-conclusion-waits-for-numbers-that-held.md)
