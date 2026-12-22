#!/usr/bin/env python3
"""check_state_files — THE GATE for states files, `*states.md` (rule 28 · rule 24).

THE SHAPE IT CHECKS:

    DESIGN.md holds prose, section by section, where a section is a feature.
    A feature may have its own DESIGN.md in its own dir.
    Every dir with a DESIGN.md has one `_states` rule per identity: its DEV board
      (`<project>_dev_states.md`, or the one board it has today) and, once it has work
      to track, its WORK board (`<project>_work_states.md`).
    A `_states` rule is N TABLES, each the process by which one type of deliverable is produced:
      columns = that process's general states, stated once in its dev flow; rows = the deliverables,
      every state a row has reached marked; a row is never removed for having reached its last state.
    The tables are ONE CHAIN, drawn in the board's one mermaid diagram: each table a node labelled with its
      heading, one arrow from each table to the table its finished rows feed, every table reaching the ONE TOP —
      `THE VERSIONS`, ending at `RELEASED`, on a DEV board; `THE DELIVERABLES`, ending at `DELIVERED`, on a WORK
      board — and no other table ending there; one flow is one table, so no two tables name one dev flow.
    The architecture map, the dev flows and the design each live in their own
      rule or document, and every DESIGN.md is cohered into the top-level design.

A `_states.md` holds workflow tables and nothing else. Prose has homes —
`DESIGN.md`, the diagram rules, the top-level design — and none of them is this file.

A gate adds DETECTION, never authority (rule 24): the law binds whether or not this
runs; this is what catches a file drifting from it.

    python3 <the state-file skill's folder>/check_state_files.py [paths…]   # exit 1 if deformed; a pass names every file
    python3 <the state-file skill's folder>/check_state_files.py --json     # machine-readable

Paths may be relative or absolute — every argument is made absolute first. Point it at
the board you mean: the per-dir laws depend on which dir the board sits in.

Zero files checked is NOT a pass: with nothing to check it says so and exits 1.

It checks SHAPE. Whether each row's pointer resolves (rule 29) is not checked here.

THIS FILE SHIPS INSIDE THE AIOS, beside the skill that authors the files it checks:
rules 28 and 28b and every dev flow bind to it, so a runner never reaches outside the
AIOS to satisfy the AIOS.

ITS LOCATION IS LOAD-BEARING: `--root` defaults RELATIVE TO THIS FILE — three levels up
from a project's copy (`<project>/.claude/skills/<this skill>/`), two up from the host AIOS's
`<aios>/skills/state-file/`. Move this file and the default scans the wrong tree; fix the
default and run it from an unrelated cwd before trusting it.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

# A HEADER + a leading BANNER (what the table is, its law, its pointer) is the
# only prose a states file may carry. These are the budgets, deliberately tight.
MAX_PREAMBLE_CHARS = 1_500     # everything before the first table row
MAX_CELL_CHARS = 300           # a cell is a STATE or a POINTER, never a narrative
                               # (a `## ` heading that OWNS a table is a workflow header,
                               # not prose — see _heading_owns_table below)
MAX_TRAILING_CHARS = 400       # a short residue/pointer footer, nothing more
                               # (the chain's one mermaid diagram is not counted in the preamble)

# THE ONE TOP of each identity's board (rule 28): its heading, and its last step.
TOP = {"DEV": ("THE VERSIONS", "RELEASED"), "WORK": ("THE DELIVERABLES", "DELIVERED")}
_FENCE = re.compile(r"^\s*```")
_NODE = re.compile(r'([A-Za-z_][\w-]*)\s*\[\s*"([^"]*)"\s*\]|([A-Za-z_][\w-]*)\s*\[([^\]"]*)\]')
_EDGE = re.compile(r"([A-Za-z_][\w-]*)\s*(?:-->|==>|-\.->)\s*(?:\|[^|]*\|\s*)?([A-Za-z_][\w-]*)")
_FLOW = re.compile(r"`([^`]+)`")
# A table's phases line: the line between its heading and its header row that holds the word, wherever the word sits.
_PHASES = re.compile(r"(?i)\bphases\b")

_ROW = re.compile(r"^\s*\|")
_SEPARATOR = re.compile(r"^\s*\|(\s*:?-+:?\s*\|)+\s*$")
_SECTION = re.compile(r"^#{2,3} ")
_NOTE_HEADERS = {"note", "notes", "comment", "comments", "remarks"}
_PHASE_HOLDER_HEADERS = {"phase", "phases", "state", "status", "stage"}


def _heading_owns_table(lines: list[str], idx: int) -> bool:
    """A `## ` heading is a WORKFLOW HEADER if a table follows it before the next
    heading. A state file is N tables — one per workflow type, rows = tasks,
    columns = that workflow's phases. Only a heading with no
    table under it is appended prose."""
    for l in lines[idx + 1:]:
        if _SECTION.match(l):
            return False
        if _ROW.match(l):
            return True
    return False


def _cell_count(line: str) -> int:
    """How many cells a table row holds, as Markdown splits it: a `|` inside a backtick code span, or escaped as `\\|`,
    is text and splits nothing; the leading and trailing pipes bound the row."""
    count, code, i, s = 0, False, 0, line.strip()
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            i += 2
            continue
        if c == "`":
            code = not code
        elif c == "|" and not code:
            count += 1
        i += 1
    if not s.startswith("|"):
        count += 1
    if not s.endswith("|") or s.endswith("\\|"):
        count += 1
    return count - 1


def _has_stack(proj: str) -> bool:
    """Rule 23: a project with a DESIGN.md owes its stack — a mermaid flowchart with at least one
    dependency arrow — in `.claude/rules/21-architecture-diagrams.md`. A lone placeholder box is no stack."""
    try:
        with open(os.path.join(proj, ".claude", "rules", "21-architecture-diagrams.md")) as fh:
            text = fh.read()
    except OSError:
        return False
    return "```mermaid" in text and "flowchart" in text and "-->" in text


def _mermaid_blocks(lines: list[str]) -> list[tuple[int, int]]:
    """Each ```mermaid block as (its opening fence's index, its closing fence's index)."""
    out, start = [], None
    for i, l in enumerate(lines):
        if start is None and l.strip().startswith("```mermaid"):
            start = i
        elif start is not None and _FENCE.match(l):
            out.append((start, i))
            start = None
    return out


