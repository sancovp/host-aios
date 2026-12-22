#!/usr/bin/env python3
"""move_board — moves a board from marks to ids (rule 28), changing no claim.

    python3 <the state-file skill's folder>/move_board.py <project>/.claude/rules/<name>_states.md
        [--board-born "TABLE, TABLE"]   tables whose things are born on the board (a run, a question), not in the design
        [--dry-run]                     print what it would do and write nothing

What it does, for a board whose tables still name each row by a line of prose and mark each state reached:

  - gives every row its id: the id the row already opens with, a version's number, or the table's prefix and a count;
  - declares each design thing's id in the project's `design/ids.md`, with the row's own line as what it is, each path
    in it written from the registry's folder, and gives the registry its line in the `DESIGN.md`'s READ ORDER;
  - writes each flow's signature into the dev flow or skill the table's own lines name, or, where they name none, into a
    new dev flow beside the board that keeps what the board said of that flow;
  - puts in each cell that was marked done what shows it: the files the row itself names, else the commit that first
    recorded the step done — the row followed back by the commits' parents, down each branch that changed the board,
    through every rewording of it and every move of the board's folder —
    else the board as it stood — never a better story than the board told;
  - names each row's next flow from the board's own diagram, the closure where the diagram leads to the top;
  - keeps the board as it stood, and a map from each old line to its id, in the project's
    `workspace/records/<date>-the-board-moved-to-ids/`, and gives each folder and dev flow it makes its line in the
    index above it and each folder its scaffold;
  - then runs the gate with `--write` and prints what is left, which is what a reader must settle.

It cannot tell which check a step should carry beyond `declared` and `evidence`, whether a table's things are born on
the board, or whether a row's evidence shows what its step means: those are read and set by whoever moves the board.
"""
from __future__ import annotations

import argparse
import datetime
import difflib
import heapq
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
RULED = re.compile(r"\b(?:ruled|ruling|answered|decided)\b", re.I)
HOW = re.compile(r"(?:^|/)22-seq-|_states\.md|_scratchpad\.md|(?:^|/)(?:DESIGN|CHANGELOG|CLAUDE)\.md$|(?:^|/)design/|/goals/(?!.*proofs/)")
PROOF = re.compile(r"reports?/|proofs?/|records?/|runs?/|test|GRADE|SUMMARY", re.I)
LEAD_ID = re.compile(r"^\**(" + G.ID + r")\**(?=\s*(?:[·—:|-]|$))")
VERSION = re.compile(r"^\**v?(\d+(?:\.\d+)+|\d+)\b")
COMMON = {"a", "an", "and", "as", "at", "by", "for", "in", "is", "it", "its", "of", "on", "or", "the", "to", "with"}
ALIKE, COVERED = 0.6, 0.8          # how alike two wordings are, and how much of one's opening the other holds, to be one row
SHARED, NEAR = 0.6, 0.5            # the words two wordings share, and how alike they are, for a row that left the board to be one that came later
LONG = 8                           # how many words a wording needs for the share of them the other holds to say anything
SHOWN = "holds what shows it"
ORDER_LINES = re.compile(r"^[-*\s>`]*(ARCHIVE AND PROGRAM FOLDERS|COPIES, GENERATED OUTPUT|OUTPUTS OF USE|PROGRAM TEXT|NOT READ BY RULING)")


def git(cwd: str, *args: str) -> str:
    try:
        r = subprocess.run(["git", "-C", cwd, "-c", "core.quotepath=off", *args], capture_output=True, text=True, timeout=300)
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


def versions(board: str) -> tuple[list[tuple[str, list[dict], list[int]]], list[int]]:
    """The board's tables at every commit that changed it, each with the versions it was made from — its commit's
    parents, never the version next to it by date, since two branches change a board at once — every version before
    those it was made from; and the versions the board as it stands was made from. Followed through each rename of its
    file or folder, on whichever branch it was renamed. A file it was copied from is another board's history and is not
    followed."""
    d = os.path.dirname(board)
    made_from: dict[tuple[str, str], list[tuple[str, str]]] = {}
    when: dict[str, tuple[int, str]] = {}                  # each commit's time and short name

    def ask(feed: list[str], *args: str) -> bytes:
        try:
            return subprocess.run(["git", "-C", d, *args], input="".join(f"{x}\n" for x in feed).encode(),
                                  capture_output=True, timeout=300).stdout if feed else b""
        except (OSError, subprocess.SubprocessError):
            return b""

    def line(tip: str, path: str) -> list[tuple[str, str]]:
        """The newest version of the file at `path` that `tip` holds, every older one of it noted on the way."""
        got = [l.split() for l in git(d, "log", "--date-order", "--full-history", "--simplify-merges", "--parents",
                                      "--format=%H %h %ct %P", tip, "--", f":(top){path}").splitlines()]
        fresh = [g for g in got if (g[0], path) not in made_from]
        for sha, short, at, *parents in fresh:
            made_from[(sha, path)], when[sha] = [(p, path) for p in parents], (int(at), short)
        real = {l.split()[0]: l.split()[1:] for l in ask([g[0] for g in fresh], "log", "--no-walk=unsorted", "--stdin", "--format=%H %P").decode().splitlines()}
        pairs = [(c, p) for c, ps in real.items() for p in ps]
        has = [not l.endswith(b" missing") for l in ask([f"{s}:{path}" for c, p in pairs for s in (c, p)], "cat-file", "--batch-check").splitlines()]
        for (c, p), here, there in zip(pairs, has[::2], has[1::2]):
            if here and not there:                         # this commit put the file at this path: was it moved there?
                for l in git(d, "diff-tree", "-r", "-M", "-l5000", "--name-status", "--diff-filter=R", p, c).splitlines():
                    if l.split("\t")[2:] == [path]:
                        made_from[(c, path)] += line(p, l.split("\t")[1])
        return [(got[0][0], path)] if got else []

    tips = line("HEAD", git(d, "rev-parse", "--show-prefix").strip() + os.path.basename(board))
    raw, i, tables = ask([f"{s}:{p}" for s, p in made_from], "cat-file", "--batch"), 0, {}
    for v in made_from:                                    # every version of the board from one git process
        end = raw.find(b"\n", i)
        if end < 0:
            break
        head, i = raw[i:end].split(), end + 1
        if len(head) != 3 or head[1] != b"blob":           # the board was not at this path in that commit
            continue
        body, i = raw[i:i + int(head[2])].decode(errors="replace"), i + int(head[2]) + 1
        try:
            tabs = sections(body.splitlines())[1]
        except (StopIteration, IndexError):
            continue
        if tabs:
            tables[v] = tabs
    order, waits = [], {v: 0 for v in made_from}           # each version after every one made from it, the newest first
    for ps in made_from.values():
        for p in ps:
            waits[p] = waits.get(p, 0) + 1
    ready = [(-when[v[0]][0], n, v) for n, v in enumerate(made_from) if not waits[v]]
    heapq.heapify(ready)
    while ready:
        v = heapq.heappop(ready)[2]
        order.append(v)
        for p in made_from[v]:
            waits[p] -= 1
            if not waits[p] and p in made_from:
                heapq.heappush(ready, (-when[p[0]][0], len(order) + len(ready), p))
    held: dict[tuple[str, str], list[tuple[str, str]]] = {}

    def holding(vs: list[tuple[str, str]]) -> list[tuple[str, str]]:
        return list(dict.fromkeys(h for v in vs for h in ([v] if v in tables else held.get(v, []))))

    for v in reversed(order):                              # a commit that held no board to read is passed through
        held[v] = holding(made_from[v])
    at = {v: n for n, v in enumerate(v for v in order if v in tables)}
    return [(when[v[0]][1], tables[v], [at[p] for p in held[v]]) for v in at], [at[p] for p in holding(tips)]


