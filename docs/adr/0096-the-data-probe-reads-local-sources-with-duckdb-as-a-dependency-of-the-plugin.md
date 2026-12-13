# ADR-0096: データの確かめは手元のデータソースを duckdb で読み、duckdb を plugin の依存に入れる

## Status

Accepted

## Context

Epic 40（[#433](https://github.com/etoyama/insight-blueprint-skills/issues/433)、[DesignDoc](../design/epic-40-check-design-against-data.md)）の
Story 40.1（[#434](https://github.com/etoyama/insight-blueprint-skills/issues/434)）で決めた。
[ADR-0094](0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md) は、データの確かめを plugin の命令が流すと決め、
ドライバを plugin の env にどう入れるかを Story に回した。CSV を何で読むかも Story に回っていた（DesignDoc 初版の引き継ぎ）。
plugin が実行時の依存を足すのは、`pydantic`・`ruamel.yaml`・`filelock` の後で初めてである。

比較の前提にした事実と、確かめた方法は次のとおり（2026-12-13、手元で試した。コミットしていない）。

- 命令は plugin の env で走る。`bin/_prelude.sh` が plugin のルートに移り、`bin/design_io` が `uv run python -m skills._shared.design_io` を呼ぶ
  （両方のファイルを読んだ。[ADR-0006](0006-plugin-execution-model.md)）。
- `pyproject.toml` の extra は `dev` と `notebook` で、`notebook` は `/analysis-notebook` が `uv run --extra notebook` で使う（`pyproject.toml` を読んだ）。
- duckdb 2.0.1 は必須の依存を持たない。wheel は 17MB で、Python 3.11 と 3.14 に入った（`uv run --with duckdb` で入れ、`importlib.metadata.requires` を読んだ）。
- DuckDB の `read_csv` は utf-8・utf-16・latin-1 を読んだ。cp932 と shift_jis は「encodings 拡張が要る」と断った。拡張はネットワークから入れるものである
  （拡張の自動の導入を切って、合成の CSV で試した）。
- `duckdb.connect(path, read_only=True)` で開いた接続は、書き込みを `InvalidInputException` で断った。無いファイルの例外の文にはパスが入っていた。
- `quantile_cont(col::DOUBLE, [0.25, 0.5, 0.75])` で四分位が取れた。
- civic-insight のデータソース `civic-watch-budget-formation` は `type: sql` で、`connection` のキーは `provider`・`database_path_env`・`schema`・`table`・`read_only` である
  （キーの名前だけを読んだ。値は読んでいない）。`skills/catalog-register/SKILL.md` は DuckDB の `connection` の形を書いていなかった。
- このパッケージは PyPI に出していない（[ADR-0047](0047-stop-publishing-to-pypi.md)）。依存を受け取るのは plugin の env だけである。

確かめていないこと: Windows での duckdb の導入。数GB を超える CSV での時間。

## Problem

- 課題1: plugin の env に、DuckDB のファイルを読むドライバが無い。無ければ、データの確かめは手元のデータソースを流せない（ADR-0094 の 5）。
- 課題2: データソースの種類ごとに集計の書き方が分かれると、返す値の決まり（列1つだけから計算する、数の列は値を並べない）を、種類の数だけ守り直すことになる。
- 課題3: 日本の公開データの CSV は cp932 が多い。読めなければ、その分析設計は確かめないまま任せる前の確認に出る。
- 課題4: 命令がどの `connection` の形を読むかが決まっていないと、登録の仕方しだいで「対応していない」になる。
- 課題6: リポジトリの中にも、データでないファイル（`.env` など）がある。`file_path: .env`・`delimiter: '='` のデータソースで、値が値の一覧に出た（Story 40.1 のレビューが合成のファイルで再現した）。
  plugin は認証情報の値を扱わない（[ADR-0023](0023-catalog-holds-no-credentials.md)）。
- 課題7: 見出しの無い集計済みの CSV を「1行目は見出し」と読むと、1行目の群の値と主指標の値が、列の名前として並んで記録に出る（同じレビューが再現した。ADR-0094 の 3 に反する）。
- 課題5: 対話エージェントは、この命令を分析者に聞かずに流す。clone したリポジトリの catalog に書かれたパスで、手元の任意のテキストファイルが CSV として集計されると、
  最小・最大・値の一覧が記録と対話エージェントの文脈に載る（コミット後の自動のセキュリティレビューの指摘。`~/.profile` を指す合成のデータソースで、1行目が列の名前として返ることを確かめた）。

決定の 6〜8 は課題5〜7 への答えで、下の表の案の比較とは別に決めた（PM の判断、2026-12-13。記録に出る値を減らす向きの直しで、直しが安く、civic-insight のデータソースは環境変数で指す形なので影響が無い）。

扱わない範囲: 費用のかかるデータソース（BigQuery）のドライバの入れ方（Story 40.3）。値の一覧のしきい値（DesignDoc の Decisions）。

## Decision Analysis

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 命令は plugin の env で走る | Must | - | - | ADR-0006 |
| M2 | `design_io probe` を呼んだとき、ドライバが無いために流せないことが起きない | Must | - | - | 課題1 |
| W1 | 集計の書き方が1つで済む | Want | 解決 | 高（Claude の推測） | 課題2 |
| W2 | cp932 の CSV を読める | Want | 解決 | 中（Claude の推測） | 課題3 |
| W3 | plugin の利用者が入れる量と、入れるときの失敗 | Want | 費用 | 中（Claude の推測） | PRD の「軽量版」 |
| W4 | ラッパーと依存の保守 | Want | 費用 | 低（Claude の推測） | YAGNI |

- A: duckdb を `dependencies` に足す。CSV も DuckDB で読む。
- B: extra（`probe`）に duckdb を置き、`bin/design_io` が `uv run --extra probe` で呼ぶ。CSV も DuckDB で読む。
- C: duckdb と pandas を足し、DuckDB のファイルは duckdb で、CSV は pandas で読む。
- D: 分析のリポジトリの env で命令を流す。
- 何もしない: 手元のデータソースを流せない。

| Must | A | B | C | D | 何もしない |
|---|---|---|---|---|---|
| M1 | 満たす | 満たす | 満たす | 満たさない（plugin のコードを利用者の env で走らせる。`pydantic` の版も利用者しだいになる） | 満たす |
| M2 | 満たす | 満たす（ラッパーが常に extra を付ける） | 満たす | - | 満たさない |

| Want | A | B | C |
|---|---|---|---|
| W1 | DuckDB のファイルも CSV も同じ SQL で集計する。違うのは開き方だけ | A と同じ | SQL と pandas の2つを書き、同じ値になることをテストで守り続ける |
| W2 | DuckDB が読めない文字コードは、Python で UTF-8 に直した一時ファイルを読ませる | A と同じ | pandas がそのまま読む |
| W3 | 17MB を1つ。必須の依存は無い | A と同じ量。ラッパーが常に extra を付けるので、利用者から見た差は無い | duckdb に加えて pandas と numpy |
| W4 | 依存の行が1つ | extra の行と、ラッパーの引数。`design_io` を直接 `python -m` で呼ぶ道（テスト、hook）では extra が付かない | 依存が3つと、集計の実装が2つ |

- 差がつく基準: W1 と W4。W2 はどの案でも読める。W3 は A と B で同じ。
- 感度: W3 を高にしても、B は入れる量を減らさないので A のままである。PyPI に出し直すなら（ADR-0047 を変える）、ライブラリだけを使う人のために B に変わる。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| A | duckdb の wheel が無い環境では、plugin の命令が全部動かなくなる | 対応する Python の範囲（3.11 以上）で wheel があることを CI が確かめる（`uv sync --locked`） |
| A・B | 一時ファイルにデータの写しができる | 一時のフォルダに作り、読んだ後に消す。DuckDB が読める文字コードでは作らない |
| B | `python -m` で直接呼ぶ道で duckdb が無く、流せない理由が「読めなかった」に紛れる | 無い |
| C | SQL と pandas で値がずれる（空の数え方、型の読み方） | 同じ合成データで両方を比べるテスト |
| 何もしない | ADR-0094 の 5 を実行できない | 無い |

## Decision

A を採る。決め手は W1 と W4 である。

1. duckdb を plugin の依存（`pyproject.toml` の `dependencies`）に入れる。
2. 手元のデータソースは、DuckDB のファイルも CSV も duckdb で読む。集計の SQL は1つにし、種類ごとに違うのは開き方だけにする。
   CSV の文字コードが DuckDB の読めないもののときは、Python で UTF-8 に直した一時ファイルを読ませ、読んだ後に消す。
3. DuckDB の拡張は自動で入れず、自動で読み込まない。手元のファイルでないパスは読まない。
4. 命令が読む `connection` の形は次の2つにする。ほかの形は「対応していない」と記録する。
   - CSV: データソースの `type` が `csv` で、`connection.file_path` がある。`encoding` と `delimiter` は任意。
   - DuckDB: `connection.provider` が `duckdb` で、`table` がある。ファイルは `database_path`、無ければ `database_path_env` の名前の環境変数から読む。`schema` は任意。
   相対パスは、分析のリポジトリのルート（`.insight` の親）から読む。
5. `connection` の値は SQL の文に連結しない。識別子は引用符で囲み、パスと区切り文字は引数で渡す。
6. catalog に直接書かれたパス（`file_path`、`database_path`）は、リンクをたどった先が分析のリポジトリのルートの中にあるときだけ読む。
   外にあれば流さず、理由（`outside_project`）を記録に残す。`~` は展開しない。
   リポジトリの外のファイルを読むのは、`database_path_env` の名前の環境変数が指すときだけである。環境変数は分析者が自分の環境に置くもので、catalog の YAML からは決められない。
   CSV には環境変数で指す欄を足さない。リポジトリの外の CSV は、この命令では流せない。
7. catalog に書かれたパスが、名前が「.」で始まるファイルかフォルダを通るときは流さず、理由（`hidden_file`）を記録に残す。判定するのはリポジトリのルートより下の部分だけである。
   CSV として読むのは、拡張子が `.csv`・`.tsv`・`.txt` のファイルだけにする（大文字と小文字を区別しない）。ほかの名前は流さず、理由（`not_a_data_file`）を残す。
   どんなテキストも CSV として読めてしまうので、名前で決める。
8. CSV の1行目が見出しかどうかは、DuckDB の自動の判定に任せる。数の列がある見出しの無い CSV の1行目を、列の名前として記録に出さないためである。列の名前も、値と同じく40字で切る。

## Consequences

### Positive

- 返す値の決まり（ADR-0094 の 3）を守る場所が、集計の SQL の1か所になる。
- `/catalog-register` に DuckDB の `connection` の形が書かれ、登録したデータソースをそのまま確かめられる。

### Negative

- plugin を入れる全員が duckdb を入れる。まとめて任せる流れを使わない利用者にも 17MB が増える。
- 費用のかかるデータソースのドライバ（BigQuery の client）は依存が多く、同じ入れ方にはしにくい。Story 40.3 が別に決める。
- リポジトリの外に置いた CSV は流せず、確かめないまま任せる前の確認に出る。困る利用者が出たら、CSV にも環境変数で指す欄を足すかを issue で決める。
- 拡張子が `.csv`・`.tsv`・`.txt` でない CSV（拡張子の無いファイル、`.dat`）と、隠しフォルダの下のデータは流せない。困る利用者が出たら issue にする。
- リポジトリの中の `.txt`・`.csv` という名前のファイルは、データでなくても読む。名前だけでは、認証情報を書いたテキストを見分けられない。
- 見出しの自動の判定が効くのは、数の列がある CSV だけである。全部の列が文字の CSV では、DuckDB は1行目を必ず見出しとして読む。
  だから、見出しが無く、全部の列が文字の集計済みの CSV（`control,12.3%` のような行）では、1行目の群の値と主指標の文字が、列の名前として並んで記録に出る（Story 40.1 の2巡目のレビューが合成のファイルで確かめた）。
  全部の列が文字のときに見出し無しとして読み直す案は採らない。見出しのある文字だけの CSV のほうが多く、その列の名前が `column0` になると、後の判定が列を見つけられない。
- 環境変数の名前は catalog の YAML が決める。よそから来た YAML は、分析者の環境にある変数（認証情報のファイルを指す変数など）を名指しできる。
  DuckDB のファイルでないものは開けずに終わり、中身は記録に出ないので、名指しできることは塞がない。
- 環境変数は、命令を呼んだシェルに無ければ読めない。記録には「読めなかった」とだけ残り、何が足りなかったかは残らない（`connection` の値を出さないため）。

## Alternatives considered

- **DuckDB の encodings 拡張を入れて cp932 を読む** — 拡張はネットワークから入れる。手元のデータソースを流す命令が外へ出ることになる。

## Related

- Epic: [docs/design/epic-40-check-design-against-data.md](../design/epic-40-check-design-against-data.md)（#433）
- Stories: #434
- 関係: [ADR-0094](0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md)、ADR-0006、ADR-0023、ADR-0047
