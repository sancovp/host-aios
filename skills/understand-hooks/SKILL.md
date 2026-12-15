---
name: understand-hooks
description: |
  WHAT: Claude Code hooks — 29 events, 5 handler types, metahook pattern
  WHEN: Understanding or creating hooks
---
<xray for="what a hook can do at each event is known" when="making or reading a hook" with="24-scaffold-to-harness" graded="reader"/>

# Understand Hooks

Pure Claude Code hooks — no external systems.

**Official docs:** https://code.claude.com/docs/en/hooks

## What's Here

- The 29 hook events across 8 categories
- 5 hook handler types (command, http, mcp_tool, prompt, agent)
- Skill/agent-scoped hooks
- The metahook pattern (state across hooks)
- Architecture enforcement
- A hook as the closing stop of a guard: it refuses (exit code 2, a deny decision) where a thing was not done right or
  in order, and says what to do instead; what stands beneath it is whatever the requirement needs (`24-scaffold-to-harness`)

**Read `reference.md`** for full details.
