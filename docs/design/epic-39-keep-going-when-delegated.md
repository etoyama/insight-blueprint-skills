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

- [ ] AC 1: 任せた判断の KEEP ゲートでは、対話エージェントが分析者の代わりに答え、巡回を続ける。
- [ ] AC 2: 任せられない判断は任せる範囲に関わらず止まる。外へ送ること（ADR-0016）、premortem の `HARD_BLOCK` と `HIGH`、
  宣言したデータソースの外への通信と allowlist 外のパッケージ、データソースの登録、論点を区切ること、主題そのものを見直すこと、
  分析者への確認（任せる前に読んだ内容を変えないと進めないこと、ADR-0064）である。
- [ ] AC 3: 任せられない判断で止まっている間も、ほかの分析は止まらない（ADR-0064 と同じ）。
- [ ] AC 4: 任せる前の確認を任されたときは、分析設計を書いていないエージェントが、任せる分析設計を並べてレビューしてから任せる。
  分母・粒度・主指標に触れる指摘が出た分析設計は任せずに実行前のまま残し、ほかの分析設計は任せる（人間が選んだ、2026-12-06）。
  残した分析設計がある回は終わらず、次の回へは進まない。対話エージェントは任せる範囲を聞くときにこのことを言う（人間が選んだ、2026-12-07）。

### US-3: 任せた判断が、分析者の判断と見分けられる

分析者として、戻ったときや顧客に渡す前に、どれを自分が決め、どれをエージェントが任されて決めたかを見分けたい。

- [ ] AC 1: 任されて答えた判断は記録に印を持つ。印は専用の命令だけが書き、手で足す・消す・書き換えることは検証 hook が止める
  （ADR-0064、ADR-0067 と同じ仕組み）。
- [ ] AC 2: 分析ノート、論点ツリーの HTML、レポートは印を読み、任されて決めた判断だと分かる言葉で出す。出すかはコードが印で決める。
- [ ] AC 3: 任されて選んだ強さの文は、分析者が選んだ強さの文と見分けられる。
  任されても「言える」まで選べる（人間が選んだ、2026-12-06）。
- [ ] AC 4: 任されて「言える」を選んだ文は、外へ送る前の KEEP ゲート（ADR-0016）で、分析者が読む一覧の先頭に出る。

### US-4: 任せた判断の理由を、後からたどれる

分析者として、任せた判断がなぜそうなったかを、チャットを読み返さずにたどりたい。

- [ ] AC 1: 任されて答えた判断は課題、比べた案、決め手を記録に持つ。理由の無い判断は書けない。
- [ ] AC 2: 同じ回で同じ形の判断が続くときは、束ごとに1つの理由にまとめられる。束の中の判断はそれぞれ束の理由を指す。
- [ ] AC 3: 理由が引く数は、記録にあるものに限る（ツリーの検査と同じ規則）。

### US-5: 任せた判断を別のエージェントが確かめ、通らなかったものだけが分析者に届く

分析者として、戻ったときに全部を読み直さず、確かめが通らなかった判断だけを読みたい（#251）。

- [ ] AC 1: 任されて終え方に答える分析には、答える前に、結果のレビューを、その分析を書いていないエージェントが回す。
  分母・粒度・主指標に触れる指摘が出た分析は、終え方に答えず、任されて「まだ使わない」にする。理由には指摘を書く。
  巡回は止まらず、その結果は戻った分析者が決めるまで主題の答えの根拠にならない（人間が選んだ、2026-12-06）。
- [ ] AC 2: 任されて書く主題の答えの下書きは、書いていないエージェントが読み、穴を探す（同じ証拠から別の読み方ができないか、
  文が引用した証拠の範囲を超えていないか）。穴が無ければ「見つからなかった」と残す。
