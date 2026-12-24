"""Find alternative implementations in an authorized in-memory inventory.

Look for the same operation in sibling modules and related dispatch cases
that use different vocabulary. Never execute the code or resolve a path.
"""
from collections import Counter, defaultdict
from pathlib import PurePosixPath
import re

ROUTINE = re.compile(
    r"^\s*(?:(?:export|public|pub|private|protected|static|override|default|async|final)\s+)*"
    r"(?:(?:fn|func|def|function|fun)\s+(?:\([^()]{1,100}\)\s+)?)?"
    r"([A-Za-z_$]\w{1,90})(?:<[^()]{1,100}>)?\s*\(")
ORDINARY = frozenset("if match while for switch function with unless elif return try catch except "
                     "do class when assert yield range init default super".split())
GENERIC = frozenset("all both case class common core code data default file get help index lib main "
                    "new no one other same set test type types util utils value".split())


def method_body(lines, start, region, path):
    """Keep only small local bodies. The first and last lines stay original."""
    block = region(lines, start, path)
    if block and max(block)-start <= 42 and min(block) == start:
        return block
    return set()


def siblings(view, query, pairs, role, words, region, limit):
    """Compare a method across a small family of similarly named modules.

    An interface can advertise the same method for several different
    algorithms. Keep its actual decisions on both sides of a comparison.
    """
    families = defaultdict(list)
    nodes = {}
    for path, (_, lines) in view.sources.items():
        if role(path) != "code" or path.endswith((".py", ".pyi", ".d.ts")) or len(lines) > 3500:
            continue
        file = PurePosixPath(path)
        parts = tuple(words(file.stem))
        names = query.intersection(parts)-GENERIC
        for stem in sorted(names):
            families[file.parent, file.suffix, stem].append(path)
        if names:
            nodes[path] = parts
    eligible = {path for group in families.values() if 2 <= len(group) <= 5 for path in group}
    if not eligible:
        return
    routines = {}
    for path in sorted(eligible):
        entries = {}
        for i, line in enumerate(view.sources[path][1]):
            if len(line) > 500 or "(" not in line:
                continue
            found = ROUTINE.match(line)
            if not found or found[1] in ORDINARY:
                continue
            name = found[1]
            tokens = set(words(name))
            if not tokens.intersection(query):
                continue
            entries.setdefault(name, []).append(i)
        routines[path] = entries
    candidates = []
    for group in families.values():
        if not 2 <= len(group) <= 5:
            continue
        shared = Counter(name for path in group for name in routines[path])
        for name, n in shared.items():
            parts = tuple(words(name))
            phrase = bool(pairs.intersection(zip(parts, parts[1:])))
            if n < 2 or not parts or not set(parts) <= query or not set(parts)-GENERIC:
                continue
            for path in group:
                indices = routines[path].get(name, ())
                if len(indices) != 1:
                    continue
                first = indices[0]
                lines = view.sources[path][1]
                body = method_body(lines, first, region, path)
                if not body:
                    continue
                strength = 4*phrase + len(parts) + len(query.intersection(nodes[path]))
                candidates.append((strength, path, first, body))
    for _, path, _, body in sorted(candidates, key=lambda v: (-v[0], v[1], v[2]))[:8]:
        view.add(path, body, limit)


CASE = re.compile(r"^(\s*)case\s+([a-zA-Z_$]\w{2,75})\s*:\s*(?://[^\n]*)?$")
CONTROL = re.compile(r"^\s*(?:if|unless|elif|else\s+if|guard|case)\b")
BINDING = re.compile(r"""^\s*(?:(?:const|let|var|static|final|val|pub|export)\s+)*"""
                     r"""([a-zA-Z_$]\w{2,64})\s*(?::?=)\s*(["'\x60])(\w{2,64})\2""")
PREPARE = re.compile(r"(?::?=|return)\s*(?:\w+\.)*([a-zA-Z_$]\w{2,63})\(")


