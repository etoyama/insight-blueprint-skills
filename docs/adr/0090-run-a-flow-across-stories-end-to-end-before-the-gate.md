# ADR-0090: Story をまたぐ流れは、Epic のゲートの前に端から端まで通す

## Status

Accepted

## Context

Epic 39（#390）は任された判断で巡回を止めずに進める流れを足した。流れは6つの Story の命令をつないで動く。
任せる範囲（`tree_io delegate`）、判断（`tree_io judge`）、終え方（`design_io conclude-delegated`、`not-used-yet`）、
強さ（`tree_io confirm`）、次の論点（`tree_io decide`）、範囲の終わり（`tree_io end-delegation`）である。
どの Story も自分の命令のユニットテストと結合テストを Red → Green で足し、Story のレビューも通した。

それでも、2つの欠陥が後の段まで残った。

- Epic のゲートのレビュー（H1）: 判断の後に Step 3 の `reflect` を書くと、`conclude-delegated` がそれを「判断より後の結果」と数え、任された結論を毎回断った。
  判断（39.2）と終え方（39.5）の命令を、手順の順につないだ所で起きる。
- 実データの試行（finding 11）: 範囲が `rounds` に着いて `finished` になった後、手順どおりに `end-delegation` を走らせると、記録が `stopped` に書き換わった。
  決定（39.3）と範囲の終わり（39.1）をつないだ所で起きる。

確かめた方法: PR #403 のレビューのコメントと、PM の共有ノートの `trial-findings.md` の finding 11 を読んだ。
H1 は PM が一時フォルダで再現した。finding 11 は `skills/_shared/delegation_io.py::end_delegation` を読んで確かめた。

Test Design Matrix の E2E の列は、どの Story も「—（対話エージェントに手順を読ませては通していない）」だった（ADR-0010）。
Story を越えて命令をつなぐテストは、どこにも置き場が無かった。

## Problem

- 課題1: Story をまたぐ流れの欠陥は Story のテストとレビューでは見えない。見つかるのは、Epic のゲートか実データの試行になる。
  そこで見つかると、直しが Epic PR の直前に集まり、試行は欠陥のある版で人間の時間を使う。
- 課題2: 流れを通すテストを置く段も、Test Design Matrix の行も決まっていない。Story ごとに「自分の命令は通る」で完了になる。

扱わない範囲: 対話エージェントに手順を読ませて通す E2E（ADR-0010 の E2E の扱いは変えない）。実データの試行（FLOW-0016）は残す。

## Decision Analysis

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | Story の命令をつないだ所の欠陥を、Epic のゲートより前に見つけられる | Must | - | - | 課題1 |
| M2 | 置く段と、Matrix のどこに書くかが決まる | Must | - | - | 課題2 |
| W1 | Story の作業の量を増やしすぎない | Want | 費用 | 中（PM） | 課題1 |
| W2 | 合成のテーマと既存のテストの道具を使い回せる | Want | 費用 | 中（PM） | Epic 39 の `tests/_strength_tree.py`、`tests/tree_io/_support.py` |

| Must | 最後の波の後、ゲートの前に通しテストを1本置く | 各 Story に、前の Story とつなぐテストを足す | 何もしない |
|---|---|---|---|
| M1 | 満たす | 満たす（前の Story とつなぐ所だけ） | 満たさない |
| M2 | 満たす（Matrix に「Story をまたぐ流れ」の行を置く） | 満たさない（どの Story がどこまでつなぐかが決まらない） | 満たさない |

| Want | 最後の波の後に1本 |
|---|---|
| W1 | 1本で済む。流れの全部の命令が揃ってから書くので、途中で書き直さない |
| W2 | 合成のテーマ（GYM など）と、命令を呼ぶテストの道具をそのまま使う |

- 差がつく基準: M2。
- 感度: Story が少なく流れが短い Epic では、W1 の差は小さい。その場合でも、行を置く段が決まる点は変わらない。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| 最後の波の後に1本 | 通しテストで見つかった欠陥を、どの Story が直すかで迷う | ゲートで出た指摘を直すときと同じく、PM がエージェントに TDD で直させる（pm-session §7 の5） |
| 最後の波の後に1本 | 流れの分かれ道が多く、1本では足りない | 手順の文が分かれ道を決めている所ごとに、通しテストのケースを足す。実データの試行で届く道を照らす表（FLOW-0025）を、ケースの一覧に使う |

## Decision

複数の Story の命令をつないで動く流れを足す Epic では、最後の波の後、Epic のゲートの前に、合成のテーマで流れを端から端まで通すテストを置く。
テストは手順（SKILL.md と参照ファイル）が命令を呼ぶ順に、plugin の命令を呼ぶ。
Test Design Matrix には「Story をまたぐ流れ」の行を足し、通しテストが Red → Green を経たら Integration に ✓ を付ける。
決め手は M2（置く段と Matrix の行が決まること）。

置き場は [docs/WORKFLOW.md](../WORKFLOW.md) §4 と、DesignDoc のテンプレートの Test Design Matrix。

## Consequences

### Positive

- H1 や finding 11 のような、命令をつないだ所の欠陥が、ゲートのレビューと実データの試行より前に見つかる。
- 実データの試行は、流れが通る版で始まる。

### Negative

- 最後の波の後に、テストを書く作業が1つ増える。
- 合成のテーマで通るのは、テーマが用意した道だけ。データの状態で決まる道（例: レビューが指摘を出すか）は、試行に残る。

## Alternatives considered

- **Story のレビューに「前の Story の命令とつなぐ」観点を足す** — 読むだけでは、手順の順に命令を呼んだときの記録の状態を追えない。H1 は、判断の後に `reflect` が書かれるという、手順の別の段の記録で起きた。

## Related

- Epic: #390、`docs/design/epic-39-keep-going-when-delegated.md`
- PRs: #403（Epic 39）
- Related: ADR-0010（構造テストと E2E の扱い）、FLOW-0016（実データで使ってみる）、FLOW-0025（届く道を照らす）
