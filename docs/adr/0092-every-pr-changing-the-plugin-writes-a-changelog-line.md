# ADR-0092: plugin を変える PR は、単発の PR も CHANGELOG に行を書く。CI で確かめ、利用者に効かない PR はラベルで外す

## Status

Accepted

## Context

2026-12-12 に v0.26.1 を配布した。リリースの PR を作るとき、v0.26.0 の後に入った PR と CHANGELOG の `[Unreleased]` を突き合わせた。利用者に効く変更を入れた単発の PR が2本（#407、#408）あったのに、`[Unreleased]` には #414 の1行しかなかった。抜けた2行は、リリースの PR で書き足した。

CHANGELOG に行を書く決まりは、[FLOW-0007](flow/0007-story-done-includes-release-note-and-bug-review.md) と docs/WORKFLOW.md §4 の「Story を完了にする前に」だけにある。単発の PR（[ADR-0012](0012-single-pr-scope.md)）には、行を書く決まりがない。

比較の土台にした事実と、確かめた方法:

- v0.20.0..v0.26.1 の `main` のコミット（`git log --first-parent`）のうち、`skills/`・`src/`・`hooks/`・`bin/`・`.claude-plugin/` のどれかを変えたものは26本。そのうち18本は CHANGELOG も変え、8本は変えていない。各コミットの変えたファイルを `git show --name-only` で数えた。
- 26本のうち7本はリリースの PR で、配布物のディレクトリでは `.claude-plugin/` の版だけを変え、CHANGELOG も必ず変えている。`skills/`・`src/`・`hooks/`・`bin/` を変えたのは残りの19本。
- CHANGELOG を変えていない8本の内訳は、コミットの題と本文を読んで分けた。利用者に効く変更を書き漏らしたものが2本（#407、#408）、効くかどうかの判断が要るものが1本（#388。hook と読み手の守りを ADR の決まりに戻した）、効かないものが5本（リファクタ4本、ADR 1本）。
- Dependabot の PR は `uv.lock` だけを変える。

## Problem

- 課題1: 単発の PR が利用者に効く変更を入れても、CHANGELOG に行が残らない。リリースで拾い損ねると、利用者はその変更を知らない。
- 課題2: 行を書く決まりが Story にしかないので、単発の PR の作者に行を書く理由がない。

扱わない範囲: CHANGELOG の文の質。Epic PR の扱い（26本中、Epic PR はすべて行を書いていた）。この検査を `main` の必須チェックにするかどうか（リポジトリの設定）。

## Decision Analysis

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 単発の PR も、行を書く決まりの対象に入る | Must | - | - | 課題2 |
| W1 | 書き漏れを、人の記憶に頼らずに見つける | Want | 解決 | 高（Claude の推測。人間が B を選んで追認） | 課題1 |
| W2 | 漏れた PR の中で直せる（作者の文脈があるうちに書ける） | Want | 解決 | 中（Claude の推測） | 課題1 |
| W3 | 利用者に効かない PR が払う手間 | Want | 費用 | 中（Claude の推測） | 課題1を解く費用（Context の19本中5本） |
| W4 | 作る量と保守する量 | Want | 費用 | 低（Claude の推測） | `.claude/rules/coding-principles.md`（YAGNI） |

| Must | A. 決まりの文だけ広げる | B. CI で確かめる | C. hook で確かめる | D. リリースの時に突き合わせる | 何もしない |
|---|---|---|---|---|---|
| M1 | 満たす | 満たす | 満たす | 満たす（決まりの文も広げる前提） | 満たさない |