def lead(cell: str) -> str:
    """The id or the version number a row opens with, if it opens with one."""
    m = LEAD_ID.match(cell) or re.match(r"^\**v?(\d+(?:\.\d+)+)\b", cell)
    return m.group(1) if m else ""


def words(cell: str) -> list[str]:
    """A row's own words: its pointers left out, since most rows of a board point at the same design."""
    return re.findall(r"[a-z0-9]+", re.sub(r"`[^`]*(?:/|\.md)[^`]*`|§\S*", " ", cell).lower())


def opening(cell: str) -> str:
    return " ".join(words(cell.split(" — ")[0]))


def covered(cell: str, other: str) -> float:
    """How much of what a row opens with the other row holds."""
    mine = {w for w in words(cell.split(" — ")[0]) if w not in COMMON}
    return len(mine & set(words(other))) / len(mine) if len(mine) > 1 else 0.0


def alike(a: str, b: str) -> float:
    m = difflib.SequenceMatcher(None, " ".join(words(a)), " ".join(words(b)), autojunk=False)
    return m.ratio() if m.real_quick_ratio() >= NEAR and m.quick_ratio() >= NEAR else 0.0


def shared(a: str, b: str) -> float:
    """How many of the shorter wording's words the other holds, a word by how it begins, so `noticed` is `noticing`."""
    A, B = ({w[:5] for w in words(c) if w not in COMMON and len(w) > 2} for c in (a, b))
    return len(A & B) / min(len(A), len(B)) if A and B else float(words(a) == words(b))


def reworded_as(a: str, b: str) -> float:
    """How alike two wordings are, none where they do not share most of their words: the letters of two short rows
    about two things can be as alike as one row's rewording."""
    return alike(a, b) if shared(a, b) > 0.5 else 0.0


def came_back(cell: str, gone: str) -> tuple[bool, float]:
    """Whether a row put on the board later is one that had left it, in other words, and how alike the two are; the
    second alone, short of the first, is a likeness a reader compares. An id says two are different things and never
    that they are one: an id left by one row is given to another."""
    a, b = lead(cell), lead(gone)
    if a and b and a != b:
        return False, 0.0
    held = shared(cell, gone)
    like = alike(cell, gone) if held >= NEAR else 0.0
    long_enough = min(len(words(cell)), len(words(gone))) >= LONG
    return ((held > NEAR and like >= ALIKE) or (held >= SHARED and like >= NEAR and long_enough),
            max(like, held if long_enough else 0.0))


def figures(cell: str) -> set[str]:
    """The figures a row states, `$300` or `1.4.0`: not those of its pointers, its dates, its ids or its own number."""
    said = re.sub(r"^\W*\d+\s*[·.)]|`[^`]*`|\[[^\]]*\]\([^)]*\)|§ ?[\w.∞-]+|#\d+|\b20\d\d-\d\d(?:-\d\d)?\b|\b[A-Z]+\d+\b", " ", cell)
    return set(re.findall(r"[$€£]?\d+(?:[.,]\d+)*(?:%|[kKmMG]B?\b)?", said))


def marked(row: list[str], header: list[str]) -> set[str]:
    return {h.upper() for c, h in zip(row[1:], header[1:]) if any(m in c for m in DONE)}


def same_rows(new: dict, old: dict) -> tuple[dict[int, int], set[int], set[int]]:
    """Which row of a table's older version each row of its newer one is: by its text, the id it opens with, how it
    begins, how alike the two wordings are, and last by its place, one row put where one row stood. A row split in two
    is the older row of both. Also the rows matched by place or by a split alone, whose two wordings a reader compares,
    and the rows whose place another wording held and that were not matched to it.

    A place says two wordings are one thing only where the marks say it too: none lost, and a step after the first
    carried over, since every new row opens with its first step marked."""
    N, O = [r for _, r in new["rows"]], [r for _, r in old["rows"]]
    out: dict[int, int] = {}
    loose: set[int] = set()
    begun: set[int] = set()

    def free() -> tuple[list[int], list[int]]:
        used = set(out.values())
        return [n for n in range(len(N)) if n not in out], [o for o in range(len(O)) if o not in used]

    def may_be(n: int, o: int) -> bool:
        a, b = lead(N[n][0]), lead(O[o][0])
        return not (a and b and a != b)

    def keeps_marks(n: int, o: int) -> bool:
        a, b = marked(N[n], new["header"]), marked(O[o], old["header"])
        return b <= a if new["header"][1:] == old["header"][1:] else len(b) <= len(a)

    for how in (lambda c: c, lead, key, opening):
        ns, os_ = free()
        at: dict[str, list[int]] = {}
        for o in os_:
            at.setdefault(how(O[o][0]), []).append(o)
        mine = [how(N[n][0]) for n in ns]
        for n, v in zip(ns, mine):
            here = at.get(v, [])
            if v and here and (N[n][0] == O[here[0]][0] or (len(here) == 1 and mine.count(v) == 1 and may_be(n, here[0]))):
                out[n] = here.pop(0)
    ns, os_ = free()
    for like, n, o in sorted(((-reworded_as(N[n][0], O[o][0]), n, o) for n in ns for o in os_ if may_be(n, o))):
        if -like >= ALIKE and n not in out and o not in out.values():
            out[n] = o
    fixed, last = [(-1, -1)], -1
    for n in sorted(out):
        if out[n] > last:
            last = out[n]
            fixed.append((n, last))
    fixed.append((len(N), len(O)))
    ns, os_ = free()
    for (n0, o0), (n1, o1) in zip(fixed, fixed[1:]):       # between two rows that stayed, as many rows as stood there
        gn, go = [n for n in ns if n0 < n < n1], [o for o in os_ if o0 < o < o1]
        if len(gn) == len(go):
            for n, o in zip(gn, go):
                if may_be(n, o) and keeps_marks(n, o) and len(marked(O[o], old["header"])) > 1:
                    out[n] = o
                    loose.add(n)
                elif may_be(n, o):
                    begun.add(n)
    here = {r[0] for r in N}
    for n in free()[0]:                                    # one row split into several
        cands = [(max(covered(N[n][0], O[o][0]), reworded_as(N[n][0], O[o][0])), o) for o in range(len(O))
                 if O[o][0] not in here and may_be(n, o) and keeps_marks(n, o)
                 and (covered(N[n][0], O[o][0]) >= COVERED or reworded_as(N[n][0], O[o][0]) >= ALIKE)]
        if cands:
            out[n] = max(cands)[1]
            loose.add(n)
    return out, loose, begun - set(out)


