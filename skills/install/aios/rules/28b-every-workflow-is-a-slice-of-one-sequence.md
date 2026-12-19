# 28b — EVERY DEV FLOW IS A SLICE OF ONE SEQUENCE (do not invent phases; specialize)

<xray for="the steps of any work are drawn from the thirteen, never invented" when="naming the steps or states of anything" with="00-encoding-notifications · 28-distributed-state" graded="program check_state_files.py + reader"/>

<docsys kind="dev-flow" role="law+template"/>

> This rule is the generator behind [[28-distributed-state]]'s tables. There is ONE construction
> sequence, and this rule is the LAW that every dev flow is a slice of it. The sequence's stations —
> their formal glyphs, symbols and order — live in the MATH FACE, an opt-in skill; load it when you
> want the formal form. A rule's number and placement belong to the ruleset's owner.

PRINCIPLE:[a STATE is a position in a process · the only process a task moves through is a DEV
FLOW ⇒ **every table in a state file is a dev flow, and nothing that is not a dev flow can be a
state** · so every current state of anything is a row of such a table, and a position no dev flow yet defines is a
dev flow owed, written with its row in the same change · and the dev flows are not independent inventions — each is a SLICE of one construction
sequence, specialized to its domain]

## THE FOUR QUESTIONS — answer these and the phases FALL OUT

| # | question | yields |
|---|---|---|
| Q1 | what IS the thing? | the representation step — how it is given |
| Q2 | what is a PART of it? | what opening it produces |
| Q3 | what is its GATE, and what does failing look like? | the admissibility step |
| Q4 | what is it CALLED when it lands? | the reify and the naming steps |

**A domain whose four questions cannot be answered is UNREAD.** It does not need a board; it needs
the read. Writing phases for it produces a fake sequence, which is worse than an empty row.

## WORKED — two flows, one sequence, different nouns

| step | VOLUME PRODUCTION (a book) | CORPUS ROLL-UP (a research archive) |
|---|---|---|
| representation | OUTLINED | SECTIONIZED |
| open | READ (sources opened, never summarized) | ATOMIZED |
| refine | DRAFTED | GROUPED |
| close | — | ORDERED |
| admissibility | AUDITED | — |
| reconstruction | CUT (§H ↔ §M) | — |
| reify · name | STAMPED | FACTORED (lands at §N.M) |

A flow SELECTS the steps that apply. It does not run every step in order, and it does not add steps the
sequence does not have.

## THE SPLIT — which artifact a flow becomes

| | LIFECYCLE flow | PROCEDURE flow |
|---|---|---|
| test | a task HOLDS a position between sessions | every stage runs EVERY time |
| example | vol-08 *is* at AUDITED, and still will be tomorrow | RETRIEVE → THE CHANGE → COHERENCE SET → THE PROOF |
| artifact | **a TABLE** in `<dir>/.claude/rules/<name>_states.md`, its states stated once in its dev flow, which the table names | **a RULE** at `<dir>/.claude/rules/22-seq-<feature>.md` |
| shape | rows = IDS, each a deliverable the design declares · columns = their flow's STEPS, then `NEXT` · a cell empty, or what the step output for that id · a row never removed for reaching its last step · one table per flow, its signature in its dev flow, each row's `NEXT` the flow it goes to, up to the closure (`RELEASE` · `DELIVER`) | the stages, in order, as obligations |

⇒ **a dev flow and a state table are the same object at two grains** — the dev flow (a `22-seq-` rule, or the how-to
skill a procedure becomes) states the flow's states once, the table names them and tracks which deliverable is where
in it. Neither substitutes for the other.

DO:[
- derive a flow by specializing the one sequence — Q1–Q4, then name the phases in the domain's nouns
- give a dir one state file per identity — its DEV board, and its WORK board once it has work to track
  ([[28-distributed-state]]) — each with N tables, one per lifecycle flow that starts there
- write each lifecycle flow's SIGNATURE in the dev flow that states its steps — the ids it takes and each step's check
  — once an id has passed through it and worked, never before ([[28-distributed-state]])
- give each lifecycle flow ONE table, and draw it in the board's one diagram with its arrow to the table its rows go
  to next, up to the top — its project's release (`THE VERSIONS`, last step `RELEASED`) on a DEV board, its deliverable
  (`THE DELIVERABLES`, last step `DELIVERED`) on a WORK board ([[28-distributed-state]])
- write a `22-seq-<feature>.md` for each procedure flow, and for each lifecycle flow the dev flow that states its states
  once — a `22-seq-<feature>.md` or a how-to skill — which its table's phases line names
- mark a domain UNREAD when Q1–Q4 cannot be answered, and read it before boarding it
]
NOT:[
- borrow another lane's phases (`BUILT` says nothing true about a book volume; `SECTIONIZED`
  says nothing about a daemon) — a borrowed legend claims the task is in a flow it is not in
- invent a sequence from scratch when the one sequence already has the step
- put a procedure flow in a table (nothing ever sits in one of its stages)
- track anything that is not a dev flow — it is not a state
- end a flow below the top in a release or a deliverable, or give one flow two tables
]

TRIGGER:[writing or repairing any `_states.md` · adding a column to any board · a board whose
phases say nothing true about its lane · a project with a `DESIGN.md` and no board · about to
invent a sequence (⇒ specialize instead) · any "what are the stages of X" question]

## THE TYPE LADDER — "dev flow" is the uniform NAME; the TYPE ascends

**In actual ontology the genus is INSTRUCTION.** What varies with altitude is generality and
binding — the word "dev flow" stays constant while the type it names ascends, and the higher type
never refutes the lower:

| altitude | what it actually is | binding | example |
|---|---|---|---|
| generator | **the FORM of instruction-sequences** — instructs nothing directly; it TYPES | none — it is the type | the one construction sequence (the math face) |
| lifecycle flow | instructions whose subject **holds a position** between sessions | a TABLE in `_states.md` | `OUTLINED → … → STAMPED` |
| procedure flow | instructions **run whole, every time** | a `22-seq-<feature>.md` rule | `RETRIEVE → … → PROOF` |
| dev flow proper | literal edit-grain instructions — *"edit this module, add one of Type here"* | the turn's tool calls | an Edit sequence |

⇒ and the neighboring artifact kinds are the SAME genus at other bindings: a **rule** = standing
instruction · a **skill** = callable instruction · a **goal** = scoped instruction-with-terminus ·
a **board** = instructions with position tracked. One genus, projected by binding-time.
