"""Rank implementation units and prose sections by their own vocabulary.

Pure functions over an already authorized inventory. Never resolve paths.
A match is a candidate, not an assertion of behavior or completeness.
"""
from collections import Counter
from heapq import nlargest
import math
import re

PYTHON = re.compile(r"^\s*(?:(?:async\s+)?def|class)\s+([^\W\d]\w*)")
FOREIGN = re.compile(
    r"^(\s*)(?:(?:(?:export|default|override|public|private|static|final|async|protected)\s+)*"
    r"(?:(?:function|fn|def|func)\s+(?:\([^()]{1,100}\)\s*)?|(?:const|let|var)\s+)?)"
    r"([a-zA-Z_$]\w{1,96})(?:<[^()]{1,100}>)?\s*(?:\(|=\s*(?:async\s+)?\()")
RESERVED = {"if", "else", "for", "while", "catch", "return", "do", "super", "import",
            "switch", "await", "class", "with", "case", "raise", "throw"}
HEADING = re.compile(r"^(?: {0,3}(?:#{1,6}|={1,6}|\*{1,5})\s+|(?:title|name):\s+| *<h[1-6][ >])(.+)", re.I)
WORD_PARTS = re.compile(r"(?<=\w)(?=\d)|(?<=\d)(?=[^\W\d])")
MAX_TEXT = 2_600_000
MAX_BLOCKS = 6500
LIGHT = frozenset("not no us chang project only all one new work out output keep content".split())


# Focus on values crossing file boundaries. These are textual candidates.
# There is no assumption that a lexical match proves dispatch or reachability.
SCRIPT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts")
ROUTINE = re.compile(
    r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\s+([a-zA-Z_$]\w{1,75})"
    r"|(?:(?:const|let|var)\s+)?([a-zA-Z_$]\w{1,75})(?:\s*:[^=;]{1,90})?\s*=\s*(?:async\s+)?\()")
TRANSFER = re.compile(r"^\s*return\s+(?:await\s+)?([a-zA-Z_$]\w{2,75})\s*\(([^()]{1,200})\)")
ASSIGN = re.compile(r"^\s*(?:(?:const|let|var)\s+)?([a-zA-Z_$]\w{0,75})\s*=\s*"
                    r"(?:await\s+)?([a-zA-Z_$]\w{2,75})\s*\(")
EXPOSE = re.compile(r"^\s*export\s+(?:const|let|var)\s+\w+[^=]{0,96}=\s*(?:/\*[^*]{1,36}\*/\s*)?"
                     r"(\w+)\.(\w+)\s*;?\s*$")


def connections(view, query, words, role, ceiling):
    """Join a selected return target to its caller, an input and the public binding."""
    visible = {p for p in view.seen if p.endswith(SCRIPT) and role(p) == "code"}
    if not visible or ceiling <= view.used:
        return
    definitions = {}
    returns, exports = [], {}
    for path, (_, lines) in view.sources.items():
        if not path.endswith(SCRIPT) or role(path) != "code":
            continue
        for i, s in enumerate(lines):
            if not (4 <= len(s) <= 500):
                continue
            fn = ROUTINE.match(s)
            if fn:
                name = fn[1] or fn[2]
                definitions[name] = (path, i) if name not in definitions else None
            elif len(returns) < 8000 and (ret := TRANSFER.match(s)):
                returns.append((path, i, ret[1], ret[2]))
            elif (public := EXPOSE.match(s)):
                exports[public[2]] = (path, i, public[1]) if public[2] not in exports else None
    pending = []
    for path, i, name, args in returns:
        target = definitions.get(name)
        if not target or target[0] == path or target[1] not in view.seen.get(target[0], ()):
            continue
        score = 4*int(path in visible) + len(query.intersection(words(name+" "+args)))
        pending.append((-score, path, i, args))
    for _, path, i, args in sorted(pending)[:3]:
        lines = view.sources[path][1]
        params = set(re.findall(r"\b[a-zA-Z_$]\w{0,75}\b", args))
        inputs = []
        keep = {i}
        routine = None
        first = i
        for j in range(i-1, max(-1, i-70), -1):
            s = lines[j]
            if len(s) > 500:
                continue
            fn = ROUTINE.match(s)
            if fn:
                routine = fn[1] or fn[2]
                keep.add(j)
                break
            assignment = ASSIGN.match(s)
            if assignment and assignment[1] in params:
                keep.add(j)
                first = j
                inputs.append(assignment[2])
        # Prefer the continuous executable slice. If it won't fit, retain
        # the original line numbers around the values passed to the callee.
        section = {k for k in range(max(0, first-1), i+1)
                   if not lines[k].lstrip().startswith(("//", "*", "/*"))}
        if len(section) > 26 or not view.add(path, section | keep, ceiling):
            view.add(path, keep, ceiling)
        if routine and exports.get(routine):
            other, n, instance = exports[routine]
            source = view.sources[other][1]
            pattern = re.compile(r"^\s*(?:export\s+)?(?:const|let|var)\s+" + re.escape(instance) + r"\s*=")
            bindings = [k for k in range(max(0, n-55), n) if pattern.match(source[k])]
            view.add(other, [n] + bindings[-1:], ceiling)
        # Arrow functions often forward to a factory on the next line. Keep
        # a short initializer with its input fields instead of its name alone.
        seen = set()
        for depth in range(2):
            more = []
            for name in inputs[:5]:
                location = definitions.get(name)
                if not location or location in seen:
                    continue
                seen.add(location)
                other, n = location
                data = view.sources[other][1]
                end = n
                for k in range(n+1, min(n+21, len(data))):
                    row = data[k].strip()
                    if not row or len(row) > 500 or ROUTINE.match(data[k]):
                        break
                    end = k
                    if row in ("}", "};", "})", "});") or row.endswith(";"):
                        break
                if end-n <= 17:
                    view.add(other, range(n, end+1), ceiling)
                if not depth:
                    for s in data[n:min(n+4, end+1)]:
                        more.extend(re.findall(r"\b([a-zA-Z_$]\w{2,75})\s*\(", s))
            inputs = more


