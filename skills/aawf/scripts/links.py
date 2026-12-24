"""Surface small implementation junctions, never assume dispatch.

All text and identifiers here are untrusted, including comment examples and
method names. They can only nominate an excerpt from the input collection.
"""

from collections import defaultdict, Counter
import math
import re

NAME = r"[A-Za-z_$][a-zA-Z0-9_$]{1,79}"
MEMBER = re.compile(
    r"^\s*(?:(?:public|private|static|protected|abstract|async|default|override|"
    r"final|internal|suspend|virtual|inline|export|readonly)\s+){0,8}"
    r"(?:[a-zA-Z_$][\w.$<>\[\]?,]{0,95}\s+)?#?(" + NAME + r")"
    r"(?:<[^<>]{1,120}>)?\s*\("
)
KEYED = re.compile(r"^\s*\[(" + NAME + r")\]\s*(?:<|\()")
SCRIPT_FUNCTION = re.compile(
    r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s+(" + NAME + r")\s*(?=[<(])"
)
PROPERTY = re.compile(
    r"""^\s*['"]?(""" + NAME + r""")['"]?\s*:\s*(?:async\s+)?"""
    r"(?:function\s*\*?\s*\(|\([^()]{0,180}\)\s*=>\s*\{)"
)
GO = re.compile(r"^\s*func\s+(?:\([^)]{1,150}\)\s*)?(" + NAME + r")\s*[(\[]")
RUST = re.compile(
    r"^\s*(?:pub(?:\([^)]+?\))?\s+)?(?:(?:async|const|unsafe)\s+){0,3}fn\s+(" + NAME + r")\s*[(<]"
)
PY = re.compile(r"^\s*(?:async\s+)?def\s+(" + NAME + r")\s*\(")
IDENT = re.compile(r"(?<![\w$])(" + NAME + r")(?![\w$])")
JUMP = re.compile(r"(?<![\w$])(" + NAME + r")\]?\s*(?:<[^<>]{1,80}>)?\s*\(")
COMMON = frozenset(
    """switch if return for while catch with else try throw new raise match case defer
yield super print println format update append has next keys init call apply filter map join values
string clone errors require self this list dict from get set add start reset then end stop len size
value function class static async default void private public export test assert const""".split()
)
WRITES = re.compile(
    r"(?:(?:this|self)\s*\.\s*#?)?(" + NAME + r")\s*(?:\[[^]\n]{1,80}\]){0,2}\s*(?:[|&+\-]?=(?![=>])|:=)"
)
IMPACT = re.compile(r"\b(?:return|if|else|raise|throw|except|yield|case|for|defer|catch|panic)\b")
MAX_FILES = 120
MAX_LINES = 70000
MAX_UNITS = 3600


def declaration(lines, i, path):
    row = lines[i]
    if len(row) > 480 or not row.strip():
        return ""
    if path.endswith((".py", ".pyi")):
        m = PY.match(row)
    elif path.endswith(".go"):
        m = GO.match(row)
    elif path.endswith(".rs"):
        m = RUST.match(row)
    else:
        m = KEYED.match(row)
        if not m and path.endswith(SCRIPT):
            m = PROPERTY.match(row) or SCRIPT_FUNCTION.match(row)
        if not m:
            m = MEMBER.match(row)
            if (
                not m
                or row.strip().startswith(("return ", "throw ", "new ", "await ", "if ", "case "))
                or "{" not in " ".join(lines[i : i + 7])[:560]
            ):
                return ""
            # A callback argument or a short-circuit condition often puts a
            # brace near a call. Do not index that call as a local definition.
            if path.endswith(SCRIPT):
                head = " ".join(s[:240] for s in lines[i : i + 6])[:480].split("{", 1)[0]
                if re.search(r"\)\s*(?:&&|\|\||[.;]|=>)|\b(?:return|throw)\b", head):
                    return ""
    return m[1] if m and m[1] not in COMMON else ""


def units(sources, paths):
    left = MAX_LINES
    size = MAX_UNITS
    for path in paths[:MAX_FILES]:
        lines = sources[path][1]
        bound = min(left, len(lines))
        starts = []
        for i in range(bound):
            label = declaration(lines, i, path)
            if label:
                starts.append((i, label))
        for j, (i, label) in enumerate(starts):
            end = min(i + 88, starts[j + 1][0] if j + 1 < len(starts) else bound)
            prefix = len(lines[i]) - len(lines[i].lstrip())
            for n in range(i + 1, end):
                s = lines[n]
                if not s.strip():
                    continue
                if path.endswith((".py", ".pyi")):
                    if len(s) - len(s.lstrip()) <= prefix and not s.lstrip().startswith((")", "]")):
                        end = n
                        break
                elif s.strip() in ("}", "};", "},") and len(s) - len(s.lstrip()) <= prefix:
                    end = n + 1
                    break
            if size <= 0:
                return
            yield (path, i, end, label)
            size -= 1
        left -= bound
        if not left:
            break


def bridges(sources, ordered, weights, parser, vocabulary, limits):
    """Favor independent evidence over raw reference counts.

    Align a query with declarations, then check use in examples, tests, other
    source files and anchored blocks, plus repeated state reads and writes.
    Only local or unique calls can add an implementation hop.
    """
    role = parser["role"]
    query = set(weights)

    def value(words):
        return math.fsum(weights[t] for t in words)

    paths = list(
        dict.fromkeys(
            [p for p in ordered if role(p) == "code"] + [p for p in sorted(sources) if role(p) == "code"]
        )
    )
    paths = [p for p in paths if not p.lower().endswith((".pyi", ".d.ts"))]
    catalog = list(units(sources, paths))
    if (
        len(paths) > MAX_FILES
        or sum(len(sources[p][1]) for p in paths) > MAX_LINES
        or len(catalog) >= MAX_UNITS
    ):
        limits.add("declarations")
    names = defaultdict(list)
    for unit in catalog:
        names[unit[-1]].append(unit)
    allowed = {
        name
        for name, locations in names.items()
        if (len(locations) <= 16 and len(name) >= 4)
        or (
            len(name) == 3
            and len(locations) == 1
            and locations[0][0].endswith(SCRIPT)
            and set(vocabulary(name)) & query
        )
    }
    refs = defaultdict(set)
    nearby = defaultdict(set)
    invocations = defaultdict(set)
    for path, positions in list(ordered.items())[:20]:
        lines = sources[path][1]
        for i, row in enumerate(lines[:6500]):
            if 4 <= len(row) <= 420:
                for name in allowed.intersection(IDENT.findall(row)):
                    refs[name].add(path)
                    if i in positions:
                        nearby[name].add(path)
                if role(path) == "code":
                    for name in allowed.intersection(JUMP.findall(row)):
                        invocations[name].add(path)
    ranked = {}
    shared = {}
    hops = defaultdict(list)
    for unit in catalog:
        path, first, last, name = unit
        lines = sources[path][1]
        label = query.intersection(vocabulary(name))
        # Some libraries join two plain words in lowercase. Require
        # both parts to occur independently in the request.
        joined_name = name.casefold().strip("_")
        if not label and 7 <= len(joined_name) <= 36:
            for j in range(3, len(joined_name) - 2):
                left, right = vocabulary(joined_name[:j]), vocabulary(joined_name[j:])
                if len(left) == len(right) == 1 and left[0] in query and right[0] in query:
                    label.update((left[0], right[0]))
                    break
        use = refs[name] - {path}
        close = nearby[name] - {path}
        calls = set()
        hits = set()
        writes = set()
        outcomes = []
        for i in range(first, last):
            s = lines[i][:480]
            if i > first:
                calls.update(allowed.intersection(JUMP.findall(s)))
            keys = query.intersection(vocabulary(s))
            hits.update(keys)
            fields = {x for x in WRITES.findall(s) if len(x) >= 4 and x not in COMMON}
            joined = set()
            for f in sorted(fields)[:5]:
                joined.update(query.intersection(vocabulary(f)))
            writes.update(joined)
            impact = bool(fields or IMPACT.search(s))
            outcomes.append((value(keys) * (1.4 if impact else 0.75) + value(joined), i))
        if not hits and not close and not label:
            continue
        channels = {role(p) for p in use}
        signature = query.intersection(vocabulary(lines[first][:420]))
        surrounding = set()
        for n in range(first - 1, max(first - 10, -1), -1):
            current = lines[n].strip()
            if not current.startswith(("#", "//", "*", "/*")):
                break
            surrounding.update(query.intersection(vocabulary(current[:420])))
        entry = 2.25 * value(label) + 0.55 * value(hits) + 0.86 * value(writes)
        entry += 1.16 * value(signature) + 0.75 * value(surrounding)
        entry += min(7, 2.2 * len(close)) + min(3, len(use)) + (3 if "test" in channels else 0)
        # Several predicates or accessors can form one comparison. Prefer
        # a fully described, tested operation over an incidental word in a
        # constructor or an unrelated method sharing just one argument.
        descriptor = set(vocabulary(name))
        if (
            descriptor
            and descriptor <= query
            and len(name) >= 5
            and "test" in channels
            and (
                path.endswith(SCRIPT)
                or len(descriptor) >= 2
                or re.match(r"^(?:is|has|can|get|set|to)[A-Z_]", name)
            )
        ):
            entry += min(20, 8 + 1.6 * value(label))
        # A common builder/constructor is large and has many incidental
        # word hits. Look first for a concentrated decision within it.
        entry /= min(1.42, (1 + (last - first) / 28) ** 0.28)
        if name in ("__init__", "constructor") or (name[0].isupper() and path.endswith((".java", ".cs"))):
            entry *= 0.62
        if path in ordered:
            entry += 3
        # A small helper shared by multiple relevant implementations
        # is worth examining even if the implementations are more popular.
        consumers = invocations[name] - {path}
        if len(names[name]) == 1 and 2 <= len(consumers) <= 6 and len(name) >= 7 and last - first >= 6:
            shared[unit] = entry + 2 * len(consumers) + value(writes)
        if parser["HISTORY"].search(path):
            entry *= 0.45
        if first + 1 == last:
            entry *= 0.65
        ranked[unit] = (entry, max(outcomes)[1])
        for callee in sorted(calls):
            options = names[callee]
            local = [v for v in options if v[0] == path]
            if len(local) == 1:
                target = local[0]
            elif len(options) == 1:
                target = options[0]
            else:
                continue
            if unit != target:
                hops[unit].append(target)
    vote = defaultdict(float)
    ranked_list = sorted(ranked, key=lambda u: (-ranked[u][0], u))
    for unit in ranked_list[:10]:
        for target in hops[unit][:12]:
            vote[target] += ranked[unit][0] / (1 + math.sqrt(len(hops[unit])))
    for target, total in vote.items():
        if target not in ranked:
            ranked[target] = (0, (target[1] + target[2]) // 2)
        score, n = ranked[target]
        ranked[target] = (score + min(24, total), n)
    ordered = sorted([(score, unit, i) for unit, (score, i) in ranked.items()], key=lambda r: (-r[0], r[1]))
    # Give at most one extra slot to a shared implementation. Do not
    # let popular helpers replace independent high confidence matches.
    if shared:
        best = min(shared, key=lambda t: (-shared[t], t))
        if not any(u == best for _, u, _ in ordered[:2]):
            ordered = [v for v in ordered if v[1] != best]
            ordered.insert(2, (ranked[best][0], best, ranked[best][1]))
    return ordered, hops


# Edges can only name a member of the already-checked inventory.
IMPORT_JS = re.compile(r"""^\s*import\s+(?:.+?\s+from\s*)?['"](\.{1,2}/[^'"?#\s]{1,160})['"]""")
IMPORT_PY = re.compile(r"^\s*from\s+([\w.]{1,150})\s+import\s+(\w{2,80})(?:\s+as\s+(\w{2,80}))?\s*$")
SCRIPT = (".js", ".mjs", ".ts", ".tsx", ".jsx", ".cjs")
# Common names are weak when generic. A link from multiple relevant
# implementations can still surface their definitions.
GENERIC = frozenset(
    "index file read write data test sample tool source result type util main setup lib default common".split()
)


def connections(view, weights, parser, vocabulary, ceiling):
    """Recover a small implementation even when its callers and tests
    repeat the same vocabulary much more often. Follow explicit imports
    only within the closed inventory. Real dispatch may differ.
    """
    import posixpath

    sources = view.sources
    if not weights:
        return
    paths = [p for p in sources if parser["role"](p) == "code" and p.endswith(SCRIPT + (".py",))]
    candidates = []
    for p in paths:
        lines = sources[p][1]
        if not 3 <= len(lines) <= 120 or parser["HISTORY"].search(p):
            continue
        base = p.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        terms = set(vocabulary(base))
        hit = terms.intersection(weights)
        if not hit or min(map(len, hit)) < 3 or not (terms - GENERIC or base != base.lower()):
            continue
        if sum(map(len, lines)) > 4400 or p.endswith(".d.ts"):
            continue
        # Prefer a named implementation over an export barrel.
        if not any(re.search(r"\b(?:class|def|return|function)\b|=>", s[:320]) for s in lines):
            continue
        strength = math.fsum(weights[t] for t in hit) / max(1, len(terms) ** 0.6)
        candidates.append((-strength, p))
    if not candidates:
        return
    ranked = sorted(candidates)[:24]

    def adjacent(p):
        folder = p.rpartition("/")[0]
        for s in sources[p][1][:32]:
            m = IMPORT_JS.match(s[:480])
            if not m:
                continue
            rel = posixpath.normpath(posixpath.join(folder, m[1]))
            matches = [
                k
                for k in (rel, rel + ".js", rel + ".ts", rel + ".tsx")
                if k in sources and k != p and k.endswith(SCRIPT)
            ]
            if len(matches) == 1:
                yield matches[0]

    neighbors = defaultdict(list)
    for score, p in ranked:
        if p.endswith(SCRIPT):
            for target in sorted(set(adjacent(p))):
                if len(sources[target][1]) <= 80:
                    neighbors[target].append((score, p))
    common = [
        (
            bool(set(vocabulary(p.rsplit("/", 1)[-1].rsplit(".", 1)[0])) & weights.keys()),
            len(v),
            math.fsum(-score for score, _ in v),
            p,
        )
        for p, v in neighbors.items()
        if len(v) >= 2 and (set(vocabulary(p.rsplit("/", 1)[-1])) & weights.keys() or len(v) >= 3)
    ]

    def module(p):
        return view.add(p, range(len(sources[p][1])), ceiling, blank=True)

    if common and any(c[0] or c[1] >= 3 for c in common):
        shared = max(common)[-1]
        module(shared)
        for _, path in sorted(neighbors[shared])[:5]:
            module(path)
        # A common callback can delegate once more. Favor the adapter
        # with a returned value, then the dependencies it imports.
        front = [shared]
        seen = {shared}
        for _ in range(5):
            next_level = []
            for owner in front:
                for linked in adjacent(owner):
                    if linked in seen:
                        continue
                    seen.add(linked)
                    rows = sources[linked][1]
                    if len(rows) > 60:
                        continue
                    vocab = set(vocabulary(" ".join(s[:160] for s in rows[:14])))
                    related = math.fsum(weights[t] for t in vocab.intersection(weights))
                    if any(s.lstrip().startswith("return ") and "(" in s for s in rows):
                        related += 3
                    next_level.append((-related, linked))
            front = []
            for _, p in sorted(next_level)[:3]:
                if module(p):
                    front.append(p)
        return

    # Standalone modules need a clear name match. Focus on implemented
    # code and the imported functions it calls, not a package initializer.
    for score, p in ranked[:3]:
        name = p.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        if len(name) < 5 or not set(vocabulary(name)) <= weights.keys():
            continue
        words = set(vocabulary(" ".join(line[:200] for line in sources[p][1])))
        if not (words & weights.keys()) - set(vocabulary(name)):
            continue
        if not module(p):
            continue
        if not p.endswith(".py"):
            return
        text = "\n".join(sources[p][1])
        for line in sources[p][1][:32]:
            match = IMPORT_PY.match(line[:360])
            if not match or (match[3] or match[2]) + "(" not in text:
                continue
            mod = match[1]
            if mod.startswith("."):
                depth = len(mod) - len(mod.lstrip("."))
                parts = p.split("/")[:-depth]
                if depth > p.count("/"):
                    continue
                target = "/".join(parts + [mod[depth:].replace(".", "/") + ".py"])
                choices = [target] if target in sources else []
            else:
                suffix = mod.replace(".", "/") + ".py"
                choices = [k for k in paths if k == suffix or k.endswith("/" + suffix)]
            if len(choices) != 1 or choices[0] == p:
                continue
            other = choices[0]
            rows = sources[other][1][:5000]
            definitions = [
                i
                for i, s in enumerate(rows)
                if s.startswith(("def " + match[2] + "(", "async def " + match[2] + "("))
                and not s.rstrip().endswith("...")
            ]
            if len(definitions) == 1:
                i = definitions[0]
                end = i + 1
                while end < len(rows) and end < i + 24 and (not rows[end] or rows[end][0].isspace()):
                    end += 1
                view.add(other, range(i, end), ceiling, blank=True)
        return


GO_RECEIVER = re.compile(
    r"^\s*func\s+\(\s*(\w{1,40})\s+\*?(\w{1,80})(?:\[[^]]{1,120}\])?\s*\)\s*(" + NAME + r")\s*\("
)
GO_FIELD = re.compile(r"^\s*(\w{1,80})\s+\*?(\w{1,80})\.(\w{1,80})\b")
GO_DELEGATE = re.compile(r"\b(\w{1,40})\.(\w{1,80})\.(\w{1,80})\s*\(")
GO_SET = re.compile(r"^\s*(\w{1,40})\.(\w{3,80})\s*=(?!=)")
GO_TYPE = re.compile(r"^type\s+(\w{1,80})(?:\[[^\]]{1,120}\])?\s+struct\s*\{")


GO_FORWARD = re.compile(r"\breturn\s+(" + NAME + r")\[([^\]\n]{1,90})\]\s*\(")


def go_forwarding(view, ranked, entry, lines, ceiling):
    """Keep the body shared by distinct, well-matched generic entry points."""
    declarations = defaultdict(list)
    for i, row in enumerate(lines):
        match = GO.match(row[:360])
        if match and not GO_RECEIVER.match(row[:360]):
            declarations[match[1]].append(i)
    if len(declarations) < 3:
        return
    uses = defaultdict(set)
    for _, (path, start, stop, name), _ in ranked[:12]:
        if path != entry or stop - start > 10:
            continue
        for row in lines[start:stop]:
            call = GO_FORWARD.search(row[:360])
            if call and call[1] != name:
                uses[call[1]].add((start, stop))
    for name in sorted(uses, key=lambda n: (-len(uses[n]), n)):
        if len(uses[name]) < 2 or len(declarations[name]) != 1:
            continue
        a = declarations[name][0]
        stop = next(
            (i + 1 for i in range(a + 1, min(len(lines), a + 98)) if lines[i].startswith("}")), None
        )
        if not stop or stop - a < 5:
            continue
        if any(s.startswith(("func ", "type ")) for s in lines[a + 1 : stop]):
            continue
        if not view.add(entry, range(a, stop), min(view.used + 3950, ceiling), blank=True):
            continue
        for i, j in sorted(uses[name])[:3]:
            view.add(entry, range(i - 2, j), ceiling, blank=True)
        # Also show how the common wrapper is specialized. Prefer a small
        # concrete type over one with a particular bit width.
        wrappers = {GO.match(lines[i])[1] for i, _ in uses[name] if GO.match(lines[i])}
        concrete = []
        for n, row in enumerate(lines):
            match = GO_FORWARD.search(row[:360])
            if match and match[1] in wrappers and n and GO.match(lines[n - 1][:360]):
                concrete.append((len(match[2]), n))
        for _, n in sorted(concrete)[:2]:
            view.add(entry, range(n - 3, n + 2), ceiling, blank=True)
        break


def go_context(view, ranked, weights, vocabulary, parser, ceiling):
    """Follow settings to consumers, and repeated forwarding to a named type.

    Only match methods in the original inventory. Do not resolve an import on
    disk. A package and type match is a lead, not proof of runtime dispatch.
    """
    if not ranked or not ranked[0][1][0].endswith(".go"):
        return
    entry = ranked[0][1][0]
    lines = view.sources[entry][1]
    if len(lines) > 3500 or ceiling - view.used < 900:
        return
    owner = None
    fields = {}
    methods = {}
    for i, s in enumerate(lines):
        if s.startswith("}"):
            owner = None
        struct = GO_TYPE.match(s[:320])
        if struct:
            owner = struct[1]
        field = GO_FIELD.match(s[:320]) if owner else None
        if field:
            fields[owner, field[1]] = field[2], field[3]
        m = GO_RECEIVER.match(s[:320])
        if m:
            methods[i] = m.groups()
    if not methods:
        go_forwarding(view, ranked, entry, lines, ceiling)
        return

    def body(start):
        for j in range(start + 1, min(len(lines), start + 320)):
            if lines[j].startswith("}"):
                return j + 1
            if lines[j].startswith(("func ", "type ")):
                return j
        return min(len(lines), start + 320)

    top = {a for _, (p, a, _, n), _ in ranked[:6] if p == entry and a in methods}
    if not top:
        return
    # A group of short wrappers often omits most of the interesting code.
    # Require several matching methods on one field before following it.
    calls = defaultdict(set)
    for i, (receiver, typ, name) in methods.items():
        for row in lines[i : min(body(i), i + 56)]:
            for obj, field, call in GO_DELEGATE.findall(row[:360]):
                if obj == receiver and (typ, field) in fields:
                    calls[typ, field].add((i, call))
    candidates = []
    for key, uses in calls.items():
        relevant = {i for i, n in uses if i in top}
        matched = {n for i, n in uses if n == methods[i][2]}
        if len(matched) >= 3 and relevant:
            candidates.append((-len(relevant), -len(matched), key))
    if candidates:
        key = min(candidates)[-1]
        package, target = fields[key]
        delegates = {call for _, call in calls[key]}
        choices = []
        for path in sorted(view.sources):
            if path == entry or not path.endswith(".go") or parser["role"](path) != "code":
                continue
            rows = view.sources[path][1]
            if len(rows) > 1200 or not any(s.strip() == "package " + package for s in rows[:48]):
                continue
            available = set()
            for s in rows:
                m = GO_RECEIVER.match(s[:320])
                if m and m[2] == target:
                    available.add(m[3])
            if len(delegates & available) >= 3:
                choices.append(path)
                if len(choices) > 1:
                    break
        if len(choices) == 1:
            path = choices[0]
            inner = view.sources[path][1]
            # Keep common state transitions and callbacks, with their lock
            # boundaries. Other parts of the packet still have room for tests.
            if view.add(path, range(len(inner)), min(ceiling, view.used + 6650), blank=True):
                view.add(entry, range(len(lines)), ceiling, blank=True)
                for start in sorted(methods, key=lambda i: (i not in top, i)):
                    if methods[start][1] == key[0]:
                        view.add(entry, range(start - 1, body(start)), ceiling, blank=True)
                return
    # A setter often outranks a long method where the option has its effect.
    # Match both receiver type and field name, including a different receiver
    # spelling. Include the caller to show ordering if space allows.
    for a in sorted(top):
        receiver, owner, op = methods[a]
        if body(a) - a > 8 or not set(vocabulary(op)).intersection(weights):
            continue
        for line in lines[a : body(a)]:
            m = GO_SET.match(line[:360])
            if not m or m[1] != receiver:
                continue
            for i, (obj, typ, method) in methods.items():
                if i == a or typ != owner:
                    continue
                test = re.compile(r"\b" + obj + r"\." + m[2] + r"\b")
                rows = range(i, body(i))
                indexes = [j for j in rows if IMPACT.search(lines[j][:360]) and test.search(lines[j][:360])]
                if not indexes:
                    continue
                view.add(entry, range(a - 5, body(a)), ceiling, blank=True)
                caller = ()
                for start, (prefix, kind, name) in methods.items():
                    if (
                        start != i
                        and kind == owner
                        and body(start) - start <= 40
                        and any(prefix + "." + method + "(" in s[:360] for s in lines[start : body(start)])
                    ):
                        view.add(
                            entry, range(start, body(start)), min(view.used + 1660, ceiling), blank=True
                        )
                        caller = lines[start : body(start)]
                        break
                if not view.add(entry, rows, ceiling, blank=True):
                    for n in indexes[-3:][::-1]:
                        view.add(entry, range(n - 10, n + 16), ceiling, blank=True)
                    view.add(entry, range(i, i + 38), ceiling, blank=True)
                # The next operation may validate or overwrite the result.
                # Do not stop at the branch that applies the flag.
                if caller:
                    for j, (_, kind, peer) in methods.items():
                        if j == i or kind != owner or not set(vocabulary(peer)).intersection(weights):
                            continue
                        if any(prefix + "." + peer + "(" in line[:360] for line in caller):
                            view.add(entry, range(j, body(j)), min(view.used + 3990, ceiling), blank=True)
                return


PRIVATE_CALL = re.compile(r"\bthis\.\#(" + NAME + r")\s*\(")
PRIVATE_METHOD = re.compile(r"^(\s*)(?:async\s+)?\#(" + NAME + r")\s*\(")
PRIVATE_FIELD = re.compile(r"\bthis\.\#(" + NAME + r")\b")
SETTING_TABLE = re.compile(r"^\s+([A-Z][A-Z_0-9]{4,80})\s*(?::[^=]{1,200})?=\s*\{\s*$")


def private_branches(view, groups, parser, weights, vocabulary, ceiling):
    """Follow short-circuit code before a secondary example displaces it."""
    for group in groups[:4]:
        path = group[0].path
        if not path.endswith(SCRIPT) or path.endswith(".d.ts") or parser["role"](path) != "code":
            continue
        lines = view.sources[path][1]
        if len(lines) > 6000:
            continue
        shown = set(view.seen.get(path, ()))
        for hit in group[:3]:
            shown.update(range(max(0, hit.center - 8), min(len(lines), hit.center + 9)))
        used = set()
        for n in sorted(shown):
            used.update(PRIVATE_CALL.findall(lines[n][:400]))
        if not used:
            continue
        methods = defaultdict(list)
        for n, line in enumerate(lines):
            m = PRIVATE_METHOD.match(line[:300])
            if m and m[2] in used:
                methods[m[2]].append((len(m[1]), n))
        choices = []
        for name, definitions in methods.items():
            if len(definitions) != 1:
                continue
            depth, start = definitions[0]
            for n in range(start + 1, min(len(lines), start + 94)):
                if lines[n].strip() != "}" or parser["indentation"](lines[n]) != depth:
                    continue
                body = "\n".join(x[:280] for x in lines[start : n + 1])
                terms = set(vocabulary(body)) & weights.keys()
                if len(terms) >= 3 and body.count("return ") >= 2:
                    choices.append((-(len(terms) + min(5, body.count("return "))), start, n))
                break
        for _, start, end in sorted(choices)[:2]:
            if not view.add(path, range(start, end + 1), min(ceiling, view.used + 3550), blank=True):
                continue
            # Data used in a shortcut may be built once during initialization.
            touched = set(PRIVATE_FIELD.findall("\n".join(s[:220] for s in lines[start : end + 1])))
            setup = []
            for n, s in enumerate(lines):
                hit = re.search(r"\bthis\.\#(" + NAME + r")\s*=(?![=>])", s[:320])
                if not hit or hit[1] not in touched:
                    continue
                evidence = " ".join(row[:180] for row in lines[n : n + 16])
                overlap = set(vocabulary(evidence)) & weights.keys()
                if overlap:
                    setup.append((-len(overlap), n))
            for _, n in sorted(setup)[:4]:
                view.add(path, range(n - 1, n + 16), ceiling, blank=True)
            # A local helper used on both sides of the branch can hold
            # the actual comparison. Keep short expression definitions.
            calls = Counter(JUMP.findall("\n".join(s[:240] for s in lines[start : end + 1])))
            for n, s in enumerate(lines):
                m = re.match(r"^const\s+(" + NAME + r")\s*=\s*\(", s[:220])
                if not m or calls[m[1]] < 2 or m[1] in COMMON:
                    continue
                stop = next(
                    (j for j in range(n + 1, min(len(lines), n + 22)) if not lines[j].strip()), None
                )
                if stop and any("=>" in l for l in lines[n:stop]):
                    if view.add(path, range(n - 6, stop), ceiling, blank=True):
                        break
            return


def configuration_notes(view, groups, key, weights, vocabulary, parser, ceiling):
    """Look independently for an old rule and a change to that rule."""
    terms = (set(vocabulary(key)) & weights.keys()) - {"default", "option", "param", "set", "type", "valu"}
    if not terms:
        return
    choices = []
    change = re.compile(r"\b(?:now|instead|changed?|previously|since|no longer|deprecated|default)\b", re.I)
    for group in groups[:12]:
        p = group[0].path
        if parser["role"](p) != "text":
            continue
        lines = view.sources[p][1]
        for i, line in enumerate(lines[:2000]):
            if not terms.intersection(vocabulary(line[:360])):
                continue
            window = " ".join(s[:180] for s in lines[max(0, i - 1) : i + 4])
            markers = set(change.findall(window.lower()))
            if markers:
                score = len(set(vocabulary(window)) & weights.keys()) + 4 * len(markers)
                choices.append((-score, p, i))
    seen = set()
    for _, p, i in sorted(choices):
        if p in seen:
            continue
        if view.add(p, range(i - 1, i + 4), ceiling, blank=True):
            seen.add(p)
        if len(seen) >= 2:
            break


def adapter(view, task, groups, parser, weights, vocabulary, ceiling):
    """Match a specifically requested adapter among similarly named modules.

    Find the common suffix from the project itself. Require a family of
    peers and a distinct prefix in the task. Preserve the common default
    lookup because a subclass can choose how to override that default.
    """
    terms = {v.casefold() for v in re.findall(r"\b[A-Za-z]{4,45}\b", task)}
    files = [g[0].path for g in groups if g[0].path.endswith(".py") and parser["role"](g[0].path) == "code"]
    for path in files[:10]:
        name = path.rsplit("/", 1)[-1][:-3].lower()
        rows = view.sources[path][1]
        if not 3 <= len(rows) <= 165 or sum(map(len, rows)) > 5700:
            continue
        for i in range(4, min(44, len(name) - 3)):
            prefix = name[:i]
            suffix = name[i:] + ".py"
            if prefix not in terms or sum(p.lower().endswith(suffix) for p in files) < 3:
                continue
            if not any(s.startswith("class ") and prefix in s[:90].casefold() for s in rows):
                continue
            if not view.add(path, range(len(rows)), ceiling, blank=True):
                continue
            for other in files[:5]:
                if other == path or other.lower().endswith(suffix):
                    continue
                lines = view.sources[other][1]
                for j, s in enumerate(lines[:800]):
                    m = SETTING_TABLE.match(s[:340])
                    if not m or not set(vocabulary(m[1])) & weights.keys():
                        continue
                    end = next(
                        (k for k in range(j + 1, min(j + 30, len(lines))) if lines[k].strip() == "}"), None
                    )
                    if not end:
                        continue
                    if not set(vocabulary(" ".join(v[:130] for v in lines[j:end]))) & weights.keys():
                        continue
                    view.add(other, range(j - 2, end + 1), ceiling, blank=True)
                    for k, v in enumerate(lines[:3000]):
                        if m[1] in v and k != j and not v.lstrip().startswith("#"):
                            view.add(other, range(k - 12, k + 9), ceiling, blank=True)
                    configuration_notes(view, groups, m[1], weights, vocabulary, parser, ceiling)
                    break
            return True
    return False


OPTION_ACCESS = re.compile(
    r"""(\b[A-Za-z_$][\w$]{2,50})\s*\[\s*['"]([a-zA-Z][a-zA-Z0-9_.-]{1,60})['"]\s*\]"""
)
SYMBOL_CHECK = re.compile(r"""(?:===?|!==?|case\s+)\s*['"]([^\w\s'"]{1,6})['"]""")


def related_choices(view, task, groups, ranked, weights, parser, vocabulary, ceiling):
    """Prefer an actual option branch or a caller over another signature.

    Only inspect high-ranked source files already in this request. Repeated
    accesses to one options object and calls across multiple related modules
    are independent clues. Neither establishes which path will execute.
    """
    paths = list(
        dict.fromkeys(
            g[0].path
            for g in groups
            if parser["role"](g[0].path) == "code" and not g[0].path.endswith(".d.ts")
        )
    )[:5]
    if not paths:
        return
    mentions = {name for _, (_, _, _, name), _ in ranked[:9] if len(name) >= 6}
    calls = defaultdict(list)
    choices = []
    definitions = defaultdict(set)
    # The smallest relevant local calls are easy to lose among many hits.
    for _, (p, a, b, name), _ in ranked[:45]:
        if p.endswith(SCRIPT) and len(name) == 3 and b - a <= 30 and set(vocabulary(name)) & weights.keys():
            if any(
                re.search(r"\b" + re.escape(name) + r"\s*\(", view.sources[src][1][n][:360])
                for src in list(view.seen)[:8]
                if src.endswith(SCRIPT)
                for n in sorted(view.seen[src])[:240]
                if src != p or n != a
            ):
                choices.append((-30, p, a, b))
    paths = list(dict.fromkeys(paths[:2] + [u[0] for _, u, _ in ranked[:8]] + paths[2:]))[:7]
    for rank, p in enumerate(paths):
        lines = view.sources[p][1]
        if len(lines) > 6500:
            continue
        if p.endswith(SCRIPT):
            # A caller may decide whether the main implementation even runs,
            # or pass a flag which changes its result.
            selected = {
                name for _, (src, a, _, name), _ in ranked[:10] if p == src and a in view.seen.get(p, ())
            }
            options = defaultdict(list)
            punctuation = []
            for n, row in enumerate(lines):
                s = row[:400]
                if selected and "return " in s and selected.intersection(JUMP.findall(s)):
                    if n not in view.seen.get(p, ()):
                        choices.append((-29, p, n - 7, n + 2))
                for obj, key in OPTION_ACCESS.findall(s):
                    if (obj in options or len(options) < 80) and len(options[obj]) < 181:
                        options[obj].append((n, key))
                m = SYMBOL_CHECK.search(s)
                if m and m[1] in task and len(m[1]) >= 2:
                    punctuation.append(n)
            for obj, uses in sorted(options.items(), key=lambda item: -len(item[1]))[:8]:
                if not 4 <= len(uses) <= 180 or len({k for _, k in uses}) < 3:
                    continue
                hits = [(n, k) for n, k in uses if set(vocabulary(k)) & weights.keys()]
                if len({k for _, k in hits}) < 2:
                    continue
                for n in punctuation[:5]:
                    score = 30 if re.search(r"(?<!!)(?:===?|case)\s*", lines[n][:360]) else 8
                    choices.append((-score, p, n - 2, n + 6))
                keys = {k for _, k in uses}
                defaults = [
                    j
                    for j, s in enumerate(lines[:840])
                    if (m := re.match(r"""^\s*['"]([\w.-]+)['"]\s*:\s*(?:false|true|['"])""", s[:240]))
                    and m[1] in keys
                ]
                if len(defaults) >= 4 and defaults[-1] - defaults[0] < 48:
                    choices.append((-29, p, defaults[0] - 1, defaults[-1] + 3))
                for n, key in uses:
                    terms = set(vocabulary(key)) & weights.keys()
                    score = 6 * len(terms)
                    if terms and re.search(
                        r"\b(?:true|false|null|delete)\b", " ".join(s[:220] for s in lines[n : n + 7])
                    ):
                        score += 9
                    window = " ".join(s[:240] for s in lines[max(n - 3, 0) : n + 5])
                    score += min(8, len(set(vocabulary(window)) & weights.keys()))
                    if IMPACT.search(window):
                        score += 4
                    if n in view.seen.get(p, ()):
                        score -= 12
                    choices.append((-score, p, n - 6, n + 10))
        elif p.endswith(".py"):
            for n, line in enumerate(lines):
                if rank < 2 and re.match(r"^\s*return\s+\(?\w+(?:\s*,\s*\w+){2,}", line[:320]):
                    terms = set(vocabulary(line[:320])) & weights.keys()
                    if terms:
                        choices.append((-(43 + len(terms)), p, n - 2, n + 2))
                match = PY.match(line[:420])
                if match:
                    definitions[match[1]].add(p)
                if "(" not in line or match or line.lstrip().startswith(("#", "from ", "import ")):
                    continue
                for name in set(JUMP.findall(line[:420])):
                    if (
                        len(name) >= 6
                        and name not in COMMON
                        and name[0].islower()
                        and (name in calls or len(calls) < 2400)
                        and len(calls[name]) < 12
                    ):
                        calls[name].append((rank, p, n))
    for name, locations in calls.items():
        shared = len({p for _, p, _ in locations})
        if name not in definitions and not (shared >= 2 and "_" in name):
            continue
        if shared < 2 and name not in mentions and len(definitions[name]) < 2:
            continue
        seen_calls = set()
        for rank, p, n in locations:
            if n in view.seen.get(p, ()):
                continue
            rows = view.sources[p][1]
            nearby = " ".join(s[:220] for s in rows[max(0, n - 8) : n + 6])
            overlap = len(set(vocabulary(nearby)) & weights.keys())
            if overlap < 2:
                continue
            score = min(8, overlap) + 4 * shared - rank + 5 * (name in mentions)
            if "_" in name:
                score += 6
            if len(definitions[name]) > 1 and re.search(r"\b(?:except|raise)\b", nearby):
                score += 13
            if shared >= 2 and "_" in name:
                score += 6
                if rank <= 1 and any(r <= 1 and q != p for r, q, _ in locations):
                    score += 12
            if shared >= 2 and any(q != p for q in definitions[name]):
                score += 9
            if rows[n].lstrip().startswith("return ") or " = " in rows[n]:
                score += 3
            if re.search(r"\b(?:except|raise)\b", nearby):
                score += 7
            if any(re.match(r"^\s*raise\s+\w+", s[:320]) for s in rows[n : n + 5]) and "except" in nearby:
                score += 9
            if p in seen_calls:
                score -= 14
            seen_calls.add(p)
            choices.append((-score, p, n - 7, n + 5))
    for _, p, a, b in sorted(choices)[:14]:
        view.add(p, range(a, b), ceiling, blank=True)


def add_bodies(sources, view, ranked, hops, ceiling):
    limits = Counter()
    alternatives = []
    shown = set()

    def add(unit, center, cap):
        path, a, b, name = unit
        if limits[path] >= 6 or all(n in view.seen.get(path, ()) for n in range(a, b)):
            return False
        # Avoid spending the same budget on several exact copies of a
        # bundled routine. The other paths still become unread leads.
        key = None
        if path.endswith(SCRIPT) and b - a >= 4 and len(sources[path][1]) >= 180:
            key = tuple(s.strip() for s in sources[path][1][a:b])
            if key in shown:
                return False
        target = min(view.used + cap, ceiling)
        for which in (
            range(a, b),
            range(max(a, center - 8), min(b, center + 11)),
            range(max(a, center - 4), min(b, center + 6)),
        ):
            if view.add(path, {a, *which}, target, blank=True):
                limits[path] += 1
                if key is not None:
                    shown.add(key)
                return True
        return False

    for index, (_, unit, center) in enumerate(ranked[:10]):
        script = unit[0].endswith(SCRIPT)
        standalone = script and SCRIPT_FUNCTION.match(sources[unit[0]][1][unit[1]][:480])
        did = add(unit, center, 3600 if index == 0 and standalone and unit[2] - unit[1] <= 80 else 1980)
        if did:
            for linked in hops[unit][: 3 if index == 0 and script else 2]:
                if linked[2] - linked[1] <= 44:
                    add(linked, (linked[1] + linked[2]) // 2, 1400)
        alternatives.append((unit[0], unit[1], "code"))
        if view.used >= ceiling - 180:
            break
    return alternatives


LITERAL = re.compile(
    r"^\s*(?:(?:(?:pub|public|static|private|final|export)\s+){0,4}"
    r"(?:const|let|var|int|long|double|String|Duration)\s+)?"
    r"([a-zA-Z_$][\w$]{3,80})(?:\s*:\s*[\w:&<>\[\]]+)?\s*=\s*(?![=>])"
)


def enclose(view, groups, weights, parser, vocabulary, ceiling):
    """Close a Python decision that would otherwise end mid-function.

    Use parsed boundaries, favor a directly named action, a call from a
    nearby routine or a partially observed branch. Never infer which
    implementation runs from these names alone.
    """
    import ast

    pool = []
    for group in groups[:5]:
        p = group[0].path
        if p not in view.seen or not p.endswith(".py") or parser["role"](p) != "code":
            continue
        lines = view.sources[p][1]
        if len(lines) > 14000 or sum(map(len, lines)) > 450000:
            continue
        try:
            tree = ast.parse("\n".join(lines))
        except (ValueError, RecursionError, SyntaxError, OverflowError):
            continue
        seen = view.seen[p]
        called = {s for i in seen for s in JUMP.findall(lines[i][:480])}
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            start = min([fn.lineno] + [d.lineno for d in fn.decorator_list]) - 1
            end = fn.end_lineno
            if not 5 <= end - start <= 88:
                continue
            n = len(seen.intersection(range(start, end)))
            if n < 3 or n >= end - start:
                continue
            terms = set(vocabulary(fn.name)) & weights.keys()
            evidence = set()
            control = 0
            for line in lines[start:end]:
                if IMPACT.search(line[:400]) or WRITES.search(line[:400]):
                    evidence.update(weights.keys() & vocabulary(line[:400]))
                    control += 1
            if not control or not (terms or evidence):
                continue
            weight = math.fsum(weights[t] for t in terms) * 2.2 + math.fsum(weights[t] for t in evidence)
            if fn.name in called:
                weight += 6
            if len(fn.name) > 6 and len(terms) == 1 and fn.name in terms:
                weight += 8
            # Deprioritize otherwise generic constructors.
            if fn.name.startswith("__") and not terms:
                weight *= 0.42
            score = (1 + n / (end - start)) * weight
            pool.append((-score, p, start, end))
    for _, p, start, end in sorted(pool)[:8]:
        view.add(p, range(start, end), min(view.used + 2450, ceiling), blank=True)


def stitch(view, groups, parser, weights, vocabulary, ceiling):
    """Prioritize specific gaps left in the strongest implementation.

    Declarations paired with real uses are stronger than incidental text.
    Nearby code may take a different branch, set an earlier deadline,
    or compute a value that a later exit depends on.
    """
    paths = []
    for g in groups:
        p = g[0].path
        if (
            p in view.seen
            and parser["role"](p) == "code"
            and not p.endswith((".py", ".pyi", ".d.ts"))
            and len(view.seen[p]) >= 8
        ):
            paths.append(p)
    if not paths:
        return
    choices = []
    for rank, p in enumerate(paths[:3]):
        lines = view.sources[p][1]
        active = sorted(view.seen[p])
        seen = view.seen[p]
        used = Counter()
        for i in active:
            used.update(IDENT.findall(lines[i][:460]))
        for i, line in enumerate(lines[:1800]):
            if i in seen:
                continue
            m = LITERAL.match(line[:400])
            if not m:
                continue
            label = set(vocabulary(m[1])).intersection(weights)
            constant = m[1].isupper() or m[1][0].isupper()
            if not (len(label) >= 2 or (constant and m[1] in used)):
                continue
            points = 9 + math.fsum(weights[t] for t in label)
            choices.append((-(points + 5) / (rank + 1), p, i - 1, i + 2))
        for a, b in zip(active, active[1:]):
            if not 2 <= b - a <= 72:
                continue
            # Prefer a short, contiguous bridge. For a larger hole
            # keep the edges and local decisions as separate candidates.
            for begin, end in dict.fromkeys(((a + 1, b), (a + 1, min(a + 15, b)), (max(a + 1, b - 18), b))):
                if end - begin > 36:
                    continue
                hits = set()
                impact = 0
                references = set()
                for line in lines[begin:end]:
                    s = line[:480]
                    hits.update(weights.keys() & vocabulary(s))
                    if IMPACT.search(s) or WRITES.search(s):
                        impact += 1
                        references.update(used.keys() & IDENT.findall(s))
                points = math.fsum(weights[t] for t in hits)
                points += min(6, impact) + min(5, len(references - COMMON))
                if b - a <= 23 and impact and (a - 1 in seen or b + 1 in seen):
                    points += 10
                if lines[a].rstrip().endswith("{") and begin == a + 1:
                    points += 9
                if any(
                    "++" in line or "--" in line or "+=" in line or "-=" in line
                    for line in lines[begin:end]
                ):
                    points += 5
                if points > 0:
                    factor = (1 + 0.35 * rank) * (1 + (end - begin) / 28)
                    choices.append((-points / factor, p, begin, end))
        # Some excerpts end inside a short helper. If its end is
        # close, prefer the remaining lines to a second partial helper.
        for a in active:
            if a + 1 in seen or a - 3 not in seen:
                continue
            for i in range(a + 1, min(a + 17, len(lines))):
                if i in seen:
                    break
                s = lines[i].strip()
                if not s:
                    continue
                if s in ("}", "};") and lines[i] == s:
                    choices.append((-17 / (1 + rank), p, a + 1, i + 1))
                    break
                if lines[i] == s:
                    break
    for _, p, a, b in sorted(choices)[:60]:
        view.add(p, range(a, b), min(ceiling, view.used + 1950), blank=True)


def examples(view, ranked, weights, parser, vocabulary, ceiling, limits):
    """Hunt for expectations and examples of the most plausible interfaces."""
    attention = {}
    for score, (path, a, b, name), _ in ranked[:14]:
        if len(name) < 4 or a not in view.seen.get(path, ()):
            continue
        words = set(vocabulary(name))
        if words and words <= weights.keys():
            attention[name] = math.fsum(weights[t] for t in words)
    if not attention:
        return
    repeating = not {"repeat", "duplicat", "twic", "once", "multipl", "deduplicat"}.isdisjoint(weights)
    found = defaultdict(list)
    left = 24000
    for path, (_, rows) in sorted(view.sources.items()):
        kind = parser["role"](path)
        if kind not in {"text", "test"} or parser["HISTORY"].search(path):
            continue
        uses = defaultdict(list)
        for i, s in enumerate(rows):
            if 3 <= len(s) <= 600:
                for name in sorted(set(JUMP.findall(s)).intersection(attention)):
                    if not left:
                        limits.add("examples")
                        break
                    uses[name].append(i)
                    left -= 1
                if "examples" in limits:
                    break
        for name, positions in uses.items():
            for index, i in enumerate(positions):
                body = " ".join(line[:1100] for line in rows[max(0, i - 4) : i + 8])[:1100]
                evidence = set(vocabulary(body)) & weights.keys()
                repeat = 1 if index and i - positions[index - 1] < 5 else 0
                repeat_key = False
                if repeating and repeat and kind == "test":
                    # Two adjacent calls with the same first argument exercise
                    # a different branch than two independent examples.
                    args = [
                        s.partition(name + "(")[2].split(",", 1)[0].strip()
                        for s in (rows[positions[index - 1]], rows[i])
                    ]
                    repeat_key = args[0] == args[1] and 1 < len(args[0]) <= 90
                weight = 0
                start = i
                if kind == "text":
                    for n in range(i, max(-1, i - 21), -1):
                        line = rows[n]
                        if not (
                            line.lstrip().startswith("#")
                            or "<a name=" in line
                            or n + 1 < len(rows)
                            and re.fullmatch(r"[-=]{3,}\s*", rows[n + 1])
                        ):
                            continue
                        if name in line:
                            start = n
                            weight = 8 + int(line.lstrip("#. ").startswith(name) or "<a name=" in line) * 5
                        break
                score = (
                    4 * attention[name]
                    + 4 * repeat
                    + 18 * repeat_key
                    + 0.3 * math.fsum(weights[t] for t in evidence)
                    + weight
                )
                found[kind].append((-score, path, i, start))
        if "examples" in limits:
            break
    for kind in ("test", "text") if repeating else ("text", "test"):
        for _, path, i, start in sorted(found[kind])[:4]:
            if i in view.seen.get(path, ()):
                break
            if kind == "text" and view.add(
                path, range(start, start + 24), min(view.used + 1330, ceiling), blank=True
            ):
                break
            if view.add(path, range(i - 5, i + 12), min(view.used + 1320, ceiling), blank=True):
                break
