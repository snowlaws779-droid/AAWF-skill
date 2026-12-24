"""Optional follow-up to an already authorized search. Pure, bounded, no I/O.

The initial reads are retained. Extra room goes to surrounding decisions,
including unresolved context at the boundaries of a read. All relationships
are heuristic. Only numbered source, never inferred links, goes in the text.
"""
from collections import Counter, defaultdict
from pathlib import PurePosixPath
import ast
import re

QUALIFIED = re.compile(r"(?<![\w.])([a-zA-Z_]\w{1,75})(?:::|\.)([A-Za-z_$]\w{1,72})\s*\(")
BIND = re.compile(r"^\s*(?:export\s+)?(?:(?:pub|public|static|final|readonly|const|let|var)\s+)*"
                  r"([a-zA-Z_$]\w{1,72})\s*(?::\s*[^;=]{1,120})?=(?![=>])\s*")
OWNER = re.compile(r"^\s*(?:(?:export|public|default|private|abstract|final|sealed|pub)\s+)*"
                   r"(?:class|struct|trait|interface|impl|enum)\b")
DECISION = re.compile(r"\b(?:if|case|unless|break|except|catch|throw|raise|return|yield|"
                      r"default|finally|continue|for|match|override)\b|=>")
PROVISO = re.compile(r"\b(?:only|even if|unless|provided|must|shall|always|cannot|never|"
                     r"not|instead|except\w*|requires?|updated?|before|after|otherwise|"
                     r"amend\w*|supersed\w*|replaces?|waiv\w*|override\w*)\b", re.I)
BULLET = re.compile(r"^\s*(?:\d{1,3}[.)]|[-*+]|[a-z][)])\s+")
DEFINITION = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*|__|\x60)")
TERM = re.compile(r"\x60([\w.:-]{2,60})\x60|\*\*([^*\n]{2,60})\*\*")
VISIBILITY = re.compile(r"^(\s*)pub(?:\([\w: ]{1,48}\))?\s+(?=(?:async\s+)?fn\s)")
GENERIC = frozenset("this self super cls std os sys console logger object string array "
                    "math log json fmt time re ast io".split())


def qualified(view, parser, queries):
    """A bare module qualifier may identify one local definition in scope."""
    names = defaultdict(list)
    calls = Counter()
    for path in view.sources:
        if parser["role"](path) == "code":
            key = PurePosixPath(path)
            names[key.suffix, key.stem].append(path)
    for path, seen in view.seen.items():
        if parser["role"](path) != "code":
            continue
        lines = view.sources[path][1]
        for i in sorted(seen):
            if len(lines[i]) > 480 or lines[i].lstrip().startswith(("#", "//", "*")):
                continue
            for module, symbol in QUALIFIED.findall(lines[i]):
                if module.lower() in GENERIC:
                    continue
                siblings = names.get((PurePosixPath(path).suffix, module), ())
                if len(siblings) == 1 and siblings[0] != path:
                    calls[siblings[0], symbol] += 1 + bool(queries.intersection(parser["words"](module)))
    remaining = 35000
    for (file, symbol), score in calls.most_common(12):
        lines = view.sources[file][1]
        if len(lines) > remaining:
            continue
        remaining -= len(lines)
        # Only normalize a declaration for boundary detection. Emitted
        # lines, offsets, hashes and matching names stay byte-for-byte.
        if file.endswith(".rs"):
            lines = [VISIBILITY.sub(r"\1", row) for row in lines]
        points = [i for i, row in enumerate(lines) if symbol in row and parser["method_name"](row) == symbol]
        if len(points) != 1:
            continue
        start = points[0]
        if file.endswith(".py"):
            index = parser["PythonIndex"](lines)
            node = index.owners.get(start)
            block = index.context(node, start, lines) if node else set()
        else:
            block = parser["method_region"](lines, start, file)
        if block and 2 <= len(block) <= 45:
            yield 60 + score, file, sorted(block)


