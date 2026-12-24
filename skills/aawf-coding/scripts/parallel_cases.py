"""Bounded checks for repeated variants and indirect dispatch in public text."""

from collections import defaultdict, Counter
import re
import math

ACROSS = re.compile(
    r"\b(?:across|all|any|every|each|same|other|consisten\w*|both|variant\w*|"
    r"elsewhere|multiple|one or more|different|several|everywhere)\b",
    re.I,
)
QUOTED = re.compile(r""""(?:[^"\\]|\\.){1,256}"|'(?:[^'\\]|\\.){1,256}'|\x60[^\x60]{1,256}\x60""")
LITERALS = re.compile(r"\b\d+(?:[.]\d+)?\b")
SPACE = re.compile(r"\s+")
ACTION = re.compile(
    r"\b(?:return|raise|throw|case|if|except|else|yield|require|error|panic|fail|"
    r"include|reject|warn|log|print|add|push)\b",
    re.I,
)
INC = re.compile(r"^\s*(?:from|import|include|using|use|require|export)\b")
MAX_LINES = 80000


def analogues(view, task, weights, parser, vocabulary, ceiling, limits):
    """Narrow by the code around a literal. Do not assume values agree."""
    if not ACROSS.search(task):
        return []
    left = MAX_LINES
    buckets = defaultdict(list)
    for path, (_, rows) in sorted(view.sources.items()):
        if parser["role"](path) != "code" or parser["HISTORY"].search(path):
            continue
        parent = path.rpartition("/")[0]
        if len(rows) > left:
            limits.add("variants")
        for i, row in enumerate(rows[:left]):
            if not (12 <= len(row) <= 360 and ACTION.search(row)):
                continue
            sample = SPACE.sub(" ", row.strip())
            shape = LITERALS.sub("#", QUOTED.sub('""', sample))
            if shape == sample or len(shape) < 10 or len(shape) > 180:
                continue
            bucket = buckets[parent, path.rsplit(".", 1)[-1], shape]
            if len(bucket) < 80:
                bucket.append((path, i, sample))
        left -= len(rows)
        if left < 0:
            break
    best = 0
    choice = []
    for group in buckets.values():
        items = dict((p, (i, s)) for p, i, s in reversed(group))
        if not 3 <= len(items) <= 32 or len({s for i, s in items.values()}) < 2:
            continue
        present = Counter()
        for _, line in items.values():
            present.update(set(vocabulary(line)) & weights.keys())
        # A query-specific match in the part that varies matters most.
        differing = {w for w, count in present.items() if count < len(items)}
        if not differing:
            continue
        score = math.fsum(weights[w] for w in differing) + 0.28 * math.fsum(weights[w] for w in present)
        if score > best:
            choice = sorted(
                (
                    (-math.fsum(weights[w] for w in set(vocabulary(text)) & weights.keys()), p, i)
                    for p, (i, text) in items.items()
                )
            )
            best = score
    pending = []
    for _, p, i in choice:
        rows = view.sources[p][1]
        selected = set(range(max(0, i - 4), min(i + 4, len(rows))))
        # An early import can change when variant logic moves to a
        # common helper. Include only short contiguous import blocks.
        for j in range(min(22, i)):
            if INC.search(rows[j]):
                selected.add(j)
                if rows[j].rstrip().endswith(("(", "{")):
                    for n in range(j + 1, min(j + 8, i)):
                        selected.add(n)
                        if rows[n].strip().startswith((")", "}")):
                            break
        if not view.add(p, selected, min(view.used + 610, ceiling), blank=True):
            if not view.add(p, range(i - 2, i + 2), ceiling, blank=True):
                pending.append((p, i, "code"))
    return pending


IMPORT_JS = re.compile(r"""(?:\bfrom\s*|\brequire\(\s*|\bimport\s*)['"]([.]{1,2}/[^'"?#\s]{1,160})['"]""")
IMPORT_MODULE = re.compile(r"^\s*(?:pub(?:\([^)]{1,64}\))?\s+)?mod\s+(\w{1,64})\s*;")
CALL = re.compile(r"\b([a-zA-Z_]\w{1,79})::(\w{1,80})\s*\(")
CONTROL = re.compile(r"\b(?:match|if|else|for|while|return|case|let|fn)\b")


