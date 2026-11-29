# ADR-0076: `contradicts` の分析結果は、論点の答えへの向きで引く種類を決める

## Status

Accepted

## Context

Epic 37（[#325](https://github.com/etoyama/insight-blueprint-skills/issues/325)、[DesignDoc](../design/epic-37-check-the-draft-before-asking.md)）の初版で決めた。
テーマの振り返りの Step T2 には「`direction: contradicts` の `evidence` で、論点に関わるものは、注意すべきこと（`weakening`）の文で引用し、外さない」
という決まりがある。Epic 18 からの決まりで、ADR は無い。

Epic 36 の実データで使う段（findings 4、[#314](https://github.com/etoyama/insight-blueprint-skills/issues/314)）で、食い違いが出た。
ある分析設計の結果2件が `contradicts` を持っていた。逆らう相手はその分析設計の検証仮説だった。
主題と上の論点の答えは、この2件を これまでわかっていること（`claim`）の根拠として引いていて、結果は答えの言い分を支えていた。
決まりどおりに注意すべきことへ移すと、答えの意味が逆になる。エージェントは食い違いに気づき、移さずに残すことを勧めた。

比べる前提にした事実（`skills/analysis-reflection/references/theme-reflection.md` を読んだ）。

- `direction` は journal の `evidence` の `metadata.direction` で、その分析設計の検証仮説への向きである。論点の答えへの向きは記録に無い。
- Step T2 は前の答えから残す文を変えてよい場合に「`contradicts` の出来事を `weakening` の外で引用している」を挙げている。
  新しい結果が無くても、前の答えの文が動く。
- この決まりで引用する `contradicts` の出来事は、分析者が確かめる前でも上の論点の下書きに入る（[ADR-0069](0069-evidence-is-recommended-and-results-shown-before-are-folded.md) の例外）。
- Epic 37 では変わる文を書く前に前と後で並べる（[ADR-0074](0074-the-draft-is-shown-in-the-one-question-before-writing.md)）。置き方は書く前に分析者の目に入る。

## Problem

- 課題1: 決まりが検証仮説への向きと、論点の答えへの向きを同じものとして扱う。検証仮説が否定されて論点の答えを支える分析では、
  決まりどおりに移すと答えの意味が逆になる。毎回同じ食い違いが出る。
- 課題2: 決まりの狙いは答えに都合の悪い結果を黙って落とさないことである。直し方によっては、この狙いが弱まる。

扱わない範囲: 論点の答えへの向きを記録に持つこと。`direction` の値の決め方（[ADR-0050](0050-exploration-keeps-values-and-confirmation-fixes-its-criterion.md)）。

## Decision Analysis

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 決まりが、答えの意味を逆にしない | Must | - | - | 課題1 |
| M2 | 論点に関わる `contradicts` の結果を、引用から黙って落とさない | Must | - | - | 課題2、Step T2 の今の決まり |
| W1 | 置き方に、分析者が書く前に気づける | Want | 解決 | 高（Claude の推測） | 課題1、ADR-0074 |
| W2 | 記録の型を変えない | Want | 費用 | 中（Claude の推測） | - |

- 案A: 引用は今までどおり外さない。どの種類の文で引くかは、論点の答えへの向きでエージェントが決める。注意すべきこと以外で引く文は、
  下書きの並びで、検証仮説には逆らう結果だと言葉で示す。前の答えから残す文はこの理由では動かさない。
- 案B: 決まりを残し、論点の答えへの向きを記録（論点と分析設計の結び目）に持たせて、向きが逆の結果だけを注意すべきことで引く。
- 何もしない。

| Must | 案A | 案B | 何もしない |
|---|---|---|---|
| M1 | 満たす | 満たす | 満たさない（findings 4） |
| M2 | 満たす（引用する決まりは残す） | 満たす | 満たす |

| Want | 案A | 案B |
|---|---|---|
| W1 | 下書きの並びに言葉が出るので、分析者が置き方に異を唱えられる | 向きは記録で決まり、分析者は記録を作るときに決める |
| W2 | 変えない | 論点ツリーの型と、結ぶ命令と、検査が変わる。前の論点ツリーには向きが無い |

- 差がつく基準: W2。
- 感度: エージェントの置き方が実データで何度も外れるなら、案B を考え直す。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| 案A | エージェントが、答えに逆らう結果を これまでわかっていること に置く | 下書きの並びで言葉を添え、分析者が書く前に見る。構造テストは、言葉を添える決まりが手順に在ることを見る |
| 案B | 向きを書く手間が増え、書き忘れた結び目は今の決まりに落ちる | 抑えにくい |
| 何もしない | 同じ形の分析のたびに、エージェントが決まりを破るか、答えの意味を逆にする | 無い |

## Decision

案A を採る（Claude の推奨を、人間が初版の承認で採った。2026-11-29）。決め手は W2 である。

1. `direction` は、分析設計の検証仮説への向きである。論点の答えへの向きは、エージェントが、その結果が論点の答えの言い分を支えるか逆らうかで決める。
2. 論点に関わる `contradicts` の分析結果は、今までどおり引用から外さない。分析者が確かめる前でも下書きに入る例外（ADR-0069）も、今までどおりである。
3. 論点の答えに逆らう結果は、注意すべきこと（`weakening`）の文で引く。論点の答えを支える結果は、これまでわかっていること（`claim`）の文で引いてよい。
4. `contradicts` の結果を注意すべきこと以外で引く文は、下書きの並びで、分析設計の検証仮説には逆らう結果を引いていると言葉で示す。
   分析者は書く前に置き方を直せる。
5. 前の答えから残す文は、`contradicts` の結果を注意すべきことの外で引いているという理由だけでは、種類も本文も変えない。
   Step T2 の「残す文を変えてよい場合」から、この場合を外す。

## Consequences

### Positive

- 検証仮説が否定されて論点の答えを支える分析で、答えの文の意味が逆にならない。
- 置き方は下書きの並びで見えるので、エージェントの判断を分析者が確かめられる。
- 記録の型を変えないので、前の論点ツリーにもそのまま効く。

### Negative

- 論点の答えへの向きはモデルの判断である。外れても、検査は止めない。分析者が下書きを読んで気づくのに頼る。
- 向きは記録に残らない。後の回のエージェントは同じ結果の置き方をもう一度判断する。前の答えから残す文は動かさないので、置き方が回ごとに揺れることは抑えられる。
- 前の答えにすでに在る、答えに逆らうのに これまでわかっていること で引かれた文は、この決まりでは見つからない。
  言い過ぎに見える文の問い（ADR-0069 の 5）で挙がるのに頼る。

## Alternatives considered

- **`contradicts` を引用する決まりごと外す** — 答えに都合の悪い結果を落とせるようになる（M2 に反する）。

## Related

- Epic: [#325](https://github.com/etoyama/insight-blueprint-skills/issues/325)、[docs/design/epic-37-check-the-draft-before-asking.md](../design/epic-37-check-the-draft-before-asking.md)（US-4）
- Issues: [#314](https://github.com/etoyama/insight-blueprint-skills/issues/314)
- [ADR-0025](0025-cited-answers-checked-after-writing.md)、[ADR-0069](0069-evidence-is-recommended-and-results-shown-before-are-folded.md)、[ADR-0074](0074-the-draft-is-shown-in-the-one-question-before-writing.md)
