# /analysis-auto — Delegated judgments

*Delegated judgments* of [the /analysis-auto SKILL.md](../SKILL.md), kept here because only a
walk whose analyst leaves judgments to the driver needs it
([ADR-0085](../../../docs/adr/0085-the-agent-answers-the-gates-the-analyst-delegated.md),
[ADR-0086](../../../docs/adr/0086-delegation-and-reasons-are-kept-in-one-file-per-theme.md)).

The analyst may leave some judgments to you and step away. Which judgments, and until when,
is a record of the theme: `tree_io delegate` writes it, `tree_io position` reads it, and
`tree_io end-delegation` ends it. Nothing else delegates a judgment.

### Asking what is delegated

A KEEP gate, asked once. When the analyst says they leave judgments to you (「判断は任せる」,
「進めておいて」, or that they step away), ask before the walk goes on, in a round of one node
and in a round of several nodes alike.

- The theme needs its first decision: `tree_io delegate` refuses a theme without one. When
  `tree_io position` prints `no_tree` or `no_decision`, finish Step 2 first, whose gates are
  the analyst's, and ask right after it.
- Ask one question and wait:

  ```
  私に任せる判断と、どこまで任せるかを決めます。
  任せられる判断は、次の4つです。
  1. 分析を任せる前の確認（今回任せる分析設計を、このまま任せるか）
  2. 分析の終え方（戻った分析を、どの結論で終えるか）
  3. 主題への答えをどこまで言い切るか
  4. 次に調べる論点
  任せると答えると、選んだ判断では止まらずに私が決めて、巡回を続けます。選ばなかった判断では、今までどおり止まって聞きます。外へ送ること、コストやリスクが高いときの判定、データソースの登録、論点を区切ること、主題そのものを見直すこと、任せた分析からの確認は、任せられないので、いつも止まって聞きます。
  任せるのは、いつでもやめられます。
  どの判断を任せますか。あわせて、どこまで任せるかを、次のどれかで答えてください。主題への答えに「まだ決められないこと」が無くなるまで、巡回を何回か終えるまで、決めた時刻まで。
  ```

- Never choose a judgment or an end the analyst did not name: when the reply leaves one
  out, ask for that one again. A reply such as 「全部」 names all four judgments, and names
  no end.
- Write the reply, with the judgments in `gates` and the end in `until`:

```bash
echo '{"gates": ["endings", "strength"], "until": {"kind": "rounds", "rounds": 2}}' | tree_io delegate --theme LIB
```

- It prints what `delegation` of `tree_io position` prints (below). When it exits non-zero,
  show stderr and delegate nothing: an end that is already reached is refused, and so is a
  judgment that is never delegated.
- Then tell the analyst what was written, from `gates` and `until` of the output, in the
  words of the two tables:

  ```
  任せる判断を記録しました。任せたのは {gates の言葉} で、{until の言葉} です。任せるのは、いつでもやめられます。
  ```

- Never write the delegation record yourself, with Write, Edit or a script: the hook refuses
  it, and a scope the analyst did not give is not a scope.

#### The judgments

| `gates` | The judgment | Words for the analyst |
|---|---|---|
| `handover_check` | **check before handing over** (Step 3H) | 分析を任せる前の確認 |
| `endings` | **reflection** (Step 3), **endings** (Step 3H) | 分析の終え方 |
| `strength` | the choice on the screen of the **theme reflection** | 主題への答えをどこまで言い切るか |
| `next_question` | the tree decision of the **theme reflection** | 次に調べる論点 |

Every other gate of the gate policy has no name here: it is the analyst's whatever the
record says.

#### Where it ends

| `until.kind` | Written as | It ends when | Words for the analyst |
|---|---|---|---|
| `subject_answered` | `{"kind": "subject_answered"}` | the answer to the subject written since holds no 「まだ決められないこと」 | 主題への答えに「まだ決められないこと」が無くなるまで |
| `rounds` | `{"kind": "rounds", "rounds": 2}` | that many tree decisions were written since | 巡回を {rounds} 回終えるまで |
| `time` | `{"kind": "time", "at": "2026-12-08T18:00:00+09:00"}` | that time has come; write it with its offset | {at} まで |

### Reading what is delegated

`tree_io position` prints `delegation` with every decision: `state`, `gates` and `until`.
Read it at every position. Never work out yourself whether a scope has ended, from the
decisions, the answers or the clock.

| `state` | What it means | What to do |
|---|---|---|
| `none` | The analyst never delegated a judgment in this theme | every gate is the analyst's |
| `active` | The judgments of `gates` are delegated until `until` | a gate of `gates` is delegated; every other gate is the analyst's |
| `stopped` | The analyst took the judgments back | every gate is the analyst's |
| `finished` | The scope reached its `until` | every gate is the analyst's; tell them once, at the first gate you stop at |

`gates` is empty unless the `state` is `active`, so a gate is delegated exactly when
`gates` holds it. For `finished`, say before the question of that gate:

```
任せる判断は、「{until の言葉}」に着いたので終わりました。ここからの判断は、今までどおり聞きます。
```

When a run resumes with an `active` state, name the delegated judgments and their end in the
plan of Step 1, in the words of the tables.

### Taking the judgments back

The analyst may take the judgments back at any point of the walk, in any words (「任せるのを
やめる」, 「ここからは自分で決める」). Do not ask why.

```bash
tree_io end-delegation --theme LIB
```

- After it the `state` is `stopped`: ask every gate as before, from the next gate on. What
  was written while the judgments were delegated stays as it is.
- Tell the analyst:

  ```
  任せるのをやめました。ここからの判断は、今までどおり聞きます。
  ```

- To change the judgments or the end, ask the question of *Asking what is delegated* again
  and run `tree_io delegate`: it ends the scope in force and writes the new one. Never
  widen a scope yourself.
- Ending what already ended writes nothing and exits 0.