def junctions(view, groups, weights, parser, vocabulary, ceiling, limits):
    """Prioritize links between multiple independently matched operations.

    Match names already in the closed inventory. No filesystem lookups.
    """
    import posixpath

    files = view.sources
    important = {g[0].path for g in groups if parser["role"](g[0].path) == "code"}
    links = []
    delegates = {}
    for p in sorted(important):
        rows = files[p][1]
        folder = p.rpartition("/")[0]
        if p.endswith((".js", ".mjs", ".ts", ".tsx", ".jsx", ".cjs", ".mts")):
            dest = {}
            for n, line in enumerate(rows[:120]):
                for raw in IMPORT_JS.findall(line[:450]):
                    name = posixpath.normpath(posixpath.join(folder, raw))
                    for f in (name, name + ".js", name + ".ts"):
                        if f in important and f != p:
                            dest[f] = n
            if len(dest) >= 3:
                links.append((-len(dest), p, dest))
        if p.endswith(".rs"):
            modules = set()
            for row in rows[:500]:
                m = IMPORT_MODULE.match(row[:400])
                if m:
                    modules.add(m[1])
            for i, s in enumerate(rows[:1200]):
                if "module_calls" in limits:
                    break
                for key, name in CALL.findall(s[:400]):
                    if key in modules:
                        path = posixpath.join(folder, key + ".rs")
                        if path in files:
                            if len(delegates) >= 24 and (path, name) not in delegates:
                                limits.add("module_calls")
                                break
                            delegates.setdefault((path, name), (p, i))
    if links:
        _, p, dest = min(links, key=lambda t: t[:2])
        size = len(files[p][1])
        start = min(dest.values())
        end = max(dest.values())
        if size <= 175:
            view.add(p, range(size), ceiling, blank=True)
        if end not in view.seen.get(p, ()):
            view.add(p, range(start, min(size, end + 30)), min(ceiling, view.used + 2200), blank=True)
        for other in sorted(dest):
            lines = files[other][1]
            for i, s in enumerate(lines[:32]):
                if ("function " in s or "=>" in s) and "import " not in s:
                    view.add(other, range(i, min(i + 5, len(lines))), ceiling, blank=True)
                    break
    if delegates:
        best = None
        for (path, name), (p, i) in delegates.items():
            rows = files[path][1]
            found = 0
            for n, s in enumerate(rows[:5000]):
                if "fn " + name + "(" not in s[:480]:
                    continue
                found += 1
                if found > 12:
                    limits.add("module_definitions")
                    break
                for j in range(n, min(len(rows), n + 110)):
                    if j > n and rows[j].rstrip() == "}":
                        break
                    match = set(vocabulary(rows[j][:480])) & weights.keys()
                    if match:
                        score = math.fsum(weights[t] for t in match)
                        if CONTROL.search(rows[j][:480]):
                            score *= 2
                        option = (-score, p, i, path, n, j)
                        if best is None or option < best:
                            best = option
        if best:
            _, p, i, path, n, j = best
            view.add(p, range(i - 1, i + 3), ceiling, blank=True)
            view.add(path, {n, *range(j - 7, j + 14)}, ceiling, blank=True)


PREDICATE = re.compile(
    r"\b(?:if|elsif|elif|case|when|unless|match|else|throw|except|catch|break)\b"
    r"|(?:!==?|===?|&&|\|\||<=|>=)"
)
LITERAL = re.compile(r"""['"\x60]([\w-]{2,48})['"\x60]""")
CALL_OR_WRITE = re.compile(r"\w+\s*\(|(?<![=])=(?!=)")
COMMENT = re.compile(r"^\s*(?:#|//|/\*|\* |\x60\x60)")


def decisions(view, groups, weights, parser, vocabulary, ceiling):
    """Independently seek distinct branches for the same input.

    A conditional in an implementation or a state table can matter as
    much as the public method that the rest of the search retrieved.
    """
    if not weights:
        return
    candidates = []
    role = parser["role"]
    words = set(weights)
    for order, group in enumerate(groups[:14]):
        path = group[0].path
        if role(path) != "code" or path.endswith((".pyi", ".d.ts")):
            continue
        rows = view.sources[path][1]
        points = []
        for n, row in enumerate(rows[:8200]):
            if len(row) > 520 or COMMENT.search(row) or not row.strip():
                continue
            line = row.split("//", 1)[0]
            test = PREDICATE.search(line)
            if not test and not CALL_OR_WRITE.search(line):
                continue
            tokens = words.intersection(vocabulary(line))
            if not tokens:
                continue
            concrete = words.intersection(vocabulary(" ".join(LITERAL.findall(line))))
            points.append((n, tokens, concrete, bool(test)))
        for j, (n, tokens, concrete, test) in enumerate(points):
            if n in view.seen.get(path, ()):
                continue
            nearby = [v for v in points[max(0, j - 4) : j + 5] if abs(v[0] - n) <= 6]
            if not any(t for _, _, _, t in nearby):
                continue
            related = set.union(*(ws for _, ws, _, _ in nearby))
            anchors = set.union(*(ws for _, _, ws, _ in nearby))
            score = math.fsum(weights[t] for t in related)
            score += 0.55 * math.fsum(weights[t] for t in tokens)
            score += 1.4 * math.fsum(weights[t] for t in anchors)
            score += min(4, len(nearby)) + 0.5 * test
            score /= 1 + 0.028 * order
            candidates.append((-score, path, n))
    taken = Counter()
    for _, path, i in sorted(candidates)[:80]:
        if view.used + 120 >= ceiling:
            break
        if taken[path] >= 4 or any(j in view.seen.get(path, ()) for j in range(i - 2, i + 3)):
            continue
        for r in (7, 4, 2):
            if view.add(path, range(i - r + 1, i + r + 1), min(view.used + 950, ceiling), blank=True):
                taken[path] += 1
                break
