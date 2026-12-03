# ADR-0082: 今ある問いは、その問いを書き換える Epic で形を揃える

## Status

Accepted

## Context

[ADR-0077](0077-a-question-to-the-analyst-says-first-what-it-decides.md) の Decision 4 は「今ある問いは、次の Epic でこの形に揃える」である。
次の Epic は Epic 38（[#349](https://github.com/etoyama/insight-blueprint-skills/issues/349)）になった。初版の判断1で、その範囲を決めた。

確かめた事実。

- 分析者に聞く所を `grep` で数えた（雛形でない行も含む上限）。`analysis-reflection` と `handover.md` に約 28 行、ほかの skill の 12 ファイルに約 49 行あった。
- ADR-0077 の形になっている問いは、`theme-answers.md` の2か所だけだった。それを見る構造テストは無かった。
- Epic 38 はテーマの振り返りの問い（終え方、見立て、書く前、次の決定）を書き換える。
- Epic のゲート（人間が実物を読む段、実データで使う段）が届くのは、テーマの振り返りの道だけである。

## Problem

- 課題1: Epic 38 が書き換える問いを、後の Epic でもう一度書き換えたくない。
- 課題2: ほかの skill の問いは、強さの画面と関係が無い。全部入れると Epic が膨らみ、ゲートで確かめられない問いを一緒に出すことになる。
- 課題3: ADR-0077 の Decision 4 を文字どおりに読むと、Epic 38 で全部揃える。

扱わない範囲: 問いの形そのもの（ADR-0077 の 1〜3 のまま）。

## Decision Analysis

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | Epic が書き換える問いと手順を、後の Epic でもう一度書き換えない | Must | - | - | 課題1 |
| W1 | 画面が早く実物になり、人間が読める | Want | 解決 | 高（人間） | #349 |
| W2 | ADR-0077 と食い違う問いが残る期間が短い | Want | 解決 | 中（Claude の推測） | 課題3 |
| W3 | Epic の大きさ（Story の数、ゲートで確かめきれない所） | Want | 費用 | 高（Claude の推測。人間は B を選んだ） | 課題2 |

| Must | A: 全 skill をこの Epic で揃える | B: この Epic が書き換える問いだけ揃える | C: 揃えない | 何もしない |
|---|---|---|---|---|
| M1 | 満たす | 満たす | 満たさない | 満たさない |

| Want | A | B |
|---|---|---|
| W1 | 画面を読む段までの距離は B と同じ | 同じ |
| W2 | この Epic で全部揃う | ほかの skill の約 49 行は、それぞれを書き換える Epic まで残る |
| W3 | 12 ファイルの書き換えが乗る。実データの段で通らない問いを、合成だけで確かめる | Story が1〜2本減る。ゲートで確かめる道が、実データの届く道と揃う |

- 差がつく基準: W2 と W3。
- 感度: W2 を高く見るなら A。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| A | 画面が出来てから、関係ない skill の書き換えでリリースが延びる | 最後の波に置く |
| B | 次の Epic が来ず、食い違う問いが残り続ける | #342 を閉じず、残りの範囲を書き直す。構造テストが、一覧に無いファイルを数で出す |
| B | 構造テストを2回いじる | 判定は共通の helper に置き、後の Epic は一覧に足すだけにする |

## Decision

B を採る（人間の判断、2026-12-01）。決め手は W3 である。ADR-0077 の Decision 4 を、次のように決め直す。

1. 今ある問いは、その問いを書き換える Epic で ADR-0077 の形に揃える。1つの Epic で全部は揃えない。
2. Epic 38 が揃えるのは、`skills/analysis-reflection/` の全部、`skills/analysis-auto/references/handover.md`、
   `skills/analysis-auto/SKILL.md` のゲートの表である。
3. 構造テストは揃えたファイルの一覧を1か所に持つ。一覧に無い skill のファイルの数を出す。後の Epic は一覧に足す。
4. 問いを新しく足すか直すときは、どの skill でも、ADR-0077 の形で書く（ADR-0077 の 4 の後半は保つ）。
5. ほかの skill の問いは [#342](https://github.com/etoyama/insight-blueprint-skills/issues/342) に残す。

## Consequences

### Positive

- Epic 38 のゲートで確かめられる問いだけを、この Epic で直す。
- どのファイルが揃っているかを、構造テストの一覧で読める。

### Negative

- ほかの skill の問いは ADR-0077 と食い違ったまま残る。書き換える Epic が来ない skill では、残り続ける。
- 一覧は手で足す。足し忘れると、揃えたファイルが守られない。

## Alternatives considered

- **期限を決めて全部揃える** — 期限を守る仕組みが無い。問いを書き換えるときに揃える方が、同じ問いを2回いじらない。

## Related

- Epic: [docs/design/epic-38-choose-the-strength-on-one-screen.md](../design/epic-38-choose-the-strength-on-one-screen.md)（#349）
- Stories: 38.10
- 改める: ADR-0077 の Decision 4
- 関係: #342
