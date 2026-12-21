#!/usr/bin/env python3
"""move_board — moves a board from marks to ids (rule 28), changing no claim.

    python3 <the state-file skill's folder>/move_board.py <project>/.claude/rules/<name>_states.md
        [--board-born "TABLE, TABLE"]   tables whose things are born on the board (a run, a question), not in the design
        [--dry-run]                     print what it would do and write nothing

What it does, for a board whose tables still name each row by a line of prose and mark each state reached:

  - gives every row its id: the id the row already opens with, a version's number, or the table's prefix and a count;
  - declares each design thing's id in the project's `design/ids.md`, with the row's own line as what it is;
  - writes each flow's signature into the dev flow or skill the table's phases line names, or, where it names no
    file, into a new dev flow beside the board that keeps what the board said of that flow;
  - puts in each cell that was marked done what shows it: the files the row itself names, else the commit that first
    recorded the step done, else the board as it stood — never a better story than the board told;
  - names each row's next flow from the board's own diagram, the closure where the diagram leads to the top;
  - keeps the board as it stood, and a map from each old line to its id, in the project's
    `workspace/records/<date>-the-board-moved-to-ids/`;
  - then runs the gate with `--write` and prints what is left, which is what a reader must settle.

It cannot tell which check a step should carry beyond `declared` and `evidence`, whether a table's things are born on
the board, or whether a row's evidence shows what its step means: those are read and set by whoever moves the board.
"""
from __future__ import annotations

import argparse
import datetime
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import check_state_files as G  # noqa: E402

UNIVERSAL = {"THE VERSIONS": "V", "THE DELIVERABLES": "DL", "OPEN": "Q", "THE PROJECTS": "C"}
BORN_ON_BOARD = {"OPEN", "THE PROJECTS"}
DONE = ("●", "✔", "✓", "✅")
MARK = ("●", "◐", "○", "✔", "✓", "✅", "⛔", "—", "-", "x", "X")
SKIP_WORDS = {"THE", "A", "AN", "OF", "AND", "TO", "FOR", "IN", "ON"}
PROOF = re.compile(r"reports?/|proofs?/|records?/|runs?/|test|GRADE|SUMMARY", re.I)
LEAD_ID = re.compile(r"^\**(" + G.ID + r")\**(?=\s*(?:[·—:|-]|$))")
VERSION = re.compile(r"^\**v?(\d+(?:\.\d+)+|\d+)\b")


def git(cwd: str, *args: str) -> str:
    try:
        r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=120)
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def key(cell: str) -> str:
    return re.sub(r"[^a-z0-9]", "", cell.lower())[:28]


def sections(lines: list[str]) -> tuple[list[str], list[dict]]:
    """The board as its preamble and its tables: each table's heading, the lines before its header, its header, its
    rows and the lines after them, so nothing of the board is dropped."""
    heads = [i for i, l in enumerate(lines) if G._SECTION.match(l) and G._heading_owns_table(lines, i)]
    pre = lines[: heads[0]] if heads else lines
    out = []
    for n, i in enumerate(heads):
        end = heads[n + 1] if n + 1 < len(heads) else len(lines)
        hdr = next(j for j in range(i + 1, end) if G._ROW.match(lines[j]))
        j = hdr + 2
        rows = []
        while j < end and G._ROW.match(lines[j]):
            rows.append((j, G._cells(lines[j])))
            j += 1
        out.append({"name": " ".join(lines[i].lstrip("#").split()), "heading": lines[i], "before": lines[i + 1:hdr],
                    "header": [c.strip("*` ") for c in G._cells(lines[hdr])], "rows": rows, "after": lines[j:end]})
    return pre, out