| Want | A | B | C | D |
|---|---|---|---|---|
| W1 | 見つけない。今回と同じく記憶に頼る | すべての PR で見つける。19本に当てると8本が落ちる。書き漏らしの2本（#407・#408）と判断が要る1本（#388）を捕まえ、残る5本はラベルで外す | Claude が `gh pr create` で出す PR だけを見る。ほかの経路で出す PR は見ない | すべての PR で見つける |
| W2 | — | PR の中で直せる | PR を作るときに直せる | マージから数日たってから書く |
| W3 | なし | 19本中5本（約4本に1本）が、ラベルを付けて理由を書く | B と同じ判定なので、外す印が要る | 印は要らない。一覧を見て、効かないものを人が飛ばす |
| W4 | 文1か所 | スクリプト・テスト・workflow 1つ・ラベル1つ | hook とテスト、settings.json に1つ | スクリプトとテスト、RELEASE.md に1行 |

- 差がつく基準: W1・W2・W3。W4 は B・C・D でほぼ同じ。
- 感度: W3 の重みが高なら、D に変わる。W2 を低にすると B と D の差は縮むが、A と C は W1 で落ちたまま。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| A | 次も漏れる | なし |
| B | ラベルを習慣で付け、形だけになる。配布物のディレクトリが変わり、検査が何も見なくなる | ラベルを付けたら PR 説明に理由を書く。配布物のディレクトリが実在することをテストで確かめる |
| C | ほかの経路で出す PR が素通りする | なし |
| D | あとから書く行が薄くなる。リリースの作業が重くなる | PR の題と本文を一覧に出す |

## Decision

B を採る。人間が B を選んだ（2026-12-12）。W1 で A と C を落とし、B と D は W2 で決めた。

- `skills/`・`src/`・`hooks/`・`bin/` を変える PR は、単発の PR も、CHANGELOG の `[Unreleased]` に1行書く。
- `.github/workflows/changelog.yml` が `scripts/check_changelog.py` を走らせる。CI が checkout する、PR を今の base に merge したコミットを、その第1親と比べる。`skills/`・`src/`・`hooks/`・`bin/` を変えて `CHANGELOG.md` を変えていない PR は落ちる。
- 利用者に効かない PR は、ラベル `no-changelog` を付けて検査を外し、PR 説明に理由を1行書く。ラベルを付け外しすると、検査が走り直す。
- 検査はパスだけで判定する。変更が利用者に効くかどうかは、作者が行を書くかラベルを付けるかで決める。
- CLAUDE.md の `## 4. Development Workflow` と CONTRIBUTING の「Pull Requests from Outside」には、この ADR を指す1行だけを置く。

## Consequences

### Positive

- 利用者に効く変更の行が、その PR の中で書かれる。リリースの PR で行を探して書き足す作業がなくなる。
- ラベルを付けた PR には、効かないと判断した理由が PR 説明に残る。

### Negative

- 利用者に効かない PR（過去の比率で約4本に1本）は、ラベルを付けて理由を書く手間を払う。
- ラベルの判断が正しいかは、マージする人間しか見ない。
- `.claude-plugin/` の版の変更が CHANGELOG を伴わなくても通る。守っているのはリリースの手順（docs/RELEASE.md）だけ。
- `CHANGELOG.md` を消したり、リネームしたりした PR も「変えた」として通る。止めるのは、差分を見てマージする人間だけ。
- merge のコミットでない HEAD では、結論を出さずに exit 2 で終える。過去のコミットに当てて確かめることはできない。
- `pyproject.toml`・`uv.lock` の変更は見ない。依存の更新が利用者の環境を変えても、行は求めない。
- conflict のある PR には merge のコミットができないので、検査は走らない。
- 決めた時点では、この検査を `main` の必須チェックにしていなかった。2026-12-12 に人間の依頼で必須チェックに足したので、落ちている PR はマージできない（admin はバイパスできる）。

## Alternatives considered

なし。検討した案はすべて Decision Analysis の表に入れた。

## Related

- PRs: #407、#408（行を書き漏らした）、#427（v0.26.1。抜けた行を書き足した）
- [FLOW-0007](flow/0007-story-done-includes-release-note-and-bug-review.md)（Story の完了の条件にリリースノートの行を入れた）
- [ADR-0012](0012-single-pr-scope.md)（単発の PR の範囲）
- [ADR-0091](0091-review-again-after-fixing-findings.md)（同じく、単発の PR に手順を広げた）
