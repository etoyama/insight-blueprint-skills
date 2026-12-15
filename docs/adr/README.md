# Architecture Decision Records

cross-epic な設計判断・長期制約・`docs/ARCHITECTURE.md` への変更を記録する。
新規は [.claude/rules/adr-template.md](../../.claude/rules/adr-template.md) をコピーし、
確定後この索引に追記する。1ファイル1決定、`NNNN` は4桁ゼロ詰め連番。

| ADR | Title | Status |
|---|---|---|
| [0001](0001-drop-mcp-server-embed-validation.md) | MCPサーバを廃止し、設計書検証を埋め込みライブラリ＋pre-write hook に移す | Accepted |
| [0002](0002-trunk-based-epic-stacking.md) | `dev` を廃止しトランクベース（main）+ stacked Epic に移行する | Accepted |
| [0003](0003-skill-yaml-io-via-design-io.md) | skill の設計書 I/O を design_io ヘルパに集約する | Accepted |
| [0004](0004-open-string-catalog-taxonomy.md) | catalog の taxonomy を open string にする | Accepted |
| [0005](0005-selective-autonomous-chaining.md) | selective autonomous chaining（/analysis-auto driver） | Accepted |
| [0006](0006-plugin-execution-model.md) | plugin execution model（bin ラッパー + env で自己完結） | Accepted（notebook の実行の行は ADR-0045 が改めた。`python` の1段で、marimo を使わない。PyPI の公開は ADR-0047 がやめた） |
| [0007](0007-upstream-judgment-gates.md) | 上流の認識論的判断ゲート（analysis-auto の design ビート化 + data-extraction ゲート） | Accepted |
| [0008](0008-notebook-figure-manifest.md) | notebook 図マニフェスト（verdict.figures[]）で生産者が図の真実を持つ | Accepted |
| [0009](0009-adopt-repo-template-flow.md) | repo-template の開発フローを採用する | Accepted |
| [0010](0010-skill-tdd-structure-tests.md) | skill の TDD は構造テストを先に書くことと読む | Accepted |
| [0011](0011-domain-model-overview-in-architecture.md) | Domain Model の全体図を ARCHITECTURE に置く | Accepted |
| [0012](0012-single-pr-scope.md) | Epic 以外の PR は、定めた振る舞いを変えない変更に限る | Accepted |
| [0013](0013-verdict-metric-optional-items.md) | verdict の指標に、任意の効果量・信頼区間・標本サイズを持たせる | Accepted（区間の項目は ADR-0052 が改めた。新しい verdict は `interval` に種類つきで書く） |
| [0014](0014-analysis-design-decision-context.md) | 分析設計に、任意の決定の文脈を入れ子の型で持たせる | Accepted |
| [0015](0015-host-connectors-for-optional-features.md) | 不変条件を「同梱しない」と書き、ホストのコネクタは任意の機能に限って使う | Accepted |
| [0016](0016-approval-before-external-send.md) | skill が `.insight/` の中身を外部へ送るときは、KEEP ゲートで承認を待つ | Accepted |
| [0017](0017-plugin-variables-not-in-bash-env.md) | plugin の変数は skill の本文で使い、bin ラッパーは自分の場所から plugin のルートを求める | Accepted |
| [0018](0018-catalog-io-omits-connection-by-default.md) | `catalog_io` は、頼まれない限りデータソースの `connection` を返さない | Accepted |
| [0019](0019-report-source-text-escaped-and-checked.md) | レポートに写すデータ由来の文は、削らずエスケープし、できたレポートをコードで検査する | Accepted（検査と手順の置き場は ADR-0040 が、エスケープする文字は Epic 29 が改めた） |
| [0020](0020-design-declares-sources-in-source-ids.md) | 分析設計が使うデータソースは `source_ids` に宣言し、下流の skill はそこだけを読む | Accepted（Context の「model の形は公開の契約」は ADR-0047 が改めた） |
| [0021](0021-default-package-allowlist.md) | パッケージ許可リストが無いときは、plugin の既定の許可リストを使う | Accepted（ファイルがあるときの扱いは ADR-0027 が改めた。既定の許可リストの中身は ADR-0046 が改め、marimo を外した） |
| [0022](0022-connection-reaches-only-the-notebook.md) | `connection` の値をモデルの文脈に入れるのは `/analysis-notebook` だけにする | Accepted |
| [0023](0023-catalog-holds-no-credentials.md) | catalog は認証情報を持たない | Accepted（入れ子のキーの判定と拒む語は ADR-0034 が改めた。Context の「model の形は公開の契約」は ADR-0047 が改めた） |
| [0024](0024-question-tree-yaml-and-generated-html.md) | 論点ツリーの正本は YAML に置き、表示は正本から生成する HTML にする | Accepted |
| [0025](0025-cited-answers-checked-after-writing.md) | モデルが書く答えは記録を引用させ、書いた後に検査する | Accepted |
| [0026](0026-analysis-auto-walks-the-question-tree.md) | 分析者の入口を `/analysis-auto` ひとつにし、論点ごとに巡回させる | Accepted（レポートとアップロードの段は ADR-0040 が消した） |
| [0027](0027-default-allowlist-always-allowed.md) | 既定の許可リストは常に許し、パッケージ許可リストのファイルはそこにパッケージを足す | Accepted（既定の許可リストの中身は ADR-0046 が改め、marimo を外した） |
| [0028](0028-hearing-is-its-own-journal-event.md) | 人に聞いた答えは、journal の出来事 `hearing` として残す | Accepted |
| [0029](0029-analyzing-reaches-conclusion-directly.md) | analyzing から結論の status へ直接遷移できるようにする | Accepted |
| [0032](0032-marketplace-serves-the-release-tag.md) | marketplace は plugin をリリースのタグから配る | Accepted（publish の失敗でタグを打ち直す決まりは ADR-0047 が改めた。タグは動かさず、版を上げる） |
| [0033](0033-derived-design-inherits-the-nodes-of-its-source.md) | 派生の分析設計は、派生元が結ばれている論点に聞かずに結ぶ | Accepted |
| [0034](0034-credential-check-joins-nested-keys.md) | 認証情報の判定は、入れ子のキーを親とつないで見て、`authorization` と `sas` を名前全体で拒む | Accepted |
| [0035](0035-handoff-trial-records-keep-their-score.md) | 引き継ぎの試行の記録は、その時点の鍵での採点として残し、CI で採点し直さない | Accepted |
| [0036](0036-design-note-is-a-generated-page-per-design.md) | 分析ノートは、分析設計ごとにコードが生成し、論点ツリーの HTML の中に並べる | Accepted（レポートを残すこととレポートへのリンクは ADR-0039 が改めた。cell の形（`@app.cell`）と notebook の HTML の書き出しは ADR-0045 が改めた。cell は `# %% <名前>` で区切り、notebook の HTML は書き出さない） |
| [0037](0037-tree-upload-sends-the-design-notes.md) | `/tree-upload` は、分析ノートを含む論点ツリーの HTML を、1ファイルのまま Artifact に送る | Accepted |
| [0038](0038-designdoc-draft-checks-whole-and-mockup.md) | DesignDoc 初版では、全体の整合を確かめ、成果物の見本を見せてから承認を求める | Superseded by FLOW-0005 |
| [0039](0039-report-is-the-final-report-of-a-theme-written-by-code.md) | レポートは、テーマの最終報告として、コードが論点ツリーと分析設計の記録から書く | Accepted |
| [0040](0040-report-export-sends-the-report-to-claude-docs.md) | `/report-export` がレポートを Claude Docs へ export し、古いレポートの skill と `report_check` を消す | Accepted |
| [0045](0045-notebook-is-plain-python-with-percent-cells.md) | notebook は `# %%` で cell を区切る素の Python にし、marimo の書式をやめる | Accepted |
| [0046](0046-marimo-leaves-the-plugin-env-and-the-default-allowlist.md) | plugin の env と既定の許可リストから marimo を外す | Accepted |
| [0047](0047-stop-publishing-to-pypi.md) | `insight-blueprint-lineage` を PyPI に公開するのをやめ、`/data-lineage` を plugin の env で走らせる | Accepted |
| [0048](0048-intent-decides-the-form-and-the-end-of-a-design.md) | 分析の意図が、分析設計の形と終わり方を決める | Accepted（意図を変えられる間の境目は ADR-0053 が改めた。状態ではなく、分析の印で区切る） |
| [0049](0049-legacy-exploration-stays-readable-and-is-marked.md) | 旧形式の探索は読めるままにし、印を付ける | Accepted |
| [0050](0050-exploration-keeps-values-and-confirmation-fixes-its-criterion.md) | 探索は予想を持たずに測った値を残し、検証は基準を分析設計に書く | Accepted（primary の指標が写すのは支持の線と棄却の線だと ADR-0052 が改めた。基準が空でないことは、`analyzing` に入るときに確かめると ADR-0053 が改めた） |
| [0051](0051-designs-nest-under-their-question-and-state-is-worded-by-role.md) | 論点ツリーは分析設計を論点の下の枝に出し、状態を役割つきの言葉で言う | Accepted |
| [0052](0052-verdict-holds-two-lines-a-judgment-an-interval-kind-and-groups.md) | verdict の指標は、支持の線と棄却の線、指標の判定、値の区間の種類、群の行を持つ | Accepted |
| [0053](0053-a-started-confirmation-keeps-its-hypothesis-criterion-and-intent.md) | 分析を始めた検証の分析設計は、検証仮説・判定の基準・意図を変えない | Accepted |
| [0054](0054-review-covers-the-result-and-its-comments-reach-the-reader.md) | review は結果も対象にし、review コメントを分析ノートと論点ツリーに出す | Accepted |
| [0055](0055-the-root-question-is-shown-as-the-subject.md) | 分析者に見せる言葉を内側の用語と分け、「根の問い」を「主題」と呼ぶ | Accepted |
| [0056](0056-answer-changes-are-derived-from-cites-and-shown-on-both-cards.md) | 答えの変化は引用の差から導き、上の論点と先の論点の両方のカードに出す | Accepted |
| [0057](0057-a-question-without-a-design-shows-the-progress-below-it.md) | 分析設計を直接結ばない論点は、下の論点の進捗を数で出す | Accepted |
| [0058](0058-a-tree-decision-may-cite-the-events-behind-its-reason.md) | ツリーの決定は、理由の根拠にした出来事を引用できる | Accepted |
| [0059](0059-the-handoff-trial-has-a-second-scenario-and-a-sixth-question.md) | 引き継ぎの試行に、2本目の合成シナリオと6つ目の問いを足す | Accepted |
| [0060](0060-a-trial-record-names-the-model-that-read.md) | 試行の記録は、読み手が Claude ならモデルの ID を持つ | Accepted |
| [0061](0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md) | 論点ツリーの決定は一緒に任せた論点を持てて、分析の段階は記録から導く | Accepted |
| [0062](0062-only-the-dialogue-agent-writes-shared-records-and-read-to-write-is-locked.md) | 論点ツリーと分析設計は対話エージェントだけが書き、読んでから書くまでをロックする | Accepted |
| [0063](0063-designs-to-hand-over-are-saved-then-read-side-by-side-on-the-page.md) | 任せる分析設計は先に保存し、ページで横に並べて読む | Accepted |
| [0064](0064-a-handed-over-analysis-asks-before-changing-what-was-read-and-can-be-stopped.md) | 任せた分析は、読んだ内容を変える前に聞き、1つずつ止められる | Accepted |
| [0065](0065-ids-and-reflection-rounds-are-not-counted-as-numbers.md) | ツリーの検査は、id と振り返りの回を数として数えない | Accepted |
| [0066](0066-a-design-may-state-its-population-grain-and-denominator.md) | 分析設計は、対象・粒度・分母を持てる | Accepted |
| [0067](0067-the-hook-keeps-the-journal-marks-of-design-io.md) | 検証 hook は、journal の印を design_io が書いたとおりに保つ | Accepted |
| [0068](0068-an-answer-statement-may-be-the-analysts-view.md) | 現時点の答えの文は、分析者の見立てとして書ける（ADR-0025 の一部を改訂） | Accepted |
| [0069](0069-evidence-is-recommended-and-results-shown-before-are-folded.md) | 根拠はエージェントが理由を添えて推奨し、前の回に見せた結果はたたむ | Accepted |
| [0070](0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md) | 計算の点検を、分析者が読む前に済ませる | Accepted |
| [0071](0071-a-difference-is-shown-before-reading-and-the-review-of-a-result-is-narrowed.md) | 食い違いは読む前に見せて聞き、結果のレビューは解釈と交絡に絞る | Accepted |
| [0072](0072-the-output-decides-what-the-chat-and-the-screens-say.md) | チャットと画面が同じことを言うときは、命令の出力が決め、SKILL はそれを出す | Accepted |
| [0073](0073-a-checked-draft-may-be-shown-before-it-is-written.md) | 検査を通った答えの下書きは、書く前に分析者に見せてよい（ADR-0025 の読み方を定める） | Accepted |
| [0074](0074-the-draft-is-shown-in-the-one-question-before-writing.md) | 答えを書く前の問いに下書きを並べ、1つの問いで聞く | Accepted |
| [0075](0075-answer-dry-run-checks-without-writing-and-gives-what-is-shown.md) | 書かずに検査する道は `tree_io answer --dry-run` に置き、見せる文はその出力から取る | Accepted |
| [0076](0076-a-contradicting-result-is-placed-by-its-direction-to-the-answer.md) | `contradicts` の分析結果は、論点の答えへの向きで引く種類を決める | Accepted |
| [0077](0077-a-question-to-the-analyst-says-first-what-it-decides.md) | 分析者に聞く問いは、何を決めるかを先に言う | Accepted |
| [0078](0078-the-theme-reflection-asks-the-strength-of-each-sentence-on-one-screen.md) | テーマの振り返りは、文ごとに強さを選ぶ1つの画面で聞く（ADR-0068 の 4、ADR-0069 の 5、ADR-0074 の 2〜4・7 を改める） | Accepted |
| [0079](0079-an-answer-statement-holds-the-strength-the-analyst-chose.md) | 答えの文は、分析者が選んだ強さの印を持つ | Accepted |
| [0080](0080-an-analysis-not-used-yet-keeps-its-reason-and-does-not-hold-the-walk.md) | まだ使わない分析は理由を残し、巡回を止めない（ADR-0061 の 5・6 を改める） | Accepted |
| [0081](0081-the-proposal-of-a-round-is-kept-in-one-file-and-left-out-of-the-upload.md) | この回の案は1つのファイルに持ち、アップロードでは話す言葉と想定問答を外す（ADR-0063 の 7 を改める） | Accepted |
| [0082](0082-existing-questions-take-the-shape-in-the-epic-that-rewrites-them.md) | 今ある問いは、その問いを書き換える Epic で形を揃える（ADR-0077 の Decision 4 を決め直す） | Accepted |
| [0083](0083-the-glossary-holds-the-words-shown-to-the-analyst-for-every-term.md) | 分析者に見せる言葉は、用語集が用語ごとに持つ | Accepted |
| [0084](0084-run-the-whole-test-suite-in-parallel-with-pytest-xdist.md) | テスト全体は pytest-xdist で並列に走らせる | Accepted |
| [0085](0085-the-agent-answers-the-gates-the-analyst-delegated.md) | 分析者が任せた範囲の KEEP ゲートでは、対話エージェントが答えて巡回を続ける（ADR-0005 と ADR-0071 の 2・3 を改める） | Accepted |
| [0086](0086-delegation-and-reasons-are-kept-in-one-file-per-theme.md) | 任せた範囲と任された判断の理由は、テーマに1つの任せた記録に置く | Accepted |
| [0087](0087-a-delegated-agent-may-choose-stated.md) | 任されたエージェントは強さを「言える」まで選べる（ADR-0079 を改める） | Accepted |
| [0088](0088-the-check-before-handing-over-is-delegated-after-a-review.md) | 任せる前の確認は、書いていないエージェントのレビューを通して任せられる（ADR-0007 を改める） | Accepted |
| [0089](0089-a-delegated-analysis-with-a-flagged-result-is-not-used-yet.md) | 任された分析で結果のレビューが分母・粒度・主指標に触れたら、任されて「まだ使わない」にする（ADR-0080 を改める） | Accepted |
| [0090](0090-run-a-flow-across-stories-end-to-end-before-the-gate.md) | Story をまたぐ流れは、Epic のゲートの前に端から端まで通す | Accepted |
| [0091](0091-review-again-after-fixing-findings.md) | レビューの指摘は主張を減らして直し、最新のコミットにレビューを回し直して「マージ可」を得てから人間に渡す | Accepted |
| [0092](0092-every-pr-changing-the-plugin-writes-a-changelog-line.md) | plugin を変える PR は、単発の PR も CHANGELOG に行を書く。CI で確かめ、利用者に効かない PR はラベルで外す | Accepted |
| [0093](0093-the-dialogue-agent-may-see-the-data-before-the-check-but-not-the-answer.md) | 任せる前の確認の前に、対話エージェントはデータを見てよい。分析設計が答える値だけは計算しない（ADR-0007 と ADR-0063 を改める） | Accepted |
| [0094](0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md) | データの確かめは、plugin の命令が `connection` を自分の中で読み、データソースの列ごとの集計だけを返す | Accepted |
| [0095](0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md) | データとの食い違いは対話エージェントが直し、範囲を変えた分析設計は、分析者が任せていなければ分析者に残す（ADR-0088 と ADR-0085 を改める） | Accepted |
| [0096](0096-the-data-probe-reads-local-sources-with-duckdb-as-a-dependency-of-the-plugin.md) | データの確かめは手元のデータソースを duckdb で読み、duckdb を plugin の依存に入れる | Accepted |
| [0098](0098-the-data-probe-reads-bigquery-through-the-analysts-bq-below-a-limit-of-bytes.md) | データの確かめは BigQuery を分析者の環境の `bq` で読み、読む量の見積もりがバイトの上限より下のときだけ流す | Accepted |
| [0099](0099-each-module-of-the-plugin-stays-at-or-under-1000-lines.md) | plugin の各モジュール（`skills`・`src`・`hooks` の Python）を1000行以下に保ち、構造テストで確かめる。`tests/` は対象にしない | Accepted |
| [0100](0100-the-run-command-alone-writes-the-record-of-the-runs.md) | notebook の実行は実行の命令（`design_io run`）を通り、実行の記録（`{id}_runs.yaml`）は命令だけが足す。hook は Write と Edit を止め、Bash は止めない。直す前の実行の notebook は写しに持ち、命令と notebook は一時フォルダで値を渡す | Accepted |
| [0101](0101-the-data-scope-declares-invariants-in-typed-optional-keys-left-out-of-the-digest.md) | データの範囲は不変条件の宣言を型つきの任意のキーで持ち、省いたキーは digest に入らない。知らないキーは残す。集約の種類の機械で読める値は `ratio`・`mean`・`sum`・`count`（ADR-0095 の 3 の数え方のキーに2つ足す） | Accepted |
| [0102](0102-the-run-command-tells-the-kinds-an-agent-may-fix.md) | 実行エージェントが分析者に聞かずに直してよいのは、notebook の差分が F1〜F3 だけに当たるとき。種類は実行の命令が `ast` で読んで決め、分析者が答えた後かは journal の `reflect` と実行の時刻から読む。直しをやめる理由は命令が `stop_fixing` に出す。走らせる手順は全部 `design_io run` を呼ぶ（ADR-0071 の 5 を改める） | Accepted |
| [0103](0103-a-delegated-conclusion-waits-for-numbers-that-held.md) | 任された結論は、点検の数の確かめが食い違いになる分析に書かない。`design_io conclude-delegated` が点検と同じ読みで拒み、対話エージェントは理由「数の確かめ: {note}」で「まだ使わない」にする。「計算し直させる」と答えた分析は、渡し直す前に答えを `reflect` として書く（ADR-0089 の 2 を広げる） | Accepted |
| [0104](0104-the-check-runs-a-notebook-of-local-sources-again-first.md) | 計算の点検の最初の段で、手元のデータソース（CSV、DuckDB）だけを読む notebook を `design_io run-again` で同じ入力でもう1回走らせ、verdict が同じかを層 D として記録する。手元でないデータソースを読む分析は実行ごとに層 D を確かめられないと記録する（ADR-0070 の 1 を改める） | Accepted |

- ADR-0001〜0008 は旧形式のまま残す。ADR-0009 からは新形式（Problem と Decision Analysis の節を持つ）で書く。
- 開発フローの決定の出典は [flow/](flow/README.md) にある。repo-template の ADR のコピーで、`FLOW-000N` と表記する。
  このリポジトリで行った決定は、フローに関するものも含めてこの索引に載せる。
