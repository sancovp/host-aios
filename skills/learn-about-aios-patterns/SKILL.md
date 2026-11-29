---
name: learn-about-aios-patterns
description: WHEN you need to know what files an AIOS must hold — before making or repairing a folder, before saying an AIOS is whole, or when a viewer or a check asks what is expected there — read the patterns here, the base one every AIOS follows and the project one every AIOS with a DESIGN.md follows, and run check_aios.py on the folder to see what is there, what is missing and what is optional.
---

# learn-about-aios-patterns — what every AIOS must hold, as data

An AIOS is a folder carrying a devdir (`.claude`, `.heaven`, `.agents`, `.cave`, `.onionmorph`, `.starsystem`). What it
must hold is written once, here, as PATTERNS — JSON files in `${CLAUDE_SKILL_DIR}/patterns/` — so a person, an agent and
a program read the same list:

| pattern | applies to | what it expects |
|---|---|---|
| `base.json` | every AIOS | `CLAUDE.md` · `.claude/rules/` · `.claude/skills/` · `.claude/agents/` |
| `project.json` (extends `base`) | an AIOS that has a `DESIGN.md` | `DESIGN.md` · `CHANGELOG.md` · a board (`.claude/rules/*states.md`) · the tree (`20-dir-tree.md`) · the architecture map (`21-architecture-diagrams.md`) · at least one dev flow (`22-seq-*.md`) · the design's table of contents once `DESIGN.md` passes 500 lines · its scratchpad, optional |

Each expectation names:
- `path` — from the AIOS's folder; `*` matches inside one name, so `.claude/rules/*states.md` is any board;
- `dir: true` — a folder, not a file;
- `kind` — the kind of file it is, whose syntax its own gate checks (a board: the `state-file` skill's gate; a
  `DESIGN.md`: the `design-toc` skill's read-order check; a skill's `SKILL.md`: its frontmatter);
- `min` — how many files the pattern needs at least (1 when absent);
- `optional: true` — listed when there, never missing when not;
- `when` — a condition it is expected under (`{"lines_over": ["DESIGN.md", 500]}`);
- `why` — the rule that owes it.

A pattern names the pattern it `extends`; its expectations add to that one's. A pattern `applies` `always`, or when the
folder `has` a file.

## CHECK ONE FOLDER

```
python3 ${CLAUDE_SKILL_DIR}/check_aios.py <folder>
```

It prints each pattern that applies, then each expectation: `✓` there, `✗` missing, `·` optional and absent, with the
files it matched and the rule that owes it; exit 1 when anything required is missing. It checks presence only; whether a
file follows its kind's syntax is its kind's gate's to say.

A viewer that draws an AIOS (OM Explorer's AIOS page) reads the same JSON files, so what it marks missing is what this
check marks missing.

## CHANGE A PATTERN

A pattern is part of this AIOS's program: it changes in the template, by the AIOS's own release, never in a copy of it.
When a rule comes to owe a file every AIOS or every project must hold, its expectation is added to the pattern in the
same release that changes the rule.

## NEXT

- an AIOS found missing what its pattern expects → make it through the skill that owns that kind of file: the
  `design-md` skill for a `DESIGN.md`, the `state-file` skill for a board, the `archi-diagram` skill for the
  architecture map, the `design-toc` skill for the table of contents; a new project → the `aios-artifacts` skillchain
- a file present but not in its kind's syntax → that kind's gate, run bare, and the skill that owns it
