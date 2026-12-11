# ADR-0075: 書かずに検査する道は `tree_io answer --dry-run` に置き、見せる文はその出力から取る

## Status

Accepted

## Context

Epic 37（[#325](https://github.com/etoyama/insight-blueprint-skills/issues/325)、[DesignDoc](../design/epic-37-check-the-draft-before-asking.md)）の初版で決めた。
[ADR-0073](0073-a-checked-draft-may-be-shown-before-it-is-written.md) は、検査を通った答えの下書きを書く前に見せてよいと決めた。
そのためには、論点ツリーを書かずに検査する道が要る（[#315](https://github.com/etoyama/insight-blueprint-skills/issues/315)）。

比べる前提にした事実（`skills/_shared/tree_io.py` を読み、合成の論点ツリー `tests/_wide_tree.py` で試した）。

- `tree_io.answer` は、`_append_round` で候補の論点ツリーを組み、`_checked` と `check_tree` に通し、違反が0件なら `_save` で書く。
- `_save` だけを外した試作は正しい下書きに違反 0 件、記録に無い数を足した下書きに `number-not-cited` 1 件を返し、論点ツリーのファイルを変えなかった。
- `tree_io changes --with-answers` は、候補の論点ツリーを組むが journal と照らさない。docstring がそう約束している。
  Step T3 は根拠の一覧を作るために、見立ての文を除いた未完成の下書きでこの命令を呼ぶ。
- `tree_io changes` の `answer_changes` は、出来事ごとに前と後の文を返す。分析者に見せたいのは文ごとの前と後である。
  試作では現時点の答えと下書きの文の差分（両方に在る文の数、前だけに在る文、後だけに在る文）で導けた。
- [#279](https://github.com/etoyama/insight-blueprint-skills/issues/279) は、同じ変化を2つの導き方で出して、印と表が食い違った例である。

## Problem

- 課題1: 検査だけを呼ぶ道が無い。エージェントは `.insight` を写すか、検査せずに見せるか、書いてから見せる。
- 課題2: 見せる文の出どころが決まっていない。検査の前の文を出す命令の出力を見せたり、前と後を手で組んだりすると、検査した文と見せる文がずれる。
- 課題3: 見せた文と、書く文がずれうる。

扱わない範囲: 検査が何を数えるか（[ADR-0065](0065-ids-and-reflection-rounds-are-not-counted-as-numbers.md) のまま）。論点ツリーの決定を書かずに検査する道。

## Decision Analysis

| # | 基準 | 区分 | 分類 | 重み（決めた人） | 出典 |
|---|---|---|---|---|---|
| M1 | 判定は、書くときと同じ関数が出す | Must | - | - | [ADR-0072](0072-the-output-decides-what-the-chat-and-the-screens-say.md)、ADR-0073 の 2 |
| M2 | 本物の論点ツリーを書かない | Must | - | - | 課題1 |
| W1 | 見せてよい文が、検査を通った出力からだけ取れる | Want | 解決 | 高（Claude の推測。人間が推奨を採った） | 課題2 |
| W2 | 前と後の並びを、エージェントが手で組まない | Want | 解決 | 中（Claude の推測） | 課題2、#279 |
| W3 | コードと手順の変更が少ない | Want | 費用 | 中（Claude の推測） | - |

- 案A: `tree_io answer --dry-run`。入力は `answer` と同じで、保存だけをしない。違反が0件のときだけ、文ごとの前と後を出力に入れる。
- 案B: `tree_io changes --with-answers` の出力に `violations` を足す。
- 案C: `.insight` を写して `tree_io answer` に通すことを、手順に書く。コードは変えない。
- 何もしない。

| Must | 案A | 案B | 案C | 何もしない |
|---|---|---|---|---|
| M1 | 満たす | 満たす | 満たす | 道が無い |
| M2 | 満たす | 満たす | 満たす | 満たさない |

| Want | 案A | 案B | 案C |
|---|---|---|---|
| W1 | 違反があれば文が出ない。見せるかは、出力の値があるかだけで決まる | 根拠の一覧を作る呼び出しは、違反があっても値を返す必要がある。見せてよいかは、手順が `violations` を読んで決める | 写しの論点ツリーを読むかは手順に頼る |
| W2 | 出力に入る。コードが候補の論点ツリーから導く | 出来事ごとの前と後だけで、文ごとは手で組む | 手で組む |
| W3 | フラグ1つ、出力の鍵、テスト | 同じくらい。加えて「journal と照らさない」という約束と終了コードが変わる | 手順だけ。ただし、毎回 `.insight` を写して片づける |

- 差がつく基準: W1 と W2。
- 感度: W3 を高にすると案C になる。

| 案 | 起きうる悪い結果 | 抑え方 |
|---|---|---|
| 案A | 検査した入力と違うものを書く | 同じファイルを `tree_io answer` に渡すと手順に書き、構造テストで見る。`answer` もいつも検査する |
| 案A | 出力の鍵が増え、手順が鍵の意味を取り違える | 鍵は足すだけにする。違反があるときは文の鍵を null にし、手順は null かだけを見る |
| 案B | 検査の前の文を出す命令と、判定を出す命令が同じになり、手順がまた条件を持つ | 抑えにくい（ADR-0072 が避けた形） |
| 案C | 写しの置き場と片づけが、エージェントごとに違う | 抑えにくい |

## Decision

案A を採る（人間の判断、2026-11-29）。決め手は W1 である。

1. `tree_io answer` は `--dry-run` を受ける。入力は同じで、候補の論点ツリーを同じ関数で組み、同じ検査に通す。論点ツリーのファイルは書かない。
2. 出力は `answer` と同じ鍵（`round`・`root_revision`・`written`・`unchanged`・`violations`）を持つ。`written` は、書けば書くことになる論点である。
   `round` は、今の論点ツリーが持つ最後の回のままである。
3. 違反があれば終了コード 3、無ければ 0 を返す。呼び方や入力の誤りは、今までどおり 1 である。
4. 違反が0件のとき、出力は文ごとの前と後を持つ。書くことになる論点ごとに、変えない文の数、足す文、外す文、変える文の対を返す。
   違反があるとき、この鍵は null である。
5. 文ごとの前と後は、コードが候補の論点ツリーと現時点の答えから導く。同じ文かどうかは、`answer` が「変わっていない」と決めるのと同じ比べ方
   （種類・本文・引用・見立ての印が同じ）で決める。変える文の対は、前だけに在る文と後だけに在る文が、同じ出来事を引用するときに作る。
6. 手順（Step T3）は分析者に見せる下書きの文を、この出力からだけ取る。出すかどうかは、4 の鍵が null かだけで決める（ADR-0072）。
   前と後を手で組まない。
7. 手順は検査を通ったのと同じファイルを `tree_io answer` に渡して書く。
8. `tree_io changes --with-answers` は変えない。引用していない下の結果を返す命令のままで、出力の文は見せない。
9. 鍵と型の名前は、Story 37.2 が決める（初版の案は、DesignDoc の Domain Model の `DraftCheck`・`StatementChange`）。
10. 文の変化の無い論点（足す文、外す文、変える文の対がどれも無い論点。文の順番だけを入れ替えた下書きと、主題を見直した後に同じ文で書き直す下書き）は、
    4 の鍵に入れない。`written` は今までどおり、書くことになる論点を全部持つ。手順は、4 の鍵が空かどうかだけで、下書きの並びを出すかを決める
    （Epic 37 のゲートで人間が決めた、2026-11-29）。
11. 変える文の対は、何が変わるかを値で持つ（`changed`。本文、種類、見立ての印が付く・外れる、引用する出来事、引用の順）。
    手順は前と後を自分で比べず、この値を言葉に写す（ADR-0072。Epic 37 のゲートで足した、2026-11-29）。

## Consequences

### Positive

- 書かずに検査する道が1本になり、写しを作る工夫が要らなくなる。
- 分析者に見せる文は検査を通った出力にだけ在る。検査の前の文を見せる道が、手順から消える。
- 書くときの違反と、書かずに検査したときの違反が、同じ関数から出る。

### Negative

- 見せた下書きと同じものだけを書けるようには縛らない。手順が別のファイルを書いても、`answer` は検査を通れば書く。
  守り（記録に無い数と引用を書かせない）は落ちないが、分析者が見ていない文が書かれる穴は残る。呼び手が増えたら、入力の digest で縛ることを考える。
- 文ごとの前と後は、出来事ごとの答えの変化（`AnswerChange`）と別の導き方になる。同じ文かどうかの比べ方を `answer` と揃えることで、食い違いを抑える。
  順番だけを入れ替えた答えの扱い（#279）は、この ADR では決めない。
- 検査と書き込みの間に journal が変わると、通った下書きが書くときに拒まれることがある。そのときは、今の手順のとおりに直して検査し直す。
- `tree_io answer --dry-run` は書き込みのロックを取らず、論点ツリーのファイルと journal を別々に読む。2つは同じ時点のものとは限らない
  （Epic 37 の [Decision `the-draft-check-takes-no-write-lock`](../design/epic-37-check-the-draft-before-asking.md#decision-the-draft-check-takes-no-write-lock)）。
  今の手順で答えを書くのは `tree_io confirm` だけで、分析者の返事の前に `tree_io answer` を回すことは禁じている（`theme-ask.md`）。
  `confirm` は、この回の案を書いた後に別の書き手が振り返りの回を進めていれば拒む（[ADR-0081](0081-the-proposal-of-a-round-is-kept-in-one-file-and-left-out-of-the-upload.md)）。
  `tree_io answer` を直接呼ぶ道は振り返りの回を比べない。下書きの検査と書き込みの間に別の書き手が答えを書くと、分析者に見せた「前」と、書くときに比べる前の答えが違いうる。
  書く文が見せた文と同じになるのは、手順が検査したのと同じ下書きを渡すときだけで、コードは保証しない（この節の1つ目の項目）。違反は書くときにもう一度検査される。
  `confirm` の道にも穴が残る。この回の案は振り返りの回を持つが、主題の版を持たない。案を書いてから確定するまでに主題を見直すと、選んだ文が、分析者の見ていない主題への答えとして記録される。
  `DraftCheck.root_revision` は返すが、どの段も比べていない。
  先送りする直しは2つ。この回の案に主題の版を持たせて `confirm` で比べることと、検査した振り返りの回と主題の版を `tree_io answer` に渡し、違えば拒むことである。
  論点ツリーを書くのは対話エージェントだけなので（[ADR-0062](0062-only-the-dialogue-agent-writes-shared-records-and-read-to-write-is-locked.md)）、この2つのずれは、今は手順の外で命令を回したときにしか起きない。
  論点ツリーの書き手を増やすときに、先送りした2つを足す。コードの直しは #335 で追う（#335 のトリアージで足した、2026-12-12）。

## Alternatives considered

- **`tree_check` に、下書きを標準入力で受ける道を足す** — `tree_check` は書いた論点ツリーを読む命令で、候補の論点ツリーを組む関数は `tree_io` に在る。同じ組み方を2か所に置くことになる。

## Related

- Epic: [#325](https://github.com/etoyama/insight-blueprint-skills/issues/325)、[docs/design/epic-37-check-the-draft-before-asking.md](../design/epic-37-check-the-draft-before-asking.md)（US-3）
- Issues: [#315](https://github.com/etoyama/insight-blueprint-skills/issues/315)、[#277](https://github.com/etoyama/insight-blueprint-skills/issues/277)
- [ADR-0025](0025-cited-answers-checked-after-writing.md)、[ADR-0072](0072-the-output-decides-what-the-chat-and-the-screens-say.md)、[ADR-0073](0073-a-checked-draft-may-be-shown-before-it-is-written.md)
