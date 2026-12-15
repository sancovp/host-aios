# prompt-mirror

A Claude Code mod with three jobs. It keeps every instruction text (a `CLAUDE.md` or a rule) in the context once: a text
that arrives again, from any folder, is left out, and a skill carried by two folders or plugins is listed once. Messages a
conversation already holds are never changed, so its prompt cache stands. It mirrors what Claude Code sends the model (the system prompt, the instruction files,
every injected message and each compaction) into one YAML file per session under `~/.claude/prompt-mirror/`, and it
applies the overrides one control file there holds. It also loads a folder's instructions where Claude Code does not:
when a Bash command writes files (a redirect, `tee`, `sed -i`, `cp`, `mv`, or Python, Node or Perl code that opens a
file for writing), or when Read, Write or Edit touches a file outside the session's root, every `CLAUDE.md` and
`.claude/rules/` file of those folders and the folders above them that the session does not hold yet is handed to the
model with the tool's result.

## Install

It comes with the host AIOS: installing that plugin installs this one with it.

```
/plugin install host-aios --marketplace sancovp/host-aios
```

To try this folder alone, start a session with `claude --plugin-dir <this folder>`.
