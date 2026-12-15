---
name: archi-diagram
description: Author the architecture diagrams a project owes. A mermaid flowchart per altitude, subgraphs marking boundaries, arrows meaning dependency direction, every external dep ending AT ITS SEAM because a dep's internals are its own architecture, plus the three-column general-specific-code bijection, drawing the final architecture with no mark of what is built, which is its board's. THE LAW is rule 23
kind: attention-chain
---
<xray for="a project's layers are drawn as one stack from its design" when="a design gains, loses or renames a part" with="23-architecture-layer" graded="guard guard_skills.py + test stack"/>

This is an **attention chain** — an INNER template for how to think about something (a scaffold for a section or for your thinking). Not necessarily spoken.

## Chain (custom syntax)
```rune
[BoundTheLayer] ⇒ [DrawDependencyDirection] ⇒ [StopAtTheSeam] ⇒ [BijectGeneralSpecificCode] ⇒ |StackMap|
```

## How to use it
# Attention chain — archi-diagram
Attend, in order:
  1. BoundTheLayer
  2. DrawDependencyDirection
  3. StopAtTheSeam
  4. BijectGeneralSpecificCode
Hold: StackMap  ← converge attention here, then act
