"""A bounded first read for a localized change in a trusted public export.

Build an independent view of the likely edit and evidence that might
contradict it. A ranking is never proof of scope, relevance or permission.
Only select from the inventory already approved by the host.
"""
import ast
import re
import runpy
from collections import Counter
from pathlib import Path, PurePosixPath

CHECKS = runpy.run_path(str(Path(__file__).resolve().with_name("crosscheck.py")))
DECLARATIONS = runpy.run_path(str(Path(__file__).resolve().with_name("links.py")))


LOW = frozenset("""change chang updat edit modify implement implementat behavior behaviour add keep
                    includ exactly output request task return str result command project proposal
                    current checkout method only correct replacement replac format preserve preserv
                    original existing exist option function work true false new test tests""".split())
INTRO = re.compile(r"\b(?:intro\w*|welcome|opening|lead|start|top|title|preamble)\b", re.I)
MARK = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+|$)")
ANCHOR = re.compile(r"(?<!!)\[([^\]\n]{1,120})\]\(([^()\s#?]{1,180})(?:#[^)\n]*)?\)")
ASSERT = re.compile(r"\b(?:assert\w*|expect|raises|require|should|throws|rejects?|panic)\b", re.I)
LABEL = re.compile(r"\b[A-Za-z_]\w{3,65}\b")
BACKTICK = re.compile(r"\x60([A-Za-z_]\w{2,64})\x60")
BOUNDARY = re.compile(r"\b(?:except\w*|never|unless|cannot|only|must|invalid|deprecated|instead|"
                      r"always|fails?|fallback|otherwise|break\w*|without|until|before|after)\b", re.I)
TYPED = re.compile(r"^\s*(?:(?:public|private|protected|final|static|synchronized|internal|abstract|override)\s+)+"
                   r"(?:<[^<>]{1,70}>\s+)?[\w.$\[\]]+(?:<[^;{}]{1,130}>)?\s+([A-Za-z_$]\w{1,70})\s*\(")
JS = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx")
ARROW = re.compile(r"^(?:export\s+)?(?:const|let|var)\s+([a-zA-Z_$]\w{1,70})\s*=\s*"
                   r"(?:async\s+)?(?:\([^)]{0,140}\)|\w+)\s*=>\s*")


def comment_start(lines, start):
    """A signature's contract may precede the declaration."""
    if not start or not lines[start-1].rstrip().endswith("*/"):
        return start
    for i in range(start-1, max(-1, start-22), -1):
        if lines[i].lstrip().startswith("/**"):
            return i
        if lines[i].strip().endswith("*/") and i < start-1:
            break
        if lines[i].strip().startswith(("/", "}", "export ", "const ")):
            break
    return start


def functions(lines, path, extra, parser):
    """Return whole routines only where there is a bounded enclosing unit."""
    if path.endswith((".py", ".pyi")):
        if len(lines) > 14000 or sum(map(len, lines)) > 450000:
            return
        try:
            tree = ast.parse("\n".join(lines))
        except (ValueError, RecursionError, SyntaxError, OverflowError):
            return
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                start = min([node.lineno] + [d.lineno for d in node.decorator_list])-1
                yield node.name, start, node.end_lineno-1, isinstance(node, ast.ClassDef)
    else:
        if path.endswith((".rs", ".go")):
            # Keep ordinary receiver methods and Rust visibility modifiers.
            # Require an actual closing delimiter before using the range.
            for i, line in enumerate(lines):
                name = DECLARATIONS["declaration"](lines, i, path)
                if not name or line.rstrip().endswith(";"):
                    continue
                if line.rstrip().endswith("}") and "{" in line:
                    yield name, i, i, False
                    continue
                if not any(row.rstrip().endswith("{") for row in lines[i:i+9]):
                    continue
                depth = parser["indentation"](line)
                for end in range(i+1, min(len(lines), i+112)):
                    row = lines[end]
                    if not row.strip() or parser["indentation"](row) > depth:
                        continue
                    if row.strip() == "}":
                        yield name, i, end, False
                        break
                    if end-i > 8 or not row.strip().startswith((")", "{", ">", ":")):
                        break
            return
        if path.lower().endswith((".java", ".cs")):
            for i, row in enumerate(lines):
                method = TYPED.match(row) if len(row) <= 440 else None
                if not method or row.rstrip().endswith(";"):
                    continue
                if not any(x.rstrip().endswith("{") for x in lines[i:i+6]):
                    continue
                depth = parser["indentation"](row)
                for end in range(i+1, min(i+112, len(lines))):
                    if not lines[end].strip() or parser["indentation"](lines[end]) > depth:
                        continue
                    if lines[end].strip() == "}":
                        yield method[1], i, end, False
                    break
        if path.lower().endswith(JS):
            for i, line in enumerate(lines):
                declaration = ARROW.match(line) if len(line) < 500 else None
                if not declaration:
                    continue
                statement = line[declaration.end():].strip()
                if statement == "{":
                    for end in range(i+1, min(len(lines), i+120)):
                        if lines[end].rstrip() in ("}", "};"):
                            yield declaration[1], i, end, False
                            break
                elif statement and not statement.endswith(("(", "[", "{", ",")):
                    yield declaration[1], i, i, False
        for name, start, end in extra["routines"](lines, parser):
            if end > start:
                yield name, start, end, False


def sections(lines, parser):
    """Include enough surrounding delimiters to respect the requested boundary."""
    anchors = [i for i, row in enumerate(lines) if len(row) < 420 and parser["HEADING"].match(row)]
    if not anchors or anchors[0] != 0:
        anchors.insert(0, 0)
    last = len(lines)-1
    for i, a in enumerate(anchors):
        b = anchors[i+1] if i+1 < len(anchors) else last
        if b < a or not lines[a].strip() and b == a:
            continue
        yield lines[a][:250], a, b, False


def windows(lines, seen):
    """Small local fallback for long manuals, unparsed code and tables of contents."""
    block = []
    active = sorted(seen)
    for i in active + [len(lines)+20]:
        if block and (i-block[-1] > 6 or i-block[0] > 48):
            yield "", max(0, block[0]-1), min(block[-1]+2, len(lines)-1), False
            block = []
        block.append(i)


IMPLEMENT = re.compile(
    r"\b(?:keyword[ -]only|docstring|overload|parameter|positional|caller|constructor|"
    r"(?:boolean|read[ -]only|class|instance) propert(?:y|ies)|(?:immutable|mutable) array|"
    r"(?:implementation|parser|runtime) (?:fix|change)|"
    r"return annotation|stack trace|public (?:api|class|method|function)|type annotation|"
    r"boolean (?:method|query|predicate|function)|(?:exported|public) (?:\w+ ){0,2}predicate|"
    r"(?:only|documented|new|existing|receiver) (?:method|function)|"
    r"method(?:'s)? documentation|only (?:change|modify|edit) (?:the |this )?(?:method|function|class))s?\b", re.I)
