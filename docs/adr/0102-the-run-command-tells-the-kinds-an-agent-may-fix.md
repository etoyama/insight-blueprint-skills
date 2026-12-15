# ADR-0102: 実行エージェントが直してよい差分の種類は実行の命令が決め、それ以外は食い違いとして分析者に出す

## Status

Accepted

## Context

Epic 41（[#462](https://github.com/etoyama/insight-blueprint-skills/issues/462)、[DesignDoc](../design/epic-41-check-notebook-invariants.md)）の
Story 41.7（[#470](https://github.com/etoyama/insight-blueprint-skills/issues/470)）で決めた。

[ADR-0071](0071-a-difference-is-shown-before-reading-and-the-review-of-a-result-is-narrowed.md) の 5 は「エージェントは食い違いを自動で直さない」と決めた。
Epic 41 は、notebook の実行ごとに数の不変条件を機械で確かめる。人間は 2026-12-15 に、破れた不変条件のうち決めた種類（F1〜F3）のコードのバグだけは
実行エージェントがその場で直してよいと決めた（DesignDoc の判断2 と判断E、US-2）。この ADR は ADR-0071 の 5 をその範囲で改め、
種類を誰がどう決めるか、分析者が答えた後をどの記録から読むか、直しをやめる条件を誰が決めるかを書く。

[ADR-0100](0100-the-run-command-alone-writes-the-record-of-the-runs.md) は、実行の記録（`{id}_runs.yaml`）を実行の命令（`design_io run`）だけが足し、
直す前の実行（破れが最初に出た実行）の notebook を写し（`{id}_runs_base.py`）に持つと決めた。差分を F1〜F3 に分ける規則、主指標を比べる規則、
走らせる手順を命令に切り替えることは、Story 41.7 に残した。

比較の土台にした事実（`epic/462-check-notebook-invariants` の 87666a8 を読み、手元で確かめた）。

- `skills/_shared/design_run.py::classify_diff` は、本文が同じなら空、違えば `outside` を返すだけである。`models/run.py::_primary_moved` は常に False を返す。
  `run_notebook` は `after_answer=False` を渡している。
- 層 B の `join_cardinality` と `seeded_random` は、`skills/_shared/invariants_code.py` が notebook を `ast` で読み、結合の呼び出しと乱数の呼び出しを見つけている。
- 分析者の答えは、`/analysis-reflection` の Step 3 が `design_io journal-append` で journal に `reflect` の出来事として書く
  （`skills/analysis-reflection/references/design-ask.md` の「Record each answer as a `reflect` event」）。出来事の `created_at` は命令が付ける
  （`skills/_shared/design_journal.py::_append_events`）。食い違いへの答え（このまま読む・計算し直させる）だけを持つ記録は無い（`git grep` で探した）。
- 計算の点検の記録（`DesignCheck`）は時刻を持たない。`RunRecord` も時刻を持たない。
- `/data-lineage` は、分析が終わった後に同じ notebook をもう一度走らせる（`skills/data-lineage/SKILL.md` の「Running the notebook」）。
- notebook を走らせるコマンドは、`skills/analysis-notebook/SKILL.md`・`references/notebook-contract.md`・`skills/data-lineage/SKILL.md` が
  `uv run --project "${CLAUDE_PLUGIN_ROOT}" --extra notebook python .insight/notebooks/{id}.py` と書いている。
- 確かめていないこと: 実行エージェントが実際の分析で F1〜F3 に当たる直しをどのくらいの割合で書けるか。実データで使う段で見る。

## Problem

- 課題1: 差分の種類をエージェントに申告させると、抽出や絞り込みを変えた差分を「直してよい種類」と書ける。分析者は、聞かれずに変わった分析を読む。
- 課題2: 直す前の実行は、分析者が食い違いに答えるまで後の実行が引き継ぐ。答えた後まで引き継ぐと、「計算し直させる」と答えて書き直した実行にも同じ問いが出る。
  答えた後かどうかをエージェントに申告させると、引き継ぎを自分で切れる。
- 課題3: 直しをやめる条件（US-2 AC 4）のうち、同じ種類の直しを2回試したかと、直した実行でほかの不変条件が新しく破れたかは、点検が読まない。
  手順の文だけに書くと、文が命令の出力に無い条件で出し分けることになる
  （[FLOW-0027](flow/0027-story-review-checks-the-text-decides-nothing-the-output-decides.md)）。
- 課題4: notebook を命令を通さずに走らせると、実行の記録に残らず、点検は不変条件の項目を食い違いにする（US-1 AC 2）。走らせる手順が古いコマンドのままだと、どの分析も食い違いになる。

扱わない範囲: 点検が実行の記録をどう項目にするか（Story 41.6）。任せた実行で破れが残る分析を「まだ使わない」にすること（Story 41.9）。
層 D の走らせ直し（Story 41.10）。

## Decision Analysis

決めることは3つある。差分の種類の決め方（判断1）、分析者が答えた後をどの記録から読むか（判断2）、直しをやめる条件を誰が決めるか（判断3）である。

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 差分の種類と、答えた後かどうかを、実行エージェントが申告しない | Must | - | - | US-2 AC 2、課題1、課題2 |
| M2 | 種類の判定に LLM もデータソースも使わない | Must | - | - | US-1 AC 3・4 |
| W1 | 直してよい種類でない差分を、直してよい種類と読まない | Want | 解決 | 高（人間、判断2 と判断E） | 課題1 |
| W2 | 分析者が答えていない食い違いが、走らせ直しで消えない | Want | 解決 | 高（人間、US-2 AC 3） | 課題2 |
| W3 | 手順の文が、命令の出力にある値だけで分かれる | Want | 解決 | 中（Claude の推測） | 課題3、FLOW-0027 |
| W4 | 足す型と記録が少ない | Want | 費用 | 中（Claude の推測） | YAGNI |

判断1 の案。

- 案1A: 骨組みを比べる。両方の notebook を `ast` で読み、直せる所（結合のカーディナリティ、乱数の種、決めた欄の値）だけを抜いた残りの木が同じなら、
  抜いた値の変わり方を種類ごとの規則に当てる。残りの木が違えば外。
- 案1B: 行の差分を比べる。変わった行が決めた正規表現（`validate=`、`random_state=` など）に合えば、その種類と読む。
- 案1C: エージェントが種類を申告し、命令は記録するだけ。
- 何もしない（どの差分も外。エージェントは何も直さない）。

判断2 の案。

- 案2A: journal の `reflect` の出来事と、実行の時刻を比べる。`RunRecord` に `created_at` を足し、最新の実行より後に `reflect` があれば、答えた後の最初の実行と読む。
- 案2B: journal の `reflect` の出来事と、実行の記録のファイルの更新時刻を比べる。型は足さない。
- 案2C: 計算の点検の記録を読む。最新の実行の digest の組を指す点検があれば、答えた後と読む。
- 案2D: 命令に引数（`--after-answer`）を足し、走らせる側が渡す。

判断3 の案。

- 案3A: 命令が JSON に `stop_fixing`（やめる理由の一覧）を出す。手順の文は、これが空かどうかだけで分かれる。
- 案3B: 手順の文に条件を書き、エージェントが出力（`broken`、`primary`、`base_primary`）と自分の試行の回数から判断する。

| Must | 案1A | 案1B | 案1C | 何もしない |
|---|---|---|---|---|
| M1 | 満たす | 満たす | 満たさない | 満たす |
| M2 | 満たす | 満たす | — | 満たす |

| Must | 案2A | 案2B | 案2C | 案2D |
|---|---|---|---|---|
| M1 | 満たす | 満たす | 満たす | 満たさない |

| Want | 案1A | 案1B | 何もしない |
|---|---|---|---|
| W1 | 結合のキーや `how`、式、文の増減は残りの木に出るので、種類の引数と同じ行で変えても外になる | 同じ行でキーも変える差分、複数行に折った呼び出し、行を足して計算を変える差分を見分けにくい | 読み違えない |
| W4 | 新しいモジュールが1つ。結合と乱数の見つけ方は層 B の読み取りを使う | 正規表現の表が1つ。層 B と見つけ方が2通りになる | 足さない。US-2 の「その場で直る」を満たさない |

| Want | 案2A | 案2B | 案2C |
|---|---|---|---|
| W2 | 消えない。答えの記録が無ければ引き継ぐ | 消えない。ただし記録のファイルを写したり取り出し直したりすると更新時刻が新しくなり、答えた後の実行が引き継ぐ（同じ問いがもう一度出る） | 消える。点検の後に `/data-lineage` が同じ notebook を走らせ直すと、分析者が答えていなくても引き継ぎが切れる |
| W4 | `RunRecord` に欄が1つ増える（Domain Model の変更） | 足さない | 足さない |

| Want | 案3A | 案3B |
|---|---|---|
| W3 | 分かれる。新しく破れたかは、直す前の実行の破れと比べて命令が決める | 分かれない。直す前の実行の破れは出力に無く、試行の回数はエージェントの記憶に頼る |
| W4 | 出力の欄が1つ、列挙が1つ（記録には持たない） | 足さない |

- 差がつく基準: 判断1 は W1、判断2 は W2、判断3 は W3。
- 感度: W4 の重みを高にしても、案1B は W1 を、案2C は W2 を満たさないので変わらない。案2A と案2B は W4 を高にすると案2B に変わる。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| 案1A | 規則が厳しく、意味の同じ直し（引数の順を変えた、式を名前に置き換えた）が外になる | 外は食い違いとして分析者に出るだけで、結果は捨てない。実データで使う段で外になった直しを見て、規則を足す |
| 案1A | 欄の値を、範囲に収まるだけの別の変数に差し替える直しが F3 と読まれる | 機械では分けられない。点検の節は「直して通った」と種類を出すので、分析者は直しがあったことを読める |
| 案1B | 抽出を変えた差分が直してよい種類と読まれる | 無い |
| 案2A | 時刻の無い実行（この ADR より前の記録）の後では、答えた後と読めない | 引き継ぐ側に倒す。実行の記録は v0.27.0 の後にできたもので、配布した版には無い |
| 案2B | 取り出し直した記録で、同じ問いがもう一度出る | 分析者がもう一度答えれば抜ける |
| 案2C | 答えていない食い違いが消える | 無い |
| 案3A | 命令の出力が増え、読む側が欄を取り違える | 手順の文は `stop_fixing` と `broken` の2つで分かれる形にし、構造テストで列挙の値と文を照らす |
| 案3B | エージェントが条件を読み落とし、直しを続ける | 主指標の変化だけは点検が食い違いにする。残りは拾えない |

## Decision

案1A、案2A、案3A を採る。決め手は、判断1 が W1、判断2 が W2、判断3 が W3 である。

1. 実行エージェントが分析者に聞かずに直してよいのは、notebook の差分が F1〜F3 だけに当たるときである（ADR-0071 の 5 を、この範囲で改める）。
   それ以外の差分で破れが消えても直したことにせず、食い違いとして ADR-0071 の 2〜4 の道に乗せる。
2. 差分の種類は、実行の命令が直す前の実行の notebook と今の notebook を `ast` で読んで決める（`skills/_shared/diff_kinds.py::classify_diff`）。エージェントは申告しない。
   両方の木から直せる所の値を抜き、残りの木と、文ごとの cell の名前の並びが同じときだけ、F1〜F3 と読む。残りが違えば外。読めない notebook、契約の7つの cell でない notebook も外。
3. F1 は、結合の呼び出し（`df.merge`、`pd.merge`、`session.merge`）のカーディナリティの引数（`validate`、`expect`）が、1対1 か多対1 の定数になる差分である。
   左右の表、キー、`how` は残りの木に入るので、変えると外になる。3つの呼び出しの形は同じ形に揃えて比べるので、`df.merge` を `session.merge` に替える差分は F1 になる。
   件数を記録する結合を pandas の結合に戻す差分と、別の session の `merge` を呼ぶ差分は外にする。
   直した実行に締めの呼び出しが無いか、記録された結合のどれかで右の表のキーの重複が0件でないか、結合の前後で行数が違えば、F1 と読まず外にする。
4. F2 は、乱数を使う呼び出しに、無かった種を整数の定数で足す差分である。`numpy.random.seed(<整数>)`・`random.seed(<整数>)` の文をモジュール直下に足す差分も、
   直す前の notebook がその系統（numpy、標準の `random`）の種をどこにも置いていないときだけ F2 と読む。関数・繰り返し・`if` の中に足す差分は外にする。
   種の値を変える差分と、種を消す差分は外にする。値を変えられると、通る種を探せるためである。
5. F3 は、`analysis` と `verdict` の cell の中の、`results` か `verdict` への代入に書き下した辞書（その中のリストの辞書を含む）と、
   その2つの名前への添字の代入だけを読む。そこで、キー `lower`・`upper`・`p_value` の値を、計算を含まない式（名前、属性、定数の添字、それを `float`・`int`・`round` で包んだもの）
   どうしで替える差分と、キー `level` の数の定数を 100 で割った数（95 → 0.95）に替える差分である。関数に渡した辞書と、代入先が2つある代入は読まない。`value`・`judgment`・`sample_size`・判定の線の欄の差分は外にする。
6. 主指標が変わったと読むのは、次のどれかのときである（`models/run.py::primary_moved`）。直す前の実行か最新の実行が verdict を書いていない。主指標の数が違う。
   同じ位置の主指標で、直す前の `judgment` が無いか、`judgment` が違う。直す前に書かれていた `sample_size` が、違うか消えている。値だけの違いは、変わったと読まない。
7. 分析者が食い違いに答えたことは、journal の `reflect` の出来事から読む。実行の記録は実行ごとに時刻（`RunRecord.created_at`）を持ち、
   実行の命令は、最新の実行の時刻より後に `reflect` の出来事があれば、今回の実行に `after_answer` を書き、直す前の実行を引き継がない。
   時刻の無い実行の後と、journal が読めないときは、引き継ぐ。
8. 直しをやめる条件は実行の命令が決め、出力の `stop_fixing` に理由を並べる（`design_run.FixStop`）。理由は、差分に外がある（`outside`）、主指標が変わった（`primary_moved`）、
   直す前の実行に無かった破れがある（`newly_broken`）、同じ種類の直しを2通り試して破れが残る（`same_kind_twice`）の4つである。実行の記録には持たない。
   `stop_fixing` が空でなければ、実行エージェントは notebook を直す前の実行の写しに戻し、命令でもう一度走らせ、それ以上は直さない。
   直す前の実行が verdict を書いていないときは、戻す先が例外で止まる notebook なので、`stop_fixing` を空にする。その直しは点検が食い違いとして出す。
9. notebook を走らせる手順（`/analysis-notebook` の Step 4・5、`/data-lineage`、実行エージェントの brief）は、どれも `design_io run --id <id>` を呼ぶ。
   手法のパッケージの `--with` は命令が組む（ADR-0100）。
10. 宣言（`data_scope`）が実データと合わない破れと、`judgment` が値と判定の線に合わない破れは、実行エージェントが直さない。破れとして記録に残り、点検が食い違いとして出す。
    不変条件の評価と直しのために、実行の途中で分析者を待たない（US-2 AC 5）。

## Consequences

### Positive

- 抽出、絞り込み、欠損の扱い、結合のキー、判定の線を変えた差分は、種類の引数と同じ行にあっても外と読まれる。
- 結合と乱数の呼び出しは、層 B の不変条件と同じ読み取りで見つける。層 B が破れと読む呼び出しと、F1・F2 が直せる呼び出しがずれない。
- 手順の文は `stop_fixing` と `broken` で分かれ、文と命令の条件が2か所に分かれない。

### Negative

- F3 は、欄の値を別の変数に差し替える差分を、その変数が正しい量かどうかに関わらず F3 と読む。p 値の欄に、0 以上 1 以下の別の量を入れても通る。この決定では塞がない。
- 別名を通した呼び出し（`m = df.merge; m(...)`）や `getattr` は、層 B と同じく結合や乱数と読まない。その引数の差分は残りの木に出るので、外になる。
- 意味の同じ書き換え（キーワードを位置引数にする、式を変数に置く）は外になる。分析者への問いが増える側に倒している。
- 破れのある実行が例外で止まり verdict を書いていないと、その実行が直す前の実行になり、後の実行は主指標を比べられずに食い違いになる（DesignDoc の読みの順5）。
  最初の実行が層 B の破れと例外の両方を持つ notebook では、例外を直した実行が必ず食い違いになる。
- `reflect` の出来事は、食い違いへの答えだけを表す記録ではない。3つの問いへの答えも同じ種類である。振り返りは点検の後に聞くので、
  最新の実行より後の `reflect` は、食い違いを見たうえでの答えと読める。journal を手で書く経路（`/analysis-journal`）で `reflect` を足すと、引き継ぎを切れる。この決定では塞がない。
- 分析者が、食い違いと関係のない振り返りを書いた後の実行も「答えた後」と読まれ、直す前の実行を引き継がない。その実行では、直してよい種類の外の差分が食い違いとして出ない。
  任せた実行の途中では分析者は振り返りを書かないので、実際に起きることは少ない。この決定では塞がない。
- まとめて任せた実行で「計算し直させる」と答えたときに、対話エージェントが `reflect` の出来事を書く手順は、この ADR の時点では文に無い。Story 41.9 が足す。
- `same_kind_twice` は、同じ種類の差分を持つ notebook の digest を数える。F1 と F2 を1回ずつ試した実行は数えない。

## Alternatives considered

- **F3 に `judgment` の導き直しを入れる** — 人間が判断E で外した。`judgment` を直すと主指標の結論が変わる。
- **食い違いへの答えを書く命令を新しく作る** — 答えは journal に `reflect` としてすでに書かれている。同じ答えを2か所に書くことになる。
- **直す前に戻す命令（`design_io run --restore`）を作る** — 写しを notebook の場所に置くだけで、呼ぶのは手順の1か所である。命令にする理由がまだ無い。

## Related

- Epic: [#462](https://github.com/etoyama/insight-blueprint-skills/issues/462)、[docs/design/epic-41-check-notebook-invariants.md](../design/epic-41-check-notebook-invariants.md)
- Stories: [#470](https://github.com/etoyama/insight-blueprint-skills/issues/470)
- 関係する ADR: [ADR-0064](0064-a-handed-over-analysis-asks-before-changing-what-was-read-and-can-be-stopped.md)、
  [ADR-0070](0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)、
  [ADR-0071](0071-a-difference-is-shown-before-reading-and-the-review-of-a-result-is-narrowed.md)（5 を改める）、
  [ADR-0100](0100-the-run-command-alone-writes-the-record-of-the-runs.md)
