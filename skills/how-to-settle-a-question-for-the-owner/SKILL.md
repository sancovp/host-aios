---
name: how-to-settle-a-question-for-the-owner
description: WHEN a question only the owner can answer is found — an intent, a ruling, a string only they hold — carry it as a row of the project's OPEN table through RAISED, PUT, RULED and CLEARED, asking it with the question tool, alone and fully explained, and keeping the row at its last state.
---
<xray for="a question only the owner can answer is carried as a row until it is cleared" when="a question only the owner can answer is found" with="28-distributed-state · 00-just-do-it" graded="reader"/>

# how-to-settle-a-question-for-the-owner — the states of a question for the owner

A question only the owner can answer is a deliverable of its own type, and every board's `## OPEN` table holds its rows
(rule `28-distributed-state`). A question the rules or the owner's earlier rulings already answer is never asked: it is
settled from them.

## THE STATES — in order, each a column of the OPEN table, its cell empty until reached

1. **RAISED** — the question named in one row, one sentence, the document that details it as its pointer.
2. **PUT** — asked with the question tool, alone, every detail it rests on explained in the question itself, as the
   facts `user_info` states about the owner say the owner is asked (rule `user_info`).
3. **RULED** — answered: the owner's answer, or the rule that already answers it, named in the row; the answer written
   into the document that owns it the same turn, as its own content (rule `read-entail-adjust`); an answer that defines
   a term is copied exactly, its sentence as the owner gave it, into the registry of the project that owns the term, and
   the document refers to it there. A question the rules
   answer reaches RULED with PUT left blank.
4. **CLEARED** — the work the answer unblocked has moved, and every marker of the question is gone from the documents.

## HOW A ROW MOVES

A row is the question's id and its one line (`Q3 — may the computer move first?`), an id born on the board. When a state is reached, put in its cell what shows it — where the question is detailed, the commit or the document that holds the answer, as a path from the board, `path#text` or `git:<commit>` — never a mark, in the same commit as the work that reached it; the row's last cell, `NEXT`, names the table of the flow the answer feeds; never remove the
row for having reached CLEARED (rule `28-distributed-state`). When every open question waits on the owner, put them all
at once, in as few calls of the question tool as it allows.

## NEXT

- RULED → the owning document rewritten to state the answer (rule `read-entail-adjust`)
- an answer that changes the program → the `how-to-develop-a-project` skill

## THE SIGNATURE

```signature
flow: OPEN
takes: Q R — a question for the owner · ids: board
RAISED: evidence
PUT: evidence
RULED: evidence
CLEARED: evidence
```