def _tables(lines: list[str]) -> list[dict]:
    """Each table of the board: the heading that owns it, its header's columns, and the dev flow its phases line names."""
    out = []
    for i, l in enumerate(lines):
        if not (_SECTION.match(l) and _heading_owns_table(lines, i)):
            continue
        name = " ".join(l.lstrip("#").split())
        flow, flows, columns = None, [], []
        for j in range(i + 1, len(lines)):
            if _ROW.match(lines[j]):
                columns = [c.strip().strip("*` ") for c in lines[j].strip().strip("|").split("|")]
                break
            if flow is None and _PHASES.search(lines[j]):
                flows = [t.split()[0] for t in _FLOW.findall(lines[j][_PHASES.search(lines[j]).start():]) if t.split()]
                flow = flows[0] if flows else None
        out.append({"name": name, "line": i + 1, "columns": columns, "flow": flow, "flows": flows if flow else []})
    return out


def _check_chain(path: str, lines: list[str], mermaid: list[tuple[int, int]]) -> list[dict]:
    """Rule 28's chain: one diagram, every table a node of it, one arrow out of each table but the top, every table
    reaching the one top, the top its identity's, no other table ending where the top does, one table per dev flow."""
    ident = "WORK" if os.path.basename(path).endswith("_work_states.md") else "DEV"
    top_name, top_step = TOP[ident]
    tables = _tables(lines)
    out: list[dict] = []
    if not mermaid:
        return [{"kind": "no_chain_diagram",
                 "detail": f"no mermaid diagram — a board's {len(tables)} table(s) are one chain, drawn in one mermaid "
                           f"flowchart: each table a node labelled with its heading, an arrow from each table to the "
                           f"table its finished rows feed, up to the one top, `{top_name}` (rule 28)"}]
    if len(mermaid) > 1:
        out.append({"kind": "many_diagrams",
                    "detail": f"{len(mermaid)} mermaid diagrams (lines "
                              f"{', '.join(str(a + 1) for a, _ in mermaid)}) — a board holds its tables and their ONE "
                              f"diagram (rule 28)"})
    a, b = mermaid[0]
    labels: dict[str, str] = {}
    edges: list[tuple[str, str]] = []
    for l in lines[a + 1:b]:
        if l.strip().startswith("%%"):
            continue
        for m in _NODE.finditer(l):
            nid, label = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
            labels[nid] = " ".join(label.replace("#quot;", '"').split())   # a quote in a heading is `#quot;` in its node
        bare = _NODE.sub(lambda m: m.group(1) or m.group(3), l)
        edges += [(m.group(1), m.group(2)) for m in _EDGE.finditer(bare)]
    by_name = {t["name"]: t for t in tables}
    node_of = {label: nid for nid, label in labels.items()}
    for t in tables:
        if t["name"] not in node_of:
            out.append({"kind": "table_not_in_chain",
                        "detail": f"the table `{t['name']}` (line {t['line']}) is no node of the diagram — every table "
                                  f"is a node, labelled with its heading word for word (rule 28)"})
    for nid, label in labels.items():
        if label not in by_name:
            out.append({"kind": "node_names_no_table",
                        "detail": f"the diagram's node `{nid}` is labelled {label!r}, which heads no table of the "
                                  f"board — a node is a table, labelled with its heading word for word"})
    nexts: dict[str, list[str]] = {}
    for x, y in edges:
        nexts.setdefault(x, []).append(y)
    names = [t["name"] for t in tables if t["name"] in node_of]
    tops = [n for n in names if not nexts.get(node_of[n])]
    if not tops:
        out.append({"kind": "no_top",
                    "detail": f"every table has an arrow out — the chain has no top; its top is `{top_name}`, ending "
                              f"at `{top_step}`, with no arrow out (rule 28)"})
    elif len(tops) > 1:
        out.append({"kind": "many_tops",
                    "detail": f"{len(tops)} tables have no arrow out ({', '.join(tops)}) — there is ONE top, "
                              f"`{top_name}`, and every other table feeds the table above it (rule 28)"})
    for n in tops:
        t = by_name[n]
        if n != top_name or not t["columns"] or t["columns"][-1].upper() != top_step:
            out.append({"kind": "wrong_top",
                        "detail": f"the chain's top is `{n}`, ending at `{t['columns'][-1] if t['columns'] else '?'}` "
                                  f"— the top of a {ident} board is `{top_name}`, its last step `{top_step}`: "
                                  + ("the full version of its project released from its devspace" if ident == "DEV"
                                     else "a deliverable handed out from its workspace") + " (rule 28)"})
    if len(tops) == 1:
        top = node_of[tops[0]]
        for n in names:
            seen, cur = set(), node_of[n]
            todo = [cur]
            while todo:
                cur = todo.pop()
                if cur == top:
                    break
                if cur not in seen:
                    seen.add(cur)
                    todo += nexts.get(cur, [])
            if cur != top:
                out.append({"kind": "outside_the_chain",
                            "detail": f"`{n}` does not reach the top `{tops[0]}` through the tables above it — "
                                      f"every flow moves up to the top (rule 28)"})
    for t in tables:
        if t["name"] in tops or not t["columns"]:
            continue
        if t["columns"][-1].upper() in {s for _, s in TOP.values()}:
            out.append({"kind": "second_top",
                        "detail": f"`{t['name']}` (line {t['line']}) ends at `{t['columns'][-1]}` — only the top ends "
                                  f"in a release or a deliverable; a table below it ends at the step its own flow "
                                  f"finishes, and the version that carries it is a row of the top (rule 28)"})
    by_flow: dict[str, list[str]] = {}
    for t in tables:
        if t["flow"]:
            by_flow.setdefault(t["flow"], []).append(t["name"])
    for flow, ts in by_flow.items():
        held = signatures_in(os.path.expanduser(flow) if flow.startswith("~")
                             else os.path.join(os.path.dirname(os.path.abspath(path)), flow))
        if len(ts) > 1 and not all(t in held for t in ts):
            out.append({"kind": "one_flow_two_tables",
                        "detail": f"{len(ts)} tables name the dev flow `{flow}` ({'; '.join(ts)}) — one flow is "
                                  f"one table: fold them into one, their rows together (rule 28)"})
    return out


# ── THE IDS, THE SIGNATURES AND THE CHECK AGAINST WHAT EXISTS (rule 28: a board is never stale) ──────────────────────
# A table's first column is `id`, its last `NEXT` (the top has none), and the columns between are its flow's steps.
# The flow's signature, a ```signature block in the dev flow or skill the phases line names, says which ids the flow
# takes and the check each step's done state must pass. A cell is empty, or holds what its step output for the id.

