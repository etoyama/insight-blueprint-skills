# ADR-0098: データの確かめは BigQuery を分析者の環境の `bq` で読み、読む量の見積もりがバイトの上限より下のときだけ流す

## Status

Accepted

## Context

Epic 40（[#433](https://github.com/etoyama/insight-blueprint-skills/issues/433)、[DesignDoc](../design/epic-40-check-design-against-data.md)）の
Story 40.3（[#436](https://github.com/etoyama/insight-blueprint-skills/issues/436)）で決めた。
[ADR-0094](0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md) の 5・6 は、費用のかかるデータソースを、
流す前に見積もりを取り、`.insight/config.yaml` の上限より下のときだけ流すと決めた。上限の単位と見積もりの取り方は Story に回した。
[ADR-0096](0096-the-data-probe-reads-local-sources-with-duckdb-as-a-dependency-of-the-plugin.md) の Negative は、BigQuery の client を plugin にどう入れるかを Story 40.3 に回した。

比較の前提にした事実と、確かめた方法は次のとおり（2026-12-13、手元で試した。コミットしていない）。

- `google-cloud-bigquery` 3.47.2 を空の venv に入れると、26 パッケージ・67MB になった。`grpcio`・`cryptography`・`protobuf` を含む。import に 1.0 秒かかった
  （scratchpad の venv に `uv pip install` で入れて数えた）。
- `bq` CLI 2.1.28 のソース（`platform/bq/frontend/utils.py` の `PrintDryRunInfo`）を読んだ。`--format=json` を付けた dry run は job の JSON をそのまま出し、
  読む量は `statistics.query.totalBytesProcessed`、精度は `totalBytesProcessedAccuracy`（`PRECISE`・`LOWER_BOUND`・`UPPER_BOUND` など）にある。
  サーバーが読む量を返さないことがある、とソースのコメントにある。
- `bq query --maximum_bytes_billed` は、見積もりが値を超える問い合わせを課金せずに失敗させる（Context7 で BigQuery の文書を読んだ）。
  クラスタ化した表では見積もりが上限の側に寄り、実際より多く出る。
- BigQuery は1つの問い合わせの中で、列ごとに読む量を1回だけ数える。全部の列の集計を1つの SELECT にまとめれば、その dry run の読む量が流す問い合わせの全部の量になる。
- この Mac の gcloud は認証が切れていた（`gcloud projects list` が `invalid_grant`）。実際の BigQuery には dry run も流していない。
- `/catalog-register` の BigQuery の見本の `connection` は `provider`・`project_id`・`dataset`・`table` を持つ（`skills/catalog-register/SKILL.md` を読んだ）。
- `design_precheck.record_probe` は `.insight` のフォルダの場所を持つが、`source_probe.probe_source` は分析のリポジトリのルートしか受け取らない。
  `INSIGHT_BASE_DIR` が `.insight` 以外の名前を指すと、ルートから `config.yaml` の場所を復元できない（`skills/_shared/design_files.py` と `design_precheck.py` を読んだ）。

## Problem

- 課題1: plugin の env に BigQuery を読む手段が無い。無ければ、BigQuery を読む分析設計は確かめないまま任せる前の確認に出る（ADR-0094 の A1 の悪い結果）。
- 課題2: 対話エージェントは分析者に聞かずに命令を流す。見積もりと上限のどちらかが外れると、分析者の知らない費用が出る。
- 課題3: plugin は認証情報の値を扱わない（[ADR-0023](0023-catalog-holds-no-credentials.md)、[ADR-0034](0034-credential-check-joins-nested-keys.md)）。
  BigQuery の client の例外の文は、project や表の名前、ときにトークンを含む。
- 課題4: plugin は軽量版である（PRD）。BigQuery を使わない利用者にも依存が入る。

- 課題5: よそから来た catalog は、分析者の認証で読める任意の project の表を名指しできる。対話エージェントは聞かずに命令を流すので、上限を書いた後は、
  その表の列の最小・最大・値の一覧が記録と文脈に入る（push の後の自動のセキュリティレビューの指摘。手元のファイルには ADR-0096 の 6 が同じ線を引いている）。

扱わない範囲: BigQuery のほかの費用のかかるデータソース（Snowflake など。「対応していない」のまま）。返す値の決まり（ADR-0094 の 3 のまま）。

## Decision Analysis

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 見積もりが上限以上のデータソースには、読む問い合わせを1つも送らない | Must | - | - | ADR-0094 の 5、課題2 |
| M2 | 認証情報の値も `connection` の値も、出力・エラーの文・記録に出ない | Must | - | - | 課題3、US-1 AC 3 |
| W1 | 利用者が BigQuery を読むためにすることが少ない | Want | 解決 | 中（Claude の推測） | 課題1 |
| W2 | 認証情報が plugin のプロセスに入らない | Want | 解決 | 高（人間、ADR-0023 の「扱いたくない」） | 課題3 |
| W3 | plugin を入れる全員が入れる量 | Want | 費用 | 中（Claude の推測。ADR-0096 の W3 と同じ） | 課題4 |
| W4 | 実データで確かめる前に、作りが合っている見込み | Want | 費用 | 中（Claude の推測） | 課題1、ADR-0094 の Negative |

- A: `google-cloud-bigquery` を `dependencies` に入れ、プロセスの中の client で dry run と問い合わせを流す。
- B: 分析者の環境の `bq` CLI を subprocess で呼ぶ。plugin は依存を足さない。
- C: `google-cloud-bigquery` を任意で import し、入っていなければ「見積もりを取れない」と記録する。plugin は入れない。
- 何もしない: BigQuery は「対応していない」のまま。

| Must | A | B | C | 何もしない |
|---|---|---|---|---|
| M1 | 満たす（dry run の後に比べ、`maximum_bytes_billed` も付ける） | 満たす（同じ） | 満たす | 満たす（流さない） |
| M2 | 満たす（例外の文を捨てる） | 満たす（stdout と stderr を捨てる） | 満たす | 満たす |

| Want | A | B | C |
|---|---|---|---|
| W1 | 手元の認証（`gcloud auth application-default login`）があれば読める | `bq` が入って認証してあれば読める。`gcloud` を使う分析者はすでに持っている | plugin の env に分析者が自分で入れる手段が無い。実際には読めない |
| W2 | トークンが plugin のプロセスのメモリに入る（client が持つ） | トークンは `bq` のプロセスの中だけにある | A と同じ |
| W3 | 26 パッケージ・67MB。`grpcio` と `cryptography` の wheel が要る | 0 | 0 |
| W4 | API は文書で確かめた（`QueryJobConfig.dry_run`、`total_bytes_processed`、`maximum_bytes_billed`） | 出力の JSON の形を `bq` 2.1.28 のソースで確かめた。版が変わると形が変わりうる | A と同じ |

- 差がつく基準: W2 と W3 は B が上、W4 は A がやや上。W1 は A と B でほぼ同じ（どちらも分析者の手元の認証に頼る）。
- 感度: W4 を高にし、W3 を低にすると A になる。W2 を低にしても、W3 で B のままである。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| A | BigQuery を使わない全員に 67MB と native の wheel が入り、wheel の無い環境で plugin の命令が全部動かなくなる | CI の `uv sync --locked` |
| B | `bq` の版が変わり JSON の形が変わると、見積もりが読めなくなる | 読めなければ「見積もりを取れない」で流さない（安全の側に倒れる）。Epic のゲートで実データで確かめる |
| B | `bq` の初回の対話（既定の project を聞く）で止まる | `--headless` を付け、stdin を閉じ、時間の上限を置く |
| C | 読む処理を作っても、実際に読める利用者がいない | 無い |
| 何もしない | BigQuery を読む分析設計は確かめないまま任せる前の確認に出る | 流さなかった理由を記録に残す |

### 読んでよい project（課題5）

課題5は Story 40.3 の push の後に出た。上の表とは別に比べた（PM の判断、2026-12-13）。

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M3 | 読んでよい範囲を、catalog の YAML からは広げられない | Must | - | - | 課題5、ADR-0096 の 6 |
| W5 | catalog の形と `/catalog-register` の見本を変えない | Want | 費用 | 中（PM） | 課題4 |

- D: `.insight/config.yaml` の `probe.bigquery_projects` に、分析者が読んでよい project を書く。一覧に無い project は `bq` を呼ばない。
- E: DuckDB の `database_path_env` と同じく、表を環境変数で指す形だけを読む。
- F（何もしない）: ADR の Negative に書き、上限を書いた時点で分析者が受け入れたとみなす。

D と E は M3 を満たし、F は満たさない。上限を書くのは費用を決めるためで、どの表を読ませてよいかを決めるためではない。差がつくのは W5 で、E は catalog の見本と構造テストを変える。D を採る。

## Decision

B を採る。決め手は W2 と W3 である（PM と子セッションの判断、2026-12-13。[ADR-0094](0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md) の決定の範囲内）。

1. データの確かめは、`connection.provider` が `bigquery`（大文字と小文字を区別しない）のデータソースを、分析者の環境の `bq` で読む。
   `connection` の `project_id`・`dataset`・`table` が BigQuery の名前の形でなければ「対応していない」と記録し、`bq` を呼ばない。
   job を流す project と認証は `bq` の設定に任せる。plugin は認証情報もトークンも受け取らない。
2. 全部の列の集計を1つの SELECT にまとめる。dry run の読む量（`totalBytesProcessed`）を見積もりとし、精度が `PRECISE` か `UPPER_BOUND` のときだけ使う。精度の欄が無いときは `bq` と同じく `PRECISE` とみなす（外れても、決定の 4 の `--maximum_bytes_billed` が止める）。
   読む量が無い、精度が下限だけ（`LOWER_BOUND`）、`bq` が無い、表の列が読めない、答えの形が読めないときは「見積もりを取れない」（`no_estimate`）と記録し、流さない。
3. 上限は `.insight/config.yaml` の `probe.max_bytes_processed`（データソース1つの問い合わせが読むバイト数）。無ければ0とみなし、どのデータソースも流さない。
   記録の `over_limit` は上限0も必ず書く。`limit: 0` は「上限を決めていない」（config に無い、または0と書いた）と読み、`limit` が1以上なら「上限を超えた」と読む。読み手は記録の値だけで2つを言い分ける。
   0 以上の整数でない値は、命令を断る（書き間違いを別の上限として読まない）。金額ではなくバイトにするのは、dry run が返すのが読む量で、金額は料金の形（オンデマンドか、容量の予約か）と地域で変わるからである。
4. 見積もりが上限より下のときだけ流す。上限以上なら流さず、見積もりと上限を記録に残す（`over_limit`）。流すときは同じ上限を `--maximum_bytes_billed` にも渡し、BigQuery の側でも止める。
5. 流すのは `bq show --schema` と SELECT だけで、書き込み先を指す引数を付けない。数の列の四分位は `APPROX_QUANTILES` の近似で、手元のデータソースの `quantile_cont` と同じ値にはならない。
   値の一覧は、数の列と、数が半分以上の文字の列では BigQuery の中で NULL にして返させない。返った後も、手元のデータソースと同じ決まりで確かめてから記録に入れる。
6. 上限と下の 7 の一覧は `design_precheck.record_probe` が `config_loader.load_probe_config` で読み、`ProbeConfig` として `probe_source` に渡す。
7. 読んでよい project は `.insight/config.yaml` の `probe.bigquery_projects`（project id の一覧）に分析者が書く。無ければ空で、どの BigQuery のデータソースも読まない。
   catalog の `project_id` が名前の形を通った後、一覧と完全に一致しなければ、`bq` を1度も呼ばずに（`bq show` も dry run も流さずに）「一覧に無い project」（`project_not_listed`）と記録する。
   `outside_project` とは分けた。分析者がすることが違う（ファイルを動かすか環境変数で指す、と、config の一覧に足す）ので、記録とページがどちらを直すかを言えるようにする。
8. 流す問い合わせが `bq` に渡した時間（900秒）を超えたら、「読み取りが時間の上限までに終わらなかった」（`timed_out`）と記録する。`bq show` と dry run の時間切れは、2 のとおり `no_estimate` である（Story 40.7 で足した。それまで本番の問い合わせの時間切れは `unreadable` だった）。時間切れで止まるのは `bq` のプロセスだけで、job は BigQuery の側で走り続け、4 の上限までは課金されうる。

## Consequences

### Positive

- plugin を入れる量は変わらない。BigQuery を使う分析者は、すでに持っている `bq` の認証で確かめられる。
- 認証情報もトークンも plugin のプロセスに入らない。
- 見積もりと流す問い合わせが同じ文なので、上限を超えるのに流れるのは、BigQuery 自身の見積もりが外れたときだけである。そこも `--maximum_bytes_billed` が止める。

### Negative

- 実データで確かめないまま出す（この Mac の gcloud の認証が切れていて、人間も確かめない。人間の判断、2026-12-13。ADR-0094 の Negative を書き換えた）。
  `bq` の出力の形が差し替えのテストと違えば、値が欠けるか、間違った集計が記録に入り、対話エージェントがそれを根拠に分析設計を直しうる。
  Story 40.3 のレビューでも、fixture が `TO_JSON_STRING` の実際の書き方と違っていた。確かめは [#441](https://github.com/etoyama/insight-blueprint-skills/issues/441) に回した。
- `bq` の出力の形は CLI の版に依る。形が変わると「見積もりを取れない」になり、誰も気づかないまま流さない記録が続く。
- 上限が 10MB より小さいと、BigQuery の最小の課金単位のために、見積もりが上限より下でも問い合わせが断られ、「読めなかった」と記録される。
- 全部の列を集計するので、幅の広い表は上限を超えやすい。
- job を流す project は `bq` の既定の project で、分析設計ごとに選べない。既定の project が無い環境では「見積もりを取れない」になる。
- 分析者の `~/.bigqueryrc` の `[query]` 節に書き込み先の flag（`--destination_table` など）があると、`bq` はそれを足して流す。決定の 5 は、命令が渡す引数だけを守る。rc を外す（`--bigqueryrc`）と rc に書いた既定の project も外れるので、外さない。
- BigQuery の表が無いときも、認証が切れたときも、`bq` が無いときも、同じ「見積もりを取れない」になり、記録からは区別できない。
- `bq show --schema` と dry run は、上限が0でも流れる（どちらも課金されない）。分析者の認証で BigQuery に要求が届くことは、上限を書かなくても起きる。
- 一覧にある project のビューがほかの project の表を参照していると、分析者の認証でその表まで読む。BigQuery の仕組みで、一覧の照合では塞がない。
- 記録には `bq` が失敗した理由が残らない（失敗の文は表と project の名前を含むので捨てる）。

## Alternatives considered

- **上限を金額で書く** — dry run は読む量しか返さず、金額への換算は料金の形と地域で変わる。換算の表を plugin が持つことになる。
- **一覧に無い project を `outside_project` に含める** — 分析者が直す所が違う。同じ理由では、記録とページがどちらを直せばよいかを言えない。
- **上限が無いときの理由を別に足す（`no_limit`）** — 0とみなして `over_limit` に見積もりと上限0を残せば、分析者は上限を書けばよいことと、どれだけ要るかを同時に読める。理由の種類を増やさずに済む。

## Related

- Epic: [docs/design/epic-40-check-design-against-data.md](../design/epic-40-check-design-against-data.md)（#433）
- Stories: #436
- 関係: [ADR-0094](0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md)、[ADR-0096](0096-the-data-probe-reads-local-sources-with-duckdb-as-a-dependency-of-the-plugin.md)、ADR-0023、ADR-0034
