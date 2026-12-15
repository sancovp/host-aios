#!/usr/bin/env python3
"""guard_unfinished.py — the host AIOS's unfinished-work guard (DESIGN.md §8.8): an agent that did work does not stop
while the project it worked in still has work nothing blocks.

A Claude Code Stop and SubagentStop hook. It reads the transcript of the agent stopping, from the turn's prompt on. When
the turn did work — a Write, Edit or MultiEdit, or a `git commit` — it holds the stop and gives one instruction: read
where the project stands, and where anything is left that nothing blocks, do it now. At the next stop it looks only at
what was done since it last held. Work was done: it holds again. None was: the agent found nothing left it can do, and the
turn ends. So it goes on for as long as work is being finished and ends by itself, and a turn that did no work — a question
answered, a request to stop — ends at once. The agent stopping is the session, at Stop, or a helper agent, at SubagentStop,
whose own transcript Claude Code names there (`agent_transcript_path`); a helper is asked about the task it was given,
never about the project's other work.

    stdin   the hook payload {hook_event_name, transcript_path, and agent_transcript_path at a helper agent's stop}
    stdout  {"decision": "block", "reason": "…"} to hold the stop · nothing to let it end · exit 0 always

Whether something is left, and whether it is blocked, is the agent's to judge by reading; code sees only whether work was
done. A payload or a transcript it cannot read lets the turn end, because a guard that fails closed on its own error would
hold every turn. Standard library only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

WRITES = {"Write", "Edit", "MultiEdit"}
COMMIT = re.compile(r"\bgit(?:\s+-[Cc]\s+\S+|\s+--?\S+)*\s+commit\b")        # the subcommand, never the word in another's argument
MARK = "UNFINISHED WORK"
SESSION = (MARK + " — you did work in this turn. Before you stop, read where the project you worked in stands: its board, its "
           "scratchpad, and its design's next steps. If anything there is not done and nothing blocks it, do it now, the "
           "next piece and then the one after. What the user asked for is where the work starts, not where it ends: the "
           "rest of the board is already asked for, and it needs no new request and no go-ahead. Writing it down is not "
           "doing it, and neither is offering it as a next step. Stop only when all that is left waits for something only "
           "the user can give, or the user's own words said to stop or to do nothing else. Then say in one or two plain "
           "sentences what is done and what the rest waits for.")
HELPER = (MARK + " — before you stop, check the task you were given, part by part. If any part is not done and nothing blocks "
          "it, do it now. Do nothing outside that task. Stop only when every part is done or blocked, and say which.")


def text_of(e: dict) -> str:
    content = (e.get("message") or {}).get("content")
    if isinstance(content, list):
        return "\n".join(str(b.get("text") or "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return content if isinstance(content, str) else ""


def is_prompt(e: dict) -> bool:
    """What starts a turn: the user's own message, or a lead's new message to a helper agent it resumed — never a tool's
    result, a skill's text or a hook's."""
    if e.get("type") != "user":
        return False
    text = text_of(e).strip()
    if e.get("isMeta"):
        return text.startswith("The coordinator sent a message while you were working:")
    content = (e.get("message") or {}).get("content")
    if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
        return False
    return bool(text)


def is_hold(e: dict) -> bool:
    """This guard's own hold, as the transcript keeps it."""
    return e.get("type") == "user" and bool(e.get("isMeta")) and MARK in text_of(e)[:200]


def did_work(events: list[dict]) -> bool:
    for e in events:
        if e.get("type") != "assistant":
            continue
        for b in (e.get("message") or {}).get("content") or []:
            if not isinstance(b, dict) or b.get("type") != "tool_use":
                continue
            if b.get("name") in WRITES:
                return True
            if b.get("name") == "Bash" and COMMIT.search(str((b.get("input") or {}).get("command") or "")):
                return True
    return False


def since_last_hold(transcript: str) -> list[dict] | None:
    """What the agent did since this guard last held the turn, or since the turn's prompt — None if unreadable."""
    try:
        lines = Path(transcript).expanduser().read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    events = []
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict):
            events.append(e)
    start = max((i for i, e in enumerate(events) if is_prompt(e) or is_hold(e)), default=-1)
    return events[start + 1:]


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    if not isinstance(payload, dict):
        return 0
    own = payload.get("agent_transcript_path")
    events = since_last_hold(str(own or payload.get("transcript_path") or ""))
    if not events or not did_work(events):
        return 0
    print(json.dumps({"decision": "block", "reason": HELPER if own else SESSION}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
