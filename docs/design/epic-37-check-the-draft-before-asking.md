# Epic 37: 答えの文を検査してから、前と後で並べて聞く

## Background

本書がこの Epic の要求と背景の正本（[FLOW-0001](../adr/flow/0001-designdoc-owns-requirements.md)）。
Epic issue（[#325](https://github.com/etoyama/insight-blueprint-skills/issues/325)）には要約と本書へのリンクだけを置く。

- 解く課題: テーマの振り返りで、分析者は答えの文を、論点ツリーに書かれた後に初めて読む。
  - 課題1: 書いた後に1文でも直すと、`tree_io answer` がもう1回走り、振り返りの回が増える。回は「前の回から変わった答え」を見分ける番号である。
    言い直しただけの回が、結果で答えが変わった回と同じ形で残る
    （[#315](https://github.com/etoyama/insight-blueprint-skills/issues/315)）。
  - 課題2: 書く前に検査する道が無い。書く前に文を見せたいエージェントの動きは3つに割れる。`.insight` を写して検査する
    （Epic 36 の実データの段で起きた、手順に無い工夫）、検査せずに見せる、書いてから見せる、である。
  - 課題3: 今の締めの問いは文を1つも見せずに「答えの文をこちらで書いてよいですか」と聞く。Epic 36 の実データの段で、
    分析者は「ここでいう答えとは何か」と聞き返した。同じ段で、変わる文を前と後で並べて聞いた形は分かりやすかった。
  - 課題4: `direction: contradicts` の分析結果は「注意すべきこと」で引く決まりがある。`direction` は分析設計の検証仮説への向きで、
    論点の答えへの向きではない。検証仮説が否定されて論点の答えを支える分析では、決まりどおりに移すと答えの意味が逆になる
    （[#314](https://github.com/etoyama/insight-blueprint-skills/issues/314)）。
  - 課題5: テーマの振り返りに入る対話エージェントは、`skills/analysis-reflection/SKILL.md`（458 行）と
    `references/theme-reflection.md`（657 行）の全部を読む。SKILL.md の大半は単一の分析設計の手順で、テーマの振り返りには要らない
    （[#313](https://github.com/etoyama/insight-blueprint-skills/issues/313)）。この Epic は Step T3 に段を足すので、先に細くする。
- PRD の要件: [docs/PRD.md](../PRD.md) のコアバリュー「journal / reflection」「論点ツリー」と、
  非機能要件「分析者に届く数と結論は、記録に書いてあるものに限る」。
- 既存手段が不十分な理由:
  - `tree_io answer` は、候補の論点ツリーを組む、検査する、違反が0件なら保存する、を1つの関数で行う。検査だけを呼べない。
  - `tree_io changes --with-answers` は、書いたことにした論点ツリーを組むが、journal と照らさない。出力の文は検査の前である。
  - [ADR-0025](../adr/0025-cited-answers-checked-after-writing.md) の Decision は「違反が0件になるまで分析者に答えを届けない」である。
    手順と Epic 36 の Decision は、これを「分析者は下書きの文を見ない」と読んだ。書く前に検査する道が無かったからである。

### 起票の経緯

Epic 36（[#302](https://github.com/etoyama/insight-blueprint-skills/issues/302)）の実データで使う段の findings 4〜6 と、
ゲートのコード品質レビューの指摘（US-7 の長さ）を、人間が1つの Epic に束ねた（2026-11-29、案2）。
軸は #315 で、#313・#314・#277 を束ねる。#312、#273 の残り、#278〜#280、#316〜#320 は含めない。

### 前提にした事実

初版の前に、合成の論点ツリー（`tests/_wide_tree.py`。論点7つ、分析設計6本）で試した。

- `answer` から保存だけを外した検査で、正しい下書きは違反 0 件、記録に無い数を足した下書きは `number-not-cited` が 1 件だった。
  論点ツリーのファイルの digest は変わらなかった。
- 書いた後に1文だけ直すと、振り返りの回は 2 から 3 になった。
- `cites` の無い文は、モデルが拒む（`AnswerStatement` には引用が1つ以上要る）。見立ての文は根拠を仮に当てないと検査に通せない。
- `tree_io changes` の `answer_changes` は、出来事ごとの前と後を返す。文ごとの前と後（変えない文の数、前だけにある文、後だけにある文）は、
  候補の論点ツリーから10行ほどの差分で導けた。
- [#277](https://github.com/etoyama/insight-blueprint-skills/issues/277) が挙げた2つ（論点の id、「2回目の振り返り」）は、
  [ADR-0065](../adr/0065-ids-and-reflection-rounds-are-not-counted-as-numbers.md) の実装で、すでに数として数えない。
  今も数えるのは、別の言い方の回（「振り返りの2回目」「2回目で」）、論点ツリーに無い id、まだ無い回で、ADR-0065 が残すと決めた範囲である。
- 見本の論点ツリーでは主題の一覧に、この回に初めて入った結果が 9 件、前の回に見せた結果が 17 件あった。文が変わる論点は 7 つ、
  足す文と変える文は合わせて 14 で、1つの問いは約 70 行になった。

確かめていない前提: 約 70 行の問いを、分析者が実際に読み切れるか。実データで使う段で見る。
見本は分析結果の本文と答えの文を、読める文に手で書き換えた（合成の本文は作りもので読めない）。件数と引用の形は実行結果のままである。

## User Stories

AC の正本はここ。AC は守りたい規則で書く（FLOW-0013）。

### US-1: 分析者が、答えの文を書く前に前と後で見て決められる

分析者として、言い直しで振り返りの回を増やさないために、この回に変わる答えの文を、論点ツリーに書く前に前と後で見たい。

- [x] AC 1: テーマの振り返りは答えを書く回には必ず、この回に変わる文（足す文、変える文、外す文）を、どの論点のものも
  論点ツリーに書く前に分析者に見せる。変える文は前の文と並べる。変えない文は数で出す。
- [x] AC 2: 分析者に見せる下書きの文は、書くときと同じツリーの検査を通ったものだけである。論点ツリーに書く文は、分析者が見て受けた文と同じである。
- [x] AC 3: 分析者が直しを言ったら、直した下書きを検査し、変わった所だけをもう一度並べて聞く。書くのは、分析者が受けた後である。
- [x] AC 4: 書く前の直しは何回あっても振り返りの回を増やさない。1回のテーマの振り返りが増やす回は、多くて1つである。
- [x] AC 5: 答えを書いた後の提示（Step T5）は、書いた答えを出す。書く前に見せた前と後の並びを、もう一度は出さない。

### US-2: 分析者が、止まる回数を増やさずに、根拠と文を1つの問いで決められる

分析者として、同じ振り返りで何度も止められないために、根拠の推奨と下書きの文を1つの問いで見て答えたい。

- [x] AC 1: 根拠の推奨、分析者の見立て、言い過ぎに見える前の答えの文、答えの下書きは1つの問いに並ぶ。締めの問いは1つである。
  分析者が推奨をそのまま受けるとき、答えを書くまでに止まるのは、見立ての問いとこの問いの2回である。
- [x] AC 2: 見立ての文は推奨した結果を仮の根拠にして検査を通してから並べる。検査に通らない見立ての文は、エージェントが直さず、
  分析者に聞く（[ADR-0068](../adr/0068-an-answer-statement-may-be-the-analysts-view.md)）。
- [x] AC 3: 言い過ぎに見える前の答えの文は、分析者が選ぶ前は、変えずに並べる。分析者が弱める・落とすを選んだら、
  その結果の文を、書く前に見せる。
- [x] AC 4: 分析者が確かめていない結果を根拠にした文は、書かない。分析者が外した結果を引く文は、下書きから外れる
  （[ADR-0069](../adr/0069-evidence-is-recommended-and-results-shown-before-are-folded.md) の 4）。
- [x] AC 5: `/analysis-auto` から見て、Step T3 が答えを書く前に聞くことは、返事が何回でも1つのゲートのままである。

### US-3: 対話エージェントが、書かずに検査する道を1本だけ持つ

対話エージェントとして、エージェントごとに動きが割れないために、答えの下書きを書かずに検査する命令がほしい。

- [x] AC 1: `tree_io answer --dry-run` は、`tree_io answer` と同じ入力を同じ関数で検査し、論点ツリーのファイルを変えない。
- [x] AC 2: 同じ入力と同じ記録に対して、書かずに検査したときの違反と、書こうとして拒まれたときの違反は同じである。
- [x] AC 3: 違反が0件のときだけ、出力は文ごとの前と後を持つ。違反があれば持たない。手順は、この値があるかだけで、文を見せるかを決める
  （[ADR-0072](../adr/0072-the-output-decides-what-the-chat-and-the-screens-say.md)）。
- [x] AC 4: 文ごとの前と後は、コードが候補の論点ツリーから導く。エージェントは手で組まない。同じ文かどうかの比べ方は
  `tree_io answer` が「変わっていない」と決める比べ方と同じである。
- [x] AC 5: 論点ツリーにある id と「N回目の振り返り」の N は、書かずに検査する道でも数として数えない
  （[ADR-0065](../adr/0065-ids-and-reflection-rounds-are-not-counted-as-numbers.md)、#277）。

### US-4: 分析者が、検証仮説に逆らう結果で、答えの意味を逆にされない

分析者として、検証仮説が否定されたことが論点の答えを支える分析で、答えの文の意味を逆にされないために、
結果をどの種類の文で引くかを、論点の答えへの向きで決めてほしい。

- [x] AC 1: `direction: contradicts` の分析結果をどの種類の文で引くかは、論点の答えへの向きで決める。分析設計の検証仮説への向きだけでは決めない。
- [x] AC 2: 論点に関わる `contradicts` の分析結果は、今までどおり、引用から外さない。
- [x] AC 3: 前の答えから残す文は、`contradicts` の分析結果を引いているという理由だけでは、種類も本文も変えない。
- [x] AC 4: `contradicts` の分析結果を「注意すべきこと」以外で引く文は、下書きの並びで、検証仮説には逆らう結果を引いていると言葉で示す。

### US-5: 対話エージェントが、要る経路の手順だけを読む

対話エージェントとして、読む量を減らすために、単一の分析設計の振り返りとテーマの振り返りで、要る手順だけを読みたい。

- [x] AC 1: 入口の `skills/analysis-reflection/SKILL.md` は、振り分け（When to Use、Step 0、命令の表、Chaining、Language Rules）だけを持ち、150 行以下である。
- [x] AC 2: どの経路も、最初に読むのは入口と参照ファイル1つである。その参照ファイルは 400 行以下である。
- [x] AC 3: 上の2つを構造テストが守る。行数を超えると落ちる。
- [x] AC 4: 分けるときは、手順の文を変えない。Step の見出しと、分析者に見せる言葉は、分ける前と同じである。

### US-6: 分析者が、まとめて任せた巡回を区切るとき、一緒に任せた論点も止まると分かる

分析者として、区切ったつもりの論点が止まったのか続いているのか分からなくならないように、まとめて任せた巡回を区切ったら、一緒に任せた論点も区切られたと分かりたい
（実データで使う段の findings 7。[ADR-0061](../adr/0061-a-tree-decision-may-hand-over-several-questions-and-the-stage-is-derived.md) の決定の決まりは変えない）。

- [x] AC 1: 区切る決定は論点を1つ指す。手順は区切るときに、どの論点か（複数）を聞かず、一緒に任せる論点を付けて送らない。
- [x] AC 2: まとめて任せた巡回を区切ると、前の決定が一緒に指した論点も区切られる。巡回の現在地（`tree_io position`）は、その論点を値で返す。
- [x] AC 3: 論点ツリーの HTML、レポート、チャットは、一緒に区切った論点を、同じ規則で導いた値から言う。一緒に区切った論点のカードも区切ったと出す。

### 分析者に見せる言葉

内側と画面で言葉が違う語。文書・コード・テストは左の列、分析者に見せる文は右の列を使う。
右の列は初版の見本の案で、人間が実物の問いを読む段（[FLOW-0019](../adr/flow/0019-human-reads-real-screen-after-first-display-story.md)）で確かめる。

| 内側の用語（文書・コード） | 分析者に見せる言葉 |
|---|---|
| 答えの下書きの並びの見出し | 勧めのとおりに書くと、主題の答えはこう変わる（論点のブロックでは「この論点の答えはこう変わる」） |
| 足す文、変える文、外す文 | 足す、変える（前: 「…」／後: 「…」）、外す |
| 変えない文の数 | 変えない文: Nつ |
| 初めて答えを書く論点 | （初めての答え） |
| 文が引く、推奨した結果 | ← 番号（「← 1、2」「← 4 を足す」） |
| 文が引く、その論点に結んだ分析設計の新しい結果 | ← この論点の分析の新しい結果 |
| 下に論点を持たない論点の並びの見出し | 下に論点を持たない論点の答え（自分の分析の新しい結果から書く） |
| 締めの問い | 上に並べた文は、どれも記録と照らす検査を通っています。この文で、答えを書いてよいですか。 |
| 締めの問いの2行目 | 外す番号、足す番号、見立ての言い直し、文の直し、前の答えの文の扱いがあれば、あわせて書いてください。 |
| 締めの問いの3行目 | 直しがあれば、直した文を検査して、変わる所だけをもう一度並べます。 |
| 勧める結果が無いブロックの、答えの下書きの並びの見出し | 主題の答えはこう変わる（論点のブロックでは「この論点の答えはこう変わる」） |
| 検査に通らず、下書きから除いた文 | 記録と照らす検査に通らず、書かない文（N件）。理由は「「50」が、根拠にした分析結果のどれにも書かれていない」のように、記録の言葉で言う |
| 直した後の並びの見出し | 直した所（記録と照らす検査は通っている） |
| 直した後の並びで、前に並べて今は無い行 | 足すのをやめる、言い直しをやめる（残る前の文を添える）、外すのをやめる（「（3 を外した）」のように、理由を括弧で添える） |
| ほかのブロックで書き出した結果を、番号で指すとき | 番号に短い本文を括弧で添える（「根拠に入れることを勧める分析結果: 8（休会の制度を使った会員の退会）」） |
| 記録と合わなくなったと分かって、外れる・変わる文 | 行の終わりに（記録と合わなくなった） |
| まとめて任せた巡回を区切った後の、次に調べる論点の欄（論点ツリーの HTML）と、区切った直後のチャット | 一緒に任せた GYM-Q06、GYM-Q07 も区切った。 |
| 一緒に区切った論点のカード（論点ツリーの HTML） | 2回目の振り返りの後に、GYM-Q05 と一緒に区切った。理由: … |
| レポートの Future Directions の、一緒に区切った論点 | 調べるのを止めた論点: GYM-Q06 …（GYM-Q05 と一緒に任せていた） |
| 見立ての問いの前に置く位置づけ（主題の答えがある回） | ここでは、主題の答えを書き直します。／まず、この回に結果が出た分析と、そのときのあなたの結論、主題のいまの答えを並べます。／その後で、この回の結果が主題のいまの答えにどう効くかを、あなたの見立てとして聞きます。見立ては、主題の答えの1文になります。 |
| 見立ての問いの前に置く位置づけ（主題の答えがまだ無い回） | ここでは、主題の答えを初めて書きます。／まず、結果が出た分析と、そのときのあなたの結論を並べます。／その後で、この結果から主題についていま何が言えるかを、あなたの見立てとして聞きます。見立ては、主題の答えの1文になります。 |
| 分析者が弱める・落とすを選んだ、言い過ぎに見える文（直した後の並び） | 変える 前: 「…」／後: 「…」（あなたが選んだとおり弱めた）、外す 「…」（あなたが選んだとおり落とした） |
| 直した後の並びの結び | ほかの文は、前に並べたとおり。 |
| 直した後の締めの問い | この文で、答えを書いてよいですか。 |
| 検証仮説には逆らう結果を、これまでわかっていることで引く文 | 足す行と、変えるの「後」の行の終わりに（分析設計の検証仮説には逆らう結果。この論点の答えは支える）。主題のブロックでは（分析設計の検証仮説には逆らう結果。主題の答えは支える） |
| 検証仮説には逆らう結果を、まだ決められないことで引く文 | 同じ行の終わりに（分析設計の検証仮説には逆らう結果） |
| 本文が同じで、種類だけが変わる文 | 変える [前の種類 → 後の種類] 「…」（文は1回だけ書く。本文も変わるときは、括弧の中だけこの形にする） |
| 見立ての印が付く・外れる文 | 行の終わりに（分析者の見立てにした）、（分析者の見立てから外した） |
| 引用の順だけが変わる文 | 行の終わりに（根拠の並び順だけが変わる） |
| 本文が同じで、引用する出来事が変わる文 | ← の後に、新しく引く結果は「を足す」、引かなくなる結果は「を外す」 |
| 変える文が、その論点に結んだ分析設計の新しい結果を新しく引くとき | ← この論点の分析の新しい結果を足す（足す文は「を足す」を付けない） |
| 主題以外のブロックの、勧めなかった結果 | 勧めなかった、この回の分析結果: 3（短い本文）、5（…）— 理由 |

## Stories

Story は PM のセッションが起票する。「触る所」が重なる Story は同じ波に置かない。

| Story issue | 波 | User Story | 扱う AC | 触る所 | 前提 |
|---|---|---|---|---|---|
| #326 37.1 入口を細くする（#313） | 1 | US-5 | AC 1, AC 2, AC 3, AC 4 | `skills/analysis-reflection/SKILL.md`、`skills/analysis-reflection/references/`（単一の分析設計の手順を新しい参照ファイルに移し、`theme-reflection.md` を分ける）、`skills/analysis-reflection/` の Step を名前で指す所（`skills/analysis-auto/SKILL.md`、`skills/analysis-auto/references/handover.md`、`skills/analysis-review/SKILL.md`、`skills/analysis-notebook/SKILL.md`）、`tests/skills/_reflection.py`、`tests/skills/test_skill_references_structure.py` と長さの構造テスト（新規） | — |
| #327 37.2 書かずに検査する道（#315、#277） | 1 | US-3 | AC 1, AC 2, AC 3, AC 4, AC 5 | `skills/_shared/tree_io.py`（`answer`、CLI の `--dry-run`、docstring）、`skills/_shared/tree_changes.py`（文ごとの前と後）、`tests/tree_io/`、`tests/test_tree_changes.py`、`tests/test_tree_check.py`（#277 の2つの文）、`tests/_wide_tree.py`、`docs/UBIQUITOUS_LANGUAGE.md`、`docs/ARCHITECTURE.md` の Domain Model | — |
| #328 37.3 下書きを検査して、前と後で並べて聞く | 2 | US-1 | AC 1, AC 2, AC 3, AC 4, AC 5 | テーマの振り返りの参照ファイルの Step T3（`Before writing` の小節と `Send the answers`）・T4・T5、`skills/analysis-reflection/SKILL.md` の命令の表（`answer --dry-run` の行）、`tests/skills/test_reflection_questions_structure.py`、`tests/skills/test_view_and_recommendation_structure.py`、`tests/skills/test_theme_reflection_structure.py` | 37.1、37.2 |
| #329 37.4 見立てと言い過ぎの文を、同じ問いの下書きに入れる | 3 | US-2 | AC 1, AC 2, AC 3, AC 4, AC 5 | テーマの振り返りの参照ファイルの Step T2・T3、`skills/analysis-auto/SKILL.md` の巡回の item 8、`tests/skills/test_overstated_statement_structure.py`、`tests/skills/test_answer_keeps_its_words_structure.py`、`tests/skills/test_auto_walk_structure.py` | 37.3 |
| #330 37.5 `contradicts` の結果を、論点の答えへの向きで引く（#314） | 4 | US-4 | AC 1, AC 2, AC 3, AC 4 | テーマの振り返りの参照ファイルの Step T2 と T3 の下書きの並び、`tests/skills/test_evidence_direction_structure.py`、`tests/skills/test_answer_keeps_its_words_structure.py` | 37.4 |
| #337 37.6 まとめて任せた巡回を区切ると、一緒に任せた論点も止まると言う | 実データの段の後 | US-6 | AC 1, AC 2, AC 3 | `src/insight_blueprint/models/tree.py`（`QuestionTree.closed_with`）、`skills/_shared/tree_read.py`（`position`）、`tree_render.py`・`tree_render_parts.py`・`tree_words.py`・`theme_report.py`、`theme-reflection.md` の Step T7、`skills/analysis-auto/SKILL.md` の `closed` の行、`skills/analysis-framing/SKILL.md` の 4d、`tests/` の該当するテストと `tests/skills/test_close_whole_walk_structure.py` | 37.5、ゲートの直し |
| 人間が実物の問いと言い回しの一覧を読む（FLOW-0019） | 2 の後 | — | — | 合成の論点ツリーで手順どおりに組んだ問いと、「分析者に見せる言葉」の表 | 37.3 |

- 波 1 の 37.1 と 37.2 は並行で進められる。37.1 は SKILL と参照ファイルだけ、37.2 はコードと用語集だけを触る。
  命令の表の `answer --dry-run` の行は、37.1 と重ならないように 37.3 が足す。
- 37.3・37.4・37.5 は同じ参照ファイル（テーマの振り返りの Step T2・T3）を触るので、順に進める。1つのセッションが続けて受け持ってよい。
- 人間が実物の問いを読む段は、問いの言葉を初めて変える 37.3 の後に置く（FLOW-0019）。37.4・37.5 は同じ問いに言葉を足すので、この段の後に始める。
- 37.1 は振る舞いを変えない。分けた後のファイルの名前と見出しは 37.1 が決め、37.3 以降はその置き場に書く。
- モデルの見込み: 37.2 と 37.3 は未決の設計判断（出力の鍵の名前、問いの組み方）が残るので上位のモデル、37.1・37.4・37.5 は手順がはっきりしているので標準のモデル。
- どの Story も `CHANGELOG.md` の `[Unreleased]` に1行足す。重なるのはそこだけである。
- 用語集は、コード上の名前を入れた Story（37.2）が直す。

同じ値を出す所。書く前の検査と Step T3 の問いを変える Story は、この全部を同じ規則に揃える（v0.23.0 を `grep` で確かめた）。

| 出す値 | 規則を持つ所 | 出している所 |
|---|---|---|
| 答えの違反と、書いたか | `skills/_shared/tree_io.py` の `answer`、`skills/_shared/tree_check.py` の `check_tree`・`reported` | コマンドは `tree_io answer`（`--dry-run` を足す）と `tree_check`。docstring は `tree_io.py` の冒頭（使い方と終了コード）。手順は `skills/analysis-reflection/references/theme-reflection.md` の Step T3 の `Send the answers` と Step T4 |
| 書く前に分析者に見せてよい文 | `tree_io answer --dry-run` の出力（新規） | 手順は `theme-reflection.md` の Step T3 の `Before writing` の2つの小節（195 行目の「`statements` は見せない」を含む）と Step T5。命令の表は `skills/analysis-reflection/SKILL.md` の `tree_io / tree_check Reference`（`changes --with-answers` の行の隣） |
| 締めの問いと、答えを書く前に止まる回数 | `theme-reflection.md` の Step T3 の **The question** | `skills/analysis-auto/SKILL.md` の巡回の item 8（「T3 が書く前に聞くことは全部1つのゲート」）。構造テストは `tests/skills/test_reflection_questions_structure.py`・`test_overstated_statement_structure.py`・`test_answer_keeps_its_words_structure.py`・`test_view_and_recommendation_structure.py` |
| `contradicts` の結果を引く種類 | `theme-reflection.md` の Step T2 の決まり | 同じ Step T2 の「残す文を変えてよい場合」と、下書きの並びから除く例外（Step T2 の冒頭、Step T3 の **After the reply**）。構造テストは `tests/skills/test_evidence_direction_structure.py` |
| 数として数えないもの | `skills/_shared/tree_check.py` の `_counted_in`・`NUMBER_FIX` | `theme-reflection.md` の Step T2 と Step T7 の表。変えない |

Story が使う既存の helper（作り直さない。足りなければ同じ場所に足す）。

| ほしいもの | 既にある所 |
|---|---|
| 実データと同じ大きさの合成の論点ツリー | `tests/_wide_tree.py`（`build`、`add_round_2_events`、`round_2_drafts`、`round_2_answers`） |
| 構造テストで節を切り出す | `tests/skills/_markdown.py`（`section`・`bold_item`・`table_rows`・`unwrap`） |
| 振り返りの SKILL と参照ファイルを読む | `tests/skills/_reflection.py`（`reflection`・`reflection_all`・`reflection_section`） |
| 候補の論点ツリーを組んで検査する | `skills/_shared/tree_io.py` の `_append_round`・`_checked`、`skills/_shared/tree_check.py` の `check_tree` |
| 答えの変化を導く | `skills/_shared/tree_changes.py`、`skills/_shared/tree_read.py` の `changes_of` |

## Ubiquitous Language

この Epic で追加・変更する語。定義の正本は [docs/UBIQUITOUS_LANGUAGE.md](../UBIQUITOUS_LANGUAGE.md) で、表は名前を入れた Story（37.2）が直す。

- 追加: 答えの下書き、下書きの検査、文の変化
- 変更: ツリーの検査（書く前の答えの下書きにも通す。[ADR-0073](../adr/0073-a-checked-draft-may-be-shown-before-it-is-written.md)）、
  根拠の推奨（答えの下書きと同じ問いに並ぶ。[ADR-0074](../adr/0074-the-draft-is-shown-in-the-one-question-before-writing.md)）
- 使わない: ドライラン・試し書き（下書きの検査を指すとき。命令のフラグの名前としてだけ `--dry-run` を使う）、草稿（答えの下書きを指すとき。
  「案」は用語集の一覧に入れない。Decision `the-avoid-list-holds-only-words-that-mean-the-draft`）

## Scope

[docs/PRD.md](../PRD.md) のコアバリュー「journal / reflection」「論点ツリー」を前進させる。
[docs/ARCHITECTURE.md](../ARCHITECTURE.md) では、Question tree（`tree_io answer`）と Skill layer（`/analysis-reflection`、`/analysis-auto` の巡回）を直す。

- Epic 範囲内:
  - 検査を通った答えの下書きを、書く前に分析者に見せること（[ADR-0073](../adr/0073-a-checked-draft-may-be-shown-before-it-is-written.md)）。
  - 答えを書く前の問いに下書きを並べ、1つの問いで聞くこと（[ADR-0074](../adr/0074-the-draft-is-shown-in-the-one-question-before-writing.md)）。
  - 書かずに検査する命令と、文ごとの前と後（[ADR-0075](../adr/0075-answer-dry-run-checks-without-writing-and-gives-what-is-shown.md)）。
  - `contradicts` の結果を引く種類の決まりを直すこと（[ADR-0076](../adr/0076-a-contradicting-result-is-placed-by-its-direction-to-the-answer.md)）。
  - `analysis-reflection` の入口を細くし、長さを構造テストで守ること（振る舞いは変えない）。
  - #277 を、書かずに検査する道のテストで固めて閉じること。
- Epic 範囲外:
  - 分析者が「残す」と選んだ言い過ぎの文を覚えること（[#312](https://github.com/etoyama/insight-blueprint-skills/issues/312)。記録の型を変えるかを先に決める）。
  - 表示のコードの直し（#273 の残り、#278〜#280）と、#316〜#320。
  - 見せた下書きと同じものだけを書けるように、入力の digest で縛ること。`answer` がいつも検査するので守りは落ちず、呼び手が1つしかない。
  - 別の言い方の回（「振り返りの2回目」）を数えないようにすること。ADR-0065 が残すと決めた。
  - 論点ツリーの決定（`tree_io decide`）を書かずに検査する道。決定は Step T7 で読み上げて確かめる手順がすでにある。
  - 数を含まない言い過ぎを機械で止めること（ADR-0025 の Negative のまま）。
- 触らない所:
  - `skills/_shared/tree_check.py` の規則（理由: 検査が何を数えるかは変えない。書かずに検査する道は、同じ関数を呼ぶだけである。#277 は ADR-0065 で通っている）。
  - `tree_io changes --with-answers`（理由: 根拠の一覧を作る呼び出しは、未完成の下書きでも値を返す必要がある。検査の判定を混ぜると、
    検査の前の文を出す命令と判定を出す命令が同じになる。ADR-0075）。
  - `src/insight_blueprint/models/tree.py` の `AnswerStatement`・`Answer`（理由: 下書きは保存しない。記録の型を変えると、
    この Epic の前に書かれた論点ツリーに効かなくなる）。
  - 論点ツリーの HTML とレポート（理由: 下書きはチャットにだけ出す。書いた後の表示は変わらない）。
  - Step T6・T7 の手順の文（理由: 次の候補と決定は、この Epic の課題に入らない。37.1 が置き場を動かすだけである）。
  - 単一の分析設計の振り返り（Step 1〜5）の手順の文（理由: 37.1 が別の参照ファイルに移すだけで、振る舞いを変えない）。
  - 閉じた Epic の DesignDoc と ADR（理由: 追記しない。[ADR-0009](../adr/0009-adopt-repo-template-flow.md)）。

## Architecture

```mermaid
flowchart TD
    subgraph Skill["/analysis-reflection（テーマの振り返り）"]
        T2["Step T2<br/>論点ごとに答えの下書きを書く"]
        T3a["Step T3<br/>主題への見立てを聞く"]
        T3b["Step T3<br/>根拠の推奨を作る"]
        T3c["Step T3<br/>下書きを検査して、前と後で並べて聞く"]
        T3d["Step T3<br/>答えを書く"]
        T4["Step T4<br/>書いた後の検査"]
        T5["Step T5<br/>書いた答えを出す"]
    end
    subgraph TreeIO["skills/_shared/tree_io.py"]
        CH["changes --with-answers<br/>引用していない下の結果"]
        DRY["answer --dry-run<br/>違反と、文ごとの前と後"]
        ANS["answer<br/>検査して保存する"]
    end
    CHK["skills/_shared/tree_check.py<br/>check_tree"]
    TC["skills/_shared/tree_changes.py<br/>文ごとの前と後を導く"]
    FILE[(".insight/themes/{theme}_tree.yaml")]
    J[(".insight/designs/*_journal.yaml")]

    T2 --> T3a --> T3b --> T3c
    T3b --> CH
    T3c --> DRY
    T3c -->|分析者が直しを言う| T3c
    T3c -->|分析者が受ける| T3d
    T3d --> ANS
    T3d --> T4 --> T5
    DRY --> CHK
    ANS --> CHK
    DRY --> TC
    CHK --> J
    CH --> FILE
    DRY -->|読むだけ| FILE
    ANS -->|違反が0件なら書く| FILE
```

`answer --dry-run` と `answer` は、同じ関数で候補の論点ツリーを組み、同じ `check_tree` に通す。違うのは保存するかだけである。
Step T3 の下書きの並びは `answer --dry-run` の出力からだけ作り、`changes --with-answers` の出力の文は今までどおり見せない。

## Domain Model

```mermaid
classDiagram
    class QuestionTree {
        <<Aggregate Root>>
        +current_round() int
        +node(id) QuestionNode
    }
    class QuestionNode {
        <<Entity>>
        +current_answer() Answer
    }
    class Answer {
        <<Value Object>>
        +round int
        +root_revision int
    }
    class AnswerStatement {
        <<Value Object>>
        +kind StatementKind
        +text str
        +cites list~str~
        +analyst_view bool
    }
    class AnswerDraft {
        <<Value Object>>
        +node_id str
        +statements list~AnswerStatement~
    }
    class DraftCheck {
        <<Value Object>>
        +round int
        +root_revision int
        +written list
        +unchanged list~str~
        +violations list~Violation~
        +statement_changes list~StatementChange~ or None
    }
    class StatementChange {
        <<Value Object>>
        +node_id str
        +first_answer bool
        +kept int
        +added list~AnswerStatement~
        +removed list~AnswerStatement~
        +reworded list~Reworded~
    }
    class Reworded {
        <<Value Object>>
        +before AnswerStatement
        +after AnswerStatement
        +changed list~str~
    }
    class Violation {
        <<Value Object>>
        +node_id str
        +statement int
        +kind ViolationKind
        +text str
    }
    QuestionTree "1" *-- "1..*" QuestionNode
    QuestionNode "1" *-- "0..*" Answer
    Answer "1" *-- "1..*" AnswerStatement
    AnswerDraft "1" *-- "1..*" AnswerStatement
    AnswerDraft ..> QuestionNode : その論点の次の答えになる
    DraftCheck ..> AnswerDraft : 検査する
    DraftCheck "1" *-- "0..*" Violation
    DraftCheck "1" *-- "0..*" StatementChange
    StatementChange "1" *-- "0..*" Reworded
    StatementChange ..> Answer : 現時点の答えと比べる
```

新しい型の名前（`AnswerDraft`・`DraftCheck`・`StatementChange`・`Reworded`）は、37.2 が初版の案のまま採った。図は変えていない。
`AnswerDraft` は `tree_io.py` の `_AnswerEntry` を改名したもの、`DraftCheck` は `tree_io.check_draft` が返す値（`answer` と同じ鍵に `statement_changes` を足した `TypedDict`。図に無い `root_revision` も `answer` と同じく持つ）、
`StatementChange` と `Reworded` は `tree_changes.py` に在る。

| 型 | 種類 | 不変条件 |
|---|---|---|
| `AnswerDraft`（答えの下書き） | 値オブジェクト | 保存しない。`tree_io answer` が受ける入力と同じ形で、1つの論点に文を1つ以上持つ。1回の検査で、1つの論点の下書きは1つである |
| `DraftCheck`（下書きの検査の結果） | 値オブジェクト | 保存しない。同じ入力と同じ記録に対して、`violations` は `tree_io answer` が書かずに返す違反と同じである。`statement_changes` は、`violations` が空のときだけ値を持つ |
| `StatementChange`（文の変化） | 値オブジェクト | 保存しない。書くことになる論点ごとに1つ。`kept` は、現時点の答えと下書きの両方に、種類・本文・引用・見立ての印が同じまま在る文の数である。`added`・`removed`・`reworded` は、それ以外の文を漏れなく1回ずつ持つ |
| `Reworded`（変える文） | 値オブジェクト | `before` は現時点の答えにだけ在る文、`after` は下書きにだけ在る文で、同じ出来事を1つ以上引用する。`changed` は2つの文から導く値で、何が変わるか（本文、種類、見立ての印が付く・外れる、引用する出来事、引用の順）を持つ |
| `Answer`・`AnswerStatement`・`Violation` | 既存 | 変えない |

状態を持つ集約は増えない。答えの下書きは保存しないので、State Diagram は描かない。

## Sequence Diagram

```mermaid
sequenceDiagram
    actor A as 分析者
    participant S as 対話エージェント（Step T3）
    participant IO as tree_io
    participant F as 論点ツリーと journal（ファイル）

    S->>A: 主題への見立てを聞く
    A-->>S: 見立て（または下書きから始める）
    S->>IO: changes --with-answers（見立てを除いた下書き）
    IO->>F: 読む
    IO-->>S: 引用していない下の結果（前の回に見せたか）
    Note over S: 根拠の推奨を作り、推奨を受けた形の下書きを組む。<br/>見立ての文は、推奨した結果を仮の根拠にする
    loop 違反が0件になるまで（エージェントの文は1回直し、だめなら除く）
        S->>IO: answer --dry-run（下書きのファイル）
        IO->>F: 読む（書かない）
        IO-->>S: 違反、または文ごとの前と後
    end
    alt 見立ての文が違反した
        S->>A: 見立ての文をどう直すかを聞く
        A-->>S: 言い直し
    end
    S->>A: 根拠の推奨、言い過ぎに見える文、前と後で並べた下書き、「この文で、答えを書いてよいですか」
    loop 分析者が直しを言う間
        A-->>S: 外す番号、足す番号、見立ての言い直し、文の直し、前の答えの文の扱い
        S->>IO: answer --dry-run（直した下書きのファイル）
        IO-->>S: 違反、または文ごとの前と後
        S->>A: 直した所だけを並べ、「この文で、答えを書いてよいですか」
    end
    A-->>S: 受ける
    S->>IO: answer（検査を通ったのと同じファイル）
    IO->>F: 検査して、違反が0件なら書く
    IO-->>S: 書いた論点と振り返りの回
    S->>IO: tree_check、render、changes
    S->>A: 書いた答え（Step T5）
```

- 分析者が止まるのは、見立ての問いと、下書きを並べた問いの2回である。直しを言ったときだけ、同じ問いが続く。
- 論点ツリーのファイルに書くのは `answer` の1回だけである。`answer --dry-run` と `changes --with-answers` は読むだけである。
- 変わる文も、推奨する結果も、言い過ぎに見える文も無い回は、問いを出さず、答えも書かない（今と同じ）。

## Module Responsibilities

初版の見込み。Story の実装に合わせて直す。

| モジュール / 関数 | 責務（する） | 境界（しない → 委譲先） |
|---|---|---|
| `skills/_shared/tree_io.py::answer` | 答えの下書きを受け、候補の論点ツリーを組んで検査し（`_checked_round`）、違反が0件なら保存する | 文を直さない。数の数え方 → `tree_check`。文の変化を返さない → `check_draft` |
| `skills/_shared/tree_io.py::check_draft`（`answer --dry-run`） | `answer` と同じ `_checked_round` で検査し、保存しない。書き込みのロックも取らない。違反が0件のとき、書くことになる論点のうち文が変わる論点ごとの文の変化を `statement_changes` に返し、違反があれば null にする | 文を直さない。見せるかを決めない → 手順（Step T3）が、`statement_changes` が null かだけで決める。文の比べ方 → `tree_changes.statement_change` |
| `skills/_shared/tree_io.py` の CLI と docstring | `answer --dry-run` を受け、違反があれば終了コード 3、無ければ 0 を返す。使い方と終了コードを docstring に書く | `--dry-run` をほかの命令に付けない（`decide` は範囲外）。付けたら終了コード 1 で「--dry-run goes with answer only」と言う。標準入力からは下書きの検査に切り替えられない |
| `skills/_shared/tree_changes.py::statement_change`（文の変化） | 論点の最後の答えとその1つ前の答えを文ごとに比べ、変えない文の数、足す文、外す文、変える文の対を導く。候補の論点ツリーでは、最後の答えが下書きである | 出来事ごとの答えの変化（`AnswerChange`）は変えない → 今の `answer_changes`。保存しない。JSON にするのは `tree_read.statement_changes_of` |
| `skills/_shared/tree_check.py` | 候補の論点ツリーを journal と照らす（変えない） | 書くかどうかを知らない → `tree_io.answer` |
| `skills/_shared/tree_io.py::changes`（`--with-answers`） | 引用していない下の結果と、前の回に見せたかを返す（変えない） | 検査しない。出力の文は分析者に見せない → `answer --dry-run` |
| テーマの振り返りの参照ファイルの Step T2 | 論点ごとに答えの下書きを書く。`contradicts` の結果を引く種類を、論点の答えへの向きで決める | 言い過ぎに見える文を自分で直さない → Step T3 の問い |
| テーマの振り返りの参照ファイルの Step T3 | 見立てを聞き、根拠の推奨を作り、下書きを検査して前と後で並べ、1つの問いで聞く。直しを検査して並べ直す。受けた下書きと同じファイルを書く | 前と後を手で組まない → `answer --dry-run` の出力。検査の前の文を見せない |
| テーマの振り返りの参照ファイルの Step T4・T5 | 書いた後に論点ツリーを検査し、書いた答えを出す | 前と後の並びを繰り返さない → Step T3 で見せた。前の回の答えが記録と合わなくなったときの扱いは変えない |
| `skills/analysis-reflection/SKILL.md`（入口） | 引数から経路を振り分け、命令の表と Chaining を持つ | 手順を持たない → `references/` の各ファイル |
| `skills/analysis-auto/SKILL.md` の巡回の item 8 | テーマの振り返りの KEEP ゲートが T3 と T7 であると言う | T3 が何を聞くかを写さない → テーマの振り返りの参照ファイル |

## Decisions

### Decision: the-entry-of-the-reflection-skill-only-routes

- What: `skills/analysis-reflection/SKILL.md` を、振り分けだけの入口にする（When to Use、When NOT to Use、Step 0、`design_io` と `tree_io` の命令の表、
  Chaining、Language Rules）。上限は 150 行。単一の分析設計の Step 1〜5 は `references/` の新しいファイルに移す。
  どの経路も、最初に読むのは入口と参照ファイル1つで、その参照ファイルの上限は 400 行。テーマの振り返りの Step T3 の `Before writing`
  の小節は、Step T3 に着いてから読む別の参照ファイルに分ける。ファイルの名前と、ほかに何を分けるかは 37.1 が決める。
- Why: 課題5。テーマの振り返りが最初に読む量は、今は 1115 行である（入口 458 行と参照ファイル 657 行）。
  Epic 36 の US-7 は分けた後の長さを守るテストを持たなかったので、分けた後に参照ファイルが 225 行伸びた。
- Criteria: #313 の案（入口は 150 行以下、最初に読むのは入口と参照ファイル1つ、構造テストで守る）。400 行は、今の単一の分析設計の手順
  （約 370 行）が1ファイルに収まり、テーマの振り返りが Step T3 の小節を分ければ収まる値として置いた。決め手は長さをテストで守れること。
- Affected modules: `skills/analysis-reflection/SKILL.md`、`skills/analysis-reflection/references/`、`tests/skills/`。
- Alternatives considered: 上限をテストで守らず、分けるだけにする（Epic 36 と同じ伸び方をする）。入口に Step 1〜5 を残し、
  テーマの振り返りだけを細かく分ける（テーマの経路が単一の分析設計の手順を読むままになる）。
- Consequences: Step を名前で指す所（`/analysis-auto`、`/analysis-review`、`/analysis-notebook`）のリンクが変わる。
  37.3 以降は、37.1 が決めた置き場に書く。上限に近づいたら、ファイルを分けるか、文を削る判断が要る。

### Decision: story-37-1-the-reflection-is-split-by-route-and-by-the-step-that-writes

- What: `analysis-reflection` を4つの参照ファイルと入口に分ける。入口の `SKILL.md`（106 行）は When to Use、When NOT to Use、Step 0、
  `## Design Reflection` と `## Theme Reflection`（どちらも読む先を言う1文だけ）、2つの命令の表、Chaining、Language Rules を持つ。
  `references/design-reflection.md`（364 行）は Step 1〜5、`references/theme-reflection.md`（360 行）は Step T1、T2、T5〜T7 と、
  Step T3 の見出しの下に読む先を言う1文を持つ。`references/theme-answers.md`（306 行）は Step T3 の全部（`Before writing` の2つの小節と
  `Send the answers`）と Step T4 を持つ。`references/computation-check.md` は変えず、`design-reflection.md` の Step 2 から指す。
  見出しの文と深さは元のまま。長さの上限 400 行は、最初に読む2つだけでなく、`analysis-reflection` の参照ファイルの全部に当てる。
- Why: `Before writing` の2つの小節だけを分けると、`theme-reflection.md` は約 430 行で 400 行を超える。Step T3 の残り
  （`Send the answers`）と Step T4 は、答えを送る、送った答えを検査する、の続きで、37.3 が `Before writing`・`Send the answers`・Step T4 を
  まとめて触る。1つのファイルに置けば、37.3〜37.5 が書く先が2つ（T2 と T5 は `theme-reflection.md`、T3 と T4 は `theme-answers.md`）に決まる。
  後から読むファイルにも上限を当てるのは、Epic 36 で後から伸びたのが、テストの無いファイルだったからである。
- Criteria: US-5 AC 2（最初に読む参照ファイルは 400 行以下）、AC 4（手順の文を変えない）、Decision `the-entry-of-the-reflection-skill-only-routes`
  （T3 の `Before writing` は T3 に着いてから読む）。決め手は、37.3〜37.5 が足す文の余白（`theme-reflection.md` は 40 行、`theme-answers.md` は 94 行）。
- Affected modules: `skills/analysis-reflection/SKILL.md`・`references/`、`tests/skills/test_skill_references_structure.py`（`MOVED` に指す側の
  ファイルを足し、参照ファイルから参照ファイルを指せるようにした）、`tests/skills/_skill_text.py`（見出しが2つのファイルにあれば、本文の長い方を読む）、
  `tests/skills/_reflection.py`、Step 1〜5 を読む7つの構造テスト（読む先を `reflection_section` に替えた。期待値は変えていない）。
- Alternatives considered: `Before writing` の2つの小節だけを分ける（`theme-reflection.md` が 400 行を超える）。T3 と T5 を別々に分ける
  （T3 に着いたときと T5 に着いたときで2回別のファイルを読む。37.3 が触る T4 が残りのファイルに分かれる）。Step T4 の見出しも
  `theme-reflection.md` に指す文つきで残す（同じ指す文が2つになる。T3 の指す文が「Steps T3 and T4」と言うので足りる）。
- Consequences: `theme-reflection.md` を頭から読むと、Step T3 の次が Step T5 になる。T3 の指す文が「Then go on to Step T5」と言う。
  `analysis-auto`・`analysis-review`・`analysis-notebook` とコードのコメントは Step を名前で指し、`computation-check.md` へのリンクの先は動いていないので、
  直す所は無かった。37.3〜37.5 が上限に近づいたら、ファイルを分けるか文を削るかを、その Story が決める。

### Decision: issue-277-is-closed-by-a-test-on-the-way-that-checks-without-writing

- What: #277 のためにツリーの検査は変えない。37.2 が、論点の id と「N回目の振り返り」を書いた下書きが `answer --dry-run` を通ることと、
  同じ文を書いた決定の理由が `tree_io decide` を通ることをテストで固め、#277 を閉じる。
- Why: 初版の前に試すと、#277 が挙げた2つは ADR-0065 の実装ですでに通った。今も拒むのは、ADR-0065 が残すと決めた範囲である。
- Criteria: ADR-0065 の W3（守りに新しい穴を開けない。人間が高と決めた）。人間が決めた（2026-11-29）。
- Affected modules: `tests/test_tree_check.py`、`tests/tree_io/`。
- Alternatives considered: 別の言い方の回も数えないようにする（ADR-0065 を改める判断になり、守りを緩めないかの確かめが要る）。
  Epic から外す（issue が開いたまま残る）。
- Consequences: 「振り返りの2回目」「2回目で」は今までどおり拒む。拒んだときは、`fix` の文が言い方を示す。

### Decision: the-draft-check-takes-no-write-lock

- What: `tree_io.check_draft`（`answer --dry-run`）は、書き込みのロック（`write_lock`）を取らない。
- Why: US-3 AC 1 は論点ツリーのファイルを変えないことを求める。ロックを取ると、`.insight` に書く命令と同じ道を通り、ほかの書き手を待たせる。
  読むだけの命令（`tree_io changes`、`tree_check`）もロックを取らない。
- Criteria: AC 1（何も書かない）と、読むだけの命令との揃い。論点ツリーと journal はファイルごとに丸ごと置き換わるので、読む側は書きかけを見ない。決め手は AC 1。
- Affected modules: `skills/_shared/tree_io.py`。
- Alternatives considered: `answer` と同じくロックを取る（検査と書き込みの間に記録が変わる穴は、ロックを取っても塞がらない。ADR-0075 の Negative のとおり、書くときにもう一度検査する）。
- Consequences: 検査の途中でほかの書き手が journal に足すと、足す前の論点ツリーと足した後の journal を照らすことがある。journal は足すだけなので、通った下書きが通らなくなることはない。

### Decision: the-avoid-list-holds-only-words-that-mean-the-draft

- What: 用語集の「使わない言い換え」には、答えの下書きに「草稿」、下書きの検査に「ドライラン」「試し書き」だけを入れる。初版が挙げた「案」は入れない。
- Why: 「使わない言い換え」は yomiyasu の語の一覧になり、文書のどこに出ても指摘される。「案」は「案A」「初版の案」のように別の意味で広く使う。
- Criteria: 一覧に入れた語が、ほかの意味で使われていないこと。
- Affected modules: `docs/UBIQUITOUS_LANGUAGE.md`、`.yomiyasu-words/`。
- Alternatives considered: 「案」も入れる（ADR と DesignDoc の Decision Analysis の全部が指摘される）。
- Consequences: 答えの下書きを「案」と呼ぶ文は、推敲では見つからない。手順の構造テスト（37.3）と人間の読みで見る。

### Decision: story-37-3-the-view-is-checked-with-the-results-its-line-names

- What: Story 37.3 で、見立ての文も答えの下書きに入れて検査する。`cites` は、問いの「根拠」の行に出す番号の結果（推奨した結果と、いまの答えが引いている結果）である。
  見立ての文が検査に通らなければ、下書きを並べる前に、今までの聞き方で分析者に聞く。
- Why: US-1 AC 2 は、分析者に見せる文が検査を通っていることと、書く文が見せた文と同じであることを求める。見立ての文だけ検査の外に置くと、
  受けた後の書き込みで初めて違反が分かり、見せた文と書く文が違ってしまう。`cites` の無い文はモデルが拒むので、根拠を当てずには検査に通せない。
- Criteria: US-1 AC 2 と、ADR-0074 の 6（見立ての文は推奨した結果を仮の根拠にして検査に通す）。決め手は AC 2。
- Affected modules: `skills/analysis-reflection/references/theme-answers.md` の Step T3。
- Alternatives considered: 見立ての文を 37.4 まで下書きの検査から外す（37.3 の AC 2 を満たせない）。
- Consequences: US-2 AC 2 の手順は 37.3 で入った。37.4 は、US-2 の構造テストと、言い過ぎに見える文、`/analysis-auto` の巡回を受け持つ。

### Decision: story-37-3-a-sentence-the-analyst-corrects-follows-the-rule-of-weakening

- What: 分析者が下書きの文を直したときは、言い過ぎに見える文を「弱める」ときと同じに扱う。分析者が文を言葉で示したら、その言葉のまま、見立ての印を付けて書く。
  どこがおかしいかだけを言われたら、エージェントが Step T2 の決まりで書き直す。どちらも検査し直して「直した所」に並べる。
- Why: ADR-0074 の 4 は「文の直し」を同じ問いで受けると決めたが、直した文を誰の言葉として書くかは決めていない。
  分析者の言葉をエージェントが言い換えると、ADR-0068 が禁じる書き換えになる。
- Criteria: ADR-0068（分析者の言葉はそのまま書き、印を付ける）と、Epic 36 が「弱める」で決めた扱いとの揃い。
- Affected modules: `skills/analysis-reflection/references/theme-answers.md` の Step T3 の **After the reply**。
- Alternatives considered: 分析者の言葉を印なしで書く（後の回でエージェントが言い換えてよい文になる）。
- Consequences: 文を1つ直しただけで、その文は見立ての印を持ち、後の回でエージェントは変えられない。印が増えすぎるかは、実データで使う段で見る。
- 人間が承認した（2026-11-29。印を付ける）。

### Decision: story-37-3-the-tree-is-checked-before-the-drafts

- What: テーマの振り返りは、下書きを書く前（Step T1 の終わり）に `tree_check --theme {theme_id}` を1回通す。記録と合わなくなった前の回の答えの論点は、
  この回の Step T2 の下書きに入れ、1回の `tree_io answer` で一緒に書く。Step T4（書いた後の検査）は変えず、書いた後にまだ合わない論点だけを扱う。
- Why: 37.3 の初めの形では、合わなくなった答えは書いた後の Step T4 で初めて分かり、書き直しが2回目の `tree_io answer` になって、振り返りの回が2つ増えた。
  US-1 AC 4（1回のテーマの振り返りが増やす回は、多くて1つ）に穴が残っていた。
- Criteria: US-1 AC 4 と、ADR-0073 の 4（書いた後の検査は変えない）。人間が (A) を選んだ（2026-11-29）。
  合成の論点ツリーで、1回目の答えが引いた出来事を1件消してから試した。下書きの前の `tree_check` は終了コード 1 でその論点を出し、
  直した下書きをほかの答えと一緒に書くと、回は1つだけ増え、書いた後の `tree_check` は 0 だった。
- Affected modules: `skills/analysis-reflection/references/theme-reflection.md` の Step T1、`theme-answers.md` の下書きの並び（「（記録と合わなくなった）」）。
- Alternatives considered: Step T4 で見つけてから見せて書く（見せてから書けるが、回は2つ増える）。`tree_io answer --dry-run` に、下書きに無い論点の違反も出させる（コードと ADR-0075 の出力が変わる）。
- Consequences: 振り返りのたびに読むだけの命令が1つ増える。下書きの間に記録が変わったときと、引用できる出来事が残らない論点は、今までどおり Step T4 が扱う
  （後の場合は「Stale answers」に出す）。Step T4 から書き直すときは、回がもう1つ増える。
- 人間がゲートで、US-1 AC 4 に但し書きを足さないと決めた（2026-11-29）。

### Decision: story-37-5-an-open-statement-takes-the-short-note

- What: 検証仮説には逆らう結果を「まだ決められないこと」で引く文は、下書きの並びで「（分析設計の検証仮説には逆らう結果）」とだけ添える。
  「この論点の答えは支える」を付けるのは、「これまでわかっていること」で引く文だけである。添える所は、足す行と、変えるの「後」の行である。
- Why: ADR-0076 の 4 は「注意すべきこと以外で引く文」に言葉を添えると決めたが、見本の言葉は「答えは支える」で終わる。
  まだ決められないことの文に付けると、文が言っていること（まだ言えない）と食い違う。
- Criteria: US-4 AC 4（検証仮説には逆らう結果を引いていると言葉で示す）と、添えた言葉が文と食い違わないこと。レビューの指摘から。
- Affected modules: `skills/analysis-reflection/references/theme-answers.md` の下書きの並び。
- Alternatives considered: まだ決められないことの文には添えない（AC 4 を満たさない）。同じ言葉を添える（文と食い違う）。
- Consequences: 添える言葉が2つになる。外す行と、直した所の「〜をやめる」の行には添えない。

### Cross-epic decisions (links to ADR)

- [ADR-0073: 検査を通った答えの下書きは、書く前に分析者に見せてよい](../adr/0073-a-checked-draft-may-be-shown-before-it-is-written.md): ADR-0025 の「違反が0件になるまで届けない」を、書く前の下書きにも当てる。
- [ADR-0074: 答えを書く前の問いに下書きを並べ、1つの問いで聞く](../adr/0074-the-draft-is-shown-in-the-one-question-before-writing.md): 止まる回数を増やさず、締めの問いを「この文で、答えを書いてよいですか」にする。
- [ADR-0075: 書かずに検査する道は `tree_io answer --dry-run` に置き、見せる文はその出力から取る](../adr/0075-answer-dry-run-checks-without-writing-and-gives-what-is-shown.md): 判定は `answer` と同じ関数が出し、違反があれば文を出さない。
- [ADR-0076: `contradicts` の分析結果は、論点の答えへの向きで引く種類を決める](../adr/0076-a-contradicting-result-is-placed-by-its-direction-to-the-answer.md): 検証仮説への向きと、論点の答えへの向きを分ける。

## Test Design Matrix

| Story \ Layer | Unit | Integration | E2E |
|---|---|---|---|
| Story 37.1 | ✓ | —（SKILL.md と参照ファイルの文だけを動かし、コードは変えていない） | —（振る舞いは変えていない。分ける前の構造テストが期待値を変えずに緑のまま。見出しごとの本文を分ける前と後で `diff` し、違いは指す文、ファイルの頭書き、リンクの先とその名前だけだった。Claude Code のセッションに読み込んで辿ることはしていない） |
| Story 37.2 | ✓ | ✓ | —（チャットと画面の文を変えない。手順が下書きを見せるのは 37.3。実データと同じ大きさの合成の論点ツリーで `tree_io answer --dry-run` を CLI から回し、正しい下書きは終了コード 0 で7つの論点の文の変化を返し、記録に無い数を足した下書きは終了コード 3 で `number-not-cited` 1件と null を返し、どちらも `.insight` の全ファイルの digest が変わらないことを確かめた） |
| Story 37.3 | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。合成の論点ツリーを読める文で組み、手順の順に CLI の命令を通して実物の問いを作った。数を足した下書きは2回とも終了コード 3 で文の変化は null、直した下書きと分析者の直しの後の下書きは終了コード 0、`--dry-run` を4回通しても `.insight` の digest は変わらず、書いたのは `tree_io answer` の1回で振り返りの回は 1→2、書いた後の `tree_check` は 0 だった） |
| Story 37.4 | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。合成の論点ツリーで、見立ての文を推奨した結果を根拠にして下書きの検査に通すと違反 0 件で「足す」に並び、記録に無い数を足した見立ては主題の違反になって文の変化が null になることを、テストで確かめた。弱めた文が「直した所」に「変える」で出ることは、37.3 の実物の問いで命令を通して確かめてある） |
| Story 37.5 | ✓ | —（検査のコードは変えていない。検査が、検証仮説に逆らう記録を「これまでわかっていること」で引く文を前から拒まないことを、合成の論点ツリーのテストで固めた。このテストは Red を経ていない） | —（対話エージェントに手順を読ませては通していない。合成の論点ツリーに `direction: contradicts` の記録を足し、それを「これまでわかっていること」で引く下書きを CLI の `tree_io answer --dry-run` に通した。終了コード 0、違反 0 件で、その文は「足す」に出て、`.insight` の digest は変わらなかった。論点の答えへの向きを決めるのはモデルの判断で、検査は止めない（ADR-0076 の Negative）） |
| Story 37.6 | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。合成の論点ツリーで3つの論点をまとめて任せた後に、CLI で確かめた。一緒に任せる論点を付けた `close` は今までどおり拒まれ、1つで区切ると `tree_io position` は `closed` と、一緒に止まった2つの論点を返した。論点ツリーの HTML の2つのカードとレポートは、その2つを区切ったと出した） |

完了時に ✓ を付ける。このマトリクスが Epic PR のレビューゲート。

## Story Timeline

- 2026-11-29 — 初版: 人間が d1〜d3 を推奨どおりに決めた（検査を通った下書きは書く前に見せてよい、下書きは今の問いに並べて1つの問いで聞き、葉の論点の文も全部並べる、書かずに検査する道は `tree_io answer --dry-run`）。#277 は検査を変えず、テストで固めて閉じる。
- 2026-11-29 — 人間が見本（Step T3 の問いの2案）を見比べて、1つの問いに並べる形を選んだ。見本は合成の論点ツリー（`tests/_wide_tree.py`）に実際の命令を通して作り、分析結果の本文と答えの文だけを読める文に書き換えた。約 70 行の問いを読み切れるかは、実データで使う段で確かめる。
- 2026-11-29 — 人間が初版を承認した（Domain Model 図、#314 の決まり（ADR-0076）、入口の長さの上限を含む）。ADR-0073〜0076 を Accepted にした。
- 2026-11-29 — Story を起票した: #326 37.1、#327 37.2、#328 37.3、#329 37.4、#330 37.5。
- 2026-11-29 — 人間が、実物の問いを読む段を 37.5 の後から 37.3 の後に移すと決めた（FLOW-0019。37.4・37.5 が言葉を足す前に直しを入れる）。
- 2026-11-29 — Story 37.1 completed: `analysis-reflection` の入口を振り分けだけにした（458→106 行）。Step 1〜5 を `design-reflection.md`（364 行）に、Step T3・T4 を `theme-answers.md`（306 行）に移し、`theme-reflection.md` は 657→360 行。入口 150 行、参照ファイル 400 行の上限を構造テストで守る（#313）。
- 2026-11-29 — Story 37.2 completed: `tree_io answer --dry-run`（`tree_io.check_draft`）を足した。`answer` と同じ `_checked_round` で候補の論点ツリーを組んで検査し、保存しない。出力は `answer` と同じ鍵に `statement_changes` を足したもので、違反が0件のときだけ論点ごとの `node_id`・`first_answer`・`kept`・`added`・`removed`・`reworded`（`before`・`after`）を持ち、違反があれば null である。型の名前は初版の案のまま採り、Domain Model 図は変えていない。#277 の2つの文が下書きの検査と `tree_io decide` を通ることをテストで固めた。計画外の判断は2件（ロックを取らない、「案」を使わない言い換えに入れない）で、Decisions に書いた。
- 2026-11-29 — Story 37.2 のレビュー（バグ・セキュリティの観点、1本）: 重い指摘は無し。直したのは2件（変える文の対は、共に引用する出来事がいちばん多い文と作る。ロックを取らないことをテストで固めた）。残したのは1件で、文の順番だけを入れ替えた下書きは `written` に入るが、文の変化はどれも空になる（`kept` だけ）。順番の扱いは ADR-0075 が決めていない（#279）。37.3 は、`written` に在って文の変化が空の論点を「文は変わらない」と扱う。
- 2026-11-29 — 人間が Domain Model 図の変更を承認した（`DraftCheck` に `root_revision` を足す。37.2 の出力と同じ鍵）。
- 2026-11-29 — Story 37.3 completed: Step T3 の2回目の問いに、`tree_io answer --dry-run` の `statement_changes` から取った答えの下書きの並び（足す・変える・外す、変えない文の数、初めての答え）を入れ、締めの問いを「この文で、答えを書いてよいですか」にした。下に論点を持たない論点の文も並べる。直しは同じ命令で検査し、「直した所」だけを並べ直す。検査を通ったファイルをそのまま `tree_io answer` に渡す。Step T5 は書いた答えを出し、前と後を並べ直さない。計画外の判断は2件で、Decisions に書いた（見立ての文も根拠の行の番号で検査する、分析者が直した文は「弱める」と同じに扱う）。`theme-answers.md` は 400 行ちょうどで、37.4 が足す前に分け方を決める必要がある。
- 2026-11-29 — Story 37.3 のレビュー（バグ・セキュリティの観点、1本）: 重い指摘は無し。直したのは5件（Step T4 から戻って書き直す答えも、検査して「直した所」で見せてから書く。直した文の対は前に並べた行を置き換える。`first_answer` は `true` のときだけ「初めての答え」。直しの検査で除いた文も「直した所」で言う。文が1つも残らない論点には答えを送らない）。テストは、書いた後の文が下書きと等しいことまで照らすように強めた。残したのは2件。下書きの検査と書き込みの間に別の書き手が答えを書くと、見せた「前」と実際の前の答えが違いうる（書く文は見せた文と同じ。Decision `the-draft-check-takes-no-write-lock` のまま）。主題を見直した後に同じ文で書き直すだけの回は、聞かずに書く（今と同じ。ADR-0074 の 9 の「書かない」は、この場合を言っていない）。
- 2026-11-29 — 人間が実物の画面と言い回しの一覧を読んだ: 指摘 2 件（今直した 2 件、後の Story で直す 0 件）。直した後の行頭を「足すのをやめる／言い直しをやめる／外すのをやめる」にし、ほかのブロックで出た番号には短い本文を添えた。あわせて人間が決めた: 分析者が言葉で直した文には見立ての印を付ける。合わなくなった前の回の答えは、下書きの前の `tree_check` で見つけて同じ回に書く（Decision `story-37-3-the-tree-is-checked-before-the-drafts`。37.3 が残した穴はこれで塞いだ）。
- 2026-11-29 — `theme-answers.md` が上限の 400 行に達したので、`Send the answers` と Step T4 を `references/theme-write.md`（81 行）に分けた（PM の決定。37.1 の Decision と同じく、書く所で切る）。手順の文は変えていない。`theme-answers.md` は 331 行、`theme-reflection.md` は 368 行。
- 2026-11-29 — Story 37.4 completed: US-2 の手順の多くは 37.3 で入っていたので、残りを入れた。見立ての文が下書きの検査に通らないときは、問いを出す前に分析者に聞く。見立てを言い直すか根拠の番号を変えたら、検査し直す。言い過ぎに見える文は、分析者が選ぶまで下書きでは変えない。弱める・落とすを選んだ文は「直した所」で書く前に見せ、Step T5 は同じ理由を言うだけにした（Epic 36 の「書いた後の Step T5 で確かめる」をやめた。ADR-0074 の 7）。推奨をそのまま受けるなら止まるのは2回だと手順に書いた。`skills/analysis-auto/SKILL.md` の巡回の item 8 は、読んで今の手順と合っていたので文を変えず、構造テストだけ足した。計画外の判断は無い。
- 2026-11-29 — 37.3 の直しと Story 37.4 のレビュー（バグ・セキュリティの観点、1本）: 重い指摘は無し。直したのは6件（下書きの前の `tree_check` を、分析を全部止めた回が Step T2〜T5 を飛ばす判断より前に置く。「止まるのは2回」は見立てが検査に通るときだと書く。見立てが検査に通らないときは、勧める結果と勧めない結果を添えて聞く。前に見せた文についての行は、その行を置き換える。直しの検査で除いた文は「書かない文」にだけ出す。最後の1文は落としたと言わない、の主語をはっきりさせた）。テストは、報告された文だけを直した下書きで回が1つしか増えないことと、下書きに入れなければ書いた後の検査に残ることを、合成の論点ツリーで確かめる形に強めた。残したのは1件。下書きの間に記録が変わったときと、直せずに残った論点を Step T4 が書き直すときは、回がもう1つ増える（Decision `story-37-3-the-tree-is-checked-before-the-drafts` の Consequences。人間が Step T4 を残すと決めた範囲）。
- 2026-11-29 — Story 37.5 completed: `direction: contradicts` の分析結果を引く種類を、論点の答えへの向きで決めるようにした（ADR-0076、#314）。Step T2 の決まりは「論点に関わる結果は必ず引く。答えに逆らう結果は注意すべきことで、答えを支える結果はこれまでわかっていることで引いてよい」になり、「残す文を変えてよい場合」から「`contradicts` を注意すべきことの外で引いている」を外した。注意すべきこと以外で引く文は、下書きの並びで「（分析設計の検証仮説には逆らう結果。この論点の答えは支える）」と終える（主題のブロックでは「主題の答えは支える」）。Step T3 の2か所（一覧を作る前の決まり、確かめていない結果を引かない決まりの例外）も同じ言い方に揃えた。計画外の判断は無い。
- 2026-11-29 — Story 37.5 のレビュー（バグ・セキュリティの観点、1本）: 重い指摘は無し。直したのは5件（添える言葉は「これまでわかっていること」の文にだけ「答えは支える」を付け、「まだ決められないこと」の文は短い形にする。主題のブロックの形を書き出す。添える行を、足す行と変えるの「後」の行に決める。確かめる前に引く下の結果は、← の後に短い本文で言う。記録の `direction` は Step T1 で読んだ journal から取ると書く）。テストは、古い決まりの言い方が戻ると落ちるように強めた。計画外の判断は1件で、Decisions に書いた（`story-37-5-an-open-statement-takes-the-short-note`）。残したのは1件。確かめる前でも下書きに入る `contradicts` の結果が、上の論点の「これまでわかっていること」に入れるようになった（ADR-0076 の 2 が例外を残すと決めたとおり。守りは下書きの並びの言葉と、分析者が読んで気づくことである）。
- 2026-11-29 — Epic のゲートで直した（F5）: 違反の直し方の表、1回直してだめなら除く決まり、見立ての文が違反したときの聞き方を、`theme-write.md` から `theme-answers.md` の **The draft** の下（**A violation**）へ移した。最初に違反に出会うのは下書きの検査なので、境界を「検査する所／書く所」にした。移した文は変えていない。
- 2026-11-29 — Epic のゲートで直した（F2）: 見立ての文が違反したときの「Send what the analyst says」は、下書きの検査の道から読むと `tree_io answer` を回すと読めた。言い直しは印ごと下書きに入れて `--dry-run` に通し直し、聞くことは問いを終わらせず、何も書かないと書いた。
- 2026-11-29 — Epic のゲートで直した（F1）: 変える文の対（`tree_changes.statement_change`）が、新しい文の順に依っていた。出来事を共にする全部の組を、共にする数の多い順（同数なら書いた順）に並べ、両側が空いている組から対にする。
- 2026-11-29 — Epic のゲートで直した（F7）: 本文が同じ対（種類だけ、見立ての印だけ、引用の順だけが変わる）は、文を1回だけ書いて、何が変わるかを行で言う。引用の順は `tree_io answer` と同じく別の文として比べるので、コードは変えず、並べ方で「（根拠の並び順だけが変わる）」と言う。
- 2026-11-29 — Epic のゲートで直した（F4）: 下書きの前の `tree_check`（Step T1 の 4）が報告した論点に、引用できる出来事が無いときの扱いを書いた（その論点は残し、Step T5 の Stale answers に違反と一緒に出し、答えはどこにも出さない。Step T4 と同じ）。
- 2026-11-29 — Epic のゲートで直した（F3）: 構造テストが節を読む先を、本文の長さではなく、移した部分の表（`MOVED`）で決める。指す節を候補から外し、残りが1つであることを確かめる。指す節は6行以下で、code block を持たない（本体を指す節に貼り戻すと、テストが落ちる）。
- 2026-11-29 — Epic のゲートで直した（F6）: `tree_io.answer` は `RoundCheck` を返し、`DraftCheck` は `statement_changes` を足すだけにした。候補の論点ツリーを作る所を `_candidate` に切り出し、`changes --with-answers` も同じ関数を通るようにした。出力の鍵と値は変えていない。
- 2026-11-29 — Epic のゲートで直した（F8）: `check_draft` は、文の変化の無い論点（文の順番だけの入れ替えと、主題を見直した後の書き直し）を `statement_changes` に入れない。手順の「`kept` だけの論点は並べない」「どの論点も `kept` だけなら聞かない」は、「`statement_changes` が空」で言い直した（ADR-0072。ADR-0075 の Decision に 10 を足した）。それを固定していた構造テストは、`tests/tree_io/test_answer_dry_run.py` の unit test に置き換えた。`written` は変えていない。
- 2026-11-29 — 人間がゲートで決めた: US-1 AC 4 の文は変えず、但し書きも足さない（Step T4 から書き直すと回がもう1つ増える例外は、Decision `story-37-3-the-tree-is-checked-before-the-drafts` に書いたまま）。
- 2026-11-29 — 人間がゲートで、ADR-0076 の 2 の結果を知ったうえで通した: 分析者が確かめる前でも下書きに入る `contradicts` の結果は、上の論点の「これまでわかっていること」でも引ける。守りは、下書きの並びに添える言葉と、分析者が下書きを読むことである。
- 2026-11-29 — 人間がゲートで決めた: 対話エージェントに手順を通しで読ませるのは、Epic PR の前に合成の論点ツリーで1回と、実データで使う段で1回である。
- 2026-11-29 — Epic のゲートで直した（F9）: 変える文の対は、共に引用する出来事が同じ数なら、本文が同じ文どうしを先に対にする。同点を位置だけで決めていたので、見立ての印を付けて順を入れ替えた2文の対が交差していた。対は多い組から1つずつ決め、全体の数を最大にする割り振りはしないことを、docstring と用語集に書いた。
- 2026-11-29 — Epic のゲートで直した（F10）: 変える文の対（`Reworded`）に、何が変わるかの値 `changed` を足した（本文、種類、見立ての印が付く・外れる、引用する出来事、引用の順）。手順は前と後を自分で比べず、この値を言葉に写す（ADR-0072。ADR-0075 の Decision に 11 を足した）。本文が同じで引用する出来事だけが変わる文の言葉（を足す、を外す）も決めた。鍵の名前は用語集の「食い違い」（`differs`）とぶつからないように `changed` にした。Domain Model 図の `Reworded` に `changed` を足した（人間の承認が要る。PM が知らせる）。
- 2026-11-29 — Epic のゲートで直した（F11）: 構造テストが節を読むとき、移した部分の表（`MOVED`）の参照ファイルがその見出しを持つことを確かめる。前は、参照ファイルの見出しが改名されると、テストは移した本文の代わりに、元のファイルに残した指す文を黙って読んでいた。
- 2026-11-29 — 手順を書いていない対話エージェントに、合成の論点ツリーで手順を通しで読ませた（G4）。答えを書いたのは1回で、振り返りの回は1つ増えた。エージェントが推測した 12 か所のうち、この Epic が足した下書きの並びに関わる3か所を直した（F12）。残りの9か所は #336 に起票した。
- 2026-11-29 — Epic のゲートで直した（F12）: 主題で勧めた結果のうち、見立てを支える結果は見立ての文の引用に入れ、見立ての限りや残る問いになる結果は別の文にすると書いた。主題以外のブロックの「勧めなかった」行の形を雛形に足した。変える文が自分の分析の新しい結果を新しく引くときは「← この論点の分析の新しい結果を足す」と書く。
- 2026-11-29 — 人間が Domain Model 図の変更を承認した（`Reworded` に `changed` を足す。F10。出力の鍵を増やすだけ）。
- 2026-11-29 — 実データで使う段の findings 7 を受けて、人間が Story 37.6 で直すと決めた（#337）。まとめて任せた巡回を1つの論点で区切ると、巡回は全体が区切られている（ADR-0061 の 3）が、手順・画面・`position` がそう言っていなかった。
- 2026-11-29 — Story 37.6 completed: 区切る決定が止めたほかの論点（前の決定が一緒に指した論点）を `QuestionTree.closed_with` で導く。`tree_io position` は `closed_with_node_ids` で返し、論点ツリーの HTML（次に調べる論点の欄と、一緒に区切った論点のカード）、レポート、Step T7 の案内は同じ規則の値から言う。Step T7 は区切るときに論点を複数聞かず、`with_node_ids` を付けて送らない。ADR-0061 とモデルの検査は変えていない。計画外の判断は無い。Domain Model 図は変えていない（図は `QuestionTree` の項目だけを持ち、メソッドを持たない）。
- 2026-11-29 — Story 37.6 のレビュー（バグ・セキュリティの観点、1本）: 重い指摘は無し。直したのは5件（区切る決定が名指す論点は `tree_io position` の `node_id` と決め、エージェントに選ばせない。区切った後に `position` を取り直すと書く。区切るをもう一度言っても、最初に区切った巡回の論点を返す。木に無い決定を渡すと誤りにする。`/analysis-framing` の 4d は、区切った後に一緒に止まった論点も見せ、区切った論点へ戻るのは「深める」だと書く）。残したのは1件。区切った後、一緒に止まった論点だけに分析設計を作っても、巡回の現在地は `closed` のままである（前からの振る舞い。再開は `/analysis-framing` の決定を通る）。
- 2026-11-29 — 実データで使ってみた（ib-notebook のテーマの振り返り、4回目を巻き戻してやり直した）: findings 7 件。Epic で直した 4 件（1・2・6 を F13〜F15 で、7 を Story 37.6 で）、issue にした 2 件（#338、#339）、直さない 1 件。
- 2026-11-29 — 実データの findings を直した（F13）: 雛形の中の、分析者が読む文（雛形の囲み、「」、引用符の中）は書いてあるとおりに出し、会話や CLAUDE.md の口調に言い換えない。`analysis-reflection` の Language Rules に書き、テーマの振り返りの冒頭から指した。
- 2026-11-29 — 実データの findings を直した（F14）: 見立ての問いの前に、主題の答えを書き直す所であること、並べるもの、見立てが主題の答えの1文になることを3行で言う。主題の答えがまだ無い回の形も決めた。
- 2026-11-29 — 実データの findings を直した（F15）: Step T5 は、書く前に下書きを見せた論点も、書いた答えの文を全部出す。文の数や「確認した下書きのまま」にたたまない（US-1 AC 5）。
- 2026-11-29 — Story 37.6 と F13〜F15 の差分のレビュー（バグの観点）: 重い指摘も中くらいの指摘も無し。手順の文の3件を直した（F16）。`/analysis-framing` の 4d は、深めるの判定を「最新の決定が指すどれかの論点か、その下」と言い、決定を書かずに進むのは最新の決定が指す論点（`node_ids`）と同じときだけで、区切った後に一緒に止まった論点は含まないと書いた。Step T7 は、種類・論点・理由をエージェントが選ばない決まりに、区切るの論点だけは分析者に聞かず `tree_io position` が返すと例外を書いた。残したのは1件。区切った巡回の1つを再開してもう一度区切ると、一緒に止まった論点のカードは2回目の理由を出す（実害は小さい）。
- 2026-11-29 — 人間が言い回しの一覧（37 件。実物の問いを読んだ後に足した 20〜37 を含む）を読んだ: 指摘 0 件。
- 2026-11-29 — 実データで使う段の後片付け: 試行のワークツリーとブランチを消し、epic の版の plugin を外して、試した側の設定を元に戻した（人間の決定）。