def tied(newer: list[dict], older: list[dict]) -> tuple[dict, set, set, dict]:
    """Which row of an older version of the board each row of a newer one is, a row by its table and its place there:
    the ties, those only a place or a split makes, the rows taken to begin where another wording stood, and the older
    version's rows tied to none, by what each says."""
    pairs: dict[tuple[int, int], tuple[int, int]] = {}
    loose: set[tuple[int, int]] = set()
    begun: set[tuple[int, int]] = set()
    left, tables = list(range(len(older))), set()
    for how in (lambda x: x["name"], lambda x: x["name"].split(" — ")[0], lambda x: tuple(x["header"])):
        for t, tab in enumerate(newer):
            same = [o for o in left if how(older[o]) == how(tab)]
            if len(same) == 1 and t not in tables:
                tables.add(t)
                left.remove(same[0])
                got, by_place, new_there = same_rows(tab, older[same[0]])
                pairs.update({(t, n): (same[0], o) for n, o in got.items()})
                loose |= {(t, n) for n in by_place}
                begun |= {(t, n) for n in new_there}
    taken = set(pairs.values())
    return pairs, loose, begun, {r[0]: (t, i) for t, tab in enumerate(older) for i, (_, r) in enumerate(tab["rows"]) if (t, i) not in taken}


def first_marks(board: str, tabs: list[dict]) -> tuple[dict, dict, dict, dict, dict, dict]:
    """For each row of the board, by its line, and each step: the commit that first recorded the step done. The row is
    followed back from the board as it stands, each version compared with the versions its commit was made from and with
    no other, down every line of the history that holds it, and on each line no further than a version where the step
    was unmarked: a step withdrawn and earned again was first recorded when it was earned again, while a branch that
    has not yet the step another has earned withdraws nothing. Where two lines hold the mark, the older of the commits
    they end at. And, for each row followed through a wording that
    only its place or a split ties to it, the commit that reworded it; and for each row taken to begin where another
    wording stood in its place, the commit that put it there. And, for each row that had left the board and came back
    in other words, the last commit that held it and the one that put it back; and the same two for each row only
    somewhat like one that had left, which is not followed. And each row's rewordings under a mark that stood: the
    commit that reworded it, the steps, both wordings, and the figures each states that the other does not. On a table of
    questions a ruling with another figure is another ruling, so its `RULED` and `CLEARED` are followed no further."""
    first: dict[tuple[int, str], str] = {}
    reworded: dict[int, str] = {}
    begins: dict[int, str] = {}
    back: dict[int, tuple[str, str]] = {}
    maybe: dict[int, tuple[str, str]] = {}
    under: dict[int, list[tuple]] = {}
    known, tips = versions(board)
    # at each version still to read, each row that reaches it: its place there (none while it is off the board), what it
    # says, the steps whose mark still stands, and, off the board, the commit that put it there
    reach: list[dict[int, tuple]] = [{} for _ in known]
    rows = {li: ((t, r), cells[0], marked(cells, tab["header"]), "") for t, tab in enumerate(tabs) for r, (li, cells) in enumerate(tab["rows"])}
    for n, (sha, newer, parents) in enumerate([("not committed", tabs, tips), *known]):
        if n:
            rows, reach[n - 1] = reach[n - 1], {}
            for li, (at, text, alive, put) in rows.items():
                if at is None:
                    continue
                row, header = newer[at[0]]["rows"][at[1]][1], newer[at[0]]["header"]
                done = marked(row, header)
                alive = alive - ({h.upper() for h in header[1:]} - done)
                rows[li] = (at, row[0], alive, "")
                begins.pop(li, None)
                for step in alive & done:
                    first[(li, step)] = sha
        ties = {p: tied(newer, known[p][1]) for p in parents}
        ways: dict[int, dict[int, tuple[int, int]]] = {}   # each row's place in each version this one was made from
        off = []
        for li, (at, text, _, _) in rows.items():
            sure = {p: spare[text] if at not in pairs else pairs[at] for p, (pairs, loose, _, spare) in ties.items()
                    if (at in pairs and at not in loose) or (at not in pairs and text in spare)}
            ways[li] = sure or {p: pairs[at] for p, (pairs, _, _, _) in ties.items() if at in pairs}
            if ways[li] and not sure:
                reworded[li] = sha
            if not ways[li]:
                off.append(li)
                if any(at in begun for _, _, begun, _ in ties.values()):
                    begins[li] = sha
        for p, (_, _, _, spare) in ties.items():           # a row not on that version, against each that left after it
            away = {}
            for li in off:
                for gone, there in spare.items():
                    same, like = came_back(rows[li][1], gone)
                    if same or like >= NEAR:
                        away[(not same, -like, li)] = there
            for (loosely, _, li), there in sorted(away.items()):
                held = (known[p][0], rows[li][3] or sha)
                if li in back and p not in ways[li]:
                    continue
                if loosely:
                    maybe.setdefault(li, held)
                elif there not in [w[p] for w in ways.values() if p in w] and p not in ways[li]:
                    ways[li][p], back[li] = there, held
                    maybe.pop(li, None)
        for li, (at, text, alive, put) in rows.items():
            there = {p: known[p][1][t]["rows"][r][1] for p, (t, r) in ways[li].items()}
            kept = any(words(row[0]) == words(text) for row in there.values())
            for p in parents:
                if p not in there:
                    if not there:
                        reach[p].setdefault(li, (None, text, alive, put or sha))
                    continue
                t, row, stands = ways[li][p][0], there[p], alive
                stood = sorted(alive & marked(row, known[p][1][t]["header"]))
                if stood and words(text) != words(row[0]):
                    was, now_says = figures(row[0]) - figures(text), figures(text) - figures(row[0])
                    changed = (sorted(was), sorted(now_says)) if was and now_says else None
                    if not kept:                           # a merge that took one side's wording reworded nothing
                        under.setdefault(li, []).append((sha, stood, row[0], text, changed))
                    if changed and known[p][1][t]["name"].split(" — ")[0] == "OPEN":
                        stands = alive - {"RULED", "CLEARED"}
                was_there = reach[p].get(li)
                if was_there and was_there[0] == ways[li][p]:
                    stands = stands | was_there[2]
                if not was_there or was_there[0] in (None, ways[li][p]):
                    reach[p][li] = (ways[li][p], row[0], stands, "")
    return first, reworded, begins, back, maybe, under


