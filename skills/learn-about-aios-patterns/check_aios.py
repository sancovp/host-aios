#!/usr/bin/env python3
"""check_aios.py <folder> [--patterns <dir>] [--bindings <user_info.md>] [--no-gates] [--json]

What a folder is, and everything it owes against the patterns it follows (the learn-about-aios-patterns skill).

WHAT A FOLDER IS decides what it owes, never whether it already holds a design:
    GENERATED   it holds `skilltree.json` or sits under a folder that does, or it is build output — owes nothing
    PROJECT     it holds a `DESIGN.md`; or it sits directly in a band of THE CANONICAL HOME; or THE PROJECT REGISTRY
                names it; or the READ ORDER of a design above names its `DESIGN.md` — owes the project pattern, whole
    PART        any other folder inside a project — owes its scaffold, and is measured inside its project
The bindings are read from the installation's `user_info.md`, the nearest `.claude/rules/user_info.md` at the folder or
a folder above it (or --bindings): THE CANONICAL HOME and its bands, THE PROJECT REGISTRY, THE TOP-LEVEL DESIGN.

THE KINDS OF EXPECTATION a pattern holds, each naming the rule that owes it (`why`):
    path    a file or folder, there or missing (`*` inside its last name; `min`, `dir`)
    text    a file holding what its rule requires (`matches`, a regular expression; `section`, the heading it is in)
    each    one for each: a dev flow for each feature of the design, a dev flow named for each table of a board, a
            diagram in each dev flow, a scaffold for each folder inside, a line in CLAUDE.md for each file and folder
    above   the project's place above it: its parent's index, the registry, its parent's THE PROJECTS, the top-level
            design
    gate    the check its kind's skill carries, run bare from that skill's folder beside this one; each line it
            prints when it refuses is one broken item, in the gate's own words
An expectation under a condition (`when`) is owed only once it holds; one marked `optional` is never missing.

Prints every expectation as there (✓), missing (✗), broken (!), or not owed (·) with why; exit 1 when anything owed is
missing or broken, 2 when the folder, the patterns or the bindings cannot be read. --json prints the same as one record.
Stdlib only.
"""
import fnmatch
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(HERE)
BUILD = {"node_modules", "dist", "build", "__pycache__", ".venv", "venv", "site-packages", ".git", ".worktrees",
         ".pytest_cache", ".mypy_cache", "target", ".next"}
LIST_CAP = 200
GATE_TIMEOUT = 180


# ---------- reading ---------------------------------------------------------------------------------------------

