# CLAUDE.md

**Official docs:** https://code.claude.com/docs/en/memory

---

## What It Gives You

An injection point. Text loaded at the start of every conversation.

---

## What It Doesn't Give You

- No verification instructions were followed
- No conditional loading
- No state tracking
- No enforcement

---

## Key Insight: A Line States the Requirement; a Guard Holds It

CLAUDE.md is where a requirement is stated and triggered. It holds every time only when a guard stands behind it: a
stack of contraptions made of whatever does the job, thought out for that requirement, ending as a stop that runs when
things are edited or done and tells the agent the right thing to do.

Keep the line:
> "Follow REST conventions in src/api/"

And think out its guard — for example: a skill that gives the conventions and the schema of a short conformance report;
a judge (a subagent, or code that calls a model) that fills that schema for the edit, since whether conventions were
followed takes judgment; a hook on Edit to src/api/** that refuses where the report is missing or lists a violation,
and says which change to make. Other requirements need other stacks.

**A line states. A guard holds it, and corrects.**

---

## Best Practices

**Minimal triggers, not logic:**

```markdown
ONE THING AT A TIME.
Use the Task tool to track complex work.
```

These are sticky notes pointing to real systems. Don't try to put control logic in CLAUDE.md — put it in the guard behind the line: whatever the requirement needs (a
skill, a schema, a script, a hook, a subagent), ending in a stop that directs the agent.