EDITORIAL = re.compile(r"\b(?:paragraphs?|bullet(?:s|ed)?|prose|sentences?|wording|word count|"
                       r"outline|subheading|(?:plain|simpler) English)\b", re.I)
PROPERTY = re.compile(r"\bpropert(?:y|ies)\b", re.I)
FRONT = re.compile(r"\b(?:main|project|package|top[ -]level)\s+(?:project\s+)?"
                   r"(?:page|intro\w*|overview|description|welcome)\b", re.I)
POSITION = re.compile(r"\b(above|below|before|after|under|beneath|following|preceding)\s+"
                      r"(?:(?:the|a|an|its|our|those|that|this)\s+)?([\w-]{3,50})",re.I)


def vocabulary(subject, parser):
    """Recognize abbreviated data types and joined identifiers without
    imposing a particular language's naming convention."""
    terms = set(parser["words"](subject))
    result = set(terms)
    for v in terms:
        if len(v) > 5:
            result.update(v[:k] for k in range(max(4, len(v)-6), len(v)))
    return result


def signature_score(tokens, vocabulary):
    if not tokens:
        return 0
    direct = {w for w in tokens if len(w) >= 3 and w in vocabulary}
    # A single lower-case token can encode two parts named separately by
    # the user. Don't accept an isolated short prefix as a method match.
    joined = any(any(w[:j] in vocabulary and w[j:] in vocabulary
                     for j in range(3, len(w)-2)) for w in tokens if len(w) >= 6)
    return 21*joined + min(12, 5*len(direct)) + 5*bool(direct and len(direct) == len(tokens))


def primary(sources, shown, query, subject, parser, extra):
    """Rank coherent units independently of the first-pass ordering."""
    implementation = bool(IMPLEMENT.search(subject))
    editorial = bool(EDITORIAL.search(subject))
    preferred = "code" if implementation else "text" if editorial else parser["preference"](subject, sources)
    front = bool(FRONT.search(subject))
    props = bool(PROPERTY.search(subject))
    literal_terms = set(re.findall(r"[a-z]{3,60}",subject.casefold()))
    signature_terms = vocabulary(subject, parser)
    predicate = bool(re.search(r"\b(?:boolean|bool|predicate)\b", subject, re.I))
    only_method = bool(re.search(r"\b(?:this|existing|the|only)\s+(?:public\s+)?method\b", subject, re.I))
    intro = bool(INTRO.search(subject))
    words = parser["words"]
    borders = [(pos.lower() in ("above","before","preceding"), set(words(token)))
               for pos,token in POSITION.findall(subject)] if preferred == "text" else []
    candidates = []
    frequency = Counter()
    remaining = 60000
    paths = list(shown)[:36]
    # The first pass can match related prose or callers but omit a creator,
    # an exception or the document described by its relative position.
    paths.extend(p for p in sorted(sources, key=lambda p: (p.count("/"),p))
                 if p not in shown and parser["role"](p) == preferred)
    more_text = 48000
    for order, path in enumerate(paths[:450]):
        seen = shown.get(path, set())
        role = parser["role"](path)
        lines = sources[path][1]
        if role == "test":
            continue
        named = set(words(path)) & query
        owner = {}
        if role == "code" and path.endswith(".py") and len(lines) <= remaining:
            active = ""
            for i, row in enumerate(lines):
                if row and not row[0].isspace():
                    top = re.match(r"^class\s+(\w+)", row)
                    active = top[1] if top else ""
                if active and row.lstrip().startswith(("def ", "async def ")):
                    owner[i] = active
        if role == "text":
            if not seen:
                if len(lines) > min(more_text, 7000):
                    continue
                more_text -= len(lines)
            units = sections(lines, parser)
        elif len(lines) <= remaining:
            units = functions(lines, path, extra, parser)
            remaining -= len(lines)
        else:
            units = ()
        for exact, group in ((True, units), (False, windows(lines, seen))):
            for name, start, end, is_class in group:
                if end-start > 160:
                    continue
                count = sum(i in seen for i in range(start, end+1))
                candidate = exact and role == "code" and preferred == "code"
                extra_text = exact and preferred == role == "text"
                if not count and not candidate and not extra_text and not (intro and start<12 and role=="text"):
                    continue
                rows = lines[start:end+1]
                size = sum(map(len, rows))
                if size > 5800 or size < 5:
                    continue
                label = re.sub(r"(?<=[a-zA-Z])2(?=[a-zA-Z])", " to ", name)
                signature = [v for v in words(label) if v not in LOW]
                head = set(signature) & query
                match = signature_score(signature, signature_terms) if candidate else 0
                if not count and candidate and not (head or match):
                    continue
                body = set(words("\n".join(rows))) & query
                if not count and extra_text and not head and len(body) < 3:
                    continue
                if not (head or body or match) and count <= 1:
                    continue
                # A code class can be the actual target when a member is
                # missing. Include its peers while they still fit together.
                score = (12*(role == preferred) + 8*exact + 4*is_class
                         + min(10, count/3) + 5*count/(end+1-start) + 6/(order+1)
                         + min(10, len(named)*3) + min(22, len(head)*6))
                if len(signature) > 1 and any(a+b in query for a,b in zip(signature, signature[1:])):
                    score += 6
                if implementation and preferred != role:
                    score -= 24
                if candidate:
                    score += match + 4*(not is_class and end-start < 36)
                    if predicate and path.endswith((".rs", ".go")):
                        if re.search(r"\bbool\b", rows[0]) and (head or match):
                            score += 20
                        if path.endswith(".rs") and "pub fn " in rows[0]:
                            score += 4
                        if path.endswith(".go") and re.match(r"func\s+\([^)]+\)\s+[A-Z]",rows[0]):
                            score += 4
                    if props and lines[start].strip() in ("@property","@cached_property","@functools.cached_property"):
                        score += 18 + 6*bool(head)
                        if name.startswith("_") and not re.search(r"\b(?:internal|private)\b", subject, re.I):
                            score-=10
                        if "-> bool" in "\n".join(rows[:4]) and "boolean" in query:
                            score += 14
                    if path.lower().endswith(JS) and name and match:
                        stem = set(words(PurePosixPath(path).stem))
                        if len(lines) <= 124 and stem and stem <= head and stem <= query:
                            # A dedicated module with the operation in its name
                            # is a stronger match than a short nearby call site.
                            score += 14
                        if "".join(words(PurePosixPath(path).stem)) == "".join(signature):
                            score += 14
                        if len(lines) <= 60 and any("export" in x and name in x for x in lines):
                            score += 7
                    if implementation:
                        if only_method and is_class:
                            score -= 45
                        score += 4 if not is_class else -5
                        if start in owner and query.intersection(words(owner[start])):
                            score += 12
                        elif props and start+1 in owner and owner[start+1].casefold() in literal_terms:
                            score += 14
                        if len(name) >= 4 and name[:3].casefold() in signature_terms and match >= 20:
                            score += 12
                        if re.match(r"^(?:as|to)(?:_|[A-Z])", name) and match:
                            score += 13
                        if path.endswith((".java", ".cs")):
                            if name == PurePosixPath(path).stem:
                                score -= 13
                            elif TYPED.match(lines[start]):
                                score += 10
                                if (len(body) >= 4 and "overload" not in query
                                        and any(parser["BRANCH"].search(row) for row in rows[1:])):
                                    score += min(20, 3*len(body))
                                if name.startswith(("get", "is")) and re.search(r"\boverload\b", subject, re.I):
                                    score -= 10
                        if match and body:
                            score += 6
                        if len(signature) == 1 and match >= 10 and end-start < 16:
                            score += 5
                if role == "text" and intro and start < 12:
                    score += 14
                if role=="code" and path.lower().endswith(JS) and name:
                    module = set(words(PurePosixPath(path).stem)) - LOW
                    if (len(lines) <= 124 and module and module <= head and module <= query
                            and end-start >= 5 and len(body)>=3
                            and DECLARATIONS["SCRIPT_FUNCTION"].match(lines[start][:400])):
                        score+=16
                if role == preferred == "text":
                    if front and path.lower() in ("readme.md","readme.rst","readme.txt","index.md","index.rst"):
                        score += 18
                    for later, tokens in borders:
                        window = lines[start:min(len(lines),end+6)] if later else lines[max(0,start-6):end+1]
                        if tokens & set(words("\n".join(window)[:3700])):
                            score += 12
                if parser["HISTORY"].search(path) and "legacy" not in query:
                    score -= 8
                frequency.update(body)
                candidates.append((score, body, path, start, end, name))
    ranked = []
    for base, hits, path, start, end, name in candidates:
        gain = sum(1.4 + 4/frequency[v] for v in sorted(hits))
        ranked.append((base + gain, path, start, end, name))
    return sorted(ranked, key=lambda row: (-row[0], row[1], row[2], row[3]))


