#!/usr/bin/env python3
"""guard_unopened.py — the host AIOS's unopened guard (DESIGN.md §11.7): an agent that reads a file is told what lies beside it
unopened.

A Claude Code PostToolUse hook on Read. A grade stays low, and a gap is put to a person, when the part that settles it sits
in a file the agent does not know is there: it read the files it was given and had no reason to think of another. Telling
it to look harder does not say what there is. So after the first file read in a folder, this hook adds the names of the files in
that folder and beneath it that the session has not opened, nearest first, once for each folder and never again for a folder
under one already named.

    stdin   the hook payload {tool_input: {file_path}, transcript_path, …}
    stdout  {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "…"}} or nothing · exit 0 always

It names files and opens none, and refuses nothing: the transcript holds what was read and which folders were named, and an
empty claim file in the system's temporary folder keeps files read in one batch from naming a folder twice. Hidden,
version-control, package and build folders are left out, and so are the home folder and the root. Its blind spots, stated
with it: a file read through the shell names nothing; a file read in the same batch as the first is named as unopened;
and which of the files matters is the agent's to judge. A payload it cannot read adds nothing. Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

MARK = "NOT OPENED YET, beside what you read in "
SKIP = {"node_modules", "__pycache__", "venv", "dist", "build", "target", "site-packages"}
DEPTH, NAMED, SEEN, CLAIM = 3, 30, 3000, 30


def files_under(folder: Path) -> list[Path]:
    """The folder's files, nearest first, DEPTH folders deep, the walk ended at SEEN files."""
    found: list[Path] = []
    for here, dirs, names in os.walk(folder):
        depth = len(Path(here).relative_to(folder).parts)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP) if depth < DEPTH else []
        found += [Path(here) / n for n in sorted(names) if not n.startswith(".")]
        if len(found) >= SEEN:
            break
    return sorted(found, key=lambda p: (len(p.relative_to(folder).parts), str(p)))


def history(transcript: str) -> tuple[set[str], list[str]]:
    """What the session read, and the folders this guard already named, from its transcript."""
    read: set[str] = set()
    named: list[str] = []
    try:
        lines = Path(transcript).expanduser().read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return read, named
    for line in lines:
        if MARK in line:
            named += [part.split(" — ", 1)[0] for part in line.split(MARK)[1:] if " — " in part]
        if '"Read"' not in line:
            continue
        try:
            content = (json.loads(line).get("message") or {}).get("content")
        except (ValueError, AttributeError):
            continue
        for b in content if isinstance(content, list) else []:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Read":
                read.add(os.path.realpath(str((b.get("input") or {}).get("file_path") or "")))
    return read, named


def claimed(session: str, folder: Path) -> bool:
    """Files read in one batch run this hook at once, before the transcript shows any of them: the first claims the folder
    for the session for CLAIM seconds, in the system's temporary folder, and the others say nothing."""
    if not session:
        return True
    claim = Path(tempfile.gettempdir()) / f"aios-unopened-{hashlib.sha256(f'{session}:{folder}'.encode()).hexdigest()[:24]}"
    try:
        if time.time() - claim.stat().st_mtime > CLAIM:
            claim.unlink()
    except OSError:
        pass
    try:
        os.close(os.open(claim, os.O_CREAT | os.O_EXCL))
        return True
    except FileExistsError:
        return False
    except OSError:
        return True


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        target = Path(os.path.realpath(payload["tool_input"]["file_path"]))
    except (ValueError, OSError, KeyError, TypeError):
        return 0
    folder = target.parent
    if not folder.is_dir() or folder in (Path.home().resolve(), Path(folder.anchor)):
        return 0
    read, named = history(str(payload.get("transcript_path") or ""))
    if any(folder == Path(n) or Path(n) in folder.parents for n in named):
        return 0
    left = [p for p in files_under(folder) if p != target and os.path.realpath(p) not in read]
    if not left or not claimed(str(payload.get("session_id") or ""), folder):
        return 0
    names = " · ".join(str(p.relative_to(folder)) for p in left[:NAMED])
    more = f" · and {len(left) - NAMED} more" if len(left) > NAMED else ""
    text = (f"{MARK}{folder} — {names}{more}. What settles a claim may sit in one of these under other words than the ones "
            "you read. Before you say two things are the same, grade a match below G2, or write down a gap or an open "
            "question, open each of these that could settle it. Leave the ones that could not.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
