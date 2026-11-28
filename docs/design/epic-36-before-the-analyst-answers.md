# Epic 36: 分析者が読む前に点検を済ませ、答える前に根拠を推奨する

## Background

本書がこの Epic の要求と背景の正本（[FLOW-0001](../adr/flow/0001-designdoc-owns-requirements.md)）。
Epic issue（[#302](https://github.com/etoyama/insight-blueprint-skills/issues/302)）には要約と本書へのリンクだけを置く。

- 解く課題: 分析者は分析を任せた後に2か所で、エージェントが済ませられる仕事を自分でしている。
  原則は「エージェントが済ませられること（AUTO）は、分析者の判断（KEEP ゲート）より前に済ませる」である。
  - 課題1: notebook が分析設計どおりに計算したかを、どの skill も確かめていない。対象・粒度・分母・抽出が計算と合うかは、
    分析者が分析ノートを読んで自分で気づくしかない。読んで終え方に答えた後に計算の誤りが見つかると、答えそのものが変わる
    （[#297](https://github.com/etoyama/insight-blueprint-skills/issues/297)）。
  - 課題2: 実行エージェントが分析設計に無い指標や比べ先を足しても、分析者は読むまで気づけない。
  - 課題3: テーマの振り返りで、主題の答えの根拠にする分析結果を選ぶ問いが重い。実データのテーマでは41件が平らに並び、推奨が無い。
    前の回に見せて選ばなかった結果も毎回並ぶ（[#298](https://github.com/etoyama/insight-blueprint-skills/issues/298)）。
  - 課題4: 分析者が言いたいのは、分析設計をまたいだ見立て（主題の答えを支える、変える、まだ言えない）である。それを書く場所が無い。
    引用を越える見立てを claim に書くと、次の回のエージェントが決まりに従って直す。
  - 課題5: 前の答えの、根拠より強く言って見える文が残る。知らせずに書き換えるのはやめたので、分析者に見せて聞く場面が要る
    （[#271](https://github.com/etoyama/insight-blueprint-skills/issues/271)）。
  - 課題6: `analysis-auto`（544 行）と `analysis-reflection`（801 行）の SKILL.md が長い。対話エージェントが毎回全部を読む
    （[#294](https://github.com/etoyama/insight-blueprint-skills/issues/294)）。この Epic は両方に段を足すので、先に分ける。
- PRD の要件: [docs/PRD.md](../PRD.md) のコアバリュー「notebook 契約 & lineage」「journal / reflection」「論点ツリー」と、
  非機能要件「分析者に届く数と結論は、記録に書いてあるものに限る」。
- 既存手段が不十分な理由:
  - 結果のレビュー（`/analysis-review` Step 3b）の観点は、判定の線、値と判定、図、guardrail、cell の5つである。
    対象・粒度・分母・抽出は見ない。しかも受けるかは任意で、終え方に答えるときに選ぶ。
  - [ADR-0025](../adr/0025-cited-answers-checked-after-writing.md) は「答えは人が書く」案を落とし、答えの文をすべてエージェントに書かせた。
    分析者の言葉が残るのは、分析設計ごとの `conclude` と、論点ツリーの決定の理由だけである。
  - [ADR-0056](../adr/0056-answer-changes-are-derived-from-cites-and-shown-on-both-cards.md) は答えに入れないと決めた結果と、
    まだ見ていない結果を区別しない。「巡回のたびに聞かれて煩わしいと分かったら別の決定で足す」と書いている。それが起きた。

### 起票の経緯

Epic 35（[#284](https://github.com/etoyama/insight-blueprint-skills/issues/284)）の、実データで使う段の findings 13・14 番から起こした。
範囲は人間が決めた（2026-11-28）。軸は #298 で、#297 と #271 を束ね、最初の波に #294 を置く。
含めないものは #272・#279・#280・#292・#293・#295・#296・#299 と、#273 の残りである。

### 前提にした事実

v0.22.0 のコードと SKILL.md を読み、実データのテーマ（Epic 35 で使った round の記録）を読むだけにして試した（2026-11-28）。
実データの値は本書に書かない。

- 答えを書く前の一覧（引用していない下の結果）は、合成シナリオでは1〜2件、実データでは41件だった。合成シナリオでは課題3 の重さが出ない。
- 41件のうち17件は、前の回の一覧にもあった。答えは追記だけで回を持つので、これは論点ツリーだけから導ける。
- 実際の round で分析者が選んだのは13件である。13件とも、この回に初めて一覧に入った24件からで、前から残る17件からは0件だった。
- 種類では推奨を作れない。24件のうち選ばれたのは、`conclude` 3件中3、`evidence` 10件中5、`question` 10件中5、`observe` 1件中0だった。
- 主題の答え13文のうち6文は、2つの分析設計の出来事を引用している。分析設計をまたぐ文は、型の上では書けている。
- Step T2 は、新しい結果が関わらない文でも、「引用した出来事より多くを言う claim」を直させる（`skills/analysis-reflection/SKILL.md`）。
- 論点ツリーの決定には前例がある。理由は分析者の言葉で、根拠はエージェントが探して読み上げ、検査の違反は分析者に聞く
  （[ADR-0058](../adr/0058-a-tree-decision-may-cite-the-events-behind-its-reason.md)）。
- 分析設計の指標は id を持たない。それでも、3つの分析設計の指標11本のうち10本は、verdict に `target` と同じ名前で入っていた。契約ではない。
- 名前を照らすだけで、設計に無い verdict の指標が、1つの分析設計で4本、別の1つで1本見つかった。後者は図の数も分析設計と違った。
- 1つの分析設計と notebook（210 行）を読むと、約3分で、対象・粒度・分母が計算と合うことと、設計に無い比べ先の行が1つあることが分かった。
  `data_scope` は自由な文なので、ここは機械では照らせない。
- 単独の経路（`/analysis-notebook` → `/analysis-reflection`）も、まとめて任せる流れの終え方の問いも、`/analysis-reflection` の Step 2 を通る。
- `design_io stop` は、結果が記録にある分析を止めない（[ADR-0064](../adr/0064-a-handed-over-analysis-asks-before-changing-what-was-read-and-can-be-stopped.md)）。
- 確かめていないこと: エージェントの推奨が、分析者の選ぶ結果とどのくらい合うか。点検エージェントがどのくらい見落とすか。
  計算し直した分析の journal に前の実行の出来事が残ることが、答えの引用を乱すか。どれも実データで使う段で確かめる。

## User Stories

AC の正本はここ。

### US-1: 分析者が、主題の答えを自分の見立てから始められる

分析者として、分析設計をまたいだ見立てを主題に結び付けるために、主題の答えを書く前に、自分の言葉で見立てを言いたい。

- [x] AC 1: テーマの振り返りは、主題の答えを書く前に、この回の結果が主題にどう効くかを、分析者の言葉で聞く。
  分析者はエージェントの下書きから始めることも選べる。聞くのは主題についてだけである。
- [x] AC 2: 分析者の見立ては、主題の現時点の答えの文として、分析者の言葉のまま残り、分析者の見立ての印を持つ。
  印を持たない保存済みの答えは、そのまま読める。
- [x] AC 3: 分析者の見立ての文も、journal の出来事を1つ以上引用し、ツリーの検査を同じ規則で受ける。
- [x] AC 4: エージェントは、分析者の見立ての文を言い換えない。後の回の振り返りは一字一句そのまま送り、検査の違反は分析者に聞く。
  変えるのは、分析者が変えると言ったときだけである。
- [x] AC 5: 論点ツリーの HTML とレポートは、分析者の見立ての文に、それと分かる印を出す。

### US-2: 分析者が、根拠を選ぶ代わりに、推奨を確かめるだけで済む

分析者として、帳簿づけを減らすために、主題の答えの根拠にする分析結果を、理由つきの推奨から確かめたい。

- [x] AC 1: 引用していない下の結果は、前の回の一覧にもあったかを持つ。保存せず、論点ツリーだけから導く。
- [x] AC 2: 答えを書く前の問いは、この回に初めて一覧に入った結果を、推奨するものとしないものに分け、推奨には理由を1行添える。
  前の回に見せた結果は件数だけを出し、分析者が言えば全部を出す。
- [x] AC 3: エージェントは、前の回に見せた結果のうち、この回の結果で意味が変わるものを、理由を添えて推奨に上げられる。
- [x] AC 4: 答えの根拠になるのは、分析者が確かめた結果だけである。推奨をそのまま受けることも、確かめることに当たる。
  ただし、決まりで引用する `contradicts` の出来事と、前の答えから残す文は除く（Decision `story-36-3-an-answer-above-cites-a-result-from-below-only-after-the-analyst-confirmed`）。

### US-3: 分析者が、言い過ぎに見える前の答えの文を、書く前に見て決められる

分析者として、古い言い過ぎを残さないために、根拠より強く言って見える文を、答えを書く前に見て、残すか弱めるか落とすかを決めたい。

- [x] AC 1: 答えを書く前の問いは、前の答えの文のうち、引用した出来事より多くを言って見える文を並べ、残す・弱める・落とすを聞く。
- [x] AC 2: エージェントは、分析者が答える前に、その文を変えない。
- [x] AC 3: 分析者の見立ての文は、並べることはできるが、弱めた文をエージェントが作らない。変える文は分析者が言う。

### US-4: 分析者が分析ノートを読む前に、計算の点検が済んでいる

分析者として、読んで答えたことが後から変わらないように、notebook が分析設計どおりに計算したかの点検を、読む前に済ませてほしい。

- [x] AC 1: 計算の点検は、分析設計ごとに、対象・粒度・分母・抽出・指標・比べ先・図・判定の基準・cell の並びを、
  合っている・食い違う・確かめられないのどれかで記録する。食い違いは根拠にした cell を持つ。
- [x] AC 2: 指標・図・cell の並びはコードが見る。設計の指標が verdict に同じ名前で無いこと、verdict の指標が設計に無いこと、
  図の数が違うことを食い違いに挙げる。notebook は設計の指標を `target` の名前で verdict に書く。
  設計に無い指標を足すことは、比べ先を足すことと同じに扱い、データに触る前に分析者への確認を書いて戻る。
- [x] AC 3: 対象・粒度・分母・抽出・比べ先・判定の基準は、その notebook を書いていない点検エージェントが読む。
  点検エージェントを立てられないホストでは同じセッションが読み、誰が点検したかを記録に残す。
- [x] AC 4: 計算の点検は、分析者に何も聞かずに終わる。記録は `design_io` の命令だけが書き、まとめて任せた実行では対話エージェントだけが書く。
- [x] AC 5: 計算の点検は、点検した verdict・分析設計・notebook のコードを覚える。verdict・分析設計・notebook のどれかの中身が変わったら、点検は済んでいないと読む。
  分析設計の状態や、点検が読まない欄（題など）が変わっただけでは、済んだままである。

### US-5: 分析者が、どの経路でも、食い違いを読む前に知って決められる

分析者として、食い違いを承知で読むか計算し直させるかを選ぶために、食い違いを、終え方を聞かれる前に知りたい。

- [x] AC 1: `/analysis-reflection` は、読むものを出す前に、いまの verdict への計算の点検が済んでいることを確かめ、無ければ走らせる。
  単独の経路でも、まとめて任せる流れでも同じである。
- [x] AC 2: まとめて任せる流れは、実行エージェントが戻るたびに、その分析の点検を始める。ほかの分析を待たせない。
- [x] AC 3: 食い違いが無い分析は、点検が済んだことを1行で言う。食い違いがある分析は、終え方の問いの冒頭に食い違いを並べ、
  このまま読むか、計算し直させるかを聞く。分析者が止まる回数は増やさない。計算し直した分析は、もう一度点検してから終え方を聞く。
- [x] AC 4: 分析ノートは、点検の1行を冒頭の状態の欄に出し、点検の節は付録の側に置く。その節は、何と何を見比べたか、誰が見比べたか、
  何を確かめていないか（数の正しさ、分析設計の妥当さ、結果の解釈）を、結果の表より前に文で言う。

### US-6: 結果のレビューが、解釈と交絡の批評に絞られる

分析者として、同じ指摘を2か所で読まないために、結果のレビューには、計算の点検が見ないことだけを批評してほしい。

- [x] AC 1: 結果のレビューの観点は、値と判定の矛盾、図、guardrail、解釈と交絡（別の説明、言える範囲）である。
  判定の線の写しと cell の並びは、計算の点検が見る。
- [x] AC 2: 結果のレビューを勧める目安は、判定で終わること（検証）と、数の照合がデータの中の足し上げだけであることの2つである。

### US-7: 対話エージェントが、要る段の SKILL だけを読む

開発者として、SKILL.md を読む負担と直す範囲を小さくするために、長い段を参照ファイルに分けたい。振る舞いは変えない。

- [x] AC 1: `analysis-auto` のまとめて任せる流れと実行エージェントのブリーフ、`analysis-reflection` のテーマの振り返りは、
  それぞれの `references/` に置き、本文は、いつそれを読むかを言って参照する。
- [x] AC 2: 構造テストは移した先の文を読む。分ける前と後で、テストが確かめる文は同じである。
- [x] AC 3: #294 が挙げた2点（`tree_io render --theme` を値なしで呼べる所、進行中のまま別のセッションで再開したときの扱い）を確かめ、
  穴があれば issue にする。この Story では直さない。

### 分析者に見せる言葉

内側と画面で言葉が違う語。文書・コード・テストは左の列、分析者に見せる文は右の列を使う。
右の列は初版の案で、人間が実物の画面を読む段（[FLOW-0019](../adr/flow/0019-human-reads-real-screen-after-first-display-story.md)）で確かめる。

| 内側の用語（文書・コード） | 分析者に見せる言葉 |
|---|---|
| 分析者の見立て | あなたの見立て（チャット）、分析者の見立て（ページとレポート） |
| 見立ての向き | いまの答えを支える・いまの答えを変える・まだ言えない |
| 根拠の推奨 | 根拠に入れることを勧める分析結果 |
| 推奨しない結果 | 勧めなかった、この回の分析結果 |
| 前の回に見せた結果 | 前の回までに見せて、答えに入れなかった分析結果 |
| 言い過ぎに見える文 | 根拠より強く言っているように見える、前の答えの文 |
| 計算の点検 | 分析設計どおりに計算したかの点検。初めて出す所で、「分析設計に書いたことと、分析コードがしている計算が同じかを、エージェントが読み比べること」と言う |
| 点検の結果: 合っている（`agrees`） | 分析設計どおり |
| 点検の結果: 食い違う（`differs`） | 分析設計と違う |
| 点検の結果: 確かめられない（`not_checkable`） | 見比べるものが無かった（「済んだ」の後で、点検が途中に見えないように。人間が実物の画面を読んで変えた） |
| 食い違いへの答え | このまま読む・分析設計どおりに計算し直させる |
| cell の並び | 分析コードの区切り |
| 点検エージェント | エージェント |
| 点検の項目（`population`・`grain`・`denominator`・`extraction`・`metrics`・`compared_against`・`figures`・`criterion`） | 対象・粒度・分母・抽出・加工条件・指標・比べ先・図・判定の基準（抽出・加工条件は、任せる前の確認と同じ語） |
| 点検の1行（チャット） | 分析ノートの状態の欄と同じ1行（`design_io checked` の `line`）。食い違いがあるときだけ、後ろに「下の問いの前に並べる」を足す |
| 点検の範囲（チャットで、最初の点検の1行の前に1回） | 分析ノートの点検の節と同じ2文: 「分析設計どおりに計算したかの点検は、分析設計に書いたことと、分析コードがしている計算が同じかを、エージェントが読み比べることである。」「この点検は、数が正しいか（計算し直していない）、分析設計そのものが妥当か、結果の解釈が妥当かは確かめていない。」 |
| 食い違いの一覧の見出し（チャットの問いの冒頭） | 分析設計と違う所 |
| 分析者の見立ての印（ページとレポート） | 種類の言葉の後ろの「（分析者の見立て）」 |
| 見立ての印だけが変わった根拠（変わったことの表、`view_changed`） | 分析者の見立てにした・外した（人間が実物の画面を読んで決めた。「印」は分析者に通じない） |
| 計算の点検の節の見出し（分析ノート） | 分析設計どおりに計算したかの点検 |
| 誰が点検したか（`checked_by`） | この分析コードを書いていないエージェント・この分析コードを書いたのと同じエージェント |
| 点検が済んでいない | まだ済んでいない（notebook を実行する前は「点検するものが無い」。点検の記録が無いまま終わった分析設計は、1行を出さず、分析ノートの節で「点検する前に終わった」と言う） |
| 点検の1行（分析ノートの状態の欄と、論点ツリーの分析設計のカード） | 分析設計どおりに計算したかの点検: 済んだ。分析設計と違う所が N つある・分析設計と違う所は無い・見比べるものが無かった: （項目の言葉）（チャットの1行も、この1行をそのまま出す）。状態の欄の1行は、付録の側の点検の節へのリンク |
| 分析設計のカードから点検の節へのリンク | 点検の結果を開く |

## Stories

Story は PM のセッションが起票した。「触る所」が重なる Story は同じ波に置かない。

| Story issue | 波 | User Story | 扱う AC | 触る所 | 前提 |
|---|---|---|---|---|---|
| #303 36.1 SKILL を参照ファイルに分ける | 1 | US-7 | AC 1, AC 2, AC 3 | `skills/analysis-auto/SKILL.md` と `references/`（新規）、`skills/analysis-reflection/SKILL.md` と `references/`（新規）、`tests/skills/` の構造テスト | — |
| #304 36.2 分析者の見立ての印と、前の回に見せた結果 | 1 | US-1、US-2 | US-1 AC 2, AC 3、US-2 AC 1 | `src/insight_blueprint/models/tree.py`（`AnswerStatement`）、`skills/_shared/tree_io.py`（`answer`）、`skills/_shared/tree_changes.py`（`UncitedBelow`）、`skills/_shared/tree_read.py`（`changes`）、`tests/test_tree_changes.py`、`tests/tree_io/`、`docs/UBIQUITOUS_LANGUAGE.md`、`docs/ARCHITECTURE.md` の Domain Model | — |
| #305 36.3 見立てを先に聞き、根拠を推奨する | 2 | US-1、US-2 | US-1 AC 1, AC 4、US-2 AC 2, AC 3, AC 4 | `skills/analysis-reflection/references/`（テーマの振り返りの Step T2・T3・T5）、`skills/analysis-auto/SKILL.md` の Gate policy の theme reflection の行、`tests/skills/` | 36.1、36.2 |
| #306 36.4 計算の点検の記録と、コードが見る項目 | 2 | US-4 | AC 1, AC 2, AC 5 | `skills/_shared/design_check.py`（新規）、`skills/_shared/design_io.py`（`check` の命令）、`src/insight_blueprint/models/`（点検の記録の型）、`src/insight_blueprint/validate.py`（手で書かせない）、`skills/analysis-notebook/references/notebook-contract.md`、`skills/analysis-notebook/SKILL.md` の Step 3、`tests/`、`docs/UBIQUITOUS_LANGUAGE.md` | — |
| #307 36.5 読む前の点検の段 | 3 | US-4、US-5 | US-4 AC 3, AC 4、US-5 AC 1, AC 2, AC 3 | `skills/analysis-reflection/SKILL.md` の Step 1・2・3、`skills/analysis-auto/SKILL.md` の Gate policy と `references/`（まとめて任せる流れの return と endings、点検エージェントのブリーフ、実行エージェントのブリーフの止まる条件）、`skills/analysis-notebook/SKILL.md` の Step 7、`tests/skills/` | 36.1、36.4 |
| #308 36.6 言い過ぎに見える文を見せて聞く | 3 | US-3 | AC 1, AC 2, AC 3 | `skills/analysis-reflection/references/`（テーマの振り返りの Step T2・T3）、`tests/skills/test_answer_keeps_its_words_structure.py` | 36.3 |
| #309 36.7 点検の結果と分析者の見立てを画面に出す | 4 | US-1、US-5 | US-1 AC 5、US-5 AC 4 | `skills/_shared/design_note.py`・`design_note_read.py`、`skills/_shared/tree_render_parts.py`・`tree_render_stage.py`・`tree_render_derived.py`、`skills/_shared/tree_words.py`、`skills/_shared/theme_report.py`、`tests/test_tree_render*.py`、`tests/test_design_note*.py` | 36.2、36.4 |
| #310 36.8 結果のレビューを絞る | 4 | US-6 | AC 1, AC 2 | `skills/analysis-review/SKILL.md` の Step 3b、`skills/analysis-reflection/SKILL.md` の Step 4、`docs/UBIQUITOUS_LANGUAGE.md`（結果のレビュー）、`tests/skills/` | 36.5 |
| 人間が実物の画面と言い回しの一覧を読む（FLOW-0019） | 4 の後 | — | — | 合成シナリオで作った論点ツリーの HTML と分析ノート、`tree_words.py` から抜き出した言い回しの一覧 | 36.7 |

- 波 1 は 36.1 と 36.2 で、並行で進められる。36.1 は SKILL.md だけ、36.2 はコードと用語集だけを触る。
- 36.3 と 36.6 は同じ参照ファイル（テーマの振り返り）を触るので、順に進める。36.5 が触るのは `analysis-reflection` の本文と
  `analysis-auto` の参照ファイルで、36.6 と重ならない。この分け方は 36.1 の分割が前提である。
- 36.5 と 36.8 はどちらも `skills/analysis-reflection/SKILL.md` の本文を触るので、順に進める。
- 画面を変えるのは 36.7 だけである。人間が実物の画面を読む段は 36.7 の後に置く。チャットの問いの文（36.3・36.5・36.6）は、
  初版の見本で人間が読んだ。
- 見立てのモデル: 36.2・36.3・36.4・36.5 は未決の設計判断が残るので上位のモデル、36.1・36.6・36.7・36.8 は手順がはっきりしているので標準のモデル。
- 合成シナリオでは課題3 の重さが出ない。36.2 と 36.3 のテストは、実データと同じ大きさの木
  （論点7つ、一覧が40件前後、前の回に見せた結果が半分近く）を fixture に足して確かめる。ゲートでは実データで1 round 回す。
- どの Story も `CHANGELOG.md` の `[Unreleased]` に1行足す。重なるのはそこだけである。
- 用語集は、コード上の名前を入れた Story が直す（名前が実在することをテストが確かめる）。

同じ値を出す所。推奨と点検の結果を足す Story は、この全部を同じ規則に揃える（v0.22.0 を `grep` で確かめた）。

| 出す値 | 規則を持つ所 | 出している所 |
|---|---|---|
| 引用していない下の結果と、その分け方 | `skills/_shared/tree_changes.py` の `uncited_below`・`UncitedBelow` | コマンドは `tree_io.changes`（`tree_io changes`）。ページは `tree_render_derived.py` の `left_out_sections`・`_left_out_row` と `tree_render_parts.py`。言葉は `tree_words.py`。チャットは `skills/analysis-reflection/references/theme-reflection.md` の Step T3・T5 |
| 答えの文と、その種類 | `src/insight_blueprint/models/tree.py` の `AnswerStatement` | ページは `tree_render.py`・`tree_render_parts.py`・`tree_render_derived.py`。レポートは `theme_report.py` の `_statements`。分析ノートは `design_note_read.py`。検査は `tree_check.py` |
| 計算の点検の結果（新規） | `skills/_shared/design_check.py`（新規） | 分析ノートは `design_note.py`（冒頭の状態の欄に1行、節は付録の側の、分析コードの直前）。ページは `tree_render_stage.py` の `stage_notes`。チャットは `/analysis-reflection` の Step 2 と、まとめて任せる流れの endings |
| 結果のレビューの説明と目安 | `skills/analysis-reflection/SKILL.md` の Step 4 | `skills/analysis-auto/references/handover.md`（まとめて任せる流れ）の endings（Step 4 を参照し、写さない）。`skills/analysis-review/SKILL.md` の Step 3b。`docs/UBIQUITOUS_LANGUAGE.md` の「結果のレビュー」 |

Story が使う既存の helper（作り直さない）。

| ほしいもの | 既にある所 |
|---|---|
| 合成シナリオを通して HTML を作る | `scripts/handoff_trial.py` の `build`。題材は `tests/fixtures/handoff/` |
| 画面の言葉を置く所と、言葉を確かめるテスト | `skills/_shared/tree_words.py`、`tests/` の言葉のテスト（PR #283） |
| SKILL.md と文書の構造テスト | `tests/skills/`（`_auto.py`、`_markdown.py`、`_shown.py`）、[ADR-0010](../adr/0010-skill-tdd-structure-tests.md) |
| 専用の命令だけが書く記録と、hook の守り | `design_io ask-analyst`・`answer-analyst`・`stop` と `validate.py`（[ADR-0067](../adr/0067-the-hook-keeps-the-journal-marks-of-design-io.md)） |
| 読んでから書くまでのロック | `skills/_shared/_atomic.py` の `write_lock` |
| verdict と notebook の cell を読む | `skills/_shared/design_note_read.py`、`skills/_shared/verdict_table.py` |
| 答えの変化と、引用していない下の結果 | `skills/_shared/tree_changes.py` |
| 書く前に検査して、違反なら書かない | `tree_io.answer`・`tree_io.decide` |

## Ubiquitous Language

この Epic で追加・変更する語。定義の正本は [docs/UBIQUITOUS_LANGUAGE.md](../UBIQUITOUS_LANGUAGE.md) で、表は名前を入れた Story が直す。

- 追加: 分析者の見立て、根拠の推奨、前の回に見せた結果、計算の点検、点検の項目、食い違い、点検エージェント
- 変更: 現時点の答え（文が分析者の見立ての印を持てる。[ADR-0068](../adr/0068-an-answer-statement-may-be-the-analysts-view.md)）、
  引用していない下の結果（前の回の一覧にもあったかを持つ。[ADR-0069](../adr/0069-evidence-is-recommended-and-results-shown-before-are-folded.md)）、
  verdict（設計の指標を `target` の名前で持つ。[ADR-0070](../adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)）、
  結果のレビュー（解釈と交絡の批評に絞る。[ADR-0071](../adr/0071-a-difference-is-shown-before-reading-and-the-review-of-a-result-is-narrowed.md)）、
  AUTO と KEEP ゲート（計算の点検は AUTO。主題への見立てと根拠の確認は KEEP ゲート）
- 使わない: 検査・照合（計算の点検を指すとき。検査はツリーの検査、照合は数の足し上げの確認を指す）、反証する（見立ての向きを指すとき。主題は問いで、検証仮説ではない）、読み（分析者の見立てを指すとき。「読む」は分析ノートを読む意味にだけ使う）

## Scope

[docs/PRD.md](../PRD.md) のコアバリュー「notebook 契約 & lineage」「journal / reflection」「論点ツリー」を前進させる。
[docs/ARCHITECTURE.md](../ARCHITECTURE.md) では、Question tree（`AnswerStatement`、`tree_io answer`、`tree_io changes`、`tree_io render`）、
YAML I/O（`design_io` の点検の命令と、点検の記録）、Skill layer（`/analysis-reflection`・`/analysis-auto`・`/analysis-notebook`・`/analysis-review`）を直す。

- Epic 範囲内:
  - 主題の答えの文が、分析者の見立ての印を持てること（[ADR-0068](../adr/0068-an-answer-statement-may-be-the-analysts-view.md)）。
  - 根拠の推奨と、前の回に見せた結果をたたむこと。言い過ぎに見える文を見せて聞くこと
    （[ADR-0069](../adr/0069-evidence-is-recommended-and-results-shown-before-are-folded.md)）。
  - 計算の点検と、その記録（[ADR-0070](../adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md)）。
  - 食い違いを読む前に見せて聞くことと、結果のレビューを絞ること
    （[ADR-0071](../adr/0071-a-difference-is-shown-before-reading-and-the-review-of-a-result-is-narrowed.md)）。
  - `analysis-auto` と `analysis-reflection` の SKILL.md を参照ファイルに分けること（振る舞いは変えない）。
- 計算の点検が確かめること: 分析設計に書いた対象・粒度・分母・抽出・指標・比べ先・図・判定の基準と、notebook のコードがしている計算が同じか。
  確かめないこと: 数が正しいか（計算し直さない）、分析設計そのものが妥当か、結果の解釈が妥当か。後の2つは、結果のレビューと分析者が見る。
- Epic 範囲外:
  - 途中の論点（主題でも葉でもない論点）への見立てを聞くこと。型は持てるが、聞かない。実データで要ると分かってから決める。
  - 推奨の理由を記録に残すこと。理由はチャットで言うだけで、答えにも論点ツリーにも書かない。
  - 答えに入れないと決めたことを記録すること。前の回に見せたかは導けるので、足さない。
  - 数を含まない言い過ぎを機械で止めること（ADR-0025 の Negative のまま）。
  - 点検エージェントが数を計算し直すこと。点検は分析設計と notebook のコードを読み比べるだけで、データに触らない。
  - 設計の指標に id を足すこと。`target` の名前で結べる。
  - 計算し直した分析の journal から、前の実行の出来事を除くこと。実データで使う段で起きたら issue にする。
  - #272・#279・#280・#292・#293・#295・#296・#299 と、#273 の残り。
- 触らない所:
  - `tree_check` の規則（理由: 分析者の見立ての文も同じ守りを受ける。緩めると、数が検査を通る抜け道になる。ADR-0068）。
  - `tree_changes` の、答えの変化を比べる規則（理由: 比べるのは文の種類と本文だけのままにし、
    [ADR-0056](../adr/0056-answer-changes-are-derived-from-cites-and-shown-on-both-cards.md) の表示を変えない）。
  - `DesignStatus`・`VALID_TRANSITIONS`・`AnalysisStage`（理由: 点検が済んだかは点検の記録と verdict から導く。段階の値を足すと、
    検査・遷移・表示の全部に場合分けが入る。[ADR-0061](../adr/0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md)）。
  - journal の出来事の種類の一覧（理由: 点検の結果は journal に書かない。答えが引用できる記録に、分析の結果でないものを混ぜない）。
  - review batch の型と遷移（理由: 点検は状態を変えない。review batch は状態の遷移を1回起こす契約である）。
  - `/analysis-reflection` の Step 3 の3つの問いの文（理由: Epic 35 の Decision `story-35-7-the-endings-are-asked-in-one-question` が、
    この文のまま並べると決めた。足すのは、問いの前に置く点検の結果だけである）。
  - 閉じた Epic の DesignDoc と ADR（理由: 追記しない。[ADR-0009](../adr/0009-adopt-repo-template-flow.md)）。

## Architecture

```mermaid
flowchart TD
    analyst([分析者])
    subgraph session["/analysis-auto を起動したセッション"]
        driver["対話エージェント<br/>skills/analysis-auto/SKILL.md と references/"]
        runner["実行エージェント<br/>notebook・verdict・journal を書く"]
        checker["点検エージェント<br/>分析設計と notebook を読み比べる<br/>何も書かない"]
    end
    subgraph skills["Skill layer"]
        reflection["/analysis-reflection<br/>Step 2: 読むものの前に点検を確かめる<br/>テーマの振り返り: 見立てを聞き、根拠を推奨する"]
        review["/analysis-review Step 3b<br/>解釈と交絡の批評"]
    end
    subgraph cli["skills/_shared"]
        design_io["design_io<br/>check（新規）"]
        design_check["design_check（新規）<br/>指標・図・cell の並びを照らす<br/>点検が済んだかを導く"]
        tree_io["tree_io<br/>answer・changes・render"]
        tree_changes["tree_changes<br/>前の回に見せた結果を導く"]
        tree_check["tree_check<br/>変えない"]
        note["design_note<br/>点検の結果の節"]
    end
    subgraph insight[".insight/"]
        designs[("designs/{id}_hypothesis.yaml")]
        checks[("designs/{id}_check.yaml（新規）")]
        nb["notebooks/{id}.py・{id}_verdict.json"]
        tree[("themes/{theme}_tree.yaml<br/>答えの文に分析者の見立ての印")]
        html["themes/{theme}_tree.html<br/>分析ノート"]
    end
    analyst <-->|見立てを言う・推奨を確かめる<br/>このまま読むか計算し直させるかを選ぶ| driver
    analyst -->|開いて読む| html
    driver -->|分析設計を1つ渡す| runner
    driver -->|戻った分析を1つ渡す| checker
    runner --> nb
    checker -.->|読む| designs
    checker -.->|読む| nb
    checker -->|項目ごとの結果を返す| driver
    driver --> reflection
    driver --> design_io
    driver --> tree_io
    reflection --> design_io
    reflection --> tree_io
    design_io --> design_check
    design_check -.->|読む| designs
    design_check -.->|読む| nb
    design_io --> checks
    tree_io --> tree_changes
    tree_io --> tree_check
    tree_io --> tree
    tree_io --> note
    note -.->|読む| checks
    note --> html
```

- 点検エージェントは読むだけで、何も書かない。点検の記録は、対話エージェントが `design_io check` で書く
  （[ADR-0062](../adr/0062-only-the-dialogue-agent-writes-shared-records-and-read-to-write-is-locked.md)）。
- 単独の経路では、`/analysis-notebook` か `/analysis-reflection` を起動したセッションが、対話エージェントの役をする。
- 点検が済んだかは、点検の記録と、いまの verdict から導く。どこにも保存しない。
- 推奨とその理由は、チャットに出るだけである。正本に残るのは、分析者が確かめた後の答えだけである。
- daemon・MCP サーバ・SQLite を足さない。

## Domain Model

```mermaid
classDiagram
    class QuestionTree {
        <<Aggregate Root>>
        +theme_id
    }
    class QuestionNode {
        <<Entity>>
        +id
        +question
    }
    class Answer {
        <<Value Object>>
        +round
        +root_revision
    }
    class AnswerStatement {
        <<Value Object>>
        +kind
        +text
        +cites
        +analyst_view
    }
    class UncitedBelow {
        <<Value Object, derived>>
        +event_id
        +last_cited_round
        +shown_before
    }
    class AnalysisDesign {
        <<Aggregate Root>>
        +id
        +metrics
        +chart
        +data_scope
    }
    class DesignCheck {
        <<Entity>>
        +design_id
        +verdict_digest
        +design_digest
        +notebook_digest
        +checked_by
        +is_current(verdict, design, notebook)
        +differences()
    }
    class CheckItem {
        <<Value Object>>
        +subject
        +result
        +note
        +cell
    }
    class CheckSubject {
        <<enumeration>>
        population
        grain
        denominator
        extraction
        metrics
        compared_against
        figures
        criterion
        cells
    }
    class CheckResult {
        <<enumeration>>
        agrees
        differs
        not_checkable
    }
    class CheckedBy {
        <<enumeration>>
        check_agent
        same_session
    }
    QuestionTree "1" *-- "1..*" QuestionNode
    QuestionNode "1" *-- "0..*" Answer
    Answer "1" *-- "1..*" AnswerStatement
    QuestionNode ..> UncitedBelow : 導く
    AnalysisDesign "1" o-- "0..1" DesignCheck
    DesignCheck "1" *-- "1..*" CheckItem
    CheckItem --> CheckSubject
    CheckItem --> CheckResult
    DesignCheck --> CheckedBy
```

図のクラス名と項目の名前は初版の案だった。36.2 が `analyst_view`・`shown_before` を、36.4 が `DesignCheck`・`CheckItem`・`CheckSubject`・`CheckResult`・`CheckedBy` を、案のまま入れた。
名前を入れる Story（36.2・36.4）が決め、用語集に書く。変えたら PR 説明に書いて人間の承認を得る。

| 型 | 種類 | 不変条件 |
|---|---|---|
| `AnswerStatement` | 値オブジェクト | 分析者の見立ての印を持つ文も、引用を1つ以上持ち、ツリーの検査を受ける。印は既定で無しで、印の無い保存済みの文はそのまま読める。答えは追記だけなので、書いた文の印は変わらない |
| `UncitedBelow` | 値オブジェクト（導く） | 前の回の一覧にもあったかは、論点ツリーの最後の振り返りの回より前の答えだけで同じ一覧を作り、そこにもあったかで導く。保存しない。その回より前に答えを持たない論点では、どの結果も前の回に見せていない（Decision `story-36-2-shown-before-is-told-against-the-tree-before-its-last-round`） |
| `DesignCheck` | エンティティ（分析設計ごとに0か1つ） | `design_io check` だけが書く。点検した verdict を、ファイルの中身のハッシュ（`verdict_digest`）で覚える。点検した分析設計も、点検の項目が読む欄のハッシュ（`design_digest`）で覚える。点検した notebook も、`{id}.py` の中身のハッシュ（`notebook_digest`。notebook が無ければ無いと覚える）で覚える。どれかがいまのものと違えば、済んでいないと読む。書き直すと前の点検を置き換える。分析設計の状態を変えない。判定の基準を除く8つの項目を、ちょうど1つずつ持つ |
| `CheckItem` | 値オブジェクト | 食い違う項目は、何が違うかの文と、根拠にした cell の名前を持つ。cell の並びの食い違いだけは cell を持たない（並びは、どれか1つの cell で読むものではない）。確かめられない項目も、理由の文を持つ。指標・図・cell の並びの項目はコードが決め、標準入力で渡すと命令が断る。検証でない分析設計は、判定の基準の項目を持たない |

### State Diagram

1つの分析の、計算の点検の進み方。保存せず、点検の記録と verdict から導く。分析の段階（`AnalysisStage`）は変えない。

```mermaid
stateDiagram-v2
    [*] --> 点検していない: verdict が記録に入る
    点検していない --> 食い違いなし: 点検が済み、食い違う項目が無い
    点検していない --> 食い違いあり: 点検が済み、食い違う項目がある
    食い違いなし --> 点検していない: verdict か分析設計が変わる
    食い違いあり --> 点検していない: 計算し直して verdict が変わる、または分析設計を直す
    食い違いあり --> 読める: 分析者が「このまま読む」と答える
    食い違いなし --> 読める
    読める --> [*]: 終え方を聞く
```

## Sequence Diagram

まとめて任せる流れで、戻った分析を点検し、食い違いを読む前に見せる。

```mermaid
sequenceDiagram
    actor A as 分析者
    participant D as 対話エージェント
    participant R as 実行エージェント
    participant C as 点検エージェント
    participant IO as design_io
    participant FS as .insight/
    D->>R: 分析設計を1つ渡す
    R->>FS: notebook・verdict・journal を書く
    R-->>D: 結果が記録にあると返す
    D->>C: 戻った分析を1つ渡す（ほかの分析は待たせない）
    C->>FS: 分析設計・notebook・verdict を読む
    C-->>D: 対象・粒度・分母・抽出・比べ先・判定の基準の結果
    D->>IO: check（点検エージェントの結果を渡す）
    IO->>FS: 指標・図・cell の並びを照らし、点検の記録を書く
    IO-->>D: 食い違う項目
    Note over D: 実行エージェントが1つも動いておらず、確認待ちも無くなるまで待つ
    D->>IO: 分析設計ごとに、いまの verdict への点検が済んでいるかを読む
    D->>A: 終え方の問い。冒頭に食い違いを並べ、このまま読むか計算し直させるかを聞く
    alt 計算し直させる
        A-->>D: 計算し直させる
        D->>R: 同じ分析設計を、食い違いを添えて渡し直す
        R->>FS: notebook・verdict を書き直す
        D->>C: もう一度点検する
        D->>A: その分析の終え方を聞く
    else このまま読む
        A-->>D: このまま読む、と終え方の答え
    end
```

テーマの振り返りで、見立てを先に聞き、根拠を推奨する。

```mermaid
sequenceDiagram
    actor A as 分析者
    participant D as 対話エージェント
    participant T as tree_io
    participant FS as .insight/
    D->>T: get・progress・position
    D->>FS: journal を読む
    Note over D: 葉から主題へ、下書きを書く（Step T2）
    D->>A: この回の結果は主題にどう効くか（下書きから始めることも選べる）
    A-->>D: 見立てを自分の言葉で言う
    D->>T: changes（引用していない下の結果と、前の回に見せたか）
    D->>A: 見立てを読み上げ、勧める根拠と理由、勧めなかった結果、たたんだ件数、言い過ぎに見える文を並べて聞く
    A-->>D: 推奨を受ける、直す、文を残す・弱める・落とす
    D->>T: answer（分析者の見立ての印を付けた文を含む）
    alt 違反がある
        T-->>D: 終了コード 3 と違反
        D->>A: 分析者の見立ての文の違反は、言い換えずに聞く
    else 違反が無い
        T->>FS: 答えを追記する
        D->>T: tree_check・render・changes
        D->>A: 現時点の答えを見せる（Step T5）
    end
```

- 分析者が止まるのは、見立てを言う所と、根拠を確かめる所の2回である。今は1回（一覧から選ぶ）なので1回増えるが、
  2回目は推奨を確かめるだけで済む。下書きから始めると選んだときも、止まるのは2回である。1回目の返事が一言で済む
  （Decision `story-36-3-the-view-and-the-evidence-are-two-replies-of-one-gate`）。
- 下書きの文は、検査の前に分析者に見せない（ADR-0025）。見せるのは、分析者自身の見立てと、journal の出来事の本文と、前の回の答えの文である。

## Module Responsibilities

Story の実装に合わせて書く。

| モジュール / 関数 | 責務（する） | 境界（しない → 委譲先） |
|---|---|---|
| `src/insight_blueprint/models/tree.py::AnswerStatement` | 答えの文が、分析者の見立ての印（`analyst_view`、既定は無し）を持つ。印のある文も引用を1つ以上持つ | 引用先が実在するか、数が本文にあるかは見ない → `tree_check`。印を画面に出さない → `tree_render_*`・`theme_report`（36.7） |
| `skills/_shared/tree_io.py::answer` | 印の付いた文を、ほかの文と同じ手順で検査してから書く。印だけが違う答えは、新しい回の答えとして書く | 誰の言葉かを確かめない。印を付けるのは呼ぶ側 → `/analysis-reflection` のテーマの振り返り（36.3） |
| `skills/_shared/tree_changes.py::uncited_below` | 引用していない下の結果ごとに、前の回の一覧にもあったか（`shown_before`）を、論点ツリーだけから導く | 推奨しない。たたんで見せない → 問いは 36.3、ページは 36.7。答えの変化の比べ方は、文の種類と本文が同じときだけ見立ての印を比べる（Decision `gate-a-change-of-the-view-is-a-change`） |
| `skills/_shared/tree_io.py::changes`（`tree_io changes --with-answers`） | 書く前の答えを受け取り、それを書いた後の論点ツリーとして、答えの変化と、上と下の論点での引用を返す。何も書かない | ツリーの検査をしない → `tree_io answer`。標準入力を読むのはフラグがあるときだけで、`answers` 以外のキーは断る |
| `skills/_shared/tree_read.py::changes_of` | 渡された論点ツリーから、`tree_io changes` の JSON を作る。文は正本と同じ形で出す（印は、ある文にだけ出る） | ファイルを読まない → `tree_io.changes` |
| `src/insight_blueprint/models/check.py::DesignCheck`・`CheckItem` | 点検の記録の形と、その不変条件を持つ。記録がいまの verdict・分析設計・notebook のものか（`is_current`）と、食い違う項目（`differences`）を返す。分析設計の名前（`design_digest`）は、点検の項目が読む欄（`COMPARED_FIELDS`）だけで作る | 分析設計を知らない。判定の基準の項目を持つべきかは、書き手が渡す `judges`（`required_subjects`）で決める。`judges` は記録に書かない → `design_check.record_check` が `design.form().judges` を渡す。ファイルを読まない |
| `skills/_shared/design_check.py::code_items` | 分析設計・verdict・notebook から、指標・図・cell の並びの項目を決める。指標は `target` と verdict の指標の名前を照らし、図は数を比べ、cell の並びは分析ノートと同じ切り方（`notebook_cells`）で読む。比べる指標と図は、分析ノートが見せるものと同じ（`notebook_files`） | 対象・粒度・分母・抽出・比べ先・判定の基準は読まない → 点検エージェント（36.5）。数を計算し直さない |
| `skills/_shared/notebook_files.py` | `.insight/notebooks/` の notebook・verdict・図のファイルを読む、ただ1つの読み手。リンクを読まない。verdict の指標（中身がオブジェクトのものだけ）と図（名前が正しく、PNG のファイルがあるものだけ）、cell の切り方を持つ。分析ノートと計算の点検が、同じものを読む | 他の `skills/_shared` のモジュールを import しない。画面に出さない → `design_note_read.py`。分析設計と比べない → `design_check.py` |
| `skills/_shared/design_check.py::record_check`（`design_io check`） | 標準入力の項目（点検エージェントが読んだもの）と、自分で決めた3つの項目を合わせ、点検した verdict のハッシュと一緒に `{id}_check.yaml` に書く。読んでから書くまでロックを持つ。標準入力の `verdict_digest`・`design_digest`・`notebook_digest`（読み手が読んだもの）が、書くときのものと違えば断る。コードが決める項目は、書くときの notebook から取る。コードが決める項目を渡されたとき、項目が足りないとき、verdict が無いときは断り、何も書かない | 分析設計も journal も書かない。点検エージェントを立てない → `/analysis-reflection`・`/analysis-auto`・`/analysis-notebook`（36.5）。終えた分析設計かは見ない → 呼ぶ skill |
| `skills/_shared/design_check.py::check_reading`（`design_io checked`） | 点検が済んでいるかを返す、ただ1つの読み手。記録が覚えた verdict・分析設計・notebook が、いまのものと同じときだけ `checked` が真で、項目と食い違いを返す。読み手が返す3つの名前（`verdict_digest`・`design_digest`・`notebook_digest`）も返す。verdict が無い、記録が無い、記録か分析設計が読めない、verdict・分析設計・notebook のどれかが変わった、のどれでも偽 | 画面に出さない → `design_note.py`・`tree_render_stage.py`（36.7）。分析者に聞かない → reflection の Step 2 と endings（36.5） |
| `src/insight_blueprint/validate.py::validate_check_write`、`hooks/validate-design.py` | `.insight/designs/*_check.yaml` への Write・Edit・MultiEdit を、中身を読まずに全部止める | Python からの書き込みは見えない → `design_io check` だけが書くという約束と、skill の文 |
| `skills/analysis-reflection/references/computation-check.md` | 計算の点検を走らせる手順を1か所に持つ: `design_io checked` を読む、点検エージェントを立てる（立てられなければ同じセッションが読む）、点検エージェントのブリーフ、返事を `design_io check` で記録する。`/analysis-reflection` の Step 2 と、まとめて任せる流れの return が読む | 分析者に何も聞かない。食い違いをどうするかは決めない → `/analysis-reflection` の Step 3。項目の結果の形は決めない → `design_check.record_check` |
| `skills/analysis-reflection/SKILL.md` の Step 2（Before 読むもの） | 読むものを出す前に `design_io checked` を読み、verdict があって点検が済んでいなければ走らせる。点検の結果を1行で言い、初めて言う前に点検の範囲を言う。項目と結果の、分析者に見せる言葉の表を持つ | 済んだ点検は走らせ直さない。食い違いの中身はここで並べない → Step 3。画面には出さない → `design_note.py`（36.7） |
| `skills/analysis-reflection/SKILL.md` の Step 3（Before the questions） | 食い違いを、1つ目の問いの冒頭に、項目の言葉と `note` のまま並べ、このまま読むか計算し直させるかを聞く。計算し直すなら `/analysis-notebook` を同じセッションで走らせ、Step 2 に戻る | 3つの問いの文は変えない。食い違いを自分で直さない。まとめて任せた分析の渡し直し → `handover.md` の endings |
| `skills/analysis-auto/references/handover.md` の return・endings | 実行エージェントが戻るたびに、結果のある分析の点検を始め、返事を記録する。終え方の問いは、点検が1つも動いていないときに聞く。計算し直させると答えた分析は、食い違いを添えて新しい実行エージェントに渡し直し、戻ったら点検し直してから終え方を聞く | 点検の手順と食い違いの文は写さない → `computation-check.md` と reflection の Step 3 |
| `skills/analysis-auto/references/execution-brief.md` | 実行エージェントは、設計に無い指標を足す前に止まって聞く。`design_io check` を呼ばない。渡し直しのブリーフは食い違いの `note` をそのまま持つ | 点検しない → 点検エージェント |
| `tests/_wide_tree.py` | 実データと同じ大きさの合成の論点ツリー（論点7つ、分析設計6つ、2回の振り返り。主題の一覧は書く前に41件、うち17件が前の回に見せた結果）を作る | 実データの値を持たない。HTML の中身は確かめない → 36.7 のテスト |
| `skills/_shared/design_note_check.py::check_section`・`check_summary`・`NoteCheck` | `check_reading` の値を、分析ノートの点検の節と、1行の要約にする。節は、何と何を読み比べたか、誰が読み比べたか、何を確かめていないかを、表より前に文で言う。食い違いを先に並べ、根拠の cell を分析ノートのその cell に結ぶ。開けない cell（`data_load`、コードを載せない分析ノート）は、名前と理由を書く。点検の項目の言葉を持つ（分析ノートの手法の節と、分析を任せる前の確認が同じ言葉を借りる） | 点検が済んだかを決めない。記録を読まない → `design_check.check_reading`。食い違いの文を作らない → `design_check.py` の文をそのまま出す |
| `skills/_shared/design_note_read.py::load_design_note` | 分析ノートを読むときに、`check_reading` を1回呼んで `DesignNote.check` に入れる。論点ツリーのページは、この値を `DesignSummary` を通して受け取る | 記録とハッシュを自分で読まない → `design_check.check_reading` |
| `skills/_shared/tree_render_stage.py::check_lines` | 分析設計のカードに、点検の1行の要約と、食い違いの文をすべて出す。済んだ点検だけ、分析ノートの点検の節へリンクする。notebook を実行する前の分析設計には何も出さない | 点検の項目ごとの表は出さない → 分析ノートの点検の節 |
| `skills/_shared/tree_words.py::view_mark`（`tree_render_parts.py::statement_item`、`theme_report.py` が呼ぶ） | 分析者の見立ての文に、種類の言葉の後ろの「（分析者の見立て）」を付ける。答えの文を出すすべての所（カード、変わったことの表、根拠、前の振り返りの答え、レポート）が同じ関数を通る | 文を言い換えない。印を付けるかは文の `analyst_view` だけで決める |
| `skills/_shared/tree_render_parts.py::Context.marks_of` | 「変わったこと」の印を、変わったことの表と同じ値（`tree_changes.answer_changes`）から決める | 比べ方を自分で持たない → `tree_changes` |

## Decisions

### Decision: story-36-1-three-reference-files-keep-their-headings

- What: `analysis-auto` の Step 3H を `references/handover.md` に、実行エージェントのブリーフを `references/execution-brief.md` に、
  `analysis-reflection` のテーマの振り返り（Step T1〜T7）を `references/theme-reflection.md` に移す。移した文は見出しの深さも元のままにし、
  本文には同じ見出しと、いつ読むかを言う1〜2文だけを残す。構造テストは見出しを渡すと、それを持つ参照ファイルから読む
  （`tests/skills/_skill_text.py` の `skill_section`。読み手は `_auto.py` と `_reflection.py`）。SKILL 全体に「無い」ことを確かめるテストは、
  本文と参照ファイルの両方を読む（`skill_text`、`auto_all`、`reflection_all`）。
- Why: 対話エージェントは要る段の文だけを読めばよい（US-7）。後の Story はテーマの振り返り（36.3・36.6）と、
  reflection の本文・auto の参照ファイル（36.5）を別々に触れる。
- Criteria: US-7 AC 2（テストが確かめる文は分ける前と同じ）。決め手は見出しを元のまま残せば、テストの期待値を1つも変えずに、
  読む先だけを変えられること。
- Affected modules: `skills/analysis-auto/SKILL.md`・`references/`、`skills/analysis-reflection/SKILL.md`・`references/`、
  `tests/skills/_skill_text.py`（新規）・`_reflection.py`（新規）・`_auto.py`、テーマの振り返りと Step 3H を読む構造テスト
- Alternatives considered: ブリーフを `handover.md` に含める（36.5 が触る所が1つのファイルに集まり、ブリーフだけを読む実行エージェントの準備でも
  Step 3H 全体を読むことになる）。見出しごとに読む先を書いた表を読み手に持たせる（移す節が増えるたびに表を直す。見出しが1か所にしか無いことは
  `test_skill_references_structure.py` が確かめる）。
- Consequences: 移した文は ADR へのリンクの深さ（`../../` → `../../../`）と、「the brief below」を `execution-brief.md` へのリンクにした
  1か所だけが元と違う。本文に残した見出しは他の SKILL の「Step 3H を見よ」の文の行き先として残る。1論点の回でも、分析者が分析を止めるよう頼んだら `handover.md` の *Stopping an analysis* を読む（本文の案内に書いた）。
  構造テストの読み手は2つ以上の見出し行に前方一致する見出しを拒む。

### Decision: story-36-2-shown-before-is-told-against-the-tree-before-its-last-round

- What: 前の回に見せたか（`shown_before`）は、論点ツリーの最後の振り返りの回より前の答えだけで同じ一覧を作り、そこにもあったかで決める。
  その回より前に答えを持たない論点では、どの結果も前の回に見せていないと読む。
- Why: 初版の案はその論点の1つ前の答えと比べるとしていた。それだと、最後の回に答えを書かなかった論点で、2つ前の一覧と比べることになる。
  下の論点だけが新しい結果を引用した回の、上の論点がこの形になる。書く前の答えを渡して導くとき（次の Decision）に主題の答えを渡さなければ、主題もこの形になる。
  回は論点ツリー全体の番号なので、「最後の回の前」はどの論点でも同じ時点を指す。
- Criteria: US-2 AC 1（保存せず、論点ツリーだけから導く）と、ADR-0069 の事実（一覧が、前の回にもあった結果と、この回に初めて入った結果に分かれる）。
  決め手は、主題が最後の回に答えたときは初版の案と同じ値になり、答えなかったときも前の回の一覧と比べられること。
- Affected modules: `skills/_shared/tree_changes.py`（`uncited_below`、`UncitedBelow`）。
- Alternatives considered: その論点の1つ前の答えと比べる（初版の案。Why のとおり、最後の回に答えなかった論点でずれる）。
  その回より前に答えを持たない論点にも一覧があったと読む（見せていない結果までたたむ誤りが出る。たたまない誤りは読む量が増えるだけなので、採らない）。
- Consequences: Domain Model の表の不変条件を、この規則の文に直した（図は変えていない）。答えが1つの論点でも、その答えが最後の回より前のものなら、
  残っていた結果は前の回に見せたと読む。1回の振り返りの中で回を2つ書いたとき、1つ目の回に残った結果は2つ目の回では前の回に見せたと読む。

### Decision: story-36-2-changes-takes-the-answers-about-to-be-written

- What: `tree_io changes --with-answers` は、標準入力から `tree_io answer` と同じ形の答えを読み、それを書いた後の論点ツリーとして値を返す。
  何も書かず、ツリーの検査もしない。フラグが無いときは標準入力を読まない。
- Why: 答えを書く前の問い（Step T3）の一覧は、検査の前の下書きから作る。保存した論点ツリーだけを読む `tree_io changes` は、書いた後の一覧しか返せない。
  Epic 34 の Decision `story-34-8-keep-the-words-and-ask-before-writing` は、この一覧を Claude が下書きから作り、コードが導いた値とは照らしていないと書いた。
  一覧が40件になると、手で作る一覧も、前の回に見せたかの見分けも誤りやすい。ADR-0069 は、たたむ所をコードが導くと決めている。
- Criteria: US-2 AC 1 と AC 2（36.3 が使う）、ADR-0069 の W3（たたむ所は unit test で確かめる）。36.3 が触るのは参照ファイルだけなので、コードはこの Story で入れる。
- Affected modules: `skills/_shared/tree_io.py`（`changes`、CLI の `--with-answers`）、`skills/_shared/tree_read.py`（`changes_of`）。
- Alternatives considered: 足さない（36.3 が「書く前の `tree_io changes` の一覧にある出来事は、前の回に見せた」と読む。下書きからの一覧は手で作るままで、
  `shown_before` の読み方が書く前と後で変わる）。`changes` がいつも標準入力を読む（アプリの Bash は閉じないパイプを渡すことがあり、今の呼び方が止まる）。
- Consequences: 36.3 は Step T3 で、書くつもりの答えを `--with-answers` に渡し、`uncited_below` の `shown_before` でたたむ。
  出力には検査の前の文が入るので、分析者には見せない（ADR-0025。見せるのは出来事の本文）。ブリーフが挙げた範囲（出力に足す項目）の外の判断である。

### Decision: story-36-3-the-view-and-the-evidence-are-two-replies-of-one-gate

- What: Step T3 は答えを書く前に2回聞く。1回目は主題への見立て（下書きから始めるとも答えられる）、2回目は根拠の確認である。
  下書きから始めると答えたときも、2回目は聞く。`/analysis-auto` の Gate policy の theme reflection の行は `T3 + T7` のままにし、
  巡回の item 8 に「T3 が答えを書く前に聞くことは、返事が何回でも1つのゲートで、driver は問いを足さない」と書く。
  item 8 には、T3 が何を聞くかを写さない。
- Why: 初版の Sequence Diagram の注記と ADR-0068 の Negative は、下書きから始めるときは止まる回数が増えないと書いた。
  見本1 の問いは「根拠にする分析結果は、あなたの見立てを聞いた後に、こちらで探して勧めます」と言い、根拠の一覧を出さない。
  下書きから始めるかはこの問いへの返事で分かる。そして US-2 AC 4 は、分析者が確かめていない結果を答えの根拠にしないと決めている。
  だから、下書きから始めても、根拠の確認は省けない。1回にまとめるには1回目に根拠の一覧も出すしかなく、見立てを先に軽く聞く見本1 の形が崩れる。
- Criteria: 人間が読んだ見本1・2 の形を保つこと、US-2 AC 4、Gate policy の行は委ねた skill の段だけを指して中身を写さないこと
  （`tests/skills/test_auto_walk_structure.py` の `test_a_gate_of_a_delegated_skill_points_at_its_step_only`、#143）。決め手は見本の形と AC 4。
- Affected modules: `skills/analysis-reflection/references/theme-reflection.md` の Step T3、`skills/analysis-auto/SKILL.md` の item 8。
- Alternatives considered: 1回目に根拠の一覧も出し、下書きから始めるなら1回で済ませる（見本1 が24件の一覧を抱える。見立てを聞く前に推奨を作ると、
  見立てに合わせた推奨にならない）。下書きから始めたときは推奨をそのまま採って聞かない（US-2 AC 4 に反する）。
  Gate policy の AUTO の列に、下書きと推奨を書く（行が段の中身を写すことになり、既存のテストが拒む）。
- Consequences: ADR-0068 の Negative の「下書きから始めるときは増えない」は、この Story の形では成り立たない。ADR の文は直していない（人間の判断を待つ）。
  見立ての問いを出さないのは、主題の現時点の答えの後に journal の出来事が1つも増えていないときだけである。
  論点ツリーが小さく、主題の下の結果が1件でも、2回聞く。

### Decision: story-36-3-an-answer-above-cites-a-result-from-below-only-after-the-analyst-confirmed

- What: 主題と、下に論点を持つ論点の下書きは、分析者が確かめる前には、下の論点の分析設計の出来事を引用しない
  （決まりで引用する `contradicts` の出来事と、前の答えから残す文を除く）。一覧は `tree_io changes --with-answers` から読み、手では作らない。
  1つの結果は問い全体で1回だけ内容で書き、ほかの論点のブロックは番号で指す。前の答えから外した結果（`last_cited_round` を持つ）は、今までどおり別に出す。
  Step T5 も同じ `shown_before` で分け、前の回に見せた結果は件数だけを出す。
- Why: 今までの Step T2 は、上の論点の下書きが新しい結果を自由に引用してよく、一覧には下書きが引用しなかった残りだけが出た。
  それだと、推奨する結果は下書きがもう引用していて一覧に出ず、分析者は確かめられない（US-2 AC 4、ADR-0069 の M1）。
  実データと同じ大きさの木では、主題の一覧の24件が途中の論点2つの一覧（8件と4件）を全部含んだ。番号で指さないと、同じ内容を2回読ませる。
- Criteria: US-2 AC 2・AC 4、ブリーフの「T3 と T5 を同じ分け方に揃える」。決め手は AC 4。
- Affected modules: `skills/analysis-reflection/references/theme-reflection.md` の Step T2・T3・T5、`skills/analysis-reflection/SKILL.md` の `tree_io` の表（1行）。
- Alternatives considered: 推奨する結果を下書きに入れたまま、別に読み上げる（一覧と推奨が別の出どころになり、コードが導く分け方から外れる）。
  途中の論点には推奨を出さず、主題だけに出す（途中の論点の答えが、確かめていない結果を引用する）。
- Consequences: 分析者に見せる言葉を2つ変えた。見本1 の「そう読む理由」は「そう見る理由」にした（「読む」は分析ノートを読む意味だけに使う）。
  結果の後ろの括弧は根拠にしている論点の問いから、見本2 と同じ分析設計の id にした。見本に無い文を3つ足した。
  主題にまだ答えが無いときの問い（「この回の結果から、主題についていま何が言えますか。」）、1件も勧めないときの問い
  （「どの分析結果も根拠に入れずに、答えを書いてよいですか。」）、見立ての文が検査に反したときの問いである。見立ての読み上げには、見本2 に無い行を2つ足した。見立てが根拠にする結果の番号を言う行（「根拠:」）と、前の回までの見立てを見せる行（「前の回までのあなたの見立て（そのまま残す。置き換えるときは言ってください）」）である。
  前の回の見立ては、分析者が置き換えると言わない限り、新しい見立てと並べて残す。どれも人間が実物を読む段で確かめる。
  ページ（`tree_render_derived.py`・`tree_words.py`）は 36.7 が同じ分け方に揃える。それまで、ページは前の回に見せた結果も内容で出す。
  36.6 は Step T3 の問いの部品の番号つきの一覧（The view 〜 The question）に、言い過ぎに見える文の部品を足す。

### Decision: story-36-6-the-analyst-weakens-a-view-and-confirms-a-weakened-claim-in-t5

- What: Step T3 の問いの部品の一覧に、**Overstated**（根拠より強く言っているように見える、前の答えの文）を **Dropped** と **The question** の間に足す。
  並べるのは、論点の現時点の答えの `claim` のうち、引用した出来事より多くを言って見える文だけで、この回の見立ては並べない。
  Step T2 の「引用した出来事より多くを言う claim を直す」は、「下書きでは変えずに送り、T3 で聞く」に置き換えた。
  この文を持つ論点は、引用していない下の結果が無くてもブロックを持つ。問いを飛ばす条件にも「この文が無い」を足した。
  返事の扱いは次のとおり。残すなら一字一句そのまま送る。落とすなら下書きから外す。弱めるなら、分析者が文を言えばその文、言わなければ
  エージェントが引用の言える所まで弱める（同じ `kind` と `cites`）。返事が触れない文は残す。
  分析者の見立ての文は、**The view** ではなくこの部品に並べ、弱めた文はエージェントが作らない。弱めると言って文が無ければ、文を聞く。
  締めの問いには「前の答えの文の扱い」を足し、部品が無いときは外す。Step T5 の `{reason}` の言葉は T3 に置いた（「前の答えの文を、あなたが選んだとおり弱めた／落とした」）。
- Why: US-3 AC 1〜3 と ADR-0069 の Decision 5・6。言い過ぎの文は結果ではなく文なので、結果の部品（Recommended 〜 Dropped）の後に置く。
  弱めた文の案を書く前に見せると、ADR-0025（分析者は下書きの文を見ない）に反し、止まる回数も増える。そこで、見立てでない文はエージェントが弱め、
  分析者は Step T5 で前の答えと並べて確かめる。
- Criteria: US-3 AC 2・AC 3、ADR-0025、ブリーフの「T2・T3 以外の節を触らない」。決め手は AC 3 と ADR-0025。
- Affected modules: `skills/analysis-reflection/references/theme-reflection.md` の Step T2・T3。
- Alternatives considered: 見本2 どおり Shown before の直後に置く（結果の部品の間に文の部品が挟まる）。弱めた文の案を、書く前にもう1回見せる
  （止まる回数が増え、ADR-0025 の下書きを見せない決まりから外れる）。T5 の本文に言葉を足す（T5 はこの Story が触らない節）。
- Consequences: 見本2 と違う所は2つ。文が2つ以上なら「文1」「文2」の印を付ける。見立ての文には「弱めるときは、文をあなたの言葉で書いてください。」を添える。
  人間が実物を読む段で確かめる。挙げるかはモデルの判断で、挙げ漏れは残る（ADR-0069 の Negative）。
  `tests/_wide_tree.py` の文は引用した出来事をそのまま言う作りものなので、言い過ぎに見える文は2回目では0件になり、部品は出ない。
- レビューの後に足した判断（計画外 2件、PM に報告）: (1) 分析者が残すと選んだ文も、言い過ぎに見える間は後の回にまた並ぶ。選んだことは記録に残らず、導けない（ADR-0069 の推奨の理由と同じ）。
  そのため、この文がある間は問いを飛ばせない。人間が受け入れた。直すかは #312。(2) 分析者が言葉を言って弱めた文は `analyst_view` を持つ。分析者の言葉なので、検査に反したときも見立てと同じく分析者に聞く（ADR-0068）。
  そのほか、新しい結果が関わる claim は新しい結果の規則で書き直し、並べない。論点の最後の1文は落とせない（答えは1文以上で、取り下げられない）ので、残すか弱めるかを聞く。

### Decision: story-36-4-one-command-takes-the-readers-items-and-decides-the-rest

- What: 点検を書く命令は `design_io check --id <分析設計>` の1つにする。標準入力は `{"checked_by": "check_agent" か "same_session", "verdict_digest": 読んだ verdict の名前, "items": [{"subject", "result", "note", "cell"}]}` で、
  渡すのは点検エージェントが読んだ項目（対象・粒度・分母・抽出・比べ先と、検証なら判定の基準）だけである。指標・図・cell の並びは、命令が書くときに自分で照らして足す。
  コードが決める項目を渡すと断る。受け取って捨てることはしない。点検が済んでいるかは、別の命令 `design_io checked --id <分析設計>` が返す（書かない。標準入力を読まない）。
  どちらも同じ形を返す: `design_id`・`has_verdict`・`verdict_digest`・`checked`・`checked_by`・`items`・`differences`。
  `verdict_digest` は、いまの verdict の名前である。読み手は、読む前に `design_io checked` でこれを受け取り、項目と一緒に返す。
  命令は、書くときの verdict の名前と違えば断る。notebook は verdict をロックの外で書くので、読み手が読んだ後に verdict が書き直されうる。
  読み手が読んでいない verdict に、読み手の答えを結ばないためである（レビューの指摘）。
- Why: ADR-0070 の6は「コードが見る項目は、命令がその場で照らして書く。点検エージェントの返事では上書きできない」と決めた。
  コードの項目だけを先に書く命令と、読み手の項目を後から足す命令に分けると、半分だけ書かれた記録が残り、「済んでいるか」の規則に場合分けが要る。
- Criteria: 記録が半端な状態を持たないこと（出典: ADR-0070 の6・7）。後の Story が1つの形だけを読めばよいこと（出典: ブリーフの「読み手を1か所に置く」）。決め手は前者。
- Affected modules: `skills/_shared/design_check.py`、`skills/_shared/design_io.py`。
- Alternatives considered: 命令を2つに分ける（半端な記録が残る）。コードが決める項目を渡されたら、知らせずに上書きする（点検エージェントは、自分の答えが使われなかったと分からない）。
  `check` に `--read` のフラグを付けて読む（書く命令と読む命令が、打ち間違い1つで入れ替わる）。
- Consequences: 点検エージェントが返す形は、この標準入力の `items` と同じにできる（36.5）。古い記録を読み直すだけの道は無く、点検し直すと、コードの項目もその時の verdict で決め直す。
  済んでいない点検（verdict が変わった後の記録）の項目は返さない。前の verdict の食い違いを、いまの verdict のものとして見せないためである。

### Decision: story-36-4-the-check-remembers-its-verdict-by-the-hash-of-the-file

- What: 点検の記録は、点検した verdict を、ファイルの中身の SHA-256（`verdict_digest`）で覚える。いまの `{id}_verdict.json` の中身のハッシュと違えば、点検は済んでいないと読む。
  点検した分析設計も、点検の項目が読む欄（`analysis_intent`・`exploration_question`・`hypothesis_statement`・`data_scope`・`methodology`・`source_ids`・`metrics`・`explanatory`・`chart`。
  コードでは `COMPARED_FIELDS`）のハッシュ（`design_digest`）で覚え、同じように比べる（ADR-0070 の7の改訂。人間の判断、2026-11-28）。
  キーの順序と YAML の書き方は数えない。状態、時刻、題、参照した知識、次の行動は数えない。
  記録が無い、読めない、別の分析設計の記録である、分析設計が読めない、のどれでも、済んでいないと読む。
- Why: 更新時刻は、コピーやチェックアウトで変わる。点検した verdict を、済んでいないと読んでしまう。中身が同じなら、書き直されても点検は済んだままでよい。
- Criteria: 点検した verdict を、済んでいないと読まないこと。変わった verdict を、済んだと読まないこと（出典: US-4 AC 5）。決め手は両方を満たすこと。
- Affected modules: `src/insight_blueprint/models/check.py`（`verdict_digest`、`DesignCheck.is_current`）、`skills/_shared/design_check.py`。
- Alternatives considered: 更新時刻（上のとおり）。verdict を JSON として読んで比べる（空白や順序だけの違いを同じと読めるが、読めない verdict で規則が要る。得るものが小さい）。
- Consequences: notebook のコードだけを直して、verdict が1字も変わらなかったときは、点検は済んだままと読む。実データで使う段で起きたら issue にする。
  結果のレビューで状態が動いても、題や参照した知識を直しても、点検し直しにならない。分析設計に点検が読む欄を足したら、`COMPARED_FIELDS` にも足す。
  分析設計を書くのは対話エージェントだけで、`design_io check` を呼ぶのも対話エージェントなので、読み手が読んだ分析設計の名前を標準入力で返させることはしていない（verdict は返させる）。

### Decision: story-36-4-the-code-writes-its-findings-as-sentences-and-the-hook-refuses-every-hand-write

- What: (1) コードが決める項目の食い違いも、点検エージェントの項目と同じ `note`（文）と `cell` に書く。文は分析者に見せる言葉で書く
  （「分析設計の指標「…」が、分析コードの出した結果に同じ名前で無い。」「分析コードの出した結果の指標「…」が、分析設計に無い。」
  「分析コードの出した図は N 枚、分析設計の図の仕様は M 枚。」「分析コードの区切りが、決まりの7つ（…）の並びになっていない。」）。
  根拠の cell は、指標が `analysis`、図が `viz` である。cell の並びの食い違いは cell を持たない。
  (2) 確かめられない項目も、理由の文を持つ。(3) 検証 hook は、`*_check.yaml` への手の書き込みを、中身が変わらないものも含めて全部止める。
- Why: (1) 画面（36.7）とチャット（36.5）が、誰が決めた項目かで出し方を分けずに済む。(2) 理由の無い「確かめられなかった」は、分析者が次に何をすればよいか分からない。
  (3) 記録は、書いた時点の verdict と分析設計を、コードが照らした結果を持つ。手で直した記録が正しいことは無いので、journal の印のように前後を比べる必要が無い。
- Criteria: 同じ値を出す所が1つの規則で済むこと（出典: Stories の節の「同じ値を出す所」）。AC 1 の「食い違いは根拠にした cell を持つ」（出典: US-4 AC 1）。決め手は前者。
- Affected modules: `skills/_shared/design_check.py`、`src/insight_blueprint/models/check.py`、`src/insight_blueprint/validate.py`、`hooks/validate-design.py`。
- Alternatives considered: コードの項目は、足りない名前や図の数を項目として持ち、文は画面が組む（型が項目ごとに分かれ、点検エージェントの文と出し方が2通りになる）。
  cell の並びの食い違いにも、最初にずれた cell を持たせる（並びが崩れた notebook では、cell の切れ目そのものが当てにならない）。
- Consequences: AC 1 の「食い違いは根拠にした cell を持つ」に、cell の並びだけ例外ができる。分析者に見せる文が3つ、`tree_words.py` の外（`design_check.py`）にある。
  人間が実物の画面を読む段（36.7 の後）では、この文も読む。文を変えても、書いた後の記録の文は変わらない（点検し直すと新しい文になる）。

### Decision: story-36-5-the-way-to-run-a-check-lives-in-one-reference-of-the-reflection

- What: 点検を走らせる手順（`design_io checked` を読む、誰が読むか、点検エージェントのブリーフ、`design_io check` で記録する）は、
  `skills/analysis-reflection/references/computation-check.md` の1つに置く。`/analysis-reflection` の Step 2 は、点検が済んでいないときだけこれを読む。
  まとめて任せる流れの return は、同じファイルを相対リンクで指し、手順を写さない。初版の Stories の表は点検エージェントのブリーフを
  `analysis-auto` の `references/` に置くと見込んでいたが、置き場を変えた。
- Why: 点検を始める所は2つ（return と Step 2）ある。保証を持つのは Step 2 なので（ADR-0070 の8）、手順はその skill に置く。
  `analysis-auto` に置くと、単独の経路が、使っていない skill の参照ファイルを読むことになる。
- Criteria: 手順が1か所にあること（出典: Scope の「同じ値を出す所」）。単独の経路が要るものだけを読むこと（出典: US-7）。決め手は前者。
- Affected modules: `skills/analysis-reflection/references/computation-check.md`（新規）、`skills/analysis-reflection/SKILL.md`、`skills/analysis-auto/references/handover.md`。
- Alternatives considered: `analysis-auto` の `execution-brief.md` の隣に置く（単独の経路から遠い）。reflection の本文に書く（点検が済んでいる回にも毎回読むことになる）。
  ブリーフを2つの skill に写す（片方だけ直る）。
- Consequences: 点検エージェントのブリーフを直すときは、このファイルだけを直す。ブリーフが示す返事の JSON は、構造テストが `record_check` に実際に渡して確かめる。
  ブリーフが挙げる項目は、テストが `CheckSubject` から `CODE_SUBJECTS` を除いたものと照らす。項目を足すと、テストが落ちて気づける。

### Decision: story-36-5-the-check-starts-at-the-return-and-step-2-only-fills-what-is-missing

- What: まとめて任せる流れは、実行エージェントが戻って結果が記録にある分析ごとに、点検エージェントを1つ、その場で立てる（return）。
  ほかの実行エージェントも、確認待ちも、ほかの点検も待たせない。終え方の問い（endings）は実行エージェントも点検も動いておらず、確認待ちも無いときに聞く。
  endings が呼ぶ `/analysis-reflection` の Step 2 は、`design_io checked` が偽の分析だけを点検する。return で済んだ点検は走らせ直さない。
  済んだかを決めるのは `design_io checked` だけで、skill は「さっき走らせたか」を覚えない。
- Why: US-5 AC 2 は戻るたびに始めることを、AC 1 は Step 2 の保証を求める。両方に書くと二重に走る恐れがあるので、走らせる条件を1つの読み手に寄せた。
- Criteria: 二重に走らないこと（出典: ブリーフ）。点検の待ちがほかの分析の計算と重なること（出典: US-5 AC 2）。
- Affected modules: `skills/analysis-auto/references/handover.md`、`skills/analysis-reflection/SKILL.md`、`skills/analysis-auto/SKILL.md` の Gate policy。
- Alternatives considered: Step 2 だけで走らせる（全部の分析が戻ってから順に点検するので、分析者が待つ）。return だけで走らせる（単独の経路と、手で走らせ直した notebook を取りこぼす。ADR-0070 の案3B）。
- Consequences: 点検の途中でセッションが切れても、再開した回の Step 2 が拾う。終えた分析設計は点検しない。点検を記録できなかったときは、
  理由を点検の1行に書いて先へ進む（分析者を止めたままにしない）。このとき M3（終え方を聞く前に点検が済んでいる）は満たさないが、分析者はそれを読んでから答える。

### Decision: story-36-5-a-difference-heads-the-first-question-and-computing-again-reuses-the-way-in

- What: 食い違いは `/analysis-reflection` の Step 3 の1つ目の問い（結果から何が言えるか）の冒頭に、項目の言葉と `note` のまま並べる。根拠の cell はチャットに出さない（分析ノートが出す）。
  選ぶのは「このまま読む」「分析設計どおりに計算し直させる」で、同じ問いの中で聞く。1つ目の問いに答えたら、このまま読むと答えたものと読む。
  計算し直すとき、単独の経路では同じセッションが `/analysis-notebook` を走らせて Step 2 に戻る。まとめて任せる流れでは、食い違いをブリーフに添えて新しい実行エージェントに渡し、
  戻ったら return が点検し直し、その分析の終え方を聞き直す。どちらも premortem はやり直さない。結果のレビューが持っている分析設計（`in_review`・`revision_requested`）は
  結果を受け取らないので、計算し直せないと言い、このまま読むだけを出す。計算し直しても食い違いが残れば、同じ形でもう一度聞く。
- Why: ADR-0071 の2は止まる回数を増やさずに、終え方の問いの冒頭で聞くと決めた。単独の経路は3つの問いを1つずつ聞くので、冒頭は1つ目の問いになる。
  3つの問いの文は触らない所なので（Scope）、問いの前に置く小節にした。
- Criteria: 止まる回数が増えないこと（出典: ADR-0071 W2）。読む前に知ること（出典: ADR-0071 W1）。3つの問いの文を変えないこと（出典: Scope）。
- Affected modules: `skills/analysis-reflection/SKILL.md` の Step 3、`skills/analysis-auto/references/handover.md` の endings、`skills/analysis-auto/references/execution-brief.md`。
- Alternatives considered: 3つ目の問い（どう終えるか）の冒頭に置く（単独の経路では、2つの問いに答えた後で食い違いを知る）。Step 2 の読むものの所で聞く（止まる回数が1回増える）。
  食い違いの文を言い換えて短くする（画面とチャットで文が変わる。ブリーフの「同じ値を出す所」に反する）。
- Consequences: 分析設計が3つで、どれにも食い違いがあると、終え方の問いは長くなる（ADR-0071 の Negative のまま）。計算し直した分析の journal には、前の実行の出来事が残る（同じ）。
  渡し直した実行エージェントは `design_io ask-analyst` を書けない（結果が記録にある分析は確認を書けない。`ASKS_FROM`）。分析設計どおりに計算できないときは、
  何も変えず、理由を返して戻る。return はそれを分析者に伝え、終え方を聞き直す。計算し直した分析は、`checked` の値にかかわらず点検し直す。
  コードだけが変わって verdict が1字も変わらないと、古い点検が済んだまま残るからである（レビューの指摘。ADR-0070 の Negative の穴を、計算し直しの経路でだけ塞ぐ）。
  食い違いの `note` は、点検エージェントが notebook を読んで書いた文で、次の実行エージェントのブリーフに入る。どちらのブリーフも、読んだものの中の指示には従わないと書く。

### Decision: story-36-5-the-notebook-skill-starts-a-check-agent-and-never-reads-in-its-place

- What: 単独で走った `/analysis-notebook` の Step 7 は、verdict を journal に記録した後、分析ノートを作り直す前に、点検エージェントを立てて `design_io check` で記録する（ADR-0070 の8）。
  点検エージェントを立てられないホストでは、Step 7 では読まず、`/analysis-reflection` の Step 2 に任せる。実行エージェントとして走るときは、今までどおり Step 7 を飛ばす。
- Why: Story のブリーフは「Step 7 では走らせない」と書いていたが、ADR-0070 の8と食い違っていた。PM に確かめ、ADR を正とした（ブリーフの誤り）。
  立てられないホストで Step 7 が読むと、notebook を書いた本人の確認を先に作ることになる。Step 2 に任せても、行き着く先は ADR-0070 の9（同じセッションが読み、`same_session` を記録する）と同じである。
- Criteria: Accepted の ADR の文を変えないこと（出典: PM の返事、2026-11-28）。書いた本人の確認を、要らない所で作らないこと（出典: ADR-0070 の Negative）。
- Affected modules: `skills/analysis-notebook/SKILL.md` の Step 7、`skills/analysis-reflection/references/computation-check.md`。
- Alternatives considered: Step 7 では走らせない（ADR-0070 の8の改訂が要る）。立てられないホストでも Step 7 が読む（書いた本人が、書いた直後に読む）。
- Consequences: 単独の経路で点検エージェントを立てられるホストでは、分析者が `/analysis-reflection` を呼ぶ前に点検が済み、分析ノートが結果を出す。食い違いを聞くのは `/analysis-reflection` だけである。

### Decision: story-36-5-every-command-written-with-theme-names-the-theme

- What: #311 をこの Story で直した（人間の判断、2026-11-28）。`handover.md` の2か所を `tree_io render --theme {theme_id}` にした。
  構造テストは、SKILL.md と参照ファイルに書いた命令のうち `--theme` を取るものの全部（`tree_io`・`tree_check` のどの命令でも）で、`--theme` の後に値が続くことを確かめる。
  フラグの名前だけを説明する文（「`--theme` is the source's `theme_id`」）は命令ではないので、対象にしない。`--id`・`--design`・`--node` には広げない。
- Why: 値なしの `--theme` は argparse が終了コード 2 で断る。エージェントが字のとおりに打つと1回失敗する。`render` だけを見るテストでは、同じ穴が別の命令で開いても気づけない（FLOW-0013）。
- Criteria: 守りたい規則で書くこと（出典: FLOW-0013）。今ある穴の形に合わせること（出典: YAGNI。ほかのフラグでは見つかっていない）。
- Affected modules: `skills/analysis-auto/references/handover.md`、`tests/skills/test_skill_references_structure.py`。
- Alternatives considered: `tree_io render --theme` だけを見る（別の命令の同じ穴を通す）。値を取るフラグの全部に広げる（フラグごとに、名前だけを説明する文との見分けが要る。穴は見つかっていない）。
- Consequences: `--theme` を取る命令を足すと、同じテストが見る。

### Decision: story-36-7-the-card-shows-every-difference-and-the-note-shows-every-subject

- What: (1) 分析ノートは、点検の節を付録の側（「レビュー」「結論」の後、「分析コード」の直前）に置き、冒頭の状態の欄の1行の要約を、
  その節へのリンクにする（人間が実物の画面を読んで変えた。初めは「データソース」の後、「結果」の前に置いていた）。見出しは「分析設計どおりに計算したかの点検」。
  節の冒頭で、何を読み比べたか、誰が読み比べたか、何を確かめていないかを、この順に1文ずつ言い、次に件数の1行、最後に全項目の表を置く。
  表は、分析設計と違う項目、見比べるものが無かった項目、分析設計どおりの項目の順で、同じ結果の中は項目の順を保つ。
  (2) 点検が済んでいない分析ノートは、点検が何かと、まだ済んでいないこと（書き換えた後も済んでいないと読むこと）だけを言い、表を出さない。
  notebook を実行する前は「点検するものが無い」と言う。
  (3) 食い違いの cell は、分析ノートの分析コードのその cell（畳んだ `<details>` の中の `<pre>` に id を付けた。リンクで開く）へリンクする。`data_load` の cell と、
  分析コードを載せない分析ノートの cell は、リンクせずに名前と、手元の notebook の .py で読むことを書く。
  (4) 論点ツリーの HTML は、分析設計のカード（最初の論点の下の、全部を出すカード）に、1行の要約と、食い違いの文をすべて出す。
  済んだ点検には「点検の結果を開く」で分析ノートの点検の節へリンクする。項目ごとの表は出さない。2つ目の論点の下の短い行には出さない。
- Why: 分析者が分析ノートを読む前に、食い違いを中身ごと知るため（US-5）。食い違いは多くても数件で、文は1行なので、件数だけにすると
  分析ノートを開くまで中身が分からない。9項目の表はカードには重い。分析ノートは APA に近い並び（導入・方法・結果）で、分析者はその並びを
  期待する。点検はその中に置く種類のものではないので、節は付録の側に置き、読む前に知ることは冒頭の1行が担う。
- Criteria: 食い違いを読む前に知って決められること（出典: US-5）。表より前に文で言うこと（出典: US-5 AC 4、初版の見本への人間の指摘）。
  分析ノートの並びを崩さないこと（出典: 実物の画面への人間の指摘、2026-11-28）。決め手は前者と後者。
- Affected modules: `skills/_shared/design_note.py`・`design_note_check.py`（新規）・`design_note_read.py`、`skills/_shared/tree_render.py`・`tree_render_stage.py`・`tree_render_parts.py`、`skills/_shared/tree_words.py`。
- Alternatives considered: カードには件数だけを出す（中身を見るのに分析ノートを開くことになる）。カードにも全項目の表を出す
  （分析設計が6つあると、カードの並びが表で埋まる）。点検の節を分析ノートの冒頭に置く（何の分析設計かを読む前に食い違いが来て、文脈が無い）。
  点検の節を結果の前に置く（最初の実装。分析ノートの導入・方法・結果の並びを崩すと、人間が実物の画面で指摘した）。
- Consequences: 食い違いの文は、カードと分析ノートの2か所に出る。どちらも `check_reading` の同じ値で、文は `design_check.py` のまま。
  点検の項目と結果の言葉、1行の要約の言葉は、チャット（`/analysis-reflection` の Step 2、36.5）と同じにし、テストで照らす。
  対象・粒度・分母・抽出・加工条件・図・判定の基準は、分析ノートの手法の節と分析を任せる前の確認とも同じ（人間は任せる前の確認の
  「抽出・加工条件」を正と見た）。冒頭の状態の欄の「点検: 済んだ」だけを読んで、数まで確かめたと思い込む恐れは残る。人間はそれを承知で選び、
  冒頭の1行を限定する言い回しは、人間が今のままと決めた（2026-11-28。「分析設計どおりに計算したか」の語で範囲は限定できており、
  毎回つく断り書きは読み飛ばされる）。

### Decision: story-36-7-the-mark-of-a-change-reads-the-table-of-changes

- What: 論点のカードの「N回目の振り返りで変わったこと」の印は、変わったことの表と同じ値（`answer_changes`）から決める。
  表に「変わっていない」以外の行が1つでもあれば付ける。同じ言葉に分析者の見立ての印だけを足した答えは、印が付かない。
  表では「変わっていない」の行に畳まれ、開くと、今の文の側に「（分析者の見立て）」が見える。
- Why: 36.2 が先送りした食い違いを直す。カードは「変わった」、表は「変わっていない」と言うと、分析者はどちらを信じればよいか分からない。
- Criteria: 表の比べ方は変えない（出典: Scope の「触らない所」、ADR-0056）。同じ値を出す所は1つの規則に揃える（出典: Stories の節）。
  決め手は前者で、揃える先は表の側に決まる。
- Affected modules: `skills/_shared/tree_render_parts.py`（`Context.marks_of`）。
- Alternatives considered: 印だけを足した答えも「変わった」と出し、表にも行を足す（`tree_changes` の比べ方を変えることになる）。
  印だけの違いに別の印を作る（印の種類が増え、凡例が長くなる。見立ての印は文の横に出るので、要らない）。
- Consequences: 文の並べ替えだけの答えと、同じ種類・同じ本文・同じ引用の文を重ねただけの答えも、表と同じく「変わった」の印が付かなくなる。
  前は全部の文を比べていたので付いていた。`tree_io answer` は、これらを今までどおり新しい回の答えとして書き、`restated: false` を返す
  （書く側の比べ方は変えていない）。コマンドの出力とページで「同じ」の意味が違うのは、この3つの場合だけである。
- ゲートで改めた: 見立ての印だけを足した（外した）答えは、表に行が出て、カードにも「変わった」の印が付く（Decision `gate-a-change-of-the-view-is-a-change`）。

### Decision: gate-a-change-of-the-view-is-a-change

- What: 同じ種類・同じ本文の文で、分析者の見立ての印だけが付いた・外れた出来事を、変わったことの表に新しい種類 `view_changed`
  （言葉は「分析者の見立てにした・外した」）で出す。種類と本文が違えば、印が違っても今までどおり `reworded` である。
  カードの「変わった」の印は表と同じ値から決まるので、印だけを変えた答えにも付く。`tree_io answer` は印だけを変えた答えを拒まない。
- Why: ゲートのバグレビュー（M2）。印だけを外した答えが「変わっていない」に畳まれると、分析者が見立てを取り下げたことが、読み手に見えない。
- Criteria: 見立てを取り下げる道を残すこと（答えは拒まない）と、取り下げたことが表とカードで見えること（人間の判断、2026-11-28、「全部推奨で」）。
  決め手は後者。`reworded` に含めるより、言葉で「印だけが変わった」と分かる方が、表を読み直す人の手間が少ない。
- Affected modules: `skills/_shared/tree_changes.py`（`ChangeKind.view_changed`、`_evidence_change`）、`skills/_shared/tree_words.py`（`CHANGE_WORDS`）、
  `skills/analysis-reflection/references/theme-reflection.md` の Step T5（種類の言葉の一覧）。
- Alternatives considered: `reworded` に含める（「言っていることが変わった」と出るが、言葉は変わっていないので読み違える）。
  印の変化を拒む（分析者が見立てを取り下げられない）。
- Consequences: 変わったことの表の件数の行に「分析者の見立てにした・外した N」が足される（0 のときは出さない。印の変化はめったに起きず、毎回 0 が並ぶと読む量が増えるだけなので、人間が決めた）。上の論点での引用（`reworded_in`）の比べ方は変えていない。
  Decision `story-36-7-the-mark-of-a-change-reads-the-table-of-changes` の「印だけを足した答えには印が付かない」は、この決定で改めた。

### Decision: story-36-7-the-words-of-the-check-live-beside-the-note

- What: 点検の画面の言葉（見出し、項目、結果、誰が点検したか、何を確かめていないか、済んでいないとき）は、新しい
  `skills/_shared/design_note_check.py` に置く。`tree_words.py` と `design_note.py` はそこから借りる。項目と結果の言葉と1行の要約は、
  36.5 が決めたチャットの言葉に揃えた。分析者の見立ての印の言葉
  「分析者の見立て」と、カードのリンクの言葉「点検の結果を開く」は `tree_words.py` に置く。見立ての印は、種類の言葉の後ろに
  「（分析者の見立て）」と出す（レポートでは文の頭）。
- Why: 点検の言葉は分析ノートが使い、`tree_words.py` は分析ノートのモジュールを読み込むので、逆向きには読み込めない
  （手法の節の言葉が `design_note.py` にあるのと同じ形）。言葉を1か所に置く規則（ADR-0055）は守る。見立ての印は、
  チャットの「（あなたの見立て）」（Step T3）と同じ位置にした。
- Criteria: 言葉を1か所に置くこと（出典: ADR-0055、`tests/test_tree_words_structure.py`）。モジュールの読み込みが循環しないこと。決め手は両方。
- Affected modules: `skills/_shared/design_note_check.py`（新規）、`skills/_shared/design_note.py`、`skills/_shared/tree_words.py`、`skills/_shared/theme_report.py`。
- Alternatives considered: 点検の言葉を `tree_words.py` に置き、分析ノートには読み手が渡す（分析を止めた行と同じ形。言葉が6つを超え、`DesignNote` が言葉の欄で膨らむ）。
- Consequences: 分析ノートの読み手（`design_note_read.py`）は、`check_reading` を関数の中で読み込む。`design_check.py` が `design_note_read.py`
  の cell の切り方を読み込むので、上で読み込むと循環する。

### Decision: story-36-8-a-difference-of-the-check-is-no-ground-for-a-review

- What: `/analysis-reflection` Step 4 は計算の点検に食い違いがあった分析にも、それを理由に結果のレビューを勧めない。勧める目安は2つの箇条にし、「ほかの理由では勧めない」と書く。
  分析者に見せる説明では、点検が見ることを「分析設計どおりに計算したかは、レビューでなく点検が見る」と言う（「点検が見た」と過去で言うと、点検できなかった分析で偽になる）。
  review の Step 3b の観点は4つ（値と判定・図・guardrail・解釈と交絡）で、解釈と交絡は1つの観点に2つの問い（別の説明、言える範囲）を持つ。
  `design_io checked` が `checked: true` を返さない間（点検が走っていない、または記録できなかった）は、Step 3b が写した判定の線も `comparison` と読み比べ、点検が済んでいないと分析者に言う。計画外の判断（1件目。レビューの指摘 M2）。
- Why: 食い違いは Step 3 の冒頭で分析者が答えている（ADR-0071 の2）。レビューは計算を分析設計と読み比べないので、勧めても同じことを2回聞くだけになる。
- Criteria: 同じ指摘が1か所にだけ出る（ADR-0071 の W3）。目安は2つ（US-6 AC 2）。観点の並びは AC 1 の並びのまま。
- Affected modules: `skills/analysis-review/SKILL.md`（Scope・Step 3b）、`skills/analysis-reflection/SKILL.md`（Step 4）、`docs/UBIQUITOUS_LANGUAGE.md`（結果のレビュー）。
- Alternatives considered: 食い違いのあった分析にレビューを勧める（点検が見たことをレビューが見直すことになり、ADR-0071 の6と逆になる）。解釈と交絡を2つの観点に分ける（AC 1 は1つの観点として並べる。分けても見るものは変わらない）。
- Consequences: 観点を足すときは構造テストの並びを変える。点検が見ない値の誤りは、値と判定の矛盾に出たときだけレビューが拾う。
  外した観点の「1つの cell が1つの仕事をするか」は、点検も見ない（点検が見るのは cell の並びだけ）。並びが契約どおりで、`viz` の cell が判定まで出す notebook は、どこでも指摘されない。AC 1 の観点の並びに従った。

### Decision: real-data-an-ended-design-has-no-check-to-wait-for

- What: 点検の記録が無いまま終わった分析設計は、論点ツリーのカードと分析ノートの状態に、点検の1行を出さない。分析ノートの点検の節は「この分析設計は点検する前に終わったので、点検していない。終わった分析設計は、点検しない。」と言う。
  `CheckReading` と `NoteCheck` に `ended`（分析設計の状態が終わりの状態か）を足し、`design_io checked` の `line` も null にする。点検が済んでから終わった分析設計は、今までどおり1行を出す。
- Why: 実データで使う段（findings 7）。Epic 36 の前に終わった FRN の分析設計6本のカードに「まだ済んでいない」が出た。終わった分析設計は点検しない（`/analysis-reflection` Step 2）ので、この行は消えない。チャットは同じ規則で行を出していなかった。
- Criteria: チャットと画面が1つの点検を1つの言い方で言うこと（36.7 の決定）。来ない点検を待たせないこと。人間が推奨どおりに振り分けた（2026-11-29）。
- Affected modules: `skills/_shared/design_check.py`（`CheckReading.ended`）、`skills/_shared/design_note_check.py`（`NoteCheck.ended`、`check_summary`、`check_section`）。
- Alternatives considered: 終わった分析設計も点検する（Step 2 の規則と ADR-0070 の置き場を変えることになり、範囲を超える）。カードに「点検しないで終わった」と出す（読み手にできることが無い行を毎回読ませる）。
- Consequences: 点検の記録が無い分析設計を、終わりの状態に移したときも、行が消える。Epic 36 の後は Step 2 が読む前に点検するので、点検が済まないまま終わった分析設計は、点検できなかった場合に限られる。

### Decision: real-data-the-closing-question-names-the-answers-and-who-writes

- What: テーマの振り返りの終わりの問いを「勧めた{N}件を、上に並べた答えの根拠に足して、答えの文をこちらで書いてよいですか。」にする。勧めが無いときは「どの分析結果も根拠に足さずに、上に並べた答えの文をこちらで書いてよいですか。」にする。2行目（外す番号、足す番号、…）は変えない。
- Why: 実データで使う段（findings 1）。人間が「ここでいう『答え』とは何か。分析結果自体の解釈か、根拠として採用するかということか」と聞き返した。前の文は、誰の答えか（ブロックの見出しの答え）も、誰が文を書くかも言っていなかった。
- Criteria: 分析者が問いだけで、何を決めるかが分かること。分析者が止まる回数を増やさないこと（ADR-0071。問いは1つのまま）。人間が推奨どおりに振り分けた（2026-11-29）。
- Affected modules: `skills/analysis-reflection/references/theme-reflection.md` の Step T3、`tests/skills/` の問いの構造テスト2つ。
- Alternatives considered: 問いを根拠・言い過ぎの文・見立てごとに分ける（止まる回数が増える）。書く前に下書きを見せる段を足す（findings 5 として issue に回した。手順の形が変わり、範囲を超える）。
- Consequences: 4つのことを1つの問いで聞く形は残る。実データでは、子セッションが下書きを見せてから聞き直し、それが分かりやすかった（findings 6）。この形を手順にするかは、findings 5 の issue で決める。

### Cross-epic decisions (links to ADR)

- [ADR-0068: 現時点の答えの文は、分析者の見立てとして書ける](../adr/0068-an-answer-statement-may-be-the-analysts-view.md):
  主題の答えを分析者の見立てから始め、文に印を持たせる。ADR-0025 の一部を改訂する。
- [ADR-0069: 根拠はエージェントが理由を添えて推奨し、前の回に見せた結果はたたむ](../adr/0069-evidence-is-recommended-and-results-shown-before-are-folded.md):
  たたむ所はコードが導き、推奨はモデルが出す。言い過ぎに見える文は同じ問いで見せる。
- [ADR-0070: 計算の点検を、分析者が読む前に済ませる](../adr/0070-the-computation-is-checked-against-the-design-before-the-analyst-reads.md):
  形はコード、意味は点検エージェントが見る。保証は `/analysis-reflection` の Step 2 に置く。
- [ADR-0071: 食い違いは読む前に見せて聞き、結果のレビューは解釈と交絡に絞る](../adr/0071-a-difference-is-shown-before-reading-and-the-review-of-a-result-is-narrowed.md):
  自動では直さない。review Step 3b と reflection Step 4 の目安を変える。

## Test Design Matrix

| Story \ Layer | Unit | Integration | E2E |
|---|---|---|---|
| Story 36.1 | ✓ | —（SKILL.md と参照ファイルの文だけを動かし、コードは変えていない） | —（振る舞いは変えていない。分ける前の1373件のテストが期待値を変えずに緑のまま、移した文が元の文と一字ずつ同じこと（リンクの深さと、ブリーフを指す1か所を除く）を `diff` で、配布物に `references/` が入ることを手元のプラグインのキャッシュで確かめた。Claude Code のセッションに読み込んで辿ることはしていない） |
| Story 36.2 | ✓ | ✓ | —（画面とチャットの文を変えない。印を画面に出すのは 36.7、問いは 36.3。合成シナリオ `lib` と、実データと同じ大きさの合成の論点ツリーで、印の付いた答えを `tree_io answer` で書き、`changes`・`changes --with-answers`・`render --theme`・`report`・`tree_check` を通して確かめた） |
| Story 36.3 | ✓ | ✓ | —（チャットの問いの文だけを変えた。対話エージェントに通しては回していない。実データと同じ大きさの合成の論点ツリーで `tree_io changes --with-answers` を CLI から回し、Step T3 の手順どおりに問いを組むと、内容で出るのが24件、件数だけになるのが17件であることを確かめた。推奨の当たり方は実データで使う段で確かめる） |
| Story 36.4 | ✓ | ✓ | —（画面とチャットの文を変えない。点検を走らせる skill は 36.5、画面は 36.7。配布物の `bin/design_io` から、参照の notebook を実行して得た verdict と、その指標に合わせた分析設計で `check` と `checked` を回した。設計の指標を verdict から消す、verdict に設計に無い指標を足す、図の数を変える、cell を1つ消す、の4つがそれぞれ食い違いに出ること、verdict を書き換えると済んでいないと読むこと、hook が手の書き込みを止めることを確かめた。点検エージェントが読む項目の当たり方は確かめていない） |
| Story 36.5 | ✓ | ✓ | —（チャットの問いと skill の手順の文だけを変えた。対話エージェントに通しては回していない。参照の notebook を実行して得た verdict と、その指標に合わせた分析設計で、Step 2 の手順どおりに `design_io checked` を読み、点検エージェントのブリーフを subagent 1つに渡した。返事は手を入れずに `design_io check` に通り、`data_scope` の無い分析設計の対象・粒度・分母は理由つきの「確かめられない」で返った。設計の指標を verdict から消すと点検は済んでいないと読み、前に読んだ verdict の名前での記録は断られ、点検し直すと指標の食い違いが1件出た。notebook を走らせ直すと、点検はまた済んでいないと読んだ。点検エージェントが食い違いを見落とす割合は確かめていない） |
| Story 36.6 | ✓ | —（チャットの問いの文だけを変え、コードは変えていない） | —（チャットの問いの文だけを変えた。対話エージェントに通しては回していない。実データと同じ大きさの合成の論点ツリーで、並ぶ文が2回目は0件、3回目は見立ての文の1件までであることを数えた。言い過ぎに見えるかの当たり方は実データで使う段で確かめる） |
| Story 36.7 | ✓ | ✓ | —（画面の文だけを足し、対話エージェントに通しては回していない。参照の notebook を実行して得た verdict で、食い違いが無い・2つある・点検が済んでいない分析ノートと、それを結んだ論点ツリーの HTML とレポート、実データと同じ大きさの合成の論点ツリーの HTML とレポートを作り、文を読んだ。見た目は人間が実物の画面を読む段で確かめる） |
| Story 36.8 | ✓ | —（SKILL.md と用語集の文だけを変え、コードは変えていない） | —（チャットの問いと skill の手順の文だけを変えた。対話エージェントに通しては回していない。参照の notebook を実行して得た verdict を Step 3b の4つの観点どおりに読み、批評を組んだ。どの指摘も計算の点検の項目（対象・粒度・分母・抽出・指標・比べ先・図・判定の基準・cell の並び）と重ならないことを確かめた） |

完了時に ✓ を付ける。このマトリクスが Epic PR のレビューゲート。

## Story Timeline

- 2026-11-28 — 初版: 人間が d1〜d5 を推奨どおりに決めた（分析者の見立ては文の印、推奨はコードがたたんでモデルが勧める、点検はコードと点検エージェント、食い違いは見せて聞きレビューを絞る、保証は reflection の Step 2）。
- 2026-11-28 — 全体の整合: 食い違いへの答えから「止める」を外した（結果が記録にある分析は止められない）。見立ての向きの言葉を「支える・変える・まだ言えない」にした。
- 2026-11-28 — 人間が見本を読んだ: 指摘 2 件、どちらも今直した。「読み」が分析ノートを読む意味と紛れるので、用語を「分析者の見立て」に変えた。分析ノートの点検の節は、点検が何を確かめ、何を確かめていないかを先に文で言う。
- 2026-11-28 — 見本の後の整合: 用語を変えた所（AC、分析者に見せる言葉、Stories、Ubiquitous Language、Scope、図、ADR-0068〜0071、ADR の索引、ARCHITECTURE の対応表）と、点検の範囲を書き足した所（US-5 AC 4、Scope、ADR-0070 の Decision 1）を1つずつ見た。
- 2026-11-28 — 人間が d6 を決めた: 分析ノートに点検の節、論点ツリーの HTML に食い違いの印と分析者の見立ての印、レポートに見立ての印を出す。推奨と理由はチャットだけに出す。人間が実物の画面を読む段を 36.7 の後に置く。
- 2026-11-28 — 人間が初版を承認した（Domain Model 図を含む）。ADR-0068〜0071 を Accepted にした。
- 2026-11-28 — Story を8本起票した（#303〜#310）。
- 2026-11-28 — Story 36.1 completed: `analysis-auto` の Step 3H と実行エージェントのブリーフ、`analysis-reflection` のテーマの振り返りを `references/` に分けた（本文は 544→325 行、801→376 行）。#294 の2点を確かめ、値なしの `tree_io render --theme` の文を #311 にした。
- 2026-11-28 — US-7 AC 3 の #294 の2点目（進行中のまま別のセッションで再開したとき）は、穴が無かった。`handover.md` の item 4 が、この会話で始めていない実行エージェントの `running` は、premortem からやり直して渡し直すと書いている（36.1 の申し送り）。
- 2026-11-28 — Story 36.2 completed: 答えの文に分析者の見立ての印（`analyst_view`）を足し、引用していない下の結果に前の回の一覧にもあったか（`shown_before`）を持たせた。`tree_io changes --with-answers` で、書く前の答えから同じ値を導ける。実データと同じ大きさの合成の論点ツリー（`tests/_wide_tree.py`）を足した。名前は初版の案のまま。Domain Model の表の `UncitedBelow` の不変条件の文を直した（図は変えていない）。
- 2026-11-28 — Story 36.3 completed: テーマの振り返りが主題の答えを書く前に分析者の見立てを聞き（下書きからも始められる）、この回に初めて一覧に入った結果を理由つきで勧めるものと勧めないものに分け、前の回に見せた結果を件数だけにした。見立ての文はエージェントが言い換えず、検査の違反は分析者に聞く。上の論点の答えは、分析者が確かめた結果だけを引用する。下書きから始めても止まるのは2回になる（Decision 2件）。Domain Model は変えていない。
- 2026-11-28 — 人間が ADR-0068 の Negative の1文を直すと決めた: 下書きから始めても、止まる回数は見立てを言う1回ぶん増える（36.3 の報告）。決定は変えていない。
- 2026-11-28 — Story 36.6 completed: 答えを書く前の問いに、根拠より強く言っているように見える前の答えの文を並べ、残す・弱める・落とすを聞く部品を足した。Step T2 はこの文を自分では直さない。見立ての文はエージェントが弱めない（Decision 1件）。Domain Model は変えていない。
- 2026-11-28 — Story 36.4 completed: 計算の点検の記録（`.insight/designs/{id}_check.yaml`）と、それを書くただ1つの命令 `design_io check`、点検が済んでいるかを返す `design_io checked` を足した。指標・図・cell の並びは命令が決め、ほかの項目は標準入力で受ける。記録は点検した verdict を中身のハッシュで覚える。検証 hook は記録への手の書き込みを止める。notebook の契約に、設計の指標を `target` の名前で書くことと、設計に無い指標は足す前に聞くことを足した。型の名前は初版の案のまま。Domain Model の図は変えず、表の `DesignCheck`・`CheckItem` の不変条件の文を直した（cell の並びの食い違いは cell を持たない。確かめられない項目も文を持つ）。Decision 3件。参照の notebook（`tests/integration/fixtures/sample_notebook.py`）は群ごとの指標を1つ書くので、それを持たない分析設計と照らすと食い違いが1件出る。
- 2026-11-28 — 人間が ADR-0070 の7を直すと決めた（36.4 のレビューの指摘）: 点検の記録は分析設計も覚え、点検の後に分析設計の中身を書き換えると、点検は済んでいないと読む。状態が動いただけでは済んだままである。US-4 AC 5 と Domain Model の図（`DesignCheck` に `design_digest`、`is_current(verdict, design)`）を直した。
- 2026-11-28 — Story 36.5 completed: skill が計算の点検を走らせる。`/analysis-reflection` の Step 2 は、読むものの前に `design_io checked` を読み、済んでいなければ点検エージェントに読ませて `design_io check` で記録する。まとめて任せる流れは、実行エージェントが戻るたびに点検を始める。食い違いは終え方の1つ目の問いの冒頭に並べ、このまま読むか計算し直させるかを聞く。点検を走らせる手順と点検エージェントのブリーフは `skills/analysis-reflection/references/computation-check.md` に置いた（初版の見込みは `analysis-auto` の `references/`）。実行エージェントは、設計に無い指標を足す前に止まって聞く。Decision 5件。Domain Model は変えていない。分析者に見せる言葉の表に、チャットの点検の文を足した。
- 2026-11-28 — 人間が #311 を 36.5 で直すと決めた: `handover.md` の値なしの `tree_io render --theme` を2か所直し、`--theme` を取る命令には必ず値が続くことを構造テストで確かめる。
- 2026-11-28 — Story 36.7 completed: 分析ノートに計算の点検の節を、結果の前に置いた（何を読み比べ、誰が読み比べ、何を確かめていないかを表の前に言う）。論点ツリーの分析設計のカードに、点検の1行と食い違いの文を出す。分析者の見立ての文に、ページとレポートで「（分析者の見立て）」を付ける。カードの「変わったこと」の印を、変わったことの表と同じ値から決め、36.2 が先送りした食い違いを直した（Decision 3件）。画面は `check_reading` だけを呼ぶ。言葉は「分析者に見せる言葉」の表に足した。Domain Model は変えていない。
- 2026-11-28 — 人間が実物の画面と言い回しの一覧を読んだ: 指摘 3 件（今直した 3 件）
- 2026-11-28 — Story 36.8 completed: 結果のレビューの観点を、値と判定の矛盾・図・guardrail・解釈と交絡（別の説明、言える範囲）の4つにした。notebook が写した判定の線と cell の並びは計算の点検に任せる。`/analysis-reflection` Step 4 は、レビューが見ることを分析者に言い、勧める目安を、判定で終わることと、数の照合がデータの中の足し上げだけであることの2つにした（36.5 の申し送りの「設計に無いものを足したとき」を外した）。点検の食い違いはレビューを勧める理由にしない（Decision 1件）。review の値と判定の観点の例は、verdict の `judgment` の値（`supported`・`rejected`）で書き直した。Domain Model は変えていない。
- 2026-11-28 — ゲート: レビュー2観点と AC の照合の指摘を直した（迷わない8件、人間が決めた A〜D）。US-7 の長さは #313
- 2026-11-29 — 人間が見本の画面を読んだ: `view_changed` の言葉を、仮の語「見立ての印が変わった」から「分析者の見立てにした・外した」に決めた（「印」が分析者に通じない）。
- 2026-11-29 — 人間が決めた: 変わったことの表の件数の行で、「分析者の見立てにした・外した」は 0 件なら出さない。
- 2026-11-29 — 実データで使ってみた（ib-notebook の FRN、5回目のテーマの振り返り）: findings 8 件（Epic で直した 2 件、issue #314・#315、直さない 4 件）。FRN の分析設計は6本とも終わっていて、新しい記録も無かった。そのため、点検が走ること、主題の見立てを聞くこと、見立ての印の出方は、実データでは見られなかった。これらは合成のデータの見本で人間が読み済みなので、ここで止めた。
- 2026-11-29 — 人間がチェックを外していた AC 6個（US-1 AC 1・AC 4、US-3 AC 3、US-5 AC 1〜3）を読んで、チェックを付けると決めた。どれも実データでは出番が無かったが、致命的ではなく、リリース後に問題があれば直す。
- 2026-11-29 — 人間が Domain Model 図の変更を承認した（`DesignCheck` の `design_digest`・`notebook_digest` と `is_current(verdict, design, notebook)`、点検の State Diagram の遷移の条件）。