def first_marks(board: str) -> tuple[dict, str]:
    """For each row and step, the commit that first recorded the step done, read from the board's own history."""
    d, name = os.path.dirname(board), os.path.basename(board)
    first, last = {}, ""
    shas = git(d, "log", "--reverse", "--format=%h", "-n", "600", "--", name).split()
    path = git(d, "rev-parse", "--show-prefix").strip() + name
    try:                                                   # every version of the board from one git process
        raw = subprocess.run(["git", "-C", d, "cat-file", "--batch"], input="".join(f"{s}:{path}\n" for s in shas).encode(),
                             capture_output=True, timeout=300).stdout if shas else b""
    except (OSError, subprocess.SubprocessError):
        raw = b""
    at = 0
    for sha in shas:
        last = sha
        end = raw.find(b"\n", at)
        if end < 0:
            break
        head, at = raw[at:end].split(), end + 1
        if len(head) != 3 or head[1] != b"blob":           # the board was not at this path in that commit
            continue
        size = int(head[2])
        body, at = raw[at:at + size].decode(errors="replace"), at + size + 1
        try:
            _, tabs = sections(body.splitlines())
        except (StopIteration, IndexError):
            continue
        for t in tabs:
            for _, r in t["rows"]:
                for c, h in zip(r[1:], t["header"][1:]):
                    if any(m in c for m in DONE):
                        first.setdefault((key(r[0]), h.upper()), sha)
    return first, last


def prefixes(names: list[str]) -> dict[str, str]:
    out, used = {}, set(UNIVERSAL.values()) | {"R", "P", "G"}   # G and a digit is a grade of the correspondence ladder
    for n in names:
        if n in UNIVERSAL:
            out[n] = UNIVERSAL[n]
            continue
        words = [w for w in re.findall(r"[A-Za-z]+", n.upper()) if w not in SKIP_WORDS] or ["T"]
        cands = ["".join(w[0] for w in words)[:3], words[0][:2], words[0][:3], (words[0][0] + words[-1][:2])[:3]]
        p = next((c for c in cands if c and c not in used), None)
        k = 2
        while p is None:
            c = (words[0][:2] + chr(64 + k))[:4]
            p, k = (c if c not in used else None), k + 1
        used.add(p)
        out[n] = p
    return out


def index(folder: str, what: str, entries: list[tuple[str, str]]) -> None:
    """Give a folder its `CLAUDE.md` where it has none, and each entry its one line there where it has none."""
    path = os.path.join(folder, "CLAUDE.md")
    body = open(path).read().rstrip("\n") + "\n" if os.path.exists(path) else f"# {what}\n\n"
    for name, line in entries:
        if f"`{name}`" in body or f"({name})" in body:
            continue
        last = next((l for l in reversed(body.splitlines()) if l.strip()), "")
        if last.startswith("|") and last.count("|") == 3:     # the index is a table of two columns: a row of it
            body += f"| `{name}` | {line} |\n"
        elif re.search(r"(?m)^- \[", body):                   # its lines are links: a link
            body += f"- [{name}]({name}) — {line}\n"
        else:
            body += f"- `{name}` — {line}\n"
    open(path, "w").write(body)


def clean(s: str) -> str:
    return re.sub(r"^[✅⛔⭐⏸\s]+", "", s).strip()