def around_code(view, path, seen, lines, parser, query):
    active = [i for i in sorted(seen) if lines[i].strip()]
    if not active:
        return
    names = set()
    for i in active:
        if len(lines[i]) < 480:
            names.update(re.findall(r"\b(?:self|this|cls)\.(\w+)", lines[i]))
    if not path.endswith((".py", ".pyi")):
        for i, row in enumerate(lines[:min(max(active)+90, 6000)]):
            if len(row) > 450:
                continue
            if i not in seen and OWNER.match(row) and 0 < min((n-i for n in active if n >= i), default=100) <= 40:
                yield 32, path, [i]
            binding = BIND.match(row)
            if binding and i not in seen:
                if binding[1] in names or ("this." in row and query.intersection(parser["words"](row))):
                    yield 38, path, [i]
            if i in seen and parser["method_name"](row):
                block = parser["method_region"](lines, i, path)
                if (block and min(block) == i and 1 <= len(block - seen) <= 30
                        and any(DECISION.search(lines[j]) for j in block-seen)):
                    yield 23 + min(5, len(block & seen)), path, sorted(block)
    # Close short gaps on both sides of a decision. A longer method can
    # begin with an option or guard and end with the actual return.
    for a, b in zip(active, active[1:]):
        if b-a <= 1 or b-a > 65:
            continue
        middle = lines[a+1:b]
        if not any(line.strip() for line in middle) or sum(map(len, middle)) > 2300:
            continue
        important = sum(bool(DECISION.search(line)) for line in middle)
        hits = query.intersection(parser["words"]("\n".join(middle)))
        if b-a <= 10 or important >= 2 or len(hits) >= 3:
            score = 13 + min(9, 2*important) + min(6, len(hits))
            if any(re.search(r"\b(?:return|raise|throw|yield)\b", line) for line in middle):
                score += 6
            if b-a > 26 and lines[b].strip() in ("}", "end"):
                score += 11
            yield score, path, list(range(a+1, b))
    # A type or constructor can sit immediately above a read of a method.
    for i in active[:60]:
        if i-1 in seen or i == 0:
            continue
        for j in range(i-1, max(-1, i-9), -1):
            if j in seen:
                break
            if parser["DECL"].match(lines[j]) or OWNER.match(lines[j]):
                yield 20, path, list(range(j, i))
                break


