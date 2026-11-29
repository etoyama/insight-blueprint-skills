# ADR-0073: 検査を通った答えの下書きは、書く前に分析者に見せてよい

## Status

Accepted（[ADR-0025](0025-cited-answers-checked-after-writing.md) の「違反が0件になるまで分析者に答えを届けない」の読み方を定める）

## Context

Epic 37（[#325](https://github.com/etoyama/insight-blueprint-skills/issues/325)、[DesignDoc](../design/epic-37-check-the-draft-before-asking.md)）の初版で決めた。
テーマの振り返りは答えの文を論点ツリーに書いてから、ツリーの検査を通して分析者に見せる。
Epic 36 の実データで使う段（findings 5・6）で、振り返りを回したエージェントは `.insight` を一時ディレクトリに写し、
写しに `tree_io answer` と `tree_check` を通してから、変わる文を前と後で並べて分析者に見せた。分かりやすかったが、手順に無い工夫だった
（[#315](https://github.com/etoyama/insight-blueprint-skills/issues/315)）。

比べる前提にした事実。

- ADR-0025 の Decision の文は「skill は、違反が0件になるまで分析者に答えを届けない」である。書いた後でなければ見せない、とは書いていない（ADR を読んだ）。
  題の「書いた後に検査する」は検査の時点を言う。当時は、書く前に検査する道が無かった。
- `skills/analysis-reflection/references/theme-reflection.md` の 195 行目と、Epic 36 の Decision `story-36-6-…` は、
  ADR-0025 を「分析者は下書きの文を見ない」と読んでいる。`story-36-6` はこの読みで、「弱めた文の案を書く前に見せる」を落とした。
- 合成の論点ツリー（`tests/_wide_tree.py`）で、`answer` から保存だけを外して試した。正しい下書きは違反 0 件、記録に無い数を足した下書きは
  `number-not-cited` が 1 件で、論点ツリーのファイルの digest は変わらなかった。
- 同じ論点ツリーで、書いた後に1文だけ直すと、振り返りの回は 2 から 3 になった。

## Problem

- 課題1: 分析者が答えの文を初めて読むのは、書いた後である。1文でも直すと振り返りの回が増え、言い直しが結果の変化と同じ形で残る。
- 課題2: 書く前に見せたいエージェントの動きが割れる。写しを作って検査する、検査せずに見せる、書いてから見せる、の3つである。
- 課題3: ADR-0025 の読みが2つある。どちらかに定めないと、手順が書けない。

扱わない範囲: 止まる回数（[ADR-0074](0074-the-draft-is-shown-in-the-one-question-before-writing.md)）。
検査の置き場（[ADR-0075](0075-answer-dry-run-checks-without-writing-and-gives-what-is-shown.md)）。数を含まない言い過ぎ。

## Decision Analysis

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 分析者に届く答えの文は、ツリーの検査を通っている | Must | - | - | ADR-0025 の Decision、課題3 |
| M2 | 書いた答えは書き換えない（振り返りの回は足すだけ） | Must | - | - | [epic-18](../design/epic-18-question-tree.md)、検証 hook |
| W1 | 言い直しで振り返りの回が増えない | Want | 解決 | 高（人間。Epic の目的） | 課題1 |
| W2 | エージェントによって動きが割れない | Want | 解決 | 高（人間。#315） | 課題2 |
| W3 | 手順とコードの変更が少ない | Want | 費用 | 中（Claude の推測） | - |

- 案A: 見せないのは検査を通る前の文だけにする。検査を通った下書きは書く前に見せてよい。
- 案B: 下書きは見せないままにし、書いた直後の言い直しを、同じ回に上書きできるようにする。
- 何もしない。

| Must | 案A | 案B | 何もしない |
|---|---|---|---|
| M1 | 満たす（書くときと同じ検査を通ったものだけを見せる） | 満たす | 満たす |
| M2 | 満たす | 満たさない（書いた回を書き換える） | 満たす |

| Want | 案A | 何もしない |
|---|---|---|
| W1 | 直しが書く前に済むので、回は増えない | 直すたびに1つ増える |
| W2 | 道が1本になる | 3つに割れたまま |
| W3 | ADR 1本、Step T3〜T5 の書き直し、`tree_io` に検査だけの道 | 無い |

- 差がつく基準: W1 と W2。
- 感度: どの重みを動かしても変わらない。案B は Must で落ちる。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| 案A | 見せた文と書く文がずれる | 検査した入力と同じファイルを書く。書くときも `tree_io answer` が検査する（ADR-0075） |
| 案A | エージェントが検査の前の文を見せる | 見せる文は検査の命令の出力からだけ取る。違反があれば、出力は文を持たない（ADR-0075） |
| 案B | 書いた答えが書き換わり、検証 hook と答えの変化の前提が崩れる | 抑えにくい |
| 何もしない | 回の水増しと、動きの割れが残る | 無い |

## Decision

案A を採る（人間の判断、2026-11-29）。決め手は W1 と W2 である。

1. 分析者に見せないのは、ツリーの検査を通っていない答えの文である。書いたかどうかでは分けない。
2. 答えの下書き（まだ論点ツリーに書いていない答えの文）は、書くときと同じ検査を通って違反が0件なら、書く前に分析者に見せてよい。
3. 書くときにも今までどおり検査する。書く前の検査は書くときの検査の代わりにならない。
4. 書いた後の検査（`tree_check`、Step T4）は変えない。前の回の答えが記録と合わなくなったことを見つける。
5. `tree_io changes --with-answers` の出力の文は検査の前なので、今までどおり見せない。
6. ADR-0025 の引用と検査の決まり（文は出来事を引用する、数は引用先の本文にある）は変えない。

## Consequences

### Positive

- 言い直しは書く前に済む。振り返りの回は答えを書いた1回だけ増える。
- 「弱めた文は書いた後の Step T5 で確かめる」（Epic 36 の `story-36-6`）の理由のうち、下書きを見せないことは当たらなくなる。
- 書く前に文を見せたいエージェントの道が1本になる。

### Negative

- 分析者が Step T5 で読んでから直すと、今までどおり回が増える。書く前に見た文なので、頻度は下がる見込みである（未確認）。
- 検査が見るのは数と引用だけである。数を含まない言い過ぎは下書きでも通る（ADR-0025 の Negative のまま）。
- 閉じた Epic 36 の DesignDoc は「分析者は下書きの文を見ない」と書いたまま残る。追記しない（[ADR-0009](0009-adopt-repo-template-flow.md)）。

## Alternatives considered

- **書いた後の言い直しを、表示の側で前の回とまとめる** — 回は増えたままで、まとめるかの見分け（言い直しか、結果の変化か）を記録が持たない。

## Related

- Epic: [#325](https://github.com/etoyama/insight-blueprint-skills/issues/325)、[docs/design/epic-37-check-the-draft-before-asking.md](../design/epic-37-check-the-draft-before-asking.md)（US-1）
- Issues: [#315](https://github.com/etoyama/insight-blueprint-skills/issues/315)
- [ADR-0025](0025-cited-answers-checked-after-writing.md)、[ADR-0068](0068-an-answer-statement-may-be-the-analysts-view.md)、[ADR-0069](0069-evidence-is-recommended-and-results-shown-before-are-folded.md)