GONE = "THE RETIRED"


def ways_out(tabs: list[dict]) -> list[tuple[str, int]]:
    """Take a way out off each table that draws one as its last column: a state a row can go to from any step — its own
    lines say so — is no step after the last, and as one it would keep every row that is done from being finished. The
    rows that went out get a table of their own, `THE RETIRED`. Each such table and how many of its rows went."""
    found, rows, at = [], [], 0
    for n, t in enumerate(tabs):
        last = t["header"][-1]
        if len(t["header"]) < 3 or not re.search(r"from any (?:state|step|phase|stage)\W+" + re.escape(last) + r"\b", " ".join(t["before"]), re.I):
            continue
        i, out = len(t["header"]) - 1, []
        for li, r in t["rows"]:
            r = r + [""] * (i + 1 - len(r))
            if any(m in r[i] for m in DONE):
                more = [c for c, h in zip(r[1:i], t["header"][1:i]) if c.strip() and not c.strip().startswith(MARK)]
                rows.append((li, [" — ".join([r[0], *more]), r[i]]))
            else:
                out.append((li, r[:i]))
                if r[i].strip("—- "):
                    out[-1] = (li, r[:i - 1] + [f"{r[i - 1]} {r[i]}"])
        found.append((t["name"], len(t["rows"]) - len(out)))
        t["header"], t["rows"], at = t["header"][:i], out, n + 1
    if rows:
        tabs.insert(at, {"name": GONE, "heading": f"## {GONE}", "rows": rows, "after": [""], "header": ["what", "RETIRED"], "before": [
            f"Phases: RETIRED. What was ruled out, from any step of {', '.join(n for n, k in found if k)}; the steps each "
            f"had reached stand on the kept board.", ""]})
    return found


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


def index(folder: str, what: str, entries: list[tuple[str, str]], make: bool = True) -> list[str]:
    """Give a folder its `CLAUDE.md` where it has none, and each entry its one line there where it has none: after the
    index's last line, in the form that index has. The names it wrote a line for."""
    path = os.path.join(folder, "CLAUDE.md")
    if not os.path.exists(path) and not make:
        return []
    lines = open(path).read().rstrip("\n").splitlines() if os.path.exists(path) else [f"# {what}", ""]
    wrote = []
    for name, line in entries:
        body, bare = "\n".join(lines), name.rstrip("/")
        if re.search(r"[`(/]" + re.escape(os.path.basename(bare) if "/" in bare else bare) + r"/?[`)]", body):
            continue
        last = None                                       # the last line of the index: one that opens with something here
        for i, l in enumerate(lines):
            m = re.match(r"^\s*(?:\|\s*|[-*] )(?:\[?`([^`]+)`|\[([^\]]+)\]\()", l)
            if m and os.path.exists(os.path.join(folder, (m.group(1) or m.group(2)).split("#")[0])):
                last = i
        if last is None:
            if lines[-1].startswith("|"):
                last = len(lines) - 1
            elif lines[-1].strip() and not re.match(r"^\s*[-*] ", lines[-1]):
                lines.append("")
        if last is not None and lines[last].lstrip().startswith("|"):
            new = f"| `{name}` | {line} |" + " |" * max(0, G._cell_count(lines[last]) - 2)
        else:
            new = f"- [{name}]({name}) — {line}" if re.search(r"(?m)^- \[", body) else f"- `{name}` — {line}"
            while last is not None and last + 1 < len(lines) and re.match(r"^\s+\S", lines[last + 1]):
                last += 1                                 # the index line's own continuation
        lines.insert(len(lines) if last is None else last + 1, new)
        wrote.append(name)
    open(path, "w").write("\n".join(lines) + "\n")
    return wrote


def folder(path: str) -> None:
    """Make a folder with the scaffold every folder carries: `.claude/` and its three folders, each held in git."""
    if os.path.isdir(path):
        return
    for kind in ("rules", "skills", "agents"):
        os.makedirs(os.path.join(path, ".claude", kind))
        open(os.path.join(path, ".claude", kind, ".gitkeep"), "w").close()


def rebased(line: str, bases: list[str], to: str) -> str:
    """A row's line with each path in it written from another folder: a path found from the board, the project or the
    repository names the same file from `to`; one that climbs and is found nowhere keeps the place it named."""
    def there(word: str) -> str:
        path, _, text = word.partition("#")
        if not path or path[0] in "~/" or "://" in path or not ("/" in path or "." in path):
            return word
        base = next((b for b in bases if b and os.path.exists(os.path.join(b, path))), bases[0] if path.startswith("../") else None)
        if base is None:
            return word
        return os.path.relpath(os.path.join(base, path), to) + ("/" if path.endswith("/") else "") + ("#" + text if text else "")
    line = re.sub(r"`([^`\s]+)([^`]*)`", lambda m: f"`{there(m.group(1))}{m.group(2)}`", line)
    return re.sub(r"\]\(([^)\s]+)\)", lambda m: f"]({there(m.group(1))})", line)


