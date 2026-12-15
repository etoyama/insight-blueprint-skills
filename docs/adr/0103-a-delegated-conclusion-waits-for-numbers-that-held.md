# ADR-0103: 任された結論は、数の確かめに食い違いが残る分析には書かず、「まだ使わない」にする

## Status

Accepted

## Context

Epic 41（[#462](https://github.com/etoyama/insight-blueprint-skills/issues/462)、[DesignDoc](../design/epic-41-check-notebook-invariants.md)）の
Story 41.9（[#472](https://github.com/etoyama/insight-blueprint-skills/issues/472)）で決めた。

[ADR-0089](0089-a-delegated-analysis-with-a-flagged-result-is-not-used-yet.md) の 2 は、結果のレビューで分母・粒度・主指標に触れる指摘が出た分析に、
任された判断で結論を書かず、対話エージェントが「まだ使わない」の印を書くと決めた。Epic 41 は、notebook の実行ごとに数の不変条件を機械で確かめ、
計算の点検に項目 `invariants`（見せる言葉は「数の確かめ」）を足した（Story 41.6）。US-2 AC 6 は、任せた実行で破れが残る分析に任された結論を書けず、
結論を書く命令が拒むことを求める。この ADR は ADR-0089 の 2 を、数の確かめの食い違いに広げる。

比較の土台にした事実（`epic/462-check-notebook-invariants` の 05ec82e を読んで確かめた）。

- 点検の項目 `invariants` は `skills/_shared/check_invariants.py::invariants_item` が、実行の記録（`RunLog`）と、最新の実行が今のファイルを指すか（`RunLog.is_current`）から決める。
  上から、記録が無いか今のファイルを指さない、破れが残る・宣言した層 C の結果が無い・`standing` が `outside`・`unexplained`・`primary_moved`、締めの呼び出しが無い、の順に読む。
- 任された結論は `design_io conclude-delegated` だけが書き、書く前に `skills/_shared/tree_delegation.py::require_conclusion_mark` を通る。
  `require_conclusion_mark` は、結果のレビューが通ったか、判断より新しい結果が無いかだけを見ていた。
- 実行の命令の出力の `stop_fixing` と `fixable_by` は記録に無い（ADR-0102 の 3）。点検は記録だけを読む。
- 実行の命令は、journal の `reflect` の出来事が最新の実行より後にあれば、次の実行を「分析者が答えた後」と読み、直す前の実行を引き継がない（ADR-0102 の 7）。
  まとめて任せた実行で「計算し直させる」と答えた分析を渡し直す手順（`skills/analysis-auto/references/handover.md` の item 8、`delegation.md` の「How an analysis ends」）は、
  答えを `reflect` として書いていなかった。
- `design_io journal-append` は、振り返りを待つ分析（`awaiting_reflection`）にも出来事を書ける（`models/analysis_stage.py::RECORDS_FROM`）。

## Problem

- 課題1: 数の確かめに食い違いが残る分析に、任された結論が書ける。分析者は、戻ったときに破れの残る結果の上の結論を読む。
- 課題2: 何を「破れが残る」と読むかを、点検と結論を拒む所の2か所に書くと、片方だけが変わったときに、点検が食い違いと言う分析に結論が書ける（またはその逆）。
- 課題3: 「まだ使わない」の理由をエージェントが自分の言葉で書くと、破れた不変条件の名前と観測した数が抜けるか、言い換わる。
- 課題4: 「計算し直させる」と答えた分析を `reflect` を書かずに渡し直すと、次の実行が直す前の実行を引き継ぎ、`stop_fixing` が残るので実行エージェントは何も直せず、同じ食い違いがもう一度出る。

扱わない範囲: 計算の点検のほかの項目（指標、図など）の食い違いで任された結論を拒むこと。層 D の走らせ直し（Story 41.10）。

## Decision Analysis

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 数の確かめに食い違いが残る分析に、任された結論を書けない | Must | - | - | US-2 AC 6、課題1 |
| M2 | 拒む読みと点検の読みが食い違わない | Must | - | - | 課題2、ブリーフ（同じ判定を2か所に書かない） |
| W1 | 「まだ使わない」の理由が、点検が出す文と同じ | Want | 解決 | 高（PM、ブリーフ） | 課題3 |
| W2 | 任された判断で、直る見込みの無い計算し直しを繰り返さない | Want | 解決 | 中（Claude の推測） | 課題4、ADR-0064 |
| W3 | 足すコードが少ない | Want | 費用 | 中（Claude の推測） | YAGNI |

結論を拒む読みの案。

| Must | A: 拒む所が今のファイルで `invariants_item` を呼ぶ | B: 拒む所が `RunLog.standing()` と `broken()` を自分で読む | C: 点検の記録（`_check.yaml`）の項目を読む |
|---|---|---|---|
| M1 | 満たす | 満たす | 点検が古いと読めない（記録が今のファイルを指さなければ、点検が無いのと同じ） |
| M2 | 満たす（同じ関数） | 満たさない（読みの順を2か所に書く） | 満たす |

| Want | A | C |
|---|---|---|
| W1 | 項目の `note` をそのまま理由にできる | 同じ |
| W3 | `design_check.invariants_now` の1関数と、拒む所の1関数 | 点検が済んでいないときの扱いが別に要る |

任された判断で数の確かめの食い違いをどう終えるかの案。

| Want | D: 必ず「まだ使わない」 | E: 「計算し直させる」も選べる（ほかの食い違いと同じ） |
|---|---|---|
| W2 | 繰り返さない。直してよい種類（F1〜F3）は実行エージェントが既に直し、残りは分析設計の宣言を直すか、直してよい種類の外の書き換えで、どちらも分析者の判断（ADR-0064、ADR-0102） | 層 C の破れは計算し直しても同じく破れる（点検の文がそう言う）。判断を書くたびに計算し直しを選べる |

- 差がつく基準: M2（A と B）、W2（D と E）。
- 感度: W2 の重みが低く、実行エージェントが外の書き換えで直せる破れが多いと分かれば、E のほうが分析者が戻る前に済む分析が増える。実データで使う段で見る。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| A | 結論を書くたびに実行の記録の全体を読む（10件で約 230ms、41.6 の計測） | 書くのは分析1つに1回で、待つ人がいない |
| D | 外の書き換えで直る分析も、分析者が戻るまで使われない | 「まだ使わない」は巡回を止めない（ADR-0080 の 5）。戻ったときに分析者が「計算し直させる」を選べる |

## Decision

A と D を採る。決め手は M2 と W2 である。

1. `design_io conclude-delegated` は、点検の項目 `invariants` が今のファイルで食い違い（`differs`）になる分析を拒む。読むのは `skills/_shared/design_check.py::invariants_now` で、
   点検と同じ `check_invariants.invariants_item` を呼ぶ。実行の記録が無い、最新の実行が今のファイルを指さない、破れが残る、宣言した層 C の結果が無い、
   直す前の実行から見て `outside`・`unexplained`・`primary_moved` のどれでも拒む。「確かめるものが無かった」（`not_checkable`）は拒まない。ADR-0089 の 2 をこの範囲に広げる。
2. 拒む文の最後に、「まだ使わない」の理由を付ける。理由は、同じファイルで `design_io check` が `differences` の項目 `invariants` に書く `line`（`数の確かめ: {note}`）と同じ文で、
   どちらも `design_note_check.difference_line` が作る。エージェントは言い換えずに写す。
3. 対話エージェントは、Step 2 の `differences` に `invariants` がある分析を、任された判断では結論にも計算し直しにもせず、`design_io not-used-yet` で「まだ使わない」にする。理由は 2 と同じ文。
4. 分析者が「計算し直させる」と答えた分析は、渡し直す前に、その答えを `design_io journal-append` で `reflect` の出来事として書く。
   任された判断の計算し直しは journal に何も書かない。`design_io journal-append` は印を拒むので、書けば `delegated` の印の無い記録になり、
   分析ノートでは分析者の振り返りと区別できない（ADR-0086 の 7。Story 41.9 の計画外の判断3件目。PM が決めた）。
5. 戻ったときの画面（論点ツリーの HTML の節「任されて決めたこと」）は、任されて「まだ使わない」にした判断を、レビューが通らなかった判断と並べて先頭に出し、たたまない。
   後の分析の終え方の判断が同じ分析を名指したら、たたむ。どの判断かは、journal の `delegated` の `not_used_yet` の出来事が名指す判断で決める。
   同じ節の列の名前と言葉は「確かめ」から「レビュー」に揃え、分析の欄の「数の確かめ」と言葉を分ける（Story 41.9 の計画外の判断2件目。PM が決めた）。
6. 最新の実行が直す前の実行を引き継いでいる分析は、任された判断では計算し直さず、`design_io not-used-yet` で「まだ使わない」にする。
   対話エージェントは、`design_io check`・`checked` の出力の欄 `has_base_run` でこの場合を読む。値は `design_run.base_run_now` が実行の記録から決め、
   `design_io run` の出力の `base_run` と同じ読みである。理由は、出力の `differences` の各項目の `line` をそのまま並べたもの。
   分析設計どおりに計算し直すと、抽出・絞り込み・値が変わり、直す前の実行との差分は `outside` になる。実行エージェントは `stop_fixing` に従って直す前の notebook に戻すので、
   前の直しと計算し直しの両方が消える。戻った分析者が「計算し直させる」と答えれば、その `reflect` で次の実行は直した notebook から始まる
   （Story 41.9 の計画外の判断4件目。PM が DA で決めた。案b「この経路を受け入れて書き直す」は、分析者の notebook を壊れた版に戻すことを決まりとして残すので採らなかった）。

## Consequences

### Positive

- 点検が食い違いと言う数の確かめの分析には、任された結論が書けない。点検と拒む所の読みは1つの関数で決まる。
- 「まだ使わない」の理由に、破れた不変条件の名前と観測した数が点検の文のまま入る。
- 分析者が「計算し直させる」と答えた後の実行は、直す前の実行を引き継がない。

### Negative

- この ADR より前の実行（実行の記録が無い分析）には、任された結論が書けない。実行の命令で走らせ直すまで「まだ使わない」になる。
- 数の確かめのほかの項目（指標、図）の食い違いでは、今までどおり任された結論を書ける。
- 戻ったときの画面の節は、まだ使わない理由を出さない。理由は論点ツリーの分析の欄に出る。
- `reflect` を書く手順は文で守る。書き忘れると、次の実行が直す前の実行を引き継ぐ（ADR-0102 の Negative と同じ穴）。
- 任された計算し直しは、最新の実行が直す前の実行を引き継いでいない分析（`has_base_run` が偽）だけで起きる。そのため、次の実行は、前に直した別の実行を引き継がない（次の実行が破れれば、その実行が新しい直す前の実行になる）。
  引き継いだ分析は「まだ使わない」になり、notebook は直した版のまま残る（`tests/skills/test_delegated_compute_again.py` で、実際の notebook を走らせて確かめた）。
  引き継いだまま計算し直した場合は、差分が `outside` になり、`stop_fixing` も `outside` を返し、結論は拒まれる（`tests/tree_io/test_journal_delegated.py::TestAComputeAgainOnAKeptBaseRunConcludesNothing`）。
  分析者に何も出ないまま、任された結論まで進む並びは無い（任された結論は、結果のレビューと判断を経て、戻ったときの画面に出る）。
- 直す前の実行を引き継いだ分析は、数の確かめが合っていても、ほかの項目の食い違いを任された判断で計算し直せない。分析者が戻るまで使われない。

## Alternatives considered

- **任された結論を拒まず、手順の文だけで「まだ使わない」にさせる** — 結論を書く命令が拒むことを US-2 AC 6 が求める。

## Related

- Epic: [docs/design/epic-41-check-notebook-invariants.md](../design/epic-41-check-notebook-invariants.md)
- Stories: #472
- 改める: [ADR-0089](0089-a-delegated-analysis-with-a-flagged-result-is-not-used-yet.md) の 2
- 関係: [ADR-0102](0102-the-run-command-tells-the-kinds-an-agent-may-fix.md) の 7、[ADR-0064](0064-a-handed-over-analysis-asks-before-changing-what-was-read-and-can-be-stopped.md)、[ADR-0080](0080-an-analysis-not-used-yet-keeps-its-reason-and-does-not-hold-the-walk.md)
