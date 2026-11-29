# prompt-mirror

A Claude Code mod with two jobs. It mirrors what Claude Code sends the model (the system prompt, the instruction files,
every injected message and each compaction) into one YAML file per session under `~/.claude/prompt-mirror/`, and it
applies the overrides one control file there holds. It also loads a folder's instructions where Claude Code does not:
when a Bash command writes files (a redirect, `tee`, `sed -i`, `cp`, `mv`, or Python, Node or Perl code that opens a
file for writing), or when Read, Write or Edit touches a file outside the session's root, every `CLAUDE.md` and
`.claude/rules/` file of those folders and the folders above them that the session does not hold yet is handed to the
model with the tool's result. Install it from its marketplace, or load it with `claude --plugin-dir <this folder>`.