ID = r"[A-Z]{1,4}[0-9][0-9.]*[a-z]?"
_ID = re.compile(ID)
_DECL = re.compile(r"\*\*(" + ID + r")(?= ·|\*\*)")
_MARKS = {"●", "◐", "○", "✔", "✓", "✅", "x", "X", "yes", "done"}
CLOSURE = {"DEV": "RELEASE", "WORK": "DELIVER"}
_SUBPROCESS_TIMEOUT = 120

# The universal flows: the two closures, RELEASE and DELIVER, and the two tables every board may hold, whose flows ship
# with the template's skills. Their signatures are known here; a project's own flow file, named on the table's phases
# line and holding a signature for the same heading, takes their place.
BUILTIN = {
    "OPEN": {"takes": ["*"], "ids": "board",
             "steps": [("RAISED", ["evidence"]), ("PUT", ["evidence"]), ("RULED", ["evidence"]),
                       ("CLEARED", ["evidence"])]},
    "THE VERSIONS": {"takes": ["V"], "ids": "design", "steps": [("MADE", ["carried"]), ("RELEASED", ["evidence"])]},
    "THE DELIVERABLES": {"takes": ["DL"], "ids": "design",
                         "steps": [("MADE", ["carried"]), ("DELIVERED", ["evidence"])]},
    "THE PROJECTS": {"takes": ["*"], "ids": "board",
                     "steps": [("OUTSTANDING", ["child-short"]), ("CLEAR", ["child-clear"])]},
}


def _cells(line: str) -> list[str]:
    """A table row's cells as Markdown splits it: a `|` inside a backtick code span, or escaped, splits nothing."""
    out, cur, code, i, s = [], "", False, 0, line.strip()
    if s.startswith("|"):
        s = s[1:]
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            cur += s[i:i + 2]
            i += 2
            continue
        if c == "`":
            code = not code
        if c == "|" and not code:
            out.append(cur.strip())
            cur = ""
        else:
            cur += c
        i += 1
    if cur.strip():
        out.append(cur.strip())
    return out


def _join(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def _ident(path: str) -> str:
    return "WORK" if os.path.basename(path).endswith("_work_states.md") else "DEV"


def _project(path: str) -> str:
    d = os.path.dirname(os.path.abspath(path))
    return d[: -len("/.claude/rules")] if d.endswith("/.claude/rules") else d


def design_ids(proj: str) -> tuple[dict[str, str], list[str]]:
    """Every id the project's design declares — written in bold at the head of its statement, in `DESIGN.md` or a
    page of `design/` — with the file that declares it; and the ids declared more than once."""
    files = [os.path.join(proj, "DESIGN.md")]
    for dp, _, fns in os.walk(os.path.join(proj, "design")):
        files += [os.path.join(dp, f) for f in sorted(fns) if f.endswith(".md") and f != "CLAUDE.md"]
    found: dict[str, str] = {}
    twice: list[str] = []
    for f in files:
        try:
            text = open(f).read().splitlines()
        except OSError:
            continue
        fenced = False
        for l in text:
            if _FENCE.match(l) or l.strip().startswith("~~~"):
                fenced = not fenced
                continue
            if fenced:
                continue
            for m in _DECL.finditer(l):
                if m.group(1) in found:
                    twice.append(m.group(1))
                else:
                    found[m.group(1)] = f
    return found, sorted(set(twice))


def signatures_in(path: str) -> dict[str, dict]:
    """The ```signature blocks of a dev flow or skill: flow name → what it takes, whose ids, and each step's checks."""
    try:
        lines = open(path).read().splitlines()
    except OSError:
        return {}
    out, block = {}, None
    for l in lines:
        t = l.strip()
        if block is None:
            if t.startswith("```signature"):
                block = []
            continue
        if t.startswith("```"):
            sig = {"takes": [], "ids": "design", "steps": [], "file": path}
            name = None
            for b in block:
                if ":" not in b:
                    continue
                k, v = b.split(":", 1)
                k, v = k.strip(), v.strip()
                if k == "flow":
                    name = v
                elif k == "takes":
                    head = v.split("—")[0].split("·")[0]
                    sig["takes"] = [w for w in head.split() if w.isalpha() and w.isupper()]
                    if "ids: board" in v:
                        sig["ids"] = "board"
                elif k == "ids":
                    sig["ids"] = v.split()[0]
                else:
                    sig["steps"].append((k, [c.strip() for c in v.split(" + ") if c.strip()]))
            if name:
                out[name] = sig
            block = None
        else:
            block.append(t)
    return out


def parse_board(path: str) -> dict:
    """A board as the id check reads it: each table's heading, header, flow file and rows (line index and cells)."""
    lines = open(path).read().splitlines()
    tables = []
    for t in _tables(lines):
        i = t["line"] - 1
        hdr = next((j for j in range(i + 1, len(lines)) if _ROW.match(lines[j])), None)
        if hdr is None or hdr + 1 >= len(lines) or not _SEPARATOR.match(lines[hdr + 1]):
            continue
        rows, j = [], hdr + 2
        while j < len(lines) and _ROW.match(lines[j]):
            rows.append((j, _cells(lines[j])))
            j += 1
        tables.append({**t, "header": _cells(lines[hdr]), "hdr": hdr, "rows": rows})
    return {"path": path, "lines": lines, "tables": tables, "ident": _ident(path)}


def _sig_for(board: dict, t: dict) -> dict | None:
    for f in t.get("flows") or ([t["flow"]] if t["flow"] else []):
        f = os.path.expanduser(f) if f.startswith("~") else os.path.join(os.path.dirname(board["path"]), f)
        sig = signatures_in(f).get(t["name"]) if os.path.isfile(f) else None
        if sig:
            return sig
    b = BUILTIN.get(t["name"])
    return {**b, "file": board["path"]} if b else None


def _is_id_table(t: dict) -> bool:
    return bool(t["header"]) and t["header"][0].strip("*` ").lower() == "id"


def _steps(board: dict, t: dict) -> list[str]:
    h = [c.strip("*` ") for c in t["header"]]
    return h[1:-1] if h and h[-1].upper() == "NEXT" else h[1:]


def _row_id(cell: str) -> str | None:
    m = _ID.match(cell.strip("*` "))
    return m.group(0) if m else None


def _git(cwd: str, *args: str) -> tuple[int, str]:
    import subprocess
    try:
        r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=_SUBPROCESS_TIMEOUT)
        return r.returncode, r.stdout
    except (OSError, subprocess.SubprocessError):
        return 1, ""


_ON_BRANCH: dict[tuple[str, str], bool] = {}


