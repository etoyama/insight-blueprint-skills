# /analysis-reflection — Show the next candidates and record the decision

Steps T6 and T7 of [the theme reflection](theme-reflection.md), kept here because they are
read only at the end of a round.

### Step T6: Show the next candidates

`tree_io candidates --theme {theme_id}` lists the next candidates: every node other than
the root that has no design linked to it or to a node below it. `[]` means every node is
started: say so and go to Step T7.

A candidate can carry three notes. Draft them where they help the analyst choose:

| Note | What it holds |
|---|---|
| `ask` | 人に聞く問い — one question to put to a person who knows what the data cannot tell (how a status is entered, when a rule changed, who decides) |
| `changes_if` | その答えで変わる判断 — what the analyst does next under each answer. Needs an `ask` |
| `known` | 分かっていること — what the catalog and the domain knowledge already tell about the node |

```bash
echo '{"ask": "本を確保してから実際に通知するまで、曜日によって手順は変わりますか",
  "changes_if": "変わるなら通知の時点を調べる論点に進み、変わらないなら開館日数の論点を深める",
  "known": "今の抽出表に送信日時の列は無い"}' | tree_io candidate --theme LIB --node LIB-Q03
```

- For `known`, read the data sources with `catalog_io list` (names, `schema_info`, tags) and
  the domain knowledge in `.insight/rules/`. `catalog_io list` leaves `connection` out, and
  the source YAML files are never opened instead
  ([ADR-0022](../../../docs/adr/0022-connection-reaches-only-the-notebook.md)).
  Never write a value of `connection` (a path, a host, a project id, a table location, a
  credential) into a note: the tree is read by every skill and shown in the HTML.
- Never put into `known` what you did not read in the catalog, the domain knowledge or a
  journal. The notes are not checked against the record, so a guess written there reads as a fact.
- A candidate needs no note. Write an `ask` only when a person, not the data, holds the
  answer. Do not invent a question to fill the field.
- `tree_io candidate` replaces the three notes of the node and keeps an answer that was
  already heard. It rejects a changed `ask` once an answer is recorded, because the answer
  answers the old question: leave such a node as it is.
- If the command exits non-zero, show stderr. Nothing was written.

Present the candidates:

```
── Next candidates ──
{node_id}  {question}
  寄与: {contribution}
  人に聞く問い: {ask}
  その答えで変わる判断: {changes_if}
  分かっていること: {known}
  聞いてきた答え: {answer}（{answered_by}、{answered_at}）
```

Leave out a line whose note is empty.

### Step T7: Record what the analyst heard and decided (KEEP gate)

When `/analysis-auto` runs this and `next_question` is in `delegation.gates`, read
*A delegated decision* below first: the decision may be the driver's. When the driver
replied to the screen for a delegated `strength` and `next_question` is not delegated, the
reply took no decision: ask it with item 2 of the question of every other round below and
its lead, and wait.

**A round confirmed on the screen.** The reply to the screen took the decision, or left
it open with `次に調べる論点: まだ決めない`, and *Send the answers*
([theme-write.md](theme-write.md)) wrote it: never ask it again (US-8 AC 5). When
`tree_io decide` refused the decision of the reply there (exit code 3 or 1), ask that one
decision again with item 2 of the question of every other round below and its lead,
and nothing else of it. Ask only for what was heard, and do not wait for it:

```
人に聞いた答えがあるかを確かめます。
書くと、その答えを、論点の候補の「聞いてきた答え」として記録します。返事を待たずに進みます。
人に聞いた答えがあれば、このチャットに書いてください。
```

When the analyst writes one, record it as **1. What they heard** below says. Then render
and suggest what to do next, as the end of this step says.

Every other round: this is a KEEP gate. Ask the analyst two things in one question, after
the candidates of Step T6, and wait for their answer:

```
次に調べる論点を決めます。人に聞いた答えがあれば、あわせて記録します。
いま調べている論点（{node_ids}）と、次の候補を上に並べました。
選ぶと、その決定を論点ツリーに書きます。決定は書いた後に変えられません。

1. 人に聞いた答えはありますか。あれば、どの論点の問いへの答えか、答えた人、聞いた日を書いてください。
2. 次はどれにしますか。深める（いま調べた論点の中へ進む）・親に戻る（ほかの論点へ移る）・区切る（ここで止める）・主題そのものを見直す（主題の問いか到達点を直す）。深めると親に戻るは、次の論点と理由を書いてください。区切るは理由だけを書いてください。
```