def boundaries(lines, kind, python):
    markers = []
    for i, line in enumerate(lines):
        if not line.strip() or len(line) > 1200:
            continue
        if kind == "text":
            m = HEADING.match(line)
        elif python:
            m = PYTHON.match(line)
        else:
            m = FOREIGN.match(line)
            if m and (m[2] in RESERVED or (not line.rstrip().endswith(("{", "(", "=>", ":"))
                                         and not re.search(r"\b(?:function|def|fn|func)\s", line)
                                         and "=>" not in line)):
                continue
        if m:
            markers.append((i, m[2 if not python and kind == "code" else 1]))
    for k, (start, name) in enumerate(markers):
        end = markers[k+1][0] if k+1 < len(markers) else len(lines)
        yield start, end, name


def rank_units(sources, preferred, ranked, sequence, pairs, words, role):
    """Use the problem statement, ordered phrases and local term rarity.

    No file-wide popularity boost. A second source of candidates can find a
    small utility next to thousands of occurrences of a common setting.
    """
    order = dict.fromkeys([p for _, p, _, _ in ranked[:96]] + list(sources))
    vocabulary = set(sequence) - LIGHT
    early = set(sequence[:20])
    # A noun may name the action in a docstring. Use this alternate only
    # for retrieval. Never apply stemming to paths or text shown as evidence.
    aliases = {w[:-2]:w for w in sorted(vocabulary) if len(w) >= 7 and w.endswith(("er", "or"))}
    def tokens_of(text):
        for w in words(text):
            yield w
            if w in aliases:
                yield aliases[w]
    frequency = Counter()
    unit_rows = []
    characters_left = MAX_TEXT
    considered = 0
    for path in order:
        if role(path) != preferred or path.lower().endswith((".pyi", ".d.ts")):
            continue
        lines = sources[path][1]
        python = path.lower().endswith(".py")
        characters_left -= sum(len(s)+1 for s in lines)
        if characters_left < 0 or considered >= MAX_BLOCKS:
            break
        for start, stop, name in boundaries(lines, preferred, python):
            if considered >= MAX_BLOCKS:
                break
            considered += 1
            end = min(stop, start+100)
            names = list(words(WORD_PARTS.sub(" ", name)))
            title = vocabulary.intersection(names)
            head = tuple(tokens_of("\n".join(lines[start:min(end, start+10)])[:2400]))
            tokens = head + tuple(tokens_of("\n".join(lines[start+10:end])[:5000]))
            matched = vocabulary.intersection(tokens) | title
            if not matched:
                continue
            frequency.update(matched)
            if len(matched) < 2:
                continue
            phrases = pairs.intersection(zip(tokens, tokens[1:]))
            name_pairs = pairs.intersection(zip(names, names[1:]))
            row = (path, start, stop, matched, title, matched.intersection(head),
                   len(phrases), len(name_pairs))
            unit_rows.append(row)
    if not unit_rows:
        return
    weights = {w: 1 + math.log1p(len(unit_rows)/f) for w, f in frequency.items()}
    def score(ws):
        return math.fsum(weights[w] * (1.6 if w in early else 1) for w in ws)
    def candidates():
        for path, start, end, matched, title, head, phrases, name_pairs in unit_rows:
            value = score(matched) + .68*score(head) + 1.25*score(title)
            value *= (1 + min(.85, phrases*.18 + name_pairs*.45))
            value /= (1 + min(end-start, 150)/170)**.55
            yield value, path, start, end, matched
    yield from nlargest(24, candidates(), key=lambda x: x[0])