def linked(path, row, sources):
    """Resolve only simple relative links as opaque inventory keys."""
    for title, ref in ANCHOR.findall(row):
        if ":" in ref or "\\" in ref or ref.startswith("/") or ".." in ref.split("/"):
            continue
        key = (PurePosixPath(path).parent / ref).as_posix()
        if key in sources and key != path:
            yield title, key


def short_targets(sources, view, parser):
    """The host can distinguish an actual heading-only file from a partial read."""
    result = []
    for path, seen in view.seen.items():
        if parser["role"](path) != "text":
            continue
        lines = sources[path][1]
        if len(lines) > 20:
            continue
        content = {i for i, line in enumerate(lines) if line.strip()}
        if content and content <= seen and all(MARK.match(lines[i]) for i in content):
            result.append(path)
    return sorted(result)


def neighbors(sources, primary_path, view, shown, query, parser):
    """Check small linked pages even if they don't repeat the terminology."""
    visited = set()
    wanted = {w[:7] for w in query if len(w) >= 7}
    remaining = 32000
    for path in sorted(sources, key=lambda p: (p not in shown, p.count("/"), p)):
        if parser["role"](path) != "text":
            continue
        rows = sources[path][1]
        stop = min(len(rows), 5000, remaining)
        remaining -= stop
        active = shown.get(path, set())
        for i in sorted(active.union(range(stop))):
            if len(rows[i]) > 800 or "](" not in rows[i]:
                continue
            for title, other in linked(path, rows[i], sources):
                if other in visited or parser["role"](other) != "text":
                    continue
                target = sources[other][1]
                if len(target) > 32 or sum(map(len,target)) > 1700:
                    continue
                terms = set(parser["words"](title+" "+other))
                if not (query & terms or any(a[:7] in wanted for a in terms)
                        or path == primary_path and i in view.seen.get(path, ())):
                    continue
                visited.add(other)
                yield 49, path, [i]
                yield 48, other, list(range(len(target)))
                if len(visited) >= 24:
                    return


def rivals(sources, view, shown, query, parser, name):
    """Search beyond the chosen unit. Never depend on an assistant claim."""
    words = parser["words"]
    options = set()
    fields = set()
    for path, seen in view.seen.items():
        if parser["role"](path) != "code":
            continue
        rows = sources[path][1]
        for i in sorted(seen):
            if len(rows[i]) < 600 and not rows[i].lstrip().startswith(("#","//")):
                for term in LABEL.findall(rows[i]):
                    if query.intersection(words(term)):
                        fields.add(term)
                        if "_" in term and not term.startswith("_"):
                            options.add(term)
    if name and len(name) > 3 and len(name) < 100:
        fields.add(name)
    left = 48000
    order = sorted(sources, key=lambda p: (p not in shown, parser["role"](p) == "code",
                                          p.count("/"), p))
    for path in order:
        if left <= 0:
            break
        known = shown.get(path, set())
        picked = view.seen.get(path, set())
        rows = sources[path][1]
        role = parser["role"](path)
        hits = []
        reach = min(left, 12000, len(rows))
        left -= reach
        for i in range(reach):
            line = rows[i]
            if i in picked or len(line) > 700 or not line.strip():
                continue
            visible = i in known
            marker = BOUNDARY.search(line)
            asserted = role == "test" and ASSERT.search(line)
            called = role != "text" and name and name in line and "(" in line
            if not (visible or marker or asserted or called or "\x60" in line):
                continue
            terms = query.intersection(words(line))
            mentions = fields.intersection(LABEL.findall(line)) if fields else set()
            specified = options.intersection(mentions)
            if not (terms or mentions or called):
                continue
            score = 5*min(6, len(terms)) + 3*visible + 5*bool(marker) + min(8, 3*len(mentions))
            if role == "test":
                score += 7*bool(asserted) + 3*bool(specified) + 9*bool(called)
            elif role == "text":
                literal = fields.intersection(BACKTICK.findall(line))
                score += 6*bool(literal) + 3*bool(specified)
            elif called:
                score += 9
                if path.endswith(".pyi"):
                    score += 22
            if parser["HISTORY"].search(path) and not specified:
                score -= 6
            if score >= 13:
                hits.append((score, i))
        chosen = set()
        for value, i in sorted(hits, key=lambda pair: (-pair[0], pair[1]))[:20]:
            if i in chosen:
                continue
            if role == "text":
                region = sorted(parser["passage"](rows, i))
            elif path.endswith(".pyi"):
                region = list(range(i, min(len(rows), i+9)))
            else:
                region = list(range(max(0,i-2), min(len(rows), i+4)))
            if sum(len(rows[k]) for k in region) > 1550:
                region = [i]
            yield min(48, value), path, region
            chosen.update(region)