What each item takes is below.

**1. What they heard.** Ask whether they bring an answer to any `ask`, from this round or
an earlier one. For each answer, take the answer in the analyst's words, who answered, and
the date:

```bash
echo '{"answer": "金曜の夕方に確保した本は、月曜の朝にまとめて通知している",
  "answered_by": "予約担当の図書館員",
  "answered_at": "2026-11-20"}' | tree_io hear --theme LIB --node LIB-Q03
```

- Never fill `answered_by` or `answered_at` yourself, and never guess today's date for
  them. If the analyst leaves one out, ask for it; `tree_io` rejects an answer without both.
- The node must already have an `ask` (Step T6). Recording again replaces the answer.
- The answer stays on the candidate. It cannot be cited in a current answer until it is in
  a journal: when a design is made on that node, `/analysis-design` copies it into the
  design's journal as a `hearing` event.

**2. The decision.** Show the nodes the investigation is at: the `node_ids` of
`tree_io position --theme {theme_id}`, every node the last decision names. They are the
current nodes of the table below. Then ask which of the four the analyst
chooses, with the question above. For `deepen` and `return`, ask which node or nodes come next and why. The analyst
may choose several nodes to hand over together: `/analysis-framing` 4d, "Several nodes in
one decision", says which nodes go together and how the decision holds them. 区切る
closes the whole walk: every node the last decision names stops. A `close` takes the
`node_id` of `tree_io position`. Never ask which nodes to close, and never send
`with_node_ids` with a `close`: ask only why.

| `kind` | What the analyst chooses | `node_id` |
|---|---|---|
| `deepen` | 深める — keep investigating a current node or a node below it | a current node, or a node below one |
| `return` | 親に戻る — leave the current nodes for a parent or another branch | a node that is neither a current node nor below one |
| `close` | 区切る — stop here for now | the `node_id` of `tree_io position`; the other current nodes stop with it |
| — | 主題そのものを見直す — what was found shows that the root question itself, or its aim, asks the wrong thing | none |

```bash
echo '{"kind": "return", "node_id": "LIB-Q03",
  "reason": "数え方は定まった。次は通知が期限に間に合っているかを確かめる",
  "cites": ["LIB-H01-E01"]}' | tree_io decide --theme LIB
```

- Never choose the kind, the node or the reason yourself, unless the decision is delegated
  (*A delegated decision* above); the node of a `close` alone is
  not asked for: `tree_io position` gives it. Keep the reason in the analyst's words. You
  may lay out what each choice would lead to; the choice is the analyst's.
- `cites` holds the journal events the reason rests on (ADR-0058). When the reason rests on
  a result of the analysis or on an answer a person gave, find the journal event that
  records it among the journals read in Step T1 and put its id in `cites`. An event of any
  design linked to a node of the tree can be cited, not only one on the next node: the
  result of one node is often the reason to go to another.
- When the reason rests on no journal event (a deadline, a priority, a choice of where to
  begin), send the decision without `cites`. Never add a cite the reason does not rest on:
  a cite that only looks like backing misleads the reader more than none.
- Decisions are append-only: one that is written cannot be changed or removed. Before you
  send it, read the decision back to the analyst (kind, node, reason) and wait. The cited events are listed
  under it, a `hearing` event on the line of 人に聞いた答え; leave out a line with nothing
  to list. The analyst confirms that these are what the reason rests on, and may take
  one out or name another:

  ```
  書く前に、次の決定の中身を確かめます。
  次の決定と、理由の根拠にする分析結果を並べます。決定は書いた後に変えられません。
  よければ、この決定を論点ツリーに書きます。

  次に調べる論点: {深める | 親に戻る | 区切る} {node_id}（理由: {reason}）
    根拠にした分析結果: {content}
    根拠にした、人に聞いた答え: {content}

  この決定と根拠で、書いてよいですか。根拠を足す・外すときは、あわせて書いてください。
  ```