- [ ] AC 3: 確かめが通った判断は、戻ったときの画面でたたんで出る（AC 4 を除く）。通らなかった判断だけが上に出る。
- [ ] AC 4: 任されて任せた分析設計は、戻ったときの画面で、点検を通ったものも先頭に出る（分母・粒度を分析者が読んでいないため）。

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
- Story 39.1 で足した分析者に見せる言葉: 任せる判断を聞く問い、任せる判断を記録した後の文、任せる判断が終わったときの文、任せるのをやめた後の文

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
- Consequences: Bash からの書き込みは hook を通らない（既存の穴と同じ）。2つの命令は、書く前に記録を読み直し、読めない記録を書かない。時計が戻っても、範囲は始めた時刻より前に終わらない。
  それでも読めなくなった任せた記録は、命令では直せない（命令は先に記録を読む）。人間がファイルを消して直す。
  終わりの条件に着いた範囲は、対話エージェントが分析者に1回伝えてから `end-delegation` で終わらせる。伝えたかを記録の状態で持つためである。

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
    A -->|任された終え方| DE[design_io の終え方の命令<br/>metadata.delegated]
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
    }
    class DelegationScope {
        <<Value Object>>
        +gates: DelegatedGate[]
        +until: Until
        +started_at
        +ended_at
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
        +passed
        +points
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
    Delegation "1" *-- "0..*" DelegatedJudgment
    DelegatedJudgment --> JudgmentReason
    DelegatedJudgment "1" *-- "0..*" JudgmentCheck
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
| `DelegatedJudgment` | エンティティ | 理由を必ず持つ。束の判断は1つの理由に複数の対象を持つ |
| `JudgmentReason` | 値オブジェクト | 引く数は記録にあるものに限る |
| `JudgmentCheck` | 値オブジェクト | 判断を書いていないエージェントが付ける |

図は Story 39.1 で直した（Decision: the-record-holds-every-scope）。`DelegatedGate` の `not_used_yet` は任せる範囲に選べる判断ではないので、
39.1 の型には入れていない。任された判断（`DelegatedJudgment`）の `gate` がこれを持つかは Story 39.2 で決める。

## Module Responsibilities

| モジュール / 関数 | 責務（する） | 境界（しない → 委譲先） |
|---|---|---|
| `src/insight_blueprint/models/delegation.py` | 任せた記録の型。任せる範囲の形、終わりの条件に着いたか（`reached`）、任せた判断が効いているか（`state`） | ファイルを読まない、書かない → `tree_delegation`、`delegation_io`。任された判断と理由の型は持たない → Story 39.2 |
| `skills/_shared/tree_delegation.py` | 任せた記録を読む。巡回の現在地と2つの命令が返す `delegation`（`state`・`gates`・`until`）を1か所で組む | 書かない → `delegation_io` |
| `skills/_shared/delegation_io.py`（`delegate`、`end_delegation`） | 任せる範囲を書く、やめる。`write_lock` を、論点ツリーを読むところから書くところまで持つ | 何を任せるかを決めない → 分析者に聞く（`references/delegation.md`）。CLI を持たない → `tree_io` |
| `skills/_shared/tree_read.py::position` | 決定のある現在地に `delegation` を足す | 任せた判断にどう答えるかを決めない → Story 39.3 |
| `hooks/validate-design.py`、`validate.py::validate_delegation_write` | `.insight/themes/*_delegation.yaml` への Write/Edit/MultiEdit を、中身を読まずに止める | Python から書く命令は見ない（ADR-0070 と同じ） |
| `skills/analysis-auto/references/delegation.md` | 任せる判断を聞く問い、書く命令、`delegation` の読み方、やめる命令 | 任せた判断にどう答えるかを書かない → Story 39.3。画面・分析ノート・レポートの印 → Story 39.4 |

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

## Story Timeline

- 2026-12-06 — 初版の下書き: 範囲（#384 + #251 の点検2つ）、置き場（任せた記録を1ファイル）、強さ（「言える」まで任せる）、任せる前の確認（点検つきで任せる）を人間が選んだ。
- 2026-12-06 — 指摘のある任された分析は「まだ使わない」にして進むと人間が選んだ（DA で出し直した後）。見本の1件目を合わせて直した。
- 2026-12-07 — 全体の整合: 任せる前の点検で指摘が出た分析設計は、任されて止めずに残すと人間が選んだ（回は終わらない）。
- 2026-12-07 — 初版を人間が承認した。Epic issue #390 を起票した。
- 2026-12-07 — ADR-0085〜0089 を書き、Story #391〜#396 を起票した。
- 2026-12-06 — 見本: 範囲を聞く問いと、戻ったときの論点ツリーの節を作った（本番の論点ツリー HTML に節を足した形。コミットしない）。
- 2026-12-08 — Story 39.1 completed: 任せる範囲を `tree_io delegate` が任せた記録に書き、`tree_io position` が `delegation` で返す。`tree_io end-delegation` でやめる。hook は任せた記録の手書きを全部止める。
- 2026-12-08 — 人間が Domain Model 図の変更を承認した: 任せた記録（`Delegation`）が任せる範囲（`DelegationScope`）を始めた順に複数持ち、`DelegatedGate` は4つ（Decision: the-record-holds-every-scope）。
