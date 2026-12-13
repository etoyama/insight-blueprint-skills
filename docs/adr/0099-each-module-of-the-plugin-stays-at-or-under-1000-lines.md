# ADR-0099: plugin の各モジュールを1000行以下に保ち、構造テストで確かめる

## Status

Accepted

## Context

Epic 40（#433）のゲートのコード品質のレビューで、`skills/_shared/tree_words.py` が1000行を超えていると指摘され、ゲートで分けた。Story ごとのレビューはバグとセキュリティの観点だけで回していたので、ファイルの大きさの崩れは7本の Story をまたいで溜まり、ゲートで初めて見つかった。`skills/_shared/tree_io.py` は Epic 40 の前から1008行あった。

Epic 40 の振り返り（issue #433 の最後のコメント）で、人間が束 A を選んだ。束 A は「`skills/_shared` と `src` の各ファイルが1000行以下であることを構造テストで守る。先に `tree_io.py` を分ける」。Story のレビューにコード品質の観点を足すこと（束 B）は、別に pm-session のブリーフへ入れる。

前提にした事実と、確かめた方法:

- `wc -l` で数えた。分ける前に1000行を超えていたのは、`skills/**/*.py`・`src/**/*.py`・`hooks/*.py` のうち `tree_io.py`（1008行）だけ。次に大きいのは `tree_render_strength.py`（830行）。
- `tests/` には1000行を超えるファイルが11本ある（最大は `tests/docs/test_canonical_docs.py` の2149行）。
- ruff には1ファイルの行数を制限する規則がない。行数を見る規則（pylint の `too-many-lines`）を持つ道具は、このリポジトリの Tech Stack（uv・ruff・ty・pytest）に入っていない。
- 1000行という線は、`pstack:thermo-nuclear-code-quality-review` が使う線と同じ。Epic 40 のゲートの指摘も、この線で出た。

## Problem

- 課題1: モジュールが1000行を超えても、Story の中では誰も気づかない。ゲートで見つかると、Epic の終わりに分ける作業が溜まる。
- 課題2: 1000行の線が文書にしかないと、Story の作者とレビューが線を見落とす。

扱わない範囲: `tests/` のファイル。1000行を超えるテストファイルが11本あり、分けるかどうかは別に決める。`skills/` の SKILL.md と参照ファイルの長さ（Epic 37 の構造テストが別に守る）。関数の長さや複雑さ。

## Decision Analysis

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 1000行を超えたことを、超えた Story の中で見つける | Must | - | - | 課題1 |
| W1 | 人が線を覚えていなくても見つかる | Want | 解決 | 高（人間が束 A を選んで追認） | 課題2 |
| W2 | 作る量と保守する量 | Want | 費用 | 低（Claude の推測） | `.claude/rules/coding-principles.md`（YAGNI） |
| W3 | 線を超えたときに、作者が払う手間 | Want | 費用 | 中（Claude の推測） | 課題1を解く費用 |

| Must | A. pytest の構造テスト | B. Story のレビューで線を見る（束 B だけ） | C. lint の道具を足す | 何もしない |
|---|---|---|---|---|
| M1 | 満たす。`uv run poe all` と CI で落ちる | 満たす。ただしレビューを回したときだけ | 満たす | 満たさない。ゲートまで見つからない |

| Want | A | B | C |
|---|---|---|---|
| W1 | テストが落ちるので、人が線を覚えていなくても見つかる | レビューの観点に書いた線をレビューが読んだときだけ見つかる | A と同じく、人が線を覚えていなくても見つかる |
| W2 | テストファイル1本（約30行） | ブリーフの文1か所 | 依存と設定が増え、Tech Stack が変わる |
| W3 | 超えた Story の中で分ける。どの線を超えたかはテストの失敗の文で分かる | A と同じ | A と同じ |

- 差がつく基準: W1 と W2。W3 はどの案でも同じ。
- 感度: W1 の重みを低にすると、B だけで足りる。C は W2 で A に負け、W1 では A と並ぶので、どの重みでも A を超えない。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| A | 線を超えないように、責務と関係なく切る。glob の書き間違いで、テストが何も見なくなる | 分けるときは既存の分け方（`tree_read.py`、`tree_render_*.py`、`*_words.py`）に倣い、責務のまとまりで切る。各 glob が1本以上のファイルに当たることもテストで確かめる |
| B | レビューを回さない Story で漏れる | なし |
| C | 道具の版上げとほかの規則の調整が増える | なし |

## Decision

A を採る。決め手は W1 と W2。

- `tests/test_file_size.py` が、`skills/**/*.py`・`src/**/*.py`・`hooks/*.py` の各ファイルが1000行以下であることを確かめる。各 glob が1本以上のファイルに当たることも確かめる。束 A が挙げた `skills/_shared` と `src` より広いのは、`skills/premortem` と `hooks` の Python も plugin が配る実行のコードだから。
- `tests/` は対象にしない。1000行を超えるテストファイルが11本あり、扱いを今回は決めない。
- 線を超えたら、超えた Story の中で、責務のまとまりでモジュールを分ける。
- 今の `tree_io.py`（1008行）は、この ADR と同じ PR で分けた。回答の1巡（`answer`・`check_draft`・`changes` と `checked_round` ほか）を `tree_round.py` に、どの書き手も使う検査と保存（`dump_model`・`checked_tree`・`save_checked`・`write_tree`）を `tree_write.py` に移した。CLI は `tree_io.py` に残したので、`python -m skills._shared.tree_io` の命令と出力は変わらない。

## Consequences

### Positive

- 1000行を超えたことが、超えたコミットで `uv run poe all` と CI に落ちる。
- 線が文書だけでなくテストにあるので、作者とレビューが覚えていなくてよい。

### Negative

- `tests/` のファイルは線を超えても落ちない。テストファイルの大きさの崩れは、この決定では塞がない。
- 行数だけを見るので、1000行以下なら、責務が混ざったモジュールもテストに通る。責務の混ざりを見るのは、レビューのコード品質の観点だけ。
- `bin/` と `scripts/` は対象にしない。どちらも今は小さい。

## Alternatives considered

- **線を800行など、1000行より低くする** — 今の最大の次（830行）が落ち、この PR の範囲が広がる。ゲートの指摘と同じ線にそろえた。

## Related

- Epic: #433（Epic 40 の振り返りの束 A）
- [ADR-0012](0012-single-pr-scope.md)（単発の PR の範囲。分けても振る舞いは変えない）
- [ADR-0010](0010-skill-tdd-structure-tests.md)（構造テストを先に書いて Red にする）
- [ADR-0062](0062-only-the-dialogue-agent-writes-shared-records-and-read-to-write-is-locked.md)（読んでから書くまでのロック。分けた後も `tree_round.answer` が持つ）
