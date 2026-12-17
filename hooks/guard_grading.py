#!/usr/bin/env python3
"""guard_grading.py — the host AIOS's grading guard (DESIGN.md §11.7): the correspondence ladder named at every prompt.

A Claude Code UserPromptSubmit hook. The rule `correspondence-grading` is loaded in every session, but its trigger — every
term the work rests on — names no moment, so it is applied nowhere: readers doing ordinary work graded nothing until
the prompt itself named the ladder. So at every prompt this hook adds one instruction to the turn, before the agent
acts: decode every term the answer rests on and map it onto what it is; type each statement first, since a fact, a
measurement or a verdict has no grade; grade every claim that one thing is, matches, maps to or follows from another —
the agent's own conclusions included — on the ladder, before acting on it, by how much structure the match keeps and
never by how sure the agent is; and say each grade in plain words beside the claim it qualifies in what the person is
told.

    stdin   the hook payload {prompt, …}
    stdout  {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": "…"}} · exit 0 always

It decides nothing and refuses nothing: a string first, a block only if the string proves too loose (DESIGN.md §12).
Its blind spot, stated with it: whether a claim is a correspondence and whether its grade is right are judgments only
the agent makes; the hook names the ladder at the moment the request arrives. A payload it cannot read, or an empty
prompt, adds nothing. Standard library only.
"""
from __future__ import annotations

import json
import sys

INSTRUCTION = (
    "Before you answer this request: decode every term your answer rests on and map it onto what it is. Then type each "
    "statement before you grade it: a fact, a measurement or a verdict (it holds, it does not, it is missing) has no "
    "grade, and a mismatch, two things that differ, is a verdict, never G0. Grade every claim that one thing is, matches, maps to or follows from another — your own conclusions "
    "included — on the correspondence ladder (G0 identity, literally the same object; G1 isomorphism, the same up to "
    "renaming; G2 equivalence, two things that behave the same; G3 automorphism; G4 homomorphism, some operations kept; "
    "G5 functor; G6 simulation; G7 rule-mediated, held under a named rule; G8 aesthetic; G9 vibe; rule "
    "`correspondence-grading`), before you act on it: the grade says how much of one thing's structure the match keeps, "
    "never how sure you are; a code path that does what a sentence says is G2, never G0 or G1; a match that keeps only "
    "part is G4 or lower, and when unsure take the lower grade. In what "
    "you tell the person, say each grade in plain words beside the claim it qualifies.")


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    if not isinstance(payload, dict) or not str(payload.get("prompt") or "").strip():
        return 0
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": INSTRUCTION}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