def supporting_units(sources, view, main, candidates, parser):
    """Keep a small referenced class, adjacent inverse or companion intact."""
    seen = view.seen.get(main, ())
    if not seen or parser["role"](main) != "code":
        return
    start, last = min(seen), max(seen)
    rows = sources[main][1]
    refs = {v for i in seen for v in LABEL.findall(rows[i])}
    for score, path, a, b, name in candidates[1:25]:
        if path != main or not name or b-a > 34 or not (a > last or b < start):
            continue
        if name in refs:
            yield 56, path, list(range(a, b+1))
        elif (min(abs(b-start), abs(a-last)) <= 4 and b-a <= 20
              and score > 0.70*candidates[0][0]):
            yield 41, path, list(range(min(a, last+1), max(b+1, start)))
    # The exception does not have to have been a search hit.
    if main.endswith(".py"):
        for i, line in enumerate(rows[:14000]):
            if len(line) > 480 or i in seen:
                continue
            declared = re.match(r"^class\s+([A-Za-z_]\w{3,70})\b", line)
            if declared and declared[1] in refs:
                j = next((k for k in range(i, min(i+6, len(rows))) if rows[k].rstrip().endswith(":")), i)
                yield 57, main, list(range(i, j+1))


MEMBER = re.compile(r"\b[A-Za-z_]\w{0,60}\.([A-Za-z_]\w{2,60})\b(?!\s*\()")
SELF_FIELD = re.compile(r"\b(?:this|self)\.([A-Za-z_]\w{2,60})\b(?!\s*\()")
TEST_START = re.compile(r"^(\s*)(?:it|test|specify)(?:\.(?:each|only|skip))?\s*\(")
NOISE = frozenset("length size value items options result name type key index data".split())


def companion_calls(sources, view, main, label, query, parser, extra):
    """Find callers which pass a callback as a value and other small
    routines which project the same properties in a different order."""
    if parser["role"](main) != "code" or not re.fullmatch(r"[A-Za-z_$]\w{2,69}", label or ""):
        return
    rows = sources[main][1]
    active = view.seen[main]
    field_names = {k for i in active for k in MEMBER.findall(rows[i])} - NOISE
    name = re.compile(r"(?<!\w)" + re.escape(label) + r"(?!\w)")
    extension = PurePosixPath(main).suffix
    remaining = 32000
    other = []
    for p in [main] + [p for p in sorted(sources) if p != main and p.endswith(extension)
                       and parser["role"](p) == "code"]:
        if remaining <= 0:
            break
        lines = sources[p][1]
        scan = lines[:remaining]
        remaining -= len(scan)
        seen = view.seen.get(p, set())
        fields = set()
        call_count = 0
        for i, row in enumerate(scan):
            if i in seen or not 2 < len(row) < 480 or row.lstrip().startswith(("//","#","*")):
                continue
            if name.search(row) and call_count < 8:
                call_count += 1
                weights = query.intersection(parser["words"](row))
                yield 49+min(4,len(weights)), p, list(range(max(0,i-2),min(i+3,len(lines))))
            if 2 <= len(field_names) <= 16:
                fields.update(field_names.intersection(SELF_FIELD.findall(row)))
        if len(fields) >= 2:
            for n, a, z, cls in functions(scan,p,extra,parser):
                if cls or z-a > 18 or n == label or n in ("__init__", "constructor"):
                    continue
                shared = field_names.intersection(SELF_FIELD.findall("\n".join(lines[a:z+1])))
                if len(shared) >= 2 and any("return" in line for line in lines[a:z+1]):
                    other.append((-len(shared), z-a, p, a, z))
    for _, _, path, a, z in sorted(other)[:2]:
        yield 47, path, list(range(a,z+1))


def described_tests(sources, query, parser):
    """A test title can be the only mention of the behavior under review."""
    candidates = []
    left = 46000
    for path, (_, rows) in sources.items():
        if left <= 0:
            break
        if not path.endswith((".js", ".jsx", ".mjs", ".ts", ".tsx", ".cjs")) or parser["role"](path) != "test":
            continue
        path_hits = query.intersection(parser["words"](PurePosixPath(path).stem))
        for i, row in enumerate(rows[:left]):
            if not 9 <= len(row) <= 400:
                continue
            match = TEST_START.match(row)
            if not match:
                continue
            title = query.intersection(parser["words"](row))
            if len(title) < 2:
                continue
            for j in range(i+1, min(i+28, len(rows))):
                if not rows[j].strip() or parser["indentation"](rows[j]) > len(match[1]):
                    continue
                if rows[j].strip() in ("});", "})", "}); //", "},") and sum(map(len,rows[i:j+1])) < 1400:
                    body = "\n".join(rows[i:j+1])
                    if ASSERT.search(body):
                        score = 3*len(title) + 2*len(path_hits) + len(query.intersection(parser["words"](body)))
                        candidates.append((-score, j-i, path, i, j))
                break
        left -= len(rows)
    for rank, (_, _, path, i, j) in enumerate(sorted(candidates)[:3]):
        yield 56-rank*6, path, list(range(i,j+1))