def _evidence(board_dir: str, cell: str) -> list[str]:
    """What is wrong with a cell's evidence: each item is a path that exists, `path#text` a file holding the text, or
    `git:<commit>` a commit the branch holds. An empty list means every item was found."""
    bad = []
    for item in [x.strip().strip("`") for x in cell.split(" · ") if x.strip()]:
        if item in _MARKS:
            bad.append(f"`{item}` is a mark, not what the step output")
        elif item.startswith("git:"):
            sha = item[4:].strip()
            if (board_dir, sha) not in _ON_BRANCH:      # one question to git for each commit a board names, however many cells name it
                _ON_BRANCH[(board_dir, sha)] = _git(board_dir, "merge-base", "--is-ancestor", sha, "HEAD")[0] == 0
            if not _ON_BRANCH[(board_dir, sha)]:
                bad.append(f"the commit `{sha}` is not on this branch")
        else:
            path, _, text = item.partition("#")
            full = os.path.expanduser(path) if path.startswith("~") else os.path.join(board_dir, path)
            if not os.path.exists(full):
                bad.append(f"`{path}` does not exist")
            elif text:
                try:
                    if text not in open(full, errors="replace").read():
                        bad.append(f"`{path}` does not hold {text!r}")
                except OSError:
                    bad.append(f"`{path}` cannot be read")
    return bad


def _child_short(board_dir: str, id_cell: str) -> tuple[bool | None, str]:
    """Whether a child project's boards hold a row short of its last step; None when no board of it is found."""
    m = re.search(r"`([^`]+)`", id_cell)
    if not m:
        return None, ""
    p = m.group(1)
    full = os.path.expanduser(p) if p.startswith("~") else os.path.normpath(os.path.join(board_dir, p))
    boards = [full] if os.path.isfile(full) else sorted(
        os.path.join(full, ".claude", "rules", f) for f in (os.listdir(os.path.join(full, ".claude", "rules"))
                                                           if os.path.isdir(os.path.join(full, ".claude", "rules")) else [])
        if f.endswith("states.md"))
    if not boards:
        return None, p
    short = False
    for b in boards:
        try:
            pb = parse_board(b)
        except OSError:
            continue
        for t in pb["tables"]:
            n = len(_steps(pb, t)) if _is_id_table(t) else len(t["header"]) - 1
            for _, cells in t["rows"]:
                steps = cells[1:1 + n] + [""] * (n - len(cells[1:1 + n]))
                if any(not c.strip() for c in steps):
                    short = True
    return short, p


def _computed(check: str, ctx: dict, board: dict, t: dict, cells: list[str]) -> tuple[bool, str] | None:
    """A check that needs nothing from the cell: whether the step is done for this id, and what the cell then holds.
    None for a check the cell's own evidence answers."""
    board_dir = os.path.dirname(board["path"])
    rid = _row_id(cells[0]) or ""
    n = re.sub(r"^[A-Z]+", "", rid)
    sig_dir = os.path.dirname(ctx["sig"][t["name"]]["file"])
    word, _, rest = check.partition(" ")
    rest = rest.replace("{id}", rid).replace("{n}", n)
    if word == "evidence":
        return None
    if word == "declared":
        f = ctx["design"].get(rid)
        return (f is not None, os.path.relpath(f, board_dir) if f else "")
    if word in ("contains", "git"):
        m = re.match(r'(?:(\S+)\s+)?(\S+)\s+"(.*)"\s*$', rest)
        if not m:
            return False, ""
        ref, path, text = m.group(1), m.group(2), m.group(3)
        if word == "contains":
            full = os.path.expanduser(path) if path.startswith("~") else os.path.join(sig_dir, path)
            try:
                ok = text in open(full, errors="replace").read()
            except OSError:
                ok = False
            shown = path if path.startswith("~") else os.path.relpath(os.path.normpath(full), board_dir)
            return ok, shown
        code, out = _git(sig_dir, "show", f"{ref}:{path}")
        return (code == 0 and text in out), f"{ref}:{path}"
    if word == "version":
        parts = rest.split()
        if len(parts) != 3:
            return False, ""
        path, key, want = parts
        full = os.path.expanduser(path) if path.startswith("~") else os.path.join(sig_dir, path)
        num = lambda v: tuple(int(x) for x in re.findall(r"\d+", str(v)))
        try:
            ok = num(json.load(open(full))[key]) >= num(want)
        except (OSError, ValueError, KeyError, TypeError):
            ok = False
        return ok, path if path.startswith("~") else os.path.relpath(os.path.normpath(full), board_dir)
    if word == "carried":
        mine = {t["name"], CLOSURE[board["ident"]]} if t["name"] == TOP[board["ident"]][0] else {t["name"]}
        carriers = []
        for b in ctx["boards"]:
            for bt in b["tables"]:
                if not _is_id_table(bt) or [c.strip("*` ").upper() for c in bt["header"]][-1] != "NEXT":
                    continue
                k = len(bt["header"])
                for _, rc in bt["rows"]:
                    rc = rc + [""] * (k - len(rc))
                    flow, _, to = rc[-1].partition(" · ")
                    if flow.strip() in mine and to.strip() == rid:
                        carriers.append((_row_id(rc[0]) or "?", all(c.strip() for c in rc[1:-1])))
        ok = bool(carriers) and all(done for _, done in carriers)
        shown = "carried: " + " ".join(i for i, _ in carriers)
        return ok, shown if len(shown) <= 200 else f"carried: {len(carriers)} rows"
    if word in ("child-short", "child-clear"):
        short, p = _child_short(board_dir, cells[0])
        if short is None:
            return False, ""
        return (short if word == "child-short" else not short), p
    if word == "cmd":
        import subprocess
        try:
            ok = subprocess.run(rest, shell=True, cwd=sig_dir, capture_output=True,
                                timeout=_SUBPROCESS_TIMEOUT).returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        return ok, "its flow's command"
    return False, ""


def _context(path: str) -> dict:
    proj = _project(path)
    rules = os.path.dirname(os.path.abspath(path))
    boards = []
    for f in sorted(os.listdir(rules)):
        if f.endswith("states.md"):
            try:
                boards.append(parse_board(os.path.join(rules, f)))
            except OSError:
                pass
    design, twice = design_ids(proj)
    return {"proj": proj, "boards": boards, "design": design, "twice": twice, "sig": {}}


