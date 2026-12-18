# ADR-0101: データの範囲は不変条件の宣言を型つきの任意のキーで持ち、省いたキーは digest に入らない

## Status

Accepted

## Context

Epic 41（[#462](https://github.com/etoyama/insight-blueprint-skills/issues/462)、[DesignDoc](../design/epic-41-check-notebook-invariants.md)）は、notebook を走らせるたびに数の不変条件を機械で確かめる。
人間は 2026-12-15 に、不変条件の宣言を分析設計の `data_scope` に機械で読めるキーとして足すと決めた（DesignDoc の判断2）。
期間のキーは新しい名前（`period_column`・`period_start`・`period_end`）にし、文で書く `period` は今までどおり残す（判断A）。
粒度のキーと分母の期待件数を `data_fit` の観点で直したら、範囲を変えた印が付く（判断D）。
Story 41.2（[#465](https://github.com/etoyama/insight-blueprint-skills/issues/465)）は、この宣言の形と、層 E が読む値の材料の形を決める。DesignDoc は次の3つを Story に申し送った。

- キーを省いた分析設計の digest が変わらない形
- `DataScope` が知らないキーを通す中での、足すキーの型と、知らないキーの扱い
- `Metric.aggregation` の、機械で読める値の一覧

前提にした事実と、確かめた方法:

- `fields_digest`（`src/insight_blueprint/models/check.py`）は、分析設計を `AnalysisDesign` で検証し、`model_dump(mode="json")` の欄を hash する。`data_scope` は計算の点検の digest（`COMPARED_FIELDS`）にも、事前確認の digest（`PRECHECKED_FIELDS`）にも丸ごと入る（コードを読んだ）。
- `DataScope` は `extra="allow"` で、知らないキーをそのまま dump する。既定値つきの欄を足すと、キーを書いていない分析設計の dump に `null` の欄が増え、digest が変わる。
- `AnalysisDesign` は、None の欄を dump から落とす serializer をすでに持つ（`_LEFT_OUT_WHEN_NONE`。[ADR-0048](0048-intent-decides-the-form-and-the-end-of-a-design.md)、[ADR-0066](0066-a-design-may-state-its-population-grain-and-denominator.md)）。
- 範囲を変えた印は、`data_scope.` で始まり `COUNTING_KEYS`（`src/insight_blueprint/models/precheck.py`）に無いキーの直しに付く（[ADR-0095](0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md) の 3）。
- `Metric.aggregation` は自由な文字で、既定は空である。`skills/analysis-design/SKILL.md` の例は `"mean"` と書いている。保存済みの分析設計がどんな文字を持つかは、このリポジトリからは確かめられない（未確認）。
- 保存済みの分析設計が `data_scope` に `period` のほかのキーを持つかも、このリポジトリからは確かめられない（未確認）。`tests/fixtures` の分析設計は3つの文だけを持つ。

## Problem

- 課題1: plugin を上げただけで、保存済みの計算の点検と事前確認が全部「済んでいない」になると、分析者は理由の無いやり直しを求められる。
- 課題2: 宣言の値の型が違う（`grain_keys` が文字列1つ、期待件数が文字）まま保存されると、層 C の評価が実行のたびに落ちるか、黙って確かめない。
- 課題3: 宣言のキーの綴りを間違えると、宣言は無いものとして読まれ、不変条件が確かめられないまま進む。
- 課題4: 分析設計の集約の種類が自由な文字のままだと、層 E は verdict の材料の種類と照らせない。

扱わない範囲: 宣言を分析ノートと任せる前の確認に出すこと（Story 41.11）。宣言を評価すること（Story 41.3）。値を材料から計算し直すこと（Story 41.5）。範囲の印のバグ（#443〜#446）。

## Decision Analysis

決めることは3つある。それぞれに表を置く。

### 1. 省いたキーを digest に入れない形

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | キーを書いていない分析設計の digest が、足す前と同じ | Must | - | - | 課題1、US-3 AC 4 |
| M2 | 宣言を変えると digest が変わる | Must | - | - | US-3 AC 3 |
| W1 | digest を出す所が1つの決まりで済む | Want | 費用 | 高（Claude の推測） | 同じ値を出す所を揃える（FLOW-0027） |
| W2 | 書き戻した YAML が、保存済みの形を保つ | Want | 解決 | 中（Claude の推測） | 課題1、ADR-0066 の 2 |

- 案A: `DataScope` が、None の宣言のキーを dump から落とす。`fields_digest` は変えない。
- 案B: `fields_digest` が、hash の前に `data_scope` の None のキーを落とす。
- 案C: 宣言を型つきの欄にせず、`extra` のまま受け、読む側（層 C）が型を確かめる。
- 何もしない: 既定値つきの欄を足すだけにする。

| Must | A | B | C | 何もしない |
|---|---|---|---|---|
| M1 | 満たす | 満たす | 満たす | 満たさない。dump に `null` の欄が増える |
| M2 | 満たす | 満たす | 満たす | 満たす |

| Want | A | B | C |
|---|---|---|---|
| W1 | `fields_digest`・`design_digest`・`precheck_digest` は今のまま。dump が同じなので、dump を読むほかの所（`field_changes`、分析ノート）も同じ値を見る | digest だけが None を落とし、dump を読むほかの所は `null` を見る。決まりが2つになる | 今のまま |
| W2 | 保つ。書き戻しても `null` の行が増えない | 保たない。`design_io update` のたびに `null` の行が7つ増える | 保つ |

- 差がつく基準: W1 と W2。C は課題2を解かないので、下の2で落ちる。
- 感度: どの重みを動かしても A のまま。B が A を上回る基準が無い。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| A | 後から宣言のキーを足す人が、落とすキーの一覧に足し忘れ、digest が変わる | キーの一覧を定数1つにし、キーを書いていない分析設計の digest を固定した値と比べるテストを置く |
| B | dump と digest が食い違い、直しの記録（`FieldChange`）に `null` から `null` への変化が紛れる | なし |
| C | 型の違う宣言が保存される | なし |

### 2. 足すキーの型と、知らないキーの扱い

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 保存済みの分析設計がそのまま読める。文で書いた `period` も読める | Must | - | - | ADR-0066 の 2、判断A |
| W1 | 型の違う宣言を、書くときに拒む | Want | 解決 | 高（Claude の推測） | 課題2 |
| W2 | 綴りを間違えたキーに、書くときに気づく | Want | 解決 | 中（Claude の推測） | 課題3 |
| W3 | 規則が1文で言え、線引きに根拠がある | Want | 費用 | 中（Claude の推測） | `.claude/rules/coding-principles.md`（YAGNI） |

- 案A: 足すキーは型で検証する。知らないキーは今までどおり残す。
- 案B: 足すキーは型で検証する。知らないキーは `period` を除いて拒む。
- 案C: 案A に加え、足すキーに綴りが近い知らないキーを拒む。
- 何もしない: 型を確かめない（上の1の案C）。

| Must | A | B | C | 何もしない |
|---|---|---|---|---|
| M1 | 満たす | 満たさない。`period` のほかのキーを持つ保存済みの分析設計が読めなくなる。そういう分析設計が無いことを確かめられない | 満たす。ただし近い綴りのキーを持つ保存済みの分析設計は読めなくなる | 満たす |

| Want | A | C | 何もしない |
|---|---|---|---|
| W1 | 拒む | 拒む | 拒まない |
| W2 | 気づかない。宣言は無いものとして読まれる。分析ノートの点検の節は、その不変条件を「確かめられなかった」と出す（US-3 AC 2、Story 41.6） | `grain_key` は拒む。`period_col` は、線を 0.8 に置くと拒めない | 気づかない |
| W3 | 1文で言える | 近さの線に根拠が無い。試すと、`denominator_note` のような後から足しうるキーが `denominator_count` に近いと読まれた（difflib の比で約 0.85） | 規則が無い |

- 差がつく基準: W2 と W3。
- 感度: W2 の重みを高にすると C になる。ただし C の線は、拒みたい綴りと通したいキーを分けられなかった。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| A | 綴りを間違えた宣言が、確かめられないまま結論まで進む | 点検の節が「確かめられなかった」と出す。宣言を分析ノートと任せる前の確認に出す Story 41.11 で、読まれた宣言が並ぶ。足りなければ、読まないキーを並べることを 41.11 が足す |
| A | 保存済みの分析設計が、足すキーと同じ名前のキーを別の形（文）で持っていると、読めなくなる | 検証の失敗の文がキーの名前を言う。名前は今回初めて文書に書くもので、持っている見込みは低い |
| B | plugin を上げた後に、保存済みの分析設計が読めなくなる | なし |
| C | 正しいキーを拒む。近いが線より遠い綴りは通す | なし |

### 3. 集約の種類の、機械で読める値の一覧

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 保存済みの分析設計の `aggregation` がそのまま読め、digest が変わらない | Must | - | - | 課題1 |
| W1 | 層 E が、分析設計と verdict の集約の種類を照らせる | Want | 解決 | 高（人間。DesignDoc の層 E の行） | 課題4 |
| W2 | 一覧にある種類は、どれも材料から計算し直せる | Want | 解決 | 高（Claude の推測） | US-5 AC 2 |

- 案A: `Metric.aggregation` は文字のままにし、一覧（`ratio`・`mean`・`sum`・`count`）と同じ文字のときだけ機械が読む。verdict の材料は一覧の値だけを受ける。
- 案B: `Metric.aggregation` を一覧の列挙にする。
- 案C: 分析設計の指標に、機械で読む欄を別に足す。
- 何もしない: 一覧を決めない。

| Must | A | B | C | 何もしない |
|---|---|---|---|---|
| M1 | 満たす | 満たさない。一覧に無い文字を持つ保存済みの分析設計が読めなくなる | 満たす | 満たす |

| Want | A | C | 何もしない |
|---|---|---|---|
| W1 | 照らせる。一覧に無い文字は、照らせなかったと記録する | 照らせる。ただし同じことを書く欄が2つになり、食い違いうる | 照らせない |
| W2 | 4つとも、分子・分母・合計・件数から計算し直せる。中央値や回帰の係数は一覧に入れない | 同じ | — |

- 差がつく基準: W1 のうち、欄が1つで済むか。
- 感度: どの重みを動かしても A のまま。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| A | 保存済みの分析設計が `mean` と書いていて、実際は比の平均でない計算だったとき、材料を書いた verdict が破れになる | 意図した破れである。材料を書かない verdict は照らさない |
| A | 大文字や空白の違う文字（`Mean`）は照らされない | `/analysis-design` の文書が、4つの値をそのまま書くと言う |
| B | 保存済みの分析設計が読めなくなる | なし |
| C | 2つの欄が食い違う | なし |

## Decision

1は案A、2は案A、3は案A を採る。決め手は、1が W1 と W2、2が W3、3が M1 である。

1. データの範囲（`DataScope`）は、不変条件の宣言を次の任意のキーで持つ。
   - `grain_keys`: 粒度のキーの列の名前。空でない文字の並びで、同じ名前を2度書かない。
   - `denominator_count`: 分母の期待件数（`expected`、0以上の整数）と許容幅（`tolerance`、期待件数に対する割合で0以上1以下）。両方とも書く。
   - `period_column`・`period_start`・`period_end`: 日付の列と、期間の始めと終わりの日付。始めか終わりを書くなら列も書き、列を書くなら始めか終わりの少なくとも片方を書く。始めは終わりより後にならない。始めの日と終わりの日は期間に入る。
   - `ranges`: 列の名前から値域（`min`・`max`。少なくとも片方）への対応。書かなかった端は dump に出さない。
   - `max_dropped_share`: 落としてよい行の割合の上限。0以上1以下。
2. 省いたキーは dump に出ず、digest に入らない。`fields_digest` は変えない。明示の `null` も、省いたのと同じに読む。
   宣言のキーの名前は `DECLARED_KEYS`（`src/insight_blueprint/models/design.py`）に1つだけ置く。
3. 宣言のキーは型で検証し、合わない値は保存の前に拒む。知らないキーは今までどおり残す。文で書く `period` も今までどおり受ける。
4. 範囲を変えた印の規則（ADR-0095 の 3）で、数え方のキーに `grain_keys` と `denominator_count` を足す。
   `data_fit` のほかの観点でこの2つを直しても印は付かず、`data_fit` の観点で直せば付く。期間・値域・落としてよい割合のキーの直しは、どの観点でも印が付く。
5. 層 E が計算し直せる集約の種類は `ratio`（分子 ÷ 分母）・`mean`（合計 ÷ 件数）・`sum`（合計）・`count`（件数）の4つである（`Aggregation`）。
   分析設計の `Metric.aggregation` は自由な文字のままで、この4つのどれかと同じ文字のときだけ、verdict の材料の種類と照らす。
6. 値の材料（`MetricMaterial`）は、verdict の指標と群の行が `material` に任意で持つ。集約の種類と、その種類に要る数（`ratio` は `numerator` と `denominator`、`mean` は `total` と `count`、`sum` は `total`、`count` は `count`）を持つ。
7. `design_io update` と `design_io self-check` は、変更の `data_scope` が渡さなかった宣言のキー（`DECLARED_KEYS`）を、今の値のまま残す（`skills/_shared/design_io.py::_keeping_the_declaration`）。
   宣言のキーを消すときは `null` で渡す。宣言のキー以外（3つの文、機械が読まないキー）は、今までどおり渡した値で置き換える。
   Epic 41 のゲートで改めた（2026-12-18 Eiji が PM セッションで承認）。改める前は `data_scope` を丸ごと置き換え、3つの文だけを渡すと宣言が消えた。

## Consequences

### Positive

- plugin を上げても、保存済みの計算の点検と事前確認は「済んだ」のまま読める。
- 型の違う宣言は、`design_io create`・`update`・`self-check` と検証 hook が、保存の前に拒む。
- digest を出す所と dump を読む所が、同じ1つの形を見る。

### Negative

- 綴りを間違えた宣言のキーは拒まない。宣言は無いものとして読まれ、その不変条件は確かめられないと記録される。
- 保存済みの分析設計が、足したキーと同じ名前のキーを別の形で持っていると、読めなくなる。
- `Metric.aggregation` の綴りの揺れ（大文字、空白、`average`）は照らされない。
- 中央値、分位点、回帰の係数のように材料で書けない指標は、層 E の外に残る。
- 保存済みの分析設計が、足したキーに明示の `null` を書いていると（`period_start: null` など）、digest が変わる。足す前は知らないキーの `null` が hash に入っていて、今は落ちるためである。変更前と変更後のコードで比べて確かめた。キーを書いていない分析設計（US-3 AC 4）には当たらない。
- 宣言のキーは、`null` で渡さない限り消えない（7）。宣言を消したいエージェントが、キーを省くだけで消えたと思うと、宣言は残る。分析ノートの手法の節に残った宣言が出るので、読めば気づける。
  機械が読まないキー（綴りの違うキー、文で書いた `period`）は今も丸ごと置き換えなので、3つの文だけを渡すと消える。直しの記録には残る。
  改める前（Story 41.2 のレビューが見つけた、3つの文だけを渡すと宣言が消え、`grain_keys` と `denominator_count` だけを宣言した分析設計では範囲を変えた印も付かない形）は、7 で塞いだ。
- 日付の欄は、整数の unix 時刻（`1743465600`）も日付として受ける。pydantic の日付の読み方による。YAML で書く形では起きにくいので、拒まない。
- 分析者に見せる言葉で、宣言のキーの直しを呼ぶ語（`precheck_words.py` の `_CHANGE_LABELS`）は、この決定では足さない。Story 41.11 が足すまで、キーの名前がそのまま出る。

## Alternatives considered

- **宣言を `data_scope` の下の1つのキー（`invariants`）にまとめる** — DesignDoc の Domain Model は平らなキーで承認された。まとめると、範囲を変えた印がキーごとに付け分けられない（直しの記録は1段だけをキーに分ける）。
- **許容幅を件数（絶対値）で書く** — 期待件数の桁によって意味が変わる。割合の1通りにした。両方を受けることは、使う人が出てから足す。

## Related

- Epic: #462、[docs/design/epic-41-check-notebook-invariants.md](../design/epic-41-check-notebook-invariants.md)（US-3 AC 3〜5、US-5 AC 1）
- Stories: #465（41.2）。読む側は #466（41.3、層 C）、#468（41.5、層 E）、#474（41.11、宣言を出す）
- [ADR-0066](0066-a-design-may-state-its-population-grain-and-denominator.md)（データの範囲。文の3つは変えない）
- [ADR-0095](0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md)（3 の数え方のキーに2つ足す）
- [ADR-0013](0013-verdict-metric-optional-items.md)（verdict の任意の項目に材料を足す）
- [ADR-0070](0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)（digest で点検が済んだかを読む）