def shorten(s: str, limit: int = 296) -> tuple[str, bool]:
    """A board's cell holds at most 300 characters: a longer line is cut at its last whole part, never inside a
    pointer, and the caller says which rows were cut; the whole line stays in the kept board and its map."""
    if len(s) <= limit:
        return s, False
    s = s[:limit]
    if s.count("`") % 2:
        s = s[: s.rindex("`")]
    cut = max(s.rfind(" — "), s.rfind(" · "), s.rfind("; "))
    if cut > limit // 2:
        s = s[:cut]
    return s.rstrip(" —·;,("), True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("board")
    ap.add_argument("--board-born", default="")
    ap.add_argument("--record-dir", default="", help="the folder that keeps the board as it stood and the map of old "
                    "lines to ids; default <project>/workspace/records/<date>-the-board-moved-to-ids — name one outside "
                    "the project where the project's folder publishes and its publisher does not leave workspace/ out")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    board = os.path.abspath(a.board)
    bdir, proj = os.path.dirname(board), G._project(board)
    text = open(board).read()
    lines = text.splitlines()
    pre, tabs = sections(lines)
    ident = G._ident(board)
    top, closure = G.TOP[ident][0], G.CLOSURE[ident]
    if tabs and top not in {t["name"] for t in tabs}:      # the closure's table, where the board has none yet
        last_step = G.TOP[ident][1]
        tabs.append({"name": top, "heading": f"## {top}", "rows": [], "after": [""], "header": ["id", "MADE", last_step],
                     "before": [f"Phases: MADE → {last_step}. The board's one top, the closure {closure}: MADE once every "
                                f"row whose `NEXT` names the row has reached its own table's last step; {last_step} names "
                                f"what shows it.", ""], "added": True})
    old = [t for t in tabs if not (t["header"] and t["header"][0].lower() == "id")]
    if not tabs:
        print(f"move_board: {board} holds no table under a `## ` heading — nothing here is a flow's table to move; "
              f"run the gate on it and read what it says the file owes")
        return 1
    if not old:
        print(f"move_board: {board} already moves ids — nothing to move; run the gate with --write, then bare")
        return 0
    if not os.path.exists(os.path.join(proj, "DESIGN.md")):
        print(f"move_board: {proj} has no DESIGN.md — a board's ids come from its project's design; the design is "
              f"written first, by that project (the design-md skill, or the ground-truth process)")
        return 1
    born = BORN_ON_BOARD | {x.strip() for x in a.board_born.split(",") if x.strip()}
    pfx = prefixes([t["name"] for t in tabs])
    first, last = first_marks(board)
    declared = {k: v for k, v in G.design_ids(proj)[0].items()}
    today = datetime.date.today().isoformat()
    rec_dir = os.path.abspath(a.record_dir) if a.record_dir else os.path.join(
        proj, "workspace", "records", f"{today}-the-board-moved-to-ids")
    kept = "the-board-before--" + os.path.basename(board).replace("_states.md", ".md")
    rec_rel = os.path.relpath(os.path.join(rec_dir, kept), bdir)

    # the old diagram's arrows, by table
    edges: dict[str, str] = {}
    mer = G._mermaid_blocks(lines)
    if mer:
        labels, raw = {}, []
        for l in lines[mer[0][0] + 1:mer[0][1]]:
            for m in G._NODE.finditer(l):
                nid, label = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
                labels[nid] = " ".join(label.replace("#quot;", '"').split())
            raw += [(m.group(1), m.group(2)) for m in G._EDGE.finditer(G._NODE.sub(lambda m: m.group(1) or m.group(3), l))]
        for x, y in raw:
            edges.setdefault(labels.get(x, x), labels.get(y, y))

    def paths(row_text: str) -> tuple[list[str], list[str]]:
        src, proof = [], []
        for tok in re.findall(r"`([^`]+)`", row_text):
            tok = tok.strip()
            full = os.path.expanduser(tok) if tok.startswith("~") else os.path.join(bdir, tok)
            if tok and " " not in tok and os.path.exists(full) and not tok.endswith(("DESIGN.md", "CHANGELOG.md")):
                (proof if PROOF.search(tok) else src).append(tok)
        return src, proof

    used, registry, flows, mapping = set(), {}, {}, []
    notes = {"commit": 0, "record": 0, "paths": 0, "dropped": [], "cut": [], "no_arrow": []}
    new_tables = []
    for t in tabs:
        name, hdr = t["name"], t["header"]
        if hdr and hdr[0].lower() == "id":
            new_tables.append((t, None))
            continue
        kind = "board" if name in born else "design"
        cols = list(range(1, len(hdr)))
        step_cols = [i for i in cols if all((not r[i].strip()) or r[i].strip().startswith(MARK)
                                            for _, r in t["rows"] if i < len(r))]
        if not step_cols:
            step_cols = cols
        extra = [i for i in cols if i not in step_cols]
        steps = [hdr[i].upper() for i in step_cols]
        nxt = None if name == top else (closure if edges.get(name, top) == top else edges[name])
        if nxt and name not in edges:
            notes["no_arrow"].append(name)
        # DESIGNED is computed from the design's declaring the id only where the board marked it for every row: where
        # a row was left unmarked, declaring its id must not turn "not designed" into "designed", so the step keeps
        # evidence and that row's cell stays empty
        di = step_cols[steps.index("DESIGNED")] if "DESIGNED" in steps else None
        computed = {"DESIGNED"} if kind == "design" and di is not None and t["rows"] and all(
            any(mk in (r + [""] * len(hdr))[di] for mk in DONE) for _, r in t["rows"]) else set()
        count, rows = 0, []
        for li, r in t["rows"]:
            r = r + [""] * (len(hdr) - len(r))
            cell0 = r[0]
            m, v = LEAD_ID.match(cell0), VERSION.match(cell0)
            if name == top and v:
                rid = pfx[name] + v.group(1)
            elif m and m.group(1) not in used:
                rid = m.group(1)
            else:
                rid = None
            made = False
            while rid is None or rid in used or (made and rid in declared):
                count, made = count + 1, True
                rid = f"{pfx[name]}{count}"
            used.add(rid)
            line = clean(cell0) + "".join(f" — {clean(r[i])}" for i in extra if r[i].strip("—- "))
            mapping.append((li + 1, rid, name, line))
            if kind == "design" and rid not in declared:
                registry.setdefault(name, []).append((rid, line))
            id_cell, was_cut = (rid, False) if kind == "design" else shorten(line if line.startswith(rid) else f"{rid} — {line}")
            if was_cut:
                notes["cut"].append(rid)
            src, proof = paths(" ".join(r))
            done = [s for s, i in zip(steps, step_cols) if any(mk in r[i] for mk in DONE)]
            cells = []
            for s, i in zip(steps, step_cols):
                c = r[i].strip()
                if s in computed:
                    cells.append("")                         # the gate writes it: the design declares the id
                elif not any(mk in c for mk in DONE):
                    if c and c not in MARK:
                        notes["dropped"].append(f"{rid} · {s}: {c[:90]}")
                    cells.append("")
                elif name == "THE PROJECTS" and steps == ["OUTSTANDING", "CLEAR"]:
                    cells.append("")                         # the gate writes it from the child's boards
                else:
                    ev = proof[:2] if proof and (s == done[-1] or PROOF.search(s)) else (src[:3] if src and s in ("WRITTEN", "BUILT") else [])
                    if ev:
                        notes["paths"] += 1
                    elif first.get((key(cell0), s)) or last:
                        ev, notes["commit"] = ["git:" + (first.get((key(cell0), s)) or last)], notes["commit"] + 1
                    else:
                        snip = re.split(r" · |`|#|\|", clean(cell0))[0][:40].strip()
                        ev, notes["record"] = [f"{rec_rel}#{snip}" if snip else rec_rel], notes["record"] + 1
                    cells.append(" · ".join(f"`{e}`" for e in ev))
                    if c.strip("●✔✓✅ "):
                        notes["dropped"].append(f"{rid} · {s}: {c[:90]}")
            rows.append([id_cell] + cells + ([nxt] if nxt else []))
        # the flow file that states the signature
        builtin = G.BUILTIN.get(name)
        needs_sig = not (builtin and [s for s, _ in builtin["steps"]] == steps)
        flow, phases_i = None, next((k for k, l in enumerate(t["before"]) if G._PHASES.search(l)), None)
        if phases_i is not None:
            for tok in G._FLOW.findall(t["before"][phases_i]):
                f = tok.split()[0] if tok.split() else ""
                full = os.path.expanduser(f) if f.startswith("~") else os.path.join(bdir, f)
                if f and os.path.isfile(full) and not f.endswith("DESIGN.md"):
                    flow = f
                    break
        before = list(t["before"])
        if needs_sig:
            made = flow is None
            if made:
                flow = "22-seq-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + ".md"
                if phases_i is not None and ":" in before[phases_i]:   # the board's own phases line, given its file
                    before[phases_i] = f"Phases (`{flow}`):" + before[phases_i].split(":", 1)[1]
                else:
                    before = [f"Phases (`{flow}`): " + " → ".join(steps)] + before
            flows[flow] = flows.get(flow, {"made": made, "said": [l for l in t["before"] if l.strip()], "sigs": []})
            checks = ["declared" if s in computed else "evidence" for s in steps]
            flows[flow]["sigs"].append((name, pfx[name], kind, list(zip(steps, checks)), sorted(
                {re.sub(r"[0-9].*$", "", row[0].split(" ")[0]) for row in rows} | {pfx[name]})))
        new_tables.append((t, {"before": before, "steps": steps, "rows": rows, "next": nxt}))

    # the board
    out = [l for i, l in enumerate(pre) if not (mer and mer[0][0] <= i <= mer[0][1])]
    while out and not out[-1].strip():
        out.pop()
    nid = {t["name"]: f"T{i}" for i, (t, _) in enumerate(new_tables)}
    out += ["", "```mermaid", "flowchart BT"]
    for t, n in new_tables:
        target = (edges.get(t["name"], top) if n is None else (top if n["next"] == closure else n["next"])) if t["name"] != top else None
        if target and target in nid:
            q = lambda s: s.replace('"', "#quot;")           # mermaid's way to write a quote inside a node's label
            out.append(f'  {nid[t["name"]]}["{q(t["name"])}"] --> {nid[target]}["{q(target)}"]')
    if len(new_tables) == 1:
        out.append(f'  {nid[top]}["{top}"]' if top in nid else "")
    out += ["```", ""]
    for t, n in new_tables:
        out.append(t["heading"])
        if n is None:                                       # a table that already moves ids is kept as it is
            out += t["before"] + ["| " + " | ".join(t["header"]) + " |", "|---|" + ":-:|" * (len(t["header"]) - 1)]
            out += [G._join(r) for _, r in t["rows"]] + t["after"]
            continue
        out += n["before"]
        out += ["| id | " + " | ".join(n["steps"]) + (" | NEXT |" if n["next"] else " |"),
                "|---|" + ":-:|" * len(n["steps"]) + ("---|" if n["next"] else "")]
        out += [G._join(r) for r in n["rows"]] + t["after"]
    new_text = "\n".join(out).rstrip("\n") + "\n"

    print(f"move_board: {os.path.relpath(board, proj)} — {len(mapping)} row(s) in {len(old)} table(s) given ids; "
          f"{sum(len(v) for v in registry.values())} declared in design/ids.md; cells backed by a file the row names: "
          f"{notes['paths']}, by the commit that first recorded them: {notes['commit']}, by the board as it stood: "
          f"{notes['record']}")
    if a.dry_run:
        for f, v in flows.items():
            print(f"   would {'write' if v['made'] else 'add a signature to'} {f}: {', '.join(s[0] for s in v['sigs'])}")
        return 0

    os.makedirs(rec_dir, exist_ok=True)
    idmap = "ids-map--" + os.path.basename(board).replace(".md", ".tsv")
    open(os.path.join(rec_dir, kept), "w").write(text)
    with open(os.path.join(rec_dir, idmap), "w") as fh:
        fh.write("old line\tid\ttable\twhat the row said\n")
        fh.writelines(f"{li}\t{rid}\t{tn}\t{ln}\n" for li, rid, tn, ln in mapping)
    index(rec_dir, "the board moved to ids — the board as it stood before its rows were given ids, kept so no claim is lost",
          [(kept, "the board as it stood, word for word"),
           (idmap, "each old row's line number, the id it was given, its table and what the row said")])
    if not a.record_dir:
        index(os.path.dirname(rec_dir), "records — one dated folder per record of something done to this project",
              [(os.path.basename(rec_dir) + "/", "the board as it stood before its rows were given ids, and the map of old lines to ids")])
        index(os.path.dirname(os.path.dirname(rec_dir)), "workspace — what using and developing this project produced, sorted by kind",
              [("records/", "one dated folder per record")])
    if registry:
        ids = os.path.join(proj, "design", "ids.md")
        os.makedirs(os.path.dirname(ids), exist_ok=True)
        body = open(ids).read().rstrip("\n") + "\n" if os.path.exists(ids) else (
            "# The id registry — every thing this design names that no section heads, by its id\n\n"
            "REFERENCE DETAIL — READ when its topic is the active task; NOT deprecated, NOT skippable\n\n"
            "Details `../DESIGN.md`. Each row declares one id: the id, what the thing is and where it is designed. A "
            "board's row names a thing by its id and nothing more.\n")
        for name, rows in registry.items():
            body += f"\n## {name}\n\n| id | what it is, and where it is designed |\n|---|---|\n"
            body += "".join(f"| **{i}** | {w} |\n" for i, w in rows)
        open(ids, "w").write(body)
        index(os.path.dirname(ids), "design — the pages of this project's design, each linked from `../DESIGN.md`",
              [("ids.md", "the id registry: every id the design declares that no section heads, with what the thing is")])
    for f, v in flows.items():
        full = os.path.expanduser(f) if f.startswith("~") else os.path.join(bdir, f)
        body = open(full).read().rstrip("\n") + "\n" if os.path.exists(full) else (
            f"# 22-seq — {', '.join(s[0] for s in v['sigs'])}: the steps a row of the board moves through\n\n"
            f"<docsys kind=\"dev-flow\" role=\"instance\"/>\n\nWhat the board said of this flow:\n\n"
            + "\n".join(v["said"]) + "\n")
        for name, p, kind, steps, takes in v["sigs"]:
            if f"flow: {name}\n" in body:
                continue
            body += (f"\n## THE SIGNATURE — {name}\n\n```signature\nflow: {name}\ntakes: {' '.join(takes)} · ids: {kind}\n"
                     + "".join(f"{s}: {c}\n" for s, c in steps) + "```\n")
        open(full, "w").write(body)
    open(board, "w").write(new_text)
    try:
        G.check_ids(board, write=True)
    except (OSError, StopIteration):
        pass
    left = G.check(board)
    print(f"   kept: the board as it stood and the map of old lines to ids — {os.path.relpath(rec_dir, proj)}/")
    for f, v in flows.items():
        print(f"   {'wrote the dev flow' if v['made'] else 'added a signature to'} {f}: {', '.join(s[0] for s in v['sigs'])}")
    if notes["dropped"]:
        print(f"   {len(notes['dropped'])} cell(s) held words beside or in place of a mark; the words are in the kept "
              f"board, the first: {notes['dropped'][0]}")
    if notes["cut"]:
        print(f"   {len(notes['cut'])} row line(s) were longer than a cell holds and were cut at their last whole part "
              f"({' '.join(notes['cut'][:12])}); each whole line is in the kept map: read each cut row and see that "
              f"the pointer it needs is still on it")
    if notes["no_arrow"]:
        print(f"   the board drew no arrow out of {', '.join(notes['no_arrow'])}, so each row there goes next to the "
              f"closure, {closure}: where its rows go to another table of this board first — a ruled question to the "
              f"flow that builds what it ruled — write that table in their NEXT and run the gate")
    marks = [i + 1 for i, l in enumerate(new_text.splitlines()) if not l.startswith("|") and any(m in l for m in DONE)]
    if marks:
        print(f"   {len(marks)} line(s) of the board's own prose still speak of a mark (line {', '.join(map(str, marks[:8]))}): "
              f"reword each — a cell now holds what shows its step, never a mark")
    print("   left for a reader, each through the skill that holds it: each new dev flow's steps described, and the "
          "flow placed on the architecture map (`archi-diagram`); `DESIGN.md`'s READ ORDER given its line for the id "
          "registry, `design/ids.md`, where it has none (`design-md`, `design-toc`); the folder of the kept board is "
          "work (`how-to-save-work`); each table whose things are born on the board named with --board-born; each "
          "`git:` cell replaced by the file that shows the step, as its row is next worked")
    if left:
        print(f"\n   the gate still names {len(left)} thing(s):")
        for p in left:
            print(f"   · {p['kind']}: {p['detail'][:300]}\n     fix: {G.FIX.get(p['kind'], '')}")
        return 1
    print("   the gate passes on the moved board")
    return 0


if __name__ == "__main__":
    sys.exit(main())