def check_ids(path: str, write: bool = False) -> list[dict]:
    """Rule 28, a board is never stale: every table an id table with its flow's signature; every design id a row and
    every design-kind row id declared; every NEXT a table of the board or its closure; every cell agreeing with its
    step's check against what exists. With `write`, the cells a check computes are written first."""
    ctx = _context(os.path.abspath(path))
    board = next(b for b in ctx["boards"] if os.path.samefile(b["path"], path))
    board_dir = os.path.dirname(board["path"])
    out: list[dict] = []
    top_name = TOP[board["ident"]][0]
    closure = CLOSURE[board["ident"]]
    names = {t["name"] for t in board["tables"]}
    by_table = {t["name"]: t for t in board["tables"]}
    for b in ctx["boards"]:
        for t in b["tables"]:
            if b is board or t["name"] not in ctx["sig"]:
                s = _sig_for(b, t)
                if s:
                    ctx["sig"].setdefault(t["name"], s)
    old = [t["name"] for t in board["tables"] if not _is_id_table(t)]
    if old:
        out.append({"kind": "not_an_id_table",
                    "detail": f"{len(old)} table(s) do not move ids ({', '.join(old[:6])}{'…' if len(old) > 6 else ''}) "
                              f"— a table's first column is `id`, its last `NEXT`, and the columns between are its "
                              f"flow's steps, each cell empty or holding what the step output for that id (rule 28)"})
    changed = False
    on_board: set[str] = set()
    edges: set[tuple[str, str]] = set()
    for t in board["tables"]:
        if not _is_id_table(t):
            continue
        hdr = [c.strip("*` ") for c in t["header"]]
        is_top = t["name"] == top_name
        has_next = hdr[-1].upper() == "NEXT"
        if is_top and has_next:
            out.append({"kind": "top_has_next",
                        "detail": f"`{t['name']}` is the board's closure and has a NEXT column — nothing follows "
                                  f"{closure}: when an id closes, the next work starts back at the top"})
        if not is_top and not has_next:
            out.append({"kind": "no_next_column",
                        "detail": f"`{t['name']}` (line {t['line']}) has no NEXT column — a row's last cell names "
                                  f"the flow its id goes to next, up to {closure}"})
        sig = ctx["sig"].get(t["name"])
        steps = _steps(board, t)
        if not sig:
            out.append({"kind": "no_signature",
                        "detail": f"`{t['name']}` (line {t['line']}) names no flow that states its signature — the dev "
                                  f"flow or skill its phases line names holds a ```signature block: `flow: "
                                  f"{t['name']}`, `takes: <id prefixes> · ids: design` (or `ids: board`), then one "
                                  f"line per step with its check"})
            continue
        want = [s for s, _ in sig["steps"]]
        if [s.upper() for s in steps] != [s.upper() for s in want]:
            out.append({"kind": "steps_differ",
                        "detail": f"`{t['name']}` has the steps {' → '.join(steps) or '(none)'}; its flow's signature "
                                  f"({os.path.relpath(sig['file'], board_dir)}) has {' → '.join(want)}"})
            continue
        seen: set[str] = set()
        for li, cells in t["rows"]:
            cells = cells + [""] * (len(hdr) - len(cells))
            rid = _row_id(cells[0])
            bare = cells[0].strip("*` ")
            if not rid or (sig["ids"] == "design" and bare != rid):
                out.append({"kind": "row_without_id",
                            "detail": f"line {li + 1} of `{t['name']}` opens with {cells[0][:50]!r} — a row is one "
                                      f"id" + (", alone in its first cell: what it is, is stated where the design "
                                               "declares it" if sig["ids"] == "design" else
                                               ", then ` — ` and its one line")})
                continue
            if "*" not in sig["takes"] and re.sub(r"[0-9].*$", "", rid) not in sig["takes"]:
                out.append({"kind": "id_not_taken",
                            "detail": f"`{rid}` (line {li + 1}) is on `{t['name']}`, whose flow takes "
                                      f"{' '.join(sig['takes'])} ids"})
            if rid in seen:
                out.append({"kind": "id_twice", "detail": f"`{rid}` has two rows in `{t['name']}` — one id, one row"})
            seen.add(rid)
            on_board.add(rid)
            if sig["ids"] == "design" and rid not in ctx["design"]:
                out.append({"kind": "id_not_in_design",
                            "detail": f"`{rid}` (line {li + 1}, `{t['name']}`) is declared nowhere in the design — an "
                                      f"id comes from the design: `**{rid} · …` at the head of its statement, or a row "
                                      f"of `design/ids.md`"})
            for k, (step, checks) in enumerate(sig["steps"], start=1):
                cell = cells[k].strip()
                computed = [_computed(c, ctx, board, t, cells) for c in checks]
                needs_evidence = any(c is None for c in computed)
                real = [c for c in computed if c is not None]
                if not needs_evidence:
                    ok = all(c[0] for c in real)
                    value = " · ".join(f"`{c[1]}`" if c[1] and " " not in c[1] else c[1] for c in real) if ok else ""
                    if cell != value:
                        if write:
                            cells[k] = value
                            board["lines"][li] = _join(cells)
                            changed = True
                        elif ok:
                            out.append({"kind": "stale_cell",
                                        "detail": f"`{rid}` · {step} (line {li + 1}) is done — its check "
                                                  f"({' + '.join(checks)}) passes — and its cell does not say so; "
                                                  f"it holds {value}"})
                        else:
                            out.append({"kind": "false_done",
                                        "detail": f"`{rid}` · {step} (line {li + 1}) says {cell[:60]!r} and its check "
                                                  f"({' + '.join(checks)}) does not pass"})
                elif cell:
                    bad = _evidence(board_dir, cell) + [f"its check `{checks[i]}` does not pass"
                                                        for i, c in enumerate(computed) if c is not None and not c[0]]
                    if bad:
                        out.append({"kind": "false_done",
                                    "detail": f"`{rid}` · {step} (line {li + 1}): {'; '.join(bad)} — a done step's "
                                              f"cell holds what shows it: a path that exists, `path#text`, or "
                                              f"`git:<commit>`"})
            if has_next:
                nxt = cells[len(hdr) - 1].strip()
                flow, to = nxt.partition(" · ")[0].strip(), nxt.partition(" · ")[2].strip()
                target = top_name if flow == closure else flow
                if not nxt:
                    out.append({"kind": "no_next",
                                "detail": f"`{rid}` (line {li + 1}, `{t['name']}`) names no next flow — its last cell "
                                          f"is the table it goes to next, or `{closure}`"})
                elif target not in names or flow == top_name:
                    out.append({"kind": "next_names_no_flow",
                                "detail": f"`{rid}` (line {li + 1}) goes next to {flow!r}, which is no table of this "
                                          f"board" + (f" — the closure is written `{closure}`" if flow == top_name
                                                      else f" and not its closure, `{closure}`")})
                else:
                    edges.add((t["name"], target))
                    if to and _is_id_table(by_table[target]) and to not in {
                            _row_id(c[0]) for _, c in by_table[target]["rows"]}:
                        out.append({"kind": "next_names_no_row",
                                    "detail": f"`{rid}` (line {li + 1}) goes next to `{to}` in `{target}`, which has "
                                              f"no such row"})
    if changed:
        with open(board["path"], "w") as fh:
            fh.write("\n".join(board["lines"]) + "\n")
    # every arrow the rows' NEXT cells make is drawn
    mer = _mermaid_blocks(board["lines"])
    if mer and edges:
        a, b = mer[0]
        labels, drawn = {}, set()
        for l in board["lines"][a + 1:b]:
            for m in _NODE.finditer(l):
                nid, label = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
                labels[nid] = " ".join(label.replace("#quot;", '"').split())   # a quote in a heading is `#quot;` in its node
            bare = _NODE.sub(lambda m: m.group(1) or m.group(3), l)
            drawn |= {(m.group(1), m.group(2)) for m in _EDGE.finditer(bare)}
        drawn = {(labels.get(x, x), labels.get(y, y)) for x, y in drawn}
        for x, y in sorted(edges - drawn):
            out.append({"kind": "arrow_not_drawn",
                        "detail": f"rows of `{x}` go next to `{y}`, and the diagram has no arrow `{x}` → `{y}`"})
    # every design id is a row of some table of the project's boards
    if not old:
        everywhere = set(on_board)
        for b in ctx["boards"]:
            if b is not board:
                for t in b["tables"]:
                    everywhere |= {_row_id(c[0]) for _, c in t["rows"] if c}
        missing = sorted(i for i in ctx["design"] if i not in everywhere)
        if missing:
            out.append({"kind": "design_id_on_no_table",
                        "detail": f"{len(missing)} id(s) the design declares are a row of no table: "
                                  f"{' '.join(missing[:30])}{'…' if len(missing) > 30 else ''} — every thing the design "
                                  f"names moves through the flow that builds it"})
        if ctx["twice"]:
            out.append({"kind": "id_declared_twice",
                        "detail": f"the design declares {' '.join(ctx['twice'][:20])} more than once — an id is "
                                  f"declared once, and referred to everywhere else without the bold"})
    return out