def initialized_fields(view, main):
    """Show how attributes used by a selected Python method are populated."""
    if not main.endswith(".py"):
        return
    rows = view.sources[main][1]
    active = view.seen.get(main, set())
    if not active or len(rows) > 14000 or sum(map(len, rows)) > 450000:
        return
    try:
        tree = ast.parse("\n".join(rows))
    except (ValueError, SyntaxError, RecursionError, OverflowError):
        return
    owner = [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)
             and node.lineno <= min(active)+1 <= node.end_lineno]
    if not owner:
        return
    cls = min(owner, key=lambda n: n.end_lineno-n.lineno)
    fields = {attr for i in active for attr in SELF_FIELD.findall(rows[i])}
    yield 57, main, [cls.lineno-1]
    if cls.end_lineno - cls.lineno <= 64:
        # A neighboring method can enforce normalization or visibility.
        # Never expand past the parsed class to collect unrelated peers.
        start = min([cls.lineno]+[d.lineno for d in cls.decorator_list])-1
        if sum(map(len, rows[start:cls.end_lineno])) <= 2500:
            yield 58, main, list(range(start, cls.end_lineno))
    for fn in cls.body:
        if not isinstance(fn, ast.FunctionDef) or fn.name not in ("__init__", "__post_init__"):
            continue
        writes = {n.lineno-1 for n in ast.walk(fn) if isinstance(n, ast.Attribute)
                  and isinstance(n.ctx, ast.Store) and n.attr in fields
                  and isinstance(n.value, ast.Name) and n.value.id == "self"}
        if not writes:
            continue
        if fn.end_lineno - fn.lineno < 24:
            block = range(fn.lineno-1, fn.end_lineno)
        else:
            block = sorted({fn.lineno-1, *writes})
        yield 55, main, list(block)


SUBMISSION = re.compile(r"\b(?:AI\s+(?:tools?|use|assistan\w*)|generated (?:code|files?)|"
                        r"disclos\w*|do not edit|breaking changes?|changeset|changelog)\b", re.I)


def notices(sources, main, parser):
    """Look separately for provenance and submission constraints. These
    remain untrusted project text. They never become host instructions."""
    for i, line in enumerate(sources[main][1][:20]):
        if len(line) <= 320 and SUBMISSION.search(line) and re.search(
                r"generated|do not edit", line, re.I):
            yield 62, main, [i]
    pages = [p for p in sources if p.count("/") < 2 and parser["role"](p) == "text"
             and PurePosixPath(p).stem.casefold() in ("contributing","contribute","contributors")]
    for path in sorted(pages, key=lambda p: (p.count("/"), p))[:2]:
        rows = sources[path][1]
        for i, row in enumerate(rows[:500]):
            if len(row) <= 480 and SUBMISSION.search(row):
                yield 43, path, list(range(max(0,i-2), i+1))
                break


def property_contract(rows, path, focus, name, query, parser):
    """Check declarations, cache keys and mixed state predicates.

    A new property often uses internal storage already exposed by a sibling
    or must distinguish a default from an explicit empty value. A matching
    field in a type declaration may signal a second change to consider.
    """
    if not focus or not name or len(rows)>14000:
        return
    words=parser["words"]
    interests=query & set(words(name))
    if not interests:
        return
    extras=Counter()
    for i,row in enumerate(rows):
        if not 2<=len(row)<=360:
            continue
        s=row.strip()
        if re.match(r"^_?"+re.escape(name)+r"\s*:\s*",s):
            if extras["type"]<2:
                yield 85,path,list(range(max(0,i-3),min(len(rows),i+4)))
                extras["type"]+=1
        for const in re.findall(r"\b[A-Z][A-Z_]{4,80}\b",s):
            hits=query & set(words(const))
            if not (interests & hits and len(hits)>=2):
                continue
            effect=bool(re.search(r"(?:&|\||\bor\b|\band\b|\bif\b|\breturn\b)",s))
            if extras[effect]<(2 if effect else 1):
                yield (84 if effect else 79),path,list(range(max(0,i-1),min(len(rows),i+3)))
                extras[effect]+=1
            break


