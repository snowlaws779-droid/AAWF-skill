"""Find the other end of a literal contract in an existing inventory.

A matching pair of operations is a clue. It does not establish the identity
of a runtime object or environment. Never load an import or follow a path.
"""
from collections import defaultdict
import re

QUOTED = re.compile(r"""(?P<q>['"\x60])(?P<key>[-A-Za-z_][\w.:-]{3,79})(?P=q)""")
OPERATION = re.compile(r"\b([A-Za-z_]\w{0,48})\s*\(\s*$")
CALLBACK = re.compile(r"\s*,\s*([a-zA-Z_$]\w{1,72})\s*[,)]")
DECL = re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function|def|const|let|var|fn|func)\s+"
                  r"([A-Za-z_$]\w{1,72})\b")
PAIRS = {"sender": "listener", "listener": "sender", "writer": "reader", "reader": "writer"}
EVENTS = {
    "emit": "sender", "dispatchEvent": "sender", "CustomEvent": "sender", "publish": "sender",
    "trigger": "sender", "postMessage": "sender", "addEventListener": "listener",
    "on": "listener", "subscribe": "listener", "once": "listener", "addListener": "listener",
}
OPERATIONS = {**EVENTS, "get": "reader", "getItem": "reader", "getAttribute": "reader",
              "getHeader": "reader", "getenv": "reader", "pop": "reader",
              "set": "writer", "setItem": "writer", "setAttribute": "writer",
              "setHeader": "writer", "putenv": "writer"}
MAX_PER_KEY = 12
MAX_KEYS = 96


def occurrences(line):
    if (len(line) > 1000 or not any(ch in line for ch in "'\"\x60")
            or line.lstrip().startswith(("#", "//", "/*", "*", "--"))):
        return
    for hit in QUOTED.finditer(line):
        before = line[max(0, hit.start()-90):hit.start()].rstrip()
        after = line[hit.end():hit.end()+100].lstrip()
        if before.endswith("\\"):
            continue
        kind = None
        if before.endswith("[") and after.startswith("]"):
            kind = "writer" if re.match(r"\]\s*=(?![=>])", after) else "reader"
        elif (not before or before.endswith(("{", ","))) and after.startswith(":"):
            kind = "writer"
        elif (op := OPERATION.search(before)):
            kind = OPERATIONS.get(op[1])
        if kind:
            callback = CALLBACK.match(after) if kind == "listener" else None
            yield hit["key"], kind, callback[1] if callback else None


def partners(sources, anchors, role):
    """Suppress common keys and same-direction matches. All indices are zero-based."""
    starts = defaultdict(list)
    for p, n, key, side in anchors:
        if len(starts) >= MAX_KEYS and key not in starts:
            continue
        if len(starts[key]) < MAX_PER_KEY:
            starts[key].append((p, n, side))
    if not starts:
        return
    found = defaultdict(list)
    for path, (_, lines) in sources.items():
        if role(path) != "code":
            continue
        for i, s in enumerate(lines):
            for key, kind, handler in occurrences(s):
                if key in starts and len(found[key]) <= MAX_PER_KEY:
                    found[key].append((path, i, kind, handler))
    ranked = []
    for key in starts:
        hits = found.get(key, ())
        if len(hits) > MAX_PER_KEY:
            continue
        for p, n, side in starts[key]:
            for path, i, kind, callback in hits:
                if p == path or PAIRS[side] != kind:
                    continue
                priority = (int(kind in ("reader", "writer")), len(hits), -int("_" in key or ":" in key))
                ranked.append((priority, p, n, path, i, kind, callback or ""))
    seen = set()
    for _, p, n, path, i, kind, callback in sorted(ranked):
        if (path, i) in seen:
            continue
        seen.add((path, i))
        yield p, n, path, i, kind, callback
        if len(seen) >= 8:
            break


def remove_leads(sources, path, first, old, new, role):
    retained = {(key, side) for s in new.split("\n") for key, side, _ in occurrences(s)}
    deleted = ((path, i, key, side) for i, s in enumerate(old.split("\n"), first)
               for key, side, _ in occurrences(s) if (key, side) not in retained)
    for _, _, other, i, kind, _ in partners(sources, deleted, role):
        yield other, i, kind


def collect(view, role, region, ceiling):
    """An event handler may be far from the line registering it."""
    starts = ((p, i, key, side) for p, indices in view.seen.items() if role(p) == "code"
              for i in sorted(indices) for key, side, _ in occurrences(view.sources[p][1][i]))
    result = []
    for p, n, other, i, kind, callback in partners(view.sources, starts, role):
        result.append([p, n+1, other, i+1, kind])
        if not view.add(other, region(other, i), ceiling):
            view.add(other, [i], ceiling)
        if callback:
            lines = view.sources[other][1]
            definitions = [j for j, s in enumerate(lines) if callback in s and len(s) <= 650
                           and (m := DECL.match(s)) and m[1] == callback]
            if len(definitions) == 1:
                j = definitions[0]
                view.add(other, region(other, j), ceiling)
    return result