def finished_rows(path: str) -> list[dict]:
    """Every row of a board that has reached its table's last step — each step's cell holding what shows it — with the
    flow it goes to next: what a program that acts on a finished row reads."""
    board = parse_board(os.path.abspath(path))
    out = []
    for t in board["tables"]:
        if not _is_id_table(t):
            continue
        steps = _steps(board, t)
        has_next = [c.strip("*` ").upper() for c in t["header"]][-1] == "NEXT"
        for li, cells in t["rows"]:
            cells = cells + [""] * (len(t["header"]) - len(cells))
            rid = _row_id(cells[0])
            if rid and steps and all(c.strip() for c in cells[1:1 + len(steps)]):
                out.append({"board": os.path.abspath(path), "table": t["name"], "id": rid, "line": li + 1,
                            "last_step": steps[-1], "next": cells[-1].strip() if has_next else None})
    return out


def check(path: str) -> list[dict]:
    try:
        with open(path) as fh:
            lines = fh.read().splitlines()
    except OSError as e:
        return [{"kind": "unreadable", "detail": str(e)}]

    first_row = next((i for i, l in enumerate(lines) if _ROW.match(l)), None)
    out: list[dict] = []

    if first_row is None:
        return [{"kind": "no_table",
                 "detail": "a _states file IS one table; this one has no table at all"}]

    mermaid = _mermaid_blocks(lines)
    in_diagram = {i for a, b in mermaid for i in range(a, b + 1)}
    preamble = sum(len(l) + 1 for i, l in enumerate(lines[:first_row]) if i not in in_diagram)
    if preamble > MAX_PREAMBLE_CHARS:
        out.append({"kind": "preamble_too_long",
                    "detail": f"{preamble:,} chars before the first row "
                              f"(max {MAX_PREAMBLE_CHARS:,}) — the header states what the "
                              f"table is and points at the design; it does not explain it"})

    last_row = max(i for i, l in enumerate(lines) if _ROW.match(l))
    sections = [(i + 1, l) for i, l in enumerate(lines)
                if _SECTION.match(l) and i > first_row and not _heading_owns_table(lines, i)]
    if sections:
        out.append({"kind": "appended_prose",
                    "detail": f"{len(sections)} prose section(s) with no table under them — "
                              f"first at line {sections[0][0]}: {sections[0][1][:70]!r}. "
                              f"A `## ` heading in a states file introduces a WORKFLOW TABLE; "
                              f"prose belongs in DESIGN.md / the diagram rules / the top-level design",
                    "sections": len(sections)})

    trailing = sum(len(l) + 1 for l in lines[last_row + 1:] if l.strip())
    if trailing > MAX_TRAILING_CHARS and not sections:
        out.append({"kind": "trailing_prose",
                    "detail": f"{trailing:,} chars of prose after the last row "
                              f"(max {MAX_TRAILING_CHARS:,})"})

    # THE COLUMNS ARE THE PHASES (rule 28b: rows = tasks · columns = phases · `●` = reached). A header
    # cell NAMED like a phase-holder means the phase lives in a cell as a word, not across the columns;
    # a header cell named like a note means notes are being kept in the board (rule 28: never a note).
    for i in range(len(lines) - 1):
        if not (_ROW.match(lines[i]) and _SEPARATOR.match(lines[i + 1])):
            continue
        header = [c.strip().strip("*`").lower() for c in lines[i].split("|")[1:-1]]
        if any(h in _NOTE_HEADERS for h in header):
            out.append({"kind": "notes_column",
                        "detail": f"the table at line {i + 1} has a notes column — a board shows "
                                  f"deliverables moving through phases and nothing else; notes go "
                                  f"to the project's scratchpad rule"})
        if any(h in _PHASE_HOLDER_HEADERS for h in header):
            out.append({"kind": "phase_as_value",
                        "detail": f"the table at line {i + 1} keeps the state as a WORD in one "
                                  f"column — the COLUMNS are the states, one per state, and every "
                                  f"state a row has reached is marked `●` (rule 28)"})
        # EVERY ROW HAS ITS HEADER'S CELLS: a row with fewer cells reads its marks under the wrong states, and one
        # with more holds marks under no state at all — either way the board says something false about that row.
        width = _cell_count(lines[i])
        j = i + 2
        while j < len(lines) and _ROW.match(lines[j]):
            n = _cell_count(lines[j])
            if n != width:
                out.append({"kind": "cell_count",
                            "detail": f"line {j + 1} has {n} cells where its table's header (line {i + 1}) has "
                                      f"{width} — every row carries one cell per column, so each mark sits under "
                                      f"the state it reached (rule 28)"})
            j += 1

    out += _check_chain(path, lines, mermaid)
    out += check_ids(path)

    worst = 0
    worst_line = 0
    for i, l in enumerate(lines):
        if not _ROW.match(l):
            continue
        for cell in l.split("|")[1:-1] or l.split("|")[1:]:
            if len(cell) > worst:
                worst, worst_line = len(cell), i + 1
    if worst > MAX_CELL_CHARS:
        out.append({"kind": "essay_cell",
                    "detail": f"a cell on line {worst_line} is {worst:,} chars "
                              f"(max {MAX_CELL_CHARS}) — evidence is a POINTER "
                              f"(a path, a commit, a doc), never a paragraph (rule 29)",
                    "chars": worst})
    return out


