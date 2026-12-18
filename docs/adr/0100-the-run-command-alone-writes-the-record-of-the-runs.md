# ADR-0100: notebook の実行は実行の命令を通り、実行の記録は命令だけが足す

## Status

Accepted

## Context

Epic 41（[#462](https://github.com/etoyama/insight-blueprint-skills/issues/462)、[DesignDoc](../design/epic-41-check-notebook-invariants.md)）の
Story 41.1（[#464](https://github.com/etoyama/insight-blueprint-skills/issues/464)）で決めた。
人間は 2026-12-15 に、実行時の結果を `design_io run` だけが書く実行の記録に置くこと（DesignDoc の判断4）と、
Domain Model の型（`RunLog`、`RunRecord`、`DiffKind`、`PrimarySnapshot`、`ScanCount`）を承認した。
DesignDoc は命令の作りのうち5つを Story 41.1 に申し送った。この ADR がその5つを決める。

[ADR-0070](0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md) の 6・7 は、
計算の点検の記録を `design_io check` だけが書き、点検した verdict・分析設計・notebook を digest で覚えると決めた。
この ADR は同じ作りの記録をもう1つ足す。点検がこの記録を読んで不変条件の項目を作ることは、Story 41.6 が ADR-0070 を改めて決める。

比較の土台にした事実（v0.27.0 の後の `epic/462-check-notebook-invariants` を読み、手元で確かめた）。

- `hooks/hooks.json` の matcher は `Write|Edit|MultiEdit` だけである。計算の点検の記録、設計の事前確認の記録、任せた記録も、
  Bash からの書き込みは止めていない（`hooks/validate-design.py`）。
- hook は書き込みのたびに `uv run --project ... python hooks/validate-design.py` を起動する。Bash を matcher に足すと、
  分析のリポジトリでの Bash の呼び出しごとにこの起動が入る。
- notebook は今、エージェントが `uv run --project "${CLAUDE_PLUGIN_ROOT}" --extra notebook [--with <pip名>] python .insight/notebooks/{id}.py` で走らせる。
  `--with` は、エージェントが `.insight/rules/package_allowlist.yaml` を読んで足す（`notebook-contract.md` の「Supplying an allowlisted package to the run」）。
  許可リストを読む Python のコードは無い（`grep -rn allowed_packages skills src` が空）。
- `bin/design_io` は plugin のフォルダに移ってから `uv run python -m skills._shared.design_io` を呼ぶ。分析のリポジトリの場所は `INSIGHT_BASE_DIR` の親で分かる（`bin/_prelude.sh`）。
- 新しい環境で `uv run --project <plugin> python -c "import sklearn, statsmodels, pandas"` は通る。`--extra notebook` も `--with` も付けていない。
  `pyproject.toml` の dev の dependency group に入っていて、`uv run` は dev の group を既定で入れるためである。
  同じ環境に `--no-dev` を付けて走らせ直しても、import は通る（`uv run` は環境から余分なパッケージを外さない）。2026-12-15 に一時の環境を作って確かめた。
- notebook の本文は `data_load` の cell に接続の値（パス、表の名前、ホスト）を持つ（[ADR-0022](0022-connection-reaches-only-the-notebook.md)）。
  分析ノートが隠すのはこの cell だけである。
- 分析設計は primary の指標を複数持てる（`validate.py` の `_primary_metrics`）。承認した図の `RunRecord.primary` は1つだった。
- notebook が import できるのはパッケージ許可リストの中だけで、`skills/_shared` は呼べない。`insight_blueprint`（`src/`）は既定の許可リストにある。
- 確かめていないこと: エージェントが実行の記録を Bash で書き換えることが、実際にどのくらい起きるか。

## Problem

- 課題1: 実行の記録を手で書けると、走らせていない notebook の結果や、破れの無い実行を作れる。分析者は確かめていない数を確かめたものとして読む。
- 課題2: エージェントの直しを読むには、直す前の実行の notebook と今の notebook の差分が要る。digest だけでは比べられない。
  本文を実行の記録に入れると、接続の値が記録に入り、点検の節ごと外へ送られうる（US-1 AC 5）。
- 課題3: 層 C の評価は notebook のメモリにある表を読むので、notebook の中で回る。宣言は分析設計にあり、結果は実行の記録に要る。
  命令と notebook は別のプロセスで、notebook は分析設計のファイルの場所を知る手段を持たない。
- 課題4: 命令は分析設計の id だけを受け取る。手法のパッケージを `--with` で足す役がエージェントから命令に移る。
  許可リストの pip 名は検証されないまま `uv run --with` の引数になる。
- 課題5: 波2で、評価（41.4）、走査（41.8）、lineage（41.3）の3つの Story が並行で書く。命令が呼ぶ関数が同じファイルにあると、3つの Story が同じファイルを書き換える。

扱わない範囲: 点検が実行の記録をどう読んで項目にするか（Story 41.6）。差分を F1〜F3 に分ける規則と、主指標を比べる規則（Story 41.7）。
notebook を走らせる手順（skill の文）を命令に切り替えること（Story 41.7）。段と結合の記録の形（Story 41.3）。

## Decision Analysis

決めることは3つある。Bash からの書き込みを hook で塞ぐか（判断1）、直す前の実行の notebook の本文をどこに持つか（判断2）、
命令と notebook の間で値をどう渡すか（判断3）である。走らせる環境と、モジュールの分け方は、比べる案が1つに絞れたので Decision に書く。

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 実行の記録に、行の値と接続の値が入らない | Must | - | - | US-1 AC 5、課題2 |
| M2 | notebook が `skills/_shared` を import しない | Must | - | - | DesignDoc の「設計の制約」 |
| W1 | 手で作った記録や写しを、分析者が読む前に食い違いにできる | Want | 解決 | 高（人間。DesignDoc の申し送り「守りの主は digest の組」） | 課題1、課題2 |
| W2 | 分析のリポジトリでの、ふだんの操作にかかる時間 | Want | 費用 | 中（Claude の推測） | 事実（hook は `uv run` を起動する） |
| W3 | 足す仕組みの数（守る hook、置き場、環境変数） | Want | 費用 | 中（Claude の推測） | YAGNI |

判断1 の案。

- 案1A: hook は Write・Edit・MultiEdit だけを止める。Bash は止めない。守りの主を、記録が持つ digest の組にする。
- 案1B: matcher に Bash を足し、コマンドの文字に `_runs.yaml` があれば止める。
- 何もしない: hook に足さない。

判断2 の案。

- 案2A: 実行の記録の中に、直す前の実行の本文を持つ。
- 案2B: 分析設計ごとに1つの写し（`.insight/designs/{id}_runs_base.py`）に持つ。読むときに、写しの digest を記録の `notebook_digest` と照らす。
- 案2C: 実行ごとに番号を付けた写しを全部残す。
- 何もしない: 本文を持たず、digest が違えばすべて直してよい種類の外と読む。

判断3 の案。

- 案3A: 命令が実行ごとに一時フォルダを作り、環境変数 `INSIGHT_RUN_DIR` で場所を渡す。宣言は `declared.json`、返しは `capture.json` に書く。
  読み書きの関数は `src/insight_blueprint/lineage/channel.py` に置く。
- 案3B: 宣言を環境変数に JSON で入れ、返しを notebook の標準出力の決めた行で受ける。
- 案3C: 返しを `.insight/` の中の決めたファイルに書く。

| Must | 案1A | 案1B | 何もしない |
|---|---|---|---|
| M1 | 満たす | 満たす | 満たす |

| Must | 案2A | 案2B | 案2C | 何もしない |
|---|---|---|---|---|
| M1 | 満たさない（`data_load` の cell の接続の値が記録に入る） | 満たす | 満たす | 満たす |

| Must | 案3A | 案3B | 案3C |
|---|---|---|---|
| M2 | 満たす | 満たす | 満たす |

| Want | 案1A | 案1B | 何もしない |
|---|---|---|---|
| W1 | Write と Edit の手書きを止める。Bash で書いた記録は、digest の組が今のファイルと合わなければ食い違いになる。digest を計算して作った記録は見つけられない | 案1A に加えて、`echo >` や `sed -i` の素朴な書き込みを止める。`python -c` や、名前を組み立てた書き込みは止まらない。`cat` での読みも止まる | 手書きを止めない。digest の組が合わなければ食い違いになる |
| W2 | 変わらない | Bash の呼び出しごとに hook の起動が入る | 変わらない |
| W3 | hook に suffix を1つ足す | matcher と、コマンドの文字を読む規則を足す。ほかの3つの記録と守りの範囲がずれる | 足さない |

| Want | 案2B | 案2C | 何もしない |
|---|---|---|---|
| W1 | 写しを書き換えると digest が合わず、差分は直してよい種類の外になる（分析者に聞く側に倒れる） | 案2B と同じ | 直しがすべて食い違いになり、US-2 AC 2（直してよい種類だけ直す）が成り立たない |
| W3 | ファイルを1つ足す。新しい直す前の実行が決まると上書きする | 実行のたびに接続の値を持つファイルが増え、消す規則が要る | 足さない |

| Want | 案3A | 案3B | 案3C |
|---|---|---|---|
| W1 | notebook のコードが `capture.json` を直接書ける（残る穴）。場所は実行ごとに変わり、実行の後に消える | 標準出力の行は notebook のどの `print` でも作れる。データの値を `print` した行と見分けにくい | 案3A の穴に加えて、前の実行の返しが残り、締めの呼び出しの無い実行が前の返しを拾う |
| W3 | 環境変数1つとファイル2つ | 環境変数1つと、出力を読む規則。宣言が大きいと環境変数の上限に当たる | ファイル2つと、実行の前に消す規則 |

- 差がつく基準: 判断1 は W2 と W3。判断2 は M1 と W1。判断3 は W1。
- 感度: W2 を低く見ても、判断1 は案1A のままである。案1B が足す守りは素朴な書き込みだけで、W1 の差が小さい。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| 案1A | エージェントが Bash で、今のファイルの digest を計算して記録を作る | 無い。残る穴として書く |
| 案1B | 読むだけのコマンドが止まり、エージェントが hook に当たらない別のコマンドで読み書きするようになる | 無い |
| 案2A | 記録ごと外へ送ったときに、接続の値が出る | 無い |
| 案2B | 写しを消すか書き換えると、直してよい種類の直しも食い違いになる | 分析者が「このまま読む」と答えて抜ける。次の実行から直す前の実行は無くなる |
| 案2C | 古い写しが残り、接続の値を持つファイルが増える | 消す規則を足す |
| 案3A | notebook が `capture.json` に、破れの無い結果を書く | 無い。層 A・E と、層 B のコードを読む部分は命令の側で評価するので、書き換えられない |
| 案3B | データの値の行を、返しと読み違える | 行の印を長くする。無くせない |
| 案3C | 前の実行の返しを、今の実行のものと読む | 実行の前に消す |
| 何もしない（判断1） | 手書きの記録が、Write の1回で作れる | 無い |
| 何もしない（判断2） | エージェントの直しが1つも通らない | 無い |

## Decision

案1A・案2B・案3A を採る。決め手は、判断1 が W2 と W3、判断2 が M1、判断3 が W1 である。

1. notebook の実行は**実行の命令**（`design_io run --id <分析設計の id>`）を通る。命令は標準入力を読まず、分析設計の id のほかは受け取らない。
   実行の記録（`.insight/designs/{id}_runs.yaml`）は命令だけが書き、実行を1件ずつ足す。前の実行は書き換えない。
   読めない記録があるときは、命令は足さずに断る（置き換えると、直す前の実行が消える）。
2. 検証 hook は実行の記録への Write・Edit・MultiEdit を、中身を読まずに止める。Bash からの書き込みは止めない。`hooks/hooks.json` は変えない。
   守りの主は、実行が持つ digest の組（走らせた notebook、その実行が書いた verdict、宣言を読んだ分析設計）である。
   今のファイルと合わない記録は、計算の点検が食い違いにする（US-1 AC 2。項目は Story 41.6 が作る）。
3. 命令は notebook と分析設計を走らせる前に読み、その digest を記録する。走らせた後に notebook をもう一度読み、走らせる前と違えば、実行を記録せずに断る
   （`uv run` が notebook を読むのは、命令が読んだ後だからである）。
   verdict は、この実行が書いたときだけ digest を持つ。書いたかは実行の前と後のファイルの更新時刻で決める。
   同じ分析設計の実行は同時に1つだけにする。命令は走らせる間 `{id}_runs.yaml.run.lock` を持ち、2つ目の実行は待たせずに断る
   （2つが同時に走ると、片方がもう片方の書いた verdict を自分のものとして記録する）。
   notebook を走らせる間は、`.insight/` の書き込みロックを持たない（データの確かめと同じ。[ADR-0094](0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md)）。
4. 直す前の実行の notebook の本文は、分析設計ごとに1つの写し（`.insight/designs/{id}_runs_base.py`）に持つ。
   実行が直す前の実行になったときに、命令が写しを書いてから記録を書く。後の実行は、写しの digest が直す前の実行の `notebook_digest` と同じときだけ、写しと今の本文を比べる。
   違えば、差分は直してよい種類の外と読む。写しは hook で守らない。書き換えても、分析者に聞く側に倒れるだけだからである。
   写しは `data_load` の cell を含むので、notebook と同じ扱いにする（分析ノートに載せない。外へ送らない）。
5. 命令と notebook は、命令が実行ごとに作る一時フォルダで値を渡す。場所は環境変数 `INSIGHT_RUN_DIR` で渡す。
   命令は分析設計の `data_scope` を `declared.json` に書く。notebook の側は `DataScope` として読み、形に合わなければ宣言が無いと読む。notebook の締めの呼び出しは `capture.json` に、段の記録、結合の件数、層 C の結果を書く。
   `capture.json` の層 C のほかの層の結果と、判定の3つの語のほかの `hypothesis_direction` は受けない。
   読み書きの関数は `insight_blueprint.lineage.channel` に置く。締めの呼び出しは分析設計のファイルを探さない。
   `capture.json` が無い実行は、締めの呼び出しが無かった実行（`closed` が偽）と読む。形に合わない `capture.json` も同じに読む。
6. 命令は notebook を、`uv run --project <plugin> --extra notebook python <notebook>` で、分析のリポジトリ（`.insight/` の親）を作業フォルダにして走らせる。
   今の手順と同じコマンドである。notebook が import する名前のうち、`package_allowlist.yaml` にあるものの pip 名を `--with` で足す。
   既定の許可リストのパッケージは足さない。pip 名は文字・数字・`.`・`_`・`-` だけを受け、ほかは断る（`--with` は URL、パス、オプションも受けるため）。
   `.whl` や `.tar.gz` のようにアーカイブの名前で終わる値も断る（`uv` が作業フォルダのファイルとして読むため）。
   読めない許可リストは断る。notebook の標準出力は命令の標準エラーに流し、命令の標準出力は結果の JSON だけにする。
   notebook が例外で止まっても、命令は実行を1件足し、終了コードを JSON で返す。
7. 評価（`skills/_shared/invariants.py` の `evaluate`）と走査（`skills/_shared/scan.py` の `scan_run`）は別のファイルに置き、
   この Story では空のリストを返す。命令の本体は `skills/_shared/design_run.py` に置き、`design_io.py` には命令の表の1行だけを足す
   （[ADR-0099](0099-each-module-of-the-plugin-stays-at-or-under-1000-lines.md)）。
8. 実行の記録の型は `src/insight_blueprint/models/run.py` に置く。どの型も知らない項目を拒む。不変条件の結果が持つのは、層、種類、ラベル、結果、名前の付いた有限の数だけである。
   ラベルは文字・数字・`_`・`.`・`:`・`-` で64字までのものだけを持つ（日本語の指標の名前と列の名前を受けるため、文字は ASCII に限らない）。
   lineage の段の理由と行の値を入れる欄は無い。
   `RunLog.is_current` はキーワード引数だけを受ける。`DesignCheck.is_current` と引数の順が違い、Story 41.6 が2つを同じ関数で呼ぶためである。
9. 承認した Domain Model から、次の2つを変える（人間の承認を、この Story の中で取る）。
   - `RunRecord.primary` を、主指標1つではなく、分析設計の primary の指標ごとに1つ、分析設計の順に持つリストにする。
     primary の指標が2つある分析設計で、2つ目の指標の判定が直しで変わっても、1つしか持たないと見つけられないためである。
   - `RunLog.standing()` の返す値を、列挙 `RunStanding`（`broken`、`untouched`、`outside`、`unexplained`、`primary_moved`、`fixed`）にする。
     DesignDoc の「直してよい種類」の読みの順1〜6に、1つずつ当たる。
10. 直す前の実行の番号と差分の種類は、`RunLog.appended` が決める（DesignDoc の「直してよい種類」の決め方1〜4）。
    差分を F1〜F3 に分ける規則は Story 41.7 が `design_run.classify_diff` に書く。それまでは、本文が違えばすべて直してよい種類の外と読む。
    主指標を比べる規則も Story 41.7 が書く。それまで `standing()` は `primary_moved` を返さない。

## Consequences

### Positive

- 実行の記録を書く道が1つになり、走らせた notebook・verdict・分析設計の組を、後の Story が同じ形で読める。
- 接続の値を持つ notebook の本文が実行の記録に入らない。記録は種類と数だけで、点検の節に載せて外へ送れる。
- 手法のパッケージを足す所が命令の1か所になり、エージェントが `--with` を組む手順が要らなくなる（切り替えは Story 41.7）。
- 波2の3つの Story が別のファイルを書ける。

### Negative

- Bash からの書き込みは止めない。エージェントが今のファイルの digest を計算して実行の記録を作ると、見つけられない。
  実行の記録を消すことも止めない。消すと、直す前の実行が無くなる。verdict があるのに記録が無い分析は、点検が食い違いにする（Story 41.6）。
- notebook のコードが `capture.json` を直接書ける。層 C の結果と段の記録は、notebook の申告である。
  notebook は `channel.hand_over` か `capture.json` で、層 C の不変条件を成り立ったと書ける。この危険は受け入れる。
  層 A・E と、層 B のうち notebook のコードを読む部分は命令の側で評価するので、ここには入らない。
- 許可リストに無いパッケージでも、dev の dependency group にあるもの（scikit-learn、statsmodels）は import できる。
  この ADR は塞がない。許可リストの外の import を止めるのは、今までどおり `/premortem` の確認とエージェントの手順である。
- 命令は許可リストの外の import があっても notebook を走らせる。
- 写し（`{id}_runs_base.py`）は接続の値を持つファイルを1つ増やす。`.insight/designs/` に置くので、このフォルダを丸ごと人に渡す運用では notebook と同じ注意が要る。
- 写しを消すか書き換えると、直してよい種類の直しも食い違いとして出る。分析者の答えが1回増える。
- 不変条件の結果の `observed` は、名前の形と有限の数であることしか確かめない。notebook が `capture.json` に最大値やキーの値を名前を付けて入れると、実行の記録に残る。
  `password:abc` のような形のラベルもラベルの型を通る。US-1 AC 5 のうちこの部分は、型では守れていない。
  `observed` の名前を決めた語に限ることと、ラベルを分析設計にある名前に限ることは、層 C の結果を作る Story 41.3 と評価を書く Story 41.4・41.5 が入れる。
- 命令のほかのプロセス（手で走らせた notebook など）が実行の間に verdict を書くと、命令はその verdict をこの実行が書いたものとして記録する。
- 走らせる間に notebook が書き換わると、実行は記録に残らない。verdict は書かれているので、点検は食い違いにする。もう一度走らせれば直る。
- verdict を書いたかを更新時刻で決めるので、notebook が verdict を同じ時刻に書き直すと、書かなかったと読む。更新時刻がナノ秒まで同じになる場合に限る。
- 実行の記録は実行の時刻も終了コードも持たない。止まった実行は「verdict を書かなかった実行」としてだけ残る。
- ラベルの型は、行の値が1語のとき（人の名前など）を弾けない。ラベルに入れてよいのは分析設計と宣言にある名前だけ、という規則は、評価を書く Story（41.3〜41.5）が守る。
- 読めない実行の記録があると、命令は断る。分析者がファイルをよけるまで、その分析設計は走らせられない。

## Alternatives considered

- **命令に notebook のパスや `--with` の値を渡せるようにする** — 命令が受け取るのを分析設計の id だけにすると、どの表を評価するかを呼び出しで選べない（US-3 AC 3）。
- **実行の前に、古い verdict を消す** — 実行が途中で止まると、分析ノートが読んでいた verdict が無くなる。
- **`--no-dev` を付けて走らせる** — 同じ環境では余分なパッケージが外れないので、効かない（Context の事実）。
- **実行の記録に署名を持たせる** — 鍵を置く所が、エージェントの読める所しか無い。

## Related

- Epic: [#462](https://github.com/etoyama/insight-blueprint-skills/issues/462)、[docs/design/epic-41-check-notebook-invariants.md](../design/epic-41-check-notebook-invariants.md)
- Stories: [#464](https://github.com/etoyama/insight-blueprint-skills/issues/464)（41.1）。この ADR の上に、41.3・41.4・41.6・41.7・41.8 が乗る
- Issue: [#317](https://github.com/etoyama/insight-blueprint-skills/issues/317)（hook が Bash の書き込みを見ないこと）
- 関係する ADR: [ADR-0022](0022-connection-reaches-only-the-notebook.md)、[ADR-0070](0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)、[ADR-0071](0071-a-difference-is-shown-before-reading-and-the-review-of-a-result-is-narrowed.md)、[ADR-0094](0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md)、[ADR-0099](0099-each-module-of-the-plugin-stays-at-or-under-1000-lines.md)
