# Ubiquitous Language: 仮説駆動の分析

<!-- 本書はユビキタス言語の正本（FLOW-0002）。文書・会話・コード・テスト・図は、この表の語だけを使う。
     AI は文書やコードを書く前に本書を読む。表にない概念を使うときは、同じ PR で表に足す。
     用語の改名・意味の変更は ADR を伴う。 -->

## Context

仮説駆動の分析。分析者が問いを立てて分析設計を書き、データで答えて結論を出し、配布するまでを扱う。
分析には探索と検証がある。探索は問いを測って答え、判定しない。検証は検証仮説と判定の基準を先に置き、データで判定する。
ドメインの語だけを載せ、実装の名前（`validate.py`、`design_io` など）と削除済みの機能の語は載せない
（[epic-11 の D4](design/epic-11-repo-template-compliance.md#decision-ubiquitous-language-first-editiond4)）。

## Terms

<!-- 1行1語。定義に出てくる語も、この表の語で書く。
     「使わない言い換え」は yomiyasu の flag.txt と検査スクリプトの元になる。
     「分析者に見せる言葉」は、見せる言い方、「使わない。」と言い換え、「そのまま使う」のどれか（ADR-0083）。
     用語を足すときは、この列も同じ変更で埋める。空欄は tests/docs/test_canonical_docs.py が拒む。
     初出は、その語を導入した Epic の DesignDoc か ADR。 -->

「初出」の「fork 前」は [insight-blueprint](https://github.com/etoyama/insight-blueprint) から引き継いだ語を表す。
「コード上の名前」は `tests/docs/test_canonical_docs.py` が `src/` と `skills/` に実在することを確かめる。

| 用語 | コード上の名前 | 定義 | 使わない言い換え | 初出 | 分析者に見せる言葉 |
|---|---|---|---|---|---|
| 分析設計 | `AnalysisDesign`、`{id}_hypothesis.yaml` | 1つの問いにどう答えるかを書いた記録。探索は探索の問いを、検証は検証仮説を持つ。手法・指標・説明変数・図の仕様を持つ。id（`{theme}-H{nn}`）の `H` は分析設計の通し番号の記号で、ファイル名の `_hypothesis` と同じく、分析設計の形を表さない | 設計書、design document、hypothesis（分析設計そのものを指すとき） | fork 前、[ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md) | そのまま使う（レポートでは「分析」） |
| 仮説 | `hypothesize` | 問いに先に置く仮の答え。journal の `hypothesize` が記録する。探索で見つけたことから生まれ、次の論点や検証の分析設計のもとになる。分析設計の項目は検証仮説と呼ぶ | — | fork 前、[ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md) | そのまま使う |
| 検証仮説 | `hypothesis_statement` | 検証の分析設計が判定する、問いへの仮の答えの文。分析の前に置き、判定の基準は primary の指標の `comparison` に文で書く。分析の印が付いた後は、検証仮説も primary の指標の `target`・`comparison`・`tier` も変わらない。探索の分析設計は持たない | 仮説（分析設計の項目を指すとき） | [ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md)、[ADR-0050](adr/0050-exploration-keeps-values-and-confirmation-fixes-its-criterion.md)、[ADR-0053](adr/0053-a-started-confirmation-keeps-its-hypothesis-criterion-and-intent.md) | そのまま使う |
| 仮説の背景 | `hypothesis_background` | 検証仮説を置いた理由と前提 | — | fork 前、[ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md) | 背景 |
| 探索の問い | `exploration_question` | 探索の分析設計が測って答える問いの文。論点ツリーの無いテーマでも、何に答えるかを分析設計だけで読めるように持つ。検証仮説と `next_action` は持たない | 問い（分析設計の項目を指すとき） | [ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md) | そのまま使う |
| 探索の問いの背景 | `exploration_background` | 探索の問いを立てた理由と前提 | — | [ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md) | 背景 |
| 分析設計の形 | `DesignForm` | 分析の意図と項目から導く分析設計の区別。探索（`exploration`）・検証（`confirmation`）・旧形式の探索（`legacy_exploration`）の3つで、保存しない。検査・遷移・表示は形を見て分ける | — | [ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md) | 使わない。意図の言葉（探索、検証、探索（旧形式）、探索と検証（旧形式））を出す |
| 旧形式の探索 | `legacy_exploration` | 分析の意図が探索（`exploratory`）なのに検証仮説を持つ分析設計。分析設計の形が意図で決まる前に作られた。読めて、検証と同じ検査と遷移で判定で終わり、意図は「探索（旧形式）」と出す。新しく作れない。検証仮説とその背景が書かれていれば、`confirmatory` に直すことはどの状態でもできる | — | [ADR-0049](adr/0049-legacy-exploration-stays-readable-and-is-marked.md) | そのまま使う |
| 状態 | `DesignStatus` | 分析設計がライフサイクルのどこにいるか。`VALID_TRANSITIONS` の遷移でだけ変わる | ステータス | fork 前 | そのまま使う |
| terminal status | `explored`、`supported`、`rejected`、`inconclusive` | 結論を出した分析設計の状態。これ以上遷移しない。探索は `explored` でだけ終わり、判定しない。検証と旧形式の探索は判定の3つ（`supported`・`rejected`・`inconclusive`）でだけ終わる | 終端状態 | fork 前、[ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md) | そのまま使う |
| 分析の意図 | `AnalysisIntent` | 探索（`exploratory`）・検証（`confirmatory`）・両方（`mixed`）の区別。分析設計の形を決める。`mixed` は新しく作れない。保存済みの `mixed` は検証として読む。意図を変えられるのは分析の印が付く前だけで、分析を始めた後は派生で別の意図の分析設計を作る。例外は旧形式の探索を `confirmatory` に直すことで、どの状態でもできる | — | fork 前、[ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md)、[ADR-0053](adr/0053-a-started-confirmation-keeps-its-hypothesis-criterion-and-intent.md) | 意図 |
| 分析の印 | `analysis_started_at`、`analysis_started` | 分析設計が初めて `analyzing` か terminal status に入ったときに残る時刻。一度付いたら消えず、結果の review で `in_review` に戻っても残る。印の無い保存済みの記録は、状態が `analyzing` か terminal status なら分析を始めたものとして読む | — | [ADR-0053](adr/0053-a-started-confirmation-keeps-its-hypothesis-criterion-and-intent.md) | 使わない。「分析を始める前」「分析を始めた後」と言う |
| 手法 | `Methodology` | 探索の問いに答えるか、検証仮説を判定するのに使う統計手法とパッケージと選んだ理由。手法名は空にできない | — | fork 前 | そのまま使う |
| 決定の文脈 | `DecisionContext`、`decision_context` | 分析設計が任意で持つ、誰が（`decision_maker`）何を決めるための分析か（`decision`）の組。あるときは両方が空でない | 意思決定コンテキスト | [ADR-0014](adr/0014-analysis-design-decision-context.md) | そのまま使う |
| 指標 | `Metric` | 探索では問いに答えるために、検証では検証仮説を判定するために測る量 | — | fork 前、[ADR-0050](adr/0050-exploration-keeps-values-and-confirmation-fixes-its-criterion.md) | そのまま使う |
| 指標の優先度 | `MetricTier` | 主（`primary`）・副（`secondary`）・ガードレール（`guardrail`） | — | fork 前 | 区分 |
| 説明変数 | `ExplanatoryVariable` | 結果を説明するために使う変数 | — | fork 前 | そのまま使う |
| 因果の役割 | `VariableRole` | 説明変数が処置・交絡・共変量・操作変数・媒介のどれか | — | fork 前 | 役割 |
| 図の仕様 | `ChartSpec`、`ChartIntent` | 分析設計で描くと決めた図と、その図で見たいこと（分布・相関・推移・比較） | — | fork 前 | そのまま使う |
| 派生 | `parent_id`、`branch`、`link-derived` | 既存の分析設計から別の分析設計を作ること。探索で見つけたことを検証するときと、分析の後に意図を変えるときも派生で作る。子は親を `parent_id` で指す | — | fork 前、[ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md) | そのまま使う |
| review | `/analysis-review`、`ReviewBatch` | 分析設計を読み、コメントと状態の遷移を1つの review batch として記録すること。分析の後は、notebook・verdict・図も読む（結果の review） | — | [epic-06](design/epic-06-analysis-review.md)、[ADR-0054](adr/0054-review-covers-the-result-and-its-comments-reach-the-reader.md) | そのまま使う（節の見出しと skill の文では「レビュー」） |
| review batch | `ReviewBatch`、`{id}_reviews.yaml`、`after_analysis_started` | 1回の review のコメントの束。状態の遷移を1回だけ起こす。分析を始めた後に書かれたかどうかを、書かれた時点で持つ。保存済みの review batch は持たない | — | fork 前、[ADR-0054](adr/0054-review-covers-the-result-and-its-comments-reach-the-reader.md) | そのまま使う |
| review コメント | `BatchComment` | review batch の中の1件の指摘。分析設計の節か、結果（`notebook`・`verdict`・`figures`）を指せる | — | fork 前、[ADR-0054](adr/0054-review-covers-the-result-and-its-comments-reach-the-reader.md) | そのまま使う |
| revision | `/analysis-revision`、`{design_id}_revision.yaml` | review コメントに分析設計を直して応えること。その対応の追跡 | — | fork 前 | 指摘に対応する（状態の言葉は「修正待ち」） |
| journal | `/analysis-journal`、`{id}_journal.yaml` | 分析中の推論を出来事として積む記録 | 分析ログ | fork 前 | そのまま使う |
| journal の出来事 | `observe`、`hypothesize`、`evidence`、`hearing`、`question`、`decide`、`reflect`、`conclude`、`branch` | journal の1件。種類は観察・仮説・証拠・人に聞いた答え・問い・決定・振り返り・結論・派生 | — | fork 前、[ADR-0028](adr/0028-hearing-is-its-own-journal-event.md) | そのまま使う（答えが根拠にしたものは「分析結果」で、`hearing` は「人に聞いた答え」。レポートでは「記録」） |
| 未解決の問い | `metadata.resolves` | journal の `question` のうち、どの `conclude` の `metadata.resolves` にも id が挙がっていないもの。分析者の答えが付いた分析者への確認は数えない | オープンクエスチョン | [epic-14](design/epic-14-report-template-gaps.md) | そのまま使う |
| 分析者への確認 | `asks_analyst`、`ask-analyst` | 任せた分析が、任せる前に分析者が読んだ内容を変えないと進めないときに、分析がデータを読む前に分析者へ聞くこと。journal の `question` に `metadata.asks_analyst` の印を付けて書く。印を持つ出来事を手で足す・消す・書き換えることは、検証 hook が止める。書けるのは分析の段階が進行中の分析だけである。答えの付いていない確認がある分析設計は、終わりの状態へ移せない（`transition`・`update`・`review-batch`） | — | [ADR-0064](adr/0064-a-handed-over-analysis-asks-before-changing-what-was-read-and-can-be-stopped.md) | 確認したいこと |
| 分析者の答え | `answers`、`answer-analyst` | 分析者への確認に、分析者が返した答え。journal の `decide` に、どの確認への答えかを `metadata.answers` に持って書く。1つの確認に答えは1つで、止めた分析には書けない | — | [ADR-0064](adr/0064-a-handed-over-analysis-asks-before-changing-what-was-read-and-can-be-stopped.md) | あなたの答え |
| 任せる範囲 | `DelegationScope`、`DelegatedGate`、`tree_io delegate`、`tree_io end-delegation` | 分析者が席を外す前に、対話エージェントに任せると選んだ判断と、どこで任せるのを終えるか。選べる判断は、任せる前の確認（`handover_check`）、分析の終え方（`endings`）、主題への答えの強さ（`strength`）、次に調べる論点（`next_question`）の4つと、データに合わせて分析の範囲を直すこと（`scope_fix`）。`scope_fix` は任せる前の確認と一緒にだけ選べる。`scope_fix` の判断は書かれない。`scope_fix` を任せていると、任せる前の確認の判断が、範囲を変えた印を持つ分析設計も対象にする。終わりの条件（`until`）は、主題への答えを出すまで（`subject_answered`。範囲を始めた後に書いた主題の答えに「まだ決められないこと」が無くなるまで）、回の数（`rounds`。範囲を始めた後の論点ツリーの決定の数）、時刻（`time`）のどれか。任せた記録に残り、巡回の現在地が `delegation`（`state`・いま効いている `gates`・`until`）で返す。効いているかは保存せず、読むたびに導く。チャットの言葉だけでは任せたことにならない。分析者はいつでもやめられる。最初の決定の無いテーマでは任せられない | 委任 | [ADR-0085](adr/0085-the-agent-answers-the-gates-the-analyst-delegated.md)、[ADR-0095](adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md) | 任せる判断 |
| 任せられない判断 | — | 任せる範囲に関わらず、分析者に聞いて止まる判断。外へ送ること、premortem の `HARD_BLOCK` と `HIGH`、宣言したデータソースの外への通信と allowlist 外のパッケージ、データソースの登録、論点を区切ること、主題そのものを見直すこと、分析者への確認。止まっている間、待つのはその判断に関わる分析だけで、ほかの分析と任されたゲートは進む | — | [ADR-0085](adr/0085-the-agent-answers-the-gates-the-analyst-delegated.md) | 任せても止まること |
| 任せた記録 | `Delegation`、`{theme_id}_delegation.yaml` | テーマに1つの、任せる範囲と任された判断の記録。追記だけで、専用の命令（`tree_io delegate`・`tree_io end-delegation`・`tree_io judge`）だけが書く。任せる範囲を始めた順に持ち、効くのは最後の1つだけ。任された判断は、書かれたときの任せる範囲の下に持つ。任せ直すと、前の範囲を終わらせて新しい範囲を足す。Write/Edit での手書きは、検証 hook が中身を読まずに全部止める | 委任ログ | [ADR-0086](adr/0086-delegation-and-reasons-are-kept-in-one-file-per-theme.md) | 使わない。「任せていた間に決めたこと」と言う |
| 任された判断 | `DelegatedJudgment`、`ScopeChanged`、`scope_changes`、`tree_io judge`、`delegated`、`design_io conclude-delegated` | 任せる範囲の中で、対話エージェントが分析者の代わりに答えた判断。理由を必ず持つ。id は `{theme_id}-J{nn}`。対象は、分析の終え方と任せる前の確認では分析設計、強さでは確定が書く回、次に調べる論点では論点。任されて「まだ使わない」にした判断は、分析の終え方の判断として書く。任せる前の確認の判断は、範囲を変えた印を持つ対象ごとに、範囲の直し（`scope_changes`。欄と、直す前と後の値）を持つ。値は `tree_io judge` が設計の事前確認の記録から写し、対話エージェントは書かない。journal の出来事、答えの文、論点ツリーの決定は、任された判断の id を指す印（`delegated`）を持ち、その記録が任されて決めたものだと分かる。印は `design_io conclude-delegated`・`design_io not-used-yet`・`tree_io confirm`・`tree_io decide` だけが書き、任せた記録にその判断があり、任せる範囲が効いているときだけ書ける。手で足す・消す・書き換えることは、検証 hook が止める。印が指す判断が任せた記録に無いと、ツリーの検査が報告する（`unknown-judgment`） | 代理判断 | [ADR-0086](adr/0086-delegation-and-reasons-are-kept-in-one-file-per-theme.md)、[ADR-0095](adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md) | 任されて決めたこと |
| 判断の理由 | `JudgmentReason` | 任された判断が持つ、課題（`problem`）、比べた案（`options`。2つ以上）、決め手（`deciding_criterion`）、引用（`cites`）。同じ回で同じ形の判断は1つの理由にまとめられる（束。1つの判断が対象を複数持つ）。引く数は、引用した journal の出来事にあるものに限る。引用の無い理由も検査を受け、違反があれば `tree_io judge` は何も書かない | — | [ADR-0086](adr/0086-delegation-and-reasons-are-kept-in-one-file-per-theme.md) | そのまま使う |
| 判断の確かめ | `JudgmentCheck`、`CheckPoint`、`Counted`、`checks`、`held_back`、`left_for_analyst`、`ask_analyst`、`AskWhy`、`held`、`still_held`、`read_first` | 任された判断の対象を、その対象を書いていないエージェントが確かめた結果。任せる前の分析設計のレビュー（`design_review`。任せる前の確認の判断が、分析設計ごとに必ず持つ）、結果のレビュー（`result_review`。分析の終え方の判断が持ち、任された結論はこれが通り、計算の点検の数の確かめが食い違わないときだけ書ける。ADR-0103）、答えの下書きの穴探し（`hole_hunt`。主題への答えの強さの判断が、回ごとに必ず持つ。同じ証拠から別の読み方ができないか、文が引用した証拠の範囲を超えていないかを探す）の3つ。見つけた点を持ち、レビューの点ごとに分母・粒度・主指標のどれに触れるか（`touches`）をエージェントが書く。任せる前のレビューの点は、分析設計の期間や対象が論点に答えなくなること（`scope`）にも触れられる。任せる前のレビューは、設計の事前確認の記録（データの確かめの値と、直す前と後）を分析設計と照らす。範囲を変えた分析設計は `tree_io handover` の `scope_changed` から読み、直した分析設計が結んだ論点に答えなくなる点を挙げる。記録から分析設計が答える値は計算しない。穴探しの点（穴）は数えるものに触れない。通ったかは書かず、点から読む。レビューは分母・粒度・主指標・範囲に触れる点が無ければ通り、穴探しは穴が1つも無ければ通る（点が無ければ、見つからなかったと読む）。どれかが通らなかった判断は `held` で、穴があっても巡回は止まらない。`tree_io judge` が判断と一緒に書き、通らなかった対象を `held_back` で返す。任せる前の確認で通らなかった分析設計は任せずに実行前のまま残り（`tree_io handover` の `left_for_analyst`）、分析者に聞くまで、その回は終わらない。`tree_io handover` の `ask_analyst` は、任せる前の確認が任されていても分析者に聞く分析設計を、理由（`why`）と一緒に挙げる。理由は、レビューが止めた（`left_for_analyst`）と、範囲を変えた印を持ち、範囲を直すことが任されていない（`scope_changed`）の2つ。`tree_io judge` は、挙がった分析設計を対象にした任せる前の確認の判断を断る。設計の事前確認が済んでいない分析設計を対象にした判断も断る。結果のレビューで通らなかった分析は、任されて「まだ使わない」にし、理由に点を書く。戻ったときの画面（論点ツリーの HTML の節「任されて決めたこと」）は、範囲を直して任せた分析設計の判断を最初に並べて直す前と後を出し、次に通らなかった判断と、任されて「まだ使わない」にした判断と、任されて任せた分析設計を並べ、ほかの判断をたたむ（`read_first`）。通らなかった判断も、後の同じ種類の判断で同じ対象の確かめが通ったら、たたむ（`still_held`）。「まだ使わない」にした判断も、後の分析の終え方の判断が同じ分析を名指したら、たたむ（ADR-0103） | — | [ADR-0088](adr/0088-the-check-before-handing-over-is-delegated-after-a-review.md)、[ADR-0089](adr/0089-a-delegated-analysis-with-a-flagged-result-is-not-used-yet.md)、[ADR-0103](adr/0103-a-delegated-conclusion-waits-for-numbers-that-held.md) | レビュー（通った・通らなかった）。列の名前は「レビュー」（同じページの「数の確かめ」と分けるため。ADR-0103）、種類は「任せる前のレビュー」「結果のレビュー」「主題への答えを更新する案の穴探し」。点が無ければ「見つからなかった」 |
| 止めた理由 | `stopped`、`stop` | 分析者が分析を止めた理由。journal の `decide` に `metadata.stopped` の印を付けて書く。分析設計の状態は変えない。止めた分析設計は、状態を変える書き込み（`transition`・`update`・`review-batch`）も、結果の追記（`journal-append`）も拒む。止めた分析は再開せず、やり直すときは派生で別の分析設計を作る。止められるのは、分析の段階が実行前・進行中・確認待ちの分析である | — | [ADR-0064](adr/0064-a-handed-over-analysis-asks-before-changing-what-was-read-and-can-be-stopped.md) | そのまま使う |
| まだ使わない理由 | `not_used_yet`、`not-used-yet`、`NotUsed` | 分析者が、分析の結果をこの回の答えに使わないと選んだ理由。分析ごとに持つ。journal の `decide` に `metadata.not_used_yet` の印を付けて書く。理由の無い印は書けない。分析設計の状態は変えない。書けるのは、分析の段階が振り返り待ちか、まだ使わないの分析である。付け直すと、後の理由を読む。まだ使わない分析は終わっていない。結果を足せて、足すと振り返り待ちに戻る。結果があるので止められず、単独で起動した振り返りで終える。分析の終え方を任されているとき、対話エージェントは、結果のレビューが分母・粒度・主指標に触れた分析と、計算の点検の数の確かめが食い違う分析を、任されてまだ使わないにする。数の確かめのときの理由は「数の確かめ: 」に点検の項目の文をそのまま続けたもので、`design_io conclude-delegated` が拒むときに同じ文を返す | 見送った | [ADR-0080](adr/0080-an-analysis-not-used-yet-keeps-its-reason-and-does-not-hold-the-walk.md)、[ADR-0089](adr/0089-a-delegated-analysis-with-a-flagged-result-is-not-used-yet.md)、[ADR-0103](adr/0103-a-delegated-conclusion-waits-for-numbers-that-held.md) | この結果のどこが気になるか |
| 分析の段階 | `AnalysisStage` | 1つの分析がどこまで進んだか。実行前（`before_run`）・進行中（`running`）・確認待ち（`awaiting_confirmation`）・止めた（`stopped`）・まだ使わない（`not_used_yet`）・振り返り待ち（`awaiting_reflection`）・終わった（`finished`）の7つ。まだ使わないは、まだ使わない理由の印が最後の結果より後にあるときである。保存せず、分析設計の状態と分析の印と journal から、決まった順で導く。結果と数えるのは分析の印より後の出来事である。規則は `AnalysisStage.of` の1か所にある。分析者への確認・分析者の答え・止めた理由・まだ使わない理由の印は専用の命令だけが書き、段階はその印を、印を書く種類の出来事の上でだけ読む | — | [ADR-0061](adr/0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md)、[ADR-0064](adr/0064-a-handed-over-analysis-asks-before-changing-what-was-read-and-can-be-stopped.md)、[ADR-0080](adr/0080-an-analysis-not-used-yet-keeps-its-reason-and-does-not-hold-the-walk.md) | そのまま使う |
| 段階の読み取り | `StageReading`、`design_io stage` | 1つの分析の段階に、結果が記録にあるか・答えの付いていない分析者への確認（`Ask`）・止めた理由・まだ使わない理由を添えた値。保存せず、分析設計と journal から1回で読む。確認は確認待ちの分析だけが、止めた理由は止めた分析だけが、まだ使わない理由はまだ使わない分析だけが持つ。結果が記録にあるかは段階に従わず、結果のレビューが分析設計を `in_review` に戻している間も真のままである。分析に入っていない分析設計は、journal に推論があっても結果を持たない。`design_io stage` も分析ノートもこの値を読み、skill は止めた理由や確認を journal から自分で読まない | — | [ADR-0054](adr/0054-review-covers-the-result-and-its-comments-reach-the-reader.md)、[ADR-0064](adr/0064-a-handed-over-analysis-asks-before-changing-what-was-read-and-can-be-stopped.md)、[ADR-0080](adr/0080-an-analysis-not-used-yet-keeps-its-reason-and-does-not-hold-the-walk.md) | 使わない。「分析の段階」「確認したいこと」「止めた理由」「この結果のどこが気になるか」をそれぞれ出す |
| データの範囲 | `DataScope`、`data_scope` | 分析設計が任意で持つ、何を数える分析かの組。対象（`population`）・粒度（`grain`）・分母（`denominator`）を文で書き、あるときは3つとも空でない。持たない保存済みの分析設計はそのまま読める。分析ノートは手法の節に出す。不変条件の宣言を、型のある任意のキーで持てる。宣言も、分析ノートの手法の節と任せる前の確認に出す。知らないキーはそのまま残す | — | [ADR-0066](adr/0066-a-design-may-state-its-population-grain-and-denominator.md)、[ADR-0101](adr/0101-the-data-scope-declares-invariants-in-typed-optional-keys-left-out-of-the-digest.md) | 使わない。対象・粒度・分母をそれぞれの行に出す |
| 任せる前の確認 | `HandoverDesign`、`to_hand_over`、`tree_io handover`、`precheck_not_done` | まとめて任せる前に、分析者が任せる分析設計を1回、横に並べて読むこと。最新の論点ツリーの決定が指す論点に結んだ、実行前の分析設計を、論点ツリーの HTML の節に列で並べる。行は意図、何に答えるか、判定の基準、対象、粒度、分母、数の確かめに使う値（不変条件の宣言。分析設計の間では比べない）、データソース、手法、主指標、抽出・加工条件、図。行の後に、分析設計ごとのデータの確かめと自己点検の結果を出す。数と値は記録からコードが出し、範囲を変えた印を持つ分析設計には列の見出しに印を付ける。設計の事前確認が済んでいない分析設計は、記録の値を出さず、済んでいないことだけを書く。`tree_io handover` はその分析設計を挙げ（`precheck_not_done`）、挙がっている間、対話エージェントは確認を求めない。分析設計ごとにコメント欄があり、書いたコメントを分析設計の id を添えた1つの文にまとめて、ページに出す。ページは外へ何も送らない。分析者がこれを任せたときは、分析設計を書いていないエージェントが代わりに、分析設計と設計の事前確認の記録を並べてレビューし、分母・粒度・主指標に触れる点が出た分析設計を分析者に残す。範囲を変えた印を持つ分析設計は、範囲を直すことも任されていなければ、レビューの前に分析者に残す。任されていれば、レビューが、直した範囲が論点に答えなくなる点を挙げたものだけを残す（判断の確かめ）。節は、分析者に聞く分析設計を理由と一緒に出す | — | [ADR-0063](adr/0063-designs-to-hand-over-are-saved-then-read-side-by-side-on-the-page.md) | 分析を任せる前の確認 |
| 結果のレビュー | — | 結果が記録にある分析設計を、結論を記録する前に批評すること。Claude が notebook・verdict・図・分析設計を読み、計算の点検が見ないことを批評し、コメントを残す。見るのは、値と判定の矛盾、図、guardrail、解釈と交絡（別の説明がつかないか、どこまで言えるか）である。notebook が写した判定の線と cell の並びは、計算の点検が見る。点検が済んでいない間は、写した判定の線もレビューが読む。受けるかは分析者が決める。勧める目安は判定で終わる（検証）ことと、数の照合がデータの中の足し上げだけであることの2つだけである。受けると、結論の記録はレビューの後になる。結論を記録した分析設計はもうレビューできない。分析者が分析の終え方を任せたときは、終え方に答える前に、結果を書いていないエージェントが必ず回し、レビューの記録（`_reviews.yaml`）ではなく任された判断に残す（判断の確かめ） | — | [ADR-0054](adr/0054-review-covers-the-result-and-its-comments-reach-the-reader.md)、[ADR-0071](adr/0071-a-difference-is-shown-before-reading-and-the-review-of-a-result-is-narrowed.md) | そのまま使う |
| 計算の点検 | `DesignCheck`、`design_io check`、`{id}_check.yaml` | notebook が分析設計どおりに計算したかを、分析者が分析ノートを読む前に確かめること。分析設計・notebook・verdict を読み比べ、実行の記録から不変条件の項目を作り、点検の項目ごとの結果を、分析設計ごとに1つ記録する。分析者には聞かず、データに触らない。分析設計が妥当か、結果の解釈が妥当かは確かめない。数が正しいかは、データから数え直しては確かめず、実行の記録にある不変条件の結果だけで見る（点検エージェントは数を読まない）。記録は点検した verdict・分析設計・notebook のコードを覚え、verdict の中身か、分析設計のうち点検の項目が読む欄か、notebook の中身が変わると、点検は済んでいないと読む。点検の後に実行の記録が増えても、済んでいないと読む（Epic 41 より前の、不変条件の項目を持たない記録は除く）。分析設計の状態が動いただけでは、済んだままである。点検し直すと前の記録を置き換える。分析設計の状態も分析の段階も変えない | — | [ADR-0070](adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)、[ADR-0100](adr/0100-the-run-command-alone-writes-the-record-of-the-runs.md) | 分析設計どおりに計算したかの点検。初めて出す所で、「分析設計に書いたことと、分析コードがしている計算が同じかを、エージェントが読み比べること」と言う |
| 点検の項目 | `CheckItem`、`CheckSubject` | 計算の点検が見比べる1つの事柄と、その結果。事柄は、対象・粒度・分母・抽出・加工条件・指標・比べ先・図・判定の基準・cell の並び・不変条件の10で、判定の基準は検証の分析設計だけが持つ。新しく書く記録は不変条件の項目を必ず持ち、Epic 41 より前に保存した記録は持たないまま読む。結果は、合っている（`agrees`）・食い違う（`differs`）・確かめられない（`not_checkable`）のどれか。指標・図・cell の並び・不変条件はコードが決め、ほかは点検エージェントが読む。不変条件の項目は実行の記録から読み、エージェントが直して通ったときは、合っている項目の文に直した中身を書く | — | [ADR-0070](adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)、[epic-41](design/epic-41-check-notebook-invariants.md) | 項目（言葉は対象・粒度・分母・抽出・加工条件・指標・比べ先・図・判定の基準・分析コードの区切り・数の確かめ） |
| 食い違い | `differs` | 点検の項目のうち、分析設計に書いたことと notebook の計算が違うもの。何が違うかの文と、根拠にした cell を持つ。cell の並びと不変条件の食い違いは cell を持たない。コードは、分析設計の指標が verdict に同じ名前で無いこと、verdict の指標が分析設計に無いこと、verdict の図の数が分析設計の図の仕様の数と違うこと、cell が契約の7つの並びでないことを食い違いに挙げる。不変条件の項目は、今の notebook・verdict・分析設計の組を指す実行が記録に無いこと、最新の実行に破れが残ること、分析設計に宣言があるのに層 C の結果が無いこと、直す前の実行との差分に直してよい種類の外があること、差分が無いのに破れが消えたこと、主指標が直す前の実行と違うことを食い違いにする | — | [ADR-0070](adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)、[epic-41](design/epic-41-check-notebook-invariants.md) | 分析設計と違う所（不変条件の項目は、数の確かめで合わなかった所） |
| 点検エージェント | `check_agent`、`CheckedBy` | 計算の点検で、コードが決めない点検の項目を読む、その notebook を書いていない同じセッションの中の Claude。何も書かない。立てられないホストでは同じセッション（`same_session`）が読み、誰が読んだかを記録に残す | — | [ADR-0070](adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md) | エージェント |
| 設計の事前確認 | `DesignPrecheck`、`{id}_precheck.yaml`、`precheck_reading` | まとめて任せる流れで、対話エージェントが分析設計を任せる前の確認に出す前に、分析設計とデータの食い違い、分析設計の中の食い違いを探して直すこと。データの確かめと自己点検の2つからなり、どちらの結果も、分析設計ごとに1つの記録に持つ。記録は命令だけが書き、手で書くことは検証 hook が止める。済んだと読むのは、データの確かめのデータソースが分析設計の今のデータソースと同じで、自己点検がそのデータの確かめの後にあり、自己点検の後に分析設計の確かめに効く欄（`source_ids`、`data_scope`、`metrics`、`methodology`）が変わっていないときだけである。それ以外は、記録が無い、自己点検が無い、古い、のどれかと読む。読みは保存しない。計算の点検（分析の後に、notebook が分析設計どおりに計算したかを確かめる）とは別の記録である | — | [epic-40](design/epic-40-check-design-against-data.md)、[ADR-0093](adr/0093-the-dialogue-agent-may-see-the-data-before-the-check-but-not-the-answer.md) | 使わない。「任せる前に、分析設計が読むデータをエージェントが確かめた」のように、したことを言う |
| データの確かめ | `DataProbe`、`SourceProbe`、`design_io probe` | 分析設計が読むデータソースを読み取り専用で開き、データソースごとの行数と列の集計を取ること。plugin の命令が流し、受け取るのは分析設計の id だけである。分析設計の抽出のクエリは流さず、群で分けた集計も、列をまたぐ集計も取らない。`connection` は命令の中だけで読み、出力にも記録にも載せない。流せなかったデータソースは流さなかった理由を残し、命令は失敗にしない。流し直すと前の結果を置き換える | — | [epic-40](design/epic-40-check-design-against-data.md)、[ADR-0094](adr/0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md) | そのまま使う |
| 列の集計 | `ColumnProfile` | データの確かめが、列1つだけから取る値。最小、最大、空の数、値の種類の数を持つ。数の列は四分位を持ち、値の一覧は持たない。数でない列は、値の種類が12以下のときだけ値の一覧を持つ。文字の列でも、空でない値の半分以上が数に読めるときは、値の一覧を持たない。列の名前と文字の値は40字で切る。ほかの列の値と組にしない | — | [epic-40](design/epic-40-check-design-against-data.md)、[ADR-0094](adr/0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md) | 使わない。「最小」「最大」「空の数」「値の種類の数」のように、取った値の名前で言う |
| 流さなかった理由 | `NotProbed`、`NotProbedReason` | データの確かめがデータソースを流さなかったときに、行数と列の集計の代わりに記録に残す理由。対応していない種類（`unsupported`）、読めなかった（`unreadable`。ファイルが無い、開けない、表が無い。BigQuery では見積もりの後の問い合わせが失敗した）、読み取りが時間の上限までに終わらなかった（`timed_out`。手元のデータソースは1つあたり5分、BigQuery の問い合わせは15分。設定で変えられない）、catalog に書かれたパスが分析のリポジトリの外を指す（`outside_project`）、隠しファイルか隠しフォルダの下を指す（`hidden_file`）、CSV として読む名前のファイルでない（`not_a_data_file`）、費用のかかるデータソースの見積もりが上限以上（`over_limit`。見積もりと上限のバイト数も残す）、費用のかかるデータソースの見積もりを取れない（`no_estimate`。BigQuery の表が無い、認証が切れた、`bq` が無い、を区別しない）、BigQuery の project が `.insight/config.yaml` の `probe.bigquery_projects` に無い（`project_not_listed`）のどれか。上限は `.insight/config.yaml` の `probe.max_bytes_processed` で、無ければ0とみなす。上限0の `over_limit` は「上限を決めていない」と読む。一覧に無い project は上限を読む前に `project_not_listed` になるので、分析者は project を書き、見積もりを見て上限を書く、の順に進む（[ADR-0098](adr/0098-the-data-probe-reads-bigquery-through-the-analysts-bq-below-a-limit-of-bytes.md)） | — | [epic-40](design/epic-40-check-design-against-data.md)、[ADR-0094](adr/0094-the-data-probe-reads-the-connection-inside-a-command-and-returns-column-aggregates.md) | 使わない。「このデータソースは確かめていない（読めなかった）」「…（ファイルがリポジトリの外にある）」「…（読む量の見積もりが上限を超えた）」「…（この BigQuery の project は、読んでよい一覧に無い）」のように、確かめていないことと理由を言う |
| 自己点検 | `SelfCheck`、`SelfCheckItem`、`design_io self-check` | 対話エージェントが、データの確かめの後に、自分の書いた分析設計を5つの観点で読み直すこと。観点ごとに、分析設計どおり（`agrees`）、直した（`fixed`）、確かめられない（`not_checkable`）のどれかを命令に渡し、命令が記録に書く。観点が1つでも欠けると書けない。確かめられないと書けるのは、データの確かめが流さなかったデータソースがあるときの、データとの照らし合わせと全数と推測統計だけである。やり直すと結果と文は置き換わり、直しは残る。書いていないエージェントのレビュー（任せる前のレビュー）の代わりにはしない | — | [epic-40](design/epic-40-check-design-against-data.md)、[ADR-0095](adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md) | 使わない。「エージェントが出す前に読み直した」のように、したことを言う。任せる前の確認の行の見出しは「出す前の読み直し」 |
| 自己点検の観点 | `SelfCheckLens` | 自己点検で読み直す5つの点。分母（`denominator`）、粒度（`grain`）、主指標（`primary_metric`）、データとの照らし合わせ（`data_fit`。対象と期間と使う列がデータにあるか）、全数と推測統計（`census_inference`。対象がデータの全件なのに検定や信頼区間を使っていないか） | — | [epic-40](design/epic-40-check-design-against-data.md) | 使わない。「分母」「粒度」「主指標」と、聞くことをそのまま文にした「読む期間・対象・列がデータにあるか」「全件のデータに検定や信頼区間を使っていないか」で言う |
| 直し | `FieldChange` | 自己点検で分析設計の欄を書き換えたことの記録。欄の名前と、直す前と後の値を持つ。対話エージェントは新しい値だけを命令に渡し、前と後の値は命令が分析設計から読んで書く。欄が対応の形（`data_scope` など）のときは、変わったキーごとに1つ持つ（`data_scope.population`）。自己点検をやり直しても、データの確かめを流し直しても消えない（記録が読めなくなり、データの確かめが丸ごと置き換えるときを除く） | — | [epic-40](design/epic-40-check-design-against-data.md)、[ADR-0095](adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md) | そのまま使う |
| 範囲を変えた印 | `scope_changed` | 自己点検の直しが、分析設計の読む範囲を変えたことを示す印。保存せず、直しから読む。データとの照らし合わせ（`data_fit`）の直しがあるか、どの観点でもデータソース（`source_ids`）か、数え方（`data_scope.grain`・`data_scope.denominator`・`data_scope.grain_keys`・`data_scope.denominator_count`）を除く範囲（`data_scope` の対象・期間などのキー。`data_scope` を丸ごと足す・消す直しを含む）を変える直しがあれば、変えたと読む。直しが消えないので、印も消えない | — | [epic-40](design/epic-40-check-design-against-data.md)、[ADR-0095](adr/0095-the-dialogue-agent-fixes-a-mismatch-with-the-data-and-a-design-whose-scope-changed-stays-with-the-analyst.md)、[ADR-0101](adr/0101-the-data-scope-declares-invariants-in-typed-optional-keys-left-out-of-the-digest.md) | 使わない。「データに合わせて範囲を直した分析設計」と言う |
| 比べ先 | — | 分析の結果を比べる相手。分析設計が比べると書いた行・群・期間など。任せる前に分析者が読む内容の1つで、実行エージェントは比べ先を足す・変えるとき、分析がデータを読む前に止まって分析者に確かめる | — | [epic-35](design/epic-35-hand-over-questions.md) | そのまま使う |
| 分析間の違い | `differing_rows`、`COMPARED_ROWS` | 任せる前の確認で、対象・粒度・分母・データソースの値が分析設計の間で違う行に、コードが付ける印。値の文字が違えば付くので、同じ意味を違う言葉で書いた行にも付く | — | [ADR-0063](adr/0063-designs-to-hand-over-are-saved-then-read-side-by-side-on-the-page.md) | そのまま使う |
| reflection | `/analysis-reflection` | journal を振り返り、分析設計を結論で終えるか、直すか、派生するかを決めること。探索は `explored` で終え、判定しない | — | fork 前、[ADR-0048](adr/0048-intent-decides-the-form-and-the-end-of-a-design.md) | 振り返り |
| 読むもの | — | reflection が結論を聞く前に出す、分析ノートへの入口。開くファイルのパス、分析ノートの場所、分析設計を結んだ論点の id の3つで、出す直前に分析ノートを作り直して得る。論点ツリーが無いか、どの論点にも結んでいなければ、分析ノートの場所だけを出す。図・verdict・notebook のパスと指標の定義は、チャットに並べず分析ノートが載せる | 判断材料 | [epic-28](design/epic-28-tree-entry-point.md)、[ADR-0036](adr/0036-design-note-is-a-generated-page-per-design.md) | そのまま使う |
| 分析ノート | `design_note`、`DesignNote`、`NoteReviewBatch` | 分析設計ごとにコードが生成する文書。探索の問いか検証仮説、手法、指標の定義、結果の値、図、review batch と review コメント、分析コード、journal の出来事を、書かれたとおりに並べる。結論の後は結論の節も埋まる。解釈の文は生成しない。論点ツリーの HTML の中に分析設計ごとに並び、論点ツリーの無いテーマでは単独のページになる。notebook とは別のもので、分析設計・journal・notebook の出力から作る | デザインノート、ノート（分析ノートを指して単独で使うとき） | [ADR-0036](adr/0036-design-note-is-a-generated-page-per-design.md)、[ADR-0054](adr/0054-review-covers-the-result-and-its-comments-reach-the-reader.md) | そのまま使う |
| 論点ツリー | `QuestionTree` | 1つのテーマ（`theme_id`）の問いの論理の構造。主題を1つ持ち、論点を親子でつなぐ。分析設計の派生とは別に辿る。正本は YAML で、表示は正本から生成する | イシューツリー、ロジックツリー | [ADR-0024](adr/0024-question-tree-yaml-and-generated-html.md) | そのまま使う |
| 論点 | `QuestionNode` | 論点ツリーの1つのノード。問いの文と、親の論点への寄与を持ち、答えるための分析設計を結べる。journal の `question` とは別に持つ | 子の問い、サブクエスチョン | [epic-18](design/epic-18-question-tree.md) | そのまま使う |
| 主題 | — | 論点ツリーの、親を持たない論点。ツリーに1つだけあり、到達点を持つ。コード上の名前と YAML の項目名は root のままである | 根の問い | [epic-18](design/epic-18-question-tree.md)、[ADR-0055](adr/0055-the-root-question-is-shown-as-the-subject.md) | そのまま使う |
| 到達点 | `Aim` | 主題が目指す所。業務では誰が何を決めるか、研究では想定読者と主張の範囲 | ゴール | [epic-18](design/epic-18-question-tree.md) | そのまま使う |
| 主題の版 | `RootRevision` | 主題か到達点を見直すたびに1つ上がる番号。見直した理由を持つ。古い版に対する現時点の答えは、見直す前の主題への答えとして表示する。画面では版を番号で出さず、主題を見直した回数を言葉で言う | 根の版 | [epic-18](design/epic-18-question-tree.md)、[ADR-0055](adr/0055-the-root-question-is-shown-as-the-subject.md) | 使わない。主題を見直した回数を言葉で言う（主題を1回見直した）。見直していない間は出さない |
| 親の論点 | `parent_question_id` | 論点が寄与する、1つ上の論点。主題だけが持たない | — | [epic-29](design/epic-29-theme-report-export.md) | 上の論点（レポートでは「上位の論点」） |
| 寄与 | `contribution` | 子の論点に答えると、親の論点の判断がどう進むか。論点の親子はこれで決める | — | [epic-18](design/epic-18-question-tree.md) | そのまま使う（レポートでは「答えると分かること」） |
| 発見元 | `origin_event_id` | 探索中に生まれた論点が生まれた journal の出来事。着手のときに置いた論点は持たない | — | [epic-18](design/epic-18-question-tree.md) | そのまま使う |
| 進捗 | `Progress` | 論点の分析がどこまで進んだか。未着手・調べている・止めた・分析済み。保存せず、結んだ分析設計の分析の段階を畳んで導く。結んだ分析設計を全部止めた論点は止めた。止めた以外が1つでもあれば、止めた分析設計を数えずに決める。まだ使わない分析は終わった分析に数えないので、それを結んだ論点は分析済みにならない。自分には分析設計を結ばず、下に置いた論点のどれかに結んでいる論点は進捗の言葉を持たず、下の論点の進捗を言葉ごとの数で出す。「進捗の数」はその論点を数えない。自分にも下にも分析設計が無い論点は未着手。規則は `QuestionTree.progress` の1か所にある | — | [epic-18](design/epic-18-question-tree.md)、[ADR-0057](adr/0057-a-question-without-a-design-shows-the-progress-below-it.md)、[ADR-0061](adr/0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md) | そのまま使う |
| 現時点の答え | `Answer` | 振り返りで論点ごとに書く答え。文ごとに種類（これまでわかっていること `claim`・注意すべきこと `weakening`・まだ決められないこと `undetermined`）と、引用する journal の出来事を持つ。追記だけで、振り返りの回と主題の版を持つ。文は分析者の見立ての印を持てる。主題の「これまでわかっていること」の文は強さの印を持てる | 暫定回答、言えること、弱める証拠と留保、未判別 | [ADR-0025](adr/0025-cited-answers-checked-after-writing.md)、[ADR-0068](adr/0068-an-answer-statement-may-be-the-analysts-view.md)、[ADR-0079](adr/0079-an-answer-statement-holds-the-strength-the-analyst-chose.md) | そのまま使う（チャットでは「いまの答え」） |
| 分析者の見立て | `analyst_view` | 現時点の答えの文のうち、本文が分析者の言葉であるもの。文に印（`AnswerStatement` の `analyst_view`）を持つ。印は既定で無く、印の無い文はエージェントが書いた文である。印のある文も journal の出来事を1つ以上引用し、ツリーの検査を同じ規則で受ける。エージェントは印のある文を言い換えない。答えは追記だけなので、書いた文の印は後から変わらない | 分析者の読み | [ADR-0068](adr/0068-an-answer-statement-may-be-the-analysts-view.md) | あなたの見立て（チャット）、分析者の見立て（ページとレポートと、答えの変わった所に添える言葉） |
| 強さ | `strength`、`Strength` | 主題の「これまでわかっていること」の文について、分析者が顧客や読者にどこまで言い切ると選んだか。文に印（`AnswerStatement` の `strength`）を持ち、値は言える（`stated`）と示唆まで（`suggested`）の2つである。印は既定で無く、印の無い文は「言える」とは読まない。論点の答えの文と、ほかの種類の文は印を持てない。「まだ言えない」は印ではなく、「まだ決められないこと」の文として書く。「言える」の文が引用する、仮説を判定する分析設計は、支持か棄却の判定を持たなければならない（ツリーの検査）。分析者が選んだことの記録で、記録がその強さを支えることの検査ではない。答えは追記だけなので、書いた文の印は後から変わらない | 確信度、信頼度 | [ADR-0079](adr/0079-an-answer-statement-holds-the-strength-the-analyst-chose.md) | 使わない。「顧客や読者にどこまで言い切るか」と言う。値は「言える」「示唆まで」。ページとレポートでは文の終わりに「（言える）」「（示唆まで）」と出し、印の無い文には何も付けない |
| 強さの選び方 | `StrengthChoice` | 強さを選ぶ画面で、主題の文ごとに分析者が選ぶ3つ: 言える（`stated`）、示唆まで（`suggested`）、まだ言えない（`undetermined`）。前の2つは文の強さの印になり、「まだ言えない」は印にならず「まだ決められないこと」の文になる | — | [epic-38](design/epic-38-choose-the-strength-on-one-screen.md) | 「言える」「示唆まで」「まだ言えない」。選ぶことは「顧客や読者にどこまで言い切るか」と言う |
| この回の案 | `RoundProposal`、`tree_io propose` | 振り返りの回を1つ書く前に、対話エージェントが作って保存する案。主題の答えの変わる文（`ProposedSentence`）ごとに、強さの選び方ごとの文（`StrengthVariant`）、記録から見た案と理由を持ち、論点の答えの案、答えのもとにしなかった今回の結果と理由、レビューを勧める分析設計も持つ。テーマに1つで、`.insight/themes/{theme}_proposal.yaml` に置く。どの選び方の文も下書きの検査を通ったものだけが入り、通らない案は書かれない。主題の文が変わらず論点の答えだけが変わる回は、変わる文が0個の案を書く（文も論点の答えの案も無い案は書けない）。書いたときに論点ツリーが持っていた決定の数（`decisions`）を持ち、その最後の決定に答える。分析者が確定すると、文ごとに選んだ強さ（`chosen`）を持つ（`tree_io confirm` が書く。案を書いた後に決定が書かれたかを `decided` で返す）。確定の後に、主題への答えをひと続きで話す文（`joined`）を1回だけ持てる（`tree_io join` が、主題の答えと同じ引用で検査を通したときだけ書く）。論点ツリーには書かない | — | [ADR-0081](adr/0081-the-proposal-of-a-round-is-kept-in-one-file-and-left-out-of-the-upload.md) | 使わない。「主題への答えを更新する案」と言う |
| 話す言葉 | `spoken`、`spoken_kept`、`SpokenKept` | 主題の文を顧客や読者に話すときの言い方。強さの選び方ごとの文に1つずつ、選ぶ前に作る（`spoken`）。変えない文は、文の本文ごとに1つ持つ（`spoken_kept`。本文と話す言葉の組の列。本文の集合が変えない文の集合と一致しなければ `tree_io propose` が拒む。あなたの見立ての文は持たず、文のまま話す）。引用は自分で持たず、隣に並ぶ文の引用を付けた文として下書きの検査に通す。隣の文が引かない記録の数は言えない。主題の変わる文が無い案は持たない。論点ツリーには書かない | — | [ADR-0081](adr/0081-the-proposal-of-a-round-is-kept-in-one-file-and-left-out-of-the-upload.md) | 顧客や読者に話すときの言い方 |
| 主題への答え方 | `spoken_answer` | 変えない文の話す言葉と、今回の文の選んだ強さの話す言葉を、主題の答えの文の順に並べたもの。保存せず、この回の案と選び方から組む。選んでいない文は入る場所だけを示し、今回は答えに書かない文は入らない。その文が書き換えるはずだった今の答えの文は残るので、文のとおりに並べる。新しい文は足さない | — | [ADR-0081](adr/0081-the-proposal-of-a-round-is-kept-in-one-file-and-left-out-of-the-upload.md) | 顧客や読者に、主題への答えを話すときの言い方 |
| 想定問答 | `ExpectedQuestion`、`expected_questions` | 顧客や読者に聞かれたら答えに困りそうな問いと、その答え。この回の案に5つまで。関わる主題の文は1つ（`bears_on`）で、答えはその文が持つ選び方ごとに先に作る。引用を持ち、答えは下書きの検査に通す | — | [ADR-0081](adr/0081-the-proposal-of-a-round-is-kept-in-one-file-and-left-out-of-the-upload.md) | 顧客や読者に聞かれたら答えに困りそうなこと（想定問答） |
| まだ言えないこと | `NotYet`、`not_yet` | 今回の分析結果からは言えないことの項目。何を調べれば言えるようになるか（`how_to_find_out`）を必ず持ち、持たない項目は `tree_io propose` が拒む。関わる主題の文（`bears_on`。1つ以上）と引用を持つ。分析者が「言える」を選んだ文に関わる項目があると、画面とチャットが警告を出す。出すかはこの結びだけでコードが決め、同じ記録を引く項目は1回だけ言う | — | [ADR-0081](adr/0081-the-proposal-of-a-round-is-kept-in-one-file-and-left-out-of-the-upload.md) | 今回の分析結果からは、まだ言えないこと |
| 見直す文 | `raised_for`（`RaisedFor`、`RaisedKind`）、`analysed_since` | 新しい結果が無くても、理由があってこの回に選ぶ所へ上げた、主題のいまの答えの文。理由は2つ。調べ終えた（`analysed_since`）: 主題の「まだ決められないこと」が引用する問いの記録が、ほかの論点を名指しするか、ほかの論点の発見元で、その論点が分析済み。判定は `tree_io changes` の出力（`analysed_since`）が返し、案が1つでも落とすと `tree_io propose` が拒む。その論点に結んだ分析の記録を既に引く文は上げない。言い過ぎに見える（`says_more`）: 強さの印の無い `claim` が、もとの記録より強く言っているように見える。対話エージェントが読み、理由（`why`）を必ず添える。見直す文は、選ばなければいまの文のまま残る。変えない前の文をたたんだ中で「答えから外す」のとは別（そちらは案に残らず、確定の入力 `removed` で名指しする） | — | [ADR-0078](adr/0078-the-theme-reflection-asks-the-strength-of-each-sentence-on-one-screen.md) | この回に見直す文 |
| 強さを選ぶ画面 | `StrengthScreen`、`strength_screen.screen_of` | 論点ツリーの HTML の節。この回の案の文を主題の文ごとに出し、もとになった分析の記録と結果を並べ、分析者が強さの選び方を押す。案の回が今の回のときだけ出る。主題の変わる文が無い案では、強さの選び方を出さず、論点の答えに書く文と、まだ使わないの選び方と、見立ての欄だけを出す。選んだ内容は、チャットに貼る1つの文にまとめる。論点ツリーも記録も書き換えない | — | [ADR-0078](adr/0078-the-theme-reflection-asks-the-strength-of-each-sentence-on-one-screen.md) | 使わない。節の見出しは「今回の分析結果で、主題への答えをどう更新するか」。主題の変わる文が無いときは「今回の分析結果で、論点への答えをどう更新するか」 |
| 答えの変化 | `AnswerChange` | 論点の最後の現時点の答えと、その1つ前の答えを、引用する journal の出来事ごとに比べたもの。保存せず、論点ツリーだけから `tree_changes` が導く。答えが1つの論点には無い。画面では「前の回から変わったこと」と出す | 答えを動かした証拠、消えた主張 | [ADR-0056](adr/0056-answer-changes-are-derived-from-cites-and-shown-on-both-cards.md) | 前の振り返りから変わったこと |
| 証拠の変わり方 | `ChangeKind` | 答えの変化の中で、1つの出来事の使われ方。新しく引用した（`newly_cited`）・引用をやめた（`dropped`）・引用する文が変わった（`reworded`）・同じ文の分析者の見立ての印が付いたか外れた（`view_changed`）・変わっていない（`unchanged`）の5つ。引用する文の種類と本文と強さの印の集まりで決まり、それが同じときだけ見立ての印を比べる。強さの印だけが変わった文は、引用する文が変わった（`reworded`）に入る | — | [ADR-0056](adr/0056-answer-changes-are-derived-from-cites-and-shown-on-both-cards.md) | 変わり方（言葉は「新しく根拠にした」「根拠から外した」「言っていることが変わった」「分析者の見立てにした・外した」「変わっていない」） |
| 答えの下書き | `AnswerDraft` | 論点の次の現時点の答えになる文の集まりで、まだ書いていないもの。`tree_io answer` が受ける入力と同じ形で、1つの論点に文を1つ以上持つ。保存しない。下書きの検査を通ったものは、書く前に分析者に見せてよい。見せる所は、強さを選ぶ画面である | 草稿 | [ADR-0073](adr/0073-a-checked-draft-may-be-shown-before-it-is-written.md) | 使わない。「答えに新しく足す文の案」「いまの答えの文「…」を、この文に書き換える案」と言う |
| 下書きの検査 | `check_draft` | 答えの下書きを、書くときと同じ関数でツリーの検査に通し、論点ツリーを書かないこと。命令は `tree_io answer --dry-run`。違反は、同じ下書きを書こうとして拒まれるときと同じものが出る。違反が0件のときだけ文の変化を返し、分析者に見せる下書きの文はここからだけ取る | ドライラン、試し書き | [ADR-0075](adr/0075-answer-dry-run-checks-without-writing-and-gives-what-is-shown.md) | 記録と照らす検査 |
| 文の変化 | `StatementChange` | 書くことになる論点のうち文が変わる論点ごとに、現時点の答えと答えの下書きを文ごとに比べたもの。変えない文の数（`kept`）、足す文（`added`）、外す文（`removed`）、変える文の対（`reworded`。型は `StatementPair` で、証拠の変わり方の `ChangeKind.reworded` とは別）を持ち、変えない文のほかはどの文も1回だけ入る。同じ文とは、種類・本文・引用・分析者の見立ての印・強さの印がどれも同じ文である。変える文の対は、現時点の答えにだけ在る文と下書きにだけ在る文が、同じ出来事を1つ以上引用するときに作り、共に引用する出来事がいちばん多い文どうしを対にする。対は、共に引用する出来事の多い組から1つずつ決める（対の全体で、共に引用する出来事の数を最大にする割り振りではない）。同じ数なら、本文が同じ文どうしを先に対にし、その次は先に書いた文どうしを対にする。対は何が変わるか（`changed`。本文、種類、見立ての印が付く・外れる、強さの印が付く・外れる・変わる、引用する出来事、引用の順）を持つ。前の回より弱まった文（`weakened`）も返す。「言える」から「示唆まで」になった文、「これまでわかっていること」が「まだ決められないこと」になった文、対にならずに外す「これまでわかっていること」の文で、置き換わった文と一緒に持つ。印の無い文が「示唆まで」になったときは弱まったと数えず、対が印の付いたこと（`strength_added`）を持つ。文の並び順は比べないので、順番だけを入れ替えた下書きは、どの文も変えない文に数える。保存せず、下書きの検査が導く | — | [ADR-0075](adr/0075-answer-dry-run-checks-without-writing-and-gives-what-is-shown.md)、[ADR-0079](adr/0079-an-answer-statement-holds-the-strength-the-analyst-chose.md) | 使わない。文ごとに「足す」「変える」「外す」を付け、残りを「変えない文: Nつ」と数える |
| 上の論点での引用 | `CitedAbove` | 論点の現時点の答えが引用する出来事を、上の論点（直接の親に限らない）の現時点の答えも引用していること。上の論点がその出来事を引用する文を、この論点の答えより後の回で変えていれば、変えた回（`reworded_in`）を持つ。保存せず導く。画面では「この論点の分析結果を根拠にしている答え」と出す | — | [ADR-0056](adr/0056-answer-changes-are-derived-from-cites-and-shown-on-both-cards.md) | この論点の分析結果を根拠にしている答え |
| 引用していない下の結果 | `UncitedBelow` | 下の論点の現時点の答えが引用していて、その論点の現時点の答えが引用していない出来事。一度も引用していないものと、前の回までは引用していたもの（最後に引用した回 `last_cited_round` を持つ）に分ける。前の回の一覧にもあったか（`shown_before`）も持つ。保存せず導く。画面では「まだ答えに入れていない分析結果」と「前は答えの根拠にしていて、今は外している分析結果」と出す | 読み直し | [ADR-0056](adr/0056-answer-changes-are-derived-from-cites-and-shown-on-both-cards.md)、[ADR-0069](adr/0069-evidence-is-recommended-and-results-shown-before-are-folded.md) | まだ答えに入れていない分析結果、前は答えの根拠にしていて、今は外している分析結果 |
| 前の回に見せた結果 | `shown_before` | 引用していない下の結果のうち、前の回の一覧にもあったもの。論点ツリーの最後の振り返りの回より前の答えだけで同じ一覧を作り、そこにもあれば前の回に見せたと読む。その回より前に答えを持たない論点では、どの結果も前の回に見せていない。保存せず、論点ツリーだけから導く。`tree_io changes --with-answers` に書く前の答えを渡すと、その答えを書いた後の論点ツリーとして導く | — | [ADR-0069](adr/0069-evidence-is-recommended-and-results-shown-before-are-folded.md) | 前の回までに見せて、答えに入れなかった分析結果 |
| 根拠の推奨 | — | テーマの振り返りが答えを書く前に、この回に初めて一覧に入った引用していない下の結果を、答えの根拠に勧めるものと勧めないものに分けること。勧める結果は、この回の案の文が引く結果として、文ごとに強さを選ぶ画面に出る。主題の文が引かなかった結果は、理由をこの回の案（`left_out`）に持ち、画面に出る。前の回に見せた結果は、この回の結果で意味が変わるものだけを勧める側に上げる。主題の答えが新しい結果を引用するのは、分析者がその文の強さを選んだ後である | — | [ADR-0069](adr/0069-evidence-is-recommended-and-results-shown-before-are-folded.md)、[ADR-0078](adr/0078-the-theme-reflection-asks-the-strength-of-each-sentence-on-one-screen.md) | 使わない。画面では「この文のもとになった分析の記録」と「主題の答えのもとにしなかった理由」で言う |
| 振り返りの回 | `round` | テーマを横断する振り返りの通し番号。1回の `tree_io answer` が1つの回になる。前の回から変わった答えを見分けるのに使う | — | [epic-18](design/epic-18-question-tree.md) | N回目の振り返り |
| 論点ツリーの決定 | `TreeDecision` | 論点ツリーで分析者が選んだこと（最初の論点を選ぶ、深める、親に戻る、区切る）と理由。次に調べる論点を指し、区切るときは区切った論点を指す。次に調べる論点に加えて、一緒に任せた論点を0個以上持てる。種類は、直前の決定が指した全部の論点を基準にする。決めた時点の振り返りの回を持つ。理由の根拠にした journal の出来事を0個以上引用できる（`cites`）。引用できるのは、論点ツリーのどこかの論点に結んだ分析設計の出来事である | ツリーの決定 | [epic-18](design/epic-18-question-tree.md)、[ADR-0058](adr/0058-a-tree-decision-may-cite-the-events-behind-its-reason.md)、[ADR-0061](adr/0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md) | そのまま使う |
| 一緒に任せた論点 | `with_node_ids` | 論点ツリーの決定が、次に調べる論点と一緒に任せた論点。論点ツリーにある論点で、互いにも次に調べる論点とも重ならない。区切る決定は持てない。決定の種類の検査は受けない。持たない保存済みの決定は空として読む | — | [ADR-0061](adr/0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md) | 使わない。「次に調べる論点」に、決定が指す全部の論点を並べる。区切ったときは「一緒に任せた GYM-Q06 も区切った」のように id で言う |
| 次の候補 | `NextCandidate` | 振り返りが示す、次に調べるとよい未着手の論点。主題を除き、自分にも下の論点にも分析設計を結んでいない論点を指す。人に聞く問い、その答えで変わる判断、既に分かっていること、聞いてきた答え（誰に、いつ）を添えられる | — | [epic-18](design/epic-18-question-tree.md) | そのまま使う |
| ツリーの検査 | `tree_check` | 現時点の答えの引用先が実在し、論点に結んだ分析設計のものか、文の数が引用先の本文にあるかを確かめること。引用を持つ論点ツリーの決定も、引用先が実在し、論点ツリーのどこかの論点に結んだ分析設計のものか、理由の数が引用先の本文にあるかを確かめる。論点ツリーにある論点・分析設計・出来事の id と、今の回以下の「N回目の振り返り」の N は、数として数えない。「言える」の印を持つ文が、仮説を判定する分析設計のうち状態が `supported` でも `rejected` でもないものを引用していれば、違反（`stated-without-verdict`）に挙げる。書く前の答えの下書きにも同じ規則で通す（下書きの検査）。論点ツリーを書き換えない | — | [ADR-0025](adr/0025-cited-answers-checked-after-writing.md)、[ADR-0073](adr/0073-a-checked-draft-may-be-shown-before-it-is-written.md)、[ADR-0058](adr/0058-a-tree-decision-may-cite-the-events-behind-its-reason.md)、[ADR-0065](adr/0065-ids-and-reflection-rounds-are-not-counted-as-numbers.md)、[ADR-0079](adr/0079-an-answer-statement-holds-the-strength-the-analyst-chose.md) | 記録と照らす検査 |
| Artifact | — | ホストが持つ、HTML のページを claude.ai に置いて URL で開ける機能。plugin は持たない。論点ツリーの表示を渡すのに使う | — | [ADR-0024](adr/0024-question-tree-yaml-and-generated-html.md) | そのまま使う |
| 合成シナリオ | — | 公開する例・図・テストデータに使う架空の題材。今は2本で、公共図書館の予約本と、心理的安全性と上司支援（Epic 34 で足した）である | — | [epic-18](design/epic-18-question-tree.md) | 使わない。例の中身（題材の問いと数）だけを見せる |
| 引き継ぎの試行 | — | 論点ツリーの表示だけを別の読み手に渡し、現在地と次の一手を説明できるかを確かめること。製品の成功基準。問いは6つで、6つ目（答えも数値も変わっていないのに、上の論点の答えがその証拠を引用する文が変わった論点）は Epic 34 で足した | — | [epic-18](design/epic-18-question-tree.md) | 使わない。この plugin の開発で使う語で、分析者に見せる所は無い |
| 正解の鍵 | — | 引き継ぎの試行で、合成シナリオの論点ツリーを読んだ人が出すべき判断。論点・出来事・分析設計の id と答えの種類で書き、読み手の答えをこれと比べて採点する | — | [epic-18](design/epic-18-question-tree.md) | 使わない。この plugin の開発で使う語で、分析者に見せる所は無い |
| 試行の記録 | — | 引き継ぎの試行1回分の記録。読み手、6つの問いへの答え（6つ目を足す前の記録は5つ）、問いごとの正誤、確認と再構成にかかった時間を持つ。読み手が Claude なら、答えたモデルの ID も持つ（2026-11-26 までの記録は持たない） | — | [epic-18](design/epic-18-question-tree.md)、[ADR-0060](adr/0060-a-trial-record-names-the-model-that-read.md) | 使わない。この plugin の開発で使う語で、分析者に見せる所は無い |
| 巡回 | — | guided autopilot が、論点ツリーの決定が指す1つ以上の論点を調べるひと回り。論点に分析設計を起こすところから、論点ツリーの決定を残すところまで。決定が2つ以上の論点を指す巡回は、分析設計をまとめて任せる: 任せる前の確認を1回求め、分析設計ごとに実行エージェントへ渡す | イテレーション | [ADR-0026](adr/0026-analysis-auto-walks-the-question-tree.md)、[ADR-0061](adr/0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md) | そのまま使う |
| 巡回の現在地 | `tree_io position`、`WalkState` | 巡回を再開する所。保存せず、最新の論点ツリーの決定が指す全部の論点と、そこに結んだ分析設計の分析の段階から導く。終わっていない分析が1つでもあれば、巡回が終わったとは返さない。決定の後の分析設計が無い論点があるときも返さない。止めた分析は終わっていない分析に数えない。まだ使わない分析も数えないので、残っていても巡回は終わる。論点ごとに、結んだ分析設計と分析の段階も返す。決定があるときは、強さを選ぶ画面の前に終え方を1つずつ聞く分析（`ask_first`。結果が出た検証の分析と、計算の点検に食い違いがある分析）と、画面をいま出すか（`screen`）も返す。画面は、最新の決定が指す分析が全部走り終わり、振り返り待ちの分析があるか、最新の決定に答える案がまだ確定していないときに出す（案は、書いたときの決定の数でどの決定のものかを持つ）。全部の分析を止めた回には出さない。状態の一覧は `tree_read` の `WalkState` にある | — | [epic-18](design/epic-18-question-tree.md)、[ADR-0061](adr/0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md) | 使わない。「論点ツリーの LIB-Q03 から…の順に進める」のように、どの論点から何を進めるかを言う |
| framing | `/analysis-framing`、`Framing Brief` | 使えるデータと既存の分析を見て、分析の方向を決めること。結果を Framing Brief にまとめる | — | fork 前 | フレーミング |
| notebook | `/analysis-notebook` | 分析設計の手法から生成して実行する素の Python のスクリプト。`# %% <名前>` の行で7つの cell に区切り、冒頭の docstring に分析設計の id・題・探索の問いか検証仮説・intent を書く。`python` で上から下へ1段で走る | ノートブック | [epic-07](design/epic-07-analysis-notebook.md)、[ADR-0045](adr/0045-notebook-is-plain-python-with-percent-cells.md) | そのまま使う |
| cell | `CodeCell` | notebook の中の、`# %% <名前>` の区切りの行から次の区切りの行の前までのコード。契約の cell は `imports`・`data_load`・`data_prep`・`analysis`・`viz`・`verdict`・`lineage` の7つで、この順に並ぶ。分析ノートは cell ごとに、順番と名前を添えてコードを載せる | — | [ADR-0045](adr/0045-notebook-is-plain-python-with-percent-cells.md) | 分析コードの区切り（分析ノートの分析コードの節では「cell」） |
| データ取得の cell | `DATA_LOAD_CELL`、`raw_df` | `data_load` という名前の cell。データソースを読んで `raw_df` を作る。接続情報の値はこの cell にだけ書くので、分析ノートには載せない。`data_load` の cell がちょうど1つで、その cell が `raw_df` を代入し、ほかでは代入しない、と決まらない notebook からは、分析ノートにコードを1つも載せない | データロードのセル | [epic-28](design/epic-28-tree-entry-point.md)、[ADR-0045](adr/0045-notebook-is-plain-python-with-percent-cells.md) | そのまま使う |
| verdict | `{id}_verdict.json` | notebook が出す結果の要約。探索は測った値だけを持つ。検証は primary の指標に支持の線・棄却の線・指標の判定を持ち、secondary と guardrail の指標にしきい値と合否を持つ。skill が読み戻して journal に書く。分析設計の指標は、その `target` を名前にして持つ（[ADR-0070](adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)） | — | [epic-07](design/epic-07-analysis-notebook.md)、[ADR-0050](adr/0050-exploration-keeps-values-and-confirmation-fixes-its-criterion.md)、[ADR-0052](adr/0052-verdict-holds-two-lines-a-judgment-an-interval-kind-and-groups.md) | notebook の結果（verdict） |
| 支持の線 | `support_line` | 検証の primary の指標が持つ判定の基準のうち、検証仮説を支持する側の線。数で、notebook が分析設計の `comparison` から verdict に写す。基準が1本の線なら、支持の線だけを持つ | — | [ADR-0052](adr/0052-verdict-holds-two-lines-a-judgment-an-interval-kind-and-groups.md) | そのまま使う |
| 棄却の線 | `reject_line` | 検証の primary の指標が持つ判定の基準のうち、検証仮説を棄却する側の線。数で、notebook が分析設計の `comparison` から verdict に写す | — | [ADR-0052](adr/0052-verdict-holds-two-lines-a-judgment-an-interval-kind-and-groups.md) | そのまま使う |
| 結論しない範囲 | — | 支持の線と棄却の線の間。値がここに入ると、指標の判定は「結論しない」になる | — | [ADR-0052](adr/0052-verdict-holds-two-lines-a-judgment-an-interval-kind-and-groups.md) | 使わない。「2.0 日以上なら支持。1.0 日未満なら棄却。その間は結論しない」のように数で言う |
| 指標の判定 | `judgment`、`MetricJudgment` | 検証の primary の指標が検証仮説に対して出す答え。支持（`supported`）・棄却（`rejected`）・結論しない（`inconclusive`）のどれかで、notebook が verdict に書く。合否では表さない | — | [ADR-0052](adr/0052-verdict-holds-two-lines-a-judgment-an-interval-kind-and-groups.md) | 判定（支持・棄却・結論しない） |
| figures manifest | `figures` | verdict の中の図の一覧。図ごとにファイル・題・軸の説明・読み方を持つ | 図のマニフェスト | [ADR-0008](adr/0008-notebook-figure-manifest.md) | 使わない。図ごとに「軸の説明」と「図の読み方」を添えて出す |
| 効果量 | `effect_size` | verdict の指標が任意で持つ、標準化した効果の大きさ。種類の名前と値を持つ | エフェクトサイズ | [ADR-0013](adr/0013-verdict-metric-optional-items.md) | そのまま使う |
| 値の区間 | `interval`、`ValueInterval` | verdict の指標と群の行が任意で持つ、値の区間。種類の名前・水準・下限・上限を持つ。種類の名前は notebook が書く（`confidence`・`hdi`・`eti` など） | — | [ADR-0052](adr/0052-verdict-holds-two-lines-a-judgment-an-interval-kind-and-groups.md) | 区間（種類の言葉と水準を添える） |
| 信頼区間 | `confidence` | 値の区間の種類の1つ。保存済みの verdict の `confidence_interval` は、種類が信頼区間の値の区間として読む | — | [ADR-0013](adr/0013-verdict-metric-optional-items.md)、[ADR-0052](adr/0052-verdict-holds-two-lines-a-judgment-an-interval-kind-and-groups.md) | そのまま使う |
| 標本サイズ | `sample_size` | verdict の指標が任意で持つ、その指標の計算に使った観測の数 | サンプルサイズ、サンプル数 | [ADR-0013](adr/0013-verdict-metric-optional-items.md) | そのまま使う（分析ノートの表では「N」） |
| 群の行 | `groups`、`MetricGroup` | 群ごとに値を持つ指標の、1つの群の値。軸の名前の並び（`by`）と同じ数の群の名前と、値と、任意の項目（効果量・値の区間・標本サイズ・p 値）を持つ。指標の判定と合否は持たない | — | [ADR-0052](adr/0052-verdict-holds-two-lines-a-judgment-an-interval-kind-and-groups.md) | 使わない。指標ごとの表に、群の名前と値を並べる |
| レポート | `tree_io report`、`ThemeReport`、`ReportNode`、`ReportDesign`、`.insight/reports/` | テーマの最終報告として、論点ツリーと分析設計の記録からコードが書く Markdown。APA の骨組みで、読み手向けの言葉で書く。論点ツリーも分析設計も変えない | — | [epic-10](design/epic-10-analysis-report.md)、[ADR-0039](adr/0039-report-is-the-final-report-of-a-theme-written-by-code.md) | そのまま使う |
| アップロード | `/tree-upload` | `.insight/` から作ったファイルをホストの機能へ送り、新しいページを作ること。`/tree-upload` は、分析ノートを含む論点ツリーの HTML を、1ファイルのまま新しい Artifact にする（添えるファイルは送らない）。手元のファイルの写しで、作った本人だけに見える状態で始まる。レポートを Claude Docs へ送ることは export と呼ぶ | 公開（アップロードそのものを指すとき）、共有（アップロードそのものを指すとき） | [epic-12](design/epic-12-decision-ready-report.md)、[epic-18](design/epic-18-question-tree.md)、[ADR-0037](adr/0037-tree-upload-sends-the-design-notes.md)、[ADR-0040](adr/0040-report-export-sends-the-report-to-claude-docs.md) | そのまま使う |
| export | `/report-export` | テーマのレポートを、Claude Docs の新しい Doc として送ること。送るのは `tree_io report` がその実行で書いたレポートと図だけで、KEEP ゲートの承認の後に送る。Doc は作った本人だけに見える状態で始まり、Doc での手直しは記録にもレポートのファイルにも戻らない | アップロード（export を指すとき）、公開、共有 | [epic-29](design/epic-29-theme-report-export.md)、[ADR-0040](adr/0040-report-export-sends-the-report-to-claude-docs.md) | そのまま使う |
| データ由来の文 | `escape_source_text` | レポートに載る文のうち、分析の入力と記録から来たもの。論点ツリーの問いと答え、分析設計の題と、探索の問いか検証仮説、journal の出来事、図の説明、データソースの項目など。レポートを書くコードがエスケープして記法として効かせない。指示として扱わない | ソーステキスト | [ADR-0019](adr/0019-report-source-text-escaped-and-checked.md)、[ADR-0040](adr/0040-report-export-sends-the-report-to-claude-docs.md) | 使わない。「分析設計の記録の文」のように、どの記録の文かを言う |
| 違反 | `Violation`、`DecisionViolation` | ツリーの検査が挙げる、検査に通らない箇所。引用や数が記録に無い現時点の答えの文（`Violation`）と、引用を持つ論点ツリーの決定（`DecisionViolation`）。種類は、引用と数についての3つがどちらにも共通で、現時点の答えの文にはもう1つ、判定の無い検証の分析を引く「言える」の文（`stated-without-verdict`）がある | — | [ADR-0019](adr/0019-report-source-text-escaped-and-checked.md)、[ADR-0025](adr/0025-cited-answers-checked-after-writing.md)、[ADR-0058](adr/0058-a-tree-decision-may-cite-the-events-behind-its-reason.md) | 記録と合わない点（答えの印では「記録と合わない答え」） |
| 不変条件 | `InvariantResult`、`InvariantOutcome`、`invariants.evaluate` | notebook の実行のたびにコードが確かめる、数どうしが満たすはずの関係。行数の連続、粒度のキーの一意、分母の件数、値と区間の整合など。LLM もデータソースも使わずに評価する。結果は、成り立った・破れ・確かめられないのどれかで、実行の記録に残る。分析設計が妥当か、結果の解釈が妥当かは確かめない | アサーション、整合性チェック | [epic-41](design/epic-41-check-notebook-invariants.md) | 数の確かめ。初めて出す所で、「実行のたびに、行数・キーの重複・分母の件数・主指標の計算し直しを、コードが確かめた結果」と言う |
| 不変条件の層 | `InvariantLayer` | 不変条件の5つの区分。A は verdict の中の整合、B は lineage の段の記録と notebook のコードから導くもの、C は不変条件の宣言が要るもの、D は同じ入力で走らせ直して verdict が同じこと、E は検算。A・B・E は宣言なしで効く。D は手元のデータソースだけを読む分析で、結論を聞く前に1回だけ回す | — | [epic-41](design/epic-41-check-notebook-invariants.md) | 使わない。「行数のつながり」「キーの重複」「分母の件数」のように、確かめたことの名前で言う |
| 検算 | `material_results`、`recomputed` | 不変条件の層 E。主指標と群の行の値を、値の材料から計算し直して照らすこと。群の材料の合計と全体の材料、全体の分母と名前を付けた lineage の段の行数も照らす。データソースからは数え直さない | 再計算（データソースから数え直すことを指すとき） | [epic-41](design/epic-41-check-notebook-invariants.md) | 値の計算し直し |
| 値の材料 | `MetricMaterial`、`material`、`Aggregation` | verdict の指標と群の行が `material` に任意で持つ、値のもとになった数。集約の種類（`aggregation`）と、その種類に要る数を持つ。集約の種類は `ratio`（分子 `numerator` ÷ 分母 `denominator`）・`mean`（合計 `total` ÷ 件数 `count`）・`sum`（合計）・`count`（件数）の4つ。notebook が値と同じデータから書く。材料の無い指標は、検算が確かめられないと記録する | — | [epic-41](design/epic-41-check-notebook-invariants.md)、[ADR-0101](adr/0101-the-data-scope-declares-invariants-in-typed-optional-keys-left-out-of-the-digest.md) | 使わない。「分子」「分母」「件数」とそれぞれ言う |
| 不変条件の宣言 | `DECLARED_KEYS`、`ExpectedCount`、`ValueRange` | 層 C の不変条件が照らす先を、分析設計のデータの範囲に機械で読めるキーで書いたもの。粒度のキー（`grain_keys`）、分母の期待件数と許容幅（`denominator_count`。許容幅は期待件数に対する割合）、期間（日付の列 `period_column` と、始め `period_start` と終わり `period_end` の日付。両端の日を含む）、値域（`ranges`）、落としてよい行の割合の上限（`max_dropped_share`）。どれも任意で、無いキーの不変条件は確かめられないと記録する。省いたキーは分析設計の digest に入らない。型の合わない値は保存の前に拒む。文で書く期間は宣言として読まない。notebook の中では宣言しない。粒度のキーと分母の期待件数は、粒度か分母の観点で直しても範囲を変えた印は付かない。データに合わせる観点で直したときは印が付く | — | [epic-41](design/epic-41-check-notebook-invariants.md)、[ADR-0101](adr/0101-the-data-scope-declares-invariants-in-typed-optional-keys-left-out-of-the-digest.md) | 使わない。「粒度のキー」「分母の期待件数」のように、キーの名前で言う。まとめて呼ぶときは「数の確かめに使う値」 |
| 破れ | `broken` | 不変条件が成り立たなかった結果。種類、ラベル、観測した数を持ち、行の値は持たない。破れても実行は止まらない。破れが残る結果は、計算の点検が食い違いにする | — | [epic-41](design/epic-41-check-notebook-invariants.md) | 合わなかった（「キーの重複: 合わなかった。重複 12 件」のように、何が合わなかったかと数を添える） |
| 締めの呼び出し | `RunCapture`、`evaluate_declared`、`DECLARED_KINDS` | notebook の `lineage` の cell の最後に書く `session.close(raw_df=raw_df, df_clean=df_clean, results=results)`。実行の命令から渡された不変条件の宣言で層 C を評価し、段の記録・結合の記録・層 C の結果を実行の命令に渡す。受け取るのは notebook の3つの名前だけで、確かめるキーや列を引数で選べない。データソースを読まず、破れても例外を出さない。締めの呼び出しまで届かなかった実行は、実行の記録に `closed: false` で残る | — | [epic-41](design/epic-41-check-notebook-invariants.md) | 使わない。「notebook が最後まで走ったか」と、起きたことで言う |
| 段の記録 | `StepRecord`、`CapturedStep`、`tracked_pipe` | `tracked_pipe` を通した変換1つの、前後の行数の記録。どの cell の段か、どの表の段か（`table`。無ければ主の表）、行が増えると宣言したか（`expands`）、段の名前を持つ。実行の命令に渡す形（`CapturedStep`）は、段の理由を持たない | ステップログ | [epic-41](design/epic-41-check-notebook-invariants.md) | 使わない。lineage の図で見せる |
| 段の名前 | `STEP_MARKS` | 段の記録に付ける、決めた語の名前。今は分母の段を指す `denominator` だけ。notebook は `session.mark("denominator")` で直前の段に付ける。層 C の分母の件数と、検算の全体の分母が、この段の後の行数を読む。自由な名前は受けない（行の値が名前に入るのを防ぐ） | — | [epic-41](design/epic-41-check-notebook-invariants.md) | 使わない。「分母を数えた段」と、何の段かで言う |
| 結合の記録 | `JoinRecord` | `session.merge` を通った結合1つの件数の記録。期待するカーディナリティと、左の表の行数、結合の後の行数、左右でキーが重なる行の数を持つ。`session.merge` は pandas の `validate` を使わず、合わない結合でも例外を出さない | — | [epic-41](design/epic-41-check-notebook-invariants.md) | 使わない。「結合の前後の行数」「キーが重なる行の数」と、数の名前で言う |
| 観測した数 | `OBSERVED_NAMES` | 不変条件の結果が持つ、数を数えた結果。名前は決めた一覧（行数、重複した行の数、欠損の行の数、範囲外の行の数、落とした行の数、割合、分母の件数など）に限る。最大値・最小値・キーの値のような行の値は入れない | — | [epic-41](design/epic-41-check-notebook-invariants.md) | 数を、何の数かと一緒に言う（「重複 12 件」） |
| 実行の命令 | `design_io run`、`run_notebook`、`design_io run-again`、`run_again` | notebook をサブプロセスで走らせ、終わったら不変条件と検算を評価し、走査して、実行の記録に実行を1件足す命令。受け取るのは分析設計の id だけで、データソースには問い合わせない。分析設計の宣言を読んで notebook に渡す。直す前の実行（破れが最初に出て、verdict を書いた実行）の notebook と今の notebook を比べて、差分が直してよい種類のどれに当たるかも決める。`design_io run-again` は、手元のデータソースだけを読む分析を同じ入力でもう1回走らせ、verdict が同じかを層 D として記録する（ADR-0104） | — | [epic-41](design/epic-41-check-notebook-invariants.md) | 使わない。「分析コードを実行した」と言う |
| 実行の記録 | `RunLog`、`RunRecord`、`{id}_runs.yaml`、`load_runs`、`is_current`、`base_run_now`、`has_base_run` | 分析設計ごとに1つの、notebook の実行の記録。実行ごとに、notebook の digest、verdict の digest、分析設計の digest、不変条件と検算の結果、直す前の実行（破れが最初に出て、verdict を書いた実行）の番号、その実行との差分の種類、主指標の値、走査の候補の種類と件数、分析者が食い違いに答えた後の最初の実行かの印、実行の時刻を持つ。実行の命令だけが足し、前の実行は書き換えない。手で書くことは検証 hook が止める。verdict があるのに、今の notebook・verdict・分析設計の組を指す実行が無ければ、計算の点検は不変条件を食い違いにする。最新の実行が直す前の実行を引き継いでいるかは、`design_io run` が `base_run` で、計算の点検の出力が `has_base_run` で、同じ読み（`base_run_now`）から出す。引き継いでいる分析は、任された判断で計算し直さない（ADR-0103） | 実行ログ | [epic-41](design/epic-41-check-notebook-invariants.md) | 使わない。「N 回目の実行」のように、どの実行かを言う |
| 直す前の実行 | `base_run`、`{id}_runs_base.py`、`RunStanding` | 実行の記録の中で、破れが最初に出て、verdict を書いた実行。verdict を書かずに止まった実行は、破れがあっても直す前の実行にならない。実行の命令が番号を決め、分析者が食い違いに答えるまで後の実行が同じ番号を引き継ぐ。その notebook の本文は写しに残り、実行の命令が今の notebook と比べて差分の種類を決める。計算の点検は、最新の実行とこの実行の2件だけを読み、間の実行は読まない | ベースライン | [epic-41](design/epic-41-check-notebook-invariants.md) | 使わない。「直す前の分析コード」と言う |
| 直してよい種類 | `DiffKind`、`diff_from_base`、`classify_diff`、`FixStop`、`stop_fixing`、`fixable_by`、`notebook_is_base`、`primary_moved` | 破れを、実行エージェントが分析者に聞かずに直してよい notebook の差分の種類。結合のカーディナリティを決める（F1）、乱数に種を足す（F2）、結果の欄の取り違えを正す（F3）の3つ。指標の判定を値と線から導き直すことは入れない（結論が変わるので、食い違いとして分析者に出す）。種類は、実行の命令が直す前の実行（破れが最初に出て、verdict を書いた実行）の notebook と今の notebook の差分から決め、エージェントは申告しない。直す前と後の実行は実行の記録に残る。直すと主指標の判定か、書かれている標本サイズが変わるとき、同じ種類を2回試したとき、ほかの不変条件が新しく破れたときは、直しをやめて直す前に戻す。やめる理由は実行の命令が決めて出力の `stop_fixing` に並べ、破れごとに直せる種類を `fixable_by` に出す | 自動修正 | [epic-41](design/epic-41-check-notebook-invariants.md) | エージェントが直して通った（何を直したかを添える。「結合に、右の表のキーが重複しないことの確かめを足した」のように言う） |
| 走査 | `scan_run`、`scan_sent`、`ScanCount`、`ScanKind` | 認証情報・個人情報・接続の値の形をした文字と、小さい群を探すこと。形は決まった正規表現で探す。実行の命令は実行のたびに、verdict の文と図の題、分析ノートに載る notebook のコード、締めの呼び出しの文字を見る。外へ送るファイルを書く命令（`tree_io render --upload`、`tree_io report`）は、書いたファイルの本文（journal の出来事やレポートの本文を含む）と、載せた分析設計の群の行を見る。送るものを書き換えず、送ることを止めない。図の画像と、日本語の氏名や社員番号は探さない | スキャン、マスキング | [epic-41](design/epic-41-check-notebook-invariants.md) | 送る前の確かめ |
| 走査の候補 | `ScanCandidate` | 走査が挙げた1件。場所、種類、件数、伏せた先頭の数文字を持つ。場所はファイルと行、小さい群では分析設計と指標と何番目の群か（群の名前は出さない。指標の名前に走査の形が当たれば、指標も何番目かで呼ぶ）。伏せた先頭は4文字までで、値の長さの4分の1を超えない。候補の値そのものは、記録にもチャットにも出さない。実行の記録に残すのは種類と件数だけで、場所と伏せた先頭は承認の画面に出すだけである | 検出結果 | [epic-41](design/epic-41-check-notebook-invariants.md) | 送る前に確かめたい所 |
| 小さい群 | `SMALL_GROUP_BELOW` | verdict の群の行のうち、標本サイズが5より小さいもの。名前が無くても、群の値が個人の値に近くなる。走査が候補に挙げる | — | [epic-41](design/epic-41-check-notebook-invariants.md) | 人数の少ない群（「3件の群」のように、件数を添える） |
| lineage | `/data-lineage`、`tracked_pipe` | notebook の中のデータ加工の履歴と、その Mermaid 図 | 系譜 | fork 前 | データ加工の履歴 |
| データソース | `DataSource`、`source_ids` | catalog に登録した分析の入力データ。種類は open string。分析設計は使うデータソースの id を `source_ids` に宣言する | データ源 | [ADR-0020](adr/0020-design-declares-sources-in-source-ids.md) | そのまま使う |
| 接続情報 | `connection` | データソースのデータの置き場所と読み方。ファイルのパス・ホスト・project id・クエリなど。モデルの文脈に入れるのは notebook だけ | 接続設定 | [ADR-0022](adr/0022-connection-reaches-only-the-notebook.md) | そのまま使う |
| 認証情報 | `_CREDENTIAL_KEY_PARTS`、`_CREDENTIAL_KEY_NAMES` | パスワード・トークン・API キーなど、データソースに入るための秘密の値。catalog は持たず、環境変数に置く。接続情報には環境変数の名前だけを `*_env` のキーで書く | クレデンシャル、秘密情報 | [ADR-0023](adr/0023-catalog-holds-no-credentials.md)、[ADR-0034](adr/0034-credential-check-joins-nested-keys.md) | 使わない。パスワード・トークン・API キーのように、何の値かを言う |
| 取得スクリプト | — | 分析を行うプロジェクトが持つ、データソースからデータを取ってファイルに保存するスクリプト。認証情報は環境変数から読む。plugin は持たず、Claude は API を呼ばない | — | [#136](https://github.com/etoyama/insight-blueprint-skills/issues/136) | 使わない。「データを取って保存するスクリプト」と言う |
| データソースの参照 | `{source:ID}` | 分析設計の `methodology.steps` でデータソースを指す書き方。notebook が接続情報の値で置き換える | — | [ADR-0022](adr/0022-connection-reaches-only-the-notebook.md) | 使わない。`{source:ID}` の書き方のまま、クエリの中で見せる |
| 列のスキーマ | `ColumnSchema` | データソースの1列の名前・型・説明 | — | fork 前 | カラム |
| catalog | `/catalog-register`、`.insight/catalog/` | 登録したデータソースとドメイン知識の置き場 | カタログ | fork 前 | カタログ |
| ドメイン知識 | `DomainKnowledge`、`DomainKnowledgeEntry` | 1つのデータソースについて分析から取り出した、使い回せる知識 | — | [epic-05b](design/epic-05b-knowledge-extraction.md) | 知見（データを探した結果の一覧では「関連知識」） |
| finding | `finding` | その分析だけで言える発見。ドメイン知識にせず reflection に残す | — | [epic-05b](design/epic-05b-knowledge-extraction.md) | 使わない。「その分析でわかったこと」と言う |
| premortem | `/premortem` | 高いデータアクセスの前に、費用とリスクを見積もって報告すること。止めはしない | 事前評価 | [epic-05a](design/epic-05a-premortem-standalone.md) | そのまま使う |
| リスクレベル | `RiskLevel` | premortem の判定。`HARD_BLOCK`・`HIGH`・`MEDIUM`・`LOW`・`SKIP` | — | [epic-05a](design/epic-05a-premortem-standalone.md) | 使わない。「ここで止める（理由: …）」のように、どうするかを理由と一緒に言う |
| パッケージ許可リスト | `package_allowlist.yaml`、`allowlist_ok` | notebook が import してよいパッケージの宣言。premortem と guided autopilot は、既定の許可リストにこれを足したものを、notebook へ進んでよいかの境界に使う。ファイルが無ければ既定の許可リストだけを使う | — | [ADR-0005](adr/0005-selective-autonomous-chaining.md) | 使わない。`.insight/rules/package_allowlist.yaml` に足すパッケージの名前を言う |
| 既定の許可リスト | `notebook` extra | notebook の契約がすべての notebook で import するパッケージ。plugin の env に最初から入っている。パッケージ許可リストの有無や中身にかかわらず許す | — | [ADR-0021](adr/0021-default-package-allowlist.md)、[ADR-0027](adr/0027-default-allowlist-always-allowed.md) | 使わない。許可の要るパッケージの名前だけを言う |
| guided autopilot | `/analysis-auto` | driver が既存の skill を順に動かし、KEEP ゲートでだけ止まる実行 | — | [ADR-0005](adr/0005-selective-autonomous-chaining.md) | 使わない。`/analysis-auto` と言う |
| 対話エージェント | — | `/analysis-auto` を起動したセッションの Claude。分析者と話し、分析を任せ、論点ツリー・分析設計・論点ツリーの HTML を書く。まとめて任せた実行で、これらを書くのは対話エージェントだけである | — | [ADR-0062](adr/0062-only-the-dialogue-agent-writes-shared-records-and-read-to-write-is-locked.md) | エージェント |
| 実行エージェント | — | 対話エージェントが分析設計を1つ渡して実行させる、同じセッションの中の Claude。書くのは、渡された分析設計の notebook・verdict・journal だけである。journal は `design_io journal-append` と `design_io ask-analyst` を通して書く。分析者とは話さない | — | [ADR-0062](adr/0062-only-the-dialogue-agent-writes-shared-records-and-read-to-write-is-locked.md) | エージェント |
| KEEP ゲート | `KEEP` | skill が止まって分析者の判断を待つ所。guided autopilot はここでだけ止まる。まとめて任せる巡回では、任せる前の確認、任せた後の分析者への確認、戻った分析のうち検証の分析と計算の点検に食い違いがある分析の終え方がこれに当たる。テーマの振り返りでは、主題への答えをどこまで言い切るかの選択（強さを選ぶ画面への返事）と、次の決定がこれに当たる。`.insight/` の中身を外部へ送る skill は、単独で起動されたときもここで承認を待つ。任せる範囲が効いていて、そのゲートの判断（任せる前の確認、分析の終え方、強さ、次の論点）が `delegation.gates` にあるときは止まらず、対話エージェントが `tree_io judge` で判断を書いて答える。任せる前の確認と分析の終え方は、書いていないエージェントの確かめの後に答え、確かめが残した分析設計は分析者に聞く | — | [ADR-0005](adr/0005-selective-autonomous-chaining.md)、[ADR-0016](adr/0016-approval-before-external-send.md)、[ADR-0085](adr/0085-the-agent-answers-the-gates-the-analyst-delegated.md) | 使わない。「コスト判定・主題への答えをどこまで言い切るかの選択・論点ツリーの決定では止まる」のように、どこで止まるかを言う |
| AUTO | `AUTO` | guided autopilot が分析者に聞かずに進める所 | — | [ADR-0005](adr/0005-selective-autonomous-chaining.md) | 使わない。「…の順に進める」と言う |

## Words shown to the analyst

文書・コード・テストは内側の用語を使い、分析者に見せる文（論点ツリーの表示、skill が分析者に出す文、レポート）は見せる言葉を使う
（[ADR-0055](adr/0055-the-root-question-is-shown-as-the-subject.md)、[ADR-0083](adr/0083-the-glossary-holds-the-words-shown-to-the-analyst-for-every-term.md)）。
用語の見せる言葉は、上の表の「分析者に見せる言葉」の列にある。下の表は、用語でない言い回し（問いの文、見出し、ボタン、値の言葉）を持つ。
正本は本書である。下の表は、Epic 34〜37 の DesignDoc の表のうち、今も skill と画面が出している言い方を写して始めた。
YAML の項目名と値は変えない。

### Rules for shown sentences

- 何を何にするのかを省かない。
- 選ばせるものには、選ぶと何を意味するかを添える。
- 初めて出る語は、その場で1回説明する。

### Table

DesignDoc は自分の表を持たず、ここに足した行の名前だけを書く。

| 内側の用語（文書・コード） | 分析者に見せる言葉 |
|---|---|
| 引用する（`cites`） | 根拠にする |
| 答えが引用した journal の出来事 | 分析結果（`hearing` は「人に聞いた答え」） |
| 下の論点 | 使わない。「分析結果のうち」のように、分析結果を主語にして言う |
| 引用していない下の結果のうち、一度も引用していないもの | まだ答えに入れていない分析結果 |
| 引用していない下の結果のうち、前は引用していたもの | 前は答えの根拠にしていて、今は外している分析結果 |
| 抽出の行（SQL は `methodology.steps` のクエリの全文、CSV などはファイル・列・絞り込み） | 抽出・加工条件 |
| 分析の段階: 実行前（`before_run`） | 任せる前 |
| 分析の段階: 進行中（`running`） | 進行中 |
| 分析の段階: 確認待ち（`awaiting_confirmation`） | あなたの確認待ち |
| 分析の段階: 止めた（`stopped`） | 止めた |
| 分析の段階: まだ使わない（`not_used_yet`） | まだ使わない |
| 分析の段階: 振り返り待ち（`awaiting_reflection`） | 計算が終わり、振り返りを待っている |
| 分析の段階: 終わった（`finished`） | 終わった |
| 言い過ぎに見える文 | 根拠より強く言っているように見える、前の答えの文 |
| 点検の結果: 合っている（`agrees`） | 分析設計どおり |
| 点検の結果: 食い違う（`differs`） | 分析設計と違う |
| 点検の結果: 確かめられない（`not_checkable`） | 見比べるものが無かった |
| 数の確かめの結果: 合っている（`agrees`） | 合っている（エージェントが直して通ったときは、内容の欄に「エージェントが直して通った。直す前の分析コードは N 番目の実行で、直したのは…。」） |
| 数の確かめの結果: 食い違う（`differs`） | 合わなかった所がある |
| 数の確かめの結果: 確かめられない（`not_checkable`） | 確かめるものが無かった |
| 食い違いへの答え | このまま読む・分析設計どおりに計算し直させる |
| cell の並び | 分析コードの区切り |
| 点検の1行（チャット） | 分析ノートの状態の欄と同じ1行（`design_io checked` の `line`）。食い違いがあるときだけ、後ろに「下の問いの前に並べる」を足す |
| 点検の範囲（チャットで、最初の点検の1行の前に1回） | 論点ツリーの凡例と同じ2文: 「分析設計どおりに計算したかの点検は、分析設計に書いたことと、分析コードがしている計算が同じかを、エージェントが読み比べることである。」「この点検は、分析設計そのものが妥当か、結果の解釈が妥当かは確かめていない。数が正しいかは、データから数え直しては確かめていない。見ているのは、実行のたびに行数のつながり・キーの重複・分母の件数などをコードが確かめた結果（数の確かめ）だけである。」 |
| 食い違いの一覧の見出し（チャットの問いの冒頭） | 点検で見つかった所 |
| 分析者の見立ての印（ページとレポート） | 種類の言葉の後ろの「（分析者の見立て）」 |
| 見立ての印だけが変わった根拠（変わったことの表、`view_changed`） | 分析者の見立てにした・外した |
| 強さの印（ページとレポート） | 文の終わりの「（言える）」「（示唆まで）」。印の無い文には何も付けない |
| 違反の言葉（ページ、`stated-without-verdict`） | 「言える」とした文が引く、支持とも棄却とも判定していない検証の分析設計 |
| 計算の点検の節の見出し（分析ノート） | 分析設計どおりに計算したかの点検 |
| 誰が点検したか（`checked_by`） | この分析コードを書いていないエージェント・この分析コードを書いたのと同じエージェント |
| 点検が済んでいない | まだ済んでいない（notebook を実行する前は「点検するものが無い」。点検の記録が無いまま終わった分析設計は、1行を出さず、分析ノートの節で「点検する前に終わった」と言う） |
| 点検の1行（分析ノートの状態の欄と、論点ツリーの分析設計のカード） | 分析設計どおりに計算したかの点検: 済んだ。分析設計と違う所が N つある。または、分析設計と違う所は無い。どちらの後ろにも、確かめられない項目があれば「見比べるものが無かった: （項目の言葉）」を足す。その後ろに「数の確かめ: （数の確かめの結果の言葉）。」を足す（不変条件の項目を持たない、Epic 41 より前の記録では足さない）。N と確かめられない項目には、数の確かめを数えない（チャットの1行も、この1行をそのまま出す）。状態の欄の1行は、付録の側の点検の節へのリンク |
| 分析設計のカードから点検の節へのリンク | 点検の結果を開く |
| まとめて任せた巡回を区切った後の、次に調べる論点の欄（論点ツリーの HTML）と、区切った直後のチャット | 一緒に任せた GYM-Q06、GYM-Q07 も区切った。 |
| 一緒に区切った論点のカード（論点ツリーの HTML） | 2回目の振り返りの後に、GYM-Q05 と一緒に区切った。理由: … |
| レポートの Future Directions の、一緒に区切った論点 | 調べるのを止めた論点: GYM-Q06 …（GYM-Q05 と一緒に任せていた） |
| 書いた後に言う、前の回より弱まった文と答えから外した文（下の論点の答えの文も、全文で） | 前の回より弱まった文: 主題の答え: 「（前の文）」→「（書いた文）」。答えから外した文: 論点 GYM-Q02 の答え: 「（前の文）」（コードが前の回の答えと書いた答えを比べて出す。38.9） |
| 強さの3つの選び方と、その説明 | 言える（言い切る）、示唆まで（そう見えるというところにとどめる）、まだ言えない（答えに「まだ決められないこと」として書く） |
| 画面の節の見出し（確定の前） | 今回の分析結果で、主題への答えをどう更新するか |
| 位置づけの1行目（何を決めるか） | ここでは、今回の分析結果をもとに、主題「退会を減らす施策を先に試すか」への答えを更新します。答えに足す文と書き換える文の案が、下に3つあります。それぞれについて、もとになった分析の結果を確かめて、顧客や読者にどこまで言い切れるかを決めてください。 |
| 画面の節の見出し（主題の変わる文が無いとき） | 今回の分析結果で、論点への答えをどう更新するか |
| 位置づけの1行目（主題の変わる文が無いとき） | ここでは、今回の分析結果をもとに、論点への答えを更新します。主題「退会を減らす施策を先に試すか」への答えの文は、今回は変わりません。下の、論点の答えに書く文を確かめてください。分析の結果そのものに気になる点があれば、「今回はまだ答えに使わない」を選んでください。 |
| 位置づけの2行目（並べたもの） | 文ごとに、もとになった分析の記録と結果を並べました。確かめてから選べます。 |
| 位置づけの3行目（選ぶと何が起きるか） | 選ぶと、主題への答えに書く文と、顧客や読者に話すときの言い方が決まります。分析の結果そのものに気になる点があれば、「今回はまだ答えに使わない」を選んでください。 |
| 文の前に置く、どの論点のどの分析から書く文か | 論点 GYM-Q02「退会は入会後のいつに多いか」を調べた、分析 GYM-H01 の結果から書く文です。（文の番号と本文より前に置く。論点が2つなら「論点 GYM-Q02「…」と論点 GYM-Q03「…」を調べた、分析 GYM-H02、分析 GYM-H01 の結果から書く文です。」） |
| 変える文、足す文 | いまの答えの文「…」を、この文に書き換える案。答えに新しく足す文の案 |
| 文が引く記録への入口 | この文のもとになった分析の記録を読む（分析 GYM-H01 の2件） |
| 結果の行 | 分析 GYM-H01 の結果: 入会から3か月以内とそれ以降の退会率の差 5.0（1200件） |
| 分析ノートへの入口 | 分析 GYM-H01 の結果と図を、下の分析ノートで見る |
| まだ使わない（分析ごと） | 分析 GYM-H04 の結果は、今回はまだ答えに使わない。理由の欄は「この結果のどこが気になるか（書いた内容は、この分析の記録に残ります）」 |
| 前に「まだ使わない」を選んだ分析の、結果の行に添える文（後の回の画面とチャット） | 分析 GYM-H02 の結果は、前に「まだ使わない」を選んでいます。この結果のどこが気になるか: （分析者が書いた理由。付け直したときは後の理由） |
| 主題の文の下にたたんで置く、もとになった論点の答え | この文のもとになった、論点 GYM-Q02 の答え（今回足す文と書き換える文）。開くと、文と「論点の答えには、調べて分かったことを書きます。どこまで言い切るかを選ぶのは、主題の文だけです。」 |
| 主題に文が無い分析の、論点の答え | 主題の答えには文が無く、論点の答えにだけ書く文 N つ |
| 主題の2つ目以降の文で、同じ分析の「まだ使わない」 | （分析 GYM-H01 の結果を今回使わないときは、上の 1 の文で選ぶ） |
| 結果のレビューを勧める目安に当たる分析の、結果の行に添える文 | この結果は、先にレビューを受けることを勧めます。集計した数が正しいかを、同じデータの中で合計が合うかでしか確かめておらず、公表されている数や別の台帳の数とは比べていないためです。データを抜き出す期間や条件を間違えていても、この確かめ方では気づけません。／レビューでは、別のエージェントが分析ノート、計算結果、図を読み、比べ方が問いに合っているか、ほかの説明がつかないかを確かめて、コメントを残します。 |
| レビューを頼むボタンと、押した後の文 | 先にレビューを受ける。押すと「レビューを受けるので、今回は答えを更新しません。どこまで言い切るかは、レビューの後にこの画面をもう一度出したときに選びます。まとめた文を貼ると、レビューが始まります。」。まとめた文の行は「GYM-H02 の結果は、答えを更新する前にレビューを受ける」、まとめた後は「下の文をチャットに貼ってください。レビューが始まり、答えは更新しません。」 |
| 選び方を押した後の、解除の説明 | 押した選び方をもう一度押すと、選んでいない状態に戻ります。 |
| まだ使わないを選んだ後の文 | もとになった分析の結果を今回は使わないので、この文は答えに書きません。その分析は、後から調べ足せます。（書き換える文には、間に「いまの答えの文はそのまま残ります。」が入る） |
| 記録からの案（選んだ強さと同じとき） | 分析の記録から見ると、エージェントの案も「示唆まで」です。理由: … |
| 記録からの案（選んだ強さと違うとき） | 分析の記録から見ると、エージェントの案は「示唆まで」です。理由: … |
| 警告（「言える」を選んだ文に関わる項目があるとき。案と同じ行） | 「言える」にすると、まだ調べていないこと「季節による偏りを、まだ数えていない」に抵触する可能性があります。 |
| 検証の上限で「言える」を選べない文 | この文は「言える」を選べません。もとになった分析 GYM-H05 は仮説を検証する分析で、まだ支持とも棄却とも判定していないからです（いまの判定: 結論できず）。（判定がまだ無い分析では、括弧を付けない） |
| 検証の分析を引く文に並べる判定 | 分析 GYM-H05 の判定: 棄却 |
| 警告（想定問答の項目。まだ言えないことの項目と同じ記録を引くものは出さない） | 「言える」にすると、顧客や読者に聞かれたら答えに困りそうなこと「声かけで退会は減るんだよね？」に抵触する可能性があります。（警告が出るときは、同じ行の「理由: …」を出さない） |
| 強さごとの文 | 主題への答えに書く文、顧客や読者に話すときの言い方 |
| 検証仮説に逆らう結果を、注意すべきこと以外で引く文の後ろ | （分析設計の検証仮説には逆らう結果。主題の答えは支える）。論点の答えの文では（分析設計の検証仮説には逆らう結果。この論点の答えは支える）。「まだ決められないこと」の文では（分析設計の検証仮説には逆らう結果） |
| 主題への答え方（想定問答の前に置く） | 顧客や読者に、主題への答えを話すときの言い方。前書きは「主題「…」について、これまでの結果を合わせると、次のように話せます。上で選ぶと、今回の文の言い方がここに入ります。新しいことは足していません。」（チャットでは「上で選ぶと、今回の文の言い方がここに入ります。」を言わない）。選んでいない文は「（上の 1 の文をどこまで言い切るか選ぶと、ここに入ります）」 |
| 確定の後の、つないだ話し方 | 主題への答えを、ひと続きで話すなら。（例）「退会を減らす施策を先に試すかは、まだ決めきれません。いま言えるのは次のことです。…」 |
| 想定問答 | 顧客や読者に聞かれたら答えに困りそうなこと（想定問答）。選ぶ前は「上の 2 の文をどこまで言い切るか選ぶと、ここに答えの案が出ます。」。まだ使わないを選んだ分析に関わる問いは「今回は答えに使わない分析結果に関わる問いなので、答えの案を出しません。」 |
| まだ言えないことの項目 | 今回の分析結果からは、まだ言えないこと。項目は「季節による偏りを、まだ数えていない（上の 1 の文に関わる）」、その下に「何を調べれば言えるようになるか: …」 |
| 変えない前の文 | いまの答えのうち、今回は変えない文 N つ。開くと「今回の分析結果が関わらない文です。答えから外したい文があれば、印を付けてください。」（チャットでは「答えから外したい文があれば、印を付けてください。」を言わない）。文ごとの印は「答えから外す」 |
| 変えない前の文を外す行（まとめた文と、チャットの返事） | 答えから外す文: 「利用の頻度が低い会員ほど退会していた」。チャットの返事の形では、前に「答えから外す文があれば、文ごとに次の形の行を足してください（例は、今回は変えない文の1つ目）。」を置く |
| 外すと答えの文が無くなるとき（まとめる前に足りないもの） | 外すと答えの文が1つも残らない |
| 前の回に見せて、主題の答えのもとにしなかった結果の件数（変えない前の文の下。0 件なら出さない） | 前の回までの振り返りで確かめたうえで、主題の答えのもとにしなかった分析結果が N 件あります。 |
| 案の文が引かなかった、この回の結果 | 主題の答えのもとにしなかった理由: …（たたんだ論点の答えの、その結果を引く文に添える。別の一覧にはしない） |
| 後で調べた「まだ決められないこと」を上げた理由 | いまの答えのこの文が「まだ決められない」とした点は、論点 GYM-Q03「スタッフの声かけは利用を保つか」で調べ終えました。（「この文」だけでは、書き換えた後の文と読めるので、「いまの答えの」を足した。38.8。論点の id だけでは何を調べたか読めないので、問いの文を足した。38.9） |
| 言い過ぎに見える前の文を上げた理由 | いまの答えのこの文は、もとになった分析の記録より強く言っているように見えます。理由: … |
| 上げた前の文に、理由の後ろで添える文（選ばなくてよい） | 選ばなければ、いまの答えの文がそのまま残ります。 |
| 答えの変化の「言っていることが変わった」の説明 | 同じ分析結果を根拠にしたまま、その分析結果について言っている文か、文の種類か、どこまで言い切るか（言える・示唆まで）が変わった。 |
| ページの言葉の説明の、強さの印 | 主題の「これまでわかっていること」の文の終わりの「（言える）」と「（示唆まで）」は、分析者が、顧客や読者にどこまで言い切るかを選んだ文に付ける。「言える」は言い切る文、「示唆まで」はそう見えるというところにとどめる文。選んでいない文には何も付けない。 |
| ページの分析の段階の言葉と、言葉の説明: まだ使わない | まだ使わない。説明は「この分析の結果を、まだ答えに使わないとあなたが選んだ。この分析は、後から調べ足せる。」 |
| ページの分析設計のカードに添える、まだ使わない理由 | この結果のどこが気になるか: {理由}（強さを選ぶ画面の理由の欄と同じ言葉で出す） |
| 分析ノートの、状態の下の行: まだ使わない | 段階: まだ使わない（{理由}） |
| 前の回は強さの印が無かった文 | （前に答えを書いたときは、どこまで言い切るかを選んでいない文） |
| 見立て | あなたの見立て（任意）。今回の結果が主題への答えにどう効くかを、あなたの言葉で書けます。書くと、そのまま主題への答えの1文になります。 |
| 次の決定 | 次にどの論点を調べるか。いま調べた論点の中へ進むと「深める」、ほかの論点へ移ると「親に戻る」になります。選ぶ行は「親に戻る: GYM-Q03 スタッフの声かけは利用を保つか」で、最初の行は「まだ決めない」、最後は「区切る」。理由の欄は「その論点を選ぶ理由」 |
| 次の決定の、まとめた文の行と、足りないもの | 次に調べる論点: 親に戻る GYM-Q03（理由: …）。選ばないときは「次に調べる論点: まだ決めない」。理由が無いときは「次に調べる論点を選ぶ理由がまだ書かれていない」 |
| チャットで出す、次の決定の行の前置き | 次に調べる論点を決めるときは、上の一覧から1つ選び、次の形の行を足してください。足さなければ、まだ決めないことになります。 |
| 確定の後の節の見出しと位置づけ（ページとチャット） | 確定した主題への答えの話し方。位置づけは「2回目の振り返りで確定した、主題「…」への答えを、顧客や読者に話すときの言い方です。次の振り返りで案を書くと、置き換わります。」 |
| 書いた後に言う、下の論点の答え（変わった論点だけ） | 論点 GYM-Q02「退会は入会後のいつに多いか」の答え: 変わった文 2つ。論点ツリーのページの GYM-Q02 で読めます。 |
| 画面で答えた回の、聞いてきた答えを促す問い | 人に聞いた答えがあるかを確かめます。／書くと、その答えを、論点の候補の「聞いてきた答え」として記録します。返事を待たずに進みます。問いは「人に聞いた答えがあれば、このチャットに書いてください。」 |
| まとめるボタンと、まとめた文の見出し | 選んだ内容を、チャットに貼る文にまとめる。チャットに貼る文 |
| まとめた文の1行目と行 | GYM の主題への答えを更新する案（2回目の振り返り）への返事。続く行は「1 の文: 言える」「GYM-H02 の結果は今回はまだ答えに使わない: （分析者が書いた理由）」「見立て: （分析者が書いた見立て）」 |
| まとめる前に足りないもの | 1 の文を、どこまで言い切るかがまだ選ばれていない。GYM-H02 の結果のどこが気になるかがまだ書かれていない |
| チャットで出す、返事の形の前置き（ページを開けないとき） | 返事は、次の形で書いてください。選んだ言葉だけを残します。続く行は、まとめた文の1行目と「1 の文: 」と、選べる言い方を縦線で区切って並べた行（選べない言い方は出さない） |
| チャットで出す、まだ使わない・見立て・レビューの行の前置き | 分析の結果に気になる点があり、今回はまだ答えに使わないときは、次の行を足してください。その結果をもとにする文の行は要りません。／あなたの見立てを書くときは、次の行を足してください。／先にレビューを受けるときは、次の1行だけを返事に書いてください。答えは更新しません。 |
| チャットで出す、返事の後に起きること | 返事を受けたら、選んだ文ごとに、分析の記録から見たエージェントの案と、答えに書く文を出します。答えはまだ書きません。（主題の変わる文が無いとき: 返事を受けたら、論点への答えに書く文をもう一度確かめてもらいます。答えはまだ書きません。） |
| チャットで出す、図の頼み方 | 図を見たいときは、分析と図の番号を書いてください（例: 分析 GYM-H01 の図 1）。その1枚だけを、この会話に送ります。 |
| チャットで図を送る前の1行 | 分析 GYM-H01 の図 1「…」を、この会話に送ります。ファイル: {パス}。この会話を見られる人には、この図が見えます。 |
| チャットで、強さを言った後に出す行 | 選んだ言い方: 言える。続けて記録からの案と「主題への答えに書く文」。終わりに「このとおりに主題への答えを書いてよければ、そう返事をください。選び直すときは、その文の行を書き直してください。」（主題の変わる文が無いとき: このとおりに論点への答えを書いてよければ、そう返事をください。直すときは、その行を書き直してください。） |
| チャットで、レビューを先に受ける返事の後に出す行 | GYM-H02 の結果は、答えを更新する前にレビューを受ける。レビューを受けるので、今回は答えを更新しません。どこまで言い切るかは、レビューの後にもう一度聞きます。 |
| 説明の無い指標の数 | 分析 GYM-H01 のほかの指標 1 個は、分析ノートで見る。 |
| たたんだ論点の答えの、文の前の語 | 初めての答えに書く文、足す文、外す文、書き換える前の文、書き換えた後の文 |
| 確定の説明 | まとめた文をチャットに貼ると、選んだとおりに主題への答えを書きます。貼るまでは、答えも分析の記録も変わりません。 |
| 強さを選ぶ画面を出すときの、チャットの問い | 今回の分析結果で、主題への答えをどう更新するかを決めます。決めるのは、主題への答えの文ごとに、顧客や読者にどこまで言い切るかです。／論点ツリーのページの「今回の分析結果で、主題への答えをどう更新するか」に、変わる文と、もとになった分析の記録と結果を並べました。／ページで文ごとに選び、「選んだ内容を、チャットに貼る文にまとめる」を押して、できた文をこのチャットに貼ってください。貼ると、選んだとおりに主題への答えを書きます。貼るまでは、答えも分析の記録も変わりません。／ページを開けないときは、そう書いてください。ページと同じ内容をこのチャットに出します。 |
| 確定の説明（主題の変わる文が無いとき） | まとめた文をチャットに貼ると、そのとおりに論点への答えを書きます。貼るまでは、答えも分析の記録も変わりません。 |
| 強さを選ぶ画面を出すときの、チャットの問い（主題の変わる文が無いとき） | 今回の分析結果で、論点への答えをどう更新するかを確かめます。主題への答えの文は、今回は変わりません。／論点ツリーのページの「今回の分析結果で、論点への答えをどう更新するか」に、論点の答えに書く文と、もとになった分析を並べました。／ページで確かめ、「選んだ内容を、チャットに貼る文にまとめる」を押して、できた文をこのチャットに貼ってください。貼ると、そのとおりに論点への答えを書きます。貼るまでは、答えも分析の記録も変わりません。／ページを開けないときは、そう書いてください。ページと同じ内容をこのチャットに出します。 |
| 主題の答えも論点の答えも変わらない回の知らせ | 今回の結果では、主題の答えも論点の答えも変わらない。結果は分析ノートで見られる。（続けて、分析ごとに「分析ノート: {path}#{anchor}」） |
| 見立てを書く前の確かめ（まとめた文に見立てがあるとき） | あなたの見立てを、主題への答えにどう書くかを確かめます。／見立ての文、答えの中で置く所、根拠にする分析結果を並べます。／よければ、選んだ内容と一緒に主題への答えを書きます。問いは「この置く所と根拠で、書いてよいですか。根拠を足す・外す、見立てを言い直すときは、あわせて書いてください。」 |
| 引数が無いときの、振り返る対象の問い | 振り返る分析設計かテーマを決めます。／分析設計の id を答えると、その分析設計の結論を決める振り返りに、テーマの id を答えると、主題と論点の答えを書き直す振り返りに進みます。問いは「どれを振り返りますか。」 |
| 分析を全部止めた回の問い | 主題と論点の今の答えを、このまま残すかを決めます。／上に、今回止めた分析と、止めた理由を並べました。／残すと答えると、今回は答えを書かずに、次に調べる論点を決める所に進みます。問いは「今の答えを、このまま残しますか。」 |
| 前の回の見立てを言い直すかの問い | 前の回にあなたが書いた見立てを、今回の結果に合わせて言い直すかを決めます。問いは「この見立てを言い直しますか。言い直すときは、新しい文を書いてください。」 |
| 見立てが検査に通らないときの問い | あなたの見立ての文を、どう直すかを決めます。問いは「文をどう直しますか。根拠にする分析結果を足すこともできます。」 |
| 次の決定を書く前の読み上げ | 書く前に、次の決定の中身を確かめます（画面の返事の決定では「次の決定を書く前に、理由の根拠にする分析結果を確かめます。」）。問いは「この決定と根拠で、書いてよいですか。」 |
| 次に調べる論点の問い（画面で答えなかった回） | 次に調べる論点を決めます。人に聞いた答えがあれば、あわせて記録します。／選ぶと、その決定を論点ツリーに書きます。決定は書いた後に変えられません。選択肢は「深める（いま調べた論点の中へ進む）・親に戻る（ほかの論点へ移る）・区切る（ここで止める）・主題そのものを見直す（主題の問いか到達点を直す）」 |
| 分析設計の振り返りの3つの問い | 結果から何が言えるかを決めます。／まだ答えの出ていない問いで、判定（探索では答え）が変わるかを確かめます。／この分析設計をどう終えるかを選びます。それぞれに「3つのうち N つ目の問いです。」を添える |
| 食い違いへの問い | 結果をこのまま読むか、計算し直させるかを選びます。問いは「このまま読みますか、分析設計どおりに計算し直させますか。」 |
| 結果のレビューを受けるかの問い | 結論を記録する前に、結果のレビューを受けるかを決めます。問いは「レビューを受けますか。」 |
| 探索の仮の答えの問い | 探索を終える前に、次に確かめたい仮の答えを残すかを決めます。問いは「次に確かめたい仮の答えはありますか（飛ばしてよい）。」 |
| 分析設計を終える問い | この分析設計を終えて、ステータスを「…」（判定の言葉か「探索を終えた」）に変えるかを決めます。問いは「判定が出ました（探索では「探索を終えます」）。ステータスを変更しますか。」 |
| 任せる前の確認の問い | 今回任せる分析設計を、このまま任せるかを決めます。問いは「先にページの「分析を任せる前の確認」を開いて読んでから答えてください。このまま任せますか。」 |
| 任せる前の確認の、データの確かめの行 | 見出しは「データの確かめ」。データソースごとに「{データソースの id}: 5,118行」と、たたんだ表「列ごとの最小・最大・空の数・値の種類の数（9列）」（列、最小、最大、空の数、値の種類の数。値の一覧を持つ列は「3（a、b、c）」、値が無いときは「無し」）。四分位は出さない |
| 任せる前の確認の、自己点検の行 | 見出しは「出す前の読み直し」。観点ごとに結果の言葉を添える: 食い違いなし、直した、確かめられなかった（確かめていないデータソースがある）。直した理由の文の下に、「この観点で直した所（エージェントが読み直すたびに足し、消さない）」の表（欄、直す前、直した後）。並びの欄は、出た項目と入った項目だけを出し、片方が無ければ「無し」 |
| 範囲を変えた印（任せる前の確認の列の見出し） | データに合わせて範囲を直した |
| 不変条件の宣言（分析ノートの手法の節では分母の行の後、任せる前の確認では分母の行の次の行） | 任せる前の確認の行の見出しは「数の確かめに使う値」。キーごとに1行: 「粒度のキー: reservation_id、guest_id」「分母の期待件数: 12,000件（許容幅 ±5%）」「期間の列: reserved_on」「期間の始め: 2026-01-01（この日を含む）」「期間の終わり: 2026-03-31（この日を含む）」「値域: wait_days は 0 以上 30 以下、rate は 0 以上」「落としてよい行の割合の上限: 10%」。宣言が無いときは「数の確かめに使う値: 書かれていない。」（任せる前の確認で、ほかのキーも無いときは「書かれていない。」）。機械が読まないキー（綴りの違うキー、文で書いた `period` など）は「数の確かめに使わないキー: grain_key、period」。出す前の読み直しで直した欄も、同じ言葉で出す |
| 任された確認でも分析者に聞く分析設計（任せる前の確認の節の冒頭） | 「次の分析設計は、分析を任せる前の確認が任されていても、エージェントが任せずに残し、分析者に聞く。」の後に、分析設計ごとに理由を書く。レビューが止めた: 「任せる前のレビューが、分母・粒度・主指標か、直した範囲に触れる点を挙げた。」／範囲を直すことが任されていない: 「データに合わせて範囲を直した分析設計で、範囲を直すことは任されていない。」 |
| 範囲を直して任せた分析設計（節「任されて決めたこと」の先頭） | 「データに合わせて範囲を直して任せた分析設計と、直す前と後（判断、分析設計、欄の順）:」の後に、「{判断の id} {分析設計の id} {欄}: {直す前} → {直した後}」を1行ずつ書く。表の「何を決めたか」では、分析設計の id の後に「（データに合わせて範囲を直した）」と付ける |
| 設計の事前確認が済んでいない分析設計の、2つの行 | 記録が無い: 「エージェントは、この分析設計が読むデータをまだ確かめていない。」／自己点検が無い: 「エージェントはデータを確かめたが、分析設計をまだ読み直していない。」／古い: 「確かめた後に分析設計かデータの確かめが変わった。エージェントが確かめ直すまで、結果は出さない。」 |
| 流さなかった理由の文（ページと `tree_io handover` の `why`） | 「確かめていない（…）。」の括弧に理由を書く。対応していない: この種類のデータソースは、データの確かめが読めない／読めなかった: 読めなかった。ファイルか表が無いか、開けなかった／リポジトリの外: catalog に書かれたファイルが、分析のリポジトリの外にある／隠しファイル: catalog に書かれたファイルが、隠しファイルか隠しフォルダの下にある／CSV の名前でない: catalog に書かれたファイルの名前が、CSV のもの（.csv、.tsv、.txt）でない／上限を超えた: 読む量の見積もり 3.4 GB（3,435,973,836 バイト）が、上限 1 GB（1,000,000,000 バイト）以上だった／上限を書いていない: 読む量の見積もりは 3.4 GB（…バイト）。読んでよい量の上限を .insight/config.yaml の probe.max_bytes_processed に書いていない／見積もれない: 読む量を見積もれなかった／project が一覧に無い: この BigQuery の project は、.insight/config.yaml の probe.bigquery_projects（読んでよい project の一覧）に無い／時間切れ: 読み取りが、時間の上限（手元のデータソースは 5 分、BigQuery は 15 分）までに終わらなかった |
| 任せる前の確認の、事前確認の説明（節の冒頭） | 「データの確かめ」は、エージェントが分析設計を書いた後に読み取った、分析設計が読むデータソースの行数と、列ごとの最小・最大・空の数・値の種類の数である。「出す前の読み直し」は、エージェントが分析設計をデータと見比べて読み直した結果で、直した欄は直す前と後を並べる。「データに合わせて範囲を直した」は、エージェントが「読む期間・対象・列がデータにあるか」を見て分析設計を直したか、どの点を見たときでもデータソースか、対象・期間などの読む範囲を直した分析設計に付く。直した欄は「出す前の読み直し」の表で読む。 |
| 任せる前の確認で、事前確認が済んでいない分析設計があるときの文（節の冒頭） | エージェントがまだ確かめ終えていない分析設計がある。確かめ終えるまで、エージェントはこの確認への答えを求めない。 |
| アップロードするページの、データの確かめの行（行数の下） | 列ごとの最小・最大・空の数・値の種類の数は、アップロードするページには載せない。手元のページで読む。 |
| 任せた後の、分析者への確認の問い | 分析 GYM-H04 が聞いていることに答えるか、この分析を止めるかを決めます。問いは「どう答えますか。止めるときは、そう書いてください。」 |
| 任せる判断を聞く問い | 私に任せる判断と、どこまで任せるかを決めます。／任せられる判断は、次の5つです（分析を任せる前の確認、データに合わせて分析の範囲を直すこと、分析の終え方、主題への答えをどこまで言い切るか、次に調べる論点）。／任せると答えると、選んだ判断では止まらずに私が決めて、巡回を続けます。／分析を任せる前の確認を任せると、分析設計を書いていない別のエージェントが、任せる分析設計を並べてレビューしてから任せます。分母・粒度・主指標に触れる指摘が出た分析設計は任せずに残すので、その回は終わらず、次の回へは進みません。／データに合わせて分析の範囲を直すことを任せると、範囲を直した分析設計も、別のエージェントがレビューしてから任せます。直した分析設計が論点に答えなくなるという指摘が出たら、任せずに残します。任せないと、範囲を直した分析設計は必ず残して、戻ったときに聞きます。2 は、1 を任せたときだけ選べます。／分析の終え方を任せると、結果も書いていない別のエージェントがレビューしてから決めます。分母・粒度・主指標に触れる指摘が出た分析は、結論を書かずに「まだ使わない」にします。問いは「どの判断を任せますか。あわせて、どこまで任せるかを、次のどれかで答えてください。主題への答えに「まだ決められないこと」が無くなるまで、巡回を何回か終えるまで、決めた時刻まで。」 |
| 任せる判断を記録した後の文 | 任せる判断を記録しました。任せたのは 分析の終え方、主題への答えをどこまで言い切るか で、巡回を 2 回終えるまで です。任せるのは、いつでもやめられます。 |
| 任せる判断が終わったときの文 | 任せる判断は、「巡回を 2 回終えるまで」に着いたので終わりました。ここからの判断は、今までどおり聞きます。時刻で任せたときは「12月8日 18:00 まで」のように月日と時刻で言う |
| 任せるのをやめた後の文 | 任せるのをやめました。ここからの判断は、今までどおり聞きます。 |
| 任されて決めた印（印 `delegated` を持つ強さのある答えの文・論点ツリーの決定・任された結論・任された「まだ使わない」の後ろ。論点ツリーの HTML では記録が最初に出る所と、どこまで言い切るかを選ぶ画面だけ。分析ノートでは状態の欄と結論。レポートでは Appendix だけ。チャット） | （任されて決めた）。強さを持つ文では「（言える）（任されて決めた）」のように強さの後ろに付ける。強さを持たない文には付けない |
| 任されて決めたことの節（論点ツリーの HTML に1つ、レポートの Appendix の最後） | 見出しは「任されて決めたこと」。最初の段落は「「（任されて決めた）」は、分析者が判断を任せていた間に、エージェントが分析者の代わりに決めたことに付ける。答えの文の「（言える）」「（示唆まで）」に続くときは、どこまで言い切るかも分析者でなくエージェントが選んだ。印は、記録が最初に出る所と、どこまで言い切るかを選ぶ画面に付け、同じ文を繰り返す欄には付けない。判断ごとに、何を決めたか、課題、比べた案、決め手を並べる。」（レポートでは「分析者が判断を任せていた間に、エージェントが分析者の代わりに決めたことを、判断ごとに並べる。上の表で「（任されて決めた）」を付けた記録は、ここに並べた判断のどれかで決めた。」）。表の列は「判断・何を決めたか・課題・比べた案・決め手」。何を決めたかは「分析の終え方: GYM-H01、GYM-H02」「主題への答えをどこまで言い切るか: 2回目の振り返り」のように、任せる判断を聞く問いの言葉で言う。印が指す判断が記録に無いときは「この判断の理由は残っていない」。分析ノートは節を持たず、印があるときは状態の欄に「この分析で任されて決めたことは、ページの「任されて決めたこと」にある。」と書いてページの節へリンクする |
| 外へ送る前の、任されて「言える」と決めた文の行（`/report-export`、`/tree-upload` の KEEP ゲートのメッセージの先頭） | 任されて「言える」と決めた文が N 件ある。あなたが言い切ると選んだ文ではないので、送る前に読んでほしい。（続けて、文ごとに「- {文}」。無ければ出さない） |
| 戻った分析の終え方の問い | 今回戻った分析のうち、N つの終え方を決めます。問いは「分析設計ごとに、全部の問いに答えてください。」 |
| 巡回の計画で言う、止まる所 | 意図と探索の問いか検証仮説の確定・コスト判定・主題への答えをどこまで言い切るかの選択・論点ツリーの決定では止まる。検証の分析と、計算の点検に食い違いがある分析は、その前に終わり方も聞く |
| チャットで図を送る前の文 | 図 2 を送ります。ファイルは `.insight/…/fig2.png` です。送り先はこの会話で、この会話を見られる人に見えます。 |
| 図を送れないホストでの文 | このホストでは図を送れません。図の読み方は、上に書いたとおりです。 |
| この回 | 使わない。「今回」と言う |
| 記録に残る文 | 使わない。「主題への答えに書く文」と言う |
| 記録からの案 | 使わない。「エージェントの案」と言う |
| 根拠の記録 | 使わない。「この文のもとになった分析の記録」と言う |
| 走査の種類の認証情報（`ScanKind.secret`） | パスワードや API キーの形をした文字 |
| 走査の種類の個人情報（`ScanKind.personal`） | メールアドレス・電話番号・個人番号の形をした文字 |
| 走査の種類の接続の値（`ScanKind.connection`） | 利用者名を含むパスや社内のホスト名 |
| 外へ送る前の承認に並べる、走査の候補の行 | {場所}: {種類の言葉} {件数} 件（先頭は {伏せた先頭}）。小さい群は「（先頭は …）」を付けない |

## コンテキストを分けるとき

次の兆候が1つでも出たら、ADR を書いてコンテキストを分け、
`docs/domain/<コンテキスト>/UBIQUITOUS_LANGUAGE.md` に1ファイルずつ置く。

- 同じ語に2つ目の定義が要る（1ファイルに同じ語の定義を2つ置かない）。
- 利用者のグループによって、同じものを指す言葉が変わる。
- 同じ概念でも、グループごとに必要な属性や振る舞いが違う。

分けたら `docs/ARCHITECTURE.md` の「コンテキストマップ」に、コンテキスト間の関係を描く。
