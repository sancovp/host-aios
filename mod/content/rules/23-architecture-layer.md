# 23 — THE ARCHITECTURE MAP IS THE STACK DIAGRAM

<xray for="each project has one drawing of its layers, drawn from its design" when="a design gains, loses or renames a part" with="26-canonical-design · 22-activity-flow" graded="guard guard_skills.py + program check_aios.py + test stack"/>

<docsys kind="arch-map" role="law+template"/>

TRIGGER:[a project gets its DESIGN.md (⇒ its stack is drawn THE SAME TURN — it needs no code) · any change to
DESIGN.md that adds, removes, renames or re-orders a layer, a component or a dependency (⇒ redraw the stack the
same turn) · a new dev flow (⇒ place it on the stack) · a new external dependency]
DO:[OPEN THE `archi-diagram` SKILL FIRST — the Skill tool, by its name, before the map's first write — and draw through it · keep ONE file per project,
`<project>/.claude/rules/21-architecture-diagrams.md` · draw THE STACK: the project's layers top to bottom as a
Mermaid `flowchart TB` — a `subgraph` per layer or boundary, arrows = dependency direction (who calls whom),
`classDef` colours per layer · draw it FROM DESIGN.md: every feature the design names is a box on the stack, so
the stack draws the final architecture from the moment the design does, and which boxes are built is the board's,
never a mark on the map · end every external
dependency AT ITS SEAM (one box: what it is + where it plugs in) · place every dev flow (`22-seq-*`) on the box it
runs through · one diagram per altitude, a section each, never a second file · build the bijective mapping
(general ↔ specific ↔ code, three interlocking columns, every concept in all three) for every system, blog or
treatise]
NOT:[leave the map a placeholder "until code exists" · let DESIGN.md and the stack disagree after any turn ·
expand a dependency's internals (they are its own architecture) · draw a box the design does not name]

THE SHAPE — a worked stack for a generic notes app; copy the form, fill in your own nouns:

```mermaid
flowchart TB
  classDef surface fill:#ede7f6,stroke:#4527a0;
  classDef core fill:#e3f2fd,stroke:#1565c0;
  classDef store fill:#e8f5e9,stroke:#2e7d32;
  classDef dep fill:#fff8e1,stroke:#ff8f00,stroke-dasharray:4 3;

  subgraph SURFACE["SURFACE — how the user reaches it"]
    CLI["cli.py — parses commands, prints results"]:::surface
  end
  subgraph CORE["CORE — the rules of the thing"]
    NOTES["notes.py — add · list · search"]:::core
  end
  subgraph STORE["STORE — where state lives"]
    FILE["notes.json — one file, read and written whole"]:::store
  end
  subgraph DEPS["EXTERNAL — their internals are not ours"]
    STD["python stdlib json · SEAM: load / dump"]:::dep
  end

  CLI --> NOTES --> FILE
  NOTES --> STD
```