def switches(view, query, role, words, region, limit):
    """Join sibling cases to their public tags, guards and any early exits."""
    groups = defaultdict(dict)
    for path, (_, lines) in view.sources.items():
        if role(path) != "code" or path.endswith((".py", ".pyi", ".d.ts")):
            continue
        for i, line in enumerate(lines):
            if "case " not in line or len(line) > 220:
                continue
            found = CASE.match(line)
            if not found:
                continue
            tokens = list(words(found[2]))
            hits = set(tokens).intersection(query) - GENERIC
            for name in sorted(hits):
                key = (path, found[1], name)
                if len(groups[key]) < 9:
                    groups[key][i] = found[2], hits
    choices = []
    for (path, indent, _), entries in groups.items():
        if not 2 <= len(entries) <= 7 or max(entries)-min(entries) > 120:
            continue
        matched = set().union(*(hits for _, hits in entries.values()))
        if len(matched) >= 2:
            choices.append((len(matched), path, indent, entries))
    if not choices:
        return
    _, path, indent, entries = max(choices, key=lambda item: item[0])
    lines = view.sources[path][1]
    labels = set()
    selected = []
    for first, (name, _) in entries.items():
        labels.add(name)
        body = [first]
        for i in range(first+1, min(first+24, len(lines))):
            if lines[i].strip() and (not lines[i].startswith(indent)
                    or not lines[i][len(indent):].startswith((" ", "\t"))):
                break
            body.append(i)
        selected.extend(body)
    if not view.add(path, selected, limit) and not set(selected).intersection(view.seen.get(path, ())):
        return
    # A common early return can short-circuit every handler. Carry its
    # guard and the nearest setup immediately preceding that decision.
    guards = []
    mentions = re.compile(r"\b(?:" + "|".join(sorted(map(re.escape, labels))) + r")\b")
    for i in range(max(0, min(entries)-300), min(entries)):
        line = lines[i]
        if len(line) <= 600 and CONTROL.match(line) and mentions.search(line):
            guards.append(i)
            view.add(path, range(i, min(i+3, len(lines))), limit)
    prepare = set()
    if guards:
        start = max(0, guards[0]-14)
        for i in range(start, guards[0]):
            match = PREPARE.search(lines[i])
            if match:
                prepare.add(match[1])
                view.add(path, range(i, min(i+5, len(lines))), limit)
    aliases = {name.casefold() for name in labels}
    for name in labels:
        pieces = re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+", name)
        if len(pieces) >= 3:
            aliases.add("".join(pieces[1:]).casefold())
    setup = defaultdict(list)
    for other, (_, rows) in view.sources.items():
        if role(other) != "code" or PurePosixPath(other).suffix != PurePosixPath(path).suffix:
            continue
        for j, line in enumerate(rows):
            if prepare and "(" in line and len(line) <= 350:
                declaration = ROUTINE.match(line)
                if (declaration and declaration[1] in prepare and line.rstrip().endswith("{")
                        and len(setup[declaration[1]]) < 2):
                    setup[declaration[1]].append((other, j))
            if "=" not in line or len(line) > 250:
                continue
            candidate = BINDING.match(line)
            if candidate and {candidate[1].casefold(), candidate[3].casefold()} & aliases:
                view.add(other, [j], limit)
    for matches in setup.values():
        if len(matches) != 1:
            continue
        other, j = matches[0]
        rows = view.sources[other][1]
        end = next((i for i in range(j+1, min(j+24, len(rows)))
                    if rows[i].strip() == "}" and len(rows[i])-len(rows[i].lstrip()) <=
                    len(rows[j])-len(rows[j].lstrip())), min(j+23, len(rows)-1))
        view.add(other, range(j, end+1), limit)


def collect(view, query, pairs, role, words, region, ceiling):
    siblings(view, query, pairs, role, words, region, ceiling)
    switches(view, query, role, words, region, ceiling)