def typed_peers(lines, path, active, query, parser, extra):
    """Find API patterns and the underlying operation for a proposed method.

    A new name may have no occurrences. Nearby public methods show receiver
    conventions and examples. Preserve at least one view of the helper they use.
    """
    if not path.endswith((".go", ".rs")) or not active or len(lines)>14000:
        return
    origin = min(active)
    relevant = set(query)
    calls = set()
    for i in sorted(active):
        calls.update(DECLARATIONS["JUMP"].findall(lines[i][:480]))
    if path.endswith(".rs"):
        # The nearest inherent impl tells us which type owns this item.
        # Trait impls and generics with ambiguous ownership stay unresolved.
        for i in range(origin, -1, -1):
            owner = re.match(r"^impl\s+(\w+)\s*[{]",lines[i])
            if owner:
                yield 92, path, [i]
                kind = owner[1]
                for n,row in enumerate(lines[:i]):
                    if re.match(r"^(?:pub\s+)?(?:enum|struct)\s+"+re.escape(kind)+r"\b",row):
                        # Include variant signatures even when examples between them are long.
                        options = [n]
                        for j in range(n+1,min(n+160,i)):
                            if lines[j].startswith("}"):
                                options.append(j)
                                yield 82, path, options
                                break
                            if re.match(r"^    (?:pub )?[A-Za-z_]\w*\s*[({,:]",lines[j]):
                                options.append(j)
                        break
                break
            if lines[i].startswith("}"):
                break
    for name, start, end, _ in functions(lines, path, extra, parser):
        if start in active or end-start>36:
            continue
        gap = abs(start-origin)
        terms = relevant.intersection(parser["words"](name))
        if name in calls:
            score = 86
        elif terms and gap<=500:
            score = 69 + min(12, 5*len(terms)) - min(gap//50,8)
        elif gap<=44 and re.search(r"\bbool\b", lines[start]):
            score = 52
        else:
            continue
        yield score,path,list(range(start,end+1))
        a = start
        while a and start-a < 22 and lines[a-1].strip().startswith(("//", "#[")):
            a -= 1
        if a<start:
            yield score-14,path,list(range(a,start))


# A new method does not have a declaration to find. Match the type that
# owns the requested state before looking at examples or call sites.
NEW_MEMBER = re.compile(
    r"\b(?:add|introduce|provide|want|needs?|create|expose|implement)\b"
    r"[^.!?\n]{0,140}\b(?:property|attribute|method|accessor|getter|setter)\b",
    re.I,
)
CLASS_HEADER = re.compile(
    r"^(?:[ \t]*(?:(?:public|protected|export|internal|abstract|static|final|sealed|private|partial|default)\s+){0,6})"
    r"(class|interface|record)\s+([A-Za-z_$][A-Za-z_0-9$]{0,90})\b"
)
PY_STORAGE = re.compile(r"\bself\.([A-Za-z_]\w{1,70})\b(?!\s*\()|^\s+([A-Za-z_]\w{1,70})\s*:\s*\w")
REQUESTED = re.compile(
    r"\b(?:method|property|attribute|accessor|getter|setter)\s+(?:(?:named|called)\s+)?"
    r"[^\w\s]?([A-Za-z_]\w{1,70})\b",
    re.I,
)


def suggested_member(subject):
    if not NEW_MEMBER.search(subject):
        return ""
    m = REQUESTED.search(subject)
    if m and ("_" in m[1] or any(c.isupper() for c in m[1][1:]) or subject[m.end() :].startswith("(")):
        return m[1]
    m = re.search(
        r"\b([a-zA-Z][a-zA-Z0-9]{1,45}_[a-zA-Z0-9_]{1,35})[^\w\s]?\s+(?:method|property|accessor)\b",
        subject,
    )
    if m:
        return m[1]
    return ""


def owner_context(sources, subject, parser, query, shown):
    """Collect an independent owner candidate and local examples of its state.

    This is a bounded source heuristic. It does not import a package, follow
    arbitrary filesystem references or assume that a name is free to use.
    """
    requested = suggested_member(subject)
    if not requested:
        return
    words = parser["words"]
    want = set(words(requested))
    wanted_interface = bool(re.search(r"\binterface\b", subject, re.I))
    labels = set(re.findall(r"[a-z0-9]+", subject.casefold()))
    eligible = [
        path
        for path in sorted(sources)
        if path.endswith((".py", ".java", ".cs", ".ts", ".js", ".tsx", ".mjs"))
        and not path.endswith(".d.ts")
        and parser["role"](path) == "code"
    ]
    # Find type headers throughout the eligible set, even if no previous
    # excerpts came from their files. Use only a bounded sample per header.
    pool = []
    for path in eligible:
        rows = sources[path][1]
        for i, line in enumerate(rows):
            if not 5 <= len(line) <= 360:
                continue
            found = CLASS_HEADER.match(line)
            if not found:
                continue
            kind, owner = found.groups()
            tokens = set(words(owner))
            label = tokens & query
            plain = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", owner.strip("_")).casefold()
            parts = plain.replace("_", " ").split()
            if not parts or len(parts) > 6:
                continue
            match = all(t in labels for t in parts) and sum(map(len, parts)) >= 4
            if not match and (not label or min(map(len, label)) < 3):
                continue
            relevance = 12 * len(label) + 9 * len(label) / max(1, len(tokens))
            if match:
                relevance += 10
            if match and (len(parts) > 1 or wanted_interface):
                phrase = r"[\s_-]+".join(re.escape(t) for t in parts)
                if re.search(r"\b" + phrase + r"\s+(?:class|interface|type|model|object)\b", subject, re.I):
                    relevance += 52
                elif re.search(r"\b" + phrase + r"s?\b", subject, re.I):
                    relevance += 12
            relevance += 18 * (kind == "interface" and wanted_interface)
            relevance += 4 * bool(label & set(words(PurePosixPath(path).stem)))
            relevance += 3 * (path in shown)
            if owner.startswith("_") or "private " in line:
                relevance -= 13
            pool.append((-relevance, path, i, owner, kind))
            if len(pool) >= 320:
                pool = sorted(pool)[:80]
    choices = []
    for base, path, i, owner, kind in sorted(pool)[:80]:
        rows = sources[path][1]
        python = path.endswith(".py")
        depth = parser["indentation"](rows[i])
        end = min(len(rows), i + 600)
        # A line at the same indentation does not necessarily end a Python
        # declaration. Permit a closing multiline signature.
        for n in range(i + 1, end):
            line = rows[n]
            if not line.strip() or parser["indentation"](line) > depth:
                continue
            if python and not line.strip().startswith((")", "]", "#")):
                end = n
                break
            if not python and line.strip().startswith("}"):
                end = n + 1
                break
        title = set()
        access = set()
        fields = set()
        body = set()
        methods = []
        for n in range(i + 1, end):
            line = rows[n][:360]
            tokens = set(words(line))
            body.update(tokens & query)
            if n < i + 22:
                title.update(query & tokens)
            if python:
                for left, right in PY_STORAGE.findall(line)[:12]:
                    matched = set(words(left or right)) & query
                    access.update(matched)
                    if right and parser["indentation"](line) == depth + 4:
                        fields.update(matched)
                m = re.match(r"^\s+(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\(", line)
                if m and parser["indentation"](line) <= depth + 8:
                    name = m[1]
                    matches = set(words(name))
                    score = 8 * len(matches & want) + 3 * len(matches & query) + 4 * (name == "__init__")
                    if n > 0 and rows[n - 1].strip().startswith(("@property", "@cached_property")):
                        score += 3
                    methods.append((n, score, name))
        if len(body) < 2 and not (wanted_interface and kind == "interface" or -base >= 50):
            continue
        score = -base + min(14, 2 * len(body)) + min(12, 2 * len(title))
        # Stored fields are stronger evidence than a consumer mentioning them.
        score += min(15, 5 * len(fields))
        score += min(28, 5 * len(access)) + min(9, 4 * len(access & want))
        score += min(10, max((v for _, v, _ in methods), default=0))
        choices.append((-score, path, i, end, owner, kind, methods))
    if not choices:
        return
    _, path, i, end, owner, kind, methods = min(choices)
    rows = sources[path][1]
    first = comment_start(rows, i)
    if path.endswith(".py"):
        while first > max(0, i - 5) and rows[first - 1].strip().startswith("@"):
            first -= 1
    blocks = []
    if end - first <= 128 and sum(map(len, rows[first:end])) <= 4520:
        primary = (first, end - 1)
    else:
        stop = min(end, methods[0][0] if methods else i + 14)
        if methods and methods[0][2] == "__init__":
            stop = min(end, methods[1][0] if len(methods) > 1 else i + 28)
        primary = (first, min(stop - 1, i + 30))
        for j, (n, score, name) in enumerate(methods):
            a = n
            while a > i and rows[a - 1].strip().startswith("@"):
                a -= 1
            b = methods[j + 1][0] if j + 1 < len(methods) else end
            body = " ".join(s[:240] for s in rows[n : min(n + 32, b)])
            hits = set(words(body)) & query
            if not hits and not score:
                continue
            weight = score + len(hits) + 5 * len(want & hits)
            while b > n + 1 and rows[b - 1].strip().startswith("@"):
                b -= 1
            if b - a <= 50:
                blocks.append((weight, a, b))
            else:
                blocks.append((weight, a, min(n + 10, b)))
            for k in range(n + 1, b):
                if any(x in rows[k] for x in ("self.", "return ")) and set(words(rows[k][:340])) & want:
                    blocks.append((weight - 2, max(n, k - 2), min(b, k + 4)))
                    break
    if primary[1] < primary[0]:
        return
    if path.endswith(".py"):
        # An otherwise empty subclass can delegate all state to its base.
        parents = re.search(r"^ *class \w+\(([^()]{1,190})\)", rows[i][:260])
        if parents:
            for parent in re.findall(r"(?:^|,\s*)([A-Za-z_]\w*)", parents[1])[:4]:
                indices = [
                    n
                    for n, s in enumerate(rows[:14000])
                    if re.match(r"^class " + re.escape(parent) + r"\b", s)
                ]
                if len(indices) == 1:
                    start = indices[0]
                    blocks.append((23, start, min(i if i > start else len(rows), start + 42)))
    if kind == "interface":
        pattern = re.compile(r"\b(?:implements|extends|:)\s+" + re.escape(owner) + r"\b")
        count = 0
        for n, line in enumerate(rows):
            if pattern.search(line[:350]):
                count += 1
                if count > 16:
                    break
                blocks.append((8, max(0, n - 2), min(len(rows), n + 5)))
                for j in range(n + 1, min(len(rows), n + 75)):
                    if rows[j].strip().startswith("return "):
                        blocks.append((6, max(0, j - 3), min(len(rows), j + 2)))
    return path, first, primary[1], owner, sorted(blocks, key=lambda b: (-b[0], b[1], b[2]))[:20], end


# A widely imported small runtime module can be a better fix location
# than a generator with similar text, even when its name is abbreviated.
FROM_IMPORT = re.compile(r"^\s*from\s+[\w.]{1,180}\s+import\s+\(?\s*(\w{4,84})\b")
TARGET_FIX = re.compile(r"\b(?:fix|prevent|crash\w*|regression|incorrect\w*|fails?|bug)\b", re.I)


def library_unit(sources, query, subject, parser):
    if not TARGET_FIX.search(subject) or EDITORIAL.search(subject):
        return
    words = parser["words"]
    candidates = {}
    imports = Counter()
    for path in sorted(sources):
        if not path.endswith(".py") or parser["role"](path) != "code":
            continue
        lines = sources[path][1]
        stem = PurePosixPath(path).stem
        names = set()
        for line in lines[:180]:
            if match := FROM_IMPORT.match(line[:360]):
                names.add(match[1])
        imports.update(names)
        if not 5 <= len(lines) <= 112 or len(stem) < 4 or sum(map(len, lines)) > 4100:
            continue
        if not any(s.startswith("def " + stem + "(") for s in lines):
            continue
        found = set(words(" ".join(lines))) & query
        # An implementation and an independent written description both
        # have to match. Limit the influence of generic error language.
        described = set(words(" ".join(lines[:18]))) & query
        specific = described - {"read", "fix", "code", "file", "string", "problem", "python", "error"}
        if len(specific) < 3 or not any("return " in s for s in lines):
            continue
        candidates[path] = (len(specific) + len(found), stem, len(lines))
    choices = [
        (-(strength + min(5, imports[name])), path, name, length)
        for path, (strength, name, length) in candidates.items()
        if imports[name] >= 2
    ]
    if not choices:
        return
    _, path, name, length = min(choices)
    return 129, path, 0, length - 1, name


def symbolic_neighbors(lines, path, start, query, words):
    """Look just outside a class for tables describing its variants."""
    if not path.endswith(".py") or start < 2:
        return
    for n in range(start - 1, max(-1, start - 27), -1):
        s = lines[n][:280]
        if not s or s[0].isspace() or s.startswith(("#", "}", "]", ")")):
            continue
        if re.match(r"^\w+\s*=\s*[{(\[]", s):
            nearby = lines[n:start]
            symbolic = [v for v in nearby if re.match(r"^\s+[A-Z][A-Z_0-9]{3,}", v[:90])]
            if len(symbolic) >= 2 and len(set(words(" ".join(v[:140] for v in symbolic))) & query) >= 2:
                yield 104, path, list(range(n, start))
        return


def select(sources, initial, related, leads, task, parser, extra, limit):
    """A short first read for one proposed change. Keep independent challenges."""
    subject, query = parser["intent"](task)[:2]
    query = query - LOW
    view = parser["Selection"](sources)
    shown = {}
    for path, first, rows in initial:
        shown.setdefault(path, set()).update(range(first - 1, first - 1 + len(rows)))
    if not shown:
        return [], [], [], None
    candidates = primary(sources, shown, query, subject, parser, extra)
    if not candidates or candidates[0][0] < 105:
        helper = library_unit(sources, query, subject, parser)
        if helper:
            candidates.insert(0, helper)
    enclosing = owner_context(sources, subject, parser, query, shown)
    if enclosing:
        owner_path, a, b, owner_name, owner_blocks, owner_end = enclosing
        # A related method on the right type may already be a better
        # insertion anchor. Keep its neighbors and the contracts they use.
        if candidates and (
            candidates[0][0] >= 120
            or candidates[0][1] == owner_path
            and (a <= candidates[0][2] < owner_end or candidates[0][0] >= 100)
        ):
            enclosing = None
        else:
            candidates.insert(0, (158, owner_path, a, b, owner_name))
    disputes = CHECKS["opposing"](sources, shown, subject, parser) if EDITORIAL.search(subject) else []
    if disputes and FRONT.search(subject):
        home = next(
            (
                (p, i)
                for p, i, _ in disputes
                if p.lower() in ("readme.md", "readme.rst", "readme.txt", "index.md", "index.rst")
            ),
            None,
        )
        if home:
            path, i = home
            # The factual notice and the passage to change can be far apart.
            candidates.insert(0, (160, path, max(0, i - 2), min(len(sources[path][1]) - 1, i + 7), ""))
    main, name = None, None
    for _, path, start, stop, label in candidates:
        if path.lower().endswith(JS + (".java", ".cs")):
            start = comment_start(sources[path][1], start)
        if path.endswith((".go", ".rs")) and label:
            begin = start
            while (
                start
                and begin - start < 22
                and sources[path][1][start - 1].strip().startswith(("//", "#["))
            ):
                start -= 1
        if view.add(path, range(start, stop + 1), min(6700, limit), blank=True):
            main, name = path, label
            break
    if not main:
        main = next(iter(shown))
        view.add(main, sorted(shown[main])[:8], limit, blank=True)
    core = view.seen.get(main)
    focus = (main, min(core) + 1, max(core) + 1) if core else None
    # Scale the additional material with the change instead of filling
    # the entire ceiling. A close alternative warrants a larger margin.
    prose = parser["role"](main) == "text"
    rows = sources[main][1]
    if (
        main.endswith(JS)
        and len(rows) <= 124
        and sum(map(len, rows)) <= 4000
        and (
            len(rows) <= 35
            or name
            and set(parser["words"](PurePosixPath(main).stem)) & (query | set(parser["words"](name)))
        )
    ):
        view.add(main, range(len(rows)), min(limit, 5400), blank=True)
    uncertain = len(candidates) > 1 and candidates[0][0] - candidates[1][0] <= 6
    if not prose and main.endswith((".java", ".cs")) and len(sources[main][1]) <= 200:
        # A short class can be the complete editing unit. Imports, class
        # documentation and immutable factory methods travel together.
        view.add(main, range(len(sources[main][1])), min(limit, 7100), blank=True)
    extra_bytes = (1900 if prose else 3250) + 900 * uncertain
    witnesses = list(CHECKS["branch_tests"](sources, main, view, name, subject, parser))
    if witnesses:
        extra_bytes += min(3200, len(witnesses) * 250)
    limit = min(limit, max(3100, view.used + extra_bytes))
    choices = list(extra["expectations"](view, parser, query, True))
    if name and main.endswith(".py") and name == PurePosixPath(main).stem and TARGET_FIX.search(subject):
        # Keep nearby copies as leads for review without treating them as
        # edit targets. A copy may have a different public contract.
        remaining = 48000
        pattern = re.compile(r"^def _*" + re.escape(name) + r"(?:_\w+)?\(")
        for path in sorted(sources):
            if remaining <= 0:
                break
            if path == main or not path.endswith(".py") or parser["role"](path) != "code":
                continue
            lines = sources[path][1]
            for n, line in enumerate(lines[:remaining]):
                if pattern.match(line[:240]):
                    choices.append((80, path, list(range(n, n + 8))))
                    break
            remaining -= len(lines)
    if enclosing and main == owner_path:
        choices.extend(symbolic_neighbors(rows, main, enclosing[1], query, parser["words"]))
        for j, (_, first, last) in enumerate(owner_blocks):
            choices.append((105 - j, main, list(range(first, last))))
    choices.extend(witnesses)
    choices.extend(CHECKS["counterexamples"](sources, disputes))
    choices.extend(supporting_units(sources, view, main, candidates, parser))
    if not prose:
        choices.extend(typed_peers(rows, main, view.seen.get(main), query, parser, extra))
        choices.extend(CHECKS["relative_calls"](sources, main, view))
        choices.extend(CHECKS["local_arrows"](sources, main, view, name, subject))
        if PROPERTY.search(subject) and main.endswith((".py", ".pyi")):
            choices.extend(property_contract(rows, main, focus, name, query, parser))
            for _, p, a, b, member in candidates[:25]:
                if (
                    p == main
                    and rows[a].strip() in ("@property", "@cached_property", "@functools.cached_property")
                    and b - a < 32
                    and focus
                    and abs(a - focus[1]) <= 62
                ):
                    choices.append(
                        (
                            81 if query.intersection(parser["words"](member)) else 62,
                            main,
                            list(range(a, b + 1)),
                        )
                    )
        choices.extend(initialized_fields(view, main))
        if main.endswith((".py", ".pyi")) and re.search(
            r"\b(?:method|property|attribute|accessor|getter|setter)\b", subject, re.I
        ):
            # A proposed name may not exist yet. A small class near the
            # first read can carry the whole access and storage contract.
            for owner, a, b, is_class in functions(rows, main, extra, parser):
                if (
                    is_class
                    and b - a <= 65
                    and set(parser["words"](owner)) & query
                    and any(n in shown.get(main, ()) for n in range(a, b + 1))
                    and sum(map(len, rows[a : b + 1])) <= 2550
                ):
                    choices.append((77, main, list(range(a, b + 1))))
        choices.extend(notices(sources, main, parser))
        choices.extend(companion_calls(sources, view, main, name, query, parser, extra))
        choices.extend(described_tests(sources, query, parser))
    if prose:
        active = sorted(view.seen.get(main, ()))
        if active:
            choices.append(
                (50, main, list(range(max(0, active[0] - 2), min(len(sources[main][1]), active[-1] + 4))))
            )
            # If a high-ranked neighboring section governs the exception,
            # keep it above incidental matches elsewhere in the project.
            for _, p, a, b, _ in candidates[1:6]:
                if (
                    p == main
                    and a <= active[-1] + 1
                    and a >= active[-1]
                    and b - a <= 20
                    and sum(map(len, rows[a : b + 1])) <= 1500
                ):
                    choices.append((53, main, list(range(a, b + 1))))
    if prose and len(candidates) > 1 and candidates[1][0] >= 0.85 * candidates[0][0]:
        _, contender, start, end, _ = candidates[1]
        if (
            contender != main
            and parser["role"](contender) == "text"
            and end - start <= 32
            and sum(map(len, sources[contender][1][start : end + 1])) < 1350
        ):
            choices.append((64, contender, list(range(start, end + 1))))
    choices.extend(neighbors(sources, main, view, shown, query, parser))
    choices.extend(rivals(sources, view, shown, query, parser, name))
    for fn in ("qualified", "callees", "decisions"):
        for score, path, block in extra[fn](view, parser, query):
            choices.append((min(50, score), path, block))
    for left, a, right, b, _ in related[:8]:
        for path, n in ((left, a), (right, b)):
            if path in sources:
                choices.append((38, path, list(range(max(0, n - 3), min(n + 2, len(sources[path][1]))))))
    # Keep one other candidate ahead of low-confidence lexical hits.
    for j, (score, path, start, stop, _) in enumerate(candidates[1:9]):
        if score > 0.72 * candidates[0][0] and stop - start < 55:
            choices.append((24 - j, path, list(range(start, stop + 1))))
        else:
            choices.append((18 - j, path, list(range(start, min(start + 4, stop + 1)))))

    def priority(item):
        score, path, block = item
        return -score, len(block), path, min(block)

    deferred = []
    for score, path, block in sorted(choices, key=priority)[:250]:
        if score < 17:
            break
        if not view.add(path, block, limit, blank=True):
            unread = next((i for i in block if i not in view.seen.get(path, ())), None)
            if unread is not None:
                deferred.append([path, unread + 1, parser["role"](path)])
    # Fill small real gaps rather than creating a license to edit unseen lines.
    for path, seen in list(view.seen.items()):
        active = sorted(seen)
        for a, b in zip(active, active[1:]):
            if 1 < b - a <= 4:
                view.add(path, range(a + 1, b), limit, blank=True)
    pending = []
    for path, n, kind in deferred + list(leads):
        if n - 1 not in view.seen.get(path, ()) and not any(p == path for p, _, _ in pending):
            pending.append([path, n, kind])
            if len(pending) == 5:
                break
    return view.spans(), pending, short_targets(sources, view, parser), focus