def named_flow(before: list[str], phases_i: int | None, bdir: str, proj: str) -> str | None:
    """The dev flow or skill a table's own lines name: the file its phases line names right after the word, else a dev
    flow or a skill any line that speaks of a flow, its steps or its states names — a file of this project, since a
    signature is written into it."""
    def there(f: str) -> bool:
        full = os.path.expanduser(f) if f.startswith("~") else os.path.join(bdir, f)
        return f.endswith(".md") and os.path.isfile(full) and os.path.realpath(full).startswith(os.path.realpath(proj) + os.sep)
    if phases_i is not None:
        l = before[phases_i]
        m = re.match(r"[*_]*\s*\((?:the )?`([^`\s]+)`", l[G._PHASES.search(l).end():])
        if m and there(m.group(1)) and os.path.basename(m.group(1)) not in ("DESIGN.md", "CLAUDE.md", "CHANGELOG.md"):
            return m.group(1)
    for l in " ".join(x if x.strip() else "\n" for x in before).split("\n"):
        if re.search(r"(?i)\b(flow|steps?|phases?|states?)\b", l):
            for f in re.findall(r"`([^`\s]+)`", l):
                if (os.path.basename(f).startswith("22-seq-") or os.path.basename(f) == "SKILL.md") and there(f):
                    return f
    return None


def phases_named(before: list[str], phases_i: int | None, flow: str, steps: list[str]) -> list[str]:
    """The table's own lines with its flow named on the phases line right after the word, every word of them kept."""
    if phases_i is None:
        return [f"Phases (`{flow}`): " + " → ".join(steps)] + before
    l = before[phases_i]
    at = G._PHASES.search(l).end()
    at += len(re.match(r"[*_]*", l[at:]).group(0))
    rest = l[at:]
    if re.match(r"\s*\((?:the )?`" + re.escape(flow) + "`", rest):
        return before
    opened = re.match(r"\s*\(", rest)
    rest = f" (`{flow}` · " + rest[opened.end():] if opened else f" (`{flow}`)" + rest
    return before[:phases_i] + [l[:at] + rest] + before[phases_i + 1:]


def unmarked(lines: list[str]) -> list[str]:
    """The board's lines with the clause every board of marks carries, that a mark means reached, said of a cell."""
    mark = r"`?●`?\s*=\s*reached\b"
    s = re.sub(r"(^|[.)!?*:]\s+|\n)" + mark, lambda m: f"{m.group(1)}A cell is empty until its step is done, and then {SHOWN}",
               "\n".join(lines))
    return re.sub(r"([,;·]\s+)" + mark, lambda m: f"{m.group(1)}a cell empty until its step is done and then holding what shows it",
                  s).split("\n")


def read_order(proj: str) -> bool | None:
    """Give the `DESIGN.md`'s READ ORDER its line for the id registry. True when it wrote it, False when the READ ORDER
    names the registry already, None when the design has no READ ORDER to write it in."""
    path = os.path.join(proj, "DESIGN.md")
    lines = open(path).read().split("\n")
    top = next((i for i, l in enumerate(lines) if re.match(r"^#{1,3} +READ ORDER\b", l)), None)
    if top is None:
        return None
    end = next((i for i in range(top + 1, len(lines)) if re.match(r"^#{1,3} ", lines[i])), len(lines))
    if any("ids.md" in l for l in lines[top:end]):
        return False
    at = folders = next((i for i in range(top + 1, end) if ORDER_LINES.match(lines[i])), end)
    while at > top + 1 and (not lines[at - 1].strip() or lines[at - 1].startswith("> **WARNING: STATE MENTIONED")):
        at -= 1
    opened = next((i for i in range(at - 1, top, -1) if lines[i].startswith(("> **WARNING: STATE MENTIONED", "> **END OF STATE"))), None)
    if opened is not None and "WARNING" in lines[opened]:  # a fenced passage keeps every word: the line goes before it
        at = opened
        while at > top + 1 and not lines[at - 1].strip():
            at -= 1
    k = at - 1
    while k > top and re.match(r"^\s+\S", lines[k]):
        k -= 1
    new = ["- for what an id on the board names → the id registry, `design/ids.md`"]
    if folders < end and lines[folders].startswith("- ") and not lines[folders - 1].startswith("> ") and at != opened:
        lines[folders:folders] = new                       # the list's next line, before the lines that name folders
        open(path, "w").write("\n".join(lines))
        return True
    if not re.match(r"^[-*] ", lines[k]):
        new.insert(0, "")
    if at < len(lines) and lines[at].strip() and not re.match(r"^[-*] ", lines[at]):
        new.append("")
    lines[at:at] = new
    open(path, "w").write("\n".join(lines))
    return True


def board_index(board: str, proj: str, names: list[str]) -> str | None:
    """Give the repository's index of boards the tables this board now has and its row does not name: the index file."""
    root = git(proj, "rev-parse", "--show-toplevel").strip()
    here = os.path.realpath(proj)
    while root and here != root and here.startswith(root):
        here = os.path.dirname(here)
        path = os.path.join(here, ".claude", "rules", "29b-state-index.md")
        if not os.path.isfile(path):
            continue
        rel, lines = os.path.relpath(os.path.realpath(board), here), open(path).read().split("\n")
        for i, l in enumerate(lines):
            if not (l.startswith("|") and rel in l):
                continue
            cells = G._cells(l)
            has = [c.strip() for c in cells[-1].split(" · ")]
            new = [n for n in names if n not in has]
            if new and set(has) & set(names):
                lines[i] = G._join(cells[:-1] + [" · ".join(has + new)])
                open(path, "w").write("\n".join(lines))
                return path
    return None


def clean(s: str) -> str:
    return re.sub(r"^[✅⛔⭐⏸\s]+", "", s).strip()


def is_path(tok: str) -> bool:
    return bool(re.match(r"^[^\s`]*(?:/[^\s`]*|\.md[^\s`]*)$", tok))


