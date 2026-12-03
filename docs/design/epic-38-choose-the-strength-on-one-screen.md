# Epic 38: テーマの振り返りを、文ごとに強さを選ぶ1つの画面に畳む

## Background

本書がこの Epic の要求と背景の正本（[FLOW-0001](../adr/flow/0001-designdoc-owns-requirements.md)）。
Epic issue（[#349](https://github.com/etoyama/insight-blueprint-skills/issues/349)）には要約と本書へのリンクだけを置く。

- 骨組み: 主題を論点に切り、論点ごとに探索や検証の分析を回し、論点に答えを出していく。
  - 論点の答えは、その論点を調べて何がわかったかを書く。主題の答えは論点の答えを合わせて、主題についてどこまで言えるかを書く。
  - 強さを選ぶのは主題の文だけである。主題が「まだ言えない」でも、論点の答えは測ったことを書いてよい。食い違いではない。
    言える範囲は論点の答えの「注意すべきこと」と「まだ決められないこと」が持つ。
  - 1つの回は3つの段で進む。論点の答えの案を作る（強さは聞かない）。主題の文ごとに、もとになった論点の答えを見て強さを選ぶ。
    確定で論点と主題の答えを書き、次の決定を受ける。
- 解く課題: 分析者は分析の結果を顧客に伝える材料として使う。今のテーマの振り返りはそのための言葉を早く、強さの分かる形で渡せない。
  - 課題1: 結果が戻ってから次の決定まで、4回止まる（分析ごとの終え方、見立て、書く前、次の決定）。
    合成の論点ツリーでは見立ての問いと書く前の問いだけで 102 行・2,966 字あった。
  - 課題2: 顧客が早く決めたい場面では、言い切れない結論でも、そうと分かる形で受け取りたい。今の答えの種類
    （これまでわかっていること・注意すべきこと・まだ決められないこと）では、言い切れない理由の記録が無い文を「示唆まで」と書けない。
  - 課題3: 顧客に話す言葉と、聞かれて困る問いへの答えは、分析者が答えの文から自分で作っている。記録と照らす検査を通らない。
  - 課題4: 探索の分析で終え方を聞いても、変わるのは状態が `explored` になることだけである。答えの材料は増えず、同じ材料で2回聞いている。
  - 課題5: 主題の答えに文が積もる（[#339](https://github.com/etoyama/insight-blueprint-skills/issues/339)）。
    言い過ぎに見える前の文で「残す」と選んでも記録に残らず、毎回また並ぶ（[#312](https://github.com/etoyama/insight-blueprint-skills/issues/312)）。
    後の論点で調べた「まだ決められないこと」が、そのまま残る（[#348](https://github.com/etoyama/insight-blueprint-skills/issues/348)）。
  - 課題6: 問いが、何を決めるかを先に言っていない（[#342](https://github.com/etoyama/insight-blueprint-skills/issues/342)、
    [ADR-0077](../adr/0077-a-question-to-the-analyst-says-first-what-it-decides.md)）。手順の文に、対話エージェントが推測する所が残る
    （[#336](https://github.com/etoyama/insight-blueprint-skills/issues/336)）。
  - 課題7: スマホでは手元の HTML を開けない。結果と図へのリンクだけでは、分析者は結果を確かめずに受け入れるしかない。
  - 課題8: テーマの振り返りの参照ファイルは上限（400 行）に近い（`theme-answers.md` 396 行、`theme-reflection.md` 386 行、
    `design-reflection.md` 364 行）。この Epic は手順を書き換えるので、先に分ける。
- PRD の要件: [docs/PRD.md](../PRD.md) のコアバリュー「journal / reflection」「論点ツリー」と、
  非機能要件「分析者に届く数と結論は、記録に書いてあるものに限る」。
- 既存手段が不十分な理由:
  - 答えの文（`AnswerStatement`）は強さを持たない。分析者がどこまで言うと決めたかは、文の言い回しにしか残らない。
  - テーマの振り返りは、最新の決定が指す分析が全部終わってから始まる（`WalkState.concluded`）。終える前に画面を出す順が無い。
  - 論点ツリーの HTML は記録から作る。対話エージェントが書く案（強さごとの文、話す言葉、想定問答）を置く所が無い。
  - 答えを書く前の問いは、どの論点の変わる文も並べる（[ADR-0074](../adr/0074-the-draft-is-shown-in-the-one-question-before-writing.md) の 3）。
    見立ては別の問いで聞く（[ADR-0068](../adr/0068-an-answer-statement-may-be-the-analysts-view.md) の 4）。

### 起票の経緯

分析者（人間）が試作の画面を見て「ほしい」と言った（2026-12-01）。同じ日に、Decision Analysis の推奨どおり次のことを決めた。本書はこれを前提にする。

- A: 強さは選ばずに出す。分析者が押した後に、記録からの案を見せる（先に見せると引っぱられる）。
- B: 書く前に見せるのは主題の文だけ。下の論点は変わる文の数にたたむ。検査は全部にかける。
- C: 分析ごとの結論を自分の言葉で書くのは、探索の分析では任意。検証の分析では今のまま。
- 探索の分析は終え方を別に聞かない。止まって聞くのは、計算の点検に食い違いがある分析と、検証の分析だけ。
  文ごとに、結果と図への入口と「この結果はまだ使わない」を置く。確定した後に、使った探索の分析を終える。
- 強さは HTML とチャットの両方で選べる。書いた後は主題の答えだけ全文を出す。
  検査に通らず除いた文と、前の回より強さが下がった文は、下の論点のものも全文を出す。
- 畳まないもの: 計算の点検、引用と数の検査、検証で事前に決めた判定の基準。警告は確定を止めない。
- 語は言える・示唆まで・まだ言えない。見出しは「これまでわかっていること」のまま
  （[ADR-0055](../adr/0055-the-root-question-is-shown-as-the-subject.md)）。選ぶのは、この回に変わる文だけ。

初版の判断は6つあり、1つずつ Decision Analysis の形式で聞いた（2026-12-01〜12-02）。判断1は人間がこのセッションで答えた。
判断2〜5は PM のセッションで人間が答え、PM が伝えた。判断6は本書の Decisions に推奨を書き、初版の承認で確かめる。

### 前提にした事実

初版の前に、合成の論点ツリーで試した。script は PM の共有ノートにあり、コミットしない。

- 順（`349-d2-order-trial.py`）: 分析が `analyzing` のままでも、下書きの検査と答えの書き込みは通る。`conclude` 無しで `explored` にできる。
  使った2つを終え、1つを残すと、巡回の現在地は `in_progress` のままだった。答えを書いた後に、次の決定を書ける。
- ページ（`349-d3-page-trial.py`）: 本番の描画で、図2つと script つきの節を持つページは 72KB だった。
  人間がスマホの Artifact で開き、図が出て「コメントをまとめる」が押せた。
- 強さの印（`349-d4-strength-trial.py`）: 既定値つきの欄（`analyst_view`）だけが違う文は、今のコードで新しい回として書かれる。
  文の変化は何が変わったかを返す（`changed: ['analyst_view_added']`）。既定値は YAML に書かれず、印の無い古いファイルはそのまま読める。
- 画面（`349-d5-screen-sample/`）: 強さの画面を、今の「任せる前の確認」の節と同じ作りで論点ツリーのページに入れた。123KB。
  全部「言える」、全部「示唆まで」、全部「まだ言えない」の3つの下書きは下書きの検査にどれも通った（違反 0 件）。
- 強さの付け方（`349-strength-agreement/`。PM の試行）: 名前だけ渡すと、6回（2つのモデルで各3回）の付け方が揃ったのは 8 文中 3 文。
  決まりも渡すと 6 文。言い過ぎの文に「言える」が付いたのは 0 回。決まりは文を見た後に書いたので、有利に出ている。
- 数字の無い言い過ぎ（「声かけで退会は減る」など）は、検査では止まらない（[ADR-0025](../adr/0025-cited-answers-checked-after-writing.md) の Negative）。
- #348 の判定（`349-d5-revisit-count.py`）: 実データの論点ツリーの写し2つと、合成の見本に当てた。数えたのは件数だけである。

  | 論点ツリー | 論点 | 発見元を持つ論点 | 「まだ決められないこと」の文 | 引用した記録がほかの論点を名指しする文 | うち、その論点が分析済み | 発見元で拾える文 |
  |---|---|---|---|---|---|---|
  | 実データの写し 1 | 5 | 0 | 3 | 2 | 0 | 0 |
  | 実データの写し 2 | 4 | 0 | 6 | 2 | 2 | 0 |
  | 合成の見本（GYM） | 7 | 0 | 0 | 0 | 0 | 0 |

  発見元（`origin_event_id`）だけでは 0 件だった。記録の本文が論点の id を名指しする形で拾える。#348 の実例もこの形である。

- 下の論点の文と主題の文の結び（PM が実データの論点ツリーの写し2つで数えた。件数だけ。script は PM の手元の `cnt.py` で、コミットしない）:
  下の論点の「これまでわかっていること」の文は 13 と 5 で、計 18。18 文とも、主題の「これまでわかっていること」の文とちょうど1つ、分析を共有する。
  引用した記録まで共有するのは 5 と 1 で、計 6。12 文は記録を共有しない。終わった後の答え全部を数えた値で、回ごとに変わる文の数ではない。
  この数から、分析で結んで強さを当てる形は採らなかった。その後、下の論点の文に強さを当てること自体を取り消した（Story Timeline）。
- レポート（`skills/_shared/theme_report.py` の `_statements`）は、文を種類ごとの見出しに分け、印は分析者の見立ての印だけを出す。

確かめていない前提。

- 検証の道（検証の分析を引く文の上限、判定を並べること）。実データは探索だけなので、合成の記録で確かめる。
- 「言い過ぎに見える」と対話エージェントが読む文が、回ごとにどれだけ揺れるか。実データで使う段で数える。
- 強さの付け方が揃うかは、小さいモデルと本番の手順では試していない。

## User Stories

AC の正本はここ。AC は守りたい規則で書く（FLOW-0013）。

### US-1: 分析者が、この回に変わる主題の文ごとに、強さを選べる

分析者として、顧客にどこまで言うかを自分で決めるために、この回に変わる主題の文を1つの画面で読み、文ごとに強さを選びたい
（[ADR-0078](../adr/0078-the-theme-reflection-asks-the-strength-of-each-sentence-on-one-screen.md)、
[ADR-0081](../adr/0081-the-proposal-of-a-round-is-kept-in-one-file-and-left-out-of-the-upload.md)）。

- [x] AC 1: この回に変わる主題の文は強さを選ばない状態で出る。記録からの案とその理由は、分析者がその文の強さを選んだ後にだけ出る。
- [x] AC 2: 選ぶ前に全文を出すのは主題の文だけである。もとになった論点の答えは主題の文の下にたたんで置き、開けば全部読める。
  論点の答えの文には強さを選ぶ欄を置かない。下書きの検査はたたんだ文にもかける。まだ使わないの選択は分析ごとに1か所に置く
  （主題の2つの文が同じ分析をもとにするときは最初の文に、主題に文が無い分析は論点の答えの所に置く）。
- [x] AC 3: 文ごとに、根拠にする分析の結果が並ぶ。指標は分析設計に書いた説明で出し、値と件数を添える。
  図は題・軸の説明・図の読み方を出す。分析ノートの結果へ飛べる。案の文が引かなかったこの回の結果は、たたんだ論点の答えの、その結果を引く文に、主題の答えのもとにしなかった理由を添える（同じ結果を2か所に出さない。人間が実物の画面を読んで改めた、2026-12-02）。
  結果のレビューを勧める目安に当たる分析には、その行に、勧める理由と何のレビューかの文を添え、「先にレビューを受ける」を置く。
  選ぶと、ほかの選び方は押せなくなり、まとめた文はレビューを頼む行だけになる（人間が実物の画面を読んで改めた、2026-12-02）。
- [x] AC 4: 画面に出る文はどれも「この回の案」の記録から取る。この回の案に入るのは、下書きの検査を通った文だけである。
- [x] AC 5: ページの script はページの中の文を出し分けて集めるだけである。外へ何も送らず、外部の script を読まない。
  選んだ内容は1つの文にまとめてページに出る。

### US-2: 分析者が選んだ強さが、記録に残る

分析者として、後の回で何を弱めたかを見分けられるように、選んだ強さを答えの文と一緒に残したい
（[ADR-0079](../adr/0079-an-answer-statement-holds-the-strength-the-analyst-chose.md)）。

- [x] AC 1: 強さの印を持てるのは、主題の「これまでわかっていること」の文だけである。「まだ言えない」を選んだ文は「まだ決められないこと」の文になり、
  印を持たない。印の無い保存済みの論点ツリーは直さずに読める。印の無い文は強さの語を付けずに出る。
- [x] AC 2: レポートは主題の文に強さの印を出す。印の無い文には何も足さない。
- [x] AC 3: 強さだけが変わる文も、ほかの変更と同じ道（下書きの検査、新しい振り返りの回）で書く。
  文の変化は強さが変わったことを返す。強さだけを変える命令は無い。
- [x] AC 4: 「言える」の文が引用する検証の分析は、判定が支持か棄却でなければならない。判定の無い検証や、結論しない検証を引く文を
  「言える」で書こうとすると、ツリーの検査が拒む。画面はその文の「言える」を選べなくし、理由を出す。
- [x] AC 5: 前の回より弱まった文かどうかは、文の変化が返す。「言える」から「示唆まで」になった文、
  「これまでわかっていること」（印に関わらず）が「まだ決められないこと」になった文、対にならずに消えた「これまでわかっていること」の文を、弱まったと数える。
  印の無い文が「示唆まで」になったときは、弱まったと数えず、前の回は強さの印が無かったと返す。

### US-3: 分析者が、気になる結果を「まだ使わない」と選べる

分析者として、結果そのものに気になる点があるときに受け入れずに済むように、その分析の結果をこの回は使わないと選び、理由を残したい
（[ADR-0080](../adr/0080-an-analysis-not-used-yet-keeps-its-reason-and-does-not-hold-the-walk.md)）。

- [x] AC 1: 「まだ使わない」は分析ごとに持つ。理由はその分析の journal に印つきで残る。印は専用の命令だけが書く。
- [x] AC 2: 分析の段階は、まだ使わないの印が最後の結果より後にあるとき「まだ使わない」になる。印より後に結果が足されると、振り返り待ちに戻る。
  まだ使わない分析には結果を足せる。
- [x] AC 3: 巡回の現在地は、まだ使わない分析を終わっていない分析に数えない。論点の進捗は、まだ使わない分析を終わった分析に数えない。
- [x] AC 4: 論点ツリーの HTML、分析ノート、巡回の現在地、後の回の画面は、この段階を同じ規則から読み、理由を添えて出す。

### US-4: 分析者が、結果が戻ってから確定まで、探索の分析では止まらない

分析者として、同じ材料で2回聞かれないように、探索の分析では終え方を聞かれずに強さの画面へ進み、確定の1回で答えまで書きたい
（[ADR-0078](../adr/0078-the-theme-reflection-asks-the-strength-of-each-sentence-on-one-screen.md)）。

- [x] AC 1: 巡回の中の探索の分析は、結果が戻ってから強さの画面まで、分析者に聞かない。画面の前に止まって聞くのは、
  計算の点検に食い違いがある分析と、検証の分析だけである。どの分析がそれに当たるかは、巡回の現在地が値で返す。
- [x] AC 2: 画面は、最新の決定が指す分析が全部走り終わり、振り返り待ちの分析があるか、この決定の回の案がまだ確定していないときに出す。
  案はどの決定の回のものかを持つ。全部の分析を止めた回は書く結果が無いので、今ある「全部止めた回」の動きのままで、画面を出さない。
  出すかどうかは、巡回の現在地が値で返す。
- [x] AC 3: 分析者が確定するまで、論点ツリーも、分析設計の状態も、journal も変わらない。変わるのは、この回の案のファイルだけである。
  足す文と書き換える文の案は、強さを選ぶまで確定できない。見直す文として上げた前の文は選ばなければそのまま残る。
- [x] AC 4: 「まだ使わない」はどの文で選んでも、その分析に基づくこの回の文を全部止める。確定で書く答えはその分析の結果を引用しない。
  前の回から残る文は変わらない。確定の後に、「まだ使わない」を選んだもの以外、この回の探索の分析は全部終わる。
- [x] AC 5: 確定の途中で止まっても、同じ返事をもう一度渡せば、振り返りの回を増やさずに残りが進む。

### US-5: 分析者が、スマホのチャットだけでも、結果を確かめて選べる

分析者として、手元の HTML を開けない所でも結果を確かめてから決めるために、チャットで同じ文を読み、図を見て、強さを選びたい
（Decision `figures-reach-the-chat-only-when-asked-by-number`）。

- [x] AC 1: チャットは、画面と同じ文、同じ結果の行、同じ案、同じ警告を出す。どちらも同じ関数の出力から作る
  （[ADR-0072](../adr/0072-the-output-decides-what-the-chat-and-the-screens-say.md)）。
- [x] AC 2: チャットでも、記録からの案と警告は、分析者が強さを言った後に出る。
- [x] AC 3: 図は、分析者が番号を言った1枚だけを送る。送る前に、図のファイルのパスと送り先（この会話。会話を見られる人に見える）を書く。
- [x] AC 4: ホストがファイルを送れないときも、文だけで選べる。
- [x] AC 5: ページでまとめた文を貼った返事と、チャットで言った返事は、同じ形の選択として読む
  （強さ、まだ使わないと理由、外す文、見立て、次の決定）。

### US-6: 分析者が、選んだ強さに合う話す言葉と、聞かれて困る問いへの答えを受け取る

分析者として、顧客と話す場でそのまま使えるように、選んだ強さに合う話す言葉と想定問答を、記録と照らした形で受け取りたい
（[ADR-0081](../adr/0081-the-proposal-of-a-round-is-kept-in-one-file-and-left-out-of-the-upload.md)）。

- [x] AC 1: 話す言葉と想定問答の答えは、強さごとに先に作る。引用を持つ文として下書きの検査を通ったものだけが出る。
- [x] AC 2: 話す言葉は記録に残る文のすぐ隣に並ぶ。
- [x] AC 3: 想定問答は5つまでである。「まだ言えないこと」の項目は何を調べれば言えるかを持つ。持たない項目は、案を書く命令が拒む。
- [x] AC 4: 想定問答と「まだ言えないこと」の項目は、どの文に関わるかを持つ。「言える」を選んだ文に関わる項目があるとき、
  案の行に「「…」に抵触する可能性」と出す。出すかは、この結びだけでコードが決める。同じ記録を引用する項目は1つの行で1回にまとめて出す。警告は確定を止めない。
- [x] AC 5: 想定問答の前に、顧客や読者に主題への答えを話すときの言い方を出す。変えない文の話す言葉と、今回の文の選んだ強さの話す言葉を、主題の答えの文の順に並べたものである。
  新しい文は足さない。変えない文の話す言葉も下書きの検査を通す。強さを選んでいない文は入る場所だけを示し、今回は答えに書かない文は入らない。

### US-7: 分析者が、前の回の文を、聞かれ続けずに減らせる

分析者として、主題の答えが読めなくならないように、前の回の文をたたんだまま外し、見直す文だけを選ぶ所で読みたい
（[ADR-0078](../adr/0078-the-theme-reflection-asks-the-strength-of-each-sentence-on-one-screen.md)、
Decision `a-still-undecided-sentence-is-raised-when-the-question-it-names-is-analysed`）。

- [x] AC 1: 変えない前の文はたたんで数を出す。分析者が選ばない限り、前の文は変わらず、外れない。
- [x] AC 2: たたんだ中の文ごとに「外す」を選べる。
- [x] AC 3: 前の回の「まだ決められないこと」が引用する問いの記録が、ほかの論点を名指しするか、ほかの論点の発見元であり、
  その論点が分析済みなら、その文はこの回に変わる文として出る。判定は命令の出力が返す。
- [x] AC 4: 言い過ぎに見える前の文は上げた理由を添えて、この回に変わる文として出る。強さの印のある文はこの理由では上げない。
  「残す・弱める・落とす」を聞く別の問いは無い。
- [x] AC 5: 新しい結果が関わる前の文は、変える案として出る。主題の文はそこで強さを選ぶ。分析者が確定する前に、前の文は書き直されない。

### US-8: 分析者が、確定した後に、決めた言葉を読み返せる

分析者として、顧客と話す場で読み返せるように、確定した後もページで話す言葉と想定問答を読み、アップロードするページには出したくない
（[ADR-0081](../adr/0081-the-proposal-of-a-round-is-kept-in-one-file-and-left-out-of-the-upload.md)）。

- [x] AC 1: 書いた後のチャットは主題の答えだけ全文を出す。下の論点は変わった文の数と入口を出す。
- [x] AC 2: 検査に通らず除いた文と、前の回より弱まった文は、下の論点のものも全文を出す。
  注記（38.9）: 確定の道では除く文は無い。下書きから外した文は書く前に言う（Decision `the-statements-left-out-of-a-draft-are-said-before-writing`）。
- [x] AC 3: 確定の後も、ページは選んだ強さの話す言葉、想定問答、「まだ言えないこと」を出す。次の回の案で置き換わる。
  確定の後には、主題の問いに直接答える、つないだ話し方を1つ足す。確定した後の主題の答えの文の全部（変えない文を含む）をもとに書き、引用を持つ文として下書きの検査を通ったものだけを出す。
  通らなければ、文ごとの話す言葉を並べた形のまま出す。チャットの書いた後の出力にも同じ文を出す。
- [x] AC 4: アップロードするページは、話す言葉、想定問答、想定問答を名指しする警告を持たない。送るページはコードが作る。
- [x] AC 5: 次の決定は強さと同じ返事で受け、答えを書いた後に書く。選ばなければ、決定は書かない。

### US-9: 分析者が、問いを読む前に、何を決めるのかが分かる

分析者として、聞き返さずに答えるために、この Epic が書き換える問いのどれでも、何を決めるかを先に読みたい
（[ADR-0082](../adr/0082-existing-questions-take-the-shape-in-the-epic-that-rewrites-them.md)）。

- [x] AC 1: 一覧に挙げたファイル（`skills/analysis-reflection/` の全部、`skills/analysis-auto/references/handover.md`、
  `skills/analysis-auto/SKILL.md` のゲートの表）の、分析者に答えを求める問いは何を決めるか、並べたものは何か、答えると何が起きるかを先に言う。
- [x] AC 2: 構造テストは一覧を1か所に持ち、一覧に無い skill のファイルの数を出す。
- [x] AC 3: `skills/analysis-auto/SKILL.md` のゲートの表は、止まって聞く所を US-4 の AC 1 のとおりに言う。
- [x] AC 4: 書いた後の出力の理由の並べ方、決定がまだ無いとき、分析設計の題の取り方、見立ての欄に書かれた次の打ち手の扱いについて、
  手順は1つの読み方を持つ（#336 の 4・6・8・9）。
- [x] AC 5: 画面とチャットで分析者に見せる文は、その文だけを読んで意味が通る。本書の語（この回、文、強さ、案、記録）を説明なしに使わない。
  画面は、3つの選び方がそれぞれ何を意味するかを言う。説明なしに使わない語（この回、強さ、記録に残る文、記録からの案、根拠の記録）が見せる文に出ないことは、US-11 の構造テストが見る。

### US-10: 対話エージェントが、要る段の手順だけを読む

対話エージェントとして、手順を書き足しても読み落とさないように、テーマの振り返りの手順を段ごとの参照ファイルで読みたい
（Decision `the-theme-reflection-is-split-by-the-stage-before-it-is-rewritten`）。

- [x] AC 1: テーマの振り返りの参照ファイルは段ごとに分かれる。`skills/analysis-reflection/` のどのファイルも上限（400 行）以下である。
- [x] AC 2: 入口の SKILL.md は通る段の参照ファイルだけを指す。
- [x] AC 3: 分ける Story は振る舞いを変えない。今ある構造テストはファイルの置き場を直すだけで通る。

### US-11: 書き手が、分析者に見せる言い方を、書く前に用語集で読める

対話エージェントと Story の書き手として、Epic のたびに同じ言い回しの指摘を受けないように、分析者に見せる言い方を用語集の1か所で読み、
内側の語がそのまま画面に出たらテストで知りたい
（[ADR-0083](../adr/0083-the-glossary-holds-the-words-shown-to-the-analyst-for-every-term.md)）。

- [x] AC 1: 用語集は用語ごとに分析者に見せる言葉を持つ。値は、見せる言い方、「使わない」と言い換え、「そのまま使う」のどれかで、空欄は無い。
- [x] AC 2: 用語でない言い回し（問いの文、見出し、ボタン）の見せる言い方は、用語集の1つの表にある。DesignDoc は自分の表を持たず、足した行の名前だけを書く。
- [x] AC 3: 「使わない」とした語は、一覧に挙げたファイルと画面の、分析者に見せる文に出ない。構造テストが見る。
- [x] AC 4: 用語集は見せる文の書き方の決まりを持つ（何を何にするのかを省かない、選ばせるものには意味を添える、初めて出る語は1回説明する）。
- [x] AC 5: 閉じた Epic の DesignDoc の表のうち、今も skill と画面が出している言い方は、用語集にある。閉じた DesignDoc は変わらない。

### 分析者に見せる言葉

言い方の正本は用語集の [Words shown to the analyst](../UBIQUITOUS_LANGUAGE.md#words-shown-to-the-analyst)（38.12 が移した）。本書は足した行の名前だけを持つ。
人間が実物の画面を読む段（[FLOW-0019](../adr/flow/0019-human-reads-real-screen-after-first-display-story.md)）で確かめる。

- 強さ（用語の表）
- 強さの3つの選び方と、その説明
- 画面の節の見出し（確定の前）
- 位置づけの1行目（何を決めるか）
- 位置づけの2行目（並べたもの）
- 位置づけの3行目（選ぶと何が起きるか）
- 文の前に置く、どの論点のどの分析から書く文か
- 変える文、足す文
- 文が引く記録への入口
- 結果の行
- 分析ノートへの入口
- まだ使わない（分析ごと）
- 主題の文の下にたたんで置く、もとになった論点の答え
- 主題に文が無い分析の、論点の答え
- 主題の2つ目以降の文で、同じ分析の「まだ使わない」
- 結果のレビューを勧める目安に当たる分析の、結果の行に添える文と、「先にレビューを受ける」（38.5 が人間のコメントで直した）
- 選び方を押した後の、解除の説明（38.5）
- 強さの印（ページとレポート）
- まだ使わないを選んだ後の文
- 記録からの案（選んだ強さと同じとき）
- 記録からの案（選んだ強さと違うとき）
- 警告（「言える」を選んだ文に関わる項目があるとき。案と同じ行）
- 検証の上限で「言える」を選べない文
- 検証の分析を引く文に並べる判定
- 強さごとの文
- 主題への答え方（想定問答の前に置く）
- 確定の後の、つないだ話し方
- 想定問答
- まだ言えないことの項目
- 変えない前の文
- 案の文が引かなかった、この回の結果（38.5 が人間のコメントで直した。次に人間が画面を読む段（38.7 の後）で見る）
- 後で調べた「まだ決められないこと」を上げた理由
- 言い過ぎに見える前の文を上げた理由
- 強さの印が付く・外れる・変わる文
- 答えの変化の「言っていることが変わった」の説明
- ページの言葉の説明の、強さの印
- 違反の言葉（ページ、`stated-without-verdict`）
- 前の回は強さの印が無かった文
- 見立て
- 次の決定
- まとめるボタンと、まとめた文の見出し
- 確定の説明
- チャットで図を送る前の文
- 図を送れないホストでの文
- この回
- 記録に残る文
- 記録からの案
- 根拠の記録
- ページの分析の段階の言葉と、言葉の説明: まだ使わない
- ページの分析設計のカードに添える、まだ使わない理由
- 分析ノートの、状態の下の行: まだ使わない
- まとめた文の1行目と行（38.5）
- まとめる前に足りないもの（38.5）
- 説明の無い指標の数（38.5）
- たたんだ論点の答えの、文の前の語（38.5）
- 変えない前の文（開いた後の文と、文ごとの印。38.8）
- 変えない前の文を外す行（まとめた文と、チャットの返事。38.8）
- 外すと答えの文が無くなるとき（38.8）
- 前の回に見せて、主題の答えのもとにしなかった結果の件数（38.8）
- 後で調べた「まだ決められないこと」を上げた理由、言い過ぎに見える前の文を上げた理由（38.8 が言い回しを直した）
- 上げた前の文に、理由の後ろで添える文（38.8）

## Stories

Story は PM のセッションが起票する。「触る所」が重なる Story は同じ波に置かない。

| Story issue | 波 | User Story | 扱う AC | 触る所 | 前提 |
|---|---|---|---|---|---|
| #350 38.1 テーマの振り返りの手順を段ごとに分ける | 1 | US-10 | AC 1, AC 2, AC 3 | `skills/analysis-reflection/SKILL.md`、`skills/analysis-reflection/references/`、Step を名前で指す所（`skills/analysis-auto/`）、`tests/skills/`（置き場の直しだけ） | なし |
| #360 38.11 用語ごとに、分析者に見せる言葉を決める | 1 | US-11 | AC 1, AC 5 | `docs/UBIQUITOUS_LANGUAGE.md`（用語の表の全部の行、約 120 行に列を足す）、`tests/docs/`（空欄を拒むテスト） | なし |
| 人間が、「使わない」と言い換えを書いた行の一覧を読む | 1（38.11 の後） | — | — | 用語の表のうち、見せる言葉が「使わない」の行だけの一覧 | 38.11 |
| #361 38.12 見せる言い回しの表、書き方の決まり、構造テスト | 1（38.11 の後） | US-11 | AC 2, AC 3, AC 4 | `docs/UBIQUITOUS_LANGUAGE.md`（言い回しの表、書き方の決まり）、`tests/skills/_shown.py` と新しい構造テスト、`.claude/rules/design-doc-template.md`、本書の「分析者に見せる言葉」 | 38.11 |
| #351 38.2 強さの印と決まり | 1 | US-2 | AC 1, AC 2, AC 3, AC 4, AC 5 | `src/insight_blueprint/models/tree.py`、`skills/_shared/tree_check.py`・`tree_changes.py`・`tree_words.py`・`theme_report.py`、`tests/test_theme_report.py`、`tests/test_tree_models.py`・`test_tree_check.py`・`test_tree_changes.py`、`docs/UBIQUITOUS_LANGUAGE.md`、`docs/ARCHITECTURE.md` | なし |
| #352 38.3 「まだ使わない」の段階 | 2 | US-3 | AC 1, AC 2, AC 3, AC 4 | `src/insight_blueprint/models/analysis_stage.py`・`journal.py`、`skills/_shared/design_io.py`・`tree_read.py`（`position`）・`tree_render_stage.py`・`design_note.py`、`tests/test_analysis_stage.py`・`test_journal_marks.py`・`test_stage_reading.py`、用語集 | なし |
| #354 38.5 この回の案と、強さを選ぶ画面 | 2 | US-1 | AC 1, AC 2, AC 3, AC 4, AC 5 | `skills/_shared/tree_io.py`（案を書く命令）、`skills/_shared/tree_render.py` と新しい節のモジュール、`tests/test_tree_render*.py`、`tests/_tree_page.py`、用語集 | 38.2 |
| 人間が実物の画面と言い回しの一覧を読む（FLOW-0019） | 2 の後 | — | — | 合成の論点ツリーで作ったページと、「分析者に見せる言葉」の表 | 38.5 |
| #353 38.4 終える順と、確定の1回 | 3 | US-4 | AC 1, AC 2, AC 3, AC 4, AC 5 | テーマの振り返りの参照ファイル、`design-reflection.md`、`skills/analysis-auto/references/handover.md` の endings（まとめて任せた回の終え方の問い）、`skills/analysis-auto/SKILL.md` の巡回と `concluded` の行、`skills/_shared/tree_read.py`（`position` の状態）、`tests/skills/test_auto_walk_structure.py` ほか | 38.1、38.3、38.5 |
| #355 38.6 チャットで選ぶ道と、図 | 3 | US-5 | AC 1, AC 2, AC 3, AC 4, AC 5 | テーマの振り返りの参照ファイル（聞く段）、案を読んでチャットの文を返す命令、`tests/skills/` | 38.4 |
| #356 38.7 話す言葉、想定問答、まだ言えないこと、警告 | 4 | US-6 | AC 1, AC 2, AC 3, AC 4, AC 5 | 案の型と案を書く命令、画面の節、案からチャットの文を返す命令、テーマの振り返りの参照ファイル（案を作る段） | 38.6 |
| 人間が、話す言葉と警告を読む（FLOW-0019） | 4（38.7 の後） | — | — | 合成の論点ツリーで作ったページの、話す言葉、想定問答、警告の文 | 38.7 |
| #357 38.8 前の回の文と、見直す文の判定 | 4 | US-7 | AC 1, AC 2, AC 3, AC 4, AC 5 | `skills/_shared/tree_changes.py`（判定）、案の型、画面の節、案からチャットの文を返す命令、テーマの振り返りの参照ファイル（案を作る段） | 38.7 |
| #358 38.9 確定の後の出力、アップロード、次の決定 | 4 | US-8 | AC 1, AC 2, AC 3, AC 4, AC 5 | テーマの振り返りの参照ファイル（書いた後、次の決定の段）、案からチャットの文を返す命令、`skills/_shared/tree_render.py`、`skills/tree-upload/SKILL.md`、`tests/skills/` | 38.8 |
| #359 38.10 問いの形を揃える | 5 | US-9 | AC 1, AC 2, AC 3, AC 4, AC 5 | `skills/analysis-reflection/`、`skills/analysis-auto/references/handover.md`、`skills/analysis-auto/SKILL.md` のゲートの表、新しい構造テスト | 38.9 |

- 波 1 の 38.1・38.2・38.11 は並行で進められる。38.1 は SKILL と参照ファイルだけ、38.2 はコードを触る。用語集は 38.11 が形を変えるので、
  38.2 は用語集の行を 38.11 の後に足す。38.11 は約 120 行に効くので、列を埋める Story と、言い回しの表とテストの Story（38.12）に分けた。
  38.12 の構造テストが見る一覧は、空で始めない。今ある見せる文を持つファイルを1つ入れ、一度失敗させてから通す。画面の文を書く 38.5 からは書いたファイルを足す。
- 波 2 の 38.3 と 38.5 は並行で進められる。38.3 は分析の段階、38.5 は論点ツリーの命令とページを触る。`tree_read.py` は 38.3 が `position` だけを触る。
- 波 3 と波 4 は同じ参照ファイルと同じ画面の節を触るので、順に進める。
- 話す言葉と警告は 38.7 で初めて出るので、人間が読む段を 38.7 の後にもう1つ置く。
- 人間が実物の画面を読む段は、画面を初めて変える 38.5 の後に置く。38.7〜38.9 は同じ画面に言葉を足すので、この段の後に始める。
- US-9 の AC 5（見せる文は、その文だけで意味が通る）は、画面とチャットの文を書くどの Story も守る。38.5 と 38.6 は「分析者に見せる言葉」の表の言い方で書く。
  構造テストは 38.12 が足し、38.5 以降が見るファイルを一覧に足す。
- 38.1 は振る舞いを変えない。分けた後のファイルの名前は 38.1 が決め、38.4 以降はその置き場に書く。
- モデルの見込み: 38.2・38.3・38.5・38.8 は未決の設計判断（欄の名前、規則の置き場）が残るので上位のモデル。ほかは標準のモデル。
- どの Story も `CHANGELOG.md` の `[Unreleased]` に1行足す。用語集はコード上の名前を入れた Story が直し、見せる言葉も同じ変更で決める（ADR-0083 の 6）。

Story が使う既存の helper（作り直さない。足りなければ同じ場所に足す）。

| ほしいもの | 既にある所 |
|---|---|
| 実データと同じ大きさの合成の論点ツリー | `tests/_wide_tree.py` |
| 論点ツリーのページを作って読む | `tests/_tree_page.py` |
| まとめて任せた巡回の記録 | `tests/_handover.py` |
| 構造テストで節を切り出す | `tests/skills/_markdown.py` |
| 振り返りの SKILL と参照ファイルを読む | `tests/skills/_reflection.py` |
| 分析者に見せる文を手順から取り出す | `tests/skills/_shown.py`、`tests/skills/_skill_text.py` |

## Ubiquitous Language

この Epic で追加・変更する語。定義の正本は [docs/UBIQUITOUS_LANGUAGE.md](../UBIQUITOUS_LANGUAGE.md) で、表はコード上の名前を入れた Story が直す。
コード上の名前は初版の案で、Story が変えたら PR 説明に書く。

- 追加: 強さ（`strength`）、強さの選び方（`StrengthChoice`）、この回の案（`RoundProposal`）、強さを選ぶ画面（`StrengthScreen`）、記録からの案（`proposed_strength`）、話す言葉（`spoken`）、主題への答え方（`spoken_answer`）、
  想定問答（`expected_questions`）、まだ言えないこと（`not_yet`）、見直す文（`raised_for`。初版の案は `revisit`。38.8 が変えた）
- 変更（用語集の形）: 用語の表に「分析者に見せる言葉」の列を足す（ADR-0083）
- 変更: 分析の段階（「まだ使わない」`not_used_yet` を足す。ADR-0080）、巡回の現在地（強さを選ぶ画面を出すかどうかを返す。ADR-0078）、
  現時点の答え（文は強さの印を持てる。ADR-0079）、文の変化（強さの変化と、弱まったかを返す。ADR-0079）、
  根拠の推奨（別の問いに並べず、案の文が引く結果として画面に出る。ADR-0078）、
  アップロード（送るページは話す言葉と想定問答を持たない。ADR-0081）、任せる前の確認（script を持つ節が2つになる。ADR-0081）
- 変更（38.9）: この回の案（つないだ話し方 `joined` と、確定の出力の `decided` を足した）。見せる言い回しの表に、確定の後の節の見出しと位置づけ、書いた後の下の論点の1行、
  前の回より弱まった文と答えから外した文、次の決定の行と足りないものと前置き、聞いてきた答えを促す1行を足し、「弱めた・落とした後に言う理由」の行を消した
- 使わない: 見送った（「まだ使わない」を指すとき）、言えること（見出しとして。ADR-0055 のまま）

## Scope

[docs/PRD.md](../PRD.md) のコアバリュー「journal / reflection」「論点ツリー」を前進させる。
[docs/ARCHITECTURE.md](../ARCHITECTURE.md) では、Question tree（答えの文の型、案の記録、論点ツリーの HTML）、分析の段階、
Skill layer（`/analysis-reflection`、`/analysis-auto` の巡回、`/tree-upload`）を直す。

- Epic 範囲内:
  - 強さを選ぶ画面とチャットの道、強さの印、「まだ使わない」、終える順（#349）。
  - 主題の文のたたみ方と外し方（#339）。言い過ぎに見える文を、強さを選ぶ文に上げること（#312）。
  - テーマの振り返りの手順の、推測が要る所（#336 の 1〜4・6・8・9）。
  - 後で調べた「まだ決められないこと」を見直す文に上げる判定（#348 のうち、テーマの振り返りの側）。
  - この Epic が書き換える問いを ADR-0077 の形に揃えること（#342 のうち、US-9 の一覧）。
  - 分析者に見せる言葉を用語集に集め、構造テストで守ること（ADR-0083。見本への人間のコメントから足した）。
  - レポートに、主題の文の強さの印を出すこと（ADR-0079 の 9）。
- Epic 範囲外:
  - ほかの skill の問いを ADR-0077 の形に揃えること（#342 の残り。次の Epic。ADR-0082）。
  - `skills/analysis-auto/SKILL.md` の、driver 自身の問い（Step 2 の最初の確認、premortem・notebook・catalog で止まる所）を揃えること（#342 の残り。揃えるのはゲートの表と Step 3 の 8 だけ。Decision `the-driver-shapes-only-its-gate-table`）。
  - レポートで、名指しされた論点の進捗を添えること（#348 のレポートの側。次の Epic）。
  - #338、#335、#345、#346、#347（画面と重ならない）。
  - 数字の無い言い過ぎと、記録に無い原因・効果・比べ方を、機械で止めること（ADR-0025 の Negative のまま。下の Decisions の穴）。
  - 話す言葉と想定問答の履歴を持つこと（次の回の案で置き換える。答えの文の履歴は論点ツリーに残る）。
  - 強さの付け方を、モデルの間で揃える仕組み（決まりを手順に書くまで。揃うかは実データで使う段で見る）。
- 触らない所:
  - 計算の点検（`design_io check`、`computation-check.md`）の規則と問い（理由: 畳まないと人間が決めた）。
  - 引用と数の検査の規則（`tree_check.py` の今ある規則。理由: 畳まないと人間が決めた。足すのは検証の上限の規則だけである）。
  - 検証の分析の終え方の問い（`design-reflection.md` の Step 3・4 の、検証の道。理由: 事前の基準は畳まない）。
  - `tree_io answer` が答えを追記する決まり（理由: 前の回を書き換える道を作らない。ADR-0079）。
  - `/tree-upload` の KEEP ゲートと、コードが書いたファイルをそのまま送る決まり（理由: ADR-0016・0037 を変えない。変えるのは、どのファイルを作るかだけである）。
  - 次の候補と、聞いてきた答えの記録（`tree_io candidates`・`hear`。理由: 画面が受けるのは決定だけである）。
  - 単独で起動した単一の分析設計の振り返り（`/analysis-reflection {design_id}`）の、探索の道（理由: 終え方を聞かないのは巡回の中だけである。
    まだ使わない分析を、使わないまま終える道として残る）。
  - `/report-export` と、レポートのうち強さの印のほか（理由: 範囲外。主題の文の強さの印だけは US-2 の AC 2 が出す。Decision `the-report-shows-the-strength-mark`）。
  - 閉じた Epic の DesignDoc と ADR（理由: 追記しない。[ADR-0009](../adr/0009-adopt-repo-template-flow.md)）。

## Architecture

```mermaid
flowchart TD
    AN[分析者]
    subgraph Skill["Skill layer"]
        AUTO["/analysis-auto の巡回"]
        DR["単一の分析設計の振り返り<br/>（検証と、食い違いのある分析だけ）"]
        TR["テーマの振り返り<br/>案を作る → 聞く → 書く → 書いた後 → 次の決定"]
        UP["/tree-upload"]
    end
    subgraph Shared["skills/_shared"]
        POS["tree_read.position<br/>振り返りを待つ状態（変更）"]
        PROPOSE["tree_io の案を書く命令（新規）<br/>下書きの検査を通す"]
        ANSWER["tree_io answer / --dry-run<br/>強さの印と検証の上限（変更）"]
        CHG["tree_changes<br/>強さの変化、弱まった文、見直す文（変更）"]
        MARK["design_io のまだ使わないの命令（新規）"]
        RENDER["tree_io render<br/>強さを選ぶ節（新規）"]
        SHOWN["案からチャットの文を返す命令（新規）"]
    end
    subgraph Insight[".insight/"]
        TREE[("themes/{theme}_tree.yaml<br/>答えの文と強さの印")]
        PROP[("themes/{theme} の、この回の案（新規）")]
        JOURNAL[("designs/{id}_journal.yaml<br/>まだ使わないの印と理由")]
        PAGE["themes/{theme}_tree.html"]
        SHARE["アップロード用のページ（新規）"]
    end
    AUTO --> POS
    AUTO --> DR
    AUTO --> TR
    TR --> CHG
    TR --> PROPOSE --> PROP
    PROPOSE --> ANSWER
    TR --> RENDER
    RENDER --> PROP
    RENDER --> TREE
    RENDER --> PAGE
    RENDER --> SHARE
    TR --> SHOWN --> PROP
    AN -- "ページで選び、まとめた文を貼る" --> TR
    AN -- "チャットで選ぶ" --> TR
    TR --> MARK --> JOURNAL
    TR --> ANSWER --> TREE
    UP --> SHARE
    POS --> JOURNAL
```

ページとチャットは、同じ案の記録から、同じ関数で文を作る。案の記録に入るのは、下書きの検査を通った文だけである。
分析者が確定するまで、書かれるのは案の記録とページだけである。

## Domain Model

```mermaid
classDiagram
    class QuestionTree {
        <<Aggregate Root>>
    }
    class Answer {
        <<Entity>>
        +round
    }
    class AnswerStatement {
        <<Value Object>>
        +kind
        +text
        +cites
        +analyst_view
        +strength
    }
    class Strength {
        <<enumeration>>
        stated
        suggested
    }
    class RoundProposal {
        <<Aggregate Root>>
        +theme_id
        +round
        +decisions
        +answers
        +left_out
        +review_advised
        +chosen
        +spoken_kept
        +joined
    }
    class AnswerDraft {
        <<Value Object>>
        +node_id
        +statements
    }
    class ProposedSentence {
        <<Entity>>
        +replaces
        +proposed_strength
        +reason
        +raised_for
    }
    class RaisedFor {
        <<Value Object>>
        +kind
        +why
    }
    class RaisedKind {
        <<enumeration>>
        analysed_since
        says_more
    }
    class StrengthVariant {
        <<Value Object>>
        +choice
        +statements
        +spoken
    }
    class StrengthChoice {
        <<enumeration>>
        stated
        suggested
        undetermined
    }
    class SpokenKept {
        <<Value Object>>
        +text
        +spoken
    }
    class ExpectedQuestion {
        <<Value Object>>
        +question
        +answers
        +cites
        +bears_on
    }
    class NotYet {
        <<Value Object>>
        +text
        +how_to_find_out
        +cites
        +bears_on
    }
    class AnalysisStage {
        <<enumeration>>
        before_run
        running
        awaiting_confirmation
        stopped
        not_used_yet
        awaiting_reflection
        finished
    }
    QuestionTree "1" *-- "0..*" Answer
    Answer "1" *-- "1..*" AnswerStatement
    AnswerStatement --> Strength : 0..1
    RoundProposal "1" *-- "0..*" AnswerDraft : 論点の答えの案
    AnswerDraft "1" *-- "1..*" AnswerStatement
    RoundProposal "1" *-- "0..*" ProposedSentence
    ProposedSentence "1" *-- "1..3" StrengthVariant
    ProposedSentence --> StrengthChoice : proposed_strength
    ProposedSentence --> RaisedFor : 0..1
    RaisedFor --> RaisedKind
    StrengthVariant --> StrengthChoice
    StrengthVariant --> AnswerStatement : 書くことになる文
    RoundProposal "1" *-- "0..*" SpokenKept
    RoundProposal "1" *-- "0..5" ExpectedQuestion
    RoundProposal "1" *-- "0..*" NotYet
    ExpectedQuestion --> ProposedSentence : bears_on
    NotYet --> ProposedSentence : bears_on
    RoundProposal ..> QuestionTree : 次の回の下書き
```

| 型 | 種類 | 不変条件 |
|---|---|---|
| `AnswerStatement` | 値オブジェクト | `strength` を持てるのは、主題の `claim` だけ。既定は無し。書いた文の印は後から変わらない（答えは追記だけ） |
| `Strength` | 列挙 | 言える（`stated`）と示唆まで（`suggested`）の2つ。「まだ言えない」は `undetermined` の文で、印ではない |
| `QuestionTree` | 集約ルート | `stated` の文が引用する検証の分析は、状態が `supported` か `rejected` である（ツリーの検査） |
| `RoundProposal` | 集約ルート | テーマに1つ（`.insight/themes/{theme}_proposal.yaml`）。`round` は書いたときの最新の回で、画面はそれが今の回のときだけ出る。入る文は、選べる強さのどれを選んでも下書きの検査を通る。次の回の案で置き換わる。`left_out` は、案の文が引かなかった今回の結果と理由で、鍵は命令が数えた集合と一致する。`review_advised` は、レビューを勧める分析設計の id（案が引用する分析だけ）。`chosen` は確定のときにだけ入る（38.4 が足した。文ごとの選んだ強さで、まだ使わない分析に基づく文は空）。`decisions` は書いたときに論点ツリーが持っていた決定の数で、その最後の決定に答える案である（38.4 が足した）。主題の変わる文は0個でもよいが、文も論点の答えの案も無い案は書けない（38.4 が 1..* から改めた）。`spoken_kept` は、変えない文の本文と話す言葉の組の列で（本文は1つずつ。実データで使ってみた後に、本文を鍵にした対応から改めた）、本文の集合は、今の主題の答えのうち案が書き換えない文（あなたの見立ての文を除く）の集合と一致する（38.7 が足した）。主題の変わる文が無い案は、`spoken_kept`・想定問答・「まだ言えないこと」を持てない |
| `AnswerDraft` | 値オブジェクト | 論点の答えの案。`tree_io answer` の下書きと同じ形。主題の答えは入らない（主題の文は `ProposedSentence` から組む） |
| `ProposedSentence` | エンティティ | 強さごとの文（`StrengthVariant`）を1〜3つ持つ。選び方は重ならない。検証の上限で選べない「言える」は持たず、それ以外の選び方は全部持つ。`replaces` は書き換える今の答えの文の本文で、無ければ足す文。もとになる分析設計と論点は保存せず、文の引用から導く（分析設計は event id から、論点はその分析設計を結んだ論点から）。`raised_for` は見直す文として上げた理由で、`replaces` のある文だけが持てる。持つ文は、選ばなければいまの文が残る（38.8） |
| `RaisedFor` | 値オブジェクト | `kind` が `says_more` なら理由（`why`）を必ず持ち、`analysed_since` なら持たない（理由の文はコードが判定から組む）。`analysed_since` は、`replaces` がコードの判定（`tree_io changes` の `analysed_since`）に在る文でなければ `tree_io propose` が拒み、判定が上げた文を書き換える文が案に無くても拒む。`says_more` は、`replaces` が強さの印の無い `claim` でなければ拒む（あなたの見立ての文も拒む） |
| `StrengthVariant` | 値オブジェクト | `stated`・`suggested` の文は、その印の `claim` を1つ以上持つ。`undetermined` の文は `claim` を持たず、「まだ決められないこと」の文を1つ以上持つ。`spoken` は空でない文字列1つで、引用を自分では持たない。検査では、その選び方の文の引用を合わせて借りる（38.7） |
| `StrengthChoice` | 列挙 | 画面で選べる3つ（`stated`・`suggested`・`undetermined`）。文に残る印（`Strength`）は前の2つだけで、`undetermined` は印にならない |
| `ExpectedQuestion` | 値オブジェクト | 案に5つまで。関わる文（`bears_on`）は1つ。答えは、その文が持つ選び方ごとに1つずつで、過不足があれば拒む。引用は問いに1つ（1つ以上）で、どの答えも同じ引用で検査する |
| `SpokenKept` | 値オブジェクト | 変えない文1つの本文（`text`）と話す言葉（`spoken`）。案の中で同じ本文は2回持てない。本文は YAML の鍵にしない（Decision `spoken-kept-is-stored-as-a-list`） |
| `NotYet` | 値オブジェクト | 何を調べれば言えるか（`how_to_find_out`）が空でない。引用を1つ以上持つ。関わる文（`bears_on`）は1つ以上で、案に在る文の番号だけを指す |
| 巡回の現在地（`tree_io position`） | 導く値（保存しない） | 画面を出すかどうかと、画面の前に1つずつ聞く分析を返す。画面を出すのは、最新の決定が指す分析が全部走り終わり、振り返り待ちの分析があるか、この決定の回の案がまだ確定していないとき |
| `AnalysisStage` | 列挙（保存しない） | 「まだ使わない」は、まだ使わないの印が、最後の結果より後にあるときだけ。規則は `AnalysisStage.of` の1か所 |

`RoundProposal` の欄の名前と、ファイルの名前は、38.5 が決めた（上の表）。
図に `StrengthChoice` を足すことは、人間が承認した（2026-12-02。PM のセッションで人間が「足していい」と答え、PM が伝えた）。
図の `RoundProposal` に `spoken_kept` を、`ExpectedQuestion` に `cites` を足した（38.7。PM と子が決めた。人間の指示で、ボードの人間の番まで任された。2026-12-03）。
図に `SpokenKept` を足した（実データで使ってみた後の直し。PM が決めた。2026-12-03）。

### State Diagram

分析の段階のうち、この Epic が変える所。

```mermaid
stateDiagram-v2
    running --> awaiting_reflection: 結果が記録に入る
    awaiting_reflection --> finished: 確定の後に終える（まだ使わないを選んだもの以外の探索）
    awaiting_reflection --> finished: 終え方を答える（検証）
    awaiting_reflection --> not_used_yet: まだ使わないと選び、理由を書く
    not_used_yet --> awaiting_reflection: 結果を足す
    not_used_yet --> finished: 単独の振り返りで終える
```

## Module Responsibilities

Story の実装に合わせて詳細化する。初版ではArchitecture の図の「新規」「変更」が責務の入口である。

| モジュール / 関数 | 責務（する） | 境界（しない → 委譲先） |
|---|---|---|
| `skills/analysis-reflection/references/theme-reflection.md` | 読む段（Step T1）。後の段の節を読む順番を、見出しとリンクで持つ | 後の段の手順を持たない → 下の5つの参照ファイル |
| `skills/analysis-reflection/references/theme-draft.md` | 案を作る段。Step T2 と、Step T3 のうち結果の並びと下書きの検査 | 案を書かず、何も聞かない（検査に通らない見立ての直しだけは、ここで聞く） → `theme-ask.md` |
| `skills/analysis-reflection/references/theme-ask.md` | 聞く段。Step T3 のうち、案を書いてページを出す所（`tree_io propose` → `render`）、まとめた文の読み方、レビューを先に受ける返事、見立ての確かめ（`tree_io confirm --dry-run`） | 何も書かない（案とページだけ）。検査に通らない文の直し方を持たない → `theme-draft.md` の A violation。確定 → `theme-write.md` |
| `skills/analysis-reflection/references/theme-write.md` | 書く段。Step T3 のうち確定（まだ使わないの印 → `tree_io confirm` → この回の探索を `explored` に、の順。同じ返事でやり直す）と、Step T4（書いた後の検査） | 主題の文を自分で組まない → `tree_io confirm`。答えを見せない → `theme-present.md` |
| `skills/analysis-reflection/references/theme-present.md` | 書いた後の段。Step T5 | 次の候補と決定を聞かない → `theme-decide.md` |
| `skills/analysis-reflection/references/theme-decide.md` | 次の決定の段。Step T6 と Step T7 | 主題そのものの見直しを書かない → `/analysis-framing` の 4c |
| `src/insight_blueprint/models/tree.py::AnswerStatement`、`QuestionTree._check_strengths` | 強さの印（`strength`）を持つ。`claim` でない文の印と、主題でない論点の文の印を拒む | 分析設計の状態を読まない → `tree_check` |
| `skills/_shared/tree_check.py::designs_without_verdict` | 仮説を判定する分析設計のうち、状態が `supported` でも `rejected` でもないものを返す。検証の上限の規則はここだけにある | どの強さを選べるかを画面に出さない → 38.5 がこの関数を呼ぶ |
| `skills/_shared/tree_check.py::find_violations`、`check_cited` | 「言える」の文がその分析設計を引用していれば、違反 `stated-without-verdict` を返す。`reported` が直し方（`fix`）を添える | 判定の中身（支持か棄却か）を文と照らさない（ADR-0079 の Negative） |
| `skills/_shared/tree_changes.py::Reworded.changed` | 対になった文の強さの変化を、`strength_added`・`strength_removed`・`strength_changed` で返す | 言葉にしない → 手順の表（38.4 以降） |
| `skills/_shared/tree_changes.py::StatementChange.weakened` | 前の回より弱まった文を、置き換わった文と一緒に返す。対にならずに消えた文は `after` が無い | 全文を出すかを決めない → 38.9 |
| `skills/_shared/tree_words.py::strength_mark` | 強さの語（言える、示唆まで）を1か所に持つ。印の無い文には空を返す | 選ぶ画面の言葉を持たない → 38.5 と用語集 |
| `skills/_shared/theme_report.py::_statements`、`skills/_shared/tree_render_parts.py::statement_item` | 文の終わりに `strength_mark` を出す | 強さを選ばせない → 38.5 |
| `skills/_shared/tree_changes.py::_said`（`EvidenceChange`、`CitedAbove.reworded_in`） | 強さだけが変わった文を、今ある `reworded` に数える | 強さの変化だけの種類や表示を持たない（ADR-0079 の 4） |
| `src/insight_blueprint/models/analysis_stage.py::AnalysisStage.of`、`not_used_reason` | 「まだ使わない」の段階を導く。journal の並びで、まだ使わない理由の印が最後の結果より後にあるときだけ。規則はここだけにある | 印を書かない → `design_io.not_used_yet` |
| `src/insight_blueprint/models/analysis_stage.py::StageReading.not_used_reason` | まだ使わない理由（最後の印の文）を、段階と一緒に持つ。この段階のときだけ | 言葉にしない → `tree_words` |
| `src/insight_blueprint/models/analysis_stage.py::OFF_THE_WALK`、`NOT_USED_FROM`、`RECORDS_FROM` | 巡回が待たない段階、印を書ける段階、結果を足せる段階を持つ。`SETTLED`（終わった分析）にはまだ使わないを入れない | 論点の進捗を畳まない → `models/tree.py::Progress.of`（`SETTLED` を読む。変えていない） |
| `src/insight_blueprint/models/journal.py::JOURNAL_MARKS`、`MARK_COMMANDS` | 印の名前と、印を書く命令の一覧を1か所に持つ。検証 hook と `design_io` の拒む文が同じ一覧を言う | — |
| `skills/_shared/design_io.py::not_used_yet`（`design_io not-used-yet`） | まだ使わない理由を、印を付けて journal に書く。理由の無い印と、結果の無い分析への印を拒む。分析設計の状態は変えない | どの分析で選ぶかを決めない → 強さを選ぶ画面と確定（38.4、38.5） |
| `skills/_shared/tree_read.py::position` | 終わっていない分析に、まだ使わない分析を数えない（`OFF_THE_WALK`）。決定があるとき、画面の前に終え方を聞く分析（`ask_first`）と、画面をいま出すか（`screen`）を返す | 状態（`state`）の値と意味を変えない。何も書かない |
| `skills/_shared/tree_read.py::_before_the_screen`、`_asked_first` | 画面を出す条件（ADR-0078 の 10）と、先に聞く分析（ADR-0078 の 9: 仮説を判定する分析設計と、計算の点検に食い違いがある分析）を1か所に持つ | 点検を回さない → 手順（`computation-check.md`）。案を書かない → `tree_io propose` |
| `skills/_shared/proposal_io.py::confirm`（`tree_io confirm`、`--dry-run`） | 確定の1回の書き込み。返事の回を案と照らし、案と選んだ強さから答えを組み、`answer` と同じ検査に通して書き、選んだ強さを案に残す。同じ返事をもう一度受けても回を増やさない | まだ使わないの印を書かない → `design_io not-used-yet`。分析を終えない → `design_io transition`。順は手順（`theme-write.md`）が持つ |
| `skills/_shared/tree_proposal.py::chosen_of`、`confirmed_answers`、`require_set_aside`、`require_no_review` | 返事の選び方を案の文と照らす（選んでいない文、案に無い選び方、まだ使わない分析に基づく文への選び方を拒む）。まだ使わない分析を引く文を、主題と論点の答えから外す。印の無い「まだ使わない」と、レビュー中の分析を引く答えを拒む | 論点ツリーを書かない → `tree_io.confirm` |
| `src/insight_blueprint/models/proposal.py::RoundProposal.chosen`、`decisions`、`confirmed_for` | 確定で選んだ強さを文ごとに持つ。どの決定に答える案かを、書いたときの決定の数で持つ。最新の決定の案が確定済みかを答える | 論点ツリーの決定を自分で読まない → `tree_io.propose` が決定の数を書き、`tree_read.position` が今の決定の数を渡す |
| `skills/_shared/tree_words.py::STAGE_WORDS`、`NOT_USED_REASON`、`note_stage_line` | 段階の言葉、理由の見出し、分析ノートの行を1か所に持つ | 画面の言葉を持たない → 38.5 と用語集 |
| `skills/_shared/tree_render_stage.py::stage_notes`、`skills/_shared/design_note_read.py::load_design_note` | カードと分析ノートに、`StageReading` から読んだ理由を出す | journal を自分で読まない → `StageReading` |
| `skills/_shared/tree_read.py::_view_where_marked` | 命令が返す文から、印の無い `strength` を省く（ファイルにあるとおりに見せる） | — |
| `src/insight_blueprint/models/proposal.py` | この回の案の型（`RoundProposal`、`ProposedSentence`、`StrengthVariant`、`StrengthChoice`、`SpokenKept`、`ExpectedQuestion`、`NotYet`）。選び方と文の種類・印の対応を拒む。想定問答と「まだ言えないこと」が指す文の番号、答えの過不足、主題の変わる文が無い案の話す言葉を拒む | 論点ツリーも分析設計も読まない → `tree_io.propose` |
| `skills/_shared/proposal_io.py::propose` | 案を検査して `.insight/themes/{theme}_proposal.yaml` に書く。選び方ごとに主題の下書きを組み、`answer --dry-run` と同じ検査（`tree_io.checked_round`）に通す。検証の上限に当たる文に「言える」が在れば拒み、ほかの選び方が欠けても拒む。`left_out` の鍵と `spoken_kept` の鍵を、自分で数えた集合と照らす。話す言葉・想定問答の答え・「まだ言えないこと」の文も、引用を持つ文として同じ検査に通し、違反にはどの欄の文か（`where`）を添える。通らなければ何も書かない | 論点ツリーを書かない（確定は 38.4）。強さを選ばない → 画面 |
| `skills/_shared/tree_proposal.py::subject_draft` | 案と選んだ強さから、主題の答えの下書きを組む。書き換える文は同じ位置で差し替え、足す文は後ろに足す。検査も確定も、この1つの道を通る | 選んだ強さを保存しない → `tree_io.confirm` |
| `skills/_shared/tree_proposal.py::spoken_lines`、`reworded_kept`、`kept_statements` | 案の中の、分析者が顧客に言う文を全部、引用と欄の名前を付けて返す。話す言葉は隣の文の引用を、変えない文の話す言葉はその文の引用を借りる。変えない文の集合を数える所はここだけ | 検査しない → `proposal_io._spoken_violations`。言葉にしない → `strength_screen` |
| `skills/_shared/strength_screen.py::_warnings`、`strength_words.py::proposed_line` | 文に関わる項目（`bears_on`）から警告の行を組む。「まだ言えないこと」を先に数え、同じ記録を引く項目は1回だけ出す。出すのは「言える」を選んだときだけで、そのとき理由の行は出さない | 確定を止めない。項目の中身を文と照らさない（結びだけを見る） |
| `skills/_shared/strength_screen.py::_spoken_answer`、`strength_words.py::against_note` | 主題への答え方を、主題の答えの文の順に、変えない文の話す言葉と今回の文の入る場所で組む。分析設計の検証仮説に逆らう記録（`direction: contradicts`）を引く文に、ADR-0076 の注記を返す | 確定の後のつないだ話し方を書かない → 38.9 |
| `skills/_shared/strength_screen.py::screen_of` | 案・論点ツリー・分析ノート・今の判定から、画面に出す値（`StrengthScreen`）を組む。分析者に見せる文は `strength_words.py` が同じ値から組む。「言える」を選べるかは `SentenceShown.can_choose` の1か所（案に文が在り、今の `designs_without_verdict` に当たらない） | HTML を組まない → `tree_render_strength`。チャットの文は 38.6 が同じ値から組む |
| `skills/_shared/tree_render_strength.py` | 画面の節の HTML・CSS・script（`STRENGTH_SCRIPT`）。script の `show()` は `data-*` と `hidden` を見て出し分ける。`gather()` は選んだ内容を1つの文に集め、不足の規則4つ（強さが選ばれていない、気になる所が書かれていない、次の決定の理由が書かれていない、外すと答えの文が1つも残らない）と、答えの文が残るか（`stays`）の判定を持つ。同じ規則はチャットの `strength_chat.said_after` も持つ（外へ送らない、外部の script を読まない）。話す言葉は記録に残る文の箱のすぐ下に置き、「まだ言えないこと」、主題への答え方、想定問答の順に、あなたの見立ての前に置く。選んだ強さの答えと話す言葉だけを見せる出し分けは `data-for` と `data-when` で行う | 文を作らない → `strength_screen`。確定しない → 38.4 |
| `skills/_shared/tree_read.py::render` | 案を読み、案が引く記録を引用の集合に足し、`screen_of` の結果をページに渡す | 案の回が今の回かを決めない → `screen_of` |
| `skills/_shared/strength_chat.py`（`said_before`、`said_after`、`figures_of`） | 画面と同じ `StrengthScreen` から、チャットの行を並べる。ページのボタンは返事の行になる。記録からの案は `said_after`（強さを言った後）だけが出す。話す言葉、主題への答え方、想定問答の答えも選んだ強さで決まるので `said_after` が出し、「まだ言えないこと」は選ぶ前の `said_before` が出す。不足はページと同じ言い方で言う | 文を作らない → `strength_screen`。何も書かない |
| `skills/_shared/strength_read.py::chat`（`tree_io chat`、`--with-reply`）、`strength_screen_of` | 画面と同じ値を読み、チャットの文と図のファイル（パスと送る前の1行）を返す。返事を受けたら案の文と、足りないものが無いときだけ `confirm`（`tree_io confirm` の入力）と `not_used_yet`（`design_io not-used-yet` の入力）を返す。返事から確定の入力への変換はここだけ | 確定しない → `tree_io confirm`。図を送らない → ホストの道具（手順が出力のパスを渡す） |
| `skills/_shared/tree_changes.py::analysed_since`、`skills/_shared/tree_read.py::analysed_since_of` | 主題のいまの答えの「まだ決められないこと」のうち、引用する問いの記録が名指しするか発見元になった論点が分析済みの文を、論点の id と一緒に返す。名指しは論点ツリーに在る id との完全な一致だけ。その論点に結んだ分析の記録を既に引く文は返さない。`tree_read` の側が、問いの記録の本文と論点の進捗を読んで渡す | 言い過ぎに見える文を読まない → 対話エージェント（`theme-draft.md`）。論点の答えの文を見ない |
| `skills/_shared/proposal_io.py::_require_raised_as_the_tree_says` | 案の `raised_for` をコードの判定と照らす（判定に無い `analysed_since`、判定が上げたのに案に無い文、印のある文や `claim` でない文への `says_more` を拒む） | 言い過ぎの理由（`why`）の中身を検査しない（穴） |
| `skills/_shared/tree_proposal.py::subject_draft`（`removed`）、`confirmed_answers`、`left_out_below` | 外す文を、案が書き換えない今の答えの文の本文と照らし、下書きから抜く。外すと主題の文が無くなるなら拒む。案を当てた後に主題が引かない結果を数える | 外した文を案に残さない（弱まった文は `StatementChange.weakened` が返す） |
| `skills/_shared/strength_words.py::kept_summary`、`removed_line`、`raised_line`、`shown_before_line` | 変えない前の文の数、外す行、上げた理由、前の回に見せた結果の件数の文を1か所で組む。ページとチャットは同じ関数を使う | 上げるかどうかを決めない → `analysed_since` と案の `raised_for` |
| `skills/_shared/strength_screen.py::confirmed_of`、`ConfirmedScreen` | 確定で書いた回の案と論点ツリーから、書いた後に出す値（主題の答えの全文、選んだ強さの話す言葉、つないだ話し方、選んだ文の想定問答、まだ言えないこと、変わった下の論点の数、前の回より弱まった文と外した文）を1つ組む。弱まった文は `tree_changes.statement_change` の `weakened` から取る | 自分で答えを比べない → `tree_changes.py`。HTML とチャットの行を組まない → `tree_render_strength.py::confirmed_section`、`strength_chat.py::said_after_writing` |
| `skills/_shared/strength_screen.py::next_options_of`、`strength_words.py::next_option_line`、`next_line` | 最後の決定から、次の決定の選択肢（深める・親に戻る・区切る）と、まとめた文の行を組む。ページとチャットは同じ関数の文を出す | 決定の決まりを照らさない → `tree_io decide` |
| `skills/_shared/strength_read.py::chat`（`decision`、書いた後の `text`） | 返事の次の決定を選択肢と照らして `tree_io decide` の入力にする。確定した回は、返事なしで書いた後の文を返す | 決定を書かない → `theme-write.md` の 4 |
| `skills/_shared/proposal_io.py::join`（`tree_io join`） | 確定した案に、つないだ話し方を1回だけ持たせる。主題の答えの全部の文の引用で検査し、通らなければ何も書かず exit 3 | 文を作らない → 対話エージェント（`theme-write.md` の 5） |
| `skills/_shared/proposal_io.py::confirm`（`decided`） | 案を書いた後に決定が書かれたかを返し、同じ返事のやり直しで決定を2回書かせない | 決定を書かない → `tree_io decide` |
| `skills/_shared/tree_read.py::render`（`--upload`）、`tree_render_strength.py::strength_section(upload=True)` | 送るページを別のファイル（`{theme}_tree_upload.html`）に書き、話す言葉・想定問答・警告・まだ言えないこと・確定の後の節を持たせない | 送らない → `/tree-upload` |
| `tests/skills/_shown.py::shown_texts`、`shown_in_markdown`、`shown_in_python` | ファイルから、分析者に見せる文だけを取り出す | どの語を拒むかを持たない → `not_shown_words` が用語集から読む |
| `tests/skills/_shown.py::SHOWN_FILES` | 見せる文と問いの形を見るファイルの一覧を1か所に持つ（ADR-0082 の一覧と同じ所）。要素は「ファイル」か「ファイル#節の見出し」 | ファイルを足すのは、そのファイルを書き直す Story |
| `tests/skills/_shown.py::questions_in`、`missing_lead`、`shown_inline` | 雛形のうち問いの文を持つものを問いと見て、位置づけ（1文目の何を決めるか、答えると何が起きるか）の欠けを返す。地の文の「」と "" を返す | どの問いが要るかを持たない → 手順。問いの文の中身を照らさない |
| `tests/skills/_shown.py::unshaped_skill_files`、`tests/conftest.py::pytest_terminal_summary` | 一覧に丸ごとは無い skill のファイルを数え、テストの終わりに1行で出す | 数で落とさない |

## Sequence Diagram

```mermaid
sequenceDiagram
    actor AN as 分析者
    participant AG as 対話エージェント
    participant D as design_io
    participant T as tree_io
    participant F as .insight/
    Note over AG,F: 結果が戻った後。検証の分析と、計算の点検に食い違いがある分析は、先に1つずつ聞いて終える
    AG->>T: position
    T-->>AG: 画面を出す（全部走り終わり、振り返り待ちの分析がある）
    AG->>T: changes（新しい結果、文の変化、見直す文）
    T-->>AG: この回に変わる文の材料
    AG->>T: 案を書く（論点の答えの案、主題の強さごとの文、話す言葉、想定問答、まだ言えないこと）
    T->>T: 下書きの検査（全部言える、全部示唆まで、全部まだ言えない）
    T->>F: この回の案
    AG->>T: render
    T->>F: 論点ツリーの HTML（強さを選ぶ節つき）
    AG-->>AN: 位置づけの3行、主題の文、もとになった論点の答え、結果の行、ページのパス
    opt 図を見たい
        AN->>AG: 図の番号
        AG-->>AN: パスと送り先を書いてから、その1枚を送る
    end
    alt ページで選ぶ
        AN->>AN: 強さを押す → 案と警告が出る → まとめる
        AN->>AG: まとめた文を貼る
    else チャットで選ぶ
        AN->>AG: 文ごとの強さ、まだ使わない、外す文、見立て、次の決定
        AG-->>AN: 案と警告、記録に残る文、話す言葉
        AN->>AG: これで確定する
    end
    Note over AG,F: ここから記録が変わる
    AG->>D: まだ使わないの印と理由（選んだ分析ごと）
    D->>F: journal
    AG->>T: confirm（返事の回、文ごとの強さ、まだ使わない分析、見立て。もう一度検査する）
    T->>F: 論点ツリー（新しい回）
    T->>F: この回の案（選んだ強さ）
    AG->>D: まだ使わないを選んだもの以外の、この回の探索の分析を explored に
    opt 次の決定を選んだ
        AG->>T: decide
    end
    AG->>T: render
    AG-->>AN: 主題の答え（全文）、下の論点は変わった文の数、弱まった文と除いた文は全文
```

- 見立てを書いたときだけ、対話エージェントは根拠にする記録を勧め、確定の前に1回確かめる（ADR-0068 の 2・3）。
- 確定の段はどれも同じ返事でやり直せる。同じ返事を `confirm` に渡すと、振り返りの回は増えない。
- アップロードするページは `render` が別に作り、`/tree-upload` はそのファイルをそのまま送る。

## Decisions

### Decision: figures-reach-the-chat-only-when-asked-by-number

- What: チャットは文ごとに結果と図の説明（題、軸の説明、図の読み方）を文で出す。図の画像は、分析者が番号を言った1枚だけを送る。
  送る前に、図のファイルのパスと送り先（この会話。会話を見られる人に見える）を書く。番号を言ったことを、その1枚への承認にする。
  ホストがファイルを送れないときは、文だけにする。
- Why: 課題7。スマホでは手元の HTML を開けず、リンクだけでは結果を確かめられない。
- Criteria: スマホだけで値と図の読み方に届く（人間の指摘）、ホストの機能が無くても選べる（ADR-0015）、承認なしに外へ出さない（ADR-0016）、
  図そのものが見える、回ごとの手数。決め手は、図が見えることと手数の両方で劣らないこと。
  人間が B に決めた（2026-12-01。PM のセッションで人間が答え、PM が伝えた）。
- Affected modules: テーマの振り返りの参照ファイル（聞く段）、案からチャットの文を返す命令。
- Alternatives considered: 文だけにする（読み方の文が図と合わないとき、分析者が気づけない）。図を見たい回は `/tree-upload` で上げる
  （回ごとに承認が要り、全部の分析ノートが図1枚のために外へ出る）。
- Consequences: [ADR-0016](../adr/0016-approval-before-external-send.md) の読みは広げない。図を送ることを「外部への送信に当たらない」とは書かない。
  パスと送り先を先に書き、分析者が番号で選ぶ形にする。指標は記録の名前でなく、分析設計に書いた説明で出す（人間の条件）。
  ターミナルの CLI では図が見えない。

### Decision: a-still-undecided-sentence-is-raised-when-the-question-it-names-is-analysed

- What: 前の回の「まだ決められないこと」を見直す文に上げる判定は、文が引用する問いの記録を読む。記録の本文がほかの論点の id を名指しするか、
  記録がほかの論点の発見元（`origin_event_id`）であり、その論点の進捗が分析済みなら、上げる。判定は `tree_io changes` の出力が返す。
- Why: 課題5（#348）。発見元だけで見ると、実データの論点ツリーの写し2つで 0 件だった（Background の表）。
- Criteria: 実データで当たること（人間の条件。PM のセッションで人間が答え、PM が伝えた）、コードが決めること（ADR-0072）。
- Affected modules: `skills/_shared/tree_changes.py`、テーマの振り返りの参照ファイル（案を作る段）。
- Alternatives considered: 発見元だけで見る（0 件）。対話エージェントが読んで決める（回ごとに揺れ、出力に無い条件になる）。
- Consequences: 名指しは記録の本文に論点の id が書かれているときだけ拾える。id を書かずに別の論点の話をした問いは拾えない。
  レポートの側（#348 の1つ目の案）は同じ判定を次の Epic で使う。

### Decision: the-theme-reflection-is-split-by-the-stage-before-it-is-rewritten

- What: テーマの振り返りの参照ファイルを、段（読む、案を作る、聞く、書く、書いた後、次の決定）ごとに分ける。38.1 が振る舞いを変えずに分け、
  後の Story は分けた置き場に書く。どのファイルも 400 行以下に保つ。
- Why: 課題8。`theme-answers.md` は上限まで 4 行で、この Epic は Step T3 を書き換える。
- Criteria: 書き換える前に置き場が決まっていること（Epic 37 の 37.1 と同じ順）、対話エージェントが通る段だけを読めること。
- Affected modules: `skills/analysis-reflection/`、Step を名前で指す `skills/analysis-auto/`。
- Alternatives considered: 書き換えながら分ける（振る舞いの変更と置き場の変更が同じ差分に混ざる）。上限を上げる（Epic 37 の US-5 の理由が消える）。
- Consequences: Story が1つ増える。判断6として、初版の承認で人間に確かめる。

### Decision: an-item-is-said-once-on-a-line

- What: 案の行に出す項目（まだ言えないこと、想定問答）は、同じ記録を引用するものを1つにまとめる。理由の文と項目が同じ記録を指すときも、1回だけ言う。
- Why: 判断5の見本で、同じ季節の話が「残っている」「まだ言えないこと」「聞かれたら困ること」と3回並んだ（人間の条件。PM のセッションで人間が答え、PM が伝えた）。
- Criteria: 読む量が増えないこと（#349「手順を軽くする」）、まとめ方をコードが決めること（ADR-0072）。
- Affected modules: 案の型（項目が引用を持つ）、画面の節、チャットの文を返す命令。
- Alternatives considered: 対話エージェントが書くときにまとめる（出力に無い条件になる）。
- Consequences: 「まだ言えないこと」の項目と想定問答は、引用を持つ。引用の無い項目は案に入らない。

### Decision: the-report-shows-the-strength-mark

- What: `skills/_shared/theme_report.py` を「触らない所」から外し、レポートに、主題の文の強さの印を出す。
  印の無い文には何も足さない。論点の節の文は印を持たない。#348 のレポートの側は今までどおり範囲外である。
- Why: 初版はレポートを範囲外として触らない所に置いた。人間が見本で、下の論点の文をどこまで言い切るかを選ぶ所が無いと指摘した（2026-12-02）。
  調べると、レポートは強さの印を主題の文のものも出さない。「示唆まで」と選んだ文が、レポートでは言い切りの文と同じに見える。触らない理由が消えた。
- Criteria: 選んだ強さが顧客に渡る文書で読めること（#349 の目的）。人間が決めた（PM のセッションで人間が答え、PM が伝えた）。
- Affected modules: `skills/_shared/theme_report.py`、`tests/test_theme_report.py`。
- Alternatives considered: レポートを次の Epic に回す（この Epic で選んだ強さが、渡す文書に出ないまま配布される）。
- Consequences: レポートの論点の節には印が無い。そこだけを読むと、主題で「示唆まで」とした話を、強く受け取られうる。
  論点の答えは調べて分かったことを書く所で、言える範囲は「注意すべきこと」と「まだ決められないこと」が持つ。

### Decision: the-holes-the-checks-do-not-close

この Epic の検査で止まらないもの。人間が実物の画面を読む段（FLOW-0019）と、実データで使う段で見る。

- 話す言葉が記録に残る文の言っていない原因・効果・比べ方を足すこと。判断5の見本では、文が「翌月も利用が続いていた」なのに、
  「示唆まで」の話す言葉が「つながっていそう」と因果に変わり、検査に通った。手順に「足さない」と書き、画面では話す言葉を記録に残る文のすぐ隣に並べる
  （人間の条件）。
- 隣の文が数を言わず、話す言葉だけが数を言うこと。話す言葉は隣の文の引用を借りて検査するので、引いた記録に在る数なら通る（38.7。人間が読む段で見る）。
- 「言える」を選んで警告が出るとき、案の理由（「理由: …」）は出ない。理由が項目と違うことを言っていても、「言える」を選んだ人には見えない。「示唆まで」か「まだ言えない」を選べば出る（38.7）。
- 想定問答の問いの文と、何を調べれば言えるかの文は、下書きの検査を通らない。顧客の問いと調べ方は、記録に無い数を含んでよいので、検査に通すと正しい文を拒む。
  問いの文に、記録に無い数を事実のように書くことは止まらない（38.7。人間が読む段で見る）。
- 想定問答と「まだ言えないこと」がどの文に関わるか（`bears_on`）は対話エージェントが書く。結びを書き忘れた項目は、警告を出さない。
- 話す言葉と想定問答の答えに、記録に無い勧めを書くこと（#195 と同じ穴）。
- つないだ話し方が、主題の問いに答えようとして、記録に無い勧めや結論を足すこと。主題が「先に試すか」のような問いでも、書けるのは、どこまで言えるかまでである。
  強さの印の無い変えない文を、つなぐときに強めることも止まらない。印の無い文は文のとおりに言う。
  38.7 の後に人間が読む段と、実データで使う段で見る。
- 数字の無い言い過ぎの文に「言える」を選ぶこと。記録からの案と警告は出るが、止めない。
- 「言える」の文から印だけを外した文と、「言える」の文を「注意すべきこと」にした文は、弱まった文に数えない（Story 38.2 のレビュー）。
  画面は強さを選ばせるので、印だけを外す道は手で書いたときに限る。
- 文も印も同じで引用だけを差し替えた文と、2つの文を1つにまとめたときの片方は、対にならないので弱まった文に数える。余計に見せる側に倒れる。
- `rejected` の検証を引いて「検証仮説のとおり」と書いた文。検証の上限は判定の有無だけを見る。選ぶときに、引いた検証の判定を文に並べて見せる。
- 「言い過ぎに見える」の判定は対話エージェントの読みで、回ごとに揺れる。強さの印のある文は上げない。
- 論点の答えの文は強さの印を持たない。言い過ぎに見える前の文を、選んだ印で覚えられるのは主題の文だけである。
  論点の答えの言い過ぎに見える文は、弱めた案が変わる文として出る。分析者がもとの文を残すと言うと、次の回にまた案が出る（#312 は、論点の答えでは残る）。
- アップロードしたページは話す言葉と想定問答を持たない。スマホの Artifact では強さは押せるが、画面の全部は読めない。
  スマホで全部を読んで選ぶ道はチャットである（US-5）。

### Decision: the-glossary-column-says-what-is-shown-today

- What: 「分析者に見せる言葉」の列は、用語の表の末尾に置く。値は、skill と画面とレポートが今出している言い方から取り、新しい言い方は作らない。
  「そのまま使う」の後ろの括弧には、所によって違う言い方（レポートでは「分析」など）を書ける。分析者に出していない語は「使わない」とし、
  言い換えには、同じことを今どう出しているかを書く。plugin の開発だけで使う語（引き継ぎの試行、正解の鍵、試行の記録）は、出す所が無いと書く。
  閉じた Epic の表のうち用語でない言い回しは、「Words shown to the analyst」の表に写す。用語の行（主題の版、振り返りの回）は列に移す。
  用語集の表が Epic 34 の DesignDoc の表と同じであることを見ていたテストは消す。
- Why: 用語集が正本になると（ADR-0083）、閉じた DesignDoc との一致を守るテストは、言い方を直す Epic を止める。
- Criteria: 既存のテストが「初出」を5番目のセルとして読む（`tests/skills/test_tree_upload_structure.py`）。
  今出していない言い方を作ると、人間が読んでいない言葉が増える（ブリーフの「表を見て決まらない言葉を作らない」）。
- Affected modules: `docs/UBIQUITOUS_LANGUAGE.md`、`tests/docs/test_canonical_docs.py`、`scripts/export_yomiyasu_words.py`
- Alternatives considered: 列を「初出」の前に置く（既存のテストを直す所が増えるだけなので採らない）。出していない語も「そのまま使う」にする
  （内側の語が画面に出ても、38.12 のテストが落ちないので採らない）。
- Consequences: 内側の語がそのまま出ている所（verdict、cell、terminal status、journal など）も、今の言い方として列に残る。直すかは、人間が一覧を読むときに決める。
  例外: リスクレベルだけは、今の `/premortem` の表（`HARD_BLOCK` などの値を出す）でなく、人間が選んだ言い方を列に書いた。`/premortem` は、その表を書き換える Epic で直す。

### Decision: a-claim-that-becomes-undetermined-is-weakened-whatever-its-mark

- What: 文の変化の `weakened` は、「これまでわかっていること」が「まだ決められないこと」になった文を、前の印に関わらず数える。
  US-2 の AC 5 が挙げる「言える」と印の無い文に加えて、「示唆まで」から「まだ決められないこと」になった文も入る。
- Why: AC 5 の列挙には「示唆まで」からが無い。列挙のとおりに書くと、印の無い文を下げれば弱まったと出て、「示唆まで」の文を下げても出ない。
  規則は「前が `claim` で、後が `undetermined` か、対が無いか、言えるから示唆までになった」の1つで足りる。
- Criteria: 弱めた文を見分けられること（US-2 の目的）。場合分けを増やさないこと（共通ブリーフ）。決め手は後者で、列挙より条件が1つ少ない。
- Affected modules: `skills/_shared/tree_changes.py`（`_is_weakened`）、`tests/test_tree_changes.py`。
- Alternatives considered: AC の列挙のとおり、「示唆まで」からを数えない（条件が1つ増え、理由を説明できない）。
- Consequences: 38.9 が全文を出す文が、列挙より1つの場合だけ増える。

### Decision: the-tree-page-shows-the-strength-mark-with-the-same-word

- What: 論点ツリーの HTML の答えの文にも、レポートと同じ関数（`tree_words.strength_mark`）で強さの語を出す。
  ページの言葉の説明に1文を足し、違反の言葉に `stated-without-verdict` を足す。
  答えの変化（`EvidenceChange`）は、強さだけが変わった文を今ある「言っていることが変わった」（`reworded`）に入れる。種類も見出しも足さず、
  その説明文に「どこまで言い切るか（言える・示唆まで）」を足す。上の論点の答えが変わった回（`reworded_in`）も同じ規則で付く。
- Why: レポートだけに出すと、同じ文がページでは言い切りの文と同じに見える（Decision `the-report-shows-the-strength-mark` と同じ理由）。
  違反の種類を足したときに、その言葉が無いとページが作れない。
- Criteria: 同じ値を出す所が、同じ関数から読むこと（ADR-0072）。ADR-0079 の 4（「強さだけが変わった回」という表示は作らない）。
- Affected modules: `skills/_shared/tree_render_parts.py`、`skills/_shared/tree_words.py`、`skills/_shared/tree_read.py`（返す文から印の無い `strength` を省く）。
- Alternatives considered: ページは 38.5 に任せる（38.5 までの間、ページとレポートで同じ文の見え方が違う）。
- Consequences: 強さだけを変えた回は、ページの答えの変化の表と `tree_io changes` で「言っていることが変わった」に入り、前と後の文に語が付く。
  初めは「変わっていない」に入り、ページが事実でないことを言っていた（Story のレビューで見つけ、PM と決めた）。
  ページの説明の文は、人間が実物の画面を読む段（38.5 の後）で読む。

### Decision: the-shown-words-test-reads-only-the-shown-sentences

- What: 「使わない」の語を探す構造テストは、一覧（`tests/skills/_shown.py::SHOWN_FILES`）に挙げたファイルの、分析者に見せる文だけを読む。
  Markdown では「」の中、`"…"` と `` `…` `` のうち日本語を含むもの、言語の無い・`text`・`markdown` のフェンス、日本語で始まる行を読み、
  日本語で始まる見出し（`design-reflection.md` は見出しを問いとして見せる）も読む。front matter とほかのフェンス（コマンドとデータ）を読まない。
  Python では docstring を除いた日本語の文字列を読み、f-string と `+` でつないだ文は、同じモジュールの定数（型注釈つきも）で埋める。
  拒む語は、用語の表と言い回しの表で、見せる言葉が「使わない」で始まる行の名前（「（」より前）である。
  一覧は `tree_words.py` と `design-reflection.md` の2つで始め、一度落としてから通した。
  US-9 の AC 5 が挙げる語のうち、表に行が無かった4つ（この回、記録に残る文、記録からの案、根拠の記録）を「使わない」の行として足し、強さの用語の行も「使わない」で始めた。
  DesignDoc から移した行のうち、用語集に同じものがあった4行は1行にまとめた。
- Why: 手順の文（エージェントが読む）まで読むと、「この回」のような本書の語が手順にあるだけで落ちる。落ちる理由が分析者に見えないものになる。
- Criteria: US-11 の AC 3（一覧に挙げたファイルの、見せる文に出ない）。US-9 の AC 5。一覧は空で始めない（PM のブリーフ）。
- Affected modules: `tests/skills/_shown.py`、`tests/skills/test_shown_words_structure.py`、`docs/UBIQUITOUS_LANGUAGE.md`。
- Alternatives considered: ファイルの全文を読む（手順の語で落ちる）。除外の語を足す（否定や言い換えで抜けられるので採らない）。
- Consequences: 表のセル、HTML、行をまたいで割れた語、`.format()` と `%` で組む文は読まない。日本語で始まる英語の手順の行は見せる文として読むので、誤って落ちることはある（逆に抜けることはない）。`theme-ask.md` は今「この回」を見せる文に3か所持つので、
  書き直す 38.4〜38.6 が一覧に足す。一覧に足す手順は引き継ぎに書いた。

### Decision: a-result-is-set-aside-by-one-command-and-may-be-set-aside-again

- What: まだ使わない理由は `design_io not-used-yet --id {design_id}` が書く。理由は stdin の `{"content": "…"}` で渡す（`stop` と同じ形）。
  書けるのは、分析の段階が振り返り待ちか、まだ使わないの分析である。まだ使わない分析に付け直すと、後の理由を読む。
  「最後の結果より後」は時刻ではなく、journal の並びで読む。`design_io stage` は `not_used_reason` を返す。
  巡回が待たない段階は `OFF_THE_WALK`（終わった、止めた、まだ使わない）に置き、終わった分析の集合 `SETTLED` は変えない。
- Why: 確定は、まだ使わないを選んだ分析の数だけこの命令を呼ぶ。途中で止まって送り直したときに、既に印のある分析で拒むと、38.4 の手順に場合分けが要る。
  付け直しを受ければ、送り直しても同じ所に着く。集合を分けるのは、巡回と進捗で数え方が逆だからである（ADR-0080 の 5・6）。
- Criteria: 「止めた」と同じ形にし、新しい仕組みを作らないこと（PM のブリーフ）。手順に場合分けを足さないこと（共通ブリーフの「増やさない」）。決め手は後者。
- Affected modules: `src/insight_blueprint/models/analysis_stage.py`・`journal.py`、`skills/_shared/design_io.py`・`tree_read.py`。
- Alternatives considered: 振り返り待ちからだけ書ける（送り直しで拒む。後の回でもう一度まだ使わないを選ぶ分析にも、呼ばない場合分けが要る）。
  `SETTLED` にまだ使わないを入れる（論点が分析済みになり、聞いてきた答えを写せなくなり、分析者の答えも拒む）。
- Consequences: 付け直すたびに journal に出来事が1つ増える。前の理由は journal に残るが、ページと `stage` は後の理由だけを出す。
  印より後に、手で journal に出来事を書くと、結果が足されたと読み、振り返り待ちに戻る（結果の数え方は ADR-0061 の 6.4 のまま）。
  `tree_io report` の `unfinished_designs` は、まだ使わない分析を含む（`SETTLED` で数える。巡回の現在地とは数え方が違う。
  レポートがまだ使わない結果をどう言うかは、ADR-0080 の Negative のとおり決めていない）。

### Decision: no-step-is-entered-by-a-stage-the-walk-does-not-wait-for

- What: `/analysis-auto` の、段階ごとの入口の表と、まとめて任せた回の項目には、まだ使わないの行を足さない。
  構造テストが行を求める段階の集合を、「終わっていない段階」から「巡回が待つ段階」（`OFF_THE_WALK` の外）に変えた。
  巡回の現在地の表の `in_progress` と `concluded` の行には、まだ使わない分析の数え方を書いた。
- Why: 入口の表は `in_progress` の `design_ids` を段階で読む表で、まだ使わない分析はそこに並ばない。行を足すと、入らない入口を書くことになる。
- Criteria: 手順が、コードの出力に無い条件を言わないこと（ADR-0072）。
- Affected modules: `skills/analysis-auto/SKILL.md`、`tests/skills/test_auto_walk_structure.py`・`test_handover_round_structure.py`。
- Alternatives considered: 行を足して「入らない」と書く（テストは空でない入口を求めるので、うその入口を書くことになる）。
- Consequences: まだ使わない分析を後の回でどう出すかは、強さを選ぶ画面（38.4、38.5）が `StageReading` から読んで決める。

### Decision: the-choice-of-a-strength-is-its-own-enumeration

- What: 画面で選ぶ3つ（言える、示唆まで、まだ言えない）を `StrengthChoice` の列挙に持つ。文に残る印の `Strength`（2つ）とは別の型にする。
  Domain Model の図に `StrengthChoice` と `AnswerDraft` を足した（計画外の判断 1。PM が賛成し、図の変更は人間が承認した）。
- Why: 「まだ言えない」は印ではなく文の種類なので（ADR-0079）、`Strength` に足せない。文字列のままでは、案の型が選び方の重なりや欠けを拒めない。
- Criteria: 案の型が、選び方と文の対応を拒めること（US-1 AC 4）。`Strength` の2つの値の意味を変えないこと（ADR-0079）。決め手は前者。
- Affected modules: `src/insight_blueprint/models/proposal.py`、`skills/_shared/tree_words.py::CHOICE_WORDS`、`docs/ARCHITECTURE.md` の図。
- Alternatives considered: `Strength | None` で表す（`None` が「印なし」と「まだ言えない」の2つの意味になる）。
- Consequences: 選び方の語は `CHOICE_WORDS` の1か所。`StrengthChoice.mark()` が印への対応を持つ。

### Decision: a-result-is-shown-by-what-the-design-says-it-compares

- What: 結果の行の指標の説明は、分析設計の `metrics[].comparison` を使う。`comparison` のある指標だけを値と件数つきで出し、
  無い指標は「分析 X のほかの指標 N 個は、下の分析ノートで見る。」と数で出す。指標の名前（`target`）は出さない。新しい欄は足さない（計画外の判断 2。PM が決めた）。
- Why: US-1 AC 3 は「指標は分析設計に書いた説明で出す」と言うが、分析設計に説明の欄は無い。在る欄で、分析者が書いた文は `comparison` だけである。
- Criteria: 欄を足さないこと（「増やさない」）。識別子を分析者に見せないこと（US-9 AC 5）。
- Affected modules: `skills/_shared/strength_screen.py::_analysis`。
- Alternatives considered: `target` を出す（識別子が画面に出る）。説明の欄を足す（分析設計の型と手順が変わる）。
- Consequences: 検証の分析の `comparison` は判定の基準の文で、そのまま出る。`comparison` を書かなかった分析は、分析ノートへの入口だけになる。

### Decision: the-questions-of-a-sentence-are-read-from-its-cites

- What: 案の文に `node_id` を持たせない。画面の「論点 … を調べた、分析 … の結果から書く文です」と、たたんで置く論点の答えは、文の引用から導く。
  分析設計は引用の event id から、論点はその分析設計を結んだ論点（`QuestionNode.design_ids`）から取る。2つ以上の論点に当たるときは「論点 A「…」と論点 B「…」を調べた、…」と並べ、
  論点の答えも論点ごとにたたんで置く（レビューで見つけ、PM が決めた）。
- Why: `node_id` を保存すると、引用と食い違う値を書ける。合成の論点ツリーで、別の論点の id を入れた案が通り、画面が偽の文を出した。
- Criteria: 保存した値を検査する決まりを足さないこと。画面の文が偽にならないこと。`design_ids` を保存せず引用から導く、と同じ考え方。
- Affected modules: `src/insight_blueprint/models/proposal.py::ProposedSentence`、`skills/_shared/strength_screen.py::screen_of`。
- Alternatives considered: `propose` が「文の引用は全部、その論点の答えが引用している」を確かめる（決まりが1つ増え、2つの論点にまたがる文を書けない）。
- Consequences: 同じ論点が2つの文のもとになると、その論点の答えは両方の文の下に出る。「まだ使わない」は最初の所にだけ出る。

### Decision: the-gathered-text-names-the-round

- What: まとめた文の1行目に、案が書く回を入れる（「GYM の主題への答えを更新する案（2回目の振り返り）への返事」）。レビューで見つけ、PM が決めた。
- Why: 文の番号だけでは、どの案への返事かが分からない。案を書き直す前に開いたページから貼ると、番号が別の文に当たる。
- Criteria: 確定（38.4）が、案の回と照らして拒めること。
- Affected modules: `skills/_shared/strength_screen.py::gathered_head`。
- Alternatives considered: 足さずに 38.4 に任せる（照らす材料が無い）。
- Consequences: 同じ回の中で案を書き直した場合は見分けられない（下の穴）。

### Decision: a-review-is-asked-for-on-the-screen-and-holds-the-round

- What: レビューを勧めた分析の行に「先にレビューを受ける」を置く。押すと、画面の全部の選び方と「今回はまだ答えに使わない」が押せなくなり、
  まとめた文は1行目と「{id} の結果は、答えを更新する前にレビューを受ける」だけになる。もう一度押すと元に戻る。勧める文は、理由と、何のレビューかを言う。
  「確定の前に /analysis-review を受けて」の文は消した。ADR-0078 の 16 と US-1 の AC 3 の「選ぶものは足さない」を、人間の判断で改めた
  （2026-12-02。人間が実物の画面を読み、PM が A'（この形）と B（文を直すだけ）を比べて見本を見せた。人間の言葉は「このA'で行こう！」）。
- Why: 人間が画面を読んで「『レビューを受ける』とはどういうレビューか」「この画面からレビューを受けられないのか」と指摘した。
- Criteria: 人間の2つの疑問に答えること。レビューと一緒に選んだ強さが、案の書き直しで消えたように見えないこと。前のページでまとめた文の番号が、書き直した案の別の文に当たらないこと。決め手は後の2つ（強さの行を出さないので、消えるものも、当たる番号も無い）。
- Affected modules: `skills/_shared/strength_screen.py`（文）、`skills/_shared/tree_render_strength.py`（ボタンと script）、ADR-0078 の 16、用語集。
- Alternatives considered: A（レビューの行と強さの行を同じ文に入れる。選んだ強さが残らない）。B（ボタンを置かず、文だけ直す。手間が減らない）。
- Consequences: 記録は増えず、分析の段階も足さない。38.4 は、レビューの行を含む返事を受けたら答えを書かずに `/analysis-review` を回し、後で案を書き直して画面を出す。
  レビュー中か差し戻しの分析が答えのもとにあれば確定しない（差し戻しの分析は終えられないので、確定が途中で止まる）。

### Decision: why-a-result-is-left-out-is-said-where-the-answer-below-cites-it

- What: 案の文が引かなかった今回の結果の理由（`left_out`）は、別の一覧にせず、たたんだ論点の答えの、その結果を引く文に
  「主題の答えのもとにしなかった理由: …」と添える。「今回の分析結果のうち、答えのもとにしなかったもの N件」の節は消した。
  `left_out` の欄と、`propose` が数えて照らす所は変えない（PM が決めた。人間の指摘「同じ結果が2か所に出る」への直し）。
- Why: `left_out` に入る結果は、どれも論点の答えが引用している（数え方のもとが、論点の答えが引いて主題が引かない結果だから）。
  一覧にすると、たたんだ論点の答えと一覧の2か所に同じ結果が出る。
- Criteria: 同じことを2回言わないこと（人間の判断）。勝手に落とした結果が無いかを分析者が確かめる手がかり（理由）を残すこと。決め手は、両方を満たすこと。
- Affected modules: `skills/_shared/strength_screen.py`（`ChangedBelow.left_out`、`left_out_line`）、`skills/_shared/tree_render_strength.py`、ADR-0078 の 4、US-1 の AC 3。
- Alternatives considered: 主題に文が無い論点の下書きが引く結果だけを一覧から除く（残りは2か所に出る）。
  論点の下書きが引く結果を全部除く（一覧がいつも空になり、理由が画面から無くなる）。
- Consequences: 件数は出ない。言い回しが1つ増えた（用語集に行を足した）。次に人間が画面を読む段（38.7 の後）で読む。

### Decision: the-verdict-on-the-screen-is-the-verdict-word-alone

- What: 画面の判定は、分析ノートの状態の言葉（`status_word`）をそのまま出さず、判定の語（支持、棄却、結論できず）だけを `design_note.verdict_word` から取る。
  「言える」を選べない理由は「…判定していないからです（いまの判定: 結論できず）。」、判定の行は「分析 {id} の判定: 棄却」。判定がまだ無い分析では括弧を付けない
  （人間の指摘「コロンが重なる」への直し。PM が形を決めた）。
- Why: 「（いまの状態: 検証仮説の判定: 結論できず）」はコロンが2つ続き、読みにくかった。
- Criteria: 語は分析ノートと同じものを使うこと。
- Affected modules: `skills/_shared/design_note.py::verdict_word`、`skills/_shared/strength_screen.py`。
- Alternatives considered: 状態の言葉をそのまま出す（初めの形）。
- Consequences: レビュー中や分析中の検証は、理由の文に状態を出さない。

### Decision: the-holes-the-strength-screen-does-not-close

Story 38.5 のレビューで見つけ、塞がなかった穴。決まりを足さずに塞げないものを、ここに残す。

- 案を書いた後に検証の判定が付いても、案を書き直すまで、その文の「言える」は選べず、理由の行も出ない（案に「言える」の文が無い）。
  レビューの後は画面を出し直す（案を書き直す）ので、手順（38.4）が `propose` をもう一度呼ぶ。逆（判定が外れる）は命令では起きないが、画面は今の判定で「言える」を止めて理由を出す。
- 同じ回の中で案を書き直すと、前のページでまとめた文の番号が別の文に当たる。まとめた文は回だけを持つ（38.4 に申し送る）。
- 同じ文を2回足す案、今の主題の答えにある文と同じ本文を足す案は、通る。
- 主題を書き直しても（`revise_root`）回は進まないので、同じ回の案の画面が出続ける。
- 案のファイルが壊れていると、ページ全体が出ない（論点ツリーのファイルと同じ扱い）。
- 形の合わない引用（分析設計の id として読めないもの）は、違反ではなく例外になる（`tree_io answer` と同じ）。
- 案を書いた後に記録へ足した結果には、主題の答えのもとにしなかった理由が付かない（数えるのは `propose` のときだけ）。

### Decision: the-screen-replaces-the-questions-before-writing-and-the-overstated-question-stays

- What: 見立ての問いと、書く前の問い（勧める結果、勧めなかった結果、前に見せた結果、下書き、直した所）は、強さを選ぶ画面に置き換える（ADR-0078 の 1・4・5）。
  言い過ぎに見える前の文の問い（残す・弱める・落とす）だけは、今の問いのまま、案を書く前に残す（38.8 が画面に上げるまで）。主題の文には「落とす」を出さない。
  38.6 までの間、ページを開けないホストでは、まとめた文と同じ形でチャットに書いてもらう。
- Why: 38.4 が確定を作ると、古い問いと画面の2か所で同じことを聞くことになる。言い過ぎに見える文の扱いは 38.8、書いた後の出力は 38.9 の範囲である。
- Criteria: ADR-0078 で決まっていることに合うこと。後の Story の範囲を先取りしないこと（PM が答えた、2026-12-03）。
- Affected modules: `theme-ask.md`、`theme-draft.md`、`theme-reflection.md`、`tests/skills/` の構造テスト。
- Alternatives considered: 古い問いを残して確定だけを足す（ADR-0078 の 1 に合わない）。
- Consequences: 画面に無い注記と並びは、38.8・38.9 が足すまで書く前には出ない（下の穴）。構造テストは、画面に置き換わった問いの 53 件を消し、残る規則の 12 件を新しい節に付け替え、確定と巡回の 27 件を足した。

### Decision: the-confirmation-is-one-command-of-tree-io

- What: 確定で答えを書くのは `tree_io confirm --theme T` の1つの命令である。stdin に返事の回（`round`）、文ごとの強さ（`choices`）、まだ使わない分析（`set_aside`）、見立て（`view`）を渡す。
  案と選んだ強さから主題の答えを組み、まだ使わない分析を引く文を主題と論点の答えから外し、`answer` と同じ検査に通して書き、選んだ強さを案（`chosen`）に残す。
  返事の `round` が、案が書く回（案の `round` + 1）と違えば、比べた2つの回を言って拒む（まとめた文の1行目の回と照らす。38.5 の申し送り）。
  `--dry-run` は何も書かない。まだ使わないの印も、まだ求めない（見立てを確かめるのは、何も書く前である）。
  まだ使わないの印（`design_io not-used-yet`）と、探索を終える遷移（`design_io transition --target explored`）は別の命令のままで、手順が 印 → `confirm` → 遷移 の順に呼ぶ。
- Why: 初版の Sequence Diagram は「`answer` に渡す」と「案に選んだ強さを足す」を別の段にしていた。対話エージェントが主題の文を組むと、強さごとの文の選び分けと、
  まだ使わない分析を引く文の除外を、命令の出力に無い条件で手でやることになる。案を検査した道（`subject_draft`）で組めば、画面で読んだ文と書く文が同じになる。
- Criteria: 文がコードの出力に無い条件で出し分けないこと（共通ブリーフ）。同じ返事で回を増やさずにやり直せること（US-4 の AC 5）。返事の回を案と照らせること（PM の条件）。決め手は1つ目。
- Affected modules: `skills/_shared/tree_io.py::confirm`、`skills/_shared/tree_proposal.py`、`src/insight_blueprint/models/proposal.py`、`theme-write.md`。
- Alternatives considered: `tree_io answer` に組んだ答えを渡し、別の命令で `chosen` を足す（組むのが手になる）。印と遷移も `confirm` に入れる（`tree_io` が分析設計と journal を書くことになる。
  38.3 は印を「1つの命令で、付け直せる」と決めている）。
- Consequences: 答え（論点ツリー）と `chosen`（案）は2つのファイルで、間で止まると答えだけが書けている。同じ返事でやり直すと、答えは変わらず `chosen` だけが入る。
  別の選び方の返事は拒む。確定済みの案に別の選び方を渡しても拒む。`tree_io answer` は残る。

### Decision: the-position-says-when-the-screen-is-shown

- What: `tree_io position` は、決定があるとき、`ask_first` と `screen` を足して返す。状態（`state`）の値と意味は変えない。
  `screen` は、最新の決定が指す分析が全部走り終わり、振り返り待ちの分析があるか、この決定の回の案がまだ確定していないときに true になる（ADR-0078 の 10 と同じ条件）。
  全部の分析を止めた回は false のままである。`ask_first` は、振り返り待ちの分析のうち、仮説を判定する分析設計（検証の分析）と、計算の点検の記録に食い違いがある分析である（ADR-0078 の 9）。
  `ask_first` が空でない間は、`screen` は false である。
- Why: ADR-0078 の 10 は、出すかどうかを「巡回の現在地が値で返す」と決めている。`concluded` の意味を変えると、全部止めた回・検証だけの回・まだ使わないだけの回で、
  今ある状態の読み手を全部読み直すことになる。
- Criteria: ADR-0078 の 9・10 の文と食い違わないこと（PM の条件）。今ある状態の読み手を変えないこと。決め手は後者。
- ADR-0078 の 10 と照らした結果（どれも `tests/tree_io/test_screen.py` にテストがある）:
  「まだ使わないにした分析に後から結果が足された場面」は、その分析が振り返り待ちに戻るので true。
  「検証の分析だけの回」は、検証を先に1つずつ終えた後、案がまだ確定していないので true。
  「全部をまだ使わないにした回」は、確定が `chosen` を書くので false。「全部の分析を止めた回」は false。
  「答えが結果を引用したかでは見分けない」は、引用を読まず、分析の段階と案の `chosen` だけで決めている。
- Affected modules: `skills/_shared/tree_read.py`、`skills/analysis-auto/SKILL.md`（Step 1、Step 3 の 7・8）、`skills/analysis-auto/references/handover.md`（return、endings）、`theme-reflection.md`（Step T1）。
- Alternatives considered: `concluded` を「画面を出す」に読み替える。状態を1つ足す（`WalkState` の読み手が全部変わる）。
- Consequences: 決定より前に作った分析が載る論点は `undesigned_node_ids` に残るが、その分析が走り終われば画面は出る（合成の論点ツリーの通しで、出ないまま進めなくなるのを見つけて直した）。
  決定が指す論点に分析がまだ1つも無い間は、画面は出ない。計算の点検がまだ済んでいない探索は `ask_first` に入らないので、手順が点検を先に回す。

### Decision: a-round-that-changes-no-sentence-of-the-subject-still-ends

PM と子が決めた（2026-12-03。人間の指示で、ボードの人間の番までは PM と子が決める）。

- What: 主題の文が変わらない回を2つに分ける。
  (1) 論点の答えだけが変わる回は、案の `sentences` を0個で書く。画面は強さの選び方を出さず、論点の答えに書く文（開いた状態）と「今回はまだ答えに使わない」と見立ての欄だけを出す。
  見出しは「今回の分析結果で、論点への答えをどう更新するか」、チャットの問いと確定の説明も「論点への答えを書きます」と言う。まとめた文は1行目と、まだ使わない・見立ての行だけで、`confirm` の `choices` は `{}`。
  主題の答えは変わらないので書かれず（`unchanged`）、論点の答えだけが1つの回として書かれる。見立てがあれば主題の答えに1文足す。文も論点の答えの案も無い案は、型が拒む。
  (2) 何も変わらない回（`statement_changes` が空）は、画面を出さず、案も答えも印も書かない。振り返り待ちの探索を `explored` で終え、
  チャットに「今回の結果では、主題の答えも論点の答えも変わらない。結果は分析ノートで見られる。」と分析ノートの入口を出して、Step T5 へ進む。
- Why: どちらの回も画面と確定を通れず、振り返り待ちの探索が残って `screen` が true のままになっていた（レビューが再現した）。
- Criteria: 探索が振り返り待ちのまま残らないこと（US-4 AC 1）。分析者が確かめていない答えを書かないこと（US-4 AC 3）。選ぶものが無い所で選ばせないこと（PM）。決め手は1つ目と3つ目。
- Affected modules: `src/insight_blueprint/models/proposal.py`（`sentences` は 0..*）、`skills/_shared/strength_screen.py`（`heading`、`lead`、`once_pasted`）、`skills/_shared/tree_render_strength.py`、`theme-ask.md`。
  Domain Model の図は `RoundProposal "1" *-- "0..*" ProposedSentence` に改めた（`docs/ARCHITECTURE.md` も）。
- Alternatives considered: 何も変わらない回にも画面を出す（選ぶものも確かめる文も無い）。論点の答えだけの回を、画面を通さずに `tree_io answer` で書く（分析者が確かめる所が無くなり、AC 3 に反する）。
- Consequences: 何も変わらない回は案を確定しないので、次の決定まで `screen` は true のままである。振り返りに入り直すと、終える探索が無いまま同じ1行を言って Step T5 へ進む。
  論点の答えだけの画面でも、まとめた文の1行目は「主題への答えを更新する案」のままである（案の呼び名。`confirm` は回だけを読む）。たたんだ論点の答えは、この画面では開いて出す（読むものがそれだけなので）。

### Decision: a-proposal-says-which-decision-it-answers

PM と子が決めた（2026-12-03）。

- What: この回の案は、書いたときに論点ツリーが持っていた決定の数（`decisions`）を持つ。`tree_io propose` が書き、巡回の現在地は「今の決定の数と同じで、`chosen` がある」ときだけ、案を確定済みと読む。
- Why: 確定済みかを案の `round` で見ていた。何も書かない確定（全部まだ使わない）は回を進めないので、次の決定の後も前の案が確定済みに見え、画面が出なかった（レビューが再現した）。
  ADR-0078 の 10 は「案はどの決定の回のものかを持つ」と決めている。
- Criteria: ADR-0078 の 10 の文と合うこと。決定に id を足さないこと（論点ツリーのファイルの形を変えない）。決め手は後者。
- Affected modules: `src/insight_blueprint/models/proposal.py`（`decisions`、`confirmed_for`）、`skills/_shared/tree_io.py::propose`、`skills/_shared/tree_read.py::_before_the_screen`。Domain Model の図の `RoundProposal` に `decisions` を足した。
- Alternatives considered: 決定の `created_at` を持つ（古い決定には無いことがある）。決定に id を足す（論点ツリーの型と hook が変わる）。
- Consequences: 決定は追記だけなので、数で1つに決まる。`decisions` の無い古い案のファイルは読めない（案は回ごとに書き直すもので、配布前の形。書き直せば読める）。

### Decision: the-holes-the-confirmation-does-not-close

Story 38.4 で見つけ、塞がなかった穴。決まりを足さずに塞げないものを、ここに残す。

- 検証仮説に逆らう結果を「これまでわかっていること」で引く文の注記（ADR-0076）は、書く前の問いにあった。画面には無いので、書く前には出ない。
  38.7 が画面に戻す（PM が決め、38.7 のブリーフに書く）。
- 検査に通らず下書きから除いた文と、記録と合わなくなって外れる文の注記は、書く前には出ない（書いた後の Step T5 が言う）。
- 主題の文の「落とす」と、検査に通らず除いた主題の文は、案で表せない（案は足す文と書き換える文だけを持つ。38.8 の「外す」まで）。
  前の回の見立てを新しい見立てで置き換えることも、同じ理由でできない。
- 記録からの案（`proposed_strength`）をどう付けるかの決まりは、手順に書いていない（38.7 が話す言葉と一緒に書く）。
- 確定の3つの命令の途中で止まり、別の会話で再開すると、返事が手元に無い。答えまで書けていれば、下書きは何も変えないので、「何も変わらない回」の手順が残った探索を終える。
  印だけ書いて答えを書く前に止まったときは、まだ使わない分析を除いた案を書き直して、画面をもう一度出す。
- 同じ回の中で案を書き直すと、前のページでまとめた文の番号が別の文に当たる。まとめた文は回だけを持つ（38.4 に申し送る）。
- 同じ文を2回足す案、今の主題の答えにある文と同じ本文を足す案は、通る。
- 主題を書き直しても（`revise_root`）回は進まないので、同じ回の案の画面が出続ける。
- 案のファイルが壊れていると、ページ全体が出ない（論点ツリーのファイルと同じ扱い）。
- 形の合わない引用（分析設計の id として読めないもの）は、違反ではなく例外になる（`tree_io answer` と同じ）。
- 案を書いた後に記録へ足した結果には、主題の答えのもとにしなかった理由が付かない（数えるのは `propose` のときだけ）。

### Decision: the-chat-says-the-page-from-the-same-screen

- What: チャットの文は `tree_io chat` が、ページと同じ `StrengthScreen` と `strength_screen.py` の文の関数から組む。ページのボタンは返事の行（まとめた文と同じ形）になる。
  記録からの案は、強さを言った返事を `tree_io chat --with-reply` に渡した2回目の出力だけが出す。図は出力の `figures` が持つパスと送る前の1行を、番号を言われた1枚だけに使う。
  返事から確定の入力（`confirm`、`not_used_yet`）への変換は `tree_read.chat` の1か所に置き、`tree_io confirm` の入力の形は変えない。`--with-reply` の `set_aside` は id→理由で受ける。
  見せる文の位置の言葉は、ページとチャットのどちらで読んでも正しい言い方にする（「ほかの指標 N 個は、下の分析ノートで見る」から「下の」を落とした）。
- Why: US-5 の AC 1〜5。ADR-0072（言うかどうかと何を言うかは命令の出力が決める）。
- Criteria: 文が分かれないこと（AC 1。同じ値から両方を作るテスト）、理由の不足をコードが言えること、変換を手順に書かないこと（PM の条件）。
  PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `skills/_shared/strength_chat.py`、`strength_screen.py`、`tree_read.py`、`tree_io.py`、`theme-ask.md`、用語集。
- Alternatives considered: 案を1回目の出力に入れ、手順が選んだ強さで出し分ける（出力に無い条件で出し分ける形になる）。返事を `confirm` と同じ形（id の list）で受ける（理由の不足を言えない）。
  変換を手順に書く（ページの道とチャットの道で2つに分かれる）。
- Consequences: 位置の言葉を確かめた結果、ほかに直す所は無かった。`lead` の「下に3つ」「下の、論点の答えに書く文」はチャットでも後に並ぶので正しい。
  `GATHERED_DONE`、`note_link`、`set_aside_above` の「上の」「下の」はページにだけ出る。チャットでは返事の後に確かめる往復が1回増える（ページは押した直後に案を出す）。

### Decision: the-spoken-words-borrow-the-cites-of-the-statements-beside-them

- What: 話す言葉（`StrengthVariant.spoken`）は文字列1つで、引用を自分では持たない。検査では、その選び方の文の引用を合わせて付けた文として、下書きの検査に通す。
  変えない文の話す言葉は `RoundProposal.spoken_kept`（変えない文の本文 → 話す言葉）に置き、鍵は、今の主題の答えのうち案が書き換えない文の集合と一致しなければ拒む。
  あなたの見立ての文は言い換えないので、鍵に入れず、文のまま並べる。主題の変わる文が無い案は、話す言葉・想定問答・「まだ言えないこと」を持てず、画面にも出ない。
- Why: US-6 の AC 1・2・5、ADR-0081 の 2・9。38.4 から「38.7 が決める」と渡された、主題の変わる文が無い回の扱い。
- Criteria: 出る文がどれも下書きの検査を通っていること（ADR-0081 の 2）、話す言葉が、記録に残る文の言っていないことを足しにくいこと（判断5の人間の条件）、
  決まりと場合分けを増やさないこと（人間「複雑化させてしまっている」）。決め手は2つ目と3つ目。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `models/proposal.py`、`tree_proposal.py::spoken_lines`、`tree_io.py::propose`、`strength_screen.py`、`theme-ask.md`。
- Alternatives considered: 話す言葉が引用を自分で持つ（隣の文が引かない記録の数を足せる。書く量も増える）。変えない文の話す言葉を任意にする（「在れば話す言葉、無ければ文」の出し分けが増える）。
  主題の変わる文が無い回にも、変えない文の話し方だけ出す（画面の形が1つ増える）。
- Consequences: 変えない文が多いテーマでは、書く量が増える（PM は承知している。人間が、並べる形を残すと決めている）。
  隣の文が数を言わず、話す言葉だけが数を言うことは止まらない（穴の一覧）。Domain Model の図に `spoken_kept` が増えた。
  書き換える文の分析を「今回はまだ答えに使わない」にすると、もとの文が主題の答えに残る。主題への答え方は、その位置に、もとの文を文のとおりに出す（あなたの見立ての文と同じ扱い。レビューで見つけ、PM と子が決めた）。

### Decision: an-expected-question-bears-on-one-sentence

- What: 想定問答が関わる文は1つ（`bears_on` は番号1つ）。答えは、その文が持つ選び方ごとに1つずつ持ち、過不足は拒む。引用は問いに1つで、どの答えも同じ引用で検査する。
  「まだ言えないこと」の項目は答えを持たないので、複数の文に関われる。2つの文に関わる問いは、問いを2つに分けて書く。
- Why: US-6 の AC 1・3・4。答えを強さごとに先に作るには、組み合わせの数が先に決まっている必要がある。
- Criteria: 出る答えがどれも検査を通っていること、場合分けを増やさないこと。複数の文を許すと、答えは選び方の組み合わせごとに要り、全部は先に作れない。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `models/proposal.py::ExpectedQuestion`、`RoundProposal._items_bear_on_its_sentences`、`strength_screen.py`。
- Alternatives considered: 複数の文に関わる想定問答（「どの組み合わせの答えが無いか」の扱いが要る）。
- Consequences: 関わる文に強さを選ぶまで、答えは出ない（入る場所だけを示す）。関わる文が「今回は答えに書かない」になった問いは、答えの代わりにその旨を1行出す。

### Decision: the-warning-is-decided-by-the-link-alone

- What: 警告は、想定問答と「まだ言えないこと」の両方から出す。出すかどうかは、「言える」を選んだことと、その文に関わる項目が在ることの2つだけで決まる。
  「まだ言えないこと」を先に数え、同じ記録を引く項目は1つの行で1回だけ出す。だから、「まだ言えないこと」と同じ記録を引く想定問答は出ない。
  警告が出るとき、案の理由（「理由: …」）は出さない。想定問答の警告は「「言える」にすると、顧客や読者に聞かれたら答えに困りそうなこと「…」に抵触する可能性があります。」で、用語集に足した。
- Why: US-6 の AC 4、ADR-0081 の 5・7、Decision `an-item-is-said-once-on-a-line`。
- Criteria: 出すかどうかがコードの出力で決まること（ADR-0072）。理由の文は引用を持たないので、項目と同じ記録を指すかはコードで比べられない。見本（Version 9。人間が読んだ）は、警告が出るとき理由を出さなかった。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `strength_screen.py::_warnings`、`proposed_line`、用語集の言い回しの表。
- Alternatives considered: 「まだ言えないこと」だけが警告を出す（AC 4 の読み替えになる）。警告と理由の両方を出す（同じことを2回言う行ができる）。
- Consequences: 警告は確定を止めない。理由が項目と違うことを言っていても、「言える」を選んだ人には見えない（穴の一覧）。
  別の記録を引く項目が2つ関わる文では、警告が2つ並び、「「言える」にすると、」が2回出る。人間が読む段で見る。

### Decision: the-note-of-a-result-against-the-hypothesis-is-added-by-code

- What: ADR-0076 の注記は、コードが添える。分析設計の検証仮説に逆らう記録（journal の `metadata.direction` が `contradicts`）を、「注意すべきこと」以外で引く文に、38.4 より前と同じ括弧の言い回しで出す。
  出す所は、強さごとの記録に残る文と、たたんだ論点の答えのうち書くことになる文。消える文と前の文には出さない。ページとチャットは同じ関数（`against_note`）を使う。
- Why: 38.4 が下書きの並びの問いを画面に置き換えたとき、対話エージェントが括弧を添える所が無くなった。画面の文はコードが組むので、対話エージェントが添えると、出力に無い条件になる。
- Criteria: 出すかどうかがコードの出力で決まること（ADR-0072）、新しい言い回しを作らないこと（PM の条件）。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `strength_screen.py::against_note`、`tree_render_strength.py`、`strength_chat.py`、`theme-ask.md`、`tests/skills/test_evidence_direction_structure.py`。
- Alternatives considered: 対話エージェントが案に印を書く（書き忘れる）。
- Consequences: 構造テストは、手順の文に加えて、画面とチャットの出力を見る。話す言葉には注記を付けない（記録に残る文のすぐ隣に並ぶ）。

### Decision: a-sentence-raised-for-a-reason-stays-unless-chosen

- What: 見直す文は、案の文の欄 `raised_for`（`{kind: analysed_since | says_more, why}`）で表す。`tree_io propose` がコードの判定と照らす。
  `raised_for` のある文は、選ばなければいまの文が残り、まとめる前に足りないものに数えない（ADR-0078 の 15）。新しい結果も関わる文は `raised_for` を付けず、選ぶまで確定できない。
  調べ終えた文の判定は、主題のいまの答えの「まだ決められないこと」だけを見る。名指しは論点ツリーに在る論点の id との完全な一致で、自分の論点は除く。
  名指し先の論点に結んだ分析の記録を既に引く文は上げない。
  言い過ぎに見える文は、強さの印の無い `claim` だけを上げ、あなたの見立ての文は上げない。論点の答えの文は上げず、対話エージェントは勝手に弱めない。
- Why: US-7 の AC 3〜5。上げた文と、新しい結果で変える文をコードが見分けられないと、選ばなくてよい文が決まらない。
  「論点が分析済み」は一度真になると変わらないので、除く条件が無いと、選んだ後も毎回上がる。
- Criteria: 分析者が選ばない限り前の文が変わらないこと（AC 1）、上げるかどうかがコードの出力で決まること（ADR-0072）、同じ文を毎回聞かれないこと（US-7 の題）、決まりを増やさないこと（人間の条件）。
  決め手は ADR-0078 の 15 を欄1つで見分けられること。除く条件は、PM が実データの写しで数え、当たる文が 2 件のまま変わらないことを確かめた。
  PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `proposal.py`、`tree_changes.py`、`tree_read.py`、`tree_io.py`、`tree_proposal.py`、`strength_screen.py`、`theme-draft.md`、`theme-ask.md`。
- Alternatives considered: 欄を持たず、コードが画面で導く（言い過ぎの文と、選ばなくてよい文が決まらない）。どの論点の文も返す（論点の文は強さを選ばないので出す所が無い）。
  論点の文もたたんだ中で外せるようにする（ADR-0078 に無く、欄と入力が増える）。
- Consequences: `the-screen-replaces-the-questions-before-writing-and-the-overstated-question-stays` が残した問いは消えた。Step T5 の、書いた後に理由を言う文（用語集の「言い過ぎに見える文を弱めた・落とした後に言う理由」）は、
  手順のどこからも参照されなくなった（38.9 が扱う）。穴は `the-holes-the-statements-of-before-do-not-close`。

### Decision: a-kept-statement-is-taken-out-by-its-text

- What: 変えない前の文は、文の本文で名指しして外す。確定の入力は `removed: [本文]`、まとめた文とチャットの返事は「答えから外す文: 「…」」を1文1行。
  外せるのは、案が書き換えない今の答えの文だけ（あなたの見立ての文を含む）。外した文は案に残さない。`spoken_kept` の鍵は変えない。
  外すと主題の文が1つも残らないなら、確定が拒み、画面とチャットは足りないものとして言う。主題の変わる文が無い回にも、たたんだ中は出す。レビューを先に受ける間は押せない。
  前の回に見せて主題の答えのもとにしなかった結果は、件数の1行だけを、たたんだ文の下に出す（0 件なら出さない。ADR-0078 の 4）。
- Why: US-7 の AC 1・2。主題の文は、`replaces` も `spoken_kept` も本文で指している。番号で指すと、文の番号と2系統になり、案を書き直すと別の文に当たる。
- Criteria: 既にある形に合わせること、案を書き直したときに拒めること。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `tree_proposal.py`、`tree_io.py::confirm`、`tree_read.py::chat`、`strength_screen.py`、`strength_chat.py`、`tree_render_strength.py`、`theme-ask.md`、`theme-write.md`。
- Alternatives considered: たたんだ中の番号で指す。外した文を案に残す（確定は案を書いた回の答えの上に組むので、同じ返事のやり直しは残さなくても安全）。
- Consequences: チャットでは、分析者が一覧から文を写して返す。合わない本文は、足りないものとして言う。外した文は、弱まった文（`after` が無い）として `tree_io changes` が返す。

### Decision: the-holes-the-statements-of-before-do-not-close

38.8 が塞がない穴。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。

- 選ばずに残した見直す文は、次の回もまた上がる（調べ終えた文は、強さを選んで名指し先の結果を引くまで。言い過ぎに見える文は、対話エージェントがまた上げれば）。
- 見直す文と書き換える文は、その回は外せない（選ばなければ残る。外すなら、案から除いてもらってから）。
- 論点の答えの、言い過ぎに見える文と「まだ決められないこと」は、聞く所が無い（#312 は論点の答えでは残る。ADR-0078 の Negative）。分析者がチャットで直しを言えば、案を書き直す。
- 言い過ぎの理由（`why`）は検査に通さない（引用を持たない文）。
- 問いの記録が論点の id を書かずに別の論点の話をしていると、調べ終えた文に上がらない（Decision `a-still-undecided-sentence-is-raised-…` の Consequences のまま）。
- 上げる判定は、ページとチャットを組むたびに読み直す。案を書いた後に論点の進捗が変わると（名指し先の論点に新しい分析設計を結ぶなど）、上げた理由の行が論点の id を持たなくなり、確定はそのまま書ける。
  逆に、案を書いた後に分析済みになった論点の文は、次に案を書くまで上がらない。
- 新しい結果も関わる文に `analysed_since` を付けた案は拒めない（付けると、選ばなくても確定できる）。付けないのは手順の決まり（`theme-draft.md`）。
- 主題の答えに同じ本文の文が2つあると、外すとき両方が外れる（ページは印を付けた行だけを消す）。本文に改行や「」を含む文は、まとめた行から読み戻せず、確定が拒む。

### Decision: the-chat-after-writing-is-built-from-the-confirmed-proposal

- What: 書いた後のチャットの文は、`tree_io chat` が確定した案から組む（`confirmed_of` → `said_after_writing`）。主題の答えは全文、つないだ話し方、主題への答え方、下の論点は変わった文の数とページの入口、前の回より弱まった文と外した文は下の論点のものも全文。
  想定問答と「まだ言えないこと」はページだけが出し、チャットは出さない（AC 3 の「チャットにも同じ文を出す」は、つないだ話し方を指すと読んだ）。主題の答えの回は、その答えを書いた回を言う（下の論点だけを書いた回は、前の回のまま）。
  Step T5 は、確定した回ではこの `text` をそのまま出し、論点の答えを自分で並べない。画面を出さない回（何も変わらない回、止めた分析だけの回）は今の Step T5 の形のまま。
- Why: US-8 の AC 1〜3。つないだ話し方はページと同じ文でないといけない。対話エージェントが下書きから組むと、ページと食い違う。
- Criteria: ページとチャットが同じ値を同じ関数から出すこと（M1）。決め手は M1。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `strength_screen.py`、`strength_chat.py`、`tree_read.py::chat`、`theme-present.md`。
- Alternatives considered: 今の Step T5 の雛形を対話エージェントが埋める（つないだ話し方と弱まった文を、ページと別の所で組む）。
- Consequences: 用語集の 206（弱めた・落とした後に言う理由）は消え、「前の回より弱まった文」「答えから外した文」に置き換わった。

### Decision: the-statements-left-out-of-a-draft-are-said-before-writing

- What: 確定の道では、検査に通らず除く文は無いと読む（`tree_io confirm` は全部を書くか、何も書かない）。下書きから外した文は、案を書く前に、画面のパスと同じ段で対話エージェントが言う（`theme-ask.md` の 3）。US-8 の AC 2 の前半の読み替えで、AC の下に注記を1行置いた。
- Why: US-8 の AC 2。`tree_io propose` は違反を拒むので、外した文を案に残すと「違反のある文を持つ案」という今に無い形ができる。
- Criteria: コードの出力に無い条件で出し分けないこと（M1）、決まりを増やさないこと（W1）。決め手は W1。AC の読み替えだが、効果がこの Epic の道を出ないので ADR にしない。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `theme-draft.md`、`theme-ask.md`、`theme-present.md`。
- Alternatives considered: `propose` が外した文と違反を案に残す欄（`dropped`）を持つ（AC 2 を文字どおり守るならこちら）。
- Consequences: 書く前に外した文は、書いた後のチャットには出ない（穴に書いた）。

### Decision: the-confirmed-section-stays-until-the-next-proposal

- What: 確定で回を書いた案（`chosen` があり、論点ツリーがその案の次の回を持つ）があるとき、ページは強さを選ぶ節の代わりに「確定した主題への答えの話し方」の節を出す。中身は位置づけ1行、つないだ話し方（通ったとき）、選んだ強さの話す言葉、まだ言えないこと、選んだ文の想定問答。押すものは無い。次の案を書くと置き換わる。決定の有無では見ない。
  選ばずに残した見直す文は、話す言葉を持たないので今の文をそのまま出す。
- Why: US-8 の AC 3。顧客と話す場で読み返すために、確定の後も残す。
- Criteria: 今の箱の関数を、確定した選び方で呼ぶだけにすること（W1）。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `strength_screen.py::confirmed_of`、`tree_render_strength.py::confirmed_section`、`tree_render.py`。
- Alternatives considered: 選び方・記録からの案・警告も残す（確定の後に押せないボタンの出し分けが要る）。
- Consequences: ADR-0081 の 10「足す」は、通ったときに並べた形の上に足すと読む（両方出す）。

### Decision: the-connected-answer-is-written-once-by-its-own-command

- What: つないだ話し方は `RoundProposal.joined` に置き、`tree_io join --theme T`（stdin `{"text"}`）だけが書く。確定した案にだけ、1回だけ書ける。主題の答えの全部の文の引用を持つ主題の文として検査し、違反なら何も書かず exit 3。同じ文のやり直しは変えない。
  手順の順は `confirm` → `explored` → `decide` → `join` → `render` → `chat`。
- Why: US-8 の AC 3。ADR-0081 の 1「書くのは専用の命令だけ」を守る。書き直しを許すと、通るまで回す場合分けが要る。
- Criteria: 欄1つ、命令1つで済むこと（W1）。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。Domain Model の図の変更も PM が承認した。
- Affected modules: `models/proposal.py`、`tree_io.py::join`、`theme-write.md`、`tests/test_cli_stdin.py`。
- Alternatives considered: `tree_io propose` に確定済みの案への書き足しを許す（`propose` が案の全体を書き直す命令でなくなる）。
- Consequences: 通らなかった回は、並べた形だけを出す。

### Decision: the-next-decision-is-taken-with-the-strengths

- What: 画面は、次の決定を select 1つ（最初が「まだ決めない」）と理由の欄で受ける。選択肢はコードが最後の決定から導く（その論点と下の論点は深める、主題を除くほかの論点は親に戻る、最後に区切る）。まとめた文は「次に調べる論点: 親に戻る GYM-Q03（理由: …）」。
  `tree_io chat --with-reply` は返事の `decision` を選択肢と照らして返す。決定は答えを書いた後に `tree_io decide` で書き、`confirm` の出力の `decided`（案を書いた後に決定が書かれたか）が true ならやり直しで飛ばす。
  理由が記録に基づくときは、引用を付けて書く前に1回読み上げる（見立ての問いと一緒に）。引用の無い理由は聞かない。画面から受けた回は Step T7 で決定を聞き直さず、聞いてきた答えを1行で促すだけで待たない。
  主題そのものを見直すことと、複数の論点をまとめて任せることは画面に出さない（チャットで言えば今の Step T7 の道）。
- Why: US-8 の AC 5。強さの返事と次の決定を別々に聞くと、書いた後にもう1回止まる。
- Criteria: 同じ返事でやり直せること（M2）、決定は消せないこと（theme-decide.md、ADR-0058）。決め手は「決定は消せない」で、ADR-0058 を改めない。用語集 255 の言葉をそのまま使い、新しい語を作らない。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `strength_screen.py`、`strength_chat.py`、`tree_render_strength.py`、`tree_read.py::chat`、`tree_io.py::confirm`、`theme-ask.md`、`theme-write.md`、`theme-decide.md`。
- Alternatives considered: `confirm` が `decision` を受けて書く（入力と出力が1つずつ増え、図が変わる）。画面から受けた決定は `cites` なしで書く（記録に基づく理由も引用しなくなり、ADR-0058 を改める）。読み上げずに書く（分析者が確かめない引用が消せない記録に残る）。
  Step T6 を画面の前に動かす（画面を出すまでが長くなる）。
- Consequences: 次の候補の欄（Step T6）は書いた後のままで、次の回の決定に効く。何も変わらない回の後に `screen` が true のままなのは、次の決定を書けば閉じる。

### Decision: the-page-to-upload-is-written-apart-by-code

- What: `tree_io render --theme T --upload` が `{theme}_tree_upload.html` を別に書き、`/tree-upload` はそのパスを送る。送るページは、話す言葉、主題への答え方、想定問答、まだ言えないこと、警告と記録からの案の行（`proposed_line` の行ごと）、確定の後の節を持たない。選び方は残る。
- Why: US-8 の AC 4、ADR-0081 の 7。抜くことを手順に覚えさせない。
- Criteria: 送るページの中身をコードのテストで見られること。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `tree_read.py::render`、`tree_render.py`、`tree_render_strength.py`、`tree_io.py`、`skills/tree-upload/SKILL.md`、`docs/ARCHITECTURE.md`。
- Alternatives considered: 同じページを送り、CSS で隠す（ファイルには残る）。
- Consequences: 手元のページ（`{theme}_tree.html`）は今のまま全部を持つ。

### Decision: the-holes-the-page-after-writing-does-not-close

38.9 が塞がない穴。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。

- 書く前に下書きから外した文は、書いた後のチャットには出ない（言うのは書く前の1回）。
- つないだ話し方が通らなかった回は、書き直せない（次の回の案まで、並べた形だけ）。
- 次の決定の理由に付ける引用は、対話エージェントが選ぶ。画面は引用を受けない。
- 答えを書いた後、決定を書く前に止まって `/analysis-reflection` を頭から入り直すと、返事の決定は書かれない。書けるのは、同じ返事で *Send the answers* を頭から回し直したときだけ（`decided` で2回は書かない）。
  合成の論点ツリー（GYM）では、探索を `explored` にした後の `position` は `screen` が false で、Step T1 はこの回を「まだ揃っていない」と読む。
  確定の後は `tree_io chat --with-reply` が案を返さない（exit 1）ので、会話から返事の `decision` と `confirm` を失くすと、取り直す道は無い（`confirm` は 38.4 からの穴で、`decision` も同じ）。
- つないだ話し方を「1回だけ」書くのは、通った文にだけ効く。exit 3 の後に別の文を `join` すると書ける。書き直さないのは手順の決まり（`theme-write.md` の 5）だけである。
- スマホのチャットだけの分析者は、確定の後に想定問答と「まだ言えないこと」を読み返せない（ページだけが出す）。
- 次の決定のまとめた行は、ページの script（data 属性の言葉）とチャットの `next_line` が別に組む。言葉は同じ定数だが、形は2か所で持つ。
- 確定の前に `render --upload` すると、送るページに選ぶ画面（位置づけの文、選び方のボタン、次の決定の select）がそのまま入る。話す言葉そのものは入らないので AC 4 には反しない（PM が幅 375 で確かめたときに見つけた）。
- 返事の不足の規則4つ（強さ、気になる所、次の決定の理由、外すと文が残らない）と、答えの文が残るか（`stays`）の判定は、ページの script の `gather()` とチャットの `strength_chat.said_after` の2か所にある。片方だけを直すと、ページとチャットで、足りないと言う所が食い違う（ゲートのレビューの A2）。

### Decision: a-question-to-the-analyst-is-found-by-its-template

- What: 一覧のファイルで分析者に答えを求める問いは、必ず雛形（日本語の囲み）で書く。構造テスト（`tests/skills/test_question_shape_structure.py`）は、
  問いの文（「か」「ください」「？」で終わる文）を持つ雛形を問いと見て、1文目が何を決めるか（「…を決めます。」「…を確かめます。」「…を選びます。」）、
  どこかの文が答えると何が起きるか（「…と、…ます。」の形）を言うことを見る。地の文の「」に問いを書くと落ちる。
  今までエージェントが組んでいた問い（引数が無いとき、全部止めた回、見立てを先に聞く所、決定の読み上げ、T7、任せる前の確認、任せた後の確認、戻った分析の終え方）は、
  組んでいた文を雛形に書き出した。問いの数は変えない。
- Why: US-9 の AC 1。ADR-0077 の 3（構造テストが位置づけを見る）。
- Criteria: 後の Epic が一覧にファイルを足すだけで同じテストが効くこと（ADR-0082 の 3）。問い・段・選択肢を足さないこと（共通ブリーフ）。
  PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `tests/skills/_shown.py`（`shown_blocks`、`shown_inline`、`questions_in`、`missing_lead`）、一覧のファイル。
- Alternatives considered: テストが問いの一覧（ファイル、見出し、位置づけの文）を持つ（問いを足すたびに一覧を直すので、ADR-0082 の 3 に合わない）。
- Consequences: 雛形を置かず、英語の指示だけで聞く問いは見つけられない（穴）。テストは、問いの雛形の数が減っていないことを、ファイルごとの下限で見る。

### Decision: one-lead-for-each-reply

- What: 位置づけは、分析者が1回で答える単位ごとに1つ置く。分析設計の振り返りの3つの問いは1つずつ聞くので、雛形ごとに置き、2つ目と3つ目は並べたものを省く。
  戻った分析の終え方（3つを1回で聞く）と、T7 の聞いてきた答えと次の決定（2つを1回で聞く）は、1つの位置づけの下に並べる。
  終え方は分析設計の振り返りの言葉を写さないので、handover は何を決めるかと答えると何が起きるかだけを書き、並べたものは分析設計ごとの見出しで済ます。
- Why: US-9 の AC 1。ADR-0077 の 2（並べたものが無い問いでは省く）。
- Criteria: 文を増やしすぎないこと。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `design-reflection.md`、`handover.md`、`theme-decide.md`
- Alternatives considered: 問いごとに3つの部品を毎回置く（1つずつ聞く3つの問いで同じ説明が3回出る）。
- Consequences: design-reflection.md は 400 行の上限に届いた（US-10）。雛形の前後の空行を詰め、検証と探索の終え方の問いを1つの雛形にした。

### Decision: the-list-of-shaped-files-is-shown-files

- What: ADR-0082 の一覧は `SHOWN_FILES` 1つにする。要素は、ファイルか「ファイル#節の見出し」で、`analysis-auto/SKILL.md` は Gate policy の節だけを持つ。
  一覧に無い skill のファイル（`skills/*/SKILL.md` と `skills/*/references/*.md`。節だけを載せたファイルも数える）の数は、`tests/conftest.py` の
  `pytest_terminal_summary` が1行で出す。「見せる文が5つ以上ある」のテストは、ファイルごとから一覧全体の合計に変えた。
- Why: US-9 の AC 2。見せる文の少ないファイル（computation-check、theme-write、Gate policy の節）も一覧に入るため。
- Criteria: 一覧が1か所であること。守りのテストを緩めても、読み取りが壊れたら落ちること: md と py の読み取りをそれぞれ空を返すように壊し、
  合計のテストが落ちるのを確かめた（Red）。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `tests/skills/_shown.py`（`SHOWN_FILES`、`source_of`、`unshaped_skill_files`）、`tests/conftest.py`、`tests/skills/test_shown_words_structure.py`
- Alternatives considered: 数をテストの定数に持って合わなければ落とす（ファイルを足すたびに定数を直す手間が増え、「出す」より「固定する」になる）。
- Consequences: 数は出すだけで、増えても落ちない。

### Decision: a-view-is-not-sorted-by-what-it-says

- What: 見立ての欄は、次の打ち手に読める文でも見立てとして書く。エージェントは中身で振り分けない。次の決定は「次に調べる論点」の行からだけ取る（#336 の 4）。
- Why: US-9 の AC 4。ADR-0068 の 3（言い換えない）。
- Criteria: 場合分けと問いを足さないこと。見立ては書く前に1回確かめるので、分析者はそこで言い直せる。
  PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `theme-ask.md`（The view）
- Alternatives considered: 次の打ち手に読める見立てを、書く前に見立てか次の決定の理由かを聞く（問いが1つ増え、中身の判定をエージェントに持たせる）。
- Consequences: 次の打ち手を書いた見立てが、そのまま主題の答えの1文になりうる（分析者が書く前に確かめるときに直さない限り）。

### Decision: the-results-of-a-reason-keep-the-order-of-evidence

- What: 書いた後の出力（画面を出さない回の雛形）の `{reason}` は、`answer_changes` の `evidence` の並びのまま、全部を「、」でつなぐ。まとめない・並べ替えない・数えない（#336 の 6）。
- Why: US-9 の AC 4。確定した回の出力は 38.9 で `tree_io chat` が組むので、この雛形を使うのは確定しない回だけである。
- Criteria: 並べ方の決まりを足さないこと。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `theme-present.md`
- Alternatives considered: 種類ごとにまとめる（並べ替えの決まりが増える）。
- Consequences: 結果が多い回は理由が長くなる。

### Decision: a-tree-without-a-decision-is-told-at-step-t1

- What: 「最初に調べる論点がまだ決まっていない。/analysis-framing {theme_id} で決めよう」は、T7 から T1 の 5（`state` が `no_decision`）に移す（#336 の 8）。
  決定の無い木は T1 で抜けるので、T7 のその箇条には届かず、エージェントが決定を空けた回に当てていた。文は増やさない（移すだけ）。
  決定を空けた回は、38.9 の「The analyst may leave the decision open」と US-8 の AC 5 のままである。
- Why: US-9 の AC 4。
- Criteria: 手順が1つの読み方を持つこと。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `theme-reflection.md`、`theme-decide.md`
- Alternatives considered: T7 の箇条を残し、決定を空けた回には当てないと書き足す（届かない文が残る）。
- Consequences: #336 の 9（T3 の `{title}`）は、38.4 の後の T3 に `{title}` が無いので、構造テストで無いことだけを見る。

### Decision: the-driver-shapes-only-its-gate-table

- What: `analysis-auto/SKILL.md` で揃えるのは、Gate policy の表と、表の theme reflection の行が指す Step 3 の 8 だけにする。
  theme reflection の行は、止まる所を US-4 の AC 1 のとおりに言う: 画面への1回の返事（主題への答えをどこまで言い切るかの選択と次の決定）、記録を引く理由の決定と見立てを書く前の読み上げ、
  待たない聞いてきた答え、決定が拒まれたときだけの T7 の聞き直し（返事が空けた決定は空けたまま）、全部の分析を止めた回の T1 と T7。driver 自身の問い（Step 2 の最初の確認、premortem・notebook・catalog で止まる所）は #342 の残りに回す。
- Why: US-9 の AC 3。ADR-0082 の 2（「ゲートの表」）。
- Criteria: 一覧の範囲を表から本文に広げないこと。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `skills/analysis-auto/SKILL.md`
- Alternatives considered: 表に名前のある問いを全部、本文まで揃える（Step 2・3 の4か所に雛形と位置づけを足す）。
- Consequences: theme reflection の行は、委ねた skill の段を名指すだけの行（`OWNED_GATES`）でなくなった。行の言葉は T3 の手順と2か所で持つ。

### Decision: the-holes-the-question-shape-does-not-close

- What: 38.10 が塞がない穴を書いておく。
  - 雛形を置かず、英語の指示（「ask …」）だけで聞く問いは、構造テストが見つけない。一覧のファイルでは、雛形の数の下限で減らないことだけを見る。
  - 「答えると何が起きるか」は文の形（「…と、…ます。」）で見るので、形だけ合って中身の無い文も通る。
  - 続けて同じ問いを聞き直す所（足りない選び方、違反のある決定）は、元の問いの続きとして雛形を持たない。
  - 英語の指示だけで聞く所が、一覧のファイルに残る。どれも元の問いの続きか聞き直しである（handover のコメントの確かめと止める理由、design-reflection のデータに触れる前の確かめと向きの無い結果の項目、
    theme-ask の足りない選び方、theme-decide の違反の表）。
  - 表のセルの中の日本語は見せる文として読まない。`SHOWN_FILES` の Gate policy の節、computation-check、theme-write は読み取りが0件で、「使わない」語の検査は効かない。
  - `_DOES` は「…なら、…ます。」の形なら何でも通し、`_DECIDES` は語尾の形だけを見る。中身はレビューで読む。
  - 古いテストのうち、問いの文や Gate policy の行の文を写していたものは、仕様の変更として直した（`test_auto_walk_structure.py` の `OWNED_GATES` から theme reflection を外したほか7本）。
- Why: 共通ブリーフ（穴は決まりを足して塞がず、書いておく）。
- Criteria: PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: —
- Alternatives considered: —
- Consequences: 後の Epic が一覧にファイルを足すとき、英語の指示だけの問いが残っていないかを人が読む。

### Decision: the-confirmation-sets-aside-only-what-the-screen-offers

- What: `tree_io confirm` は、画面が出した分析だけを「まだ使わない」と認める。確定のときの条件は、案が引く分析のうち、段階が振り返りを待つか、まだ使わないのもの（`NOT_USED_FROM`、`tree_proposal.set_aside_offered`）とし、チャットと同じ言葉（`is not offered on this screen`）で断る。
- Why: ゲートのレビュー B1。`said_after` は画面が出した分析だけを認め、`chosen_of` は案が引く分析なら何でも認めていた。`--dry-run` では、終わった分析を外した下書きが通った。
- Criteria: 新しい決まりを足さないこと（ゲートの直しのブリーフ）。確定の前に印を付けるので、振り返りを待つ段階だけでは、印を付けた後の正しい返事を断ってしまう。PM と子が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `skills/_shared/tree_proposal.py::chosen_of`、`set_aside_offered`、`skills/_shared/proposal_io.py::confirm`。
- Alternatives considered: 画面の値（`set_aside_at`）を確定でも組む（印を付けた後は振り返りを待つ段階でなくなり、画面が何も出さない）。
- Consequences: 振り返りを待つ分析のうち、論点の答えの変わらない文だけが引くものは、画面は出さず、確定は認める（穴。案の作りでは、新しい結果は変わる文か `left_out` が引く）。

### Decision: spoken-kept-is-stored-as-a-list

- What: `RoundProposal.spoken_kept` を、変えない文の本文を鍵にした対応から、`SpokenKept`（`text` と `spoken`）の列に変える。同じ本文は2回持てない。本文から話す言葉を引くのは `RoundProposal.spoken_for` の1か所にする。`tree_io propose` に渡す形（本文 → 話す言葉）は変えず、`proposal_io.propose` が列に直す。
- Why: 実データで使ってみたとき、半角の空白を含む100文字ほどの本文を鍵にすると、`atomic_write_yaml` が鍵を次の行に折り返し、`_proposal.yaml` が読めなくなった。`propose` は成功を返し、`render` と案を読むすべての命令が落ちた。合成データの文には半角の空白が無く、テストでは起きなかった。
- Criteria: 本文の長さと文字に関わらず、書いた案が読み戻せること。プラグインが書く他のファイルの形を変えないこと。PM が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `src/insight_blueprint/models/proposal.py`、`skills/_shared/proposal_io.py::propose`、`skills/_shared/tree_proposal.py::spoken_lines`、`skills/_shared/strength_screen.py`。
- Alternatives considered: YAML の行幅を広げる（プラグインが書くすべてのファイルの書き方が変わり、さらに長い鍵では別の書き方になる）。
- Consequences: 案のファイルの形が変わる。Epic 38 はまだ配布していないので、古い形の案を読む道は作らない。Domain Model の図に `SpokenKept` が増えた（`docs/ARCHITECTURE.md` も）。

### Decision: the-analyst-runs-the-review

- What: 返事が「答えを更新する前にレビューを受ける」を選んだとき、対話エージェントは分析者に `/analysis-review {design_id}` を打ってもらう。レビューが終わったら、分析者が `/analysis-reflection {theme_id}` をもう一度打つ。`/analysis-revision` も同じにする。
- Why: 実データで使ってみたとき、手順の文は対話エージェントにレビューを回させていた。しかし、どの skill も `disable-model-invocation: true` で、Skill ツールに拒まれ、試行が止まった。
- Criteria: skill は分析者が打って始める（ADR-0005）。PM が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `skills/analysis-reflection/references/theme-ask.md`。
- Alternatives considered: `analysis-review` の `disable-model-invocation` を外す（ADR-0005 に反する）。
- Consequences: 設計の振り返りにも同じ形の行が1つある（Epic 37 で入った `/analysis-notebook`）。#371 に回した。

### Decision: a-review-is-advised-only-for-an-analysis-not-finished

- What: `tree_io propose` は、終わった分析（`explored` など、終わりの段階）を `review_advised` に入れた案を拒む。手順の文の目安にも「まだ終わっていない」を足す。
- Why: 実データで使ってみたとき、設計の振り返りで探索を終えた3つにレビューを勧め、分析者が選ぶと先へ進めなかった。`/analysis-review` は終わった分析を受け付けない（Step 2）。
- Criteria: ADR-0078 の 16 は「確定すると探索の分析は終わり、レビューできなくなる」と決めており、終わった分析へのレビューを前提にしない。PM が決めた（人間の指示で、ボードの人間の番まで任された。2026-12-03）。
- Affected modules: `skills/_shared/proposal_io.py::propose`、`skills/analysis-reflection/references/theme-ask.md`。
- Alternatives considered: `explored` の分析もレビューできるようにする（ADR-0078 の 16 と、`/analysis-review` の段階の移り方を変える）。
- Consequences: 終わった分析の結果は、レビューを受けずに答えのもとになる。レビューが要る結果は、設計の振り返りで探索を終える前に受ける（設計の振り返りの Step 4 の目安）。

### Decision: the-holes-found-at-the-gate

ゲートと実データで見つけ、Epic では塞がなかった穴。

- 主題に「言える」の文があり、それが引く分析設計の YAML が壊れていると、検査は例外で止まる（exit 2）。ほかの論点だけを書く `answer` も止まる（38.2）。案のファイルを hook が守らない件（#367）、`changes` が全ての分析設計を読めることを前提にする件（#368）と同じ根で、後の Epic で一緒に扱う。
- 「言える」の文から印だけを外した文と、「言える」の文を「注意すべきこと」にした文は、`weakened` に入らない。引用だけを差し替えた文と、2文を1文にまとめたときの片方は入る（38.2）。
- 結果の行は `comparison` のある指標だけを出し、実データでは半分以上の指標が出なかった（#370）。
- 図表へのリンクで飛んだ後、強さを選ぶ画面へ戻る道が無い（#369。人間が使ってみて言った）。
- 論点の答えだけが引く（たたんだ答えの側の）まだ使わない分析は、画面に分析の行が無いので、理由も出ない。
- スマホからは、手順の `open {path}` でページを開けない。試行ではページのファイルを送った。`tree_io render --upload` を手順で案内するかは決めていない。

### Cross-epic decisions (links to ADR)

- [ADR-0078: テーマの振り返りは、文ごとに強さを選ぶ1つの画面で聞く](../adr/0078-the-theme-reflection-asks-the-strength-of-each-sentence-on-one-screen.md):
  見立て、書く前、次の決定を1つにし、探索の分析は終え方を聞かない。ADR-0068 の 4、ADR-0069 の 5、ADR-0074 の 2〜4・7 を改める。
- [ADR-0079: 答えの文は、分析者が選んだ強さの印を持つ](../adr/0079-an-answer-statement-holds-the-strength-the-analyst-chose.md):
  `strength` の欄、新しい回として書くこと、検証の上限、弱まった文。
- [ADR-0080: まだ使わない分析は理由を残し、巡回を止めない](../adr/0080-an-analysis-not-used-yet-keeps-its-reason-and-does-not-hold-the-walk.md):
  分析の段階を1つ足す。ADR-0061 の 5・6 を改める。
- [ADR-0081: この回の案は1つのファイルに持ち、アップロードでは話す言葉と想定問答を外す](../adr/0081-the-proposal-of-a-round-is-kept-in-one-file-and-left-out-of-the-upload.md):
  案の置き場、確定の後の表示、ページの script。ADR-0063 の 7 を改める。
- [ADR-0082: 今ある問いは、その問いを書き換える Epic で形を揃える](../adr/0082-existing-questions-take-the-shape-in-the-epic-that-rewrites-them.md):
  ADR-0077 の Decision 4 を決め直す。
- [ADR-0083: 分析者に見せる言葉は、用語集が用語ごとに持つ](../adr/0083-the-glossary-holds-the-words-shown-to-the-analyst-for-every-term.md):
  Epic ごとの表をやめ、用語集の列と構造テストにする。

## Test Design Matrix

| Story \ Layer | Unit | Integration | E2E |
|---|---|---|---|
| 38.1 手順を段ごとに分ける | ✓ | —（SKILL の参照ファイルの文だけを動かし、コードは変えていない） | —（振る舞いは変えていない。分ける前と後の参照ファイルを行ごとに比べ、違いは見出しとリンク、各ファイルの頭の文、節をまたぐ参照の直し、問いの節へ動かした1段落（問いは1回だけ）だけだった。対話エージェントに手順を読ませては通していない） |
| 38.2 強さの印と決まり | ✓ | ✓ | —（選ぶ画面と手順は 38.5 以降。合成の論点ツリーで命令を通して確かめた） |
| 38.3 「まだ使わない」の段階 | ✓ | ✓ | —（選ぶ画面と確定の手順は 38.4・38.5。合成のシナリオ `lib-stages` で命令を通し、`stage`・`position`・`progress` の出力と、ページのカード、分析ノートの行を読んで確かめた） |
| 38.4 終える順と、確定の1回 | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。合成の論点ツリー（GYM）で、手順に書いた命令をその順に通した: 巡回の現在地 → 案 → ページ → まとめた文 → 見立ての検査 → 印 → 確定 → 探索を終える。同じ返事をもう一度渡して回が増えないこと、レビューを先に受ける返事で何も変わらないことも確かめた） |
| 38.5 この回の案と、強さを選ぶ画面 | ✓ | ✓ | —（ページを押すテストは CI に入れない。合成の論点ツリーのページを headless の Chromium（幅 375）で押し、選んだ内容が1つの文にまとまる所まで確かめた） |
| 38.6 チャットで選ぶ道と、図 | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。合成の論点ツリー（GYM）で、`tree_io chat` → 強さを言う返事で `--with-reply` → 番号で図1枚のパスと送る前の1行 → 出力の `confirm` を `tree_io confirm` に、の順に命令を通した） |
| 38.7 話す言葉、想定問答、まだ言えないこと、警告 | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。ページを押すテストは CI に入れない。合成の論点ツリー（GYM）で `tree_io propose` → `render` → `chat` を通し、ページを headless の Chromium（幅 375）で押して、警告、話す言葉、主題への答え方、想定問答の答えの出し分けを確かめた） |
| 38.8 前の回の文と、見直す文の判定 | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。ページを押すテストは CI に入れない。合成の論点ツリー（GYM。見直す文が2つある変種）で `tree_io changes` → `propose` → `render` → `chat` → `confirm` を通し、ページを headless の Chromium（幅 375）で押して、外すと主題への答え方から行が消えること、上げた文を選ばずにまとめられること、レビューを先に受ける間は印が押せないことを確かめた） |
| 38.9 確定の後の出力、アップロード、次の決定 | ✓ | ✓ | —（対話エージェントに手順を読ませては通していない。ページを押すテストは CI に入れない。合成の論点ツリー（GYM）で、手順に書いた `confirm` → `decide` → `join` → `render`・`render --upload` → `chat` をその順に通し、構造テストが手順の命令を実際に走らせる） |
| 38.10 問いの形を揃える | ✓ | —（文書だけで、つながる部品が無い） | —（命令の出力は変わらない。問いの雛形を一覧のファイルに書き出し、構造テストが位置づけと、地の文に問いが無いことを見る） |
| 38.11 用語ごとに、分析者に見せる言葉を決める | ✓ | —（文書だけで、つながる部品が無い） | —（分析者に出す文は変わらない） |
| 38.12 見せる言い回しの表、書き方の決まり、構造テスト | ✓ | ✓ | —（分析者に出す文は変わらない。一覧のファイルに「この回の強さを決めます」を足すとテストが落ちることを確かめた） |

完了時に ✓ を付ける。このマトリクスが Epic PR のレビューゲート。✓ と「—（理由）」の読み方は [ADR-0010](../adr/0010-skill-tdd-structure-tests.md)。
検証の道（US-2 の AC 4、検証の分析を引く文に判定を並べること）は、実データが届かないので、合成の記録で確かめる。

## Story Timeline

- 2026-12-01 — 判断1（範囲）: 人間が B に決めた。ほかの skill の #342 は次の Epic。
- 2026-12-01 — 判断2（順と回）: 人間が A に決めた（PM のセッションで人間が答え、PM が伝えた）。「まだ使わない」は分析ごとの答えで、段階を1つ足す。
- 2026-12-01 — 判断3（スマホでの結果と図）: 人間が B に決めた（同上）。本番と同じ形のページを Artifact に上げ、人間がスマホで図とボタンを確かめた。
- 2026-12-01 — 判断4（強さの記録）: 人間が A に決めた（同上）。issue の推奨（回を増やさない）とは逆で、新しい回として書く。
- 2026-12-02 — 判断5（画面の中身）: 人間が案の置き場も前の回の文の扱いも A に決めた（同上）。条件3つ（話す言葉に足さない、#348 の判定は名指しも見る、同じ項目を2回言わない）。
- 2026-12-02 — 判断5の見本（強さの画面を本番のページに入れて Artifact に上げた）: スマホでのコピーと貼り付けは、人間がまだ試していない。
- 2026-12-02 — 初版の全体の整合: 4か所を足した。案の文が引かなかったこの回の結果の出し方（ADR-0078 の 4）、画面の前に1つずつ聞く分析を巡回の現在地が返すこと（ADR-0078 の 10）、まだ使わない分析を使わないまま終える道（単独の振り返り。ADR-0080）、アップロードするページから想定問答を名指しする警告も外すこと（ADR-0081 の 7）。
- 2026-12-02 — 初版の見本を直して出した（合成の記録 GYM。コミットしない）: 警告を「「…」に抵触する可能性」の1行にまとめ、話す言葉を記録に残る文の隣に置き、下の論点の文にも「この結果はまだ使わない」を置き、次の決定に親に戻ると区切るを足した。検証の上限と判定の表示、アップロード用のページ、チャットの道は見本に無い。
- 2026-12-02 — 見本への人間のコメント（位置づけの文は語の省略が多く、意味が通らない）を反映した: 「分析者に見せる言葉」の表を、その文だけで読める言い方に書き直し、3つの選び方の説明を足し、US-9 に AC 5 を足した。見本も同じ言い方に直して出し直した。
- 2026-12-02 — 人間が見せる言葉を用語集に集める Story を波 1 に足すと決めた（このセッションで選んだ）: US-11、38.11、ADR-0083。「新しい Epic を始めるたびに言い回しへのフィードバックをしている」ため。
- 2026-12-02 — 見本への人間のコメント（下の論点の「まだ使わない」は、上で選ぶのと何が違うのか）を反映した: 同じ分析の選択が2か所に出ていた。まだ使わないの選択は分析ごとに1か所にし、US-1 の AC 2 を直した。
- 2026-12-02 — 見本への人間のコメントを反映した: 文ごとに、どの論点のどの分析から書く文かを、文の本文より前に置く。同じ結果から下の論点の答えに書く文は、その文の中にたたむ。下の論点の文をどこまで言い切るかは未決で、人間に聞いている。
- 2026-12-02 — 人間が下の論点の文の強さとレポートを決めた（PM のセッションで人間が答え、PM が伝えた）: 主題の文と同じ記録を引用する下の文に、主題で選んだ強さを当てる。「まだ言えない」のときは自動で変えず、全文を出して選ぶ。別の記録を引用する下の文は印なし。下にだけ文がある分析は、その文で選ぶ。レポートに強さの印を出す。起票時の決定 B（書く前に全文を見せるのは主題の文だけ）は、この2つの場面で変わる。
- 2026-12-02 — 初版の直し（PM が人間に示して伝えた）: まとめて任せた回の終え方の問いを 38.4 が直す。結果のレビューを先に受ける行を足す（US-13）。強さを選ばない文が残ったとき、検証だけの回、全部「まだ使わない」の回の動きを AC に書いた。話す言葉と警告を人間が読む段を 38.7 の後に足した。38.11 を2つに分けた。Story は 14 本。
- 2026-12-02 — 全体の整合をもう一度回した（上の2つの反映の後）: US-1 の AC 2、Scope、State Diagram、ADR-0078・0079・0083 を合わせた。
- 2026-12-02 — 決めて、取り消した（人間の判断。PM のセッションで人間が答え、PM が伝えた）: 下の論点の文に強さを当てること、レビューを先に受ける選択、変わる文が無い回の場合分け。人間の言葉は「どんどん複雑化させてしまっている気がしていて混乱している。本当は主題を論点に切って、それごとに探索や検証の分析を回し、論点に答えを出していって、主題がどこまで言えそうかをインクリメントしていくだけ」。話す言葉と想定問答は残した。
- 2026-12-02 — 骨組みを Background の先頭に書いた。強さを選ぶのは主題の文だけ。論点の答えは強さの印を持たない。レポートの印は主題の文だけに出す。画面を出す条件は「まだ答えを書いていない結果がある」の1つにした。確定で、「まだ使わない」を選んだもの以外のこの回の探索は全部終わる（起票時の合意「使った探索を終える」の読みを広げた。人間が決めた）。US-12・US-13 と Story 38.13・38.14 を消し、Story は 12 本。
- 2026-12-02 — 全体の整合をもう一度回した（削った後）: US-1・2・4、言葉の表、Stories、Scope、Domain Model、State Diagram、Sequence Diagram、Decisions、ADR-0078・0079 を合わせた。
- 2026-12-02 — 見本を削った形で出し直した（合成の記録 GYM。コミットしない）: 選ぶ欄は主題の文だけ。もとになった論点の答えは主題の文の下にたたんだ。レビューは勧める1文だけにした。headless の Chromium（幅 375）でボタンを押し、強さの選択、「今回はまだ答えに使わない」と理由、見立て、次に調べる論点が、まとめた文に出るまで通ることを確かめた。横のはみ出しは無かった。スマホの実機でのコピーと貼り付けは、まだ確かめていない。
- 2026-12-02 — 人間がスマホの実機で見本を確かめた: まとめた文のコピーとチャットへの貼り付けは問題ない。見本の内容も良くなった、と言った。
- 2026-12-02 — 人間が想定問答の前に、これまでの全体の結果を踏まえた顧客向けの主題への答え方を出してほしいと言った（このセッションで）: US-6 の AC 5 と ADR-0081 の 9 に入れた。変えない文と今回の文の話す言葉を並べる形で、新しい文は足さない。見本は Version 8。
- 2026-12-02 — 人間が確定の後に、主題の問いへ直接答えるつないだ話し方を1つ書くと決めた（このセッションで「書く」と答えた）: US-8 の AC 3 と ADR-0081 の 10 に入れた。選んでいる間のページは文ごとの話す言葉を並べた形のままである。
- 2026-12-02 — 人間が初版を承認した（このセッションで「承認」と答えた）: ADR-0078〜0083 を Accepted にした。Story は 12 本（38.1〜38.12）で、PM のセッションが起票する。
- 2026-12-02 — 承認の後に直した（人間の言葉は「入れて始める」。PM のセッションで人間が答え、PM が伝えた）: 3つ。レビューを勧める文は確定の前に受けると書く（「まだ使わない」を選ぶと、レビューは結果を足さないので画面に戻らなかった）。画面を出す条件に「全部走り終わってから」を戻し、見分けは案が確定済みかで見る（引用で見ると、引用しなかった検証の結果で同じ画面に戻り続けた）。つないだ話し方のもとは確定した後の主題の答えの全部にする（「選んだ強さの文だけ」では、変えない文が入らなかった）。Stories 表に issue 番号（#350〜#361）を入れた。
- 2026-12-02 — Story 38.11 completed: 用語の表の115語に「分析者に見せる言葉」の列を足した（そのまま使う 51、見せる言い方 37、使わない 27）。閉じた Epic 34〜37 の表の75行を今の skill と画面の文と照らし、どれも今も出ていることを確かめて、用語でない言い回しの62行を写した。列の空欄と、言い換えの無い「使わない」をテストが拒む。人間が「使わない」の一覧を読むのを待つ。
- 2026-12-02 — Story 38.1 completed: テーマの振り返りの参照ファイルを段ごとの6つに分けた（最長は `theme-ask.md` の 295 行）。`theme-answers.md` は無くなった。Step の名前と SKILL.md は変えていない。見立ては案を作る段の2つの節の間で聞くので、節を読む順番は `theme-reflection.md` の Step T3 が持つ。レビュー1本（バグ・セキュリティ、出力に無い条件、同じ値を出す所）: 文の抜けと並び替えは無し。ファイルをまたぐ参照のずれ4件、テストの穴2件、本書の表の誤り1件を直した。残した指摘: 見出し無しで写した手順の重複と、6行以内の手順をリンクの下に書き足すことは、前と同じくテストで見つからない。
- 2026-12-02 — 38.1 の見本と、人間が読む段を省いた（利用者から見える変化がない）。
- 2026-12-02 — Story 38.2: 弱まった文の数え方を1つにまとめた（PM が賛成し、人間に知らせる。人間が違うと言えば戻す）: 「これまでわかっていること」が「まだ決められないこと」になった文は、前の印に関わらず弱まったと数える。初版の列挙に無かった「示唆まで」からの文も入る。US-2 の AC 5 と ADR-0079 の 6 を直した。
- 2026-12-02 — Story 38.2: 強さだけが変わった文を、答えの変化の「言っていることが変わった」に入れた（レビューで見つけ、PM と決めた）。種類も見出しも足さず、説明文に「どこまで言い切るか（言える・示唆まで）」を足した。
- 2026-12-02 — Story 38.2: 書く前の問いで、強さの変化を「（どこまで言い切るか: {前} → {後}）」と出す行を手順の表に足した。表の語だけを、種類の行と同じ形で組んだ。「選んでいない」は、印の無い側の言い方（どこまで言い切るかを選んでいない文）から取った。人間が画面を読む段で見る。
- 2026-12-02 — Story 38.2 completed: 主題の「これまでわかっていること」の文に強さの印（`strength`）を持たせ、検証の上限（`stated-without-verdict`）、文の変化の強さの変化と弱まった文、レポートと論点ツリーの HTML の語を足した。US-2 の AC 4 のうち、画面が「言える」を選べなくする所は 38.5 が `tree_check.designs_without_verdict` を呼んで作る。合成の論点ツリー（GYM）で `tree_io answer`・`--dry-run`・`tree_check`・`render` を通して確かめた。見本と、人間が読む段は 38.5 の後に回す（選ぶ画面がまだ無い）。
- 2026-12-02 — 人間が言い回しの一覧（「使わない」27行）を読んだ: 指摘 2 件（今直した 2 件、後の Story で直す 0 件）。finding は「その分析でわかったこと」、リスクレベルはどうするかを理由と一緒に言う。
- 2026-12-02 — Story 38.12 completed: 本書の「分析者に見せる言葉」の表（43行）を用語集の言い回しの表に移し、本書には行の名前だけを残した。同じ行が用語集にあった4行はまとめ、言い回しの表で「この回」を言っていた3行を「今回」に直した。見せる文の書き方の決まり3つを用語集に、DesignDoc の雛形に1行を足した。「使わない」の語が一覧のファイルの見せる文に出ないことを構造テストが見る。一覧は2ファイルで始めた。レビュー1本（バグ、出力に無い条件、同じ値を出す所）: 見出しと `+` でつないだ文を読まない穴、用語集の中の「この回」、DesignDoc の表の見出しを見るテストの緩さを直した。出力に無い条件で出し分ける文は無い（記録からの案と警告の文は 38.5 以降で作る）。一覧の外で拒む語を見せているのは `theme-ask.md`（この回）だけ。
- 2026-12-02 — Story 38.3 completed: 分析の段階に「まだ使わない」（`not_used_yet`）を足した。理由は `design_io not-used-yet` だけが、印を付けて分析の journal に書く。理由の無い印と、結果の無い分析への印は拒む。印より後に結果が足されると、振り返り待ちに戻る。巡回の現在地はこの分析を待たず、論点の進捗は終わった分析に数えない。論点ツリーの HTML のカード、分析ノート、`design_io stage` は、同じ読み取り（`StageReading`）から段階と理由を出す。US-3 の AC 4 のうち、後の回の画面は 38.5 が同じ読み取りを使って作るので、チェックは 38.5 が付ける。合成のシナリオ `lib-stages` に、まだ使わない分析を1つ足した。見本と、人間が読む段は 38.5 の後に回す（選ぶ画面がまだ無い。ページに出る3つの言い回しは、用語集の言い回しの表に足した）。
- 2026-12-02 — Story 38.3 のレビュー1本（バグ・セキュリティ、出力に無い条件、同じ値を出す所）: 重大な指摘は無し。段階と理由が食い違う journal は作れなかった。直したのは5件で、ページの説明から「主題への」を外した（下の論点の文も止めるため）、journal の手順に「印より後の出来事は結果と読む」を足した、CHANGELOG の言い過ぎ、`tree_io report` のコメント、理由がエスケープされることのテスト。残した指摘: 分析者が見た後、命令の前に足された結果も一緒に使わないことになる（確定はエージェントが動いていないときに呼ぶので足さない）。結果のレビューが分析設計を持っている間は「後から調べ足せる」が当たらない。38.4 に渡す指摘: 途中で止まって再開した回で、まだ使わない分析の結果から下書きを作らないこと（`theme-reflection.md` の Step T1 の 5）。
- 2026-12-02 — Story 38.5: 計画外の判断は4件（`StrengthChoice` の列挙、結果の行の説明に `comparison` を使う、文の論点を引用から導く、まとめた文に回を入れる）。どれも PM に聞いて決め、Decisions に書いた。Domain Model の図に `StrengthChoice` と `AnswerDraft` を足した（人間の承認は PM が聞く）。
- 2026-12-02 — Story 38.5: バグ・セキュリティのレビュー1本。直した4件（「言える」を押せなくする所と理由の行を今の判定の1か所から出す、論点の答えだけが引く分析の「まだ使わない」をたたんだ答えの所に出す、「まだ言えない」の案に「まだ決められないこと」の文を求める、分析者が打った改行をまとめた文で空白にする）。塞がなかった穴は Decisions に書いた。HTML と script への差し込みは通らなかった。
- 2026-12-02 — Story 38.5 completed: この回の案（`RoundProposal`、`tree_io propose`、`.insight/themes/{theme}_proposal.yaml`）と、論点ツリーのページの強さを選ぶ節を足した。US-1 の AC 1〜5 と、US-2 の AC 4 の後半（画面が「言える」を選べなくし、理由を出す）。話す言葉・想定問答・警告（38.7）、前の回の文（38.8）、確定の後の表示と次の決定（38.9）、確定（38.4）、チャットの道（38.6）は作っていない。合成の論点ツリー（GYM）のページを幅 375 で押して確かめた。人間が実物の画面と言い回しの一覧を読む段は、この後。
- 2026-12-02 — Story 38.5: Domain Model の図に `StrengthChoice` を足すことを、人間が承認した（PM のセッションで人間が答え、PM が伝えた。人間の言葉は「足していい」）。
- 2026-12-02 — 人間が実物の画面と言い回しの一覧を読んだ（Story 38.5 の後。FLOW-0019）: 指摘 4 件（今直した 4 件、後の Story で直す 0 件）。
  「レビューを受ける」が何のレビューか分からない（勧める理由と、何のレビューかの文に直した。理由の文は人間のコメントで2回直した）、
  この画面からレビューを受けられない（「先にレビューを受ける」を置いた。A'。ADR-0078 の 16 と US-1 の AC 3 を人間の判断で改めた）、
  間違えて押した選び方を解除できない（もう一度押すと外れる）、「書き直す」より「更新する」がよい（見出し、冒頭、まとめた文の1行目）。
  PM が挙げた2点（検証の判定の行のコロン、同じ結果が2か所に出る）は、人間の答え待ちで触っていない。幅 375 で押して確かめた。
- 2026-12-02 — 人間が実物の画面と言い回しの一覧を読んだ（続き）: 指摘は合わせて 6 件（今直した 6 件、後の Story で直す 0 件）。足した2件は、
  「言える」を選べない理由の括弧でコロンが重なる（「（いまの判定: 結論できず）」と「分析 {id} の判定: 棄却」にした）、
  同じ結果が2か所に出る（答えのもとにしなかった結果の一覧をやめ、たたんだ論点の答えの、その結果を引く文に理由を添えた）。人間の言葉は「両方とも今直す」。
  「主題の答えのもとにしなかった理由: …」は新しい言い回しで、次に人間が画面を読む段（38.7 の後）で見る。幅 375 で確かめた。
- 2026-12-03 — Story 38.4: 見立ての問いと書く前の問いを画面に置き換え、言い過ぎに見える前の文の問いだけを案を書く前に残すと、PM が決めた（ADR-0078 の 1・4・5。38.8 まで）。
- 2026-12-03 — Story 38.4: 計画外の判断は2件（確定を `tree_io confirm` の1つの命令にする、巡回の現在地は状態を変えずに `ask_first` と `screen` を足す）。どちらも PM に聞いて決め、Decisions に書いた。
  Domain Model の図は変えていない（`RoundProposal.chosen` は初版の図にある）。`docs/ARCHITECTURE.md` の図に `chosen` を足して揃えた。
- 2026-12-03 — Story 38.4: 合成の論点ツリー（GYM）で、手順に書いた命令をその順に通した。見つけて直した2件: 見立ての検査（`confirm --dry-run`）が、まだ書いていない「まだ使わない」の印を求めて止まった。
  決定より前に作った分析が載る論点で、画面が出ずに進めなくなった。同じ返事をもう一度渡すと回は増えず、レビューを先に受ける返事では何も変わらなかった。
- 2026-12-03 — Story 38.4: バグ・セキュリティのレビュー1本（出力に無い条件、同じ値を出す所を所ごとに）。直した5件: 見立てが「まだ使わない」分析を引用したまま書けた（拒むようにした）、
  形の違う `choices` で落ちた、点検がまだの探索が画面へ直行する道があった（巡回の表に点検を先に書いた）、T1 の「それ以外は T2 へ」が走っている分析のある回も通した、
  古くなった説明（`position` と `tree_io` の docstring、巡回のゲートの表、handover の3か所）。塞がなかった指摘は Decisions の穴に書いた。`.insight` の外へ書かせる道は無かった。
- 2026-12-03 — Story 38.4 completed: 巡回の現在地が `ask_first` と `screen` を返し、テーマの振り返りは案を書いてページを出し、まとめた文を受けて、印 → `tree_io confirm` → 探索を終える、の順に確定する。
  US-4 の AC 1〜5。チャットで選ぶ道（38.6）、話す言葉と警告（38.7）、前の回の文と「外す」（38.8）、確定の後の出力（38.9）は作っていない。
- 2026-12-03 — Story 38.4: PM に送った3件を、PM と子が決めた。主題の文が変わらない回を2つに分けて直し（Decision: a-round-that-changes-no-sentence-of-the-subject-still-ends）、
  案にどの決定のものかを持たせた（Decision: a-proposal-says-which-decision-it-answers）。ADR-0076 の注記は 38.7 が画面に戻す。
  Domain Model の図を変えた: `RoundProposal` に `decisions` を足し、`ProposedSentence` との多重度を 1..* から 0..* にした（人間の承認の代わりに、PM と子が決めた）。
  合成の論点ツリー（GYM）で、論点の答えだけが変わる回、何も変わらない回、何も書かない確定の後の次の決定の3場面を通した。
- 2026-12-03 — 38.4 の見本と、人間が読む段を省いた（画面は 38.5 のままで、新しい見せる文はチャットの問い3つ。用語集の言い回しの表に足した。人間が次に画面を読む段（38.7 の後）で見る）。
- 2026-12-03 — Story 38.6: 計画外の判断は2件（「下の」を落とす、`--with-reply` の `set_aside` を id→理由で受ける）。PM と子が決め、Decision: the-chat-says-the-page-from-the-same-screen に書いた。Domain Model の図は変えていない（`FigureShown.file` は画面の値で、図に無い）。
- 2026-12-03 — Story 38.6 completed: ページを開けない分析者に、`tree_io chat` がページと同じ文と返事の形を出し、強さを言った後に案を出し、番号を言われた図1枚だけをパスと送り先を書いてから送る。返事は出力の `confirm` で確定する。US-5 の AC 1〜5。38.4 から先送りの見立ての扱いは、`theme-ask.md` の The view に入っていたので足していない。
- 2026-12-03 — Story 38.6: バグ・セキュリティのレビュー1本（出力に無い条件、同じ値を出す所を所ごとに）。直した7件: `--with-reply` がページでは集まらない返事（まだ使わない文への選択、無い番号、画面に無い分析の id、文字列でない理由）を完成として返した（ページと同じく使わない文の選択を落とし、ほかは拒む）、
  レビューを先に受ける返事が出力に載らなかった（`review` を返し、`confirm` を null にする）、論点の答えだけが変わる回で書いてよいかを聞く文が無かった、見立てが出力に無いのに手順が足させていた（返事に入れ、`confirm` に載せる）、
  型の違う返事が traceback になった、まだ使わない箱だけの分析の結果とレビューの行をチャットだけが言っていた。塞がなかったもの: 理由の足りない行の並びは、ページは画面の順、チャットは画面に出る順で揃えたが、返事の書き方の揺れ（「01」）は拒むだけ。
  ホストが図を送れるかは出力に無い（ホストの機能）。図のパスは `notebooks/` の外に出ない（ファイル名は検査済み）。書き込みは無い（`.insight` の hash で確かめた）。
- 2026-12-03 — 38.6 の見本と、人間が読む段を省いた（新しい見せる文はチャットの道だけで、用語集の言い回しの表に足した。人間が次に読む段（38.7 の後）で見る）。
- 2026-12-03 — Story 38.7: 計画外の判断は6件（話す言葉の形、変えない文の話す言葉の置き場、主題の変わる文が無い回、想定問答が関わる文の数、警告、ADR-0076 の注記を誰が添えるか）。
  実装の前にまとめて PM に送り、PM と子が決めた（人間の指示で、ボードの人間の番まで任された）。Decisions の4つに書いた。
  Domain Model の図を変えた: `RoundProposal` に `spoken_kept` を、`ExpectedQuestion` に `cites` を足した（人間の承認の代わりに、PM と子が決めた）。`docs/ARCHITECTURE.md` の図も揃えた。
- 2026-12-03 — Story 38.7: 合成の論点ツリー（GYM）で `tree_io propose` → `render` → `chat` を通し、ページを headless の Chromium（幅 375）で押した。
  横にはみ出さず、script の誤りも無かった。警告、話す言葉、主題への答え方、想定問答の答え、「今回は答えに書かない」ときの出し分け、まとめた文は、設計のとおりだった。
  話す言葉の例を読み、記録に残る文に無い原因・効果・比べ方を足した例は見つからなかった。
- 2026-12-03 — Story 38.7: バグ・セキュリティのレビュー1本（出力に無い条件、同じ値を出す所を所ごとに）。直した3件: 空白だけの話す言葉・問い・答え・項目を拒む、
  同じ文を2回指す「まだ言えないこと」を拒む、書き換える文の分析を「今回はまだ答えに使わない」にしたとき、主題の答えに残るもとの文が主題への答え方から消えていた（文のとおりに出す）。
  PM と子が決めた2件: もとの文は文のとおりに出す。想定問答の問いの文と調べ方は検査に通さない（穴の一覧）。
  触らなかった指摘: 「新しいことは足していません。」は、並べただけで文を足していないことを言う文で、並びはコードが組む（初版の見本と用語集の言い回し）。
  警告が出るとき理由が出ないのは決めたとおり。話す文の下書きが今の答えと全く同じだと検査が飛ぶ道は、文ごとに強さごとの話す言葉が要るので実際には通らない。
  レビューを先に受ける間、ページの主題への答え方と想定問答は中身が隠れる（チャットはその節を出さない）。エスケープの抜けと、ページとチャットの文の食い違いは、ほかに無かった。
- 2026-12-03 — Story 38.7 completed: 案が、強さごとの話す言葉、変えない文の話す言葉、想定問答（5つまで）、「まだ言えないこと」を持ち、`tree_io propose` がどれも引用を持つ文として検査する。
  ページとチャットは、話す言葉を記録に残る文のすぐ下に、主題への答え方を想定問答の前に出し、「言える」を選んだ文に関わる項目があれば警告を出す。ADR-0076 の注記が画面に戻った。US-6 の AC 1〜5。
  確定の後のつないだ話し方とアップロード（38.9）、前の回の文（38.8）は作っていない。この後に、人間が実物の画面と言い回しの一覧を読む段がある（FLOW-0019）。
- 2026-12-03 — 人間が実物の画面と言い回しの一覧を読んだ: 指摘 1 件（今直した 1 件）。分析者に見せる「顧客」を「顧客や読者」にした（人間の言葉: 「顧客や読者にしましょう。研究も射程に入っているので。」）。
  強さを選ぶ画面、ページの言葉の説明、チャットの問い、用語集を同じ規則で置き換え、言い回しは変えていない。「読」を分析ノートを読むことにだけ使う守りのテストは、名詞の「読者」を数えないようにした（PM と子が決めた（人間の指示で、ボードの人間の番まで任された））。
  Background とユーザーストーリーの文、ADR の「顧客」は変えていない。
- 2026-12-03 — 同じ段で人間が言ったこと（38.7 の実物。直したのは上の1件で、7a9767e）: 「言える」の警告が2つ並ぶ行と、まだ使わない文が書き換えるはずだった文をそのまま出す所は、このままでよい。
- 2026-12-03 — Story 38.8: 実装の前に、計画外の判断6つを PM に Decision Analysis の形で送り、PM が全部を推奨のとおりに決めた（PM と子が決めた。人間の指示で、ボードの人間の番まで任された）。
  Decisions の `a-sentence-raised-for-a-reason-stays-unless-chosen`、`a-kept-statement-is-taken-out-by-its-text`、`the-holes-the-statements-of-before-do-not-close`。
  Domain Model の図に `RaisedFor` と `RaisedKind` を足した（`ProposedSentence.raised_for` の形。PM が承認した）。
  用語集の「後で調べた「まだ決められないこと」を上げた理由」は、「この文が」を「いまの答えのこの文が」に直した（書き換えた後の文と読めるため）。
- 2026-12-03 — Story 38.8 completed: 強さを選ぶ画面とチャットが、変えない前の文をたたんで数を出し、文ごとに「答えから外す」を選べる。`tree_io confirm` とチャットの返事が `removed` を受ける。
  `tree_io changes` が、後で調べ終えた「まだ決められないこと」を `analysed_since` で返し、案が落とすと `tree_io propose` が拒む。言い過ぎに見える文は理由を添えて案の文に上げ、どちらも選ばなければそのまま残る。
  「残す・弱める・落とす」の問いと、その構造テストを消した。前の回に見せて主題の答えのもとにしなかった結果は件数だけ出す。US-7 の AC 1〜5。確定の後の出力（38.9）は作っていない。
  A' の確定を止める条件（レビュー中の分析を引く案）は 38.4 で済んでいた（`require_no_review`）。この後に、人間が実物の画面と言い回しの一覧を読む段がある（FLOW-0019）。
- 2026-12-03 — Story 38.8: バグ・セキュリティのレビュー1本（出力に無い条件、同じ値を出す所を所ごとに）。直した2件: 引用した問いの記録を、名指し先の論点の結果と数えて上げなかった（結果の引用だけを数える）。
  選んでいない見直す文の主題への答え方が、ページは「選ぶと、ここに入ります」、チャットはいまの文で食い違っていた（ページも、選ぶまでいまの文を出す）。
  穴に書いた3件（案を書いた後に進捗が変わったときの理由の行、新しい結果も関わる文に付けた `analysed_since`、同じ本文の文と改行を含む文）。エスケープの抜けは無かった。
- 2026-12-03 — Story 38.9: 実装の前に、計画外の判断7つを PM に Decision Analysis の形で送り、PM が全部を推奨のとおりに決めた（PM と子が決めた。人間の指示で、ボードの人間の番まで任された）。
  AC 2 の前半は読み替え（Decision `the-statements-left-out-of-a-draft-are-said-before-writing`）で、AC の下に注記を置いた。
- 2026-12-03 — PM が図の変更（`RoundProposal.joined`）を承認した。
- 2026-12-03 — Story 38.9 completed: 確定の後、ページは選んだ強さの話す言葉・想定問答・まだ言えないこと（とつないだ話し方）を次の案まで出し、`tree_io chat` は主題の答えの全文、変わった下の論点の数、弱まった文と外した文を出す。
  次の決定は強さと同じ返事で受け、答えの後に1回だけ書く（`decided`）。`tree_io join` がつないだ話し方を検査して1回だけ持ち、`tree_io render --upload` が話す言葉の無い送るページを別に書く。
- 2026-12-03 — Story 38.9: 合成の論点ツリー（GYM）で、画面 → 返事 → `confirm` → `explored` → `decide` → `join` → `render`・`render --upload` → `chat` を通した。送るページに話す言葉・想定問答・警告・まだ言えないこと・確定の節が無いことを確かめた。幅 375 の目視はしていない（Browser pane はローカルのファイルを静止画でしか開けない）。
- 2026-12-03 — Story 38.9: バグ・セキュリティのレビュー1本（出力に無い条件、同じ値を出す所を所ごとに）。直した4件: 空白だけのつないだ話し方が読めない案を書いた、下の論点だけの回で主題の答えに今の回の番号が付いた、次の決定の理由がチャットの行と `decision` で食い違った、`decide` が拒んだ決定を Step T7 が聞き直さなかった。
  穴に書いた3件（`join` の1回は通った文だけ、確定の後に返事を取り直せない、まとめた行の形が2か所）。エスケープと script の抜けは無かった。
- 2026-12-03 — Story 38.9: PM が幅 375 で4枚を確かめた。選ぶ前のページで次の決定の select がはみ出した（scrollWidth 381）ので、幅を箱に収めた。4枚とも 375 に収まることを確かめた。
- 2026-12-03 — Story 38.10: 計画外の判断7件を PM に DA で送り、7件とも推奨のとおりに決まった（`349-38.10-da-1.md`）。
  見せる文を5つ以上持つかのテストを一覧全体の合計に緩める前に、md と py の読み取りをそれぞれ空にすると落ちることを確かめた。
- 2026-12-03 — Story 38.10: 一覧のファイルの問いを、21 の雛形に書き出して、どれも何を決めるかを先に言う形に揃えた。38.4 の6つの Decision が2回ずつ載っていたので、2回目を消した
  （`the-holes-the-confirmation-does-not-close` だけ2つの中身が違った。dc113f9 で書き直した1回目を残し、書き直す前の2回目を消した）。
- 2026-12-03 — ゲートの直し: バグ4件（何も書かない確定の後の決定で古い画面が残る、止まった後の違反のある返事で強さだけが残る、貼った返事を対話エージェントが組む、「まだ使わない」を認める条件の食い違い）を Red から直した。1000 行を超えた3ファイルを `strength_words.py`・`proposal_io.py`・`strength_read.py` に分け、小さな重複（A3〜A8）とテストの補助関数（B5）を1か所に集めた。分析者に見せる言葉は変えていない。
- 2026-12-03 — 実データで使ってみた: 変えない文の本文が半角の空白を含んで100文字ほどあると、書いた案が読めなくなった。`spoken_kept` を本文と話す言葉の組の列で持つように直した（Decision `spoken-kept-is-stored-as-a-list`）。
- 2026-12-03 — 実データで使ってみた: findings 3 件（Epic で直した 3 件）。1件目は上の `spoken_kept`。2件目は、レビューを先にする返事で手順が対話エージェントに `/analysis-review` を回させていた件（Decision `the-analyst-runs-the-review`）。3件目は、終わった分析にレビューを勧めていた件（Decision `a-review-is-advised-only-for-an-analysis-not-finished`）。
  直した後、FRN の4回目を画面から確定まで通した（分析者は人間で、スマホから選んだ）。人間の感想は「全体に満足」。図表へ飛んだ後に戻る道が無い件は、人間の判断で #369 にした。
- 2026-12-03 — ゲートの直し: 後の回の画面とチャットが、まだ使わない分析の理由を出していなかった（US-3 の AC 4。38.3 が 38.5 に渡し、誰も作っていなかった）。案が引く分析がまだ使わないとき、その分析の結果の行に「前に「まだ使わない」を選んでいます」と理由（付け直したときは後の理由）を出す。理由はカードと分析ノートと同じ読み取り（`StageReading`）から読む。まだ使わないの選び方は、これまでどおり振り返り待ちの分析にだけ出す。言い回しは用語集の言い回しの表に足した。合成の論点ツリー（GYM）で確かめた。
- 2026-12-03 — 実データで通らなかった道: 調べ終えた「まだ決められないこと」の見直す文と、検証仮説に逆らう注記（FRN に当たる記録が無い。合成の GYM で 38.7・38.8 が確かめている）、言い過ぎの見直す文（エージェントが上げなかった）、チャットで選ぶ道（分析者がページで選んだ）、まだ使わない（分析者が選ばなかった）。レビューを先に受ける道は、finding 3 の直しで終わった分析には出なくなった。
- 2026-12-03 — PM が US-8 の AC 1〜5 にチェックを付けた。38.9 が作ってテストを持つが、チェックが付いていなかった。
