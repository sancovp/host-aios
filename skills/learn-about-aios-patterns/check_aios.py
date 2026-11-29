#!/usr/bin/env python3
"""check_aios.py <folder> [--patterns <dir>] — what an AIOS folder holds against the patterns it follows.

Reads the patterns (base.json, project.json, … beside this script in patterns/, or --patterns), finds every pattern that
applies to the folder (through `extends` and `applies`), and prints each expectation as there (✓), missing (✗) or
optional and absent (·), with the files it matched and the rule that owes it. Exit 1 when anything required is missing,
2 when the folder or the patterns cannot be read. Presence only: whether a file follows its kind's syntax is its kind's
own gate's to say. Stdlib only.
"""
import fnmatch
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load_patterns(folder):
    out = {}
    for name in sorted(os.listdir(folder)):
        if name.endswith(".json"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                p = json.load(f)
            out[p["name"]] = p
    return out


def applies(pattern, root):
    a = pattern.get("applies", {})
    if a.get("always"):
        return True
    has = a.get("has")
    return bool(has) and os.path.exists(os.path.join(root, has))


def chain(patterns, name):
    """The pattern and every pattern it extends, the base first."""
    seen, out = set(), []
    while name and name not in seen:
        seen.add(name)
        p = patterns.get(name)
        if p is None:
            raise KeyError(f"pattern {name!r} is named but not found")
        out.insert(0, p)
        name = p.get("extends")
    return out


def matches(root, path, is_dir):
    """The paths under root that the expectation's path names (`*` inside the last name only)."""
    parent, base = os.path.split(path)
    folder = os.path.join(root, parent)
    if "*" not in base:
        full = os.path.join(root, path)
        ok = os.path.isdir(full) if is_dir else os.path.isfile(full)
        return [path] if ok else []
    if not os.path.isdir(folder):
        return []
    hits = []
    for name in sorted(os.listdir(folder)):
        full = os.path.join(folder, name)
        if fnmatch.fnmatchcase(name, base) and (os.path.isdir(full) if is_dir else os.path.isfile(full)):
            hits.append(os.path.join(parent, name) if parent else name)
    return hits


def condition_holds(root, when):
    if not when:
        return True
    lo = when.get("lines_over")
    if lo:
        path, n = lo
        try:
            with open(os.path.join(root, path), encoding="utf-8", errors="replace") as f:
                return sum(1 for _ in f) > n
        except OSError:
            return False
    return True


def check(root, patterns):
    """[(pattern name, [(expectation, status, hits)])] — status: there · missing · optional · not-yet."""
    names = [n for n, p in patterns.items() if applies(p, root)]
    # a pattern another applying pattern extends is reported once, under its own name
    order, seen = [], set()
    for n in names:
        for p in chain(patterns, n):
            if p["name"] not in seen:
                seen.add(p["name"])
                order.append(p)
    report = []
    for p in order:
        rows = []
        for e in p.get("expects", []):
            hits = matches(root, e["path"], bool(e.get("dir")))
            if not condition_holds(root, e.get("when")):
                status = "there" if hits else "not-yet"
            elif len(hits) >= e.get("min", 1):
                status = "there"
            elif e.get("optional"):
                status = "optional"
            else:
                status = "missing"
            rows.append((e, status, hits))
        report.append((p["name"], rows))
    return report


MARK = {"there": "✓", "missing": "✗", "optional": "·", "not-yet": "·"}


def main(argv):
    args = list(argv)
    pdir = os.path.join(HERE, "patterns")
    if "--patterns" in args:
        i = args.index("--patterns")
        pdir = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1:
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        return 2
    root = os.path.abspath(args[0])
    if not os.path.isdir(root):
        print(f"check_aios: {root} is not a folder", file=sys.stderr)
        return 2
    try:
        patterns = load_patterns(pdir)
        report = check(root, patterns)
    except (OSError, ValueError, KeyError) as e:
        print(f"check_aios: the patterns in {pdir} cannot be read — {e}", file=sys.stderr)
        return 2
    if not report:
        print(f"check_aios: no pattern applies to {root}")
        return 2
    missing = 0
    print(root)
    for name, rows in report:
        print(f"\n{name} — {patterns[name].get('what', '')}")
        for e, status, hits in rows:
            note = ", ".join(hits) if hits else {"missing": "missing", "optional": "optional, absent",
                                                   "not-yet": "not expected yet"}.get(status, "")
            print(f"  {MARK[status]} {e['path']}{'/' if e.get('dir') else ''}  {note}  ({e.get('why', '')})")
            missing += status == "missing"
    print(f"\n{missing} required missing" if missing else "\nevery required file is there")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
