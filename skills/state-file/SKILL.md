---
name: state-file
description: Author or repair a _states.md so it is a MAP of where work is. N tables, each the process by which one type of deliverable is produced, its columns that process's general states SPECIALIZED from the construction sequence and stated once in its dev flow, each row an id the design declares, each step's cell empty or what the step output for that id, the last cell the flow it goes to next, up to RELEASE or DELIVER, a row never removed for having reached its last step. Its gate checks every cell against what exists and writes the cells it can compute. THE LAWS are rules 28 and 28b and 29 — a procedure flow gets a 22-seq rule and is never boarded
kind: attention-chain
---
<xray for="a board is written as tables of deliverables at their states" when="a board is written or repaired" with="28-distributed-state · 28b-every-workflow-is-a-slice-of-one-sequence" graded="program check_state_files.py + guard guard_skills.py + test board"/>

This is an **attention chain** — an INNER template for how to think about something (a scaffold for a section or for your thinking). Not necessarily spoken.

## THE GATE THIS SKILL CARRIES — `check_state_files.py`, beside this file

```
python3 "${CLAUDE_SKILL_DIR}/check_state_files.py" <project>/.claude/rules/<name>_states.md
```

Run it with `--write` first, then bare. `--write` writes every cell a check computes from what exists; bare, it
REFUSES: a file with no table · a `##` heading with no table under it (appended prose) · a preamble over 1,500 chars ·
a cell over 300 · more than one board per identity in a dir · a states file in a dir with no `DESIGN.md` ·
a board that is not ONE CHAIN: no mermaid diagram or more than one, a table the diagram leaves out or a node that heads
no table, an arrow a row's `NEXT` makes left undrawn, a table that does not reach the top, no top or more than one, a
top other than `THE VERSIONS` ending at `RELEASED` (DEV) or `THE DELIVERABLES` ending at `DELIVERED` (WORK), another
table ending at that step, two tables naming one dev flow ·
a board that DOES NOT AGREE WITH WHAT EXISTS: a table that moves no ids, a table with no signature or with other steps
than its signature's, a row with no id or an id its flow does not take, an id the design does not declare, an id the
design declares that is a row of no table, a `NEXT` naming no table or no row, a cell that says done whose check fails
(a path that is not there, a commit the branch does not hold, a mark), an empty cell whose computed check passes.
`--json` emits the findings as a machine-readable backlog. `--finished` prints, as JSON, every row that has reached
its table's last step — its board, table, id, last step and `NEXT`, and whether its board passes — which is what a
program that acts when a task is done reads; its exit code is the gate's.

⛔ **RUN IT BARE AND READ WHAT IT SAYS.** Piping returns the pipe's exit code, not the gate's.
The output names the file, the line, the measure, the limit, the law and the fix; the exit code
names none of those. A pass names every file it checked — a pass that does not name the board you meant
did not check it.
**POINT IT AT THE BOARD YOU MEAN** — a relative or an absolute path: every argument is made absolute
first, so the per-dir `DESIGN.md` check reads the board's own dir, whatever the cwd.

⇒ **A rule that binds to a gate must CARRY the gate** — rules 28 and 28b bind to this one, so it
ships here rather than being reached for. A row's pointer (rule 29) is its id, and the gate checks that the design
declares it and that every path a cell names exists. ([[24-scaffold-to-harness]]: the rules bind
whether or not it runs; this script is the code layer of the board's guard, and the stop that runs it refuses with the
fix.)

## THE TWO BOARDS — one per identity (rule 28)

A project's AIOS has two identities, so a project has two boards, both in its `.claude/rules/`: its **DEV board**,
`<project>_dev_states.md` — what the project is building, worked in a dev space — and its **WORK board**,
`<project>_work_states.md` — what it is producing, worked in the copy in use. A project with one board today keeps it
as its DEV board until it has work to track; the WORK board is made the first time it does. A row goes on the board
of the identity whose work it tracks, never on the other.

## THE FORM — ids from the design, moved through flows, to one closure (rule 28)

**1. The design declares the ids.** Every thing the project's design names that is built, written or released carries
an id — capital letters, then a number: `B1`, `V0.1.0`. Declare it in bold at the head of its statement in `DESIGN.md`:

```
- **B1 · the board.** A three by three grid, drawn after every move.
- **V0.1.0 · the first version.** The board and two human players.
```

or, for a thing no section heads, as a row of the page `design/ids.md` (`| **B2** | the win check — §2 |`). Declare an
id once; write it plain everywhere else. A thing born in the work and not in the design — a question for the owner, a
child project, a run — gets its id in the board row that opens it, with its one line: `Q1 — may the computer move first?`.

**2. Each flow states its signature.** One flow is one table. The dev flow (`22-seq-<feature>.md`) or how-to skill that
states the flow's steps holds its signature, a block this gate reads:

````
```signature
flow: THE GAME
takes: B — a piece of the game · ids: design
DESIGNED: declared
BUILT: evidence
PROVEN: evidence
```
````

