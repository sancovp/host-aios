---
name: how-to-simulate-the-runtime
description: WHEN you are about to work on a project — develop it or use it — and you hold no runtime model of it saved since its sources last changed, build that model first from its own design system, save it with the time it was valid in the project's workspace/runtime-models/, and only then act. The boot config's SIMULATE THE GLOBAL RUNTIME FIRST orders the model; this is how it is made, what it holds, and when a saved one is stale.
---
<xray for="the whole running system of what is worked on is modelled from its design system before the work, and saved with the time it was valid" when="about to work on a project with no runtime model current since its sources changed" with="00-top-level-design-first · 00-how-to-read" graded="reader"/>

# how-to-simulate-the-runtime — the model of the whole running system, built before the work

The boot config orders it: simulate the entire global runtime of what you are working on until you hold the generative
rule of its pattern, to the extent the work needs; establish that model before anything else when you lack it, save it
with the time it was valid, and continue. A question to *USER* that the model answers was never a question, and a part
of the system that would undo a ruling's purpose is part of the change that ruling makes. This skill is how the model
is made. It is made only from the project's own design system, never from memory or a summary, so the same sources
always give the same model.

## THE STEPS — in order

1. **Is a saved model current?** List the project's `workspace/runtime-models/`; no folder, or no file in it, is no
   model. A source is a file, and a model's sources are the files its THE SOURCES list names. The newest model is
   current when none of them has a commit after the commit it names for it (`git log --oneline <its commit>.. --
   <source>` is empty for each), and the work names no part outside it: its commits, not its file name, are what make
   it valid. Current ⇒ read it whole, then go to step 7. Otherwise build a new one, starting from the stale one's list
   of sources.
2. **What it is.** From the project's `CLAUDE.md` and its `DESIGN.md` read whole (rule `00-top-level-design-first`): what
   the project is, what it ends as (a program, an application or a plugin) and its install shape, its starting
   skillchain, and the READ ORDER's pages the work touches. A project with no `DESIGN.md`, or one that is broken, gets
   one first by the `ground-truth` skill.
3. **Its parts and its seams.** From its architecture map (rule `23-architecture-layer`): every box the work touches,
   what calls it and what it calls; every seam where it meets another project. For each seam the work crosses, read
   what lies behind it in the other project's own design, for context by grep or bash (rule `00-how-to-read`) — never
   inferred from the seam: find the section through that design's READ ORDER and table of contents, then read the
   whole section, never only the lines a search returned. Where this project's design is silent on how a part it
   touches works, read that code once; the code file is then a source, and the page of the design that would have
   answered is owed (step 7).
4. **What runs through it.** From the dev flows (`22-seq-*`) and the runtime flows the design draws: the order in which
   the parts the work touches act, from the entrypoint to the lowest read or write.
5. **Where it stands.** From the boards (rule `28-distributed-state`): the rows of the parts the work touches and the
   states they have reached; and from the scratchpad, the open notes on them.
6. **The rulings in force, and what each is for.** From the design: each ruling the work touches and its purpose; then
   every place in the parts above that states the thing the ruling governs, depends on it, or would undo its purpose.
7. **The generative rule, tested.** Write the one rule from which the work's parts follow. Then predict, each from a
   source you can name by path: what the change touches · what else must change with it (every place step 6 found) ·
   what would prove it. A prediction may rest on a run you make that changes nothing — a test, or the code driven
   through its stand-in — recorded with its command and what it printed. A prediction you cannot trace to a source or
   a run is a gap: read until it has one, or, where the design
   cannot answer, it is a page of the design owed (the `design-md` skill) — never a question to *USER*. Only a string
   only *USER* holds, or an act only a person can do, goes to *USER*.
8. **Save it.** The model is an output of the work: `workspace/runtime-models/<YYYY-MM-DD-HHMM>.md` in the project's
   workspace (the `how-to-save-work` skill), committed by its own path. It holds, in this order: what it is · the parts
   and the seams, each seam with what the other project's design states behind it · the flow · where it stands · the
   rulings and their reach · the generative rule and its three predictions · THE SOURCES, every file read, each with the
   commit it was read at (`git log -1 --format=%h -- <file>`).

## NOT

- build the model from memory, a summary or a description of a seam
- put to *USER* a question the model answers, or one you did not try to answer from it
- keep working from a model whose sources changed after it was saved
- write the model's contents into the design, a board or a rule: it is a record of what was true at its time, and the
  design and the boards stay the homes of what they hold

## NEXT

- the model is current → the work: a development session goes on to `how-to-develop-a-project` step 3, a work session to
  the project's starting skillchain
- a page of the design was owed → the `design-md` skill, then the model again from step 2
- the design is broken or absent → the `ground-truth` skill, then the model