# Approximate common implementation spellings. Never use aliases for exact
# name resolution, path selection, or the evidence presented to the caller.
ALIASES = {
    "argument": "arg", "argu": "arg", "befor": "pre", "after": "post",
    "automatic": "auto", "finalizer": "finaliz", "mutat": "modifi",
    "modify": "modifi", "modifi": "modify", "traversal": "travers",
    "activ": "activat", "throw": "error", "length": "len", "start": "init",
}
NOISE = LIGHT | frozenset("re let actual get name thing exampl does valu question "
                           "writ call task may very standard without set whil but "
                           "still ordinary some after befor return".split())
CONTROL = re.compile(r"\b(?:if|else|return|case|unless|raise|except|throw|try|while|for|defer|finally|break|catch)\b")
STEP = re.compile(r"^\s*(?:if|return|case|for|try|defer|catch|throw|continue|break)\b")
FIELD = re.compile(r"\b\w+\s*(?:[!=]==?|:|=>|\+=|\|=|\?\?)")


def spellings(tokens):
    expanded = set(tokens)
    expanded.update(ALIASES[w] for w in tokens if w in ALIASES)
    return expanded - NOISE


def flow(sources, parts, words, role):
    """Find a cluster of executable decisions spanning different clauses.

    This second pass is independent of the top textual hits. For example,
    code checking a series of preconditions connects a number of individually
    popular declarations. A whole routine can therefore beat its helpers.
    """
    parts = [p for part in parts if len(p := spellings(part)) >= 2]
    if len(parts) < 3:
        return
    vocabulary = set().union(*parts)
    frequency = Counter()
    total = 0
    candidates = []
    window = 112
    for path, (_, lines) in sources.items():
        if (role(path) != "code" or path.lower().endswith((".py", ".pyi", ".d.ts"))
                or len(lines) < 20):
            continue
        rows = []
        for i, raw in enumerate(lines):
            text = raw.strip()
            if (not 2 <= len(text) <= 520 or
                    text.startswith(("//", "/*", "#", "*", '"', "'", "import ", "from "))):
                continue
            total += 1
            hits = vocabulary.intersection(spellings(set(words(text))))
            if hits:
                frequency.update(hits)
                weight = 10 if CONTROL.search(text) else 6 if FIELD.search(text) else 3
                rows.append((i, hits, weight))
        if len(rows) < 4:
            continue
        pos = stop = 0
        counts = Counter()
        for start in range(0, len(lines), window//10):
            while pos < len(rows) and rows[pos][0] < start:
                for w in rows[pos][1]:
                    counts[w] -= rows[pos][2]
                    if not counts[w]:
                        del counts[w]
                pos += 1
            while stop < len(rows) and rows[stop][0] < start + window:
                for w in rows[stop][1]:
                    counts[w] += rows[stop][2]
                stop += 1
            if len(counts) >= 5 and stop-pos >= 5:
                candidates.append((path, start, counts.copy()))
            if stop == len(rows):
                break
    weights = {w: min(6, math.log1p(total/n)) for w, n in frequency.items()}
    best = None
    for path, start, counts in candidates:
        value = {w: weights[w]*(.3 + min(1.3, (n/10)**.6)) for w, n in counts.items()}
        coverage = [math.fsum(value.get(w, 0) for w in part) for part in parts]
        independent = sum(m >= 8 for m in coverage)
        if independent < 3:
            continue
        score = math.fsum(value.values()) * (1+.11*independent) + math.fsum(min(16, m) for m in coverage)
        if best is None or score > best[0]:
            best = score, path, start, start+window
    if best:
        _, path, start, stop = best
        region = sources[path][1][start:stop]
        # A whole block consumes almost half the budget. Only reserve it for
        # dense sequences of decisions. Keep distributed evidence for a loose
        # collection of matching names (including examples in comments).
        if sum(bool(STEP.match(line)) for line in region)*6 >= len(region):
            return best