# What to do about each kind of finding, so the gate's refusal tells the agent the right thing to do and not only that
# something is wrong. Whether a short cell holds a note, a date or a status instead of a mark or a pointer is beyond
# what this code can see: a reader of the board decides it.
FIX = {
    "unreadable": "make the file readable (its path, its permissions), then run this again",
    "no_table": "add one table per type of deliverable the file tracks — columns the states its dev flow states, a row "
                "per deliverable, `●` on each state reached; notes go to the project's scratchpad rule and design to "
                "DESIGN.md, and a file that is only notes is deleted",
    "preamble_too_long": "cut the header to what the tables are and a pointer to the design; move the explanation into "
                         "the DESIGN.md or the dev flow that owns it",
    "appended_prose": "give each `## ` heading its table, or move the prose under it to the DESIGN.md that owns the "
                      "feature, the diagram rules or the top-level design",
    "trailing_prose": "move the prose after the last row: design to DESIGN.md, notes of undone work to the project's "
                      "scratchpad rule, history to CHANGELOG.md",
    "notes_column": "remove the notes column; each note goes to the project's scratchpad rule as a command",
    "phase_as_value": "replace the one state column with one column per state, named in the table's phases line with "
                      "its dev flow, and mark `●` under every state each row has reached",
    "cell_count": "give the row one cell per header column, each mark under the state it reached",
    "essay_cell": "replace the cell's text with a pointer — the path of the design, doc or commit that holds it",
    "many_per_dir": "fold the extra boards into the dir's DEV board and its WORK board, their rows the lanes",
    "no_design": "write the dir's DESIGN.md through the design-md skill, or move these notes to the scratchpad rule",
"no_chain_diagram": "draw the board's one mermaid flowchart between its header and its first table: a node per table "
                        "labelled with its heading word for word, an arrow from each table to the table its finished "
                        "rows feed, up to the top",
    "many_diagrams": "keep one diagram, holding every table, and remove the others",
    "table_not_in_chain": "add the table to the diagram as a node labelled with its heading, with its arrow to the table "
                          "its finished rows feed",
    "node_names_no_table": "label the node with its table's heading word for word, or remove the node",
    "no_top": "make the top the table `THE VERSIONS` (DEV) or `THE DELIVERABLES` (WORK), with no arrow out of it",
    "many_tops": "give every table but the top its arrow to the table its finished rows feed",
    "wrong_top": "make the top `THE VERSIONS`, its rows the project's versions, its last step `RELEASED` (DEV board), or "
                 "`THE DELIVERABLES`, its last step `DELIVERED` (WORK board), and point the chain's arrows up to it",
    "outside_the_chain": "point the table's arrow at a table that reaches the top; break any loop",
    "second_top": "end the table at the last step of its own flow, and let the version or deliverable that carries its "
                  "finished rows be a row of the top",
    "one_flow_two_tables": "fold the tables that name one dev flow into one table, their rows together",
    "not_an_id_table": "rewrite each table as `| id | <the flow's steps> | NEXT |`: the row's id alone in its first cell (what "
                       "it is goes where the design declares it — `design/ids.md` for a thing no section heads), each "
                       "step's cell empty or holding what shows it, the last cell the next table or the closure — "
                       "`move_board.py`, beside this gate, does it for a whole board and changes no claim: run it on "
                       "the board, then read what it leaves for a reader",
    "top_has_next": "remove the NEXT column from the closure's table",
    "no_next_column": "add a last column `NEXT`, each row naming the table its id goes to next, or the closure",
    "no_signature": "write the flow's ```signature block into the dev flow or skill the table's phases line names, in "
                    "backticks, as a path from the board",
    "steps_differ": "make the table's step columns the signature's steps, in its order — or change the signature, in the "
                    "flow that states it",
    "row_without_id": "open the row with its id; declare a design thing's id in the design, and keep a board-born "
                      "thing's one line after ` — `",
    "id_not_taken": "move the row to the table of the flow that takes its kind of id, or add the prefix to `takes`",
    "id_twice": "keep one row for the id",
    "id_not_in_design": "declare the id in the design — the section that states the thing, or a row of `design/ids.md` — "
                        "or remove the row if the design names no such thing",
    "stale_cell": "run this gate with `--write`: it writes every cell a check computes",
    "false_done": "empty the cell, or do the step and name what shows it; a computed cell is written by `--write`",
    "no_next": "name the row's next flow in its last cell",
    "next_names_no_flow": "name a table of this board by its heading, or the board's closure",
    "next_names_no_row": "name a row that exists in the next table, or leave the id off until its carrier is known",
    "arrow_not_drawn": "draw the arrow in the board's diagram",
    "design_id_on_no_table": "give each id its row in the table of the flow that builds it, its steps empty until done",
    "id_declared_twice": "keep the bold declaration where the thing is stated, and write the id plain everywhere else",
    "no_stack": "draw the stack in `.claude/rules/21-architecture-diagrams.md` through the archi-diagram skill, from "
                "the DESIGN.md",
}


def findings_for_backlog(rows: list[tuple[str, list[dict]]], base: str) -> list[dict]:
    """Shape them as a machine-readable backlog — stable ids, and TEXT you can copy
    straight at an agent."""
    out = []
    for path, probs in rows:
        rel = os.path.relpath(path, base)
        for p in probs:
            out.append({
                "id": f"state_file_{p['kind']}:{rel}",
                "kind": f"state_file_{p['kind']}",
                "title": f"{os.path.basename(path)}: {p['kind'].replace('_', ' ')}",
                "text": (
                    f"{rel} violates rule 28: {p['detail']}.\n\n"
                    f"The fix: {FIX.get(p['kind'], 'reshape the file into workflow tables')}.\n\n"
                    f"A `_states` rule is N TABLES, each the process by which one type of "
                    f"deliverable is produced: its columns that process's general states, stated "
                    f"once in its dev flow; its rows the deliverables, every state each has "
                    f"reached marked, a row never removed for having reached its last state; "
                    f"the tables one chain in one diagram, each feeding the table above it, up to "
                    f"the one top, the project's release or deliverable. "
                    f"Then re-run "
                    f"`python3 <the state-file skill's folder>/check_state_files.py <board>`."),
                "detail": {"path": rel, **{k: v for k, v in p.items() if k != "detail"}},
            })
    return out


