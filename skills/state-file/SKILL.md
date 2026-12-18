---
name: state-file
description: Author or repair a _states.md so it is a MAP of where work is. N tables, each the process by which one type of deliverable is produced, its columns that process's general states SPECIALIZED from the construction sequence and stated once in its dev flow, rows are deliverables, every state a row has reached marked and a row never removed for having reached its last state, detail by pointer. THE LAWS are rules 28 and 28b and 29 — a procedure flow gets a 22-seq rule and is never boarded
kind: attention-chain
---
<xray for="a board is written as tables of deliverables at their states" when="a board is written or repaired" with="28-distributed-state · 28b-every-workflow-is-a-slice-of-one-sequence" graded="program check_state_files.py + guard guard_skills.py + test board"/>

This is an **attention chain** — an INNER template for how to think about something (a scaffold for a section or for your thinking). Not necessarily spoken.

## THE GATE THIS SKILL CARRIES — `check_state_files.py`, beside this file

```
python3 "${CLAUDE_SKILL_DIR}/check_state_files.py" <project>/.claude/rules/<name>_states.md
```

It REFUSES: a file with no table · a `##` heading with no table under it (appended prose) ·
a preamble over 1,500 chars · a cell over 300 (evidence is a POINTER, never a paragraph) ·
more than one board per identity in a dir · a states file in a dir with no `DESIGN.md` ·
a board that is not ONE CHAIN: no mermaid diagram or more than one, a table the diagram leaves out or a
node that heads no table, a table with arrows to two tables, a table that does not reach the top, no top
or more than one, a top other than `THE VERSIONS` ending at `RELEASED` (DEV) or `THE DELIVERABLES` ending
at `DELIVERED` (WORK), another table ending at that step, two tables naming one dev flow.
`--json` emits the findings as a machine-readable backlog.

⛔ **RUN IT BARE AND READ WHAT IT SAYS.** Piping returns the pipe's exit code, not the gate's.
The output names the file, the line, the measure, the limit, the law and the fix; the exit code
names none of those. A pass names every file it checked — a pass that does not name the board you meant
did not check it.
**POINT IT AT THE BOARD YOU MEAN** — a relative or an absolute path: every argument is made absolute
first, so the per-dir `DESIGN.md` check reads the board's own dir, whatever the cwd.

⇒ **A rule that binds to a gate must CARRY the gate** — rules 28 and 28b bind to this one, so it
ships here rather than being reached for. ⛔ **NOT rule 29.** 29 governs POINTERS (*every row
carries a path*) and this gate never checks whether a row's pointer RESOLVES; claiming 29 binds
here would advertise a detection that does not exist. Whether it should is an open board question. ([[24-scaffold-to-harness]]: the rules bind
whether or not it runs; this script is the code layer of the board's guard, and the stop that runs it refuses with the
fix.)

## THE TWO BOARDS — one per identity (rule 28)

A project's AIOS has two identities, so a project has two boards, both in its `.claude/rules/`: its **DEV board**,
`<project>_dev_states.md` — what the project is building, worked in a dev space — and its **WORK board**,
`<project>_work_states.md` — what it is producing, worked in the copy in use. A project with one board today keeps it
as its DEV board until it has work to track; the WORK board is made the first time it does. A row goes on the board
of the identity whose work it tracks, never on the other.

## THE CHAIN — one flow one table, every table feeding the one above, one top (rule 28)

Each table is exactly one flow: its columns that flow's steps in order, its rows the things moving through it, a row's
dots and text moving along it. A row that reaches its table's last step is one step of a row of the table above it, so
information factors up, table by table, to the ONE TOP — on a DEV board `## THE VERSIONS`, a row per version, ending at
`RELEASED`, the full version released from the devspace; on a WORK board `## THE DELIVERABLES`, ending at `DELIVERED`, a
deliverable handed out from the workspace. No other table ends in a release or a deliverable. Draw the chain once, as a
mermaid flowchart between the header and the first table:

```mermaid
flowchart BT
  O["OPEN"] --> R["THE RULINGS"]
  R --> V["THE VERSIONS"]
```

one node per table, labelled with its heading word for word, one arrow out of every table but the top. `## OPEN` and
`## THE PROJECTS` are tables of the chain like any other. Every ruling and part of the project's `DESIGN.md` is a row of
the table of the flow that builds it, and every row nothing blocks is moved along to its end — the gate sees the chain's
shape; a reader of the board against the design finds a ruling with no row.

## EVERY STATE IS A ROW — and is written nowhere else (rule 28)

Where anything stands — built or not, how far, measured, missing, in pieces — is a row of a board, and it is written
nowhere else: never in a design, a `CLAUDE.md`, a rule, a skill, a note or a scratchpad, and never in code — a comment,
a docstring or a message string says only what the code beside it does and why it is shaped so, never whether something
else is built, works, is reached, is pending, is disabled or was changed. A status statement found in code is removed
the turn it is found, and its claim is put to a run before it is repeated. A position no dev flow yet
defines is defined in the same change as its row: the dev flow (a `22-seq-<feature>.md`, or the how-to skill that
states its states) names the state, the table gets its column, then the row is written. A design found holding state
has each passage of it fenced where it stands (rule `26-canonical-design`); whoever next works on its project moves each
fenced passage here, as rows, and the fence is removed only once the state is reconciled and every intended thing is
built as intended.

## Chain (custom syntax)
```rune
[AnswerTheFourQuestions] ⇒ [SpecializeTheSequence] ⇒ [BoardLifecycleOnly] ⇒ [MarkEachReachedState] ⇒ [HangDetailByPointer] ⇒ |PositionMap|
```

## How to use it
# Attention chain — state-file
Attend, in order:
  1. AnswerTheFourQuestions
  2. SpecializeTheSequence
  3. BoardLifecycleOnly
  4. MarkEachReachedState
  5. HangDetailByPointer
Hold: PositionMap  ← converge attention here, then act
