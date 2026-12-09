# Epic 39: 任せた判断で、分析者が席を外しても巡回が止まらない

<!-- 初版。人間が承認した（2026-12-07）。 -->

## Background

本書がこの Epic の要求と背景の正本（[FLOW-0001](../adr/flow/0001-designdoc-owns-requirements.md)）。
Epic issue（[#390](https://github.com/etoyama/insight-blueprint-skills/issues/390)）には要約と本書へのリンクだけを置く。

- 解く課題: 分析者は `/analysis-auto` に論点をまとめて任せ、席を外したい。今は、判断を任せると言っても巡回が KEEP ゲートで止まり、
  分析者の返事を待つ。実テーマ（分析設計11本、v0.25.0）では、全体の約7時間20分のうち、対話エージェントが動いていたのは約107分で、
  返事を待っていたのは約335分だった（[#384](https://github.com/etoyama/insight-blueprint-skills/issues/384)）。
  - 課題1: 分析者が判断を任せても、どの判断まで任されたかを手順が持たない。対話エージェントは分析の終え方が任された判断に入るかを決められず、
    止まって返事を68分待った。手順は、分析者が答えていない答えで分析設計を終えないと定め（`handover.md` の endings）、
    分析者の代わりに選ばないと定める（[ADR-0071](../adr/0071-a-difference-is-shown-before-reading-and-the-review-of-a-result-is-narrowed.md)）。
  - 課題2: 任された判断を見分ける印が無い。対話エージェントが任されて答えた終え方は、分析ノートとレポートで、分析者が答えたものと区別がつかない。
  - 課題3: 任された判断の理由を残す形と場所が無い。実テーマでは、最初の4件は decision-analysis の形でチャットに残り、
    その後は束ごとの短い表になった。チャットにだけ残ると、分析者は後からたどれない。
  - 課題4: 任された判断を、対話エージェントのほかに誰も確かめない。分析者は戻ってから全部を読み直すことになり、任せた意味が薄れる
    （[#251](https://github.com/etoyama/insight-blueprint-skills/issues/251)）。
- PRD の要件: [docs/PRD.md](../PRD.md) のコアバリュー「journal / reflection」「論点ツリー」と、
  非機能要件「分析者に届く数と結論は、記録に書いてあるものに限る」。
- 既存手段が不十分な理由:
  - [ADR-0005](../adr/0005-selective-autonomous-chaining.md) は、KEEP ゲートを「分析者が判断する所」と決めた。
    分析者が判断を任せる場合を考えていない。
  - [Epic 35](epic-35-hand-over-questions.md) は、まとめて任せた後に止まる回数を、分析設計ごとから回ごとに減らした。
    回の中の KEEP ゲート（終え方、テーマの振り返り、次の決定）は、分析者が席にいる前提のままである。
  - 機械で確かめるもののうち、検証 hook、判定の線、ツリーの検査は、通ったときに分析者を止めない。
    結果のレビューは分析者が受けるかを決める任意の段で、任された判断を確かめる段は無い。

### 起票の経緯

親の issue は #384 で、向きが同じ #251 をあわせた。[#250](https://github.com/etoyama/insight-blueprint-skills/issues/250) の前半は Epic 35 で済み、
残り（次に調べる論点の候補、前の結果を入力に使う分析）は次の Epic に委ねる。

## User Stories

AC の正本はここ。AC は守りたい規則で書く（FLOW-0013）。

### US-1: 分析者が、任せる範囲を1回で決められる

分析者として、席を外す前に、どの判断を任せるかを1回で決めたい。席にいない間に、任せていない判断で止まらないようにするためである。

- [x] AC 1: 分析者が判断を任せると言ったら、対話エージェントは巡回を進める前に、任せる範囲を1回で聞く。
  選べる判断は任せる前の確認、分析の終え方、主題への答えの強さ、次に調べる論点の4つである。
- [x] AC 2: 任せる範囲は、どこで任せるのを終えるか（例: 主題への答えを出すまで、回の数）を持つ。終わったら巡回は分析者の判断で止まる。
- [x] AC 3: 任せる範囲は記録に残り、巡回の現在地が読む。チャットの言葉だけでは任せたことにならない。
- [x] AC 4: 分析者はいつでも任せるのをやめられる。やめた後の判断は今までどおり分析者に聞く。

### US-2: 任せた範囲の中では、巡回が分析者を待たない

分析者として、任せた判断では止まらずに、任せていない判断と任せられない判断だけで止まってほしい。

- [x] AC 1: 任せた判断の KEEP ゲートでは、対話エージェントが分析者の代わりに答え、巡回を続ける。
- [x] AC 2: 任せられない判断は任せる範囲に関わらず止まる。外へ送ること（ADR-0016）、premortem の `HARD_BLOCK` と `HIGH`、
  宣言したデータソースの外への通信と allowlist 外のパッケージ、データソースの登録、論点を区切ること、主題そのものを見直すこと、
  分析者への確認（任せる前に読んだ内容を変えないと進めないこと、ADR-0064）である。
- [x] AC 3: 任せられない判断で止まっている間も、ほかの分析は止まらない（ADR-0064 と同じ）。
- [x] AC 4: 任せる前の確認を任されたときは、分析設計を書いていないエージェントが、任せる分析設計を並べてレビューしてから任せる。
  分母・粒度・主指標に触れる指摘が出た分析設計は任せずに実行前のまま残し、ほかの分析設計は任せる（人間が選んだ、2026-12-06）。
  残した分析設計がある回は終わらず、次の回へは進まない。対話エージェントは任せる範囲を聞くときにこのことを言う（人間が選んだ、2026-12-07）。

### US-3: 任せた判断が、分析者の判断と見分けられる

分析者として、戻ったときや顧客に渡す前に、どれを自分が決め、どれをエージェントが任されて決めたかを見分けたい。

- [x] AC 1: 任されて答えた判断は記録に印を持つ。印は専用の命令だけが書き、手で足す・消す・書き換えることは検証 hook が止める
  （ADR-0064、ADR-0067 と同じ仕組み）。
- [x] AC 2: 分析ノート、論点ツリーの HTML、レポートは印を読み、任されて決めた判断だと分かる言葉で出す。出すかはコードが印で決める。
  言葉は記録が最初に出る所に出し、顧客に渡るレポートでは Appendix にだけ出す（人間が見本を読んで決めた、2026-12-09）。
- [x] AC 3: 任されて選んだ強さの文は、分析者が選んだ強さの文と見分けられる。
  任されても「言える」まで選べる（人間が選んだ、2026-12-06）。
- [x] AC 4: 任されて「言える」を選んだ文は、外へ送る前の KEEP ゲート（ADR-0016）で、分析者が読む一覧の先頭に出る。

### US-4: 任せた判断の理由を、後からたどれる

分析者として、任せた判断がなぜそうなったかを、チャットを読み返さずにたどりたい。

- [x] AC 1: 任されて答えた判断は課題、比べた案、決め手を記録に持つ。理由の無い判断は書けない。
- [x] AC 2: 同じ回で同じ形の判断が続くときは、束ごとに1つの理由にまとめられる。束の中の判断はそれぞれ束の理由を指す。
- [x] AC 3: 理由が引く数は、記録にあるものに限る（ツリーの検査と同じ規則）。

### US-5: 任せた判断を別のエージェントが確かめ、通らなかったものだけが分析者に届く

分析者として、戻ったときに全部を読み直さず、確かめが通らなかった判断だけを読みたい（#251）。

- [x] AC 1: 任されて終え方に答える分析には、答える前に、結果のレビューを、その分析を書いていないエージェントが回す。
  分母・粒度・主指標に触れる指摘が出た分析は、終え方に答えず、任されて「まだ使わない」にする。理由には指摘を書く。
  巡回は止まらず、その結果は戻った分析者が決めるまで主題の答えの根拠にならない（人間が選んだ、2026-12-06）。
- [x] AC 2: 任されて書く主題の答えの下書きは、書いていないエージェントが読み、穴を探す（同じ証拠から別の読み方ができないか、
  文が引用した証拠の範囲を超えていないか）。穴が無ければ「見つからなかった」と残す。
- [x] AC 3: 確かめが通った判断は、戻ったときの画面でたたんで出る（AC 4 を除く）。通らなかった判断だけが上に出る。
- [x] AC 4: 任されて任せた分析設計は、戻ったときの画面で、点検を通ったものも先頭に出る（分母・粒度を分析者が読んでいないため）。

## Stories

Story issue とユーザーストーリーの対応。同じファイルを触る Story は同じ波に置かない。

| Story issue | 波 | User Story | 扱う AC | 前提 |
|---|---|---|---|---|
| #391 39.1 任せる範囲を聞いて、テーマの任せた記録に残す | 1 | US-1 | AC 1〜4 | — |
| #392 39.2 任された判断と理由を記録し、各記録に印を付ける | 2 | US-3、US-4 | US-3 AC 1、US-4 AC 1〜3 | #391 |
| #393 39.3 任せた範囲で巡回が分析者を待たない | 3 | US-2 | AC 1〜3 | #392 |
| #394 39.4 任された判断の印を、画面・分析ノート・レポートに出す | 3 | US-3 | AC 2〜4 | #392 |
| #395 39.5 任せる前の分析設計と結果を、書いていないエージェントがレビューする | 4 | US-2、US-5 | US-2 AC 4、US-5 AC 1 | #393 |
| #396 39.6 答えの下書きの穴探しと、戻ったときに通った判断をたたむ | 4 | US-5 | AC 2〜4 | #393、#394 |

#394 は画面を初めて変える Story なので、その後に人間が実物の画面と言い回しの一覧を読む（FLOW-0019）。#396 はその後に始める。

## Ubiquitous Language

- 追加: 任せる範囲、任せられない判断、任せた記録、任された判断、判断の理由、判断の確かめ（コード上の名前は Story 39.1・39.2 で入れる）
- Story 39.1 で入れたコード上の名前: 任せる範囲（`DelegationScope`、`DelegatedGate`、`tree_io delegate`、`tree_io end-delegation`）、任せた記録（`Delegation`、`{theme_id}_delegation.yaml`）
- Story 39.2 で入れたコード上の名前: 任された判断（`DelegatedJudgment`、`tree_io judge`）、判断の理由（`JudgmentReason`）、任された判断の印（`delegated`、`design_io conclude-delegated`）
- Story 39.3 で変えた語: 任せられない判断（止まっている間もほかの分析は止まらない）、KEEP ゲート（任されたゲートでは止まらない）
- Story 39.1 で足した分析者に見せる言葉: 任せる判断を聞く問い、任せる判断を記録した後の文、任せる判断が終わったときの文、任せるのをやめた後の文
- Story 39.4 で足した分析者に見せる言葉: 任されて決めた印、任されて決めたことの節、外へ送る前の、任されて「言える」と決めた文の行
- Story 39.6 で変えた語: 判断の確かめ（答えの下書きの穴探し `hole_hunt`、`held`、`read_first`。分析者に見せる言葉として、確かめの列と、先に並べる段落・たたむ見出しを足した）

## Scope

案 B（人間が選んだ、2026-12-06）。

- Epic 範囲内: #384（任せる範囲、印、理由、任せられないもの）、#251 のうち、エージェントが回す結果のレビューと、答えの下書きの穴探し。
  触る所の整理として #331（手順の文を変えるので構造テストを直す）、design_io の分割、#254（レビューの結果を読む）、
  強さを選ぶ画面に触るなら #363 と #365。
- Epic 範囲外:
  - #250 の残り（次に調べる論点の候補、前の結果を入力に使う分析）。次の Epic に委ねる。
  - #385（データ基盤の外の資料を引用する）。journal の出来事の種類を足すので、別の Epic にする。
  - #236（どの分析が同じデータを使っているか）。#251 の表にあるが、任された判断を確かめる段ではない。
  - セッションをまたぐ実行（Epic 35 と同じ）。

## Decisions

### Cross-epic decisions (links to ADR)

- [ADR-0085](../adr/0085-the-agent-answers-the-gates-the-analyst-delegated.md): 分析者が任せた範囲の KEEP ゲートでは、対話エージェントが答えて巡回を続ける。任せられない判断の線を引く。
- [ADR-0086](../adr/0086-delegation-and-reasons-are-kept-in-one-file-per-theme.md): 任せた範囲と任された判断の理由は、テーマに1つの任せた記録に置き、各記録は理由の id を指す印だけを持つ。
- [ADR-0087](../adr/0087-a-delegated-agent-may-choose-stated.md): 任されたエージェントは強さを「言える」まで選べる。外へ送る前に先頭に出す。
- [ADR-0088](../adr/0088-the-check-before-handing-over-is-delegated-after-a-review.md): 任せる前の確認は、書いていないエージェントのレビューを通して任せられる。指摘が出た分析設計は残す。
- [ADR-0089](../adr/0089-a-delegated-analysis-with-a-flagged-result-is-not-used-yet.md): 任された分析で結果のレビューが分母・粒度・主指標に触れたら、任されて「まだ使わない」にする。

### Decision: the-record-holds-every-scope

- What: 任せた記録（`Delegation`）は、任せる範囲（`DelegationScope`）を1つ以上、始めた順に持つ。効くのは最後の1つだけである。
  `tree_io delegate` は、終わっていない範囲があれば同じ時刻で終わらせてから、新しい範囲を足す。
  初版の図は `Delegation` が範囲を1つだけ持つ形だったので、図を直した（人間の承認: Story Timeline）。
- Why: 分析者は、やめた後や終わりの条件に着いた後に、同じテーマでもう一度任せる。範囲が1つだと、任せ直すときに前の範囲を書き換えることになり、
  ADR-0086 の「追記だけ」に反する。前の範囲で任された判断（Story 39.2）が、今の範囲に入らないゲートを持つことにもなる。
- Criteria: 追記だけで任せ直せる（ADR-0086 1）。任された判断が、任されたときの範囲に入る（Domain Model の不変条件）。決め手は前者。
- Affected modules: `models/delegation.py`、`skills/_shared/delegation_io.py`
- Alternatives considered: 範囲を1つだけ持ち、任せ直すと書き換える（追記だけにならず、いつ何を任せていたかが消える）。
  テーマに任せるのは1回だけにする（複数日のテーマで、2日目に任せられない）。
- Consequences: Story 39.2 は、任された判断がどの範囲で書かれたかを、範囲の並びから決められる。任された判断を範囲の下に置くか、
  記録の直下に置くかは 39.2 で決める。

### Decision: the-end-of-a-scope-is-derived-and-leans-toward-asking

- What: 終わりの条件は3つ（ADR-0085 2）で、`until.kind` で分ける。着いたかは保存せず、`tree_io position` が読むたびに導く。
  - `rounds`: 範囲を始めた後に書いた論点ツリーの決定が、その数に達したら終わる（1つの決定が1回を閉じる）。
  - `subject_answered`: 範囲を始めた後に書いた主題の答えに、「まだ決められないこと」（`undetermined`）の文が無ければ終わる。
  - `time`: その時刻（時差つき）になったら終わる。
  - 時刻を持たない決定と答え、時差の無い時刻を持つ決定と答え（手で書いた論点ツリー）は、範囲を始めた後のものとして数える。
  - 回の数は整数だけを受ける（`true` や `"2"` は断る）。
  - 最初の決定の無いテーマと、書く時点でもう着いている終わりの条件は、`delegate` が断る。
- Why: 着いたかを保存すると、決定や答えを書く命令の全部が任せた記録も書くことになる。導けば、任せた記録を書くのは2つの命令だけで済む。
  迷う場合を「終わった」に倒すのは、任せていない判断にエージェントが答えるより、分析者に1回多く聞くほうが害が小さいからである。
- Criteria: 終わったら巡回は分析者の判断で止まる（US-1 AC 2）。任せた記録を書く所が少ない（ADR-0086 M2）。決め手は前者。
- Affected modules: `models/delegation.py`、`skills/_shared/tree_delegation.py`
- Alternatives considered: 始めた時点の決定の数を範囲に覚える（時刻の無い決定でも数えられるが、導ける値を保存する）。
  「主題への答えを出すまで」を、主題の答えを1回書くまでと読む（回の数1と同じになり、選ぶ意味が無い）。
- Consequences: 手で書いた、時刻の無い決定を持つ論点ツリーでは、`rounds` の範囲がすぐ終わる。`tree_io` が書いた決定は必ず時刻を持つ。
  最初の決定の前（主題と最初の論点を決める所）では任せられない。そこにあるゲートは、どれも任せられない判断である。

### Decision: every-hand-write-of-the-record-is-refused

- What: 検証 hook は、`.insight/themes/*_delegation.yaml` への Write/Edit/MultiEdit を、中身を読まずに全部止める（計算の点検の記録と同じ、ADR-0070 6）。
  巡回の現在地は、`delegation` に `state`（`none`・`active`・`stopped`・`finished`）、いま効いている `gates`、`until` を返す。
  `gates` は `active` のときだけ中身を持つ。2つの命令も同じ形を返す。
- Why: ファイルの中身からは、その範囲を分析者が選んだのか、エージェントが書いたのかを見分けられない。形が正しくても通せない。
  手順の文が「効いているか」を自分で組み立てないように、効いている判断だけを `gates` に出す。
- Criteria: チャットの言葉だけでは任せたことにならない（US-1 AC 3）。文がコードの出力に無い条件で出し分けない（ADR-0072）。
- Affected modules: `hooks/validate-design.py`、`src/insight_blueprint/validate.py`、`skills/_shared/tree_read.py`
- Alternatives considered: 形とテーマだけを確かめて通す（この回の案と同じ。エージェントが範囲を広げる手書きを通す）。
- Consequences: hook の matcher は `Write|Edit|MultiEdit` なので、Bash からの書き込みは止まらない（既存の穴と同じ）。
  `tree_io delegate` も、分析者が本当に任せると言ったかを確かめられない。どちらも手順の文（`references/delegation.md`）だけが守る（Epic のゲートのレビュー L3）。
  2つの命令は、書く前に記録を読み直し、読めない記録を書かない。時計が戻っても、範囲は始めた時刻より前に終わらない。
  それでも読めなくなった任せた記録は、命令では直せない（命令は先に記録を読む）。人間がファイルを消して直す。
  終わりの条件に着いた範囲は `finished` のまま残り、`end-delegation` はその範囲に何も書かない。分析者がやめた範囲と見分けるためである。
  対話エージェントは、着いたことを分析者に1回だけ伝える。伝えたかは記録に持たない（実データの試行の finding 11 で、`end-delegation` で終わらせて伝えたかを記録する形をやめた）。

### Decision: a-judgment-lives-under-the-scope-it-was-made-in

- What: 任された判断（`DelegatedJudgment`）は、書かれたときの任せる範囲（`DelegationScope.judgments`）の下に置く。
  `Delegation.judgments()` が全部の範囲の判断を書いた順に返す。判断の id は `{theme_id}-J{nn}` で、記録の全体で重ならない。
  判断を持たない範囲は、Story 39.1 が書いた形のまま保存する（`judgments` の項目を書かない）。
  初版の図は判断を `Delegation` の直下に置いていたので、図を直した（人間の承認: Story Timeline）。
- Why: 不変条件「任された判断は、任せた範囲に入るゲートだけ」を、書くときだけでなく記録を読むたびに型が確かめるためである。
  直下に並べると、どの範囲の判断かを時刻から引き当てることになり、時計が戻った記録で外れうる。
- Criteria: 判断がどの範囲で書かれたかが記録から決まる（Domain Model の不変条件）。読むたびに型が確かめる。一覧を読む側の手間。決め手は2つ目。
- Affected modules: `models/delegation.py`、`skills/_shared/delegation_io.py`
- Alternatives considered: `Delegation` の直下に並べ、範囲は `created_at` から導く（上の Why のとおり）。
- Consequences: 「やめた後は判断を足せない」は型では守れない。`tree_io judge` が、最後の範囲が効いているとき（`active`）だけ書く。
  判断の確かめ（`JudgmentCheck`、`checks`）は Story 39.5 で入れる。この Story の型は持たない。

### Decision: not-used-yet-is-a-judgment-of-endings

- What: 任されて「まだ使わない」にする判断（ADR-0089）は、ゲート `endings` の判断として書く。`DelegatedGate` に値を足さない。
  判断が何に行き着いたかは、印の付いた出来事から読む。任された結論は `conclude` の出来事で、任された「まだ使わない」は「まだ使わない理由」の出来事である。
  判断の対象（`targets`）はゲートごとに次のものを指し、`tree_io judge` が論点ツリーと照らす。

  | ゲート | 対象 | 印が付く記録 |
  |---|---|---|
  | `handover_check` | 論点ツリーに結んだ分析設計の id | 無い（Story 39.5 が判断そのものを読む） |
  | `endings` | 論点ツリーに結んだ分析設計の id | その分析設計の `conclude` か「まだ使わない理由」の出来事 |
  | `strength` | 確定が書く回の番号（いまの回の次。文字列） | 選んだ案から書いた、主題への答えの文 |
  | `next_question` | 論点ツリーの論点の id | その論点を指す論点ツリーの決定 |

- Why: 「まだ使わない」は、分析者が任せる範囲に選ぶ判断ではなく、分析の終え方を任された対話エージェントが出す答えの1つである。
  enum に足すと、任せる範囲に選べないことの検査が要り、同じことを2か所（判断のゲートと出来事の印）が言う。
- Criteria: 任せる範囲に選べる判断と、判断のゲートが同じ一覧である（39.1 の型）。足す検査の数（YAGNI）。決め手は前者。
- Affected modules: `models/delegation.py`、`skills/_shared/delegation_io.py`、`skills/_shared/design_journal.py`
- Alternatives considered: `DelegatedGate` に `not_used_yet` を足し、範囲に選べないことを検査する。判断に結果の enum を持たせる（出来事の印と重なる）。
- Consequences: 任された結論と任された「まだ使わない」は、結果のある振り返り待ちの分析（`awaiting_reflection`）にだけ書ける。
  分析者が自分で「まだ使わない」にした分析に、任された理由を重ねることはできない（ADR-0089 4。後の理由が読まれるため）。
  束（1つの理由に複数の対象）は、1つの判断が対象を複数持ち、印の付いた記録がそれぞれ同じ判断の id を指す。

### Decision: the-mark-is-the-judgment-id-and-one-door-lets-it-be-written

- What: 印は任された判断の id を `delegated` の名前で持つ。journal の出来事は `metadata.delegated`、答えの文は `AnswerStatement.delegated`、
  論点ツリーの決定は `TreeDecision.delegated` である。
  - 印を書く命令は4つ（`design_io conclude-delegated`、`design_io not-used-yet`、`tree_io confirm`、`tree_io decide`）で、
    どれも書く前に `tree_delegation.require_judgment` を通る。通るのは、任せた記録がその id の判断を持ち、その判断が最後の範囲にあって範囲が効いており、
    ゲートと対象が合うときだけである。
  - journal の印は `JOURNAL_MARKS` の一覧に足した。ADR-0067 の検査（印を持つ出来事は書き込みの前後で同じ）と、`append_journal_event` の拒否が、そのまま効く。
  - 論点ツリーの印は、検証 hook が書き込みの前と後で比べる（`validate.validate_tree`）。印の場所と id の並びが同じでなければ止める。
    新しいファイルは印を持てない。ディスクの論点ツリーが読めないときも比べる。
  - この回の案（`RoundProposal`）は印を持てない。`tree_io answer` に渡す文は、今の答えがその印ごと持つ文をそのまま返すときだけ印を持てる
    （`tree_io get` は印を出し、下書きはそこから始まる）。印なしで同じ文を言い直したときは、その文の印を引き継ぐ。
  - `tree_io confirm` は、選んだ案から書く文の全部に印を付ける。印なしの確定は、書き換える文が印を持っていても印を付けない。残した文は印を保つ。
    見立て（`view`）と文を外す指定（`removed`）は任された確定では受けない。`strength` の判断が選ぶのは文の強さで、答えの文を落とすことは入らない。
  - 任された決定は `close` を受けない（論点を区切ることは任せられない。ADR-0085 5）。一緒に渡す論点（`with_node_ids`）も判断の対象に入っていなければ断る。
  - 1つの判断が1つの分析設計に書く終え方は1つである。同じ判断の印を持つ出来事が journal にあれば、2つ目は断る（論点ツリーの決定と同じ規則）。
  - 1つの `next_question` の判断が書く決定は1つである。一緒に渡す論点は `with_node_ids` に入れる。同じ判断で別の論点に2つ目の決定を書くと、分析者に聞くか新しい判断を書くよう断る（Epic のゲート）。
  - 同じ返事をもう一度送った確定は、その回がもう書いてあれば判断を確かめ直さない。回の答え（印を含む）がこの返事と同じであることは、今までどおり確かめる。
- Why: 印が指す判断が記録に無いと、誰がなぜ決めたかをたどれない。印を書く道を1つの検査に通せば、4つの命令が同じ条件と同じ文で断る。
- Criteria: 印は専用の命令だけが書き、手で足す・消す・書き換えることは hook が止める（US-3 AC 1、ADR-0086 5）。
  印の一覧を1か所に置く（ADR-0067 4）。決め手は前者。
- Affected modules: `models/journal.py`、`models/analysis_stage.py`、`models/tree.py`、`models/proposal.py`、`skills/_shared/tree_delegation.py`、
  `skills/_shared/design_journal.py`、`skills/_shared/tree_io.py`、`skills/_shared/proposal_io.py`、`skills/_shared/tree_proposal.py`、`src/insight_blueprint/validate.py`
- Alternatives considered: 判断と印を1つの命令で書く（束の判断を、分析設計ごとの命令にまたがって書けない）。
  論点ツリーの印を、追記した決定と答えにだけ禁じる（ディスクの論点ツリーが読めないときに、印を足す手書きが通る）。
- Consequences: Bash からの書き込みは hook を通らない（既存の穴と同じ）。
  hook は、印の無い答えを手で追記することを通す。印を持つ文を、印なしで同じ文として追記すると、今の答えからは印が消える（前の回には残る）。
  `tree_io answer` は印を引き継ぐが、hook は引き継ぎを確かめない。塞がない穴として残す。
  印を持つ文は、後の回に残すと印ごと運ばれる。そのため、ツリーの検査は文の印について、判断のゲートが `strength` であることだけを確かめ、対象の回は照らさない。
  hook は印を場所（何番目の論点、何番目の文）で比べる。論点や決定を並べ替えるだけの手書きも止まる。
  ディスクのファイルが YAML として読めないときは、印が無いものとして比べる（スキーマに合わないだけなら読んで比べる）。この穴は塞がない。
  そのため、読めなくなった論点ツリーを手で直す書き込みは、印を落とすものしか通らない（`validate._tree_mark_errors`。Epic のゲートのレビュー L4）。
  `metadata.delegated` は、どの種類の出来事でも印として扱う。別の意味でこの名前を使う出来事は、命令からも手でも書けなくなる。

### Decision: the-reason-of-a-judgment-is-always-checked

- What: 判断の理由（課題、比べた案、決め手）が述べる数は、理由が引用した journal の出来事にあるものに限る（`tree_check.check_reason`）。
  引用の無い理由も検査し、数があれば止める。違反があると `tree_io judge` は何も書かず、違反を返す（exit 3）。
  ツリーの検査（`tree_check --theme`）は、印が指す判断が任せた記録にあること、ゲートが記録の種類に合うこと、
  決定と journal の出来事では対象に入ることも照らす（`tree_check.check_marks`、違反の種類は `unknown-judgment`）。
- Why: US-4 AC 3 は、理由が引く数を記録にあるものに限る。論点ツリーの決定は、引用が無ければ検査しない（ADR-0058）。
  同じ扱いにすると、引用を書かない理由はどんな数も述べられる。
- Criteria: 理由が引く数は記録にあるものに限る（US-4 AC 3）。論点ツリーの決定と同じ規則で読める。決め手は前者。
- Affected modules: `skills/_shared/tree_check.py`、`skills/_shared/delegation_io.py`
- Alternatives considered: 論点ツリーの決定と同じく、引用の無い理由を検査しない（上の Why のとおり）。
- Consequences: 理由に「2つの案」のような数を書くと、引用した出来事にその数が無ければ止まる。論点や分析設計の id と回の番号は数に数えない（ADR-0065）。
  印の違反は書き直しでは直らない。検査は分析者に伝えるよう言う文を返し、テーマの振り返りの手順（`theme-reflection.md`、`theme-write.md`）は
  この種類の違反を書き直さずに分析者へ伝える。任せた記録が読めないと `tree_check --theme` は exit 2 で止まり、答えの検査も走らない
  （記録を人が直すまで。39.1 の Decision と同じ扱い）。検査は、論点に結んだ分析設計の journal を、引用の有無に関わらず読む。
  この違反は `tree_check --theme` だけが出し、
  答えを書く命令、論点ツリーの HTML、レポートは出さない（表示は Story 39.4）。
  検査は結んだ分析設計の journal を全部読むので、journal が1つ壊れていると、任せていないテーマでも `tree_check --theme` は exit 2 で止まる。
  論点ツリーの HTML は前から同じ journal で止まっていた（Epic のゲートのレビュー L5）。

### Decision: design-io-is-split-at-the-journal

- What: `skills/_shared/design_io.py`（860 行）から、journal の読み書き、分析の段階の読み、journal の印を書く命令を
  `skills/_shared/design_journal.py` に分けた。`design_io` は分析設計の読み書き、状態の移動、レビューの束、命令の入口を持つ。
  依存は `design_io` → `design_journal` → `design_files` の一方向である。読む側は移った先から直接 import する（#389 と同じ流儀）。
  分析設計の id からテーマを読む関数（`theme_of`、`design_number`）は `design_files` に下ろした。
- Why: 任された判断の印を書く命令を journal の側に足すと、`design_io` が 900 行を超える。印を書く命令は journal と段階の読みに依る。
- Criteria: 振る舞いを変えない。循環を作らない。決め手は後者（レビューの束は状態を動かすので、`design_io` に残した）。
- Affected modules: `skills/_shared/design_io.py`、`skills/_shared/design_journal.py`、`skills/_shared/design_files.py`
- Alternatives considered: レビューの束も分ける（命令の入口が `design_io` にあるので、遅延 import か層がもう1つ要る）。
- Consequences: `design_journal` は、任せた記録を読む関数を、印を書く命令の中でだけ import する。`tree_io.py` は分けていない（今 900 行前後）。
  Epic のゲートで、この遅延 import をやめた。遅延 import は `design_journal` → `tree_delegation` → `design_io` → `design_journal` の循環を隠していた。
  終え方の印の検査（`require_endings_judgment`、`require_conclusion_mark`）は `tree_delegation` に移し、`design_io` が `design_journal` の書き手に `require_mark` として渡す。
  書き手は段階を確かめた後、書く前に同じロックの中でそれを呼ぶ（断る順と文は変わらない）。論点ツリーのファイルを読む関数は `tree_files` に下ろした。
  依存は `design_io` → `tree_delegation` → `design_journal`・`tree_files` → `design_files` の一方向である。

### Decision: a-delegated-gate-is-answered-by-judge-then-the-mark

- What: 任されたゲートでは、対話エージェントは分析者に聞かず、`tree_io judge` で判断と理由を先に書き、返った id を印の命令に `delegated` で渡して、巡回を続ける。
  手順の正本は `skills/analysis-auto/references/delegation.md` の *Answering a delegated gate*。ゲートごとの答え方は次のとおり。
  - `endings`: `ask_first` の分析ごとに、結論で終える（`design_io conclude-delegated` → 終わりの状態へ移す）、計算し直させる（印は書かない。まとめて任せた回だけ）、
    「まだ使わない」にする（`design_io not-used-yet`）の3つだけを選ぶ。派生の分析設計と、調べ足すことは選ばない（点検を通らない分析設計が増える）。結果のレビューは聞かない。
    1つの論点の回には実行エージェントが無いので、計算し直させずに「まだ使わない」にする。任された結論で終えた分析設計は、`/analysis-reflection` の Step 4 を通らない（`conclude` を二重に書かない）。
  - `strength`: 案を書いてページを作り直した後、分析者の代わりに返事を組む。各文は自分が案に書いた `proposed_strength` を選び、`set_aside`・`removed`・見立ては持たない。
    `tree_io chat --with-reply` の `confirm` に `delegated` を足して `tree_io confirm` に渡す。返事は次の決定を持たない。
  - `next_question`: 答えを送るとき（`theme-write.md` の item 4）に、`tree_io chat --with-reply` の `decision` が null なら、`deepen` か `return` を選ぶ。
    分析者の返事が決定を「まだ決めない」にしたときも、任されているので対話エージェントが決める。決定が指す論点を全部 `targets` に入れる。読み返しはしない。
    `next_question` を任されていない回で強さを任されたときは、答えを送った後に T7 で分析者に決定を聞く。
    `tree_io confirm` の `decided` は答えを書く前の値で、止まった後の再実行で決定を二重に書かないためのものなので、任された決定の条件には使わない（レビューの指摘）。
  - `handover_check`: 任されていても分析者に聞き、`tree_io judge` も書かない。書いていないエージェントのレビュー（ADR-0088）を、この Story の巡回はまだ回さない。
    手順の「聞かない」の文は、どれも `endings`・`strength`・`next_question` の3つに限って書く。
  - `judge` が断る（exit 1）か、印の命令が断る（exit 1: 範囲が `judge` の後に終わった。exit 3: 答えが検査を通らない）ときは、そのゲートを任されていないものとして分析者に聞く。
- Why: 「任されているか」を手順が自分で組み立てないように、`delegation.gates` と命令の終了コードだけで分ける（ADR-0072）。判断を先に書けば、束の判断を分析設計ごとの命令にまたがって使える（39.2）。
- Criteria: 任されたゲートでは止まらない（US-2 AC 1）。任されていない判断に答えない（ADR-0085 4・5）。文がコードの出力に無い条件で出し分けない（ADR-0072）。決め手は2つ目（迷ったら聞く側に倒す）。
- Affected modules: `skills/analysis-auto/SKILL.md`、`references/delegation.md`、`references/handover.md`、`skills/analysis-reflection/references/`（`theme-reflection.md`、`theme-ask.md`、`theme-write.md`、`theme-decide.md`、`design-reflection.md`）、`src/insight_blueprint/validate.py`（任せた記録の断り文）
- Alternatives considered: 強さの返事に `proposed_strength` ではなく常に「示唆まで」を選ぶ（理由の無い一律の選択で、「言える」まで任せる ADR-0087 に反する）。
  任された強さの返事に次の決定を入れる（分析者が強さだけを任せた回と、T7 の聞き方が分かれる）。
- Consequences: 任された答えは、戻った分析者が読むまで分析者に見えない（表示は 39.4、たたむのは 39.6）。任されて計算し直させた判断は、どの記録にも印を持たない（理由だけが任せた記録に残る）。
  任されて計算し直させる回数に上限は無い（点検でまた違いが出れば、そのたびに新しい判断を書く）。塞がない穴として残す。

### Decision: the-mark-commands-of-the-tree-stay-in-the-reflection

- What: 論点ツリーに印を書く命令（`tree_io confirm`・`tree_io decide` の `delegated`）の見本は、振り返りの手順（`theme-write.md` の *Answers written on a delegated judgment*）に置く。
  `delegation.md` は何を答えるかと `tree_io judge` だけを見せる。
- Why: 巡回の SKILL は論点ツリーを自分で書かず、skill が書く（既存の構造テスト `test_the_driver_never_writes_the_tree`）。任された確定と決定も、振り返りの中で書かれる。
- Criteria: 論点ツリーを書く所を skill に限る規則を変えない。決め手はこれ。
- Affected modules: `skills/analysis-auto/references/delegation.md`、`skills/analysis-reflection/references/theme-write.md`
- Alternatives considered: 見本を `delegation.md` に置き、構造テストに例外を足す（巡回が論点ツリーを書く道が手順に増える）。
- Consequences: 任された強さと次の論点の手順は2つのファイルにまたがる。構造テストは、`delegation.md` の `judge` と振り返りの印付きの見本を続けて走らせ、印が付くことを確かめる。

### Decision: a-judgment-never-delegated-holds-only-its-analysis

- What: 任せられない判断は、範囲に関わらず、ゲートの表の行どおりに止まる（`delegation.md` の *Judgments never delegated*）。止まっている間、待つのはその判断に関わる分析だけで、
  ほかの分析の実行エージェント、計算の点検、任されたゲートは進む。まとめて任せた回の premortem で `HARD_BLOCK`/`HIGH` が出た分析設計も、その分析設計だけが待ち、ほかは任せに進む。
  待った分析設計は、分析者が決めた後に単独で任せ、実行エージェントが動いている分析設計と一緒に任せ直さない。
  これは任せているかに関わらず同じにした（以前は「分析者が決めるまで何も任せない」）。
- Why: US-2 AC 3（ADR-0064 と同じ）。任せているときだけ分けると、同じ premortem の結果で手順が2通りになり、文が範囲で出し分けることになる。分析者が席にいるときも、ほかの分析を待たせる理由は無い。
- Criteria: 止まっている間もほかの分析は止まらない（US-2 AC 3）。手順を1通りにする。決め手は前者。
- Affected modules: `skills/analysis-auto/references/handover.md`（premortem）、`references/delegation.md`
- Alternatives considered: 任せているときだけ、ほかの分析を任せに進める（上の Why のとおり）。
- Consequences: premortem で止まった分析設計は、分析者が決めた後に、ほかの分析と別に任せる。

### Decision: a-design-a-review-holds-is-set-aside-not-concluded

- What: 結果のレビューが止めている分析設計（`in_review`・`revision_requested` で結果が記録にある。段階は `awaiting_reflection`）は、任された判断では結論で終えない。
  `design_io conclude-delegated` が断り、手順はその断りを受けて、新しい判断で「まだ使わない」にし、レビューが終わっていないことを理由に書く。
  `DELEGATED_ENDING_FROM` は段階で両方を通し、結論だけを分析設計の状態で断る（`design_journal._HELD_BY_REVIEW`）。
- Why: 分析者が頼んだレビューが通っていないまま、任された判断で結論を書くことになる。「まだ使わない」なら、戻った分析者が決めるまで答えの根拠にならない（ADR-0089 と同じ扱い）。
- Criteria: 任されていない判断（レビューを飛ばすこと）に答えない（ADR-0085）。巡回を止めない（US-2 AC 1）。決め手は前者。
- Affected modules: `skills/analysis-auto/references/delegation.md`、`skills/_shared/design_journal.py::conclude_delegated`
- Alternatives considered: 手順だけで結論を選ばない（状態と段階を手順が組み合わせて読むことになる。ADR-0072。レビューの指摘で命令に移した）。
- Consequences: Story 39.5 がエージェントの結果のレビューで分析設計の状態を動かすなら、この断りと合わせて決め直す。

### Decision: a-strength-chosen-on-delegation-is-raised-again

- What: `strength` と `delegated` の両方を持つ主張は、分析者が選んだものとして扱わない。記録より言いすぎに見えれば、次の回の案で出し直す（`raised_for` の `says_more`）。
  `proposal_io` は、`strength` を持つ文の出し直しを、`delegated` が無いときだけ断る。
- Why: 任された確定の文は、分析者が選んだ文と同じく `strength` を持つ。印で分けないと、分析者は任されて選んだ強さを一度も選び直せない。
- Criteria: 任されて選んだ強さの文は、分析者が選んだ強さの文と見分けられる（US-3 AC 3）。判断がコードの出力（印）で決まる。決め手は前者。
- Affected modules: `skills/analysis-reflection/references/theme-draft.md`、`skills/_shared/proposal_io.py`
- Alternatives considered: 任された文は毎回必ず出し直す（言いすぎに見えない文まで画面に出て、画面が長くなる）。
- Consequences: `strength` がまだ任されている回では、出し直した文も対話エージェントが選ぶ。

### Decision: structure-tests-read-the-key-words-of-a-rule

- What: この Story が変えた手順の文を読む構造テストは、規則の鍵の語が1つの文にあるか（`tests/skills/_markdown.py::said_together`）で確かめる。
  一字一句を固定していたテスト（`test_auto_walk_structure`、`test_confirmation_structure`、`test_statements_of_before_structure`、`test_close_whole_walk_structure`、`test_handover_round_structure` の各1件）も同じ形に直した（#331）。
- Why: 一字一句の固定は、言い回しを変えると落ち、意味が逆の文を別の段落に足しても落ちない（#331）。
- Criteria: 手順の文を言い直しても規則を守れる。決め手はこれ。
- Affected modules: `tests/skills/`
- Alternatives considered: 全部の構造テストを直す（この Story の範囲を超える。#331 の残りは触った所から直す）。
- Consequences: 鍵の語の選び方が甘いと、別の規則の文でも通る。分析者が読む日本語の文は、今までどおり文ごと確かめる。

### Decision: the-mark-is-one-word-and-the-reasons-are-one-section

- What: 印を持つ記録（答えの文、論点ツリーの決定、任された結論、任された「まだ使わない」）は、後ろに「（任されて決めた）」を付けて出す。
  論点ツリーの HTML（送るページも）、分析ノート、レポート、チャット、強さを選ぶ画面（前に「まだ使わない」にした分析の行、根拠の引用）で同じ言葉である。
  判断ごとの理由（何を決めたか、課題、比べた案、決め手）は、読む面ごとに節「任されて決めたこと」の表に1回並べ、記録ごとには出さない。論点ツリーの HTML とレポート（Appendix の最後）は、任せた記録が持つ判断の全部と、記録に無い印を並べる。
  印も任せた記録も無いテーマでは、節も印も出ない。どこに印を付けるかは、人間が見本を読んで絞った（Decision: the-mark-is-said-where-the-record-first-appears）。
  - 言葉は `skills/_shared/delegated_words.py`（葉）が持つ。何を決めたかの言い方（ゲートの言葉、回の数え方）は `tree_words.judgment_rows` が持つ。
    ゲートの言葉は、任せる判断を聞く問い（`references/delegation.md`）と同じにした。
  - 出すかはコードが印（`delegated`）で決める（`delegated_mark`、`judgment_rows`）。手順の文は印を読んで出し分けない。
- Why: US-3 AC 2 は、どの読み手でも任されて決めた判断だと分かる言葉を求める。US-4 は理由を後からたどれることを求める。
  束の判断は1つの理由で複数の記録を指すので、記録ごとに理由を出すと同じ理由が何度も並ぶ。
- Criteria: どの読み手でも同じ言葉（US-3 AC 2）。理由を後からたどれる（US-4）。印の無いテーマの画面が変わらない。決め手は1つ目。
- Affected modules: `skills/_shared/delegated_words.py`、`tree_words.py`、`tree_render.py`、`tree_render_parts.py`、`tree_render_stage.py`、
  `design_note.py`、`design_note_read.py`、`theme_report.py`、`tree_report.py`、`tree_read.py`、`tree_check.py`（`CitedEvent.delegated`）、
  `src/insight_blueprint/models/analysis_stage.py`（`StageReading.not_used_delegated`）
- Alternatives considered: 記録ごとに理由をたたんで出す（同じ束の理由が何度も出て、文の行が長くなる）。
  レポートには理由を出さない（レポートは記録から書くので、ページと同じ表を持てる。消すかは分析者が Doc で決める）。
- Consequences: レポートの Appendix に表が入り、顧客に渡る前に分析者が読む。
  読み手は印を `journal.delegated_of` で読み、空の文字や文字でない値を印と読まない。`tree_check --theme` は項目があれば印と数えるので、
  手で `delegated: ""` と書いた出来事は、検査は報告し、ページは印なしで出す（hook は手書きを止める。Bash からの書き込みは既存の穴）。

### Decision: a-delegated-strength-is-said-after-the-strength

- What: 任されて選んだ強さの文は「…（言える）（任されて決めた）」と出す。凡例の強さの意味（`STRENGTH_MEANING`）は変えず、
  強さもエージェントが選んだことは、節「任されて決めたこと」の最初の段落で言う。
- Why: US-3 AC 3。凡例は印の無いテーマにも出るので、そこを変えると印の無いテーマの画面が変わる。
- Criteria: 分析者が選んだ強さの文と見分けられる（US-3 AC 3）。強さを持たない文の印と同じ言葉で読める。決め手は前者。
- Affected modules: `skills/_shared/tree_words.py::statement_text`、`theme_report.py::_statements`、`delegated_words.py`
- Alternatives considered: 強さと印を1語にする（「任されて言える」。強さごとに語が増え、強さを持たない文の印と言葉が分かれる）。
- Consequences: `theme-draft.md` の「強さを持つ主張は分析者が選んだ」は Story 39.3 が直す（言葉は共有ノートで揃えた）。

### Decision: the-code-names-the-stated-sentences-to-read-before-sending

- What: `tree_io report` と `tree_io render`（`--upload` も）の JSON は `delegated_stated` を返す。主題の今の答えのうち、強さが「言える」で印を持つ文の
  `text` と `delegated` である（`tree_read.delegated_stated`。レポートは、今の主題の版で書いた答え）。`/report-export` と `/tree-upload` の KEEP ゲートの文は、
  これが空でないとき、メッセージの先頭に件数と文を並べる。手順は文を選ばず、数えない。空なら出さない。
- Why: US-3 AC 4（ADR-0087 4）。文がコードの出力に無い条件で出し分けない（ADR-0072）。
- Criteria: 一覧の先頭に出る（US-3 AC 4）。手順が条件を組み立てない（ADR-0072）。決め手は後者。
- Affected modules: `skills/_shared/tree_read.py`、`tree_report.py`、`skills/report-export/SKILL.md`、`skills/tree-upload/SKILL.md`
- Alternatives considered: 手順が `tree_io get` を読んで文を選ぶ（強さと印の組み合わせを文で組み立てることになる）。
- Consequences: `render` の JSON に項目が1つ増えた（`path` だけを比べていたテストを直した）。
  `render` は主題の今の答えを、`report` は今の主題の版で書いた答えを読む。主題を見直した後に答えを書いていないと、`/tree-upload` は前の答えの文を並べ、
  `/report-export` はその前に `no_root_answer` で止まる。どちらも、その面が出す答えと同じなので揃えない。

### Decision: a-missing-judgment-is-said-and-a-broken-record-stops-the-reader

- What: 印が指す判断が任せた記録に無いとき、印はそのまま出し、表の行は「この判断の理由は残っていない」（課題・比べた案・決め手は「—」）にする。
  任せた記録が読めないときは、論点ツリーの HTML、分析ノート、レポートを作らずに止まる（exit 1、ファイル名つき）。
  論点ツリーの HTML とレポートは任せた記録があれば読む（印の付かない任せる前の確認の判断も並べるため）。分析ノートは任せた記録を読まない（表を持たないため）。
- Why: 記録を人が消すと印が残る（`tree_check` が `unknown-judgment` で報告する）。印を消して出すと、任されて決めたことが分析者の判断に見える。
  読めない記録は、ツリーの検査と巡回の現在地も止める（39.1、39.2 の Decision と同じ扱い）。
- Criteria: 任されて決めたことが分析者の判断に見えない。印の無いテーマの読み手が増やすファイルを読まない。決め手は前者。
- Affected modules: `skills/_shared/tree_words.py::judgment_rows`、`tree_read.py::theme_judgments`、`design_note_read.py`
- Alternatives considered: 記録が読めないときは印だけ出して進める（壊れた記録に気づく所が減る）。
- Consequences: 任せた記録が壊れると、人がファイルを直すか消すまで論点ツリーの HTML とレポートを作れない。

### Decision: the-mark-is-said-where-the-record-first-appears

- What: 人間が見本を読んで、印の出し方を4点変えた。
  1. 論点ツリーの HTML は、記録が最初に出る所と、どこまで言い切るかを選ぶ画面にだけ印を付ける。最初に出る所は、主題への答え、決定と次に調べる論点の理由、分析設計の段階、分析ノートの状態の欄と結論である。
     同じ文を繰り返す欄（論点のカード、答えの履歴、変わったことの表、根拠の一覧と引用、分析ノートの journal と結果の一覧）には付けない。
     繰り返しの欄に1行ずつ断りを書く代わりに、節「任されて決めたこと」の最初の段落で、印をどこに付けるかを言う。
  2. 強さを持たない文には印を付けない（`statement_text`）。
  3. 節「任されて決めたこと」は論点ツリーの HTML に1つだけ置く。分析ノートは表を持たず、印があるときは状態の欄に、ページの節へのリンクを1行置く（`NOTE_JUDGMENTS_POINTER`）。
  4. レポートの本文（Abstract、Results、Limitations、Future Directions）には印を付けない。Appendix の根拠の表の行と、最後の「任されて決めたこと」の表にだけ出す。表の段落はレポート用の文にした（`REPORT_JUDGMENTS_LEAD`）。
- Why: 見本の論点ツリーの HTML に印が40回出て、人間は多いと読んだ。強さを持たない文の印は「意味不明」と読んだ。ページの表とノートの表が同じ判断を繰り返すのは冗長と読んだ。
  レポートは顧客に渡るので、本文に印を出さず、Appendix だけに残すと人間が決めた（共有ノートの見本の Artifact へのコメント）。
- Criteria: 人間の読み（FLOW-0019）。任されて決めた記録が、最初に出る所で分析者の判断に見えない（US-3 AC 2）。決め手は前者。
- Affected modules: `skills/_shared/delegated_words.py`、`tree_words.py::statement_text`、`tree_render_parts.py`、`tree_render_cards.py`、`tree_render_derived.py`、
  `design_note.py`、`design_note_read.py`（`_judgments` を消した）、`theme_report.py`
- Alternatives considered: 印を全部残して見た目を薄くする（回数は40回のまま変わらない）。
  繰り返しの欄に1行ずつ「印は上で示す」と書く（欄ごとに1行増え、印の回数を減らした分の行を戻す）。
- Consequences: 見本のテーマで、論点ツリーの HTML の印は40回から7回、レポートの本文は0回になった。
  繰り返しの欄だけを読むと、任されて決めた文が分析者の判断に見える。主題への答えと節の段落で補う。
  強さを持たない文を任された確定が書いたことは、節の表の行（どの回で決めたか）からだけたどれる。
  強さを選ぶ画面（`tree_render_strength`、`strength_screen`、チャット）は今までどおり印を付ける。
  Epic のゲートで、印を付けるかの規則を `delegated_words.first_said` 1か所に置いた。共通の部品は印の無い文を返し、記録が最初に出る所だけが `first_said` を呼ぶ。新しく足す欄は呼ばなければ印を付けない。

### Decision: the-strength-screen-issues-stay-open

- What: #363（強さを選ぶ画面への返事の規則が4か所に分かれている）と #365（送るページの出し分けが描画の4段下まで渡る）は、この Story では直さない。
- Why: Scope は「強さを選ぶ画面に触るなら」#363 と #365 を一緒に直すとした。この Story が強さの側で触ったのは、印を出す3か所だけである
  （`strength_words.not_used_line`、`strength_screen` の引用と `AnalysisShown.not_used_delegated`。レビューの指摘で足した）。
  返事の規則と送るページの出し分けには触れない。#365 の後半（確定の前の送るページに選ぶ節が入る）は、
  Epic 38 がテストで固定した挙動（`test_the_choices_of_the_screen_stay`）で、外すと ADR-0081 7 の送るページの中身を変える。
- Criteria: Scope の条件。定めた振る舞いを黙って変えない。決め手は後者。
- Affected modules: 無し
- Alternatives considered: #365 の前半だけ直す（出し分けを最上段で1回決める。振る舞いは変わらないが、印と交わらない書き換えになる）。
- Consequences: 2つの issue は開いたまま、後の Epic に委ねる。

### Decision: a-review-on-a-delegated-judgment-is-a-subagent-whose-points-the-judgment-keeps

- What: 任せる前の確認と分析の終え方が任されたとき、対話エージェントは分析設計か結果を書いていないサブエージェント（自分でも実行エージェントでもない）を立て、
  `skills/analysis-review/references/delegated-review.md` のブリーフを渡す。エージェントは何も書かず、分析設計ごとに点（`text` と `touches`）の JSON を返す。
  対話エージェントはそれを変えずに `tree_io judge` の `checks` に渡す。任せる前の確認は回に1つ（分析設計を並べて読むため）、結果のレビューは分析設計ごとに1つ。
  レビューの記録（`_reviews.yaml`）には書かず、分析設計の状態も動かさない。
- Why: ADR-0088 5 がレビューを任された判断の確かめとして任せた記録に残すと決めた。`review-batch` で書くと分析設計の状態が `in_review`・`revision_requested` に動き、
  分析者のレビューの断り（`_HELD_BY_REVIEW`）と区別できなくなる。
- Criteria: 書いていないエージェントが確かめる（US-2 AC 4、US-5 AC 1）。確かめが任せた記録に残る（ADR-0088 5）。分析者のレビューの扱い（Decision: a-design-a-review-holds-is-set-aside-not-concluded）を変えない。決め手は最後。
- Affected modules: `skills/analysis-review/references/delegated-review.md`、`skills/analysis-review/SKILL.md`、`skills/analysis-auto/references/delegation.md`、`skills/_shared/delegation_io.py::judge`
- Alternatives considered: `/analysis-review` を回して batch に残す（状態が動き、レビューが止めている分析設計と見分けがつかない）。
  レビューのエージェントが自分で `judge` を書く（任せた記録を書くのは対話エージェントだけ。ADR-0062）。
- Consequences: 分析ノートの「レビュー」の節には、エージェントのレビューは出ない。出すのは任された判断を読む画面（Story 39.6）。
  `_HELD_BY_REVIEW` はそのままで、分析者が頼んだレビューだけを指す。

### Decision: a-check-passes-unless-a-point-touches-what-is-counted

- What: `JudgmentCheck` は `kind`・`target`・`points` を持ち、点（`CheckPoint`）は `text` と `touches`（`denominator`・`grain`・`primary_metric` の0個以上）を持つ。
  通ったか（`passed`）は書かず、`touches` を持つ点が無いことから読む。`kind` は gate で決まり（`handover_check` は `design_review`、`endings` は `result_review`）、
  任せる前の確認の判断は対象の全部に確かめを持つ（無いと `judge` が断る）。`tree_io judge` は通らなかった対象を `held_back` で返す。手順は `held_back` で出し分ける。
- Why: 「分母・粒度・主指標に触れる指摘か」を手順の文やエージェントの言葉で決めると、同じ点で出し分けが変わる。点ごとに触れるものを記録し、コードが読めば、手順は命令の出力だけを見る。
- Criteria: 文がコードの出力に無い条件で出し分けない（PM のブリーフ）。指摘が分母・粒度・主指標に触れたかで分ける（ADR-0088 2、ADR-0089 2）。決め手は前者。
- Affected modules: `src/insight_blueprint/models/delegation.py`、`skills/_shared/delegation_io.py::judge`
- Alternatives considered: `passed` をエージェントが書く（書いた値と点が食い違いうる）。点を文だけにして手順が読む（文が条件を決める）。
  答えの下書きの穴探し（`hole_hunt`）も今入れる（使う所が Story 39.6 にしかない。YAGNI）。
- Consequences: どれに触れるかはエージェントの読みで、コードはその読みを確かめない。ブリーフは `touches` を空にして通すことを禁じている。

### Decision: a-design-the-check-held-back-stays-before-its-run

- What: 任せる前の確認で通らなかった分析設計は、状態を変えずに実行前のまま残す。`tree_io handover` は、最後の `handover_check` の確かめが通らなかった実行前の分析設計を
  `left_for_analyst` で返す（任せる範囲が今効いているかに関わらない）。手順はそれを分析者に聞き、任された判断でもう一度レビューしない。
  回が終わらないことは、新しい仕組みを足さずに、今の位置の読みで成り立つ（実行前の分析設計がある間、`tree_io position` は `screen` を出さない）。
- Why: 「残した」を状態（`revision_requested`）で表すと、分析者が直しを頼んだことになる。指摘はエージェントの読みで、分析者の判断ではない。
- Criteria: 残した分析設計がある回は終わらず、次の回へ進まない（US-2 AC 4）。残したことを記録から読める（ADR-0086）。決め手は後者。
- Affected modules: `src/insight_blueprint/models/delegation.py::Delegation.left_for_analyst`、`skills/_shared/tree_read.py::handover`、`skills/analysis-auto/references/handover.md`
- Alternatives considered: `review-batch` で `revision_requested` にする（上の理由）。`tree_io position` に新しい状態を足す（今の読みで止まるので要らない）。
- Consequences: 分析者が戻るまで、その回の主題の振り返りは来ない。任せた範囲が時刻で終わっても、残した分析設計は残る。
  `tree_io judge` は、`left_for_analyst` の分析設計を対象にした `handover_check` を断る（任された判断で任せ直す道を塞ぐ。Story 39.5 のレビュー）。
  `design_io transition --target analyzing` は印の命令ではないので、残した分析設計も、範囲が終わった後の分析設計も断らない。分析者が任せるときと見分けられないためで、手順の文が禁じる。
  再開したとき、`judge` の後で遷移が走っていなければ、もう一度レビューして判断を書く（2つ目の判断が別の分析設計を残しうる。受け入れる）。

### Decision: a-delegated-conclusion-needs-a-result-review-that-passed

- What: `design_io conclude-delegated` は、任された判断がその分析設計の `result_review` を持たないときと、それが通らなかったときに断る（exit 1、「まだ使わない」に回す文）。
  任された「まだ使わない」と計算し直させる判断は、確かめを要しない。
- Why: 結論は答えの根拠になる。結果を書いていないエージェントが確かめていない結論を、任された判断で書かない（ADR-0089 1）。止める向き（「まだ使わない」）は根拠にならないので通す。
- Criteria: 終え方に答える前に結果のレビューを回す（US-5 AC 1）。巡回を止めない（US-2 AC 1）。決め手は前者。
- Affected modules: `skills/_shared/design_journal.py::conclude_delegated`
- Alternatives considered: `judge` で `endings` の判断に必ず確かめを求める（計算し直させる判断にまで、捨てる結果のレビューを求める）。
- Consequences: 手順が結果のレビューを飛ばしても、結論は書けず、「まだ使わない」になる。
  判断より後に書かれた結果（計算し直させた後の結果）があれば、`conclude-delegated` は断る。レビューが読んだのは判断を書いたときの結果だからである（Story 39.5 のレビュー）。

### Decision: only-a-result-after-the-judgment-holds-a-delegated-conclusion

- What: `design_io conclude-delegated` が「判断より後の結果」として数えるのは、`observe` と `evidence` だけとする（`models/journal.py::RESULT_TYPES`）。
  `reflect`、`question`、`hypothesize`、`decide` は数えない。時刻が無い、読めない、タイムゾーンの無い結果は、判断より後に書かれたものとして数える。
- Why: `references/delegation.md` は、判断を書いてから Step 3 に答えさせる。Step 3 の答えは `reflect` として残る（`design-ask.md`）。
  以前は判断の後の出来事を全部結果と数えたので、手順どおりに進めると、任された結論は毎回断られていた（Epic のゲート）。
  逆に、手で書いた結果の時刻にタイムゾーンが無いと飛ばしていたので、レビューが読んでいない結果で結論が書けた。
- Criteria: 結果のレビューが読んだ結果だけで結論を書く（US-5 AC 1、ADR-0089 1）。巡回を止めない（US-2 AC 1）。
  比べられない時刻の結果は判断より後と数え、分析者に聞く方を選ぶ（`models/delegation.py::_since` と同じ扱い）。決め手は1つ目。
- Affected modules: `src/insight_blueprint/models/journal.py`、`skills/_shared/tree_delegation.py::require_conclusion_mark`
- Alternatives considered: `records_a_result` の広い読み（段階を決める読み。聞き取りと印のほかは全部結果で、Step 3 の答えも入る）を使い続ける。
  notebook が書く `question` も結果に入れる（分析者や手順が書く問いと見分けられない。計算し直した run は `observe` と `evidence` を必ず書く: `notebook-contract.md`）。
- Consequences: 計算し直した run が `question` だけを書いたときは、それを結果と数えない。手書きの出来事に時刻が無いテストの journal は、時刻を付けて書く（`tests/tree_io/_support.py::_stamped`）。

### Decision: a-draft-is-read-for-holes-before-the-strength

- What: 主題への答えの強さが任されたとき、対話エージェントは答えの下書き（この回の案）を書いた後、画面に返事をする前に、下書きを書いていないサブエージェントに
  `delegated-review.md` のブリーフで穴を探させる。確かめの種類は `hole_hunt`（`CheckKind`）、gate は `strength`、対象は判断と同じ回の番号である。
  強さの判断は対象の全部に `hole_hunt` を持ち、無ければ `tree_io judge` が断る。穴（点）は数えるものに触れないので `touches` を持たず（持つと型が断る）、
  1つでもあれば通らない。点が無い確かめは「見つからなかった」と読む。穴は返事も下書きも変えず、巡回は止まらない。判断は `held` になり、戻ったときに先に並ぶ。
- Why: US-5 AC 2。レビューの2種類と同じく、通ったかを手順の文やエージェントの言葉で決めず、記録した点からコードが読む（Decision: a-check-passes-unless-a-point-touches-what-is-counted）。
  穴は別の読み方と証拠の範囲を超えた文で、分母・粒度・主指標に触れないことが多い。レビューと同じ規則で通すと、穴が見つかってもたたまれる。
- Criteria: 書いていないエージェントが下書きを読んだ記録が残る（US-5 AC 2）。文がコードの出力に無い条件で出し分けない（PM のブリーフ）。決め手は後者（人間が承認した、2026-12-09）。
- Affected modules: `src/insight_blueprint/models/delegation.py`（`CheckKind.hole_hunt`、`JudgmentCheck.passed`、`DelegatedJudgment.held`）、
  `skills/analysis-auto/references/delegation.md`、`skills/analysis-review/references/delegated-review.md`、`skills/analysis-reflection/references/theme-reflection.md`
- Alternatives considered: 穴の点にも `touches` を付け、分母・粒度・主指標で分ける（ほぼ常に通り、AC 3 の上に出る判断が空になる）。
  穴を見つけたら返事の強さを下げる（どこまで下げるかを手順の文が決めることになる。分析者が戻って読む）。強さの判断の確かめを任意にする（手順が飛ばしても判断が書ける）。
- Consequences: Story 39.6 より前に書いた、穴探しの無い強さの判断を持つ任せた記録は読めなくなる（リリース前の形なので移さない）。
  穴があっても「言える」の文はそのまま書かれる。文は外へ送る前の一覧（`delegated_stated`）と戻ったときの節の両方に出るが、穴は戻ったときの節でだけ読める。
  穴に `touches` を付けて返すと判断ごと断られ、強さは分析者に聞くことになる（止まる側に倒れる。ブリーフが付けないよう言う）。

### Decision: the-page-reads-first-what-a-check-held-back

- What: 戻ったときの画面は論点ツリーの HTML の節「任されて決めたこと」1か所とする（Decision: the-mark-is-said-where-the-record-first-appears の3）。
  節は次に調べる論点の直後に置き、表に列「確かめ」（確かめの種類、対象、見つけた点。点が無ければ「見つからなかった」、通らなければ「（通らなかった）」）を足す。
  先に並べるのは、確かめのどれかが通らなかった判断と記録に無い印（この順の組が上、書いた順）、その後に任せる前の確認の判断（通っていても。US-5 AC 4）で、ほかは `<details>` でたたむ。
  通らなかった判断も、後に書いた同じ gate の判断が同じ対象の確かめを通したら、たたむ（`Delegation.still_held`。Story 39.6 のレビュー）。
  印を持たない判断（計算し直させた終え方、印の命令が断った判断、任せる前の確認）も、同じ規則で置く。確かめの無い判断（次に調べる論点など）はたたむ。
  どこに置くかは `delegated_words.read_first` が記録から決め、手順の文は決めない。レポートの Appendix の表は今までどおり全部を並べ、たたまない。チャットの文は変えない。
- Why: US-5 AC 3、AC 4。分析者は戻ったときに論点ツリーの HTML を開く。節が論点ツリーの決定の後にあると、先に並べた判断に着くまでが長い。
  記録に無い印は誰も確かめていないので、通ったと読まない。
- Criteria: 通らなかった判断だけが上に出る（US-5 AC 3）。印の無いテーマの画面が変わらない。節は1か所（39.4 の人間の決定）。決め手は1つ目。
- Affected modules: `src/insight_blueprint/models/delegation.py::Delegation.still_held`、`skills/_shared/delegated_words.py`（`read_first`、`judgments_html`、`JudgmentRow.checks`・`held`）、`skills/_shared/tree_words.py`（`CHECK_KIND_WORDS`、`judgment_rows`）、
  `skills/_shared/tree_render.py::render_tree_html`
- Alternatives considered: 節を2つに分ける（先に並べる節を最上部に、たたむ節を元の位置に。節を1か所にした 39.4 の決定に反する）。
  `tree_io handover` の JSON やチャットに通らなかった判断を並べる（戻ったときに読む所が2つになる）。確かめの無い判断を先に並べる（毎回の次の論点が先に並び、通らなかった判断が埋もれる）。
  先に並べる任せる前の確認を今の任せる範囲のものに絞る（前の範囲で任せた分析設計の分母も、分析者はまだ読んでいない）。
- Consequences: 見本のテーマ（`394-sample` と同じ記録）では、判断4件が全部たたまれ、「確かめが通らなかった判断も、任されて任せた分析設計も無い。」が出る。
  確かめの無い次の論点の判断は論点ツリーの決定の欄（印つき）で読める。印の無いテーマは、取り込んだ時点（8e90680）のコードで描いたものとバイトが同じだった。
  任せる前の確認を任せたまま回を重ねると、先に並ぶ、通った確認の行が回ごとに増える。通らなかった判断はその上に並ぶので埋もれない。
  通らなかった判断は、後の同じ gate の判断が同じ対象の確かめを通すまで先に並ぶ。分析者が手で片付けても（自分で結論を書く、手で任せる）並んだままである。
  たたみすぎるより、並べすぎる方を選んだ（Epic のゲートのレビュー L2）。

### Decision: review-batches-have-one-reader

- What: `_reviews.yaml` の読み手を `design_io.list_review_batches` の1本にし、分析ノートもこれを読む（#254）。batch でない行、何も言わないコメント、コメントの残らない batch は飛ばし、
  並びは `created_at` の ISO の文字で新しい順（同じ時刻はファイルの順）。リンクは読まない。分析ノートは読めないファイルを「レビューなし」として扱う（今までどおり）。
- Why: 2本の読み手で、壊れた行の扱いと並びの鍵が違っていた。`list-reviews` は、壊れた行1つ、または引用符の無い時刻1つで落ちていた（一時フォルダで確かめた）。
- Criteria: 読み手を1本にする（#254）。分析ノートは書いたとおりに出す（ADR-0054 5）。決め手は後者。
- Affected modules: `skills/_shared/design_io.py::list_review_batches`、`skills/_shared/design_note_read.py`
- Alternatives considered: 分析ノートも `ReviewBatch.model_validate` で読む（未知の `status_after` や、壊れたコメントを1つ含む batch が、分析者が書いたのに丸ごと消える）。
- Consequences: `list-reviews` の出力は時刻を文字で返し、読めない行を出さない。

## Architecture

任せる範囲と任された判断の理由は、テーマに1つの「任せた記録」に置く（人間が選んだ、2026-12-06）。各記録は理由の id を指す印だけを持つ。

```mermaid
flowchart TD
    A[analysis-auto<br/>skills/analysis-auto/SKILL.md<br/>references/delegation.md] -->|範囲を書く・やめる| TD[tree_io delegate / end-delegation<br/>skills/_shared/delegation_io.py]
    A -->|現在地を読む| TP[tree_io position]
    TP -->|任せた範囲を読む<br/>skills/_shared/tree_delegation.py| DL[(themes/&#123;theme&#125;_delegation.yaml)]
    TD --> DL
    A -->|任された判断と理由を書く| TJ[tree_io judge]
    TJ --> DL
    A -->|任された終え方| DE[design_io conclude-delegated / not-used-yet<br/>metadata.delegated]
    DE --> J[(designs/&#123;id&#125;_journal.yaml)]
    A -->|任された強さ・決定| TC[tree_io confirm / decide<br/>delegated]
    TC --> T[(themes/&#123;theme&#125;_tree.yaml)]
    A -->|確かめを頼む| R[点検するエージェント<br/>結果のレビュー・下書きの穴探し]
    R -->|通った・通らない| TJ
    H[hooks/validate-design.py] -.印と記録を手で書くのを止める.-> DL
    H -.-> J
    H -.-> T
    TR[tree_io render / report<br/>design_note] -->|印を読んで出す| DL
```

## Domain Model

```mermaid
classDiagram
    class Delegation {
        <<Aggregate Root>>
        +theme_id
        +scopes: DelegationScope[]
        +current()
        +judgments()
        +still_held(judgment) 確かめから読む。書かない
    }
    class DelegationScope {
        <<Value Object>>
        +gates: DelegatedGate[]
        +until: Until
        +started_at
        +ended_at
        +judgments: DelegatedJudgment[]
        +state(tree, now)
    }
    class Until {
        <<Value Object>>
        subject_answered / rounds(rounds) / time(at)
        +reached(tree, started_at, now)
    }
    class DelegationState {
        <<Value Object>>
        none / active / stopped / finished
    }
    class DelegatedJudgment {
        <<Entity>>
        +id
        +gate: DelegatedGate
        +targets
        +reason: JudgmentReason
        +created_at
        +checks: JudgmentCheck[]
    }
    class JudgmentReason {
        <<Value Object>>
        +problem
        +options
        +deciding_criterion
        +cites
    }
    class JudgmentCheck {
        <<Value Object>>
        +kind: design_review / result_review / hole_hunt
        +target
        +points: CheckPoint[]
        +passed() 点から読む。書かない
    }
    class CheckPoint {
        <<Value Object>>
        +text
        +touches: denominator / grain / primary_metric（0個以上）
    }
    class DelegatedGate {
        <<Value Object>>
        handover_check / endings / strength / next_question
    }
    class AnswerStatement {
        +delegated: judgment id
    }
    class TreeDecision {
        +delegated: judgment id
    }
    class JournalEvent {
        +metadata.delegated: judgment id
    }
    Delegation "1" *-- "1..*" DelegationScope : 最後の1つだけが効く
    DelegationScope --> DelegatedGate : 1つ以上
    DelegationScope --> Until
    DelegationScope ..> DelegationState : 導く。保存しない
    DelegationScope "1" *-- "0..*" DelegatedJudgment : 書かれたときの範囲
    DelegatedJudgment --> JudgmentReason
    DelegatedJudgment "1" *-- "0..*" JudgmentCheck : 対象ごとに0か1つ
    JudgmentCheck "1" *-- "0..*" CheckPoint
    DelegatedJudgment --> DelegatedGate
    AnswerStatement ..> DelegatedJudgment : 指す
    TreeDecision ..> DelegatedJudgment : 指す
    JournalEvent ..> DelegatedJudgment : 指す
```

| 型 | 種類 | 不変条件 |
|---|---|---|
| `Delegation` | 集約ルート | 任せた判断は範囲に入るゲートだけ。やめた後は判断を足せない。任せられない判断（US-2 AC 2）は範囲に入らない。任せる範囲を1つ以上、始めた時刻の順に持ち、終わっていないのは最後の1つだけ |
| `DelegationScope` | 値オブジェクト | 任せる判断を1つ以上持ち、同じ判断を2回持たない。終わりの条件をちょうど1つ持つ。やめた時刻は始めた時刻より前にならない。任せた判断が効いているか（`DelegationState`）は保存せず、やめた時刻、終わりの条件、論点ツリー、いまの時刻から導く |
| `Until` | 値オブジェクト | 主題への答えを出すまで（値なし）、回の数（1以上）、時刻（時差つき）のどれか1つ |
| `DelegatedJudgment` | エンティティ | 理由を必ず持つ。束の判断は1つの理由に複数の対象を持つ。ゲートは、自分を持つ任せる範囲のゲートのどれか。id は `{theme_id}-J{nn}` で、記録の全体で重ならない |
| `JudgmentReason` | 値オブジェクト | 課題と決め手は空でない。比べた案は2つ以上で、重ならない。引く数は、引用した journal の出来事にあるものに限る（書く命令が確かめる） |
| `JudgmentCheck` | 値オブジェクト | 判断の対象を書いていないエージェントが付ける。対象は判断の対象のどれかで、種類は gate で決まる（`handover_check` は `design_review`、`endings` は `result_review`、`strength` は `hole_hunt`）。任せる前の確認の判断と強さの判断は対象の全部に持つ。通ったかは書かずに点から読む。レビューは分母・粒度・主指標に触れる点が無ければ通り、穴探しは点（穴）が1つも無ければ通る。穴は数えるものに触れない（`touches` を持たない） |
| `CheckPoint` | 値オブジェクト | 文は空でない。触れるものは分母・粒度・主指標のうち0個以上で、確かめたエージェントが書く |

図は Story 39.1 で直した（Decision: the-record-holds-every-scope）。`DelegatedGate` の `not_used_yet` は任せる範囲に選べる判断ではないので、
39.1 の型には入れていない。Story 39.2 でも足さず、任された「まだ使わない」は `endings` の判断として書く（Decision: not-used-yet-is-a-judgment-of-endings）。
図は Story 39.2 でも直した。任された判断は、書かれたときの任せる範囲の下に置く（Decision: a-judgment-lives-under-the-scope-it-was-made-in）。
`JudgmentCheck` と `checks` は Story 39.5 で入れる。Story 39.2 の型は持たない。
図は Story 39.5 で直した。`JudgmentCheck` に対象（`target`）を足し、点を `CheckPoint` にして、通ったか（`passed`）を書かずに点から読む形にした。
答えの下書きの穴探し（`hole_hunt`）は Story 39.6 で足す（Decision: a-check-passes-unless-a-point-touches-what-is-counted）。
図は Story 39.6 で直した。`CheckKind` に `hole_hunt` を足し、`DelegatedJudgment` に確かめから読む `held` を足した（Decision: a-draft-is-read-for-holes-before-the-strength）。
Epic のゲートの指摘を直すときに、図をコードに合わせた。どこからも呼ばれない `DelegatedJudgment.held` を消し、ページが読む `Delegation.still_held` を図に載せた。

## Module Responsibilities

| モジュール / 関数 | 責務（する） | 境界（しない → 委譲先） |
|---|---|---|
| `src/insight_blueprint/models/delegation.py` | 任せた記録の型。任せる範囲の形、終わりの条件に着いたか（`reached`）、任せた判断が効いているか（`state`）、任された判断と理由の形。判断の確かめ（`JudgmentCheck`・`CheckPoint`）の形と、通ったかの読み（`passed`）。確かめが残した分析設計か（`left_for_analyst`）。通らなかった判断を後の判断が収めたか（`still_held`） | ファイルを読まない、書かない → `tree_delegation`、`delegation_io`。理由の数を journal と照らさない → `tree_check.check_reason`。点がどれに触れるかを決めない → レビューのエージェント（`delegated-review.md`） | 
| `skills/_shared/tree_delegation.py` | 任せた記録を読む。巡回の現在地と命令が返す `delegation`（`state`・`gates`・`until`）を1か所で組む。印を書いてよいかを確かめる（`require_judgment` は判断を返す）。終え方の印の検査（`require_endings_judgment`、`require_conclusion_mark`: 結果のレビューが通ったか、判断より後の結果が無いか）。決定の印の検査（`require_decision_mark`: `close` でない、束の論点が全部対象、1つの判断に決定は1つ）。強さの印の検査（`require_strength_mark`: 見立てと `removed` を受けない、まだ書いていない回なら判断を確かめる） | 書かない → `delegation_io`、`design_journal`。段階を読まない → `design_journal` |
| `skills/_shared/tree_files.py` | 論点ツリーのファイルを読む（`tree_path`、`load_tree`、`load_tree_model`） | 書かない → `tree_io`。`design_io` を import しない（`tree_delegation` の下に置くため） |
| `skills/_shared/delegation_io.py::judge` | 任された判断と理由を、効いている範囲に書く。対象を論点ツリーと照らし、理由を `check_reason` に通す | 印を書かない → `design_journal`、`tree_io decide`、`proposal_io.confirm`。どう答えるかを決めない → `references/delegation.md` |
| `skills/_shared/design_journal.py` | journal の読み書き、分析の段階の読み、journal の印を書く命令。任された結論（`conclude_delegated`）と任された「まだ使わない」（`not_used_yet` の `delegated`）。渡された検査（`require_mark`）を、段階の後、書く前にロックの中で呼ぶ。検査が無ければ印を書かない | 分析設計の状態を動かさない → `design_io transition`。命令の入口を持たない → `design_io`。任せた記録を読まない、上の層を import しない → `tree_delegation`（`design_io` が渡す） |
| `skills/_shared/design_io.py`（`not_used_yet`、`conclude_delegated`） | 印の命令の入口。`tree_delegation` の検査を `design_journal` の書き手に渡す | 検査の中身を持たない → `tree_delegation`。journal を書かない → `design_journal` |
| `skills/_shared/tree_io.py::decide`、`skills/_shared/proposal_io.py::confirm` | `delegated` を受けたとき、ロックの中で `require_decision_mark`・`require_strength_mark` を通ってから、決定と選んだ案の文に印を付ける | 判断と理由を書かない → `tree_io judge`。印の検査を持たない → `tree_delegation` |
| `skills/_shared/tree_check.py`（`check_reason`、`check_marks`） | 理由が述べる数を引用した出来事と照らす。印が指す判断を任せた記録と照らす | 書かない。印を画面に出さない → Story 39.4 |
| `skills/_shared/delegation_io.py`（`delegate`、`end_delegation`） | 任せる範囲を書く、やめる。`write_lock` を、論点ツリーを読むところから書くところまで持つ | 何を任せるかを決めない → 分析者に聞く（`references/delegation.md`）。CLI を持たない → `tree_io` |
| `skills/_shared/tree_read.py::position` | 決定のある現在地に `delegation` を足す | 任せた判断にどう答えるかを決めない → `references/delegation.md` |
| `skills/_shared/delegated_words.py` | 任されて決めた印の言葉（`delegated_mark`）と、印を付けるかの規則（`first_said`: 文は強さを持つときだけ）。節「任されて決めたこと」の見出し・段落・表（`judgments_html`、`row_cells`）と節の名前（`JUDGMENTS_ANCHOR`）。戻ったときに先に並べる判断か（`read_first`）と、たたむ見出し | 何を決めたかを言わない → `tree_words.judgment_rows`。記録を読まない → `tree_read`、`design_note_read`。どこが最初に出る所かは、`first_said` を呼ぶ描画のモジュールが決める |
| `skills/_shared/tree_words.py`（`statement_text`、`judgment_rows`、`note_stage_line`） | 答えの文の種類、見立て、強さを言う（`statement_text`。印は付けない）。段階の理由の後ろに印を付ける。判断ごとに、ゲートの言葉と対象（強さは回の数え方）で何を決めたかを言い、確かめごとに種類の言葉（`CHECK_KIND_WORDS`）と見つけた点を言う。記録に無い判断を行にする | 記録を読まない → `tree_read.theme_judgments`、`design_note_read`。文に印を付けるか → `delegated_words.first_said` |
| `skills/_shared/tree_read.py`（`theme_judgments`、`delegated_stated`） | テーマの印を集め、任せた記録の判断と合わせて行にする。主題の今の答えから、任されて「言える」とした文を返す | 外へ送る前の一覧を組まない → `/report-export`、`/tree-upload` |
| `tree_render.py`、`tree_render_stage.py`、`design_note.py`、`theme_report.py` | 記録が最初に出る所で `first_said` を呼ぶ（主題への答え、決定の理由、分析ノートの結論、レポートの Appendix の行）。id だけを持つ段階の理由には `delegated_mark` を付ける。節「任されて決めたこと」を置く | 印を付けるかの規則を持たない → `delegated_words.first_said`。理由の言葉を持たない → `delegated_words` |
| `tree_render_parts.py`（`statement_item`、`statement_list`、`answer_lines`）、`design_note.py`（`_event_list`、`_records`） | 文と出来事を並べる共通の部品。印の無い文を返し、呼ぶ側が渡したときだけ `first_said` の印を足す | どこで印を付けるかを決めない → 呼ぶ側 |
| `tree_render_cards.py` | 論点のカード、答えの履歴、根拠の引用。同じ文を繰り返す欄なので、`first_said` を呼ばない | 印を付けない → 主題への答え（`tree_render._subject_answer`） |
| `tree_render_derived.py` | 変わったことの表、外した文の欄、上で使った答えの欄。繰り返しの欄なので、`first_said` を呼ばない | 印を付けない → 主題への答え（`tree_render._subject_answer`） |
| `tree_render_strength.py` | 強さを選ぶ画面の文（下の論点で変わった文、書く文、残す文）に `first_said` を呼ぶ | 画面の中身を組まない → `strength_screen`。言葉を持たない → `strength_words` |
| `strength_screen.py` | 強さを選ぶ画面の中身を組む。引用する出来事に `first_said` を呼び、まだ使わない分析には判断の id を渡す | HTML を出さない → `tree_render_strength`。印を付けるかの規則を持たない → `delegated_words` |
| `strength_words.py` | 画面とチャットが言う文。チャットの文（`statement_line`）に `first_said` を、まだ使わない行（`not_used_line`）に `delegated_mark` を付ける | 印を付けるかの規則を持たない → `delegated_words` |
| `hooks/validate-design.py`、`validate.py::validate_delegation_write` | `.insight/themes/*_delegation.yaml` への Write/Edit/MultiEdit を、中身を読まずに止める | Python から書く命令は見ない（ADR-0070 と同じ） |
| `validate.py::validate_tree`、`validate_journal_change`、`validate_proposal` | 論点ツリーの印が書き込みの前後で同じことを確かめる。journal の印を持つ出来事が変わらないことを確かめる。この回の案が印を持たないことを確かめる | 印が指す判断が記録にあるかは見ない → `tree_check.check_marks` |
| `skills/analysis-auto/references/delegation.md` | 任せる判断を聞く問い、書く命令、`delegation` の読み方、やめる命令。任されたゲートの答え方（`tree_io judge` → 印の命令）と、断られたら聞くこと。任せられない判断と、その間もほかの分析が進むこと。任せる前の確認と結果のレビューを回す順と、`held_back`・`left_for_analyst` での出し分け | 論点ツリーに印を書く命令の見本を持たない → `theme-write.md`、`theme-decide.md`。画面・分析ノート・レポートの印 → Story 39.4。レビューのエージェントが何を読み何を返すか → `delegated-review.md` |
| `skills/analysis-review/references/delegated-review.md` | 任された判断の前のレビューと穴探しのブリーフ。読むもの（分析設計を並べる、結果、答えの下書き）、点が触れるもの（`touches`。穴は持たない）、返す JSON | 何も書かない。判断を書かない → 対話エージェント（`tree_io judge`） |
| `skills/_shared/design_io.py::list_review_batches` | `_reviews.yaml` の唯一の読み手。読めない行を飛ばし、時刻の文字で新しい順に並べる。リンクは読まない | 分析ノートの形にしない → `design_note_read` |
| `skills/_shared/proposal_io.py`（`raised_for` の検査） | `strength` を持つ文の出し直しを、`delegated` が無いときだけ断る | 出し直すかを決めない → `theme-draft.md` |

## Sequence Diagram

```mermaid
sequenceDiagram
    actor U as 分析者
    participant A as 対話エージェント
    participant T as tree_io
    participant D as design_io
    participant R as 点検するエージェント
    U->>A: 判断を任せる
    A->>U: 任せる範囲を1回で聞く
    U-->>A: 範囲と終わりの条件
    A->>T: delegate（範囲を書く）
    T-->>A: delegation（state・gates・until）
    Note over U: 席を外す
    A->>T: position（ask_first と任せた範囲）
    A->>R: 結果のレビュー
    R-->>A: 指摘
    alt 分母・粒度・主指標に触れる指摘
        A->>T: judge（まだ使わない理由と指摘）
        A->>D: not-used-yet（delegated の印）
    else それ以外
        A->>T: judge（終え方の理由と確かめ）
        A->>D: 任された終え方（delegated の印）
    end
    A->>R: 答えの下書きの穴探し
    R-->>A: 穴 / 見つからなかった
    A->>T: judge（強さの理由と確かめ）
    A->>T: confirm（delegated の印）
    A->>T: decide（次の論点、delegated の印）
    Note over A: 終わりの条件か、任せられない判断で止まる
    U->>A: 戻る
    A->>U: 通らなかった判断だけを上に、通ったものはたたんで出す
    opt 分析者が任せるのをやめる（いつでも）
        U->>A: 任せるのをやめる
        A->>T: end-delegation
        T-->>A: delegation（state: stopped、gates は空）
    end
```

## Test Design Matrix

| Story \ Layer | Unit | Integration | E2E |
|---|---|---|---|
| 39.1 任せる範囲を聞いて、テーマの任せた記録に残す | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。一時フォルダのテーマで、plugin の `bin/tree_io` から `delegate` → `position` → 決定を1つ → `position` → `delegate` → `end-delegation` を2回、の順に通し、hook に手書きの Edit を渡して止まることを確かめた。構造テストが手順の命令を実際に走らせる） |
| 39.2 任された判断と理由を記録し、各記録に印を付ける | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。一時フォルダのテーマで、plugin の命令を `delegate` → `judge` → `conclude-delegated`・`not-used-yet`・`decide`・`propose`・`confirm` の順に通し、印が journal・答えの文・決定に付くこと、判断の無い id とやめた後の印が断られること、記録に無い数を引く理由が断られることを確かめた。実物の hook に、3つの印を足す・消す・書き換える手書きを渡して止まること、任せた記録を動かすと `tree_check` が印を報告することも確かめた） |
| 39.3 任せた範囲で巡回が分析者を待たない | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。構造テストが、手順に見せた `judge` と印の命令を合成テーマに対して走らせ、印が付くことを確かめる。一時フォルダのテーマで、plugin の `bin/` から `delegate`（終え方・強さ・次の論点）→ `judge` → `conclude-delegated` → `transition`、`judge` → `not-used-yet`、`judge` → `decide`（`deepen`）を流し、任された `close` と、範囲が終わった後の `judge` が「分析者に聞く」の文で断られることを確かめた） |
| 39.4 任された判断の印を、画面・分析ノート・レポートに出す | ✓ | ✓ | —（対話エージェントに `/report-export` と `/tree-upload` を走らせては通していない。一時フォルダの印付きと印なしのテーマで、plugin の `bin/tree_io` から `render`・`render --upload`・`report` を通し、印が記録の最初に出る所と、どこまで言い切るかを選ぶ画面にだけ出ること（見本で論点ツリーの HTML に7回）、表がページに1つだけで、分析ノートはリンクを持つこと、レポートの本文に印が無く Appendix にだけ出ること、JSON の `delegated_stated` に任されて「言える」とした文が出ることを確かめた。印なしのテーマは、取り込んだ時点（8c3d746）と、印を絞る前（f24e3a4）のコードで描いたものと、3つのファイルともバイトが同じだった。KEEP ゲートの文は構造テストが固定する） |
| 39.5 任せる前の分析設計と結果を、書いていないエージェントがレビューする | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。構造テストが、手順に見せた `judge`（確かめつき）・`transition`・印の命令を合成テーマで走らせ、`held_back` と `left_for_analyst` を確かめる。一時フォルダのテーマで、全部を任せ、分母に触れる点のある分析設計とない分析設計を並べて `judge` → `transition` → `handover` → `position` を流し、点のある方だけが実行前に残って `screen` が出ないこと、確かめの無い `judge` が断られること、結果のレビューが分母に触れた分析の `conclude-delegated` が断られ、`not-used-yet` に指摘が理由として入ることを確かめた） |
| 39.6 答えの下書きの穴探しと、戻ったときに通った判断をたたむ | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。構造テストが、手順に見せた `hole_hunt` つきの強さの `judge` を合成テーマで走らせ、ブリーフの穴の JSON を型に通す。一時フォルダの印付きのテーマで、plugin の `bin/tree_io` から `render` を通し、確かめが通った判断4件がたたまれること、強さの判断に穴を2つ書くと先に並ぶこと、任せる前の確認の判断は通っても先に並ぶことを確かめた。印なしのテーマは、同じ記録を取り込んだ時点（8e90680）のコードで描いたものと、ページも送るページもバイトが同じだった。見本は共有ノートの `396-sample/`） |

E2E の「—」は、テストとして残る E2E が無いことを言う。実データの試行（Story Timeline の 2026-12-09）では、対話エージェントが手順を読んで巡回を1回通した。
そこで通ったのは、任せる範囲（39.1）、判断と印（39.2）、待たない巡回（39.3）、論点ツリーの HTML の印と節（39.4。レポートは回していない）、任せる前と結果のレビュー（39.5）、穴探しと、先に並べる判断（39.6）である。

## Story Timeline

- 2026-12-06 — 初版の下書き: 範囲（#384 + #251 の点検2つ）、置き場（任せた記録を1ファイル）、強さ（「言える」まで任せる）、任せる前の確認（点検つきで任せる）を人間が選んだ。
- 2026-12-06 — 指摘のある任された分析は「まだ使わない」にして進むと人間が選んだ（DA で出し直した後）。見本の1件目を合わせて直した。
- 2026-12-07 — 全体の整合: 任せる前の点検で指摘が出た分析設計は、任されて止めずに残すと人間が選んだ（回は終わらない）。
- 2026-12-07 — 初版を人間が承認した。Epic issue #390 を起票した。
- 2026-12-07 — ADR-0085〜0089 を書き、Story #391〜#396 を起票した。
- 2026-12-06 — 見本: 範囲を聞く問いと、戻ったときの論点ツリーの節を作った（本番の論点ツリー HTML に節を足した形。コミットしない）。
- 2026-12-08 — Story 39.1 completed: 任せる範囲を `tree_io delegate` が任せた記録に書き、`tree_io position` が `delegation` で返す。`tree_io end-delegation` でやめる。hook は任せた記録の手書きを全部止める。
- 2026-12-08 — 人間が Domain Model 図の変更を承認した: 任せた記録（`Delegation`）が任せる範囲（`DelegationScope`）を始めた順に複数持ち、`DelegatedGate` は4つ（Decision: the-record-holds-every-scope）。
- 2026-12-08 — 人間が Domain Model 図の変更を承認した: 任された判断（`DelegatedJudgment`）を、書かれたときの任せる範囲（`DelegationScope`）の下に置く（Decision: a-judgment-lives-under-the-scope-it-was-made-in）。
- 2026-12-08 — Story 39.2 completed: 任された判断と理由を `tree_io judge` が任せた記録に書き、journal の出来事・答えの文・論点ツリーの決定が判断の id を指す印（`delegated`）を持つ。印は4つの命令だけが書き、hook が手書きを止め、`tree_check` が任せた記録と照らす。`design_io` から journal を `design_journal` に分けた。
- 2026-12-08 — Story 39.2 のレビュー（バグとセキュリティ、別のエージェント）: 指摘 8 件。直した 5 件（任された `close`、任された確定の `removed`、`tree_io get` の出力を返すと断られる、1つの判断で終え方を何度も書ける、振り返りの手順が `unknown-judgment` を答えの違反として読む）。Decisions の Consequences に残した 2 件（hook が読めない YAML を印なしと読む、`metadata.delegated` を全種類で印にする）。Story 39.3 に渡した 1 件（`theme-draft.md` が、強さを持つ文を分析者が選んだものと書いている）。
- 2026-12-08 — Story 39.3 completed: 任されたゲート（終え方・強さ・次の論点）では、`tree_io judge` で判断と理由を書き、印の命令に id を渡して巡回を続ける。`judge` か印の命令が断ったら分析者に聞く。任せられない判断は範囲に関わらず止まり、その分析だけが待つ。任された強さの文は次の回で出し直せる。構造テストを鍵の語で読む形にした（#331 の一部）。
- 2026-12-08 — Story 39.3 のレビュー（バグとセキュリティ、別のエージェント）: 指摘 10 件。直した 8 件（任された決定の条件を確定の前の `decided` で読んでいた、premortem で待つ分析設計も任せに進む文が残っていた、「聞かない」の文が `handover_check` を含んでいた、1つの論点の回の計算し直しに行き先が無い、任された結論の後に Step 4 が `conclude` を二重に書きうる、レビュー中の分析設計の判定を手順が組み立てていた（命令が断るようにした）、印の命令の exit 3、`said_together` が箇条書きとフェンスをまたいでいた）。Decisions の Consequences に残した 1 件（任されて計算し直させる回数に上限が無い）。直さなかった 1 件（任された強さの文を毎回出し直しうる。`proposed_strength` は記録が支える強さなので収まる）。
- 2026-12-08 — Story 39.4 completed: 印を持つ記録の後ろに「（任されて決めた）」を出し、判断ごとの理由を節「任されて決めたこと」に並べる（論点ツリーの HTML、分析ノート、レポート、チャット）。`tree_io report` と `tree_io render` は `delegated_stated` を返し、`/report-export` と `/tree-upload` の KEEP ゲートが先頭に並べる。#363 と #365 は直さず残した。
- 2026-12-08 — Story 39.4 の見本: 画面の言い回しの一覧と、印付き・印なしの見本テーマを共有ノート（`394-wording.md`、`394-sample/`）に置いた。人間が実物と一覧を読むのは、この後（FLOW-0019）。
- 2026-12-08 — Story 39.4 のレビュー（バグとセキュリティ、別のエージェント）: 指摘 6 件。直した 3 件（強さを選ぶ画面とチャットの「前に「まだ使わない」を選んでいます」に印が無い、論点のカードと強さを選ぶ画面の根拠の引用に印が無い、手で書いた強さの対象で読み手が落ちる）。Decisions に書いた 3 件（ページに埋めた分析ノートの節が同じ判断を繰り返す、空の印を検査と読み手が違って読む、`render` と `report` の答えの選び方）。
- 2026-12-09 — 人間が Story 39.4 の見本と言い回しの一覧を読んだ: 指摘 4 件、4 件とも直した（Decision: the-mark-is-said-where-the-record-first-appears。印を最初に出る所だけに、強さの無い文に印を付けない、表をページの1か所に、レポートは Appendix だけ）。
- 2026-12-08 — 人間が Domain Model 図の変更を承認した: `JudgmentCheck` に対象を足し、点を `CheckPoint`（`text`・`touches`）にして、通ったかを点から読む（Decision: a-check-passes-unless-a-point-touches-what-is-counted）。
- 2026-12-08 — Story 39.5 completed: 任せる前の確認と分析の終え方は、書いていないエージェントのレビューを `tree_io judge` の `checks` に残してから答える。分母・粒度・主指標に触れた分析設計は実行前に残り（`left_for_analyst`）、その回は終わらない。結果のレビューが触れた分析は任されて「まだ使わない」になり、`conclude-delegated` は通ったレビューの無い結論を断る。`_reviews.yaml` の読み手を1本にした（#254）。ADR は書いていない（ADR-0088 5 と ADR-0089 の範囲。0090〜0091 は使わなかった）。
- 2026-12-09 — 人間が Domain Model 図の変更を承認した: `CheckKind` に `hole_hunt` を足し、強さの判断は回ごとに必ず持ち、穴が1つでもあれば通らない（Decision: a-draft-is-read-for-holes-before-the-strength）。
- 2026-12-09 — Story 39.6 completed: 任されて強さを選ぶ前に、書いていないエージェントが答えの下書きの穴を探し、`tree_io judge` の `checks` に残す。論点ツリーの HTML の節「任されて決めたこと」は次に調べる論点の直後に移り、確かめが通らなかった判断と任せる前の確認の判断を先に並べ、ほかをたたむ。ADR は書いていない（Epic の中で閉じる。0090 は使わなかった）。
- 2026-12-09 — Story 39.6 のレビュー（バグとセキュリティ、別のエージェント）: 指摘 6 件と情報 1 件。直した 4 件（通らなかった判断を後の判断が収めても先頭に残り、通った任せる前の確認が通らなかった判断と混ざって並ぶ、ブリーフが結果を読めない命令を指していた、段落が記録に無い印に触れていない、確かめの列の回が番号だけ）。Decisions に書いた 2 件（穴に `touches` を付けると判断ごと断られる、穴は外へ送る前の一覧に出ない）。直さなかった 1 件（古い形の記録が読めない。Consequences のとおり）。
- 2026-12-09 — Story 39.6 の見本: たたむ前（8e90680 のコード）とたたんだ後の論点ツリーの HTML を共有ノート（`396-sample/before`、`396-sample/after`。`held.html` は穴と任せる前の確認を足した記録）に置いた。
- 2026-12-08 — Story 39.5 のレビュー（バグとセキュリティ、別のエージェント）: 指摘 6 件。直した 3 件（計算し直した後の結果に前の判断で結論が書ける、残した分析設計を新しい `handover_check` で任せ直せる、終え方の理由を `held_back` より先に選ぶ文）。Decisions の Consequences に残した 2 件（任せる遷移は印の命令ではないので断らない、再開で判断が二重に書かれうる）。受け入れた 1 件（`list_review_batches` の並びが時刻の書き方の違いで崩れうる。前からの挙動）。
- 2026-12-09 — Epic のゲートの指摘を直した: 判断の後の `reflect` で任された結論が毎回断られていた。判断より後の結果に数えるのを `observe` と `evidence` にし、時刻を比べられない結果は後と数える（Decision: only-a-result-after-the-judgment-holds-a-delegated-conclusion）。
- 2026-12-09 — Epic のゲートの指摘を直した: 1つの `next_question` の判断で、別の論点に2つ目の決定が書けた。`tree_io decide` が断る（Decision: the-mark-is-the-judgment-id-and-one-door-lets-it-be-written）。
- 2026-12-09 — Epic のゲートの構成の指摘を直した: 印の検査を `tree_delegation` に集めた（終え方、決定、強さ）。`design_journal` の遅延 import と隠れた循環をやめ、論点ツリーのファイルの読みを `tree_files` に下ろした。断る文と exit code は変えていない。
- 2026-12-09 — Epic のゲートの指摘を直し終えた。1回目（06e3d50..b6d40ab）は記録の側を直した。判断より後の結果の数え方を変え、`next_question` の判断1つが書く決定を1つにし、印の検査を `tree_delegation` に集めた。
  2回目（0fe851a..d6eb88f）は表示の側を直した。印を付けるかの規則を `delegated_words.first_said` に置き、共通の部品から `marked` を外し、節の名前を `JUDGMENTS_ANCHOR` にした。
  どこからも呼ばれない `DelegatedJudgment.held` を消し、Domain Model の図を `Delegation.still_held` に直した（呼ばれないメソッドを消すだけなので、承認は取り直さない）。
  2回目の前と後で、論点ツリーの HTML、送るページ、レポート、分析ノート、チャットを同じ記録から描いて比べた。時刻のほかはバイトが同じだった
  （比べた記録: 任せたテーマ、任せていないテーマ、任せた記録を手で変えた4通り、強さを選ぶ画面のあるテーマ）。
  レビューの L2〜L5 は直さずに Decisions の Consequences に書いた。
- 2026-12-09 — 実データで使ってみた（civic-insight の FISCAL、4つのゲートを `rounds: 1` で任せて1巡）: findings 12 件。
  Epic で直したのは4件で、`end-delegation` が終わりに着いた範囲を `stopped` に書き換えたこと（fdacbea）と、delegation.md の3か所（画面の回の数、判断の理由の数、残さなかった設計の結論）。
  issue にしたのは5件（#398〜#402）。直さないのは3件（準備の側の話と、決めたとおりの挙動）。
  通らなかった道は2つ。任せる前の確認が通る道は、4本とも指摘で残ったので通らなかった。計算し直させる道は、理由が無かったので通らなかった。
