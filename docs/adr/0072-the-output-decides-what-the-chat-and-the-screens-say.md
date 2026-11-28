# ADR-0072: チャットと画面が同じことを言うときは、命令の出力が決め、SKILL はそれを出す

## Status

Accepted

## Context

Epic 36（[#302](https://github.com/etoyama/insight-blueprint-skills/issues/302)）の計算の点検で、同じ形の食い違いが3回出た。
どれも、チャットに出す文や条件を SKILL の文が決め、画面に出す文や条件をコードが決めていたことが根だった。
Epic 36 の DesignDoc の Decisions と、振り返り（#302 のコメント、2026-11-29）で確かめた。

- ゲートの B: 点検の1行の言葉を、SKILL が項目の言葉の表から組み立てていた。画面の言葉とずれる余地があった。`design_io checked` の出力に `line` と `label` を入れ、チャットはそれをそのまま出すようにした。
- ゲートの A: 点検が済んだかの判定は notebook のコードを見ていなかった。SKILL の「`checked` が何であれ点検し直す」という文がその穴を塞いでいた。記録が notebook の digest も覚えるようにし、SKILL の文を消した。
- 実データの段の findings 7: 終わった分析設計の点検の行を、チャットは SKILL の「`checked` が真のときだけ見せる」に従って出さず、画面はコードの判定で「まだ済んでいない」と出していた。`CheckReading.ended` を足し、出力の `line` を null にした。

Story の確かめでは、どれも見つからなかった。SKILL の文とコードは別の Story が書き、それぞれのテストは自分の側だけを見ていたからである。
Epic 34 と Epic 35 の振り返りでも、Story をまたぐ食い違いがゲートで見つかっている。

## Problem

- 課題1: 同じ点検について、チャットと画面が違うことを言う。分析者は、どちらを信じればよいか分からない。
- 課題2: 片方だけを直すと、もう片方は古いまま残る。Story の確かめでは見つからない。

扱わない範囲: チャットにだけ出すもの（問いの文、推奨の理由）。画面にだけ出すもの（表の並び、リンク）。

## Decision Analysis

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | チャットと画面が同じことを言うとき、言うかどうかと何を言うかを決める所が1つである | Must | - | - | 課題1 |
| W1 | 片方だけを直したときに、テストが落ちる | Want | 解決 | 高（人間。束 B を採った） | 課題2 |
| W2 | SKILL の文が短くなる | Want | 解決 | 低（Claude の推測） | - |

| Must | A. 命令の出力（`design_io` / `tree_io` の JSON）が決め、SKILL はそれを出す | B. SKILL の文が決め、コードはその文の表を読む | 何もしない |
|---|---|---|---|
| M1 | 満たす | 満たす | 満たさない（Epic 36 で3回食い違った） |

| Want | A | B |
|---|---|---|
| W1 | 画面のテストと出力のテストが同じ関数を通る。SKILL の構造テストは、SKILL が自分で条件を足していないことを見る | SKILL の文をコードが読む仕組みが要り、今のコードの形から遠い |
| W2 | 条件の文が消える（Epic 36 では3か所） | 変わらない |

- 差がつく基準: W1。
- 感度: SKILL がコードを呼べないホストを考えるなら、B の方が強い。いまの plugin は、どの経路でも `design_io` を呼ぶ。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| A | SKILL が、出力に無い条件をまた足す | 構造テストで、出し分けの条件を出力の値（`line` が null か）だけで書いているかを見る |
| A | 出力の形を変えると、SKILL と画面の両方が変わる | 出力の鍵は増やすだけにし、意味を変えるときは ADR を書く |

## Decision

A を採る。

- チャットと画面（分析ノート、論点ツリーの HTML、レポート）が同じことを言うときは、言うかどうかと何を言うかを、命令の出力が決める。画面も同じ関数でその値を作る。
- SKILL は、出力の値をそのまま出す。出すかどうかも、出力の値（null か、空か）だけで決める。SKILL の文に、出力に無い条件を足さない。
- 計算の点検では、`design_io checked` / `check` の `line`・`label`・`differences` がそれに当たる。`/analysis-reflection` の Step 2 は、`line` が null なら点検の行を出さない。
- 構造テスト（`tests/skills/test_computation_check_structure.py`）が、Step 2 が `line` で出し分け、`checked` で出し分けないことを見る。

人間が束 B として採った（Epic 36 の振り返り、2026-11-29）。決め手は M1 と W1。

## Consequences

### Positive

- チャットと画面が、1つの点検を1つの言い方で言う。
- 片方の条件を変えると、出力のテストと画面のテストが一緒に動く。

### Negative

- いまの構造テストが見るのは、計算の点検の行だけである。ほかにチャットと画面が同じことを言う所（変わったことの表の言葉など）は、出てきたときに同じ形で足す。
- 出力の鍵が増える。

## Alternatives considered

- **ゲートのレビューで毎回見る** — Epic 34〜36 の3回とも、ゲートで見つけてから直している。ゲートより前に止める仕組みにならない。

## Related

- Epic: [docs/design/epic-36-before-the-analyst-answers.md](../design/epic-36-before-the-analyst-answers.md)（Decision `real-data-an-ended-design-has-no-check-to-wait-for`）
- [ADR-0070](0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)（点検の担い手と保証の置き場）
- [ADR-0055](0055-the-root-question-is-shown-as-the-subject.md)（分析者に見せる言葉を1か所に置く）