`flow` is the table's heading. `takes` lists the id prefixes the flow accepts; `ids: design` when the design declares
them, `ids: board` when they are born on the board. Each further line is one step, in order, and the check its done
state must pass: `declared` (the design declares the id) · `evidence` (the cell names what shows it) · `contains
<path> "<text>"` · `git <ref> <path> "<text>"` · `version <path> <key> {n}` · `carried` (every row whose `NEXT` names
this row is done) · `child-short` / `child-clear` (a child project's boards) · `cmd <command>` — `{id}` is the row's
id, `{n}` the id without its prefix, a path is read from the signature's own folder. A flow is reified as it works: its table and
signature begin with the first step an id has passed — a design thing has passed `declared` the moment the design
declares it — and a step is added to both only once an id has passed it; never write steps nothing has gone through.
The signatures of `## OPEN` (RAISED → PUT → RULED → CLEARED, ids born on the board: `Q` and a number, or the id the
row already opens with) and `## THE PROJECTS` (OUTSTANDING → CLEAR, ids born on the board, `C` and a number, the
row's line naming the child's folder in backticks) are known to the gate, and so are the closures': `## THE VERSIONS` (MADE, `carried` → RELEASED, `evidence`, ids `V`)
and `## THE DELIVERABLES` (MADE, `carried` → DELIVERED, `evidence`, ids `DL`); a project whose release has other steps
states its own signature in its release flow and names that file on the table's phases line.

**3. The board moves the ids.** Between its header and its first table, one mermaid flowchart: a node per table,
labelled with its heading word for word, an arrow from a table to each table its rows go to next. Then the tables:

````
# game — THE BOARD

```mermaid
flowchart BT
  G["THE GAME"] --> V["THE VERSIONS"]
```

## THE GAME
Phases (`22-seq-make-a-piece.md`): DESIGNED → BUILT → PROVEN

| id | DESIGNED | BUILT | PROVEN | NEXT |
|---|:-:|:-:|:-:|---|
| B1 | `../../DESIGN.md` | `../../game.py` | `../../test_game.py#test_board` | RELEASE · V0.1.0 |
| B2 | `../../DESIGN.md` |  |  | RELEASE · V0.1.0 |

## THE VERSIONS
Phases: MADE → RELEASED

| id | MADE | RELEASED |
|---|:-:|:-:|
| V0.1.0 |  |  |
````

- the phases line is the line between the heading and the table that holds the word `Phases`; after that word it
  names the flow's file in backticks, a path from the board (here a dev flow beside it); a universal table needs none
- a row is one id: alone in its first cell when the design declares it; `ID — its one line` when it is born on the board
- a step's cell is EMPTY until the step is done, then holds what the step output for that id: a path from the board
  that exists, `path#text` (a file that holds the text — a test's name, a heading), or `git:<commit>`; several joined
  by ` · `. Never `●`, a word of status or a note — the gate refuses a cell that says done with nothing behind it
- a cell whose check computes (`declared`, `contains`, `carried` …) is written by `--write`, never by hand
- `NEXT` is the table the id goes to when it leaves this one, with the id of the row that carries it once known
  (`THE ART · A2`), or the closure: `RELEASE` on a DEV board, `DELIVER` on a WORK board, with the version or the
  deliverable that carries it (`RELEASE · V0.1.0`)
- the ONE TOP is the closure's table, with no `NEXT`: `## THE VERSIONS` ending at `RELEASED` on a DEV board,
  `## THE DELIVERABLES` ending at `DELIVERED` on a WORK board. A version is made when everything it carries is done
  (`MADE: carried`). Its end is where the task says: the merged pull request and what runs it, or where the
  deliverable is handed to. When an id closes, update everything it touched and start the next work back at the top
- flows nest: a step is the smallest flow, a table is done for an id when every step is, and that is one step of the
  row that carries it in the next table, up to the closure
- every id the design declares is a row of the table of the flow that builds it; a row is never removed for having
  reached its last step, and every row nothing blocks is moved along to its end

**4. Run the gate with `--write`, then bare**, after every change to the board, to the design's ids, or to a file a
cell names, and act on what it says.

## MOVING A BOARD OF MARKS TO IDS — `move_board.py`, beside this file

A board whose rows are lines of prose with a mark for each state reached is moved by program, never by hand:

```
python3 "${CLAUDE_SKILL_DIR}/move_board.py" <project>/.claude/rules/<name>_states.md --dry-run
python3 "${CLAUDE_SKILL_DIR}/move_board.py" <project>/.claude/rules/<name>_states.md
```

Run it by the project's own development: in that project's worktree, as one change of its own. It changes no claim.
What it does: gives every row its id (the id the row already opens with, a version's number, or the table's prefix
and a count) · declares each design thing's id in the project's `design/ids.md` with the row's own line, each path in
it written from that folder · writes each flow's signature into the dev flow or skill the table's own lines name, or
into a new dev flow beside the board (`22-seq-<the table>.md`) that keeps what the board said of the flow, and names
that file on the phases line with every other word of the line kept · puts in each cell that was marked what shows
it — a file the row itself names, else the commit that first recorded the step, else the board as it stood — and
leaves every other cell empty · names each row's `NEXT` from the board's own diagram · adds the closure's table where
the board has none · keeps the board as it stood, with a map from each old line to its id, in the project's
`workspace/records/<date>-the-board-moved-to-ids/` (`--record-dir <folder>` names another place, for a project whose
folder publishes) · gives what it made its line above it — `design/ids.md` in the `DESIGN.md`'s READ ORDER, its table
of contents regenerated where it keeps one; each new folder and dev flow in the project's `CLAUDE.md`; each table the
board gained in the repository's index of boards (`29b-state-index.md`) — and each new folder its scaffold · then runs
the gate with `--write` and prints what the gate still names, its whole verdict, what the project's folder owes included.

The commit that first recorded a step is found by following the row back through every version of the board, through
each rename of the board's file or folder, and through each rewording of the row: a row is the same row by its text,
by the id it opens with, by how alike the two wordings are, and last by its place in the table, where a step after
the first was carried over. The board's history is
read by its commits' parents, never by their dates, so a branch that had not yet a step another branch earned is not
read as the step withdrawn. A step withdrawn and earned again names the commit where it was earned again. A program sees that a row's words changed
under a mark that stood, and not whether the claim did: every such pair of wordings is written beside the kept board
(`rewordings--<board>.tsv`), and each whose figures changed is named; on `## OPEN` a ruling with another figure is
another ruling, so `RULED` and `CLEARED` name the commit that recorded the figure as it reads. A row tied to its older wording by its place alone, or split from another row, is named
for you to read, and so is a row taken to begin where another wording stood. A row that left the board and came back
later, on any of its tables, is followed to the row that left: word for word, or in other words where the two are alike
enough, and then it is named with both commits to read; one only somewhat like a row that left is not followed, and is
named the same way. An id alone never says two such rows are one, since an id one row leaves is given to another.

A step named `DESIGNED` is checked by `declared` only where the old board marked it for every row; where a row was
left unmarked, the step keeps `evidence` and that row's cell stays empty, so declaring an id never makes a thing
designed. A row's line longer than a cell holds has its prose cut and keeps how it opens, what was ruled, the question
and every pointer with whose it is and its place; a gap is marked, and the mover names each row it cut and any pointer
that did not fit even so. A design, a dev flow, a goal or a board a row names says how a thing is made and never backs a
cell. A last column the board's own lines call a way out from any state (`from any state, RETIRED`) is no step, since as
one it would keep every done row from being finished: its rows get a table of their own, `THE RETIRED`, and the mover
says so.

What it leaves to you, and prints — do each, opening the skill named, before you call the board moved:
`--board-born "<TABLE>, <TABLE>"` for each table whose things are born on the board and not in the design (a run, a
trial), so their rows keep their lines and nothing is declared — decide it from the dry run, before the move · each
new dev flow's steps described in its file, and the flow placed on the architecture map (the `archi-diagram` skill) ·
the move's entry in the project's `CHANGELOG.md` ·
the READ ORDER itself, with the line for `design/ids.md`, where the `DESIGN.md` has none (the `design-md` and
`design-toc` skills) · the kept board's folder is work (the `how-to-save-work` skill) · each row followed back by its
place or through a split, each taken to begin where another wording stood, and each that came back or may have after
leaving the board: both wordings read at the commits the
mover names, and the cell corrected where they are not what it took them for · each pair in the `rewordings--` file whose
claim changed under a mark that stood: its cell given the later commit · each line of the board's own prose
that still speaks of a mark, reworded: a cell holds what shows its step · the `NEXT` of
a table the old board drew no arrow from, which the mover sets to the closure: a ruled question goes next to the
flow that builds what it ruled, where the board has one · a step's check made stronger than `evidence` where a
program can decide it · each `git:<commit>` cell replaced by the file or proof that shows the step, as its row is
next worked · and everything the gate still names. A project with no `DESIGN.md` is refused: its design is written
first. Whoever cites a row of the old board by its line number finds its id in the kept map.

## EVERY STATE IS A ROW — and is written nowhere else (rule 28)

Where anything stands — built or not, how far, measured, missing, in pieces — is a row of a board — an id and what its flow's steps output for it — and it is written
nowhere else: never in a design, a `CLAUDE.md`, a rule, a skill, a note or a scratchpad, and never in code — a comment,
a docstring or a message string says only what the code beside it does and why it is shaped so, never whether something
else is built, works, is reached, is pending, is disabled or was changed. A status statement found in code is removed
the turn it is found, and its claim is put to a run before it is repeated. A position no dev flow yet
defines is defined in the same change as its row: the dev flow (a `22-seq-<feature>.md`, or the how-to skill that
states its states) names the step and its check in the flow's signature, the table gets its column, then the row is written. A design found holding state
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