def pointers(s: str) -> list[str]:
    """The pointers of a line, each with the words that say whose it is and the place in it: `CartON SaaS's
    `DESIGN.md` §8 (4)`, a link whole."""
    owner = r"(?:(?:[\w.&-]+ ){0,3}[\w.&-]+['’]s )?"
    place = r"(?:,? §[\w.∞-]+(?: ?[·,] ?§[\w.∞-]+)*(?: \([^()]{1,24}\))?)?"
    return [m.group(0).strip() for m in re.finditer(owner + r"(?:`([^`]+)`|\[[^\]]+\]\([^)\s]+\))" + place, s)
            if m.group(1) is None or is_path(m.group(1))]


def shorten(s: str, limit: int = 296) -> tuple[str, bool, list[str]]:
    """A board's cell holds at most 300 characters: a longer line has its prose cut and keeps what a reader needs first —
    how it opens, what was ruled, every pointer with whose it is and its place, the question — then its other parts in
    their order while they fit, a gap marked. The caller says which rows were cut and which pointers did not fit even
    so. The whole line stays in the kept board and its map."""
    if len(s) <= limit:
        return s, False, []
    bits = re.split(r"( — | · |; |(?<=[.?!:]) (?=[^`]))", s)
    parts, seps = bits[::2], [""] + bits[1::2]
    if LEAD_ID.match(s) and len(parts) > 1:                # the id and the words after it are one opening
        parts[:2], seps[:2] = [parts[0] + seps[1] + parts[1]], [""]
    where = [k for k, c in enumerate(parts) for _ in pointers(c)]
    points = [p for c in parts for p in pointers(c)]
    ruled = next((k for k, c in enumerate(parts) if k and RULED.search(c)), None)
    kept: dict[int, str] = {0: parts[0]}

    def line(kept: dict[int, str], points: list[str], where: list[int]) -> str:
        said, last = "", -1
        for k in sorted(kept):
            said += (seps[k] if k == last + 1 else " … " if said else "") + kept[k]
            last = k
        said = said.rstrip(" —·;,(") + ("" if last == len(parts) - 1 else " …")
        tail = [p for p, k in zip(points, where) if k not in kept or p not in kept[k]]
        return said + (" — " + " · ".join(dict.fromkeys(tail)) if tail else "")

    def trimmed(k: int, room: int) -> str:
        p = parts[k][:max(room, 0)]
        p = p[: p.rindex("`")] if p.count("`") % 2 else p
        return p[: p.rfind(" ")].rstrip(" —·;,(") + " …" if " " in p else ""

    def start_of(k: int, least: int) -> bool:
        """Keep as much of a part's start as there is room for, or none of it where that is under `least`."""
        was, room = kept.pop(k, None), len(parts[k])
        while room > least:
            kept[k] = trimmed(k, room)
            over = len(line(kept, points, where)) - limit
            if kept[k] and over <= 0:
                return True
            room = min(room, len(kept[k]) or room) - max(over, 1)
        kept.pop(k, None)
        if was is not None:
            kept[k] = was
        return False

    lost: list[str] = []
    while points and len(line({0: trimmed(0, 60) or parts[0][:60]}, points, where)) > limit:
        lost.append(re.sub(r"^.*?`([^`]+)`.*$", r"\1", points.pop()))
        where.pop()
    if len(line(kept, points, where)) > limit:
        start_of(0, 0)
    order = [] if ruled is None else [ruled, ruled + 1]
    order += [k for k, c in enumerate(parts) if c.endswith("?")] + where + list(range(len(parts)))
    for k in order:
        if k in kept or k >= len(parts):
            continue
        if len(line({**kept, k: parts[k]}, points, where)) <= limit:
            kept[k] = parts[k]
        elif k == ruled:                                   # a ruling is never left out whole while a part of it fits
            start_of(k, 40)
    k = next((k for k in range(len(parts)) if k not in kept), None)
    if k is not None:                                      # the room still left takes the start of the first part cut
        start_of(k, 40)
    return line(kept, points, where), True, lost


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("board")
    ap.add_argument("--board-born", default="")
    ap.add_argument("--record-dir", default="", help="the folder that keeps the board as it stood and the map of old "
                    "lines to ids; default <project>/workspace/records/<date>-the-board-moved-to-ids — name one outside "
                    "the project where the project's folder publishes and its publisher does not leave workspace/ out")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    board = os.path.realpath(a.board)                      # where the file lies: a path climbs from there, never from a link
    bdir, proj = os.path.dirname(board), G._project(board)
    text = open(board).read()
    lines = text.splitlines()
    pre, tabs = sections(lines)
    ident = G._ident(board)
    top, closure = G.TOP[ident][0], G.CLOSURE[ident]
    root = git(proj, "rev-parse", "--show-toplevel").strip()
    if tabs and top not in {t["name"] for t in tabs}:      # the closure's table, where the board has none yet
        last_step = G.TOP[ident][1]
        kind = "version" if ident == "DEV" else "deliverable"
        tabs.append({"name": top, "heading": f"## {top}", "rows": [], "after": [""], "header": ["id", "MADE", last_step],
                     "before": [f"Phases: MADE → {last_step}. The board's one top, the closure {closure}: MADE once every "
                                f"row whose `NEXT` names the {kind} has reached its own table's last step; {last_step} "
                                f"names what shows it.", ""], "added": True})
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
    first, reworded, begins, back, maybe, under = first_marks(board, tabs)
    ruled_out = ways_out(tabs)                             # after the history is read by the tables as they were
    if ruled_out:
        edges_out = {GONE: top}
        if all(n in born for n, _ in ruled_out):
            born.add(GONE)
        pfx = prefixes([t["name"] for t in tabs])
    declared = {k: v for k, v in G.design_ids(proj)[0].items()}
    today = datetime.date.today().isoformat()
    rec_dir = os.path.abspath(a.record_dir) if a.record_dir else os.path.join(
        proj, "workspace", "records", f"{today}-the-board-moved-to-ids")
    kept = "the-board-before--" + os.path.basename(board).replace("_states.md", ".md")
    rec_rel = os.path.relpath(os.path.join(rec_dir, kept), bdir)

    # the old diagram's arrows, by table
    edges: dict[str, str] = dict(edges_out) if ruled_out else {}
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
            if tok and " " not in tok and os.path.exists(full) and not HOW.search(tok):   # a design or a dev flow says how, not that it was done
                (proof if PROOF.search(tok) else src).append(tok)
        return src, proof

    used, registry, flows, mapping = set(), {}, {}, []
    notes = {"commit": 0, "record": 0, "paths": 0, "dropped": [], "cut": [], "lost": [], "no_arrow": [], "reworded": [], "begins": [],
             "back": [], "maybe": []}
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
                registry.setdefault(name, []).append((rid, rebased(line, [bdir, proj, root], os.path.join(proj, "design"))))
            id_cell, was_cut, lost = (rid, False, []) if kind == "design" else shorten(line if line.startswith(rid) else f"{rid} — {line}")
            if was_cut:
                notes["cut"].append(rid)
            notes["lost"] += [f"{rid} `{p}`" for p in lost]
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
                    elif first.get((li, s)):
                        ev, notes["commit"] = ["git:" + first[(li, s)]], notes["commit"] + 1
                        if li in reworded and f"{rid} ({reworded[li]})" not in notes["reworded"]:
                            notes["reworded"].append(f"{rid} ({reworded[li]})")
                        if begins.get(li) == first[(li, s)] and f"{rid} ({begins[li]})" not in notes["begins"]:
                            notes["begins"].append(f"{rid} ({begins[li]})")
                        for note, gone in (("back", back), ("maybe", maybe)):
                            put_back = f"{rid} (held at {gone[li][0]}, put there at {gone[li][1]})" if li in gone else ""
                            if put_back and put_back not in notes[note]:
                                notes[note].append(put_back)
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
        phases_i = next((k for k, l in enumerate(t["before"]) if G._PHASES.search(l)), None)
        flow = named_flow(t["before"], phases_i, bdir, proj)
        before = list(t["before"])
        if needs_sig:
            made = flow is None
            if made:
                flow = "22-seq-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + ".md"
            before = phases_named(before, phases_i, flow, steps)
            flows[flow] = flows.get(flow, {"made": made, "said": [l for l in unmarked(t["before"]) if l.strip()], "sigs": []})
            checks = ["declared" if s in computed else "evidence" for s in steps]
            flows[flow]["sigs"].append((name, pfx[name], kind, list(zip(steps, checks)), sorted(
                {re.sub(r"[0-9].*$", "", row[0].split(" ")[0]) for row in rows} | {pfx[name]})))
        new_tables.append((t, {"before": unmarked(before), "steps": steps, "rows": rows, "next": nxt}))

    # the board
    out = unmarked([l for i, l in enumerate(pre) if not (mer and mer[0][0] <= i <= mer[0][1])])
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
        if out[-1].strip():
            out.append("")
        out.append(t["heading"])
        if n is None:                                       # a table that already moves ids is kept as it is
            out += t["before"] + ["| " + " | ".join(t["header"]) + " |", "|---|" + ":-:|" * (len(t["header"]) - 1)]
            out += [G._join(r) for _, r in t["rows"]] + t["after"]
            continue
        out += n["before"]
        out += ["| id | " + " | ".join(n["steps"]) + (" | NEXT |" if n["next"] else " |"),
                "|---|" + ":-:|" * len(n["steps"]) + ("---|" if n["next"] else "")]
        out += [G._join(r) for r in n["rows"]] + unmarked(t["after"])
    new_text = "\n".join(out).rstrip("\n") + "\n"

    print(f"move_board: {os.path.relpath(board, proj)} — {len(mapping)} row(s) in {len(old)} table(s) given ids; "
          f"{sum(len(v) for v in registry.values())} declared in design/ids.md; cells backed by a file the row names: "
          f"{notes['paths']}, by the commit that first recorded them: {notes['commit']}, by the board as it stood: "
          f"{notes['record']}")
    if a.dry_run:
        for f, v in flows.items():
            print(f"   would {'write' if v['made'] else 'add a signature to'} {f}: {', '.join(s[0] for s in v['sigs'])}")
        return 0

    made = [d for d in (os.path.join(proj, "workspace"), os.path.join(proj, "design")) if not os.path.isdir(d)]
    for d in ([rec_dir] if a.record_dir else [os.path.join(proj, "workspace"), os.path.dirname(rec_dir), rec_dir]):
        folder(d)
    idmap = "ids-map--" + os.path.basename(board).replace(".md", ".tsv")
    open(os.path.join(rec_dir, kept), "w").write(text)
    ids_of = {li - 1: rid for li, rid, _, _ in mapping}
    again = "rewordings--" + os.path.basename(board).replace(".md", ".tsv")
    if under:
        with open(os.path.join(rec_dir, again), "w") as fh:
            fh.write("id\treworded at\tthe steps that stood\tfigures changed\tthe wording before\tthe wording after\n")
            fh.writelines("\t".join([ids_of[li], sha, " ".join(steps), " → ".join(" ".join(f) for f in ch) if ch else "", was, now]) + "\n"
                          for li, rows in sorted(under.items()) for sha, steps, was, now, ch in rows)
    with open(os.path.join(rec_dir, idmap), "w") as fh:
        fh.write("old line\tid\ttable\twhat the row said\n")
        fh.writelines(f"{li}\t{rid}\t{tn}\t{ln}\n" for li, rid, tn, ln in mapping)
    index(rec_dir, "the board moved to ids — the board as it stood before its rows were given ids, kept so no claim is lost",
          [(kept, "the board as it stood, word for word"),
           (idmap, "each old row's line number, the id it was given, its table and what the row said, its paths as they read from the board's folder")]
          + ([(again, "each rewording of a row under a mark that stood, both wordings: a cell names the commit that first recorded its step, and a reader sees here whether the row then said the same thing")] if under else []))
    if not a.record_dir:
        index(os.path.dirname(rec_dir), "records — one dated folder per record of something done to this project",
              [(os.path.basename(rec_dir) + "/", "the board as it stood before its rows were given ids, and the map of old lines to ids")])
        index(os.path.dirname(os.path.dirname(rec_dir)), "workspace — what using and developing this project produced, sorted by kind",
              [("records/", "one dated folder per record")])
    if registry:
        ids = os.path.join(proj, "design", "ids.md")
        folder(os.path.dirname(ids))
        body = open(ids).read().rstrip("\n") + "\n" if os.path.exists(ids) else (
            "# The id registry — every thing this design names that no section heads, by its id\n\n"
            "REFERENCE DETAIL — READ when its topic is the active task; NOT deprecated, NOT skippable\n\n"
            "Details `../DESIGN.md`. Each row declares one id: the id, what the thing is and where it is designed. A "
            "board's row names a thing declared here by its id and nothing more; a thing born on the board, as a question "
            "for the owner is, is declared nowhere and keeps its line there.\n")
        for name, rows in registry.items():
            head = rebased(name, [bdir, proj, root], os.path.join(proj, "design"))
            body += f"\n## {head}\n\n| id | what it is, and where it is designed |\n|---|---|\n"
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
    # the lines above what was made: the read order, the project's index, the repository's index of boards
    ordered = read_order(proj) if registry else False
    toc, toc_tool = os.path.join(bdir, "design_toc.md"), os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "design-toc", "design_toc.py")
    toc_made = bool(ordered) and os.path.exists(toc) and os.path.exists(toc_tool) and subprocess.run(
        [sys.executable, toc_tool, proj], capture_output=True, text=True).returncode == 0
    above = [(os.path.basename(d) + "/", w) for d, w in (
        (os.path.join(proj, "design"), "the pages of the design: `ids.md`, the id registry, the id of each thing the design names that no section heads"),
        (os.path.join(proj, "workspace"), "what using and developing this project produced, sorted by kind")) if d in made and os.path.isdir(d)]
    above += [(os.path.relpath(os.path.join(bdir, f), proj), f"the steps a row of {', '.join(s[0] for s in v['sigs'])} moves through")
              for f, v in flows.items() if v["made"]]
    indexed = index(proj, "", above, make=False)
    listed = board_index(board, proj, [t["name"] for t, _ in new_tables])
    try:
        G.check_ids(board, write=True)
    except (OSError, StopIteration):
        pass
    left = G.check(board) + G.per_dir([board], proj).get(board, [])
    print(f"   kept: the board as it stood and the map of old lines to ids — {os.path.relpath(rec_dir, proj)}/")
    for f, v in flows.items():
        print(f"   {'wrote the dev flow' if v['made'] else 'added a signature to'} {f}: {', '.join(s[0] for s in v['sigs'])}")
    if notes["dropped"]:
        print(f"   {len(notes['dropped'])} cell(s) held words beside or in place of a mark; the words are in the kept "
              f"board, the first: {notes['dropped'][0]}")
    if notes["cut"]:
        print(f"   {len(notes['cut'])} row line(s) were longer than a cell holds and had their prose cut, their pointers kept "
              f"({' '.join(notes['cut'][:12])}); each whole line is in the kept map")
    if notes["lost"]:
        print(f"   {len(notes['lost'])} pointer(s) did not fit even so: {', '.join(notes['lost'][:12])} — shorten the row's "
              f"prose by hand until each is back on it")
    if notes["reworded"]:
        print(f"   {len(notes['reworded'])} row(s) were followed back through a wording only their place in the table, or a "
              f"row split in two, ties to them: {', '.join(notes['reworded'][:20])} — read each at the commit named, both "
              f"wordings, and see that they are one thing; where they are not, that commit is the first that recorded it")
    if notes["begins"]:
        print(f"   {len(notes['begins'])} row(s) were put where another wording stood and nothing but the place ties the two, so "
              f"each was taken to begin there: {', '.join(notes['begins'][:20])} — read each at the commit named; where the "
              f"two are one thing, its first step was recorded earlier")
    if notes["back"]:
        print(f"   {len(notes['back'])} row(s) had left the board and came back in other words, and were followed back: "
              f"{', '.join(notes['back'][:20])} — read each at both commits, and see that they are one thing; where they "
              f"are not, the second commit is the first that recorded it")
    if notes["maybe"]:
        print(f"   {len(notes['maybe'])} row(s) are somewhat like a row that had left the board, and were not followed to "
              f"it: {', '.join(notes['maybe'][:20])} — read each at both commits; where they are one thing, its first "
              f"step was recorded earlier")
    if under:
        said = [f"{ids_of[li]} ({' '.join(ch[0])} → {' '.join(ch[1])} at {sha})" for li, rows in sorted(under.items())
                for sha, _, _, _, ch in rows if ch]
        print(f"   {len(under)} row(s) were reworded under a mark that stood, each pair of wordings in {again} in the kept folder"
              + (f"; in {len(said)} of the rewordings a figure changed: {', '.join(said[:20])}{' …' if len(said) > 20 else ''} — "
                 f"where the step is about that figure, give its cell the commit named here" if said else "")
              + "; a program sees that the words changed and not whether the claim did: read the pairs, and give a cell the later commit where it did")
    for name, n in ruled_out:
        print(f"   {name}'s last column was a way out from any step, so it is no step of that flow: {n} row(s) went to {GONE}"
              + (", and the steps each had reached before are on the kept board" if n else ", so nothing is lost with it")
              + "; the table's own lines still speak of it: say there where such a row goes")
    if notes["no_arrow"]:
        print(f"   the board drew no arrow out of {', '.join(notes['no_arrow'])}, so each row there goes next to the "
              f"closure, {closure}: where its rows go to another table of this board first — a ruled question to the "
              f"flow that builds what it ruled — write that table in their NEXT and run the gate")
    marks = [i + 1 for i, l in enumerate(new_text.splitlines()) if not l.startswith("|") and any(m in l for m in DONE)]
    if marks:
        print(f"   {len(marks)} line(s) of the board's own prose still speak of a mark (line {', '.join(map(str, marks[:8]))}): "
              f"reword each — a cell now holds what shows its step, never a mark")
    done_above = (["`DESIGN.md`'s READ ORDER" + (", its table of contents regenerated" if toc_made else "")] if ordered else []) + (
        [f"`CLAUDE.md` ({', '.join(indexed)})"] if indexed else []) + ([f"`{os.path.relpath(listed, root)}`"] if listed else [])
    if done_above:
        print(f"   gave its line in: {' · '.join(done_above)}")
    if ordered is None:
        print("   `DESIGN.md` has no READ ORDER, so the id registry, `design/ids.md`, has no line there: write the READ ORDER, "
              "that line in it (`design-md`, `design-toc`)")
    if ordered and os.path.exists(toc) and not toc_made:
        print("   the design's table of contents is stale: regenerate it (`design-toc`)")
    print("   left for a reader, each through the skill that holds it: each new dev flow's steps described, and the "
          "flow placed on the architecture map (`archi-diagram`); the move's entry in the project's `CHANGELOG.md`; the folder of the kept board is work "
          "(`how-to-save-work`); each table whose things are born on the board named with --board-born; each "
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