def _shown(path: str, base: str) -> str:
    """A checked path as the output names it: relative to the root when it sits under it, else absolute."""
    rel = os.path.relpath(path, base)
    return os.path.abspath(path) if rel.startswith("..") else rel


def per_dir(targets: list[str], base: str) -> dict[str, list[dict]]:
    """What the folder of each board owes, by board: one board per identity, a design, the design's stack."""
    # ── THE PER-DIR LAWS (rule 28): one states file per identity per project dir — at most
    # one WORK board (`*_work_states.md`) and one DEV board (any other) — and only where that
    # dir has a DESIGN.md. These are properties of a DIRECTORY, not of a file, so they are
    # checked over the whole target set.
    by_dir: dict[str, list[str]] = {}
    for p in targets:
        d = os.path.dirname(p)
        proj = d[: -len("/.claude/rules")] if d.endswith("/.claude/rules") else d
        by_dir.setdefault(proj, []).append(p)

    extra: dict[str, list[dict]] = {}
    for proj, files in by_dir.items():
        work = [f for f in files if os.path.basename(f).endswith("_work_states.md")]
        dev = [f for f in files if f not in work]
        if len(work) > 1 or len(dev) > 1:
            names = ", ".join(sorted(os.path.basename(f) for f in files))
            for f in files:
                extra.setdefault(f, []).append({
                    "kind": "many_per_dir",
                    "detail": f"{len(files)} state files in {_shown(proj, base)} "
                              f"({names}) — a dir gets one per identity: its DEV board "
                              f"(`<project>_dev_states.md`, or the one board it has) and its WORK "
                              f"board (`<project>_work_states.md`). Fold the rest into those "
                              f"two, whose ROWS are the lanes; each lane's detail hangs off by pointer"})
        if not os.path.exists(os.path.join(proj, "DESIGN.md")):
            for f in files:
                extra.setdefault(f, []).append({
                    "kind": "no_design",
                    "detail": f"{_shown(proj, base)} has no DESIGN.md — a dir with no "
                              f"design has no state to keep. Write the DESIGN.md, or this is "
                              f"notes and does not belong in rules/"})
        elif not _has_stack(proj):
            for f in files:
                extra.setdefault(f, []).append({
                    "kind": "no_stack",
                    "detail": f"{_shown(proj, base)} has a DESIGN.md and no stack — rule 23: "
                              f"`.claude/rules/21-architecture-diagrams.md` holds a mermaid "
                              f"flowchart of the design's layers with its dependency arrows, "
                              f"drawn the same turn as the design (no code needed), never a "
                              f"placeholder"})
    return extra


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--json", action="store_true", help="emit backlog findings")
    ap.add_argument("--finished", action="store_true",
                    help="print, as JSON, every row that has reached its table's last step, with whether its board "
                         "passes; the exit code is the gate's")
    ap.add_argument("--write", action="store_true",
                    help="first write every cell a check computes from what exists, then check")
    # a project's copy, `<project>/.claude/skills/<this skill>/` → three up is `<project>/`; the host AIOS keeps its
    # real copy at `<aios>/skills/state-file/` (no `.claude`) → two up. See the docstring's
    # location clause: this default is why the shipped copy works at all.
    _here = os.path.dirname(os.path.realpath(__file__))
    _up = 3 if os.path.basename(os.path.dirname(os.path.dirname(_here))) == ".claude" else 2
    ap.add_argument("--root", default=os.path.join(_here, *[".."] * _up))
    a = ap.parse_args()
    base = os.path.realpath(a.root)

    # ⛔ ABSOLUTE, ALWAYS. `dirname("board_states.md")` is "", which breaks the per-dir DESIGN.md
    # check and makes the verdict depend on the cwd.
    targets = [os.path.abspath(p) for p in a.paths] or [
        os.path.join(dp, f)
        for dp, dns, fns in os.walk(base)
        if not any(s in dp for s in ("node_modules", "/.git", "/.venv", "/dist", "__pycache__"))
        for f in fns if f.endswith("states.md")       # `x_states.md`, and the bare `states.md` too
    ]

    # ⛔⛔ ZERO FILES IS NOT A PASS. A gate that checked nothing must never print the same line as
    # a gate that checked everything and found it clean — that FALSE GREEN is how a wrong --root
    # certifies an unexamined tree.
    if not targets:
        print(f"⛔ check_state_files: NOTHING WAS CHECKED — 0 `*states.md` under {base}\n"
              f"   This is not a pass. Either the root is wrong (pass one explicitly with --root, "
              f"or name the board's path), or this project owes a board (rule 28: every "
              f"dir with a DESIGN.md has one).")
        return 1
    if a.write:
        for p in targets:
            try:
                check_ids(p, write=True)
            except (OSError, StopIteration):
                pass
    extra = per_dir(targets, base)
    rows = [(p, probs) for p in sorted(targets)
            if (probs := check(p) + extra.get(p, []))]

    if a.finished:
        refused = {p for p, _ in rows}
        done = []
        for p in sorted(targets):
            try:
                done += [{**r, "board_passes": p not in refused} for r in finished_rows(p)]
            except OSError:
                pass
        print(json.dumps(done, indent=2))
        return 1 if rows else 0
    if a.json:
        print(json.dumps(findings_for_backlog(rows, base), indent=2))
        return 1 if rows else 0

    if not rows:
        print(f"check_state_files: {len(targets)} file(s), all workflow tables ✔")
        for path in sorted(targets):
            print(f"   ✔ {_shown(path, base)}")
        return 0
    for path, probs in rows:
        print(f"\n⛔ {_shown(path, base)}")
        for p in probs:
            print(f"   · {p['kind']}: {p['detail']}")
            print(f"     fix: {FIX.get(p['kind'], 'reshape the file into workflow tables')}")
    print(f"\n{len(rows)} of {len(targets)} state file(s) deformed. "
          f"A _states rule is N TABLES — one per WORKFLOW TYPE (rule 28).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
