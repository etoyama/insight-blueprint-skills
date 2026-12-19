# Contributing to insight-blueprint-skills

このリポジトリに固有の、環境構築・コマンド・テスト・外からの PR の受け方・セキュリティの確認だけを書く。
ほかの規約は次の正本にある。

- 開発フロー（Epic / Story / DesignDoc / ADR、ブランチ、PR）: [docs/WORKFLOW.md](docs/WORKFLOW.md)
- AI と人間への行動指示、言語、レビュー: [CLAUDE.md](CLAUDE.md)
- YAGNI と TDD: [.claude/rules/coding-principles.md](.claude/rules/coding-principles.md)
- 用語: [docs/UBIQUITOUS_LANGUAGE.md](docs/UBIQUITOUS_LANGUAGE.md)

貢献したコードは [MIT License](LICENSE) で公開される。

## Setup

Python 3.11 以上と [uv](https://docs.astral.sh/uv/) を使う（pip は直接使わない）。

```bash
git clone https://github.com/etoyama/insight-blueprint-skills.git
cd insight-blueprint-skills

# --all-extras がないと ruff・ty・pytest・poe が入らない
uv sync --all-extras

# commit の前に lint・typecheck・test を、push の前に uv run poe all を回す。
# hook は clone の .git に入るので、同じ clone のワークツリーすべてに効く
uv run pre-commit install

# .claude/settings.json で宣言したプラグイン（yomiyasu・decision-analysis）を入れる
./scripts/install-plugins.sh
```

hook は、入れたときの venv の python を覚える。ワークツリーでは `uv sync --all-extras` だけを走らせ、
`pre-commit install` は走らせない。ワークツリーで入れると、そのワークツリーを消した後、
どのワークツリーでも commit と push が「`pre-commit` not found」で止まる。
そうなったら、clone した本体のフォルダを `<main>` として、止まったワークツリーで次を走らせる。

```bash
<main>/.venv/bin/pre-commit install
```

CI の `python` ジョブは、uv が配る Python 3.14 の最新のパッチ版で走る（`.github/workflows/ci.yml`）。
手元の Python が古いパッチ版のままだと、CI だけで落ちるテストを手元で見逃す
（Epic 41 では、3.14.0 と 3.14.4 で `json.loads` が読める入れ子の深さが違った）。
uv が入れた Python 3.14 を、ときどき最新のパッチ版に上げる。配られるパッチ版は uv 本体の版で変わるので、
先に uv を上げる（Homebrew などで入れた uv は、その道具で上げる）。

```bash
uv self update
uv python upgrade 3.14
```

上げた後の Python はパッチ版を指さない venv だけが使う。`.venv/pyvenv.cfg` の `home` が
`cpython-3.14.0-…` のようにパッチ版を指していたら、venv を1回作り直す。作り直した後は `cpython-3.14-…` を指し、
次からは上げるだけで新しいパッチ版を使う。hook が覚えているのは `.venv/bin/python3` のパスなので、入れ直さなくてよい。

```bash
rm -rf .venv && uv sync --all-extras --python 3.14
```

今あるワークツリーの `.venv` もそれぞれの `pyvenv.cfg` を見て、同じ命令で作り直す。ワークツリーで commit すると、
検査はそのワークツリーの `.venv` で走るからだ。ワークツリーの `.venv` を作り直しても、hook は本体の `.venv` を指したままなので止まらない。

`--python 3.14` を付けるのは、uv が入れた 3.15 があると venv が 3.15 で作られるからだ。CI のマイナー版を上げるときは、`ci.yml` とこの節の命令を同じ PR で変える。3.15 には、2026-12 の時点で `scipy` の wheel が無く、`uv sync` が失敗した。

## Common Commands

```bash
uv run poe lint            # lint と format の検査（ruff）
uv run poe format          # lint の自動修正と format
uv run poe typecheck       # 型検査（ty）
uv run poe test            # テスト（pytest、全コアで並列。ADR-0084）
uv run poe all             # lint + typecheck + test。PR の前に必ず通す
```

## Testing

```bash
uv run pytest tests/test_validate.py -v           # 1ファイル
uv run pytest tests/test_validate.py::test_name   # 1テスト
uv run pytest --cov=src --cov-report=term-missing # カバレッジつき
```

TDD の進め方は [coding-principles](.claude/rules/coding-principles.md)、SKILL.md と文書の TDD の読み方は
[ADR-0010](docs/adr/0010-skill-tdd-structure-tests.md) にある。
skill の構造テストは `tests/skills/`、正本の文書の構造テストは `tests/docs/` に置く。
CHANGELOG を見る構造テストは、`## [Unreleased]` や版の見出しを名指しせず、`tests/docs/_changelog.py` の `changelog_entry` で本文の語句から節を引く（リリースで節が移っても書き換えずに済む）。

### Trying an Epic branch in another project

Epic PR を出す前に、実データを持つ分析を行うプロジェクトで、Epic ブランチの plugin を試す手順。
`<N>` は Epic の issue 番号、`<clone>` は Epic ブランチを clone したフォルダの絶対パス、
`<project>` は試す側のプロジェクトのフォルダ（ワークツリーで試すならそのワークツリー）を指す。

アプリのセッションでは `claude --plugin-dir <clone>` を使えない（CLI では効く）。そこで、
clone をそのまま marketplace として local の範囲に入れる。
`<project>/.claude/settings.local.json` の `extraKnownMarketplaces` に clone を書き足すだけでは、plugin は読まれない。

#### Prepare

1. Epic ブランチを clone し、`<project>/.claude/settings.local.json` の写しを取っておく。

   ```bash
   git clone -b epic/<N>-<slug> https://github.com/etoyama/insight-blueprint-skills.git <clone>
   cp <project>/.claude/settings.local.json <clone>/settings.local.json.bak
   ```

2. `<clone>/.claude-plugin/marketplace.json` を手元だけで書き換える。コミットはしない。
   `name` を `insight-blueprint-epic<N>` に、plugin の `source` を `"./"` にする。
3. `<project>` で marketplace と plugin を local の範囲に入れる。

   ```bash
   cd <project>
   claude plugin marketplace add <clone> --scope local
   claude plugin install insight-blueprint@insight-blueprint-epic<N> --scope local
   ```

4. リリース版が同時に読まれないように、`<project>/.claude/settings.local.json` の `enabledPlugins` で
   `insight-blueprint@insight-blueprint-marketplace` を `false` にする。
5. 試す分析がデータの場所を環境変数で受けるなら（例: civic-insight の `CIVIC_WATCH_DB`）、その変数を `<project>/.claude/settings.local.json` の `env` に入れる。
   試すセッションは PM のシェルの環境変数を受け取らない。
   `env` を足すと、そのフォルダを信頼するまでセッションが起動を拒まれた（2026-12-09、Epic 39）。
   端末で `<project>` に入って `claude` を1回起動し、信頼の確認に答えてから `/exit` で抜ける。
6. 新しいセッションを `<project>` で立てる。

#### Trying in a worktree

`<project>` がワークツリーのときは、その git の本体のフォルダを `<main>` と書く。
ワークツリーで 3 を走らせても、`--scope local` が書く先は `<main>/.claude/settings.local.json` だった
（2026-11-28、Claude Code 2.1.332）。一方、ワークツリーで立てたセッションは
`<project>/.claude/settings.local.json` を読む。そこで、次のように準備する。

1. Prepare の 1 で、`<main>` の設定の写しも取っておく。

   ```bash
   cp <main>/.claude/settings.local.json <clone>/main.settings.local.json.bak
   ```

2. Prepare の 4 は `<main>/.claude/settings.local.json` で行う。その後、`<main>` の設定の
   `enabledPlugins` と `extraKnownMarketplaces` を、`<project>/.claude/settings.local.json` にそのまま写す。
   ファイルが無ければ、この2つのキーだけのファイルを作る。
3. `<project>` で `claude plugin list` を走らせ、`insight-blueprint@insight-blueprint-epic<N>` が
   enabled、リリース版が disabled と出ることを確かめる。

#### Check

skill の一覧で確かめてはいけない。skill はどれも `disable-model-invocation: true` なので、
読まれていても Claude の skill 一覧には出ない。代わりに、`<project>` のセッションで次を走らせる。

```bash
which design_io   # <clone>/bin か、~/.claude/plugins/cache/insight-blueprint-epic<N>/ の下を指せば読まれている
```

人間が確かめるなら、`/` の候補に `/analysis-design` が出るかを見る。

試すセッションは、Prepare の 3 を終えた後に立てる。先に立てたセッションは、立てたときの版を読んだままで、
`/reload-plugins` を打っても変わらなかった（2026-11-29、Epic 37。[FLOW-0026](docs/adr/flow/0026-start-the-trial-session-after-installing-and-check-it-there.md)）。
上の `which` は、PM のシェルではなく、試すセッションで走らせる。試すセッションは、人間がデスクトップにいるターンに立てる
（Remote Control のターンでは、子のセッションを立てられない）。

試すセッションに渡す指示（PM のブリーフなど）にも、skill の一覧で確かめない、と書く。
確かめ方はこの節から写す。skill はどれも Claude からは起動できないので、
`/insight-blueprint:analysis-auto` などは人間がセッションに打つ。

#### When the data does not reach the new paths

試すデータが Epic で足した道に届かないとき（[FLOW-0025](docs/adr/flow/0025-check-real-data-reaches-the-paths-before-trying.md)）、
試すワークツリーで直前の振り返りの回を外して、その回をやり直せることがある。
Epic 37 では、論点ツリーの最後の回の答えと決定を外し、前の回の後の記録を「新しい結果」にした。

- 論点ツリーの回を外すときは、外すのは試すワークツリーの `.insight/themes/{theme_id}_tree.yaml` だけで、journal と分析設計には触らない。どの記録を外すときも、コミットしない。
- 外すファイルは、試したい道ごとに、その道に入る条件（手順の文やコードから写す）と照らしてから決める。試したい道に入るのに要る記録（任せる判断の範囲など）は消さない。Epic 40 では委任の記録ごと消したので委任が止まり、範囲を直すことを任せたときの道に届かなかった。
- 外す前に、`.insight` の写しで外して、`tree_check` が違反 0 になることと、`tree_io position` の状態を確かめる。
- 終わったら、ワークツリーごと消す（下の Undo）。

#### Undo

```bash
cd <project>
claude plugin uninstall insight-blueprint@insight-blueprint-epic<N> --scope local
claude plugin marketplace remove insight-blueprint-epic<N>
rm -rf ~/.claude/plugins/cache/insight-blueprint-epic<N>
cp <clone>/settings.local.json.bak <project>/.claude/settings.local.json
rm -rf <clone>
```

ワークツリーで試したなら、uninstall と marketplace の remove は `<main>` で走らせる。
`rm -rf <clone>` の前に、`<main>` の設定を写しから戻す。`<project>` の設定は Prepare の 1 の写しから戻す。

```bash
cp <clone>/main.settings.local.json.bak <main>/.claude/settings.local.json
```

アプリで、他のセッションのワークツリーを cwd にして立てたセッションは、アーカイブしない。
アーカイブはセッションのワークツリーを片付けることがあり、試した分析のワークツリーまで消えうる。
サイドバーから人間が消す。

## Pull Requests from Outside

メンテナ以外の人が出す PR で、レビューが見ること。満たしていない PR には、この節へのリンクを返す。

- Epic を伴わない PR で受けるのは、定めた振る舞いに戻す fix と文書の修正だけ
  （[ADR-0012](docs/adr/0012-single-pr-scope.md)）。振る舞いを足す・変える変更は、先に issue で相談する。
- issue が挙げた範囲をすべて扱った PR だけが `Closes #N` と書く。一部だけを扱うなら `Refs #N` と書き、
  残した範囲を PR 説明に書く。
- issue が直し方を複数挙げているときは、どれを選んだかと、その理由を PR 説明に書く。
- 外から来る入力は、入れ物の型だけでなく要素まで、Pydantic のモデルで検証する
  （リストなら、リストであることに加えて、各要素をモデルに通す）。
- 直す前に失敗することを確かめたテストを付け、`uv run poe all` を通す。
- plugin を変える PR は CHANGELOG に1行書く（[ADR-0092](docs/adr/0092-every-pr-changing-the-plugin-writes-a-changelog-line.md)）。
- AI で書いたなら、使った道具を PR 説明に書く。
- fork からの PR は「Allow edits from maintainers」を有効にする。メンテナが push できないときは、
  コミットを作者名のまま別の PR に取り込み、元の PR を閉じることがある。

## Security Checklist

PR を出す前に確かめる。

- [ ] API キー・パスワード・秘密情報をハードコードしていない
- [ ] 秘密の値は環境変数から読む
- [ ] `.env` をコミットしていない
- [ ] 外部からの入力を検証している（Pydantic のモデルを使う）
- [ ] 利用者に見せるエラーメッセージが内部の詳細を出さない
- [ ] ログに秘密情報が出ない