def around_text(view, path, seen, lines, parser, query):
    """Find the rule around a number, the rest of a list and exceptions."""
    active = [i for i in sorted(seen) if lines[i].strip()]
    title = PurePosixPath(path).stem
    if title.lower() in ("index", "readme"):
        title = PurePosixPath(path).parent.name
    focus = len(query.intersection(parser["words"](title)))
    heading = parser["HEADING"]
    for a, b in zip(active, active[1:]):
        if not 1 < b-a <= 13 or sum(map(len, lines[a+1:b])) > 1400:
            continue
        if not any(row.strip() for row in lines[a+1:b]):
            continue
        linked = (heading.match(lines[a]) or BULLET.match(lines[a]) and BULLET.match(lines[b]))
        score = 12 + 7 * bool(linked) + min(4, focus) + min(5, len(active)//2)
        yield score, path, list(range(a+1, b))
    scores = {}
    for i in active[:55]:
        if not query.intersection(parser["words"](lines[i])) and not heading.match(lines[i]):
            continue
        terms = set(TERM.findall(lines[i]))
        for j in range(max(0, i-6), min(len(lines), i+7)):
            row = lines[j]
            distance = abs(i-j)
            if j in seen or not 5 <= len(row) <= 800:
                continue
            neighbor = bool(BULLET.match(row)) and bool(BULLET.match(lines[i]))
            desc = heading.match(lines[i]) and i < j <= i+3
            numeric = parser["QUANTITY"].search(row)
            keywords = query.intersection(parser["words"](row))
            weight = (6 * bool(PROVISO.search(row)) + 5 * bool(numeric)
                      + 5 * bool(desc) + 3*neighbor + 2*bool(DEFINITION.match(row)))
            if terms and terms.intersection(TERM.findall(row)):
                weight += 8
            if weight or keywords:
                score = (10 + weight + min(5, len(keywords)) + min(5, 2*focus)
                         + min(5, len(active)//2) - distance/2 - len(row)/450)
                scores[j] = max(scores.get(j, 0), score)
    for j, score in scores.items():
        yield score, path, [j]
    # The example in the task can sit on the wrong side of a numerical
    # threshold. Compare the unit, not the number. Keep the applicable
    # heading with its condition, even when a section boundary intervenes.
    nearby = set()
    for i in active:
        if i-1 not in seen or i+1 not in seen:
            nearby.update(range(max(0, i-24), min(len(lines), i+25)))
    for j in sorted(nearby - seen):
        row = lines[j]
        if not 8 <= len(row) <= 760 or not PROVISO.search(row):
            continue
        if not any(query.intersection(parser["words"](m[1])) for m in parser["QUANTITY"].finditer(row)):
            continue
        start = next((n for n in range(j-1, max(j-18, -1), -1) if heading.match(lines[n])), None)
        context = row + (" " + lines[start] if start is not None else "")
        hits = query.intersection(parser["words"](context))
        if len(hits) >= 2:
            yield 31 + min(5, len(hits)), path, [j] if start is None else [start, j]


# A call site can point to a private field initialized much later, a
# similarly named branch or a sibling file carrying the public contract.
# Keep this pass independent of package managers and compiler configuration.
CALL = re.compile(r"(?:\.|::)(#?[A-Za-z_$]\w{1,74})\s*(?:<[^<>\n]{1,70}>)?\(")
REFERENCE = re.compile(r"(?<!\w)([A-Z][a-z]+(?:[A-Z][A-Za-z0-9]*)+|[A-Z][a-z]{4,80})\b")
FIELD = re.compile(r"^\s*(?:this\.)?(#?[A-Za-z_$]\w{1,74})\s*(?::[^=;]{1,100})?=(?!=|>)\s*"
                   r"(?:async\s+)?(?:\([^)]{0,120}\)|\w+)\s*=>")
PRIVATE = re.compile(r"^\s*(?:(?:static|async|get|set)\s+)*(#\w{2,75})\s*\(")
FLOW = re.compile(r"\b(?:if|case|switch|return|throw|yield|default|when|unless|match)\b|=>")
CUT = re.compile(r"^\s*(?://|/\*|\*)")


def routines(lines, parser):
    """Bounded declaration hints. Never rewrite a line returned to the host."""
    indent = parser["indentation"]
    for i, line in enumerate(lines):
        if len(line) > 480 or not line.strip():
            continue
        assigned = FIELD.match(line)
        private = PRIVATE.match(line)
        name = (assigned or private)[1] if assigned or private else parser["method_name"](line)
        if not name:
            continue
        if assigned and not line.rstrip().endswith("{"):
            if line.rstrip().endswith("=>"):
                continue
            yield name, i, i
            continue
        if line.rstrip().endswith((";", ",")) or not any(
                row.rstrip().endswith("{") for row in lines[i:i+9]):
            continue
        depth = indent(line)
        for j in range(i+1, min(len(lines), i+131)):
            row = lines[j]
            if not row.strip() or indent(row) > depth:
                continue
            if row.strip() in ("}", "};"):
                yield name, i, j
                break
            if j-i > 8 or not row.strip().startswith((")", "{", ">", ":")):
                break


def calls_in(lines, indices, *, comments=False):
    hits = Counter()
    for i in sorted(indices):
        row = lines[i]
        if len(row) > 480:
            continue
        if CUT.match(row):
            if comments:
                hits.update(REFERENCE.findall(row))
        else:
            hits.update(CALL.findall(row))
    return hits


def callees(view, parser, query):
    """Examine requested branches up to one dispatch away from a visible call."""
    dirs = set()
    mentions = Counter()
    for path, seen in view.seen.items():
        if parser["role"](path) != "code" or path.endswith((".py", ".pyi")):
            continue
        key = PurePosixPath(path)
        dirs.add((key.parent, key.suffix))
        mentions.update(calls_in(view.sources[path][1], seen, comments=True))
    candidates = defaultdict(list)
    predicate = None
    remaining = 40000
    by_usage = sorted(view.sources, key=lambda p: (-len(view.seen.get(p, ())), p))
    for path in by_usage:
        if remaining <= 0 or len(candidates) > 4000:
            break
        if parser["role"](path) != "code":
            continue
        key = PurePosixPath(path)
        if (key.parent, key.suffix) not in dirs:
            continue
        lines = view.sources[path][1]
        for name, start, end in routines(lines[:remaining], parser):
            if len(candidates[name]) < 9:
                candidates[name].append((path, start, end))
            if (start not in view.seen.get(path, ()) and 2 <= end-start <= 32
                    and re.search(r"\bbool(?:ean)?\b|\b(?:is|can|should|has)[A-Z_]", lines[start])):
                # A small predicate can reverse a rule without being called
                # by any visible line. Use the local vocabulary of the whole
                # decision, including its explanation, independently of calls.
                first = start
                while first and start-first < 3 and CUT.match(lines[first-1]):
                    first -= 1
                text = "\n".join(lines[first:end+1])
                if len(text.encode()) < 820 and text.count("return") >= 2:
                    hits = query.intersection(parser["words"](text))
                    if len(hits) >= 4:
                        item = (-len(hits), len(text), path, first, end)
                        if predicate is None or item < predicate:
                            predicate = item
        remaining -= len(lines)
    # Allow a single independent lead without spending the budget for
    # evidence reached through actual calls on speculative alternatives.
    if predicate is not None:
        _, _, path, first, end = predicate
        yield 42, path, list(range(first, end+1))
    # Prioritize less ambiguous names and matches with the question. Two
    # writes of the same flag may be its default and its real implementation.
    flow = Counter()
    for name, n in mentions.most_common(90):
        locations = candidates.get(name, ())
        if len(locations) > 8:
            continue
        for path, start, end in locations:
            lines = view.sources[path][1]
            for child, strength in calls_in(lines, range(start, end+1)).items():
                if child in candidates and query.intersection(parser["words"](child)):
                    flow[child] += strength
    for name, n in (flow + mentions).most_common(120):
        positions = candidates.get(name, ())
        if not positions or len(positions) > 8:
            continue
        important = query.intersection(parser["words"](name))
        for path, start, end in positions:
            lines = view.sources[path][1]
            seen = view.seen.get(path, set())
            if len(positions) > 2 and (not important or not seen):
                continue
            block = list(range(start, end+1))
            if all(i in seen for i in block):
                continue
            # Include adjacent documentation if it supplied the name.
            prefix = []
            for i in range(start-1, max(start-14, -1), -1):
                if not CUT.match(lines[i]):
                    break
                prefix.insert(0, i)
            if prefix and re.search(r"\b"+re.escape(name)+r"\b", lines[prefix[0]]):
                block = prefix + block
            if sum(len(lines[i]) for i in block) > 9000:
                continue
            tokens = query.intersection(parser["words"]("\n".join(lines[i] for i in block)))
            score = (18 + 9*bool(important) + 6*(name in flow) + 10*name.startswith("#")
                     + 2*min(4, n) + 2*min(6, len(tokens)) - 3*(len(positions)-1))
            if len(positions) == 1 and prefix and prefix[0] == block[0]:
                score += 6 + 7*(not seen and name in mentions)
            if len(block) > 65:
                decisions = [i for i in block if FLOW.search(lines[i])
                             and query.intersection(parser["words"](lines[i]))]
                if decisions:
                    keep = {start, end}
                    for i in decisions[:7]:
                        keep.update(range(max(start, i-2), min(end, i+5)))
                    yield score-1, path, sorted(keep)
            else:
                yield score, path, block


POSITION = re.compile(r"\b(?:preced\w*|follow\w*|immediately|before|after|adjacent|"
                      r"order(?:ing)?|next|previous)\b", re.I)
OUTLINE = re.compile(r"\b(?:sections?|headings?|chapters?|subsections?|index|outline)\b", re.I)
ATX = re.compile(r"^ {0,3}(#{1,6})\s+\S")


def neighbor_titles(lines, seen, query, parser):
    """Adjacent headings are leads. Include the whole gap when it fits."""
    positions = []
    for i, row in enumerate(lines):
        if m := ATX.match(row):
            positions.append((i, len(m[1])))
    for offset, (i, depth) in enumerate(positions):
        if i not in seen or not query.intersection(parser["words"](lines[i])):
            continue
        for step in (-1, 1):
            for distance in range(1, 18):
                pos = offset + step*distance
                if not 0 <= pos < len(positions):
                    break
                j, other = positions[pos]
                if other < depth:
                    break
                if other > depth:
                    continue
                a, b = sorted((i, j))
                yield 70, [j]
                if b-a <= 60 and sum(map(len, lines[a:b+1])) < 4400:
                    yield 48, list(range(a, b+1))
                break


BIND_CALL = re.compile(r"\b([A-Za-z_$]\w{1,70})\.([A-Za-z_$]\w{1,70})\.bind\s*\(")
ASSIGN_START = re.compile(r"(?:=|:\s*|\breturn\b).*[\[{(]\s*$")
END_LITERAL = re.compile(r"^\s*[\]})]{1,3}[\s,;]*$")
GUARD = re.compile(r"^\s*(?:if|elif|else|except|finally|case|unless)\b")
STATE = re.compile(r"\b(?:self|this)\.([A-Za-z_]\w*)")
BRACES = re.compile(r"^\s*(?://[/!]?|/\*|[*]|#)")


def bound(view, parser, query, subject=""):
    """A factory can create several wrappers around a bound implementation."""
    lost = defaultdict(set)
    owners = {}
    for path, seen in view.seen.items():
        if not path.endswith((".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs")):
            continue
        for i in sorted(seen):
            line = view.sources[path][1][i]
            if len(line) <= 600 and not CUT.match(line):
                for obj, name in BIND_CALL.findall(line):
                    if obj.lower() not in GENERIC:
                        lost[obj.casefold()].add(name)
    if not lost:
        return
    for path in view.sources:
        if parser["role"](path) != "code" or not path.endswith((".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs")):
            continue
        stem = PurePosixPath(path).stem.casefold()
        if stem in lost:
            owners[stem] = path if stem not in owners else None
    raw = set(subject.casefold().split())
    remaining = 24000
    for stem, path in sorted(owners.items()):
        if path is None or remaining <= 0:
            continue
        lines = view.sources[path][1]
        groups = list(routines(lines[:remaining], parser))
        remaining -= len(lines)
        hits = {n for n, a, b in groups} & lost[stem]
        if not hits:
            continue
        touched = set()
        for name, a, b in groups:
            if name in hits:
                touched.update(STATE.findall("\n".join(lines[a:b+1])))
        for name, a, b in groups:
            if b-a > 64 or sum(map(len, lines[a:b+1])) > 2600:
                continue
            if name in hits:
                yield 59, path, list(range(a, b+1))
            elif name == "constructor":
                used = set(STATE.findall("\n".join(lines[a:b+1])))
                if used & touched or query.intersection(parser["words"]("\n".join(lines[a:b+1]))):
                    yield 57, path, list(range(a, b+1))
            else:
                # A related conversion or adapter can carry the exception.
                related = set(parser["words"](name))
                wanted = query.intersection(parser["words"]("\n".join(lines[a:b+1])))
                parts = set(parser["SPLIT"].sub(" ", name).casefold().split())
                exact = parts.intersection(raw) - {"get", "set", "as", "to", "is", "value", "string"}
                if (exact or related & query or len(wanted) >= 2) and any(
                        name[:2] == n[:2] for n in hits if len(n) > 3):
                    # Keep exact operations, including common words which
                    # are normally ignored by prose search, ahead of wrappers
                    # whose only shared terms are generic boilerplate.
                    overlap = wanted - {"check", "valu", "str", "option", "throw"}
                    score = (47 if exact else 35) + 2 * min(4, len(overlap))
                    yield score, path, list(range(a, b+1))


def continuation(view, path, seen, lines, parser, query):
    """Prefer complete collections, call arguments and neighboring clauses."""
    # Well-bounded constructor arguments frequently spill just past a hit.
    indent = parser["indentation"]
    edges = [i for i in sorted(seen) if i+1 not in seen and i+1 < len(lines)]
    for end in edges[:80]:
        for start in range(end, max(-1, end-36), -1):
            if start not in seen and not path.endswith(".py"):
                if not lines[start].strip():
                    continue
                break
            text = lines[start]
            if (not 1 <= len(text) <= 350 or BRACES.match(text)
                    or text.endswith("{") and ("=>" in text or re.match(r"\s*(?:if|for|while|switch)", text))
                    or not ASSIGN_START.search(text)):
                continue
            depth = indent(text)
            for j in range(start+1, min(len(lines), start+58)):
                if not lines[j].strip() or indent(lines[j]) > depth:
                    continue
                if j > end and END_LITERAL.fullmatch(lines[j]):
                    if start not in seen and sum(k in seen for k in range(start, j)) < 2:
                        break
                    block = list(range(start, j+1))
                    if sum(len(lines[k]) for k in block) <= 1800:
                        important = query.intersection(parser["words"]("\n".join(lines[start:j+1])))
                        weight = 50 if path.endswith(".py") and len(important) >= 2 else 38
                        yield (weight if important else 24), path, block
                break
            break
        # Keep reasoning about a family of guards within a single local
        # scope. An 'if' with no body is a particularly misleading excerpt.
        if path.endswith(".py"):
            focus = lines[max(0, end-6):end+1]
            guards = [indent(row) for row in focus if GUARD.match(row)]
            if not guards:
                continue
            scope = min(guards)
            active = []
            terms = set()
            for i in range(end+1, min(end+29, len(lines))):
                row = lines[i]
                if not row.strip():
                    continue
                if (indent(row) < scope or len(row) > 420 or
                        (indent(row) == scope and not GUARD.match(row) and not row.lstrip().startswith("#"))):
                    break
                if i not in seen:
                    active.append(i)
                    terms.update(query.intersection(parser["words"](row)))
            if active and (terms or GUARD.match(lines[end])):
                yield 45 + 2*min(4, len(terms)), path, active
        if path.endswith(".rs"):
            # A struct and its constructors often give different defaults.
            # Look for the implementation immediately below a partial read.
            for i in range(max(0, end-20), min(end+22, len(lines))):
                match = re.match(r"^\s*impl\s+(\w+)\s*\{", lines[i])
                if not match or not query.intersection(parser["words"](match[1])):
                    continue
                stop = next((j for j in range(i+1, min(i+55, len(lines)))
                             if lines[j].startswith("}")), None)
                if stop is not None and stop > end and sum(map(len, lines[i:stop+1])) < 1850:
                    yield 48, path, list(range(i, stop+1))
                break
        # A heading or comment ending an excerpt often carries the rule in
        # the next sentence, before the actual declaration.
        if not path.endswith(".py") and BRACES.match(lines[end]):
            extras = []
            for i in range(end+1, min(end+11, len(lines))):
                if not BRACES.match(lines[i]):
                    break
                extras.append(i)
            if extras:
                body = "\n".join(lines[i] for i in extras)
                count = len(query.intersection(parser["words"](body)))
                if count >= 2 and len(body) < 1000:
                    warning = PROVISO.search(body) and (PROVISO.search(lines[end]) or
                              re.search(r"\b(?:always|never|regardless|except\w*|must)\b", body, re.I))
                    yield (44 if warning else 33) + min(count, 5), path, extras


# When a condition names a flag or an error, the line that produces it
# can be much more informative than another mention of the condition.
DECLARED = re.compile(r"^\s*(?:(?:pub|public|static|final|const|var|let|readonly)\s+)*"
                      r"([A-Za-z_]\w{2,63})\s*(?::[^=]{1,80})?=\s*(?!=|>)(.*)")
BIT = re.compile(r"\b(?:1|0x0*1)[ul]*\s*<<", re.I)
LOOKUP = re.compile(r"\b([A-Za-z_]\w{3,62})\.(?:has|includes|contains)\s*\(")
ACCESS = re.compile(r"\b(?:self|this)\.(\w{3,60})\s*\[[^\]]{1,48}\]\.(\w{3,60})\s*\(")
STORE = re.compile(r"\b([A-Za-z_]\w{2,58})\.(?:push|insert|append|add|extend)\s*\(")
IDENT = re.compile(r"\b[A-Za-z_]\w{2,63}\b")
BRANCH = re.compile(r"^\s*(?:\}\s*)?(?:if|else|elif|case|switch|match|when|unless)\b|=>\s*\{")
ERROR_USAGE = re.compile(r"\b(?:[Ee]rr(?:or)?|throw|raise|reject|panic|msg|code|fail)\b")
ERROR_NAME = re.compile(r"(?:^|_)(?:ERROR|ERR|FAIL|INVALID|EXCEPTION|REJECT|DENIED)(?:_|$)")
FINISH = re.compile(r"^\s*[\])}]+\s*[,;]?\s*$")


def decision(lines, i, indent):
    """Return a short surrounding arm and its guard, not a whole routine."""
    start = i
    for j in range(i-1, max(i-9, -1), -1):
        line = lines[j]
        if len(line) > 450 or line.strip() == "}" or re.match(r"^\s*(?:fn|func|def|class)\s", line):
            break
        if not line.strip():
            continue
        start = j
        if BRANCH.search(line) or indent(line) == 0:
            if "=>" in line and j and re.match(r"^\s*match\b", lines[j-1]):
                start -= 1
            break
    end = i+1
    for j in range(i+1, min(i+4, len(lines))):
        if FINISH.fullmatch(lines[j]):
            end = j+1
            break
        if not lines[j].strip() or BRANCH.search(lines[j]) or indent(lines[j]) < indent(lines[i]):
            break
        end = j+1
    return list(range(start, end))


def decisions(view, parser, query):
    indent = parser["indentation"]
    for path, seen in list(view.seen.items()):
        if parser["role"](path) != "code":
            continue
        lines = view.sources[path][1]
        flags, errors, lookups, fields = set(), set(), set(), set()
        focused = set()
        for i in sorted(seen):
            line = lines[i]
            if len(line) > 450 or CUT.match(line):
                continue
            match = DECLARED.match(line)
            if match:
                name, value = match.groups()
                if BIT.search(value):
                    flags.add(name)
                if name.isupper() and "_" in name and re.match(r'''(?:["']|[rubf]+["'])''', value):
                    errors.add(name)
                    if query.intersection(parser["words"](name)) - {"error", "err"}:
                        focused.add(name)
            lookups.update(LOOKUP.findall(line))
            fields.update(STATE.findall(line))
            fields.update(STORE.findall(line))
        if not (errors or flags or lookups or fields):
            continue
        if flags:
            # Limit a cross-file flag lookup to its package and language.
            parent = PurePosixPath(path)
            neighbors = [p for p in sorted(view.sources) if p != path
                         and p.endswith(parent.suffix) and PurePosixPath(p).parent == parent.parent
                         and parser["role"](p) == "code"]
        else:
            neighbors = []
        names = flags | errors | lookups
        remaining = 24000
        for candidate in [path] + neighbors[:16]:
            rows = view.sources[candidate][1]
            shown = view.seen.get(candidate, ())
            for i, row in enumerate(rows[:remaining]):
                if len(row) > 450 or not row.strip() or CUT.match(row):
                    continue
                if candidate == path:
                    if fields and "[" in row and i not in shown:
                        call = ACCESS.search(row)
                        if call and call[1] in fields and query.intersection(parser["words"](call[2])):
                            stop = next((j for j in range(i+1, min(i+16, len(rows)))
                                         if rows[j].lstrip().startswith(")") and indent(rows[j]) <= indent(row)), i)
                            yield 51, path, list(range(i, stop+1))
                    if lookups and "=" in row and ASSIGN_START.search(row):
                        match = DECLARED.match(row)
                        if match and match[1] in lookups:
                            for j in range(i+1, min(i+40, len(rows))):
                                if not rows[j].strip() or indent(rows[j]) > indent(row):
                                    continue
                                if END_LITERAL.fullmatch(rows[j]) and sum(map(len, rows[i:j+1])) <= 1650:
                                    yield 61, path, list(range(i, j+1))
                                break
                if i in shown or not (flags or errors):
                    continue
                hits = names.intersection(IDENT.findall(row))
                flag = hits & flags
                error = hits & errors if candidate == path else set()
                if not flag and not (error and (ERROR_USAGE.search(row) or
                        "return" in row and any(ERROR_NAME.search(n) for n in error))):
                    continue
                block = decision(rows, i, indent)
                if sum(len(rows[k]) for k in block) <= 1200:
                    weight = 55 if not error or not focused or error & focused else 32
                    yield weight, candidate, block
                    # An else clause has no condition of its own. Show
                    # nearby alternative guards, even across a nested arm.
                    if error and re.match(r"^\s*\}?\s*else\b", rows[block[0]]):
                        guards = []
                        for k in range(block[0]-1, max(-1, block[0]-19), -1):
                            line = rows[k]
                            if not line.strip():
                                continue
                            if len(line) > 420 or indent(line) == 0 and k < block[0]-2:
                                break
                            if re.search(r"\b(?:if|elif|unless)\b|=>\s*\{", line) and not CUT.match(line):
                                guards.append(k)
                                if "=>" in line:
                                    break
                            elif CUT.match(line) and (query.intersection(parser["words"](line))
                                                     or PROVISO.search(line)):
                                guards.append(k)
                        if guards:
                            yield weight-1, candidate, sorted(guards)
                # An intermediary can be reset before the flag is returned.
                alias = DECLARED.match(row)
                if flag and alias and alias[2].strip(" ;") in flag:
                    for k in range(i+1, min(i+72, len(rows))):
                        if re.match(r"^(?:fn|func|def|class)\s", rows[k]):
                            break
                        if len(rows[k]) <= 350 and alias[1] in IDENT.findall(rows[k]):
                            if rows[k].lstrip().startswith("return "):
                                yield 50, candidate, [k]
                                break
                            yield 50, candidate, decision(rows, k, indent)
            remaining -= len(rows)
            if remaining <= 0:
                break


PROPOSE = re.compile(r"\b(?:modify|add|implement|fix|update|change|proposal|replace|correct|patch)\b", re.I)
SETTING = re.compile(r"\b[a-zA-Z_]\w{2,68}\b")
INLINE = re.compile(r"^\s*(?:[-*+]\s+)?\x60([a-zA-Z_]\w{2,68})\x60(?:\s*[:,-]|\s+)")
SIMPLE = frozenset(("return", "class", "else", "break", "raise", "true", "false", "self",
                    "none", "elif", "except", "yield", "continue", "pass", "def", "with"))


def expectations(view, parser, query, changes):
    """Show the expectation together with a selected example, including
    module aliases and partial functions which can change its meaning."""
    words = parser["words"]
    options = set()
    tests = []
    for path, seen in view.seen.items():
        if not path.endswith(".py"):
            continue
        role = parser["role"](path)
        if role == "test":
            tests.append(path)
        elif role == "code" and changes:
            rows = view.sources[path][1]
            for i in sorted(seen):
                if len(rows[i]) <= 450 and not rows[i].lstrip().startswith("#"):
                    options.update(SETTING.findall(rows[i]))
    options = {v for v in sorted(options) if v.lower() not in SIMPLE and query.intersection(words(v))}
    if changes and options:
        tests.extend(p for p in sorted(view.sources) if p not in view.seen
                     and p.endswith(".py") and parser["role"](p) == "test")
    remaining = 400000
    for path in tests[:32]:
        lines = view.sources[path][1]
        seen = view.seen.get(path, set())
        size = sum(map(len, lines)) + len(lines)
        if size > min(remaining, 160000):
            continue
        remaining -= size
        if not seen and not any(options.intersection(SETTING.findall(row)) for row in lines if len(row) < 450):
            continue
        try:
            tree = ast.parse("\n".join(lines))
        except (RecursionError, SyntaxError, ValueError, OverflowError):
            continue
        aliases = {}
        for node in tree.body:
            if node.end_lineno - node.lineno > 3:
                continue
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for value in node.names:
                    aliases[value.asname or value.name] = node
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        aliases[target.id] = node
        groups = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                func = node.value.func
                if not isinstance(func, ast.Attribute) or not func.attr.startswith("assert"):
                    continue
            elif not isinstance(node, ast.Assert):
                continue
            block = list(range(node.lineno-1, node.end_lineno))
            if len(block) > 20 or sum(len(lines[k]) for k in block) > 1250:
                continue
            touched = bool(seen.intersection(block))
            settings = {x.arg for x in ast.walk(node) if isinstance(x, ast.keyword) and x.arg in options}
            if not touched and len(settings) < 2:
                continue
            score = (60 if touched else 39) + min(len(settings)*3, 12)
            for call in ast.walk(node):
                if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
                    continue
                site = aliases.get(call.func.id)
                if site is None:
                    continue
                if isinstance(site, ast.Assign):
                    score += 3
                    for ref in ast.walk(site):
                        extra = aliases.get(ref.id) if isinstance(ref, ast.Name) else None
                        if isinstance(extra, (ast.Import, ast.ImportFrom)):
                            block.extend(range(extra.lineno-1, extra.end_lineno))
                block.extend(range(site.lineno-1, site.end_lineno))
            groups.append((score, path, sorted(set(block))))
        # Avoid filling an evidence packet with near-identical test vectors.
        for item in sorted(groups, key=lambda item: -item[0])[:4]:
            yield item
    if not changes or not options:
        return
    remaining = 26000
    for path in sorted(view.sources, key=lambda p: (p not in view.seen, p.count("/"), p)):
        if parser["role"](path) != "text":
            continue
        rows = view.sources[path][1]
        for i, line in enumerate(rows[:remaining]):
            if len(line) > 600:
                continue
            name = INLINE.match(line)
            if name and name[1] in options:
                score = 49 + min(6, len(query.intersection(words(line))))
                yield score, path, [i]
        remaining -= len(rows)
        if remaining <= 0:
            break


def extend(sources, spans, task, parser, limit):
    """Supplement original spans without dropping any of them."""
    view = parser["Selection"](sources)
    for p, first, rows in spans:
        view.add(p, range(first-1, first-1+len(rows)), limit, blank=True)
    subject, query = parser["intent"](task)[:2]
    options = list(qualified(view, parser, query))
    options.extend(callees(view, parser, query))
    options.extend(bound(view, parser, query, subject))
    options.extend(decisions(view, parser, query))
    options.extend(expectations(view, parser, query, bool(PROPOSE.search(task))))
    neighbors = POSITION.search(task) and OUTLINE.search(task)
    for path, seen in view.seen.items():
        role = parser["role"](path)
        lines = sources[path][1]
        if role == "code":
            options.extend(continuation(view, path, seen, lines, parser, query))
            options.extend(around_code(view, path, seen, lines, parser, query))
        if role == "text":
            if neighbors:
                options.extend((score, path, indices) for score, indices in
                               neighbor_titles(lines, seen, query, parser))
            options.extend(around_text(view, path, seen, lines, parser, query))
    # For equal relevance prefer the smaller amount of additional text.
    def order(item):
        score, path, indices = item
        return (-score, len(indices), path, min(indices))
    for score, path, block in sorted(options, key=order)[:300]:
        if score < 14:
            break
        view.add(path, block, limit)
    # Retain actual whitespace between adjacent reads. A proposal may only
    # replace lines which were seen, including empty separators.
    for path, seen in sorted(view.seen.items()):
        lines = sources[path][1]
        active = sorted(seen)
        for left, right in zip(active, active[1:]):
            if 1 < right-left <= 4 and all(not lines[i].strip() for i in range(left+1, right)):
                view.add(path, range(left+1, right), limit, blank=True)
    return view.spans(), view.seen