def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def headings(text):
    """[(heading, body)] for every `## ` section outside a code fence."""
    out, cur, body, fence = [], None, [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
        if not fence and line.startswith("## "):
            if cur is not None:
                out.append((cur, "\n".join(body)))
            cur, body = line[3:].strip(), []
        elif cur is not None:
            body.append(line)
    if cur is not None:
        out.append((cur, "\n".join(body)))
    return out


def load_patterns(folder):
    out = {}
    for name in sorted(os.listdir(folder)):
        if name.endswith(".json"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                p = json.load(f)
            out[p["name"]] = p
    return out


def find_bindings(root):
    d = root
    while True:
        p = os.path.join(d, ".claude", "rules", "user_info.md")
        if os.path.isfile(p):
            return p
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


def parse_bindings(path):
    """The roles this check reads: {role: {"path": abs or None, "text": the cell}} and the canonical home's bands."""
    roles, bands, home_unknown = {}, [], set()
    text = read(path) or ""
    for line in text.splitlines():
        m = re.match(r"\|\s*(?:⛔\s*)?\*\*([A-Z][A-Z '\-]+)\*\*.*?\|\s*(.*?)\s*\|\s*$", line)
        if not m:
            continue
        role, cell = m.group(1).strip(), m.group(2)
        pm = re.search(r"`(~?/[^`]+)`", cell)
        p = os.path.abspath(os.path.expanduser(pm.group(1))).rstrip("/") if pm else None
        roles[role] = {"path": p, "text": cell}
        if role == "THE CANONICAL HOME":
            bm = re.search(r"bands:\s*(.+)$", cell)
            if bm:
                for part in bm.group(1).split("·"):
                    w = part.strip().split()
                    if w:
                        bands.append(w[0])
                        if "home-unknown" in part:
                            home_unknown.add(w[0])
    return roles, bands, home_unknown


# ---------- what a folder is ------------------------------------------------------------------------------------

def generated_by(root):
    """The reason a folder is generated output, or None."""
    d = root
    while True:
        if os.path.isfile(os.path.join(d, "skilltree.json")):
            return f"it sits under a SkillTree ({os.path.join(d, 'skilltree.json')})" if d != root \
                else "it holds a SkillTree's skilltree.json"
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    # only the part of the path inside its own checkout counts: a worktree, or a checkout under a folder named `build`,
    # is not build output because of where it sits
    top = root
    while not os.path.exists(os.path.join(top, ".git")) and top != os.path.dirname(top):
        top = os.path.dirname(top)
    parts = os.path.relpath(root, top).split(os.sep)
    hit = [p for p in parts if p in BUILD]
    if hit:
        return f"it is build output ({hit[-1]})"
    return None


def project_reason(root, ctx):
    """Why a folder is a project, or None."""
    if os.path.isfile(os.path.join(root, "DESIGN.md")):
        return "it holds a DESIGN.md"
    home, bands = ctx["home"], ctx["bands"]
    if home and os.path.dirname(os.path.dirname(root)) == home and os.path.basename(os.path.dirname(root)) in bands:
        return f"it sits in the band {os.path.basename(os.path.dirname(root))}/ of THE CANONICAL HOME"
    rel = ctx["rel"]
    if rel and ctx["registry_text"] and re.search(r"`" + re.escape(rel) + r"/?`", ctx["registry_text"]):
        return "THE PROJECT REGISTRY names it"
    d = os.path.dirname(root)
    while d and d != os.path.dirname(d):
        design = read(os.path.join(d, "DESIGN.md"))
        if design is not None:
            ro = dict(headings(design)).get("READ ORDER", "")
            sub = os.path.relpath(root, d)
            if sub + "/DESIGN.md" in ro:
                return f"the READ ORDER of {os.path.join(d, 'DESIGN.md')} names its DESIGN.md"
            break
        d = os.path.dirname(d)
    return None


def classify(root, ctx):
    g = generated_by(root)
    if g:
        return "generated", g, None
    why = project_reason(root, ctx)
    if why:
        return "project", why, None
    d = os.path.dirname(root)
    while d != os.path.dirname(d):
        if generated_by(d) is None and project_reason(d, ctx):
            return "part", f"it is a folder inside the project {d}", d
        d = os.path.dirname(d)
    return "part", "no project holds it", None


# ---------- the expectations ------------------------------------------------------------------------------------

def matches(root, path, is_dir):
    parent, base = os.path.split(path)
    folder = os.path.join(root, parent)
    if "*" not in base:
        full = os.path.join(root, path)
        return [path] if (os.path.isdir(full) if is_dir else os.path.isfile(full)) else []
    if not os.path.isdir(folder):
        return []
    return [os.path.join(parent, n) if parent else n for n in sorted(os.listdir(folder))
            if fnmatch.fnmatchcase(n, base) and (os.path.isdir if is_dir else os.path.isfile)(os.path.join(folder, n))]


def has_child_project(root):
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in BUILD]
        if dirpath != root and "DESIGN.md" in files:
            return True
    return False


def condition(root, when):
    """(owed now, the reason when it is not)."""
    if not when:
        return True, ""
    if "lines_over" in when:
        path, n = when["lines_over"]
        text = read(os.path.join(root, path))
        return (text is not None and text.count("\n") > n), f"until {path} passes {n} lines"
    if "exists" in when:
        return os.path.exists(os.path.join(root, when["exists"])), f"until {when['exists']} exists"
    if when.get("has_children"):
        return has_child_project(root), "until it has a child project"
    return True, ""


def skill_exists(name, root):
    d = root
    while True:
        if os.path.isfile(os.path.join(d, ".claude", "skills", name, "SKILL.md")):
            return True
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    return os.path.isfile(os.path.join(SKILLS, name, "SKILL.md"))


def names_a_flow(text, root):
    """Whether a passage names a dev flow that exists: a `22-seq-*.md` rule or a skill by name."""
    rules = os.path.join(root, ".claude", "rules")
    for m in re.findall(r"22-seq-[\w.-]+?\.md", text):
        if os.path.isfile(os.path.join(rules, os.path.basename(m))):
            return True
    for m in re.findall(r"`([a-z][a-z0-9-]+)`", text):
        if skill_exists(m, root):
            return True
    for m in re.findall(r"skills/([a-z][a-z0-9-]+)/SKILL\.md", text):
        if skill_exists(m, root):
            return True
    return False


def boards(root):
    return matches(root, ".claude/rules/*states.md", False)


def walk_folders(root, ctx):
    for dirpath, dirs, files in os.walk(root):
        keep = []
        for d in sorted(dirs):
            full = os.path.join(dirpath, d)
            if d.startswith(".") or d in BUILD or os.path.islink(full):
                continue
            if os.path.isfile(os.path.join(full, "skilltree.json")) or os.path.isfile(os.path.join(full, "DESIGN.md")):
                continue
            keep.append(d)
        dirs[:] = keep
        if dirpath != root:
            yield dirpath


def each(root, of, ctx):
    """[(label, ok)] for one-for-each expectations."""
    out = []
    if of == "feature-section":
        design = read(os.path.join(root, "DESIGN.md"))
        for h, body in headings(design or ""):
            if h.upper().startswith("READ ORDER"):
                continue
            out.append((f"DESIGN.md § {h}", names_a_flow(h + "\n" + body, root)))
    elif of == "lifecycle-table":
        for b in boards(root):
            for h, body in headings(read(os.path.join(root, b)) or ""):
                lead = body.split("\n|", 1)[0]
                if "|" not in body:
                    continue
                out.append((f"{b} § {h}", names_a_flow(h + "\n" + lead, root)))
    elif of == "dev-flow-diagram":
        for f in matches(root, ".claude/rules/22-seq-*.md", False):
            if os.path.basename(f) == "22-seq-diagrams-index.md":
                continue
            text = read(os.path.join(root, f)) or ""
            out.append((f, "```mermaid" in text))
    elif of == "folder-inside":
        for d in walk_folders(root, ctx):
            ok = os.path.isfile(os.path.join(d, "CLAUDE.md")) and all(
                os.path.isdir(os.path.join(d, ".claude", s)) for s in ("rules", "skills", "agents"))
            out.append((os.path.relpath(d, root) + "/", ok))
    elif of == "entry-named":
        claude = read(os.path.join(root, "CLAUDE.md")) or ""
        for n in sorted(os.listdir(root)):
            full = os.path.join(root, n)
            if n.startswith(".") or n in BUILD or n == "CLAUDE.md":
                continue
            if os.path.isdir(full) and os.path.isfile(os.path.join(full, "skilltree.json")):
                continue
            out.append((n + ("/" if os.path.isdir(full) else ""), n in claude))
    return out


def above(root, of, ctx):
    """(status, note) for the project's place above it."""
    rel = ctx["rel"]
    if of == "parent-index":
        parent = read(os.path.join(os.path.dirname(root), "CLAUDE.md"))
        if parent is None:
            return "missing", "its parent folder has no CLAUDE.md"
        return ("there", "") if os.path.basename(root) in parent else ("missing", "its parent's CLAUDE.md does not name it")
    if of == "registry":
        if not ctx["registry"]:
            return "missing", "no PROJECT REGISTRY is bound"
        if ctx["registry_text"] is None:
            return "missing", f"the bound registry {ctx['registry']} cannot be read"
        return ("there", "") if rel and rel in ctx["registry_text"] else ("missing", f"{ctx['registry']} does not name {rel}")
    if of == "top-level-design":
        if ctx["band"] in ctx["home_unknown"]:
            return "not-yet", "its band is outside the top-level design"
        if not ctx["top"]:
            return "missing", "no TOP-LEVEL DESIGN is bound"
        text = read(ctx["top"])
        return ("there", "") if text and rel and rel in text else ("missing", f"{ctx['top']} does not name {rel}")
    if of == "parent-projects-row":
        d = os.path.dirname(root)
        while d != os.path.dirname(d):
            for b in boards(d):
                for h, body in headings(read(os.path.join(d, b)) or ""):
                    if re.match(r"THE PROJECTS\b(?! BEING)", h.upper()):
                        sub = os.path.relpath(root, d)
                        return ("there", "") if sub in body else ("missing", f"{os.path.join(d, b)} § {h} has no row for {sub}")
            d = os.path.dirname(d)
        return "not-yet", "no board above holds a THE PROJECTS table"
    return "missing", f"unknown above: {of}"


def run_gate(root, e):
    script = os.path.join(SKILLS, e["skill"], e["script"])
    if not os.path.isfile(script):
        return "missing", [f"the gate {e['skill']}/{e['script']} is not beside this skill"]
    args = []
    for a in e.get("args", ["{root}"]):
        if a == "{boards}":
            args += [os.path.join(root, b) for b in boards(root)]
        else:
            args.append(a.replace("{root}", root))
    if e.get("needs") and not os.path.exists(os.path.join(root, e["needs"])):
        return "missing", [f"not run: {e['needs']} is missing"]
    try:
        r = subprocess.run([sys.executable, script] + args, capture_output=True, text=True, timeout=GATE_TIMEOUT,
                           cwd=root)
    except subprocess.TimeoutExpired:
        return "broken", [f"the gate ran past {GATE_TIMEOUT} s"]
    lines = [ln.strip() for ln in (r.stdout + "\n" + r.stderr).splitlines() if ln.strip()]
    if r.returncode == 0:
        return "there", lines[-1:]
    return "broken", lines[:LIST_CAP]


def check(root, patterns, ctx, gates=True):
    kind = ctx["kind"]
    applying = [n for n, p in patterns.items()
                if p.get("applies", {}).get("always") or p.get("applies", {}).get("is") == kind]
    order, seen = [], set()
    for n in applying:
        chain, name = [], n
        while name and name not in seen:
            p = patterns.get(name)
            if p is None:
                raise KeyError(f"pattern {name!r} is named but not found")
            chain.insert(0, p)
            seen.add(name)
            name = p.get("extends")
        order += chain
    report = []
    for p in order:
        rows = []
        for e in p.get("expects", []):
            k = e.get("check", "path")
            owed, notyet = condition(root, e.get("when"))
            row = {"label": e.get("label") or e.get("path") or e.get("of"), "check": k, "why": e.get("why", ""),
                   "status": "there", "note": "", "items": []}
            if k == "path":
                hits = matches(root, e["path"], bool(e.get("dir")))
                row["items"] = hits
                if len(hits) >= e.get("min", 1):
                    row["status"] = "there"
                elif not owed:
                    row["status"], row["note"] = "not-yet", notyet
                elif e.get("optional"):
                    row["status"], row["note"] = "optional", e.get("until", "optional")
                else:
                    row["status"] = "missing"
            elif k == "text":
                files = matches(root, e["path"], False)
                if not owed:
                    row["status"], row["note"] = "not-yet", notyet
                elif not files:
                    row["status"], row["note"] = "missing", f"no {e['path']}"
                else:
                    found = False
                    for f in files:
                        t = read(os.path.join(root, f)) or ""
                        if e.get("section"):
                            t = dict((h.upper(), b) for h, b in headings(t)).get(e["section"].upper(), "")
                        if re.search(e["matches"], t):
                            found = True
                    row["status"] = "there" if found else "missing"
                    if not found:
                        row["note"] = e.get("missing", "it does not say so")
            elif k == "each":
                if not owed:
                    row["status"], row["note"] = "not-yet", notyet
                else:
                    pairs = each(root, e["of"], ctx)
                    bad = [lbl for lbl, ok in pairs if not ok]
                    row["items"] = bad[:LIST_CAP]
                    row["note"] = f"{len(pairs) - len(bad)} of {len(pairs)}"
                    row["status"] = "missing" if bad else "there"
            elif k == "above":
                row["status"], row["note"] = above(root, e["of"], ctx)
            elif k == "gate":
                if not gates:
                    row["status"], row["note"] = "not-yet", "gates not run (--no-gates)"
                elif not owed:
                    row["status"], row["note"] = "not-yet", notyet
                else:
                    row["status"], row["items"] = run_gate(root, e)
            rows.append(row)
        report.append({"name": p["name"], "what": p.get("what", ""), "rows": rows})
    return report


# ---------- the command -----------------------------------------------------------------------------------------

MARK = {"there": "✓", "missing": "✗", "broken": "!", "optional": "·", "not-yet": "·"}


def context(root, bindings_path):
    ctx = {"home": None, "bands": [], "home_unknown": set(), "registry": None, "registry_text": None, "top": None,
           "rel": None, "band": None, "bindings": bindings_path}
    if bindings_path:
        roles, bands, hu = parse_bindings(bindings_path)
        ctx["home"] = (roles.get("THE CANONICAL HOME") or {}).get("path")
        ctx["bands"], ctx["home_unknown"] = bands, hu
        ctx["registry"] = (roles.get("THE PROJECT REGISTRY") or {}).get("path")
        ctx["registry_text"] = read(ctx["registry"]) if ctx["registry"] else None
        ctx["top"] = (roles.get("THE TOP-LEVEL DESIGN") or {}).get("path")
    home = ctx["home"]
    if home and (root == home or root.startswith(home + os.sep)):
        ctx["rel"] = os.path.relpath(root, home)
        ctx["band"] = ctx["rel"].split(os.sep)[0]
    return ctx


def main(argv):
    args = list(argv)
    pdir, bindings, gates, as_json = os.path.join(HERE, "patterns"), None, True, False
    for flag in ("--patterns", "--bindings"):
        if flag in args:
            i = args.index(flag)
            if flag == "--patterns":
                pdir = args[i + 1]
            else:
                bindings = os.path.abspath(args[i + 1])
            del args[i:i + 2]
    if "--no-gates" in args:
        gates = False
        args.remove("--no-gates")
    if "--json" in args:
        as_json = True
        args.remove("--json")
    if len(args) != 1:
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        return 2
    root = os.path.abspath(args[0]).rstrip("/")
    if not os.path.isdir(root):
        print(f"check_aios: {root} is not a folder", file=sys.stderr)
        return 2
    bindings = bindings or find_bindings(root)
    if bindings and not os.path.isfile(bindings):
        print(f"check_aios: the bindings {bindings} cannot be read", file=sys.stderr)
        return 2
    try:
        patterns = load_patterns(pdir)
        ctx = context(root, bindings)
        kind, why, project = classify(root, ctx)
        ctx["kind"] = kind
        report = [] if kind == "generated" else check(root, patterns, ctx, gates)
    except (OSError, ValueError, KeyError) as e:
        print(f"check_aios: the patterns in {pdir} cannot be read — {e}", file=sys.stderr)
        return 2
    owed = sum(1 for p in report for r in p["rows"] if r["status"] in ("missing", "broken"))
    if as_json:
        print(json.dumps({"root": root, "kind": kind, "why": why, "project": project, "bindings": bindings,
                          "owed": owed, "patterns": report}, ensure_ascii=False))
        return 1 if owed else 0
    print(f"{root} — a {kind.upper()}: {why}")
    if not bindings:
        print("  (no user_info.md found above it: the bands, the registry and the top-level design are unbound)")
    if kind == "generated":
        print("\nit owes nothing of its own: a program writes it")
        return 0
    for p in report:
        print(f"\n{p['name']} — {p['what']}")
        for r in p["rows"]:
            note = r["note"] or (", ".join(r["items"][:3]) if r["status"] == "there" and r["items"] else "")
            if r["status"] == "missing" and not note:
                note = "missing"
            print(f"  {MARK[r['status']]} {r['label']}  {note}  ({r['why']})")
            if r["status"] in ("missing", "broken") and r["check"] in ("each", "gate"):
                for it in r["items"][:20]:
                    print(f"      {it}")
                if len(r["items"]) > 20:
                    print(f"      … and {len(r['items']) - 20} more")
    print(f"\n{owed} owed: missing or broken" if owed else "\neverything owed is there")
    return 1 if owed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