- Never send a `round`. `tree_io` sets it to the last reflection round, the one whose
  answers the analyst saw.
- `tree_io decide` checks a decision that has `cites` before it writes. Exit code 3:
  `violations` on stdout is not empty and `tree_io` wrote nothing. Show each violation to
  the analyst and ask again; send the decision once more only with their answer.

  | Violation `kind` | What to ask the analyst |
  |---|---|
  | `number-not-cited` | A number in the reason is in none of the cited events; the violation's `fix` says so. Ask whether another event records it (then cite that one too, a value to compare with such as "1を超える" included), or whether they say the reason again the way the record wrote the number, or without it. An id of a node, of a linked design or of its event, and the N of "N回目の振り返り" up to the current round, are not counted; a date and any other id are: ask for the reason without it |
  | `missing-event` | The cited id is not in the journal of its design. Cite the event you actually read, and read it back again |
  | `unlinked-design` | The cited event belongs to a design that is linked to no node of the tree. Ask whether the design belongs on a node (`/analysis-framing {theme_id}` links it), or take the cite out with the analyst's word |

- Never reword the reason yourself to pass the check, and never drop the `cites` to pass
  the check: a reason without cites is not checked, so that would hide the number instead
  of fixing it.
- Exit code 1: nothing was written. stderr says which rule the kind and the node broke
  (for example a `deepen` that leaves the current node), or that a cite is not an event id:
  show it and ask again. When stderr says a cited event id appears twice in its journal, or
  a journal cannot be read, asking again cannot help: report the message to the analyst and stop.
- The analyst may leave the decision open. Then write nothing and say that the tree keeps
  its last decision.

主題そのものを見直す is not a `kind`, and no decision is written for it: a decision names
the node to investigate next, and this choice names none. When the analyst chooses
主題そのものを見直す, go to `/analysis-framing {theme_id}` and run only its 4c, "The root
question or the aim", which shows the old and the new 主題 side by side and asks whether
to record the change as a revision of the 主題 (主題を見直す). From there, do not go on to 4d or 5b of that skill: 4d asks for the
next node, and this gate asks it. Never run `tree_io revise-root` from here, and never draft
the new 主題 before the analyst has said what is wrong with the current one. After the
revision, run `tree_io render --theme {theme_id}` and show its `path`, so that the page
shows the new 主題 (4c does not render it; 5c does, and it is skipped), then come back to
this gate and ask the decision again, now for the three kinds, with item 2 of the
question and its lead, but without 主題そのものを見直す: which node comes next under the
new 主題, and why. If the analyst then leaves the revision undone, the gate still stands:
ask which of the three they choose, or leave the decision open.

After a `hear` or a `decide`, run `tree_io render --theme {theme_id}` again and show its
`path`. Then suggest what to do next:

- After `deepen` or `return`: "次の論点の Framing Brief を出すなら /analysis-framing {theme_id}"
- After `close`, run `tree_io position --theme {theme_id}` again: the one read before the
  decision does not hold it. When its `closed_with_node_ids` is not empty, say first which
  nodes stopped with it, from that value: "一緒に任せた {node ids} も区切った。" Then:
  "区切った。再開するときは /analysis-framing {theme_id}"
- "主題か到達点を変えるなら /analysis-framing {theme_id}"
- "分析設計の結論を出すなら /analysis-reflection {design_id}"

### A delegated decision

When `/analysis-auto` runs this with `next_question` in `delegation.gates` and no
decision is written since the proposal (`decided` of `tree_io confirm` is `false`), the
decision is the driver's: take it as *The next node* of
[delegation.md](../../analysis-auto/references/delegation.md) says, and ask only what is
never delegated (`close`, 主題そのものを見直す). Write it with the `delegated` of its
judgment, and read nothing back:

```bash
echo '{"kind": "deepen", "node_id": "GYM-Q02", "reason": "入会から間もない会員の退会を分けて数える", "cites": ["GYM-H01-E03"], "delegated": "GYM-J02"}' | tree_io decide --theme GYM
```

Then ask only for what was heard, as *A round confirmed on the screen* of Step T7 says, and
render and suggest what to do next as the end of Step T7 says.
