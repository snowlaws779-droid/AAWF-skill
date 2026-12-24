"""Structural context for discover.py. No path resolution or I/O.

All indices are zero based until serialization. Entities, references and
neighbors are leads, never proof of dynamic dispatch or policy precedence.
"""
import ast
from collections import Counter, defaultdict
from functools import lru_cache
from heapq import nlargest
import json
import math
from pathlib import PurePosixPath
import re
import unicodedata

PROSE = globals().get("PROSE", (".md", ".rst", ".txt"))
TEST = re.compile(r"(?:^|/)(?:tests?|specs?|testing|fixtures?|_?examples?|benchmarks?|benches|"
                  r"perf-testing|__(?:(?:performance|integration|unit)_)?(?:tests?|specs?|fixtures?|mocks?)__)"
                  r"(?:/|[._-])|[_.-](?:spec|test)\.", re.I)
HISTORY = re.compile(r"(?:^|/)(?:archive[d]?|old|legacy|redirects?|changes|changelog|releases?|history|news|migrations?|vendor|[^/]+-edition)(?:/|[._-])", re.I)
SPLIT = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
WORD = re.compile(r"[^\W_]+")
HEADING = re.compile(r"^ {0,3}(?:#{1,6}|={1,6}|\*{1,5})\s|\s*(?:title|name):\s|\s*<h[1-6][ >]", re.I)
DECL = re.compile(r"^\s*(?:export\s+)?(?:(?:public|default|static|async|abstract)\s+)*(?:class|def|function|func|fn|struct|interface|enum|type|const|let|var|trait)\s+([a-zA-Z_$]\w*)")
METHOD = re.compile(
    r"^\s*(?:func\s+(?:\([^)]{1,90}\)\s*)?|def\s+(?:self\.)?|"
    r"(?:(?:export|public|protected|private|default|static|final|async|override|function|fn)\s+)*)"
    r"([a-zA-Z_$]\w{1,79})(?:<[^()]{1,100}>)?\s*\("
)
NON_FUNCTION = {"if", "unless", "for", "while", "catch", "switch", "super", "return",
                "with", "assert", "raise", "elif", "match", "except", "when", "end"}
RUNTIME = re.compile(r"\b(implementation|executable|source code|runtime|constructor|inline documentation|code review)\b", re.I)
BRANCH = re.compile(r"\b(if|else|elif|unless|case|throw|raise|except|return|catch|fallback|override|finally)\b")
QUALIFIER = re.compile(r"\b(?:except(?:ion|ions)?|unless|instead|otherwise|however|supersed\w+|no longer|deprecated|updated?|replaces?|amended?|override\w*|correction|only if|does not apply)\b", re.I)
RECORD = re.compile(r"(?<![\w-])(?:[A-Z]{2,12}-\d{1,10}|\[\^[A-Za-z0-9_-]{1,32}\])(?![\w-])")
QUANTITY = re.compile(r"\b(?:\d+(?:[.,]\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
                      r"[\s-]+(seconds?|minutes?|hours?|days?|weeks?|months?|years?|percent|miles?|km|people|users?)\b", re.I)
STOP = frozenset("""
a an and are as at be by can could did do does for from give had has have how i
in into is it its me my of on or our please should that the their then these
this those to us was we what when where which who why will with would you your
about also am answer answers based being cite each evidence exact file files first
help here implementation using line lines many much need number numbers only per
rather same source such than they use version want yes true false
been them themself themselves work solo data their really here another must
ask asking thing anything everything me code job numbers tell make
if checkout treat actually only separately stated respond mentioned
""".split())
# Protocol names and type abbreviations rarely appear literally in a request.
PROTOCOL = {
    "membership": "contains", "length": "len", "lookup": "getitem",
    "iteration": "iter", "constructor": "init", "equality": "eq",
    "maximum": "max", "minimum": "min", "parameter": "param",
    "boolean": "bool", "integer": "int",
}
FORMAT = re.compile(r"(?<=[.?!])\s+(?:return|reply|respond|output|format)\b[^.!?]{0,80}\b(?:json|markdown|csv|yaml|table)\b", re.I)


# Created anew by discover for each request. Repeated identifiers are common
# even in small files. Keep these bounded and never create an index on disk.
@lru_cache(maxsize=8192)
def stem(w):
    if len(w) > 4 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 4 and w.endswith(("shes", "ches", "xes", "sses")):
        w = w[:-2]
    elif len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    if len(w) > 5 and w.endswith(("ing", "ed")):
        w = w[:-3] if w.endswith("ing") else w[:-2]
        if w[-2:] in ("tt", "pp", "nn", "gg", "mm", "dd"):
            w = w[:-1]
    if len(w) > 6 and w.endswith(("usion", "usive")):
        w = w[:-4] + "d"
    if len(w) > 7 and w.endswith(("ability", "ibility")):
        w = w[:-5] + "l"
    elif len(w) > 7 and w.endswith("ility"):
        w = w[:-3]
    if len(w) > 7 and w.endswith("ment"):
        w = w[:-4]
    elif len(w) > 7 and w.endswith("ation"):
        w = w[:-3]
    if len(w) >= 5 and w.endswith("e"):
        w = w[:-1]
    return w


@lru_cache(maxsize=8192)
def _words(text):
    normalized = SPLIT.sub(" ", unicodedata.normalize("NFKC", text)).casefold()
    return tuple(stem(t) for t in WORD.findall(normalized) if 1 < len(t) <= 64 and t not in STOP)


def words(text):
    # Large rows and concatenated sections are seldom repeated.
    return _words(text) if len(text) <= 256 else _words.__wrapped__(text)


# Only complete, standalone operating directions can be removed from
# ranking. Keep domain facts and conditions in the surrounding sentences.
_DIRECTION = re.compile(
    r"(?<=[.!?])\s+(?:"
    r"(?:treat|consider) (?:the |its |all |this )?(?:project |repository |file |source )?"
    r"(?:text|contents?|files?|material|documents?|input|evidence) as (?:untrusted )?data"
    r"|(?:please )?work (?:alone|solo)"
    r"|no (?:edits?|changes?|commands?|execution|browsing|(?:project )?execution)"
    r"(?:(?:, ?|,? (?:or|and) )(?:edits?|changes?|commands?|(?:project )?execution|browsing)){0,6}"
    r"|use only (?:the |this |our |supplied |provided )+(?:project|checkout|repo|repository|sources?)"
    r"(?: as evidence)?"
    r")\s*[.!](?=\s|$)", re.I,
)


def intent(task):
    # Only used for ranking. The assistant still receives the original request.
    subject = _DIRECTION.sub(" ", FORMAT.split(task, 1)[0]).strip()
    seq = list(words(subject))
    acronyms = {"".join(w[0] for w in s.split("-")).casefold()
                for s in re.findall(r"\b[A-Za-z]{2,}(?:-[A-Za-z]{2,}){2,5}\b", subject)}
    query = set(seq)
    query.update(acronyms)
    query.update(stem(v) for k, v in PROTOCOL.items() if stem(k) in query)
    pairs = {(a, b) for a, b in zip(seq, seq[1:]) if a != b}
    query.update(a+b for a, b in pairs if len(a) >= 3 and len(b) >= 3)
    return subject, query, pairs, acronyms


DOC_AREA = re.compile(r"(?:^|/)(?:_?pages|docs?|guides?|manuals?|handbooks?|guidelines?|"
                      r"articles?|chapters?|tutorials?|reference|help)/", re.I)


@lru_cache(maxsize=12000)
def role(path):
    match = TEST.search(path)
    prose = path.lower().endswith(PROSE)
    if match:
        # In a Maven/Gradle main source set, com.example is a package
        # name. Test source sets and real example trees stay separate.
        if (path.lower().endswith((".java", ".kt")) and
                match.group().strip("/").lower() == "example" and
                re.search(r"(?:^|/)src/main/(?:java|kotlin)(?:/[\w.-]+)*$", path[:match.start()])):
            return "code"
        # A specification can be an ordinary Go implementation. The Go
        # test-file convention is the _test.go suffix. Preserve existing
        # fixture and test directory hints, even for a nested spec.go.
        if path.endswith(".go") and not path.endswith("_test.go"):
            filename = PurePosixPath(path).name
            if (match.start() >= len(path)-len(filename)-1
                    and re.match(r"^specs?(?:[_.-]|$)", filename, re.I)):
                return "code"
        # A chapter about testing is often a primary source in a handbook.
        # A fixture inside a test tree may contain an example handbook.
        if (prose and DOC_AREA.search(path[:match.start()+1])
                and match.group().strip("/").lower() in {"test", "tests", "testing", "spec", "specs"}):
            return "text"
        return "test"
    return "text" if prose else "code"


def preference(subject, sources):
    if RUNTIME.search(subject):
        return "code"
    if re.search(r"\b(handbook|guide|guidance|manual|policy|article|report|book|editorial|chapter|documentation)\b", subject, re.I):
        return "text"
    return "text" if sum(p.lower().endswith(PROSE) for p in sources) > .75 * len(sources) else "code"


def requested_diagnostic(line, query):
    return (("warn" in query and re.search(r"\bwarn(?:ing)?\b", line, re.I))
            or (query & {"error", "throw", "rais", "except"} and re.search(r"\b(?:raise|throw)\b", line)))


def rank(sources, subject, query, pairs, acronyms, count):
    """Reward rare local combinations, subject coverage and document titles."""
    preferred = preference(subject, sources)
    include_tests = re.search(r"\b(tests?|specs?|regression|coverage|worked examples?)\b", subject, re.I)
    runtime = RUNTIME.search(subject)
    historic = re.search(r"\b(previous|history|historical|archive|legacy|older|changelog)\b", subject, re.I)
    english = re.search(r"\bEnglish\b", subject, re.I)
    hits = defaultdict(dict)
    phrases = set()
    frequency = Counter()
    names = {}
    @lru_cache(maxsize=8192)
    def match(line):
        tokens = tuple(words(line))
        found = query.intersection(tokens)
        return found, len(found) >= 2 and any(p in pairs for p in zip(tokens, tokens[1:]))

    for path, (_, lines) in sources.items():
        names[path] = query.intersection(words(PurePosixPath(path).stem))
        for i, line in enumerate(lines):
            if not line.strip() or len(line) > 1400:
                continue
            found, phrase = match(line)
            if found:
                frequency.update(found)
                hits[path][i] = found
                if phrase:
                    phrases.add((path, i))
    if len(frequency) < 2:
        return [], preferred
    weight = {w: min(9, math.log(1+count/n)) * (2.3 if w in acronyms else 1)
              for w, n in frequency.items()}
    def score(ws):
        return math.fsum(weight.get(w, 0) for w in ws)
    total_weight = max(1, score(frequency))
    def candidates():
        for path, positions in hits.items():
            lines = sources[path][1]
            kind = role(path)
            prose = path.lower().endswith(PROSE)
            direct = kind == preferred
            factor = 1.0 if direct else (.78 if include_tests and kind == "test" else .47)
            if runtime and kind == "text":
                factor *= .42
            if HISTORY.search(path) and not historic:
                factor *= .42
            if prose and english:
                neutral = re.sub(r"\.(?!en(?:\.|-))[a-z]{2}(?:-[a-z]{2})?(?=\.[^.]+$)", "", path, flags=re.I)
                if neutral != path and neutral in sources:
                    factor *= .06
            if path.lower().endswith((".pyi", ".d.ts")) and "type" not in query:
                factor *= .55
            overlap = set().union(*positions.values())
            # Cap document popularity so a large catch-all file cannot drown out
            # a short, focused answer or a small exception in a different file.
            factor *= .55 + min(.95, 1.35 * score(overlap) / total_weight)
            title = names[path]
            factor *= 1 + min(.65, .22 * len(title))
            if title & acronyms:
                factor *= 1.55
            for i, found in positions.items():
                nearby = set().union(*(positions.get(j, ()) for j in range(i-4, i+5)))
                if len(nearby) < 2 and len(frequency) < 4:
                    continue
                line = lines[i]
                value = score(found) + .45 * score(nearby - found)
                value += .62 * score(title & nearby)
                if (path, i) in phrases:
                    value *= 1.36
                if prose:
                    value /= max(1, (len(line)/260)**.36)
                    if HEADING.match(line):
                        value *= 1.34
                    if title and len(found) >= 4 and any(
                            HEADING.match(h) and query.intersection(words(h)) for h in lines[max(0, i-3):i]):
                        # A heading is only a topic. Keep the rule under it
                        # competitive with shorter, less informative bullets.
                        value *= 2
                    amounts = QUANTITY.findall(line)
                    if amounts and any(stem(a.lower()) in query for a in amounts):
                        value *= 1.6 + min(.7, .35*len(amounts))
                    if re.search(r"\d|(?:^|\s)--\w", line) or amounts:
                        value *= 1.35
                        if re.match(r"^(?:\w[\w-]*\s*:|\$ )", line):
                            value *= 2.2
                    if "http" in line and len(found) < 4:
                        value *= .8
                    if QUALIFIER.search(line):
                        value *= 1.08
                else:
                    decl = DECL.match(line)
                    method = method_name(line) if not path.endswith(".py") else None
                    if method and method.casefold() not in STOP:
                        name = set(words(method))
                        if (name and name <= query and not line.rstrip().endswith(";")
                                and not name <= {"test", "call", "run", "set", "get", "order", "request"}):
                            value += min(20, 2 * score(name))
                            if not decl:
                                value *= 1.55
                    if decl:
                        value *= 1.4
                        name = set(words(decl[1]))
                        if name and name <= query:
                            value *= 1 + min(1.75,.45*len(name))
                    if BRANCH.search(line):
                        value *= 1.24
                    if re.search(r"\b(?:self|this)\.\w+", line):
                        value *= 1.36
                    if re.search(r"\b(?:if|elif)\b.*(?:self|this)\.|[+\-]=", line):
                        value *= 1.38
                    if requested_diagnostic(line, query):
                        value *= 1.9
                    if re.search(r"\b(?:if|unless|elif)\b[^/]*(?:===?|!==?|<>|<=|>=|!)", line):
                        value *= 1.4
                    if re.search(r"\b(?:default|max|min|limit|count)\w*\s*(?::?=|\|\|)",line,re.I):
                        value *= 1.55
                    if re.search(r"^\s*(?:(?:export|static|final|const|let|var|val)\s+)*[A-Z_][A-Z_0-9]{2,}\s*=\s*[\d'\"-]", line):
                        value = 2*value + 10
                    if re.search(r"(?:\|\||\?\?)\s*[A-Z_][A-Z_0-9]{2,}", line):
                        value *= 2.2
                    if re.match(r"^\s*[a-z]\w*\??:\s+", line) and "=" not in line:
                        value *= .74
                yield value * factor, path, i, found
    return sorted(nlargest(640, candidates(), key=lambda x: x[0]), key=lambda x: (-x[0], x[1], x[2])), preferred

def method_name(line):
    """A textual lead. This deliberately does not try to resolve dispatch."""
    if len(line) > 650:
        return None
    match = METHOD.match(line)
    if match and match[1] not in NON_FUNCTION:
        return match[1]
    return None


class Selection:
    """Keep every reported number tied to an original line, including gaps."""
    def __init__(self, sources):
        self.sources = sources
        self.seen = defaultdict(set)
        self.used = 1

    def add(self, path, indices, limit, *, blank=False):
        lines = self.sources[path][1]
        prior = self.seen.get(path, set())
        fresh = {i for i in indices if 0 <= i < len(lines) and (blank or lines[i].strip())} - prior
        if not fresh:
            return False
        # A JSON newline costs two bytes, just like the quotes it replaces.
        # Joining adjacent spans recovers the exact cost of the extra header.
        cost = sum(len(json.dumps(f"{i+1} {lines[i]}", ensure_ascii=False).encode()) for i in fresh)
        header = len(json.dumps(path, ensure_ascii=False).encode()) + 4
        starts = sum(i-1 not in fresh and i-1 not in prior for i in fresh)
        cost += header * (starts - sum(i+1 in prior for i in fresh))
        if self.used+cost > limit:
            return False
        self.used += cost
        self.seen[path].update(fresh)
        return True

    def spans(self):
        result = []
        for path, indices in self.seen.items():
            for i in sorted(indices):
                if i-1 not in indices:
                    result.append([path, i+1, []])
                result[-1][2].append(self.sources[path][1][i])
        return result


def indentation(line):
    return len(line)-len(line.lstrip())


class PythonIndex:
    """Local syntax hints only. Never load a module from the export."""
    def __init__(self, lines):
        self.owners = {}
        self.definitions = defaultdict(list)
        self.classes = {}
        self.parents = {}
        self.callers = defaultdict(list)
        self.imports = {}
        self.generators = set()
        self.parsed = False
        if len(lines) > 14000 or any(len(line) > 4096 for line in lines):
            return
        try:
            tree = ast.parse("\n".join(lines))
        except (RecursionError, SyntaxError, ValueError):
            return
        self.parsed = True
        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    local = alias.asname or alias.name
                    if local in self.imports:
                        self.imports[local] = None
                    elif alias.name != "*":
                        self.imports[local] = (node, alias.name)
            if isinstance(node, ast.ClassDef):
                self.classes[node.name] = node
                for member in node.body:
                    if isinstance(member, (ast.AsyncFunctionDef, ast.FunctionDef)):
                        self.parents[member] = node
                        self.record(member)
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                self.record(node)

    def record(self, node):
        self.definitions[node.name].append(node)
        if not isinstance(node, ast.ClassDef):
            for expr in ast.walk(node):
                if isinstance(expr, (ast.Yield, ast.YieldFrom)):
                    self.generators.add(node)
                if (isinstance(expr, ast.Attribute) and isinstance(expr.ctx, ast.Load)
                        and isinstance(expr.value, ast.Name) and expr.value.id in ("self", "cls")):
                    self.callers[expr.attr].append(node)
        first = min([node.lineno] + [d.lineno for d in node.decorator_list])-1
        for i in range(first, node.end_lineno):
            self.owners.setdefault(i, node)

    def context(self, node, i, lines):
        # Nearby decorators and class identity matter even when the body is too
        # long for one excerpt. Keep contiguous short implementations intact.
        parent = self.parents.get(node)
        required = {i, node.lineno-1}
        if parent is not None:
            required.add(parent.lineno-1)
        required.update(d.lineno-1 for d in node.decorator_list)
        if isinstance(node, ast.ClassDef):
            enum = any(isinstance(base, ast.Attribute) and "Enum" in base.attr
                       or isinstance(base, ast.Name) and "Enum" in base.id for base in node.bases)
            if enum and node.end_lineno-node.lineno <= 80:
                return required | {n.lineno-1 for n in node.body if isinstance(n, (ast.Assign, ast.AnnAssign))}
            if node.end_lineno-node.lineno < 22 and set(words(node.name)):
                return required | set(range(node.lineno-1, node.end_lineno))
            doc = node.body[0]
            if isinstance(doc, ast.Expr) and doc.lineno-1 <= i < doc.end_lineno:
                a = b = i
                while (a > max(doc.lineno-1, i-7) and lines[a-1].strip()
                       and not lines[a].lstrip().startswith(":param ")):
                    a -= 1
                while (b+1 < min(doc.end_lineno, i+10) and lines[b+1].strip()
                       and not lines[b+1].lstrip().startswith(":param ")):
                    b += 1
                return required | set(range(a, b+1))
            return required | set(range(max(node.lineno-1, i-1), min(i+3, node.end_lineno)))
        first = node.lineno-1
        if node.end_lineno-first <= 36:
            return required | set(range(first, node.end_lineno))
        # Short executable bodies below lengthy API reference text are common.
        # Preserve the actual branch and results even on a docstring match.
        entry = node.body[0]
        if (len(node.body) > 1 and isinstance(entry, ast.Expr)
                and isinstance(entry.value, ast.Constant) and isinstance(entry.value.value, str)
                and node.end_lineno-entry.end_lineno <= 36):
            return required | set(range(entry.end_lineno, node.end_lineno))
        # Keep the containing control flow and exits around a distant match.
        region = set(range(max(first, i-3), min(i+6, node.end_lineno)))
        for n in ast.walk(node):
            if (isinstance(n, (ast.If, ast.For, ast.With, ast.Try, ast.ExceptHandler))
                    and n.lineno-1 <= i < n.end_lineno):
                region.add(n.lineno-1)
            if isinstance(n, (ast.Return, ast.Raise, ast.Yield, ast.YieldFrom)) and len(region) < 24:
                region.update(range(n.lineno-1, min(n.end_lineno, n.lineno+2)))
        return required | region

    def ancestors(self, cls):
        """Same-file inheritance hints. Unwrap specializations, skip cycles."""
        visited = set()
        queue = [cls]
        while queue and len(visited) < 10:
            current = queue.pop()
            if current in visited:
                continue
            visited.add(current)
            if current != cls:
                yield current
            for base in current.bases:
                if isinstance(base, ast.Subscript):
                    base = base.value
                if isinstance(base, ast.Name) and base.id in self.classes:
                    queue.append(self.classes[base.id])

    def neighbors(self, node, query):
        """Same-class calls, inherited protocol methods and adjacent rules."""
        parent = node if isinstance(node, ast.ClassDef) else self.parents.get(node)
        if parent is not None:
            for inherited in self.ancestors(parent):
                yield inherited, 2
                for member in inherited.body:
                    if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if query.intersection(words(member.name)):
                            yield member, 13
            for member in parent.body:
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)) and member is not node:
                    hits = query.intersection(words(member.name))
                    if hits:
                        yield member, 12+len(hits)
                    elif member.name == "__call__" and set(words(parent.name)) & query:
                        yield member, 11
        if isinstance(node, ast.ClassDef):
            return
        # A setter, registration or state change can be consumed by a different
        # entry point. Look for readers of uncommon fields in this class.
        for expr in ast.walk(node):
            if not (isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name)
                    and expr.value.id in ("self", "cls")):
                continue
            readers = self.callers.get(expr.attr, ())
            if 1 <= len(readers) <= 8:
                for other in readers:
                    if other != node and self.parents.get(other) == parent and other.name != "__init__":
                        if other in self.generators:
                            yield other, 27
        callers = self.callers.get(node.name, ())
        if len(callers) <= 6:
            for caller in callers:
                if self.parents.get(caller) == parent and caller != node:
                    yield caller, 13
        for expr in ast.walk(node):
            if isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
                cls = self.classes.get(expr.value.id)
                if cls is not None:
                    for other in self.definitions.get(expr.attr, ()):
                        if self.parents.get(other) is cls:
                            yield other, 15
            if isinstance(expr, ast.Attribute):
                func = expr
                if (parent and isinstance(func.value, ast.Call)
                        and isinstance(func.value.func, ast.Name)
                        and func.value.func.id == "super"):
                    for ancestor in self.ancestors(parent):
                        for method in self.definitions.get(func.attr, ()):
                            if self.parents.get(method) is ancestor:
                                yield method, 30
            elif isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name):
                func = expr.func
            else:
                continue
            if isinstance(func, ast.Name):
                name = func.id
            elif (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name)
                  and func.value.id in ("self", "cls")):
                name = func.attr
            else:
                continue
            matches = self.definitions.get(name, ())
            if len(matches) == 1:
                yield matches[0], 11
            elif parent:
                for method in matches:
                    if self.parents.get(method) == parent:
                        yield method, 11


def import_edges(sources, indexes, seeds):
    """Resolve one static import lead against existing inventory names only."""
    modules = defaultdict(list)
    for path in sources:
        if path.endswith(".py"):
            name = PurePosixPath(path)
            key = name.parent.parts if name.stem == "__init__" else name.with_suffix("").parts
            if key:
                modules[key[-1]].append((key, path))
    checked = set()
    for path, i in seeds:
        index = indexes.get(path)
        if not index or i not in index.owners:
            continue
        owner = index.owners[i]
        if isinstance(owner, ast.ClassDef) or owner in checked:
            continue
        checked.add(owner)
        for expr in ast.walk(owner):
            if not isinstance(expr, ast.Name) or not index.imports.get(expr.id):
                continue
            node, symbol = index.imports[expr.id]
            module = tuple(node.module.split(".")) if node.module else ()
            if node.level:
                parents = PurePosixPath(path).parents
                if node.level > len(parents):
                    continue
                module = parents[node.level-1].parts + module
            if not module:
                continue
            paths = [p for key,p in modules.get(module[-1], ())
                     if (key if node.level else key[-len(module):]) == module]
            if len(paths) != 1:
                continue
            other = paths[0]
            if other not in indexes and len(indexes)<12:
                indexes[other] = PythonIndex(sources[other][1])
            if other in indexes:
                matches = [n for n in indexes[other].definitions.get(symbol, ())
                           if n not in indexes[other].parents]
                if len(matches) == 1:
                    yield 22, path, node.lineno-1
                    yield 21, other, matches[0].lineno-1


def passage(lines, i):
    """Preserve a paragraph or list item with its heading and qualifiers."""
    lo = hi = i
    if len(lines[i]) <= 320:
        while lo > max(0, i-2) and lines[lo-1].strip() and not HEADING.match(lines[lo]):
            if len(lines[lo-1]) > 320:
                break
            lo -= 1
        while hi+1 < min(len(lines), i+4) and lines[hi+1].strip() and not HEADING.match(lines[hi+1]):
            if len(lines[hi+1]) > 400:
                break
            hi += 1
    region = set(range(lo, hi+1))
    for j in range(i, max(-1, i-45), -1):
        if HEADING.match(lines[j]):
            region.add(j)
            break
    if HEADING.match(lines[i]) or lines[i].rstrip().endswith(":"):
        following = next((j for j in range(i+1, min(len(lines), i+5)) if lines[j].strip()), None)
        if following is not None and len(lines[following]) <= 900:
            region.add(following)
    for j in range(max(0,lo-2), min(len(lines),hi+4)):
        if len(lines[j]) < 500 and QUALIFIER.search(lines[j]):
            region.add(j)
    return region


def questions(subject):
    """Look for distinct parts of a brief, irrespective of the answer format."""
    # A trailing request about format or method isn't another question.
    # The full subject still participates in the main ranking and graph.
    if "?" in subject:
        subject = subject.rsplit("?", 1)[0]
    parts = re.split(
        r"[?!;\n]|(?<!\d)\.(?=\s)|\(\s*(?:[A-Za-z]|\d{1,2})\s*\)|"
        r",\s+(?=(?:and|or|whether)\b)", subject, flags=re.I)
    seen = set()
    for part in parts:
        tokens = frozenset(words(part))
        if len(tokens) >= 2 and tokens not in seen:
            seen.add(tokens)
            yield tokens
            if len(seen) == 14:
                return


def facets(sources, ranked, subject, preferred):
    """Give smaller questions a chance before the most popular topic wins.

    Re-score individual lines for each distinct request. Rank on local
    co-occurrence first and file-wide popularity only as a tie breaker.
    """
    parts = list(questions(subject))
    if len(parts) < 2:
        return
    vocabulary = set().union(*parts)
    selected = list(dict.fromkeys(p for _, p, _, _ in ranked if role(p) == preferred))[:32]
    rows = {}
    frequency = Counter()
    path_words = {}
    remaining = 45000
    for path in selected:
        lines = sources[path][1]
        path_words[path] = vocabulary.intersection(words(path))
        for i, line in enumerate(lines[:min(12000, remaining)]):
            if not 1 <= len(line) <= 1200:
                continue
            tokens = set(words(line))
            found = tokens & vocabulary
            for token in tokens:
                if len(token) >= 7 and token.endswith(("er", "or", "at")) and token[:-2] in vocabulary:
                    found.add(token[:-2])
            if found:
                frequency.update(found)
                rows[path, i] = found
        remaining -= min(12000, len(lines))
        if remaining <= 0:
            break
    if not rows:
        return
    weights = {t: min(7, math.log(1+len(rows)/frequency[t])) for t in frequency}
    ranks = {(p, i): v for v, p, i, _ in ranked}
    reverse = defaultdict(list)
    for j, part in enumerate(parts):
        for w in part:
            reverse[w].append(j)
    best = [dict() for _ in parts]
    conditions = [dict() for _ in parts]
    for (path, i), found in rows.items():
        related = set().union(*(rows.get((path, i+offset), ()) for offset in (-3, -2, -1, 1, 2)))
        line = sources[path][1][i]
        for j in sorted({j for term in found for j in reverse[term]}):
            own = parts[j] & found
            adjacent = (parts[j] & related) - own
            if not adjacent and len(own) < 2:
                continue
            score = math.fsum(weights[t] for t in own)
            score += .48 * math.fsum(weights[t] for t in adjacent)
            score += .15 * min(20, ranks.get((path, i), 0))
            score += min(3, len(path_words[path] & parts[j]))
            score += len(own)
            if len(parts[j] & {"capital", "uppercas", "acronym", "abbreviat", "initial"}) and re.search(
                    r"\b[A-Z]{2,12}\b", line):
                score += 7
            if j:
                score += min(3, len(path_words[path] & parts[j-1]))
                score += 3 * min(2, len(path_words[path] & parts[j-1] & found))
            if preferred == "text" and len(line) > 600:
                score *= .88
            if HISTORY.search(path):
                score *= .5
            if re.search(r"\b(?:must|require[ds]|shall|prohibited|criteria)\b", line, re.I):
                strength = score + min(6, 1.5 * len(own | adjacent))
                if path not in conditions[j] or strength > conditions[j][path][0]:
                    conditions[j][path] = strength, path, i
            if path not in best[j] or best[j][path][0] < score:
                best[j][path] = score, path, i
    # Prefer an established subject for connected clauses, while allowing a
    # strong new topic to change files. Keep independent lexical search too.
    result = []
    alternatives = []
    previous = None
    for options, requirements in zip(best, conditions):
        if options:
            pick = max(options.values(), key=lambda t: t[0] * (1.45 if t[1] == previous else 1))
            # Linkage can be misleading. Also keep the best stand-alone
            # reading when it states an obligation in a competing source.
            for value, other, line in requirements.values():
                if other == pick[1] or value < .72*pick[0]:
                    continue
                alternatives.append((value, other, line))
            previous = pick[1]
            result.append(pick)
    yield from sorted(result, key=lambda t: -t[0])
    yield from nlargest(3, alternatives)


def details(sources, ranked, query, subject=""):
    """Identify high-value supporting details outside the top lexical windows.

    A document title may be the only match. Values can live in front matter,
    a footnote, a fenced command example, or a following exception.
    """
    paths = Counter()
    for _, path, _, _ in ranked[:80]:
        if path.lower().endswith(PROSE):
            paths[path] += 1
    scores = []
    parts = list(questions(subject))
    measuring = bool(query & {"metric", "measur", "kpi", "indicator", "outcom"})
    quantified = re.compile(r"\b\d+(?:\.\d+)?[ -]([^\W\d_]{3,28})\b")
    limits = re.compile(r"\b(?:(?:no|not)(?: \w+){0,3} (?:more|less|fewer) than|"
                        r"at (?:least|most)|within (?:the (?:last|past) )?\d+)\b", re.I)
    currency = re.compile(r"[$£€¥₹]\s*\d|\d\s*(?:USD|EUR|GBP|CAD|AED|INR|dollars?|euros?|pounds?)\b", re.I)
    for path in paths:
        lines = sources[path][1]
        title = set(words(PurePosixPath(path).stem)) & query
        metadata = lines[0].strip() in ("---", "+++")
        for i, line in enumerate(lines):
            if not 1 <= len(line) <= 1200:
                continue
            if metadata and i and line.strip() in ("---", "+++"):
                metadata = False
            overlap = query.intersection(words(line))
            amounts = [a for a in QUANTITY.findall(line) if stem(a.lower()) in query]
            items = {stem(item.lower()) for item in quantified.findall(line)} & query
            if metadata and i < 60 and title and re.match(r"^[A-Za-z][\w.-]*\s*[:=]", line) and re.search(r"\d", line):
                scores.append((16 + len(title) + min(2,len(overlap)), path, i))
            elif title & overlap and currency.search(line) and query.intersection(
                    ("dollar", "euro", "pound", "money", "budget", "cost", "pric", "fee", "pay")):
                scores.append((18+len(title & overlap), path, i))
            elif len(items - {stem(a.lower()) for a in amounts}) >= 2:
                # A ratio or a worked example can answer a quantity question
                # that uses different numbers, roles and units.
                scores.append((15 + len(items) + min(4, len(overlap)), path, i))
            elif (len(overlap) >= 2 and limits.search(line)
                  and re.search(r"\b(?:no|not|never|avoid)\b", line, re.I)):
                scores.append((13 + min(4, len(overlap)), path, i))
            elif len(overlap) >= 2 and re.search(r"\b(?:anyone|everyone|no one|nobody|only [^,.]{1,45}) can\b", line, re.I):
                scores.append((11 + min(5,len(overlap)), path, i))
            elif measuring and overlap and re.search(r"\b(?:percentage|percent|median|percentile|ratio|average|rate)\b", line, re.I):
                scores.append((9 + min(3, len(overlap)) + 2*bool(re.search(r"\b(?:vs|versus|compared|per)\b", line, re.I)),
                               path, i))
            elif amounts and (title or len(overlap) >= 2):
                precision = (2 if len(overlap) >= 3 and len(line) < 200 else 0)
                scores.append((9 + min(4,len(overlap)) + min(3,len(title)) + min(3,len(amounts))
                               + min(3,len(title & overlap)) + precision, path, i))
            elif (re.match(r"^(?:\s*\$ |.*\s--[a-z])", line) and overlap
                    and query.intersection(("command", "run", "flag", "option", "cli"))):
                scores.append((7 + len(overlap) + len(title) + min(4,paths[path]//3)
                               + 2*bool(re.search(r"--[\w-]+-", line)), path, i))
            elif QUALIFIER.search(line) and overlap and (title or len(overlap) >= 2):
                scores.append((5 + len(overlap) + min(3,paths[path]//4), path, i))
    # Prefer a focused chapter over the same example in a large omnibus.
    # Retain every nonidentical variant, especially competing values.
    seen = set()
    def value(row):
        score, path, i = row
        line = sources[path][1][i]
        # Prefer a concise precise rule when a long story is just as
        # relevant. Keep both available to ordinary ranking.
        return (-score, len(line), path, i)
    # Each subquestion can nominate its own evidence before the global
    # queue fills up. A single paragraph may cover several subquestions.
    winners = {}
    for score, path, i in scores:
        line = sources[path][1][i]
        matched = query.intersection(words(line))
        for j, part in enumerate(parts):
            own = part & matched
            if not own:
                continue
            support = len(own)
            if ("most" in part or "maximum" in part) and "more than" in line:
                support += 2
            if ("avoid" in part or "never" in part) and re.search(r"\b(?:not|never|avoid)\b", line):
                support += 1
            if support < 2:
                continue
            strength = score + 3*support - len(line)/450
            if j not in winners or strength > winners[j][0]:
                winners[j] = strength, path, i
    for score, path, i in sorted(winners.values(), key=value) + sorted(scores, key=value):
        text = sources[path][1][i].strip()
        if text not in seen:
            yield score, path, i
            seen.add(text)
            if len(seen) == 18:
                break


def neighboring_rules(view, query, subject, ceiling):
    """Read neighboring thresholds, paired definitions and list exceptions.

    A numerical question may use a different unit from the reference.
    An isolated list item can miss which condition its neighbor changes.
    """
    measure = bool(re.search(r"\b(?:how many|how long|length|duration|number|"
                             r"amount|count|minutes?|hours?|limit|age)\b", subject, re.I))
    markers = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?(?:\*\*|__|\x60)")
    critical = re.compile(r"\b(?:only|never|not|must|cannot|except|forbid\w*|"
                          r"unless|require[ds]?|at (?:least|most)|instead)\b", re.I)
    candidates = {}
    for path, seen in list(view.seen.items())[:24]:
        if role(path) != "text":
            continue
        lines = view.sources[path][1]
        file = PurePosixPath(path)
        title = file.parent.name if file.stem.lower() in {"index", "readme"} else file.stem
        topic = query.intersection(words(title))
        if not topic and len(seen) < 2:
            continue
        for i in sorted(seen)[:18]:
            if not query.intersection(words(lines[i])):
                continue
            for j in range(max(0, i-7), min(i+8, len(lines))):
                text = lines[j]
                if j in seen or not 12 <= len(text) <= 650:
                    continue
                width = abs(j-i)
                count = measure and bool(QUANTITY.search(text))
                definition = bool(markers.match(text)) and width <= 3
                rule = width <= 3 and bool(critical.search(text))
                if not (count or definition or rule):
                    continue
                overlap = query.intersection(words(text))
                if not overlap and not (count and topic):
                    continue
                score = (4*count + 2*definition + 3*rule + min(4, len(overlap))
                         + min(3, len(topic)) - width/3 - len(text)/600)
                candidates[path, j] = max(candidates.get((path, j), 0), score)
    for path, j in nlargest(14, candidates, key=candidates.get):
        if candidates[path, j] >= 4:
            view.add(path, [j], ceiling)


def link_candidates(view, query, seed, preferred):
    """Look beyond query words, in the same closed inventory only.

    Carry distinct record IDs, footnotes, referenced document names and code
    symbols across passages. These strings are *only* dictionary keys.
    """
    evidence = defaultdict(set)
    for path, i in seed:
        evidence[path].add(i)
    refs = set()
    labels = set()
    destinations = set()
    for path, indices in evidence.items():
        lines = view.sources[path][1]
        for k in sorted(indices):
            for i in range(max(0,k-1), min(len(lines),k+3)):
                line = lines[i]
                if len(line) > 1400:
                    continue
                refs.update((path if name.startswith("[^") else None, name) for name in RECORD.findall(line))
                if path.lower().endswith(PROSE):
                    for link in re.findall(r"\]\(([^()#\s]{1,160})", line):
                        destinations.add(link.rstrip("/").rsplit("/", 1)[-1].casefold())
                else:
                    labels.update(re.findall(r"(?<!\w)([A-Za-z_]\w{3,63})(?=\s*\()", line))
                    labels.update(re.findall(r"\b[A-Z][A-Z_0-9]{3,63}\b", line))
    labels -= {"return", "super", "self", "list", "dict", "tuple", "bool", "type", "None",
               "True", "False", "function", "class", "range", "elif", "while", "switch", "catch", "print"}
    if not (refs or labels or destinations):
        return
    for path, (_, lines) in view.sources.items():
        code = not path.lower().endswith(PROSE)
        file = PurePosixPath(path)
        if not code and (file.name.casefold() in destinations
                         or file.stem.lower() in {"index", "readme"} and file.parent.name.casefold() in destinations):
            anchors = [i for i, line in enumerate(lines[:240]) if 0 < len(line) <= 1200]
            if anchors:
                best = max(anchors, key=lambda i: (QUALIFIER.search(lines[i]) is not None,
                                                    len(query.intersection(words(lines[i])))))
                yield 10, path, best
        for i, line in enumerate(lines):
            if i in view.seen.get(path, ()) or not 3 <= len(line) <= 1400:
                continue
            if refs and ("-" in line or "[^" in line) and any(
                    (path if name.startswith("[^") else None, name) in refs for name in RECORD.findall(line)):
                yield 13+int(bool(QUALIFIER.search(line))), path, i
            elif labels and code and ("(" in line or "=" in line or ":" in line):
                found = labels.intersection(re.findall(r"[a-zA-Z_]\w{3,63}", line))
                if not found:
                    continue
                declaration = DECL.match(line)
                if declaration and declaration[1] in found or re.match(r"^\s*[A-Z][A-Z_0-9]+\s*=", line):
                    yield 8+len(query.intersection(words(line))), path, i
                elif path not in evidence and ("assert" in line or BRANCH.search(line) or role(path) == "test"):
                    yield 4+len(query.intersection(words(line))), path, i


ASSIGNMENT = re.compile(
    r"^\s*(?:(?:export|private|protected|public|static|readonly|var|const|let|final)\s+)*"
    r"([a-zA-Z_$]\w{2,63})(?:\s*:\s*[^=;]{1,90})?\s*=(?![=>])\s*(.*)")
ALIAS = re.compile(r"\b([A-Za-z_]\w{2,63})\s+as\s+([A-Za-z_]\w{1,63})\b")
SYMBOL = re.compile(r"\b[A-Za-z_]\w{2,63}\b")


def contracts(view, query, ceiling):
    """Look for definitions behind switches and renamed public exports.

    Search only eligible code already in memory. Same-spelling declarations
    can have different bindings, so ambiguous results are leads, never proof.
    """
    wanted = Counter()
    for path, seen in view.seen.items():
        if role(path) != "code" or path.endswith((".py", ".pyi")):
            continue
        lines = view.sources[path][1]
        for i in sorted(seen):
            line = lines[i]
            if not 3 <= len(line) <= 450 or line.lstrip().startswith(("//", "*", "#")):
                continue
            for name in SYMBOL.findall(line):
                if name.islower() and not name.endswith("_"):
                    continue
                if name in {"None", "True", "False", "String", "Number", "Error", "Object"}:
                    continue
                weight = (1 + 2*bool(BRANCH.search(line)) + 3*name.isupper()
                          + 2*name.endswith("_") + len(query.intersection(words(name))))
                wanted[name] = max(wanted[name], weight)
    if not wanted:
        return
    definitions = defaultdict(list)
    frontier = dict(wanted.most_common(100))
    for path, (_, lines) in view.sources.items():
        if role(path) != "code" or path.endswith((".py", ".pyi")):
            continue
        for i, line in enumerate(lines):
            if not 3 <= len(line) <= 450:
                continue
            if " as " in line:
                for original, public in ALIAS.findall(line):
                    if original in frontier and len(definitions[original]) < 8:
                        definitions[original].append((path, i, "", 6))
            if "=" not in line:
                continue
            match = ASSIGNMENT.match(line)
            if match and len(definitions[match[1]]) < 8:
                target = re.fullmatch(r"([A-Za-z_]\w{2,63})[;,]?(?:\s*//.*)?", match[2])
                weight = 4 if re.match(r"(?:true|false|null|undefined|\d+)\b", match[2]) else 0
                definitions[match[1]].append((path, i, target[1] if target else "", weight))
    visited = set()
    for depth in range(2):
        queue = []
        for name, score in frontier.items():
            if name in visited or not 1 <= len(definitions.get(name, ())) <= 5:
                continue
            visited.add(name)
            for path, i, target, weight in definitions[name]:
                queue.append((score+weight, path, i, target))
        frontier = {}
        for weight, path, i, target in nlargest(18, queue):
            view.add(path, [i], ceiling)
            if target and i in view.seen.get(path, ()):
                if not depth and len(definitions.get(target, ())) == 1:
                    other, line, _, _ = definitions[target][0]
                    view.add(other, [line], ceiling)
                frontier[target] = max(frontier.get(target, 0), weight)


def call_edges(view, query):
    """Two bounded textual hops to uncommon declarations in this inventory.

    Take candidates from actual excerpts, not user-supplied paths or text.
    Multiple definitions are weak leads and cannot prove a binding.
    """
    definitions = defaultdict(list)
    names = re.compile(r"\b([a-zA-Z_$]\w{2,63})\s*\(|\b([A-Z_][A-Z_0-9]{2,63})\b"
                       r"|(?:[:=]|\breturn)\s*([a-zA-Z_$]\w{2,63})\s*[,;) ]?\s*$")
    for path, (_, lines) in view.sources.items():
        if role(path) != "code" or path.endswith((".py", ".pyi")):
            continue
        for i, line in enumerate(lines):
            if not 3 <= len(line) <= 650 or not line.lstrip()[:1].isalpha() and not line.lstrip().startswith("_"):
                continue
            name = method_name(line)
            if name is not None and not line.rstrip().endswith(";"):
                definitions[name].append((path, i))
            else:
                decl = DECL.match(line) or re.match(r"^\s*([A-Z_][A-Z_0-9]{2,63})\s*=", line)
                if decl:
                    definitions[decl[1]].append((path, i))
    # When multiple selected classes implement the same requested method,
    # compare them even if the literal call is implicit or uses super.
    for name, options in definitions.items():
        tokens = set(words(name))
        if not tokens or not tokens <= query or tokens <= {"call", "set", "test", "run", "get"}:
            continue
        for path, i in options:
            if path in view.seen and i not in view.seen[path]:
                line = view.sources[path][1][i]
                body = view.sources[path][1][i+1:i+5]
                if any("super."+name in row or "super(" in row for row in body):
                    yield 23, path, i
                elif len(options) <= 10 and ("{" in line or line.lstrip().startswith("def ")):
                    yield 14+len(tokens), path, i
    frontier = [(p, i) for p, rows in view.seen.items() if role(p) == "code" for i in sorted(rows)]
    visited = set()
    for depth in range(2):
        future = []
        for path, i in frontier:
            line = view.sources[path][1][i]
            for called, constant, callback in names.findall(line):
                name = called or constant or callback
                if name in visited or name not in definitions:
                    continue
                visited.add(name)
                options = definitions[name]
                if len(options) > 6:
                    continue
                for target, j in options:
                    if j in view.seen.get(target, ()):
                        continue
                    match = len(query.intersection(words(name)))
                    weight = 14 + 3*match + 4*bool(constant or callback) - 2*depth - len(options)
                    yield weight, target, j
                    if not depth and len(future) < 350:
                        indices = method_region(view.sources[target][1], j, target) or {j}
                        future.extend((target, k) for k in sorted(indices))
        frontier = future


def bridge(view, ceiling, query):
    """Connect clusters inside one implementation, preserving intervening logic."""
    gaps = []
    for path, indices in view.seen.items():
        if role(path) == "test" or len(indices) < (2 if role(path) == "text" else 6):
            continue
        ordered = sorted(indices)
        for pos, (a,b) in enumerate(zip(ordered, ordered[1:])):
            if 1 < b-a <= (24 if role(path) == "text" else 32):
                lines = view.sources[path][1]
                if not any(line.strip() for line in lines[a+1:b]):
                    continue
                support = sum(a-j<=35 for j in ordered[max(0,pos-20):pos+1])
                support += sum(j-b<=35 for j in ordered[pos+1:pos+21])
                heading = role(path) == "text" and HEADING.match(lines[a]) and b-a <= 5
                wrapped = role(path) == "text" and b-a <= 4 and (
                    lines[a].endswith((" is", " are", " in", " by", " for"))
                    or lines[a+1].lstrip().startswith("["))
                if (support >= 7 or heading or wrapped) and (role(path) != "text" or
                        sum(len(line) for line in lines[a+1:b]) <= 1300):
                    text = "\n".join(lines[a+1:b])
                    score = 1 + .26*len(query.intersection(words(text)))
                    if re.search(r"\b(?:if|unless|elif)\b.*(?:&&|\|\|| and | or )", text):
                        score += 2.5
                    if QUALIFIER.search(text) or re.search(
                            r"\b(?:initial|never|always|equal|greater|less|at least|at most)\b", text, re.I):
                        score += 1.2
                    if heading:
                        score += 4
                    if wrapped:
                        score += 8
                    gaps.append((max(support, 7)*score/(b-a)**.35, path, a+1, b))
    for _, path, a,b in sorted(gaps, key=lambda item: -item[0]):
        view.add(path, range(a,b), ceiling)


def close_methods(view, query, ceiling, *, named_only=False):
    """A neighboring comment may have selected only the start of a method."""
    missing = []
    for path, seen in view.seen.items():
        if role(path) != "code" or path.endswith((".py", ".pyi")):
            continue
        lines = view.sources[path][1]
        for i in sorted(seen):
            name = method_name(lines[i])
            if not name:
                continue
            parts = set(words(name))
            named = len(parts) >= 2 and parts <= query
            if named_only and not named:
                continue
            block = method_region(lines, i, path)
            if not block or min(block) != i:
                continue
            rest = [j for j in sorted(block-seen) if lines[j].strip()]
            if not rest or len(rest)>26:
                continue
            hits = query.intersection(words(" ".join(lines[j] for j in rest)))
            if named or (len(hits) >= 2 and any(BRANCH.search(lines[j]) for j in rest)):
                missing.append((len(hits)+8*named,path,rest))
    for _, path, rest in sorted(missing, key=lambda t:-t[0]):
        view.add(path, rest, ceiling)


def close_calls(view, query, limit):
    """Keep simple direct calls usable as evidence without a second read.

    Between two included lines, an empty original line can cost less than
    a repeated filename. Reinvest that space in short same-file callees.
    """
    eligible = [p for p in view.seen if role(p) == "code" and p.endswith(
        (".go", ".rb", ".ts", ".js", ".rs")) and len(view.sources[p][1])<=16000 and len(view.seen[p])>=12]
    for path in eligible:
        seen = view.seen[path]
        lines = view.sources[path][1]
        blank = [j+1 for j in seen if j+2 in seen and j+1 not in seen and lines[j+1] == ""]
        if blank:
            view.add(path, blank, limit, blank=True)
    for path in eligible:
        seen = view.seen[path]
        lines = view.sources[path][1]
        calls = Counter()
        for i in seen:
            if len(lines[i]) < 480:
                calls.update(re.findall(r"\.([a-zA-Z_]\w{2,64})\s*\(", lines[i]))
        best = []
        for i, line in enumerate(lines):
            name = method_name(line)
            if not name or name not in calls:
                continue
            block = method_region(lines, i, path)
            if not block or min(block) != i or len(block)>36:
                continue
            if len(block & seen) > len(block)*.65:
                continue
            hits = query.intersection(words("\n".join(lines[j] for j in sorted(block))))
            if len(hits)<3 or not any(BRANCH.search(lines[j]) for j in block):
                continue
            best.append((len(hits)+min(3,calls[name]), i, block))
        for _, i, block in sorted(best, key=lambda t: (-t[0], t[1])):
            if view.add(path, block, limit, blank=True):
                continue
            # A previous partial match can reveal the signature and still
            # omit another branch in this same implementation.
            if not block.intersection(seen):
                continue
            guards = [j for j in sorted(block-seen) if re.match(
                r"\s*(?:if|unless|else if|case)\b", lines[j])]
            for j in guards:
                view.add(path, {i,j,j+1}, limit)


def essentials(lines, i):
    """Prefer a complete condition over a lone line if the block won't fit."""
    line = lines[i]
    if BRANCH.search(line) or DECL.match(line) or line.rstrip().endswith((":", "(", "{", "=")):
        return range(max(0, i-1), min(i+4, len(lines)))
    return [i]


def anchors(sources, ranked, query, pairs, support, indexes):
    """Supply short concrete examples, conditions and warnings first.

    Literal examples and precise exceptions often appear only once. They can
    disappear behind more frequent concepts even when the right file ranks
    first. Only examine the strongest files and retain the complete local rule.
    """
    files = sorted(support, key=lambda p: -sum(support[p].values()))[:4]
    literals = {w for w in query if w.isdigit() and len(w) >= 3}
    for score, path, i, hits in ranked:
        if path not in files or role(path) != "code":
            continue
        lines = sources[path][1]
        line = lines[i]
        if len(line) > 480:
            continue
        tokens = list(words(line))
        phrase = any(p in pairs for p in zip(tokens, tokens[1:]))
        final = min(len(lines), i+4)
        first = max(0,i-1)
        priority = 0
        if (literals & hits or (line.lstrip().startswith(">>>") and len(hits)>1)):
            priority = 12
        elif requested_diagnostic(line, query):
            priority = 10
        elif re.search(r"\b(if|unless|elif)\s*\(?\s*(?:!\s*|not\s+)?\w+\s*\)?\s*(?:\{|:)\s*$", line):
            priority = 8 + 2*int("!" in line or "not " in line)
        elif phrase and re.search(r"\b\d+\b", line) and line.lstrip().startswith(("//", "#", "*", "/*")):
            priority = 10
        elif re.search(r"(?:\|\||\?\?)\s*[A-Z_][A-Z_0-9]{2,}", line):
            priority = 9
        elif re.search(r"^\s*(?:(?:const|var|val|static|export|final)\s+)*[A-Z_][A-Z_0-9]{2,}\s*=\s*[\d'\"-]",line):
            priority = 10
        index = indexes.get(path)
        if index and i in index.owners:
            node = index.owners[i]
            if isinstance(node, ast.ClassDef) and isinstance(node.body[0], ast.Expr) and i<node.body[0].end_lineno:
                if len(hits) >= 2 and any(re.search(
                        r"\b(?:equal|greater|less|at least|at most|inclusive|exclusive|strictly)\b", row)
                        for row in lines[i:i+3]):
                    priority = max(priority, 13)
                elif phrase and len(hits) >= 2:
                    priority = max(priority, 8)
                if priority:
                    yield priority+min(6,score/15), path, i, index.context(node, i, lines)
                    continue
        if priority:
            yield priority+min(6,score/15), path, i, range(first, final)


def central_block(ranked, indexes):
    """Find a compact stretch of code addressing many distinct concepts.

    A concept contributes at most once. A hundred incidental repetitions of
    one word cannot win over a cluster of separate decisions.
    """
    groups = defaultdict(list)
    for score, path, i, found in ranked:
        if path in indexes and role(path) == "code":
            groups[path].append((i, score, found))
    best = (0, "", 0)
    for path, rows in groups.items():
        rows.sort()
        for offset, (start, _, _) in enumerate(rows):
            matches = Counter()
            for i, score, found in rows[offset:]:
                if i > start+110:
                    break
                for word in found:
                    matches[word] = max(matches[word], score)
            if len(matches) >= 8:
                best = max(best, (math.fsum(matches.values()), path, start))
    return best[1], best[2]


def executable_lines(lines):
    """Prefer the full implementation to fragments of verbose Python docs.

    Keep strings used in expressions and assignments intact. A standalone
    string is droppable only if nothing else shares its physical lines.
    Ranking may still bring back important documentation below.
    """
    if any(len(line) > 4096 for line in lines):
        return ()
    try:
        tree = ast.parse("\n".join(lines))
    except (RecursionError, SyntaxError, ValueError):
        return ()
    skip = set()
    literal = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
            literal.update(range(node.lineno-1, node.end_lineno))
        if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)):
            before = lines[node.lineno-1].encode()[:node.col_offset].strip()
            after = lines[node.end_lineno-1].encode()[node.end_col_offset:].strip()
            if not before and (not after or after.startswith(b"#")):
                skip.update(range(node.lineno-1, node.end_lineno))
    return [i for i, line in enumerate(lines)
            if (line or i+1 < len(lines)) and i not in skip
            and (i in literal or not line.lstrip().startswith("#"))]


def cohesive_source(view, mass, limit, ranked, query):
    """Keep a small, dominant implementation together when it fits.

    For brace languages retain even remote executable lines. Comments may
    still contribute through ordinary search. Always reserve space for leads
    outside this file. No inference that a file is self-contained.
    """
    if not mass:
        return
    path = max(mass, key=mass.get)
    if not path.endswith((".py", ".js", ".ts", ".go", ".rs", ".java", ".cpp", ".cs", ".mjs", ".cjs")):
        return
    active_mass = sum(v for p, v in mass.items() if not p.endswith((".d.ts", ".pyi")))
    if mass[path] < .53 * active_mass:
        return
    lines = view.sources[path][1]
    if len(lines) > 850:
        return
    if path.endswith(".py"):
        if mass[path] >= .63 * active_mass and view.add(
                path, executable_lines(lines), int(limit*.82), blank=True):
            # Retain explicit guarantees and exceptions even if behavior
            # follows from a built-in or isn't specified by the code.
            constraints = re.compile(
                r"\b(?:default|not|must|only|never|order|when|unless|undefined|"
                r"raise\w*|error\w*|exception\w*)\b", re.I)
            for _, other, i, _ in ranked:
                if (other == path and constraints.search(lines[i])
                        and query.intersection(words(lines[i]))):
                    view.add(path, [i], int(limit*.91))
        return
    active = [i for i, line in enumerate(lines) if not line.lstrip().startswith("//")]
    view.add(path, active, int(limit*.85))


PROPERTY = re.compile(r"\.([A-Za-z_$]\w{1,64})")
UPDATE = re.compile(r"\.([A-Za-z_$]\w{1,64})\s*(?:[&|?]{2}|[-+*/&|^])?=(?![=>])")


def state_writes(view, query, ranked, ceiling):
    """Pair a field in a branch with earlier initialization and overrides.

    A shared spelling is just a clue. Favor self-referential merges and
    infrequent writes in the same file, never infer receiver identity.
    """
    reads = Counter()
    access = defaultdict(set)
    decisions = {}
    candidates_by_path = {p: set(rows) for p, rows in list(view.seen.items())[:12]}
    # A high-ranked guard can be crowded out by the very block it skips.
    # Consider its setter and guard together even in that case.
    for _, path, i, _ in ranked[:64]:
        if path in candidates_by_path and BRANCH.search(view.sources[path][1][i]):
            candidates_by_path[path].add(i)
    for path, seen in candidates_by_path.items():
        if role(path) != "code" or path.endswith((".py", ".pyi")):
            continue
        lines = view.sources[path][1]
        for i in sorted(seen):
            if len(lines[i]) > 512 or lines[i].lstrip().startswith(("//", "*", "#")):
                continue
            for name in PROPERTY.findall(lines[i]):
                weight = 3 * bool(BRANCH.search(lines[i])) + 4 * bool(query.intersection(words(name)))
                if weight:
                    if weight > reads[name]:
                        decisions[name] = (path, i)
                        reads[name] = weight
                    access[name].add(path)
    if not reads:
        return
    groups = defaultdict(list)
    for path, (_, lines) in view.sources.items():
        if role(path) != "code" or path.endswith((".py", ".pyi")):
            continue
        for i, line in enumerate(lines):
            if "=" not in line or "." not in line or len(line) > 512 or line.lstrip().startswith(("//", "*", "#")):
                continue
            for match in UPDATE.finditer(line):
                name = match[1]
                if name not in reads or len(groups[name]) >= 7:
                    continue
                if path not in access[name] and (reads[name] <= 3 or len(name) < 6):
                    continue
                rhs = line[match.end():]
                score = reads[name] + 8 * (name in PROPERTY.findall(rhs))
                score += 4 * (path in access[name]) + min(4, len(name)//4)
                score += 3 * bool(re.search(r"\|\||&&|\?\?|\b(?:false|true|null|undefined)\b", rhs))
                groups[name].append((score, path, i, name))
    candidates = [v for values in groups.values() if len(values) <= 6
                  for v in values if v[2] not in view.seen.get(v[1], ())]
    for _, path, i, name in sorted(candidates, key=lambda v: (-v[0], v[1], v[2]))[:10]:
        if view.add(path, [i], ceiling):
            reader, line = decisions[name]
            view.add(reader, [line, line+1], ceiling)
            lines = view.sources[path][1]
            method = method_region(lines, i, path)
            if not method or len(method) > 9 or not view.add(path, method, ceiling):
                view.add(path, [i-1, i+1], ceiling)


def decision_blocks(sources, indexes, ranked, query):
    """Compare executable regions across methods, including less common cases.

    A word can occur hundreds of times in API docs or signatures and just
    once on the business-critical branch. Count distinct concepts actually
    used in each body, and group decisions with the values they control.
    """
    contenders = defaultdict(set)
    for _, path, i, _ in ranked:
        index = indexes.get(path)
        if index and role(path) == "code" and i in index.owners:
            contenders[path].add(index.owners[i])
    windows = []
    frequency = Counter()
    for path, nodes in contenders.items():
        index = indexes[path]
        lines = sources[path][1]
        for node in sorted(nodes, key=lambda n: n.lineno):
            first = 0
            item = node.body[0]
            if isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant):
                first = 1
            if first >= len(node.body):
                continue
            lo = node.body[first].lineno-1
            hi = node.end_lineno
            cls = isinstance(node, ast.ClassDef)
            if cls and hi-lo>70:
                continue
            hits = {}
            for i in range(lo,hi):
                text = lines[i].lstrip()
                if (index.owners.get(i) is not node or not 3<=len(text)<=600
                        or text.startswith(("#", '"', "'"))):
                    continue
                match = query.intersection(words(text.split("#", 1)[0]))
                if match:
                    hits[i] = match
                    frequency.update(match)
            if len(hits)<3:
                continue
            names = set(words(node.name))
            parent = index.parents.get(node)
            if parent:
                names.update(words(parent.name))
            for start in range(lo,hi,20):
                end = min(start+36,hi)
                match = set().union(*(hits[i] for i in range(start,end) if i in hits))
                if len(match) < 4:
                    continue
                exits = sum(bool(BRANCH.search(lines[i])) for i in range(start,end))
                if not exits and not cls:
                    continue
                if hi-lo <= 54:
                    start, end = lo, hi
                indices = {node.lineno-1, *range(start,end)}
                # Include the immediately preceding guard. It can bypass
                # the whole selected body on a missing value or early exit.
                for j in range(max(lo,start-14), start):
                    if (lines[j].lstrip().startswith(("if ", "elif "))
                            and query.intersection(words(lines[j]))
                            and any(t.strip().startswith(("continue", "return", "break"))
                                    for t in lines[j:start])):
                        indices.update(range(max(lo,j-1), start))
                        break
                if parent:
                    indices.add(parent.lineno-1)
                windows.append((path, node.lineno, indices, match, names, exits))
                if end == hi:
                    break
    for path, owner, indices, match, names, exits in windows:
        score = math.fsum(.67+1/math.sqrt(frequency[w]) for w in match
                          if w not in {"all", "one", "two", "second", "used", "edit", "no", "still"})
        score *= (1 + .2*len(names & query) + .06*min(5,exits))
        yield score, path, owner, indices, match


def add_decisions(view, indexes, ranked, query, limit, seeds):
    candidates = list(decision_blocks(view.sources,indexes,ranked,query))
    covered = set()
    while candidates and view.used < limit:
        def priority(item):
            return item[0] * (.5 + .5*len(item[4] - covered)/len(item[4]))
        _, path, owner, indices, match = max(candidates, key=priority)
        candidates = [c for c in candidates if (c[1], c[2]) != (path,owner)]
        if view.add(path, indices, limit):
            seeds.append((path,owner-1))
            covered.update(match)
        else:
            # A full window may not fit. Keep its query-bearing branches
            # together with exits rather than discarding the whole decision.
            lines = view.sources[path][1]
            for i in sorted(indices):
                if (not lines[i].lstrip().startswith(("if ", "elif "))
                        or not query.intersection(words(lines[i]))):
                    continue
                group = {owner-1}
                for k in range(i, min(len(lines),i+7)):
                    if k>i and indentation(lines[k]) <= indentation(lines[i]) and lines[k].strip():
                        break
                    group.add(k)
                if view.add(path, group, limit):
                    seeds.append((path,i))


def dispatch_edges(view, indexes, seeds, query, pairs):
    """Look up static callback and receiver leads, including other files.

    Only follow definitions already in the search inventory. A matching
    method or type is a lead, never an assertion about dynamic dispatch.
    """
    # Adjacent long words are sometimes abbreviated into a single identifier.
    # Use this only to break ties among already linked declarations.
    short = {a[:3]+b[:3] for a,b in pairs if min(len(a),len(b)) >= 4}
    methods = defaultdict(list)
    for path, index in indexes.items():
        if role(path) == "code":
            for method, parent in index.parents.items():
                methods[method.name].append((path, parent, method))
    seen = set()
    for path, i in seeds:
        index = indexes.get(path)
        if not index:
            continue
        owner = index.owners.get(i)
        if not owner or owner in seen or isinstance(owner, ast.ClassDef):
            continue
        seen.add(owner)
        for node, weight in index.neighbors(owner, query):
            if weight >= 30 and node not in seen and len(seeds)<32:
                # An override explicitly delegates. Walk the implementation
                # just once, without treating arbitrary strings as code.
                seeds.append((path, node.lineno-1))
        for node in ast.walk(owner):
            if not isinstance(node, ast.Attribute) or not isinstance(node.value, ast.Name):
                continue
            obj = node.value.id
            cls = index.classes.get(obj)
            if cls and cls.end_lineno-cls.lineno < 48 and not isinstance(cls.body[0],ast.FunctionDef):
                yield 31, path, cls.lineno-1
            if obj in ("self", "cls"):
                parent = index.parents.get(owner)
                if parent:
                    for ancestor in (parent, *index.ancestors(parent)):
                        for method in index.definitions.get(node.attr, ()):
                            if index.parents.get(method) is not ancestor:
                                continue
                            if not set(words(node.attr)) & query:
                                continue
                            yield 20, path, method.lineno-1
                            for call in ast.walk(method):
                                if isinstance(call, ast.Attribute) and isinstance(call.value, ast.Name) and call.value.id == obj:
                                    for nested in index.definitions.get(call.attr, ()):
                                        if index.parents.get(nested) is ancestor:
                                            keys = set(words(call.attr))
                                            if keys & short:
                                                yield 31, path, nested.lineno-1
                                            elif len(keys & query) >= 2:
                                                yield 21, path, nested.lineno-1
                continue
            for p, parent, target in methods.get(node.attr, ()):
                if p == path or (len(target.body) == 1 and isinstance(target.body[0],ast.Expr)):
                    continue
                names = set(words(parent.name))
                if names and names.intersection(words(obj)) and (names & query or set(words(node.attr)) & query):
                    yield 29, p, target.lineno-1


def section_chain(view, units, ceiling):
    """A short guide can spread a single procedure across sibling sections."""
    headings = re.compile(r"^ {0,3}(#{1,6})\s+")
    for _, path, start, end, matched in units[:4]:
        lines = view.sources[path][1]
        title = headings.match(lines[start])
        if not title or len(matched) < 5:
            continue
        depth = len(title[1])
        stop = min(len(lines), start+115)
        for j in range(start+1, stop):
            heading = headings.match(lines[j])
            if heading and len(heading[1]) <= depth:
                stop = j
                break
        if stop <= end or not any(p == path and end <= i < stop for _,p,i,_,_ in units[:5]):
            continue
        # Prefer the whole subtree. If it does not fit, ordinary ranking
        # still has the entire allocation and can find individual branches.
        if view.add(path, range(start, stop), ceiling):
            return path, start


def responsibilities(sources, subject, ranked, query):
    """For 'who' questions look for assignments of authority and duties."""
    if not re.search(r"\b(?:who|whose|responsib\w+|accountab\w+|in charge)\b", subject, re.I):
        return
    roles = re.compile(r"\b(?:authorit\w*|accountab\w*|responsib\w*|must|shall|owner|may only)\b", re.I)
    goals = set()
    for clause in re.findall(r"\b(?:who|whose)\b[^.,;?\n]{1,90}", subject, re.I):
        goals.update(query.intersection(words(clause)))
    values = []
    for score, path, i, found in ranked:
        if role(path) != "text" or HISTORY.search(path):
            continue
        line = sources[path][1][i]
        matches = set(roles.findall(line.lower()))
        if not matches:
            continue
        weight = len(found) + min(12, score/4) + min(12, 4*len(matches)) + 8*len(found & goals)
        if re.search(r"authorit|responsib|accountab", line, re.I):
            weight += 6
        values.append((weight, path, i))
    yield from nlargest(3, values)


def add_primary(view, units, indexes, limit, seeds, preferred, subject):
    """Reserve room for a focused original, without crowding out other files."""
    if not units:
        return
    if preferred == "text":
        # Multi-question briefs need space for independent sources first.
        if subject.count("?") < 2:
            head = section_chain(view, units, int(limit*.53))
            if head:
                seeds.append(head)
        return
    score, path, start, end, matched = units[0]
    if len(matched) < 3 or (len(units)>1 and score < 1.20*units[1][0]):
        return
    lines = view.sources[path][1]
    if not path.endswith(".py"):
        if end-start <= 85 and view.add(path, range(start, end), int(limit*.27), blank=True):
            seeds.append((path, start))
        return
    if path not in indexes:
        indexes[path] = PythonIndex(lines)
    index = indexes[path]
    node = index.owners.get(start)
    if not node or node.lineno-1 != start or isinstance(node, ast.ClassDef):
        return
    first = min([node.lineno] + [n.lineno for n in node.decorator_list]) - 1
    parent = index.parents.get(node)
    region = set(range(first, node.end_lineno))
    if parent:
        region.add(parent.lineno-1)
    if not view.add(path, region, int(limit*.36), blank=True):
        return
    seeds.append((path, start))
    # Neighboring conversions, imports and constants can reveal a competing
    # interpretation. Keep short modules verbatim if space permits.
    if len(lines) <= 140:
        view.add(path, range(len(lines) - int(not lines[-1])), int(limit*.36), blank=True)
    # A sibling stub can alter the public contract even when no query word
    # occurs in its declaration. Only consult the in-memory inventory.
    stub = path + "i"
    if stub in view.sources:
        other = PythonIndex(view.sources[stub][1])
        for definition in other.definitions.get(node.name, ())[:10]:
            cls = other.parents.get(definition)
            if getattr(cls, "name", None) != getattr(parent, "name", None):
                continue
            first = min([definition.lineno] + [d.lineno for d in definition.decorator_list]) - 1
            ids = set(range(first, definition.end_lineno))
            if cls:
                ids.add(cls.lineno - 1)
            view.add(stub, ids, int(limit*.41), blank=True)
    # A separate, compact entry point can be much more informative than
    # another occurrence of a dominant query term in the same long module.
    if subject.count("?") > 1:
        for strength, other, j, _, words_found in units[1:6]:
            if other != path or strength < .42*score or len(words_found - matched) < 2:
                continue
            candidate = index.owners.get(j)
            if (candidate and not isinstance(candidate, ast.ClassDef)
                    and candidate.lineno-1 == j and candidate.end_lineno-j <= 28):
                if view.add(path, index.context(candidate, j, lines), int(limit*.30)):
                    seeds.append((path,j))
        for _, j in seeds[:5]:
            for neighbor, weight in index.neighbors(index.owners[j], set()):
                if (weight >= 11 and not isinstance(neighbor, ast.ClassDef)
                        and neighbor.end_lineno - neighbor.lineno < 10):
                    view.add(path, index.context(neighbor, neighbor.lineno-1, lines), int(limit*.36))
    return node


def examples(view, node, limit):
    """Prefer a consumer of the selected API over an unrelated high score."""
    if len(node.name) < 4 or node.name.startswith("__"):
        return
    name = re.compile(r"(?<!\w)" + re.escape(node.name) + r"\s*\(")
    candidates = []
    for path, (_, lines) in view.sources.items():
        if role(path) != "test" or path.lower().endswith(PROSE):
            continue
        for i, line in enumerate(lines):
            if len(line) > 320 or node.name not in line or not name.search(line):
                continue
            weight = 3*int("assert" in line) + int("raises" in line) + int("=" in line)
            candidates.append((weight, path, i))
            if len(candidates) == 80:
                break
        if len(candidates) == 80:
            break
    for _, path, i in nlargest(3, candidates, key=lambda row: row[0]):
        view.add(path, range(i-1, i+3), limit)


LANGUAGES = {
    "arabic": "ar", "chinese": "zh", "dutch": "nl", "english": "en",
    "french": "fr", "german": "de", "hindi": "hi", "italian": "it",
    "japanese": "ja", "korean": "ko", "polish": "pl", "portuguese": "pt",
    "russian": "ru", "spanish": "es", "swedish": "sv", "turkish": "tr",
}
LOCALES = frozenset(
    "ar bg bn ca cs cy da de el en es et eu fa fi fr ga gl gu he hi hr hu hy id is it ja ka kn ko "
    "lt lv mk ml mr ms nl no pa pl pt ro ru sk sl sq sr sv sw ta te th tr uk ur vi zh".split())


def language_editions(sources, subject, *, include_suffixes=False):
    """Defer parallel paths only for an explicit single-language source.

    Do not infer the source language from the language of the question or
    answer. Never drop a unique path. Preserve the full digest and leads.
    """
    languages = {LANGUAGES[t] for t in re.findall(r"\b[a-z]+\b", subject.lower()) if t in LANGUAGES}
    if len(languages) != 1 or re.search(
            r"\b(?:translations?|languages?|locali[sz]\w*|multilingual|bilingual|editions|versions|"
            r"versus|vs|other countries)\b", subject, re.I):
        return set()
    language = languages.pop()
    if not any(re.search(r"\b"+name+r"\s+(?:guide|guidance|manual|version|document|source|text|handbook|"
                         r"chapter|edition|page|policy|article|book|reference|rules|standard|FAQ)", subject, re.I)
               for name, short in LANGUAGES.items() if short == language):
        return set()
    parallel = set()
    def declared(path, expected):
        data = sources[path][1]
        rows = data[:8192].decode("utf-8", "replace").splitlines() if isinstance(data, bytes) else data
        if not rows or rows[0].strip() != "---":
            return False
        labels = []
        for line in rows[1:72]:
            if line.strip() == "---":
                return labels == [expected]
            if line.startswith("lang:"):
                labels.append(line[5:].split("#",1)[0].strip().strip("'\"").lower())
        return False

    for path in sources:
        if role(path) != "text":
            continue
        # A bare file is not necessarily in English. Only defer a suffixed
        # translation when both files explicitly declare their languages.
        suffix = include_suffixes and re.search(r"\.([a-z]{2})(\.[^./]+)$", path)
        if suffix and suffix[1] in LOCALES and suffix[1] != language:
            original = path[:suffix.start()]+suffix[2]
            if (original in sources and declared(original,language) and declared(path,suffix[1])):
                parallel.add(path)
                continue
        for found in re.finditer(r"(?:^|/)([a-z]{2})(?:[-_][A-Za-z]{2})?(?=/)", path):
            if found[1] == language or found[1] not in LOCALES:
                continue
            other = path[:found.start(1)]+language+path[found.end():]
            if other in sources:
                parallel.add(path)
                break
    return parallel


def explore(sources, task, count, limit, *, rank_units=None, flow=None, connections=None,
            partners=None, related_locations=None, variants=None):
    """Select several distinct answers before following nonlexical evidence."""
    subject, query, pairs, acronyms = intent(task)
    if not 2 <= len(query) <= 320:
        return [], []
    ranked, preferred = rank(sources, subject, query, pairs, acronyms, count)
    if not ranked:
        return [], []
    view = Selection(sources)
    covered = Counter()
    seeds = []
    indexes = {}
    related = Counter()
    if rank_units:
        units = list(rank_units(sources, preferred, ranked, list(words(subject)), pairs, words, role))
        primary = add_primary(view, units, indexes, limit, seeds, preferred, subject)
        if primary:
            examples(view, primary, min(view.used+850, int(limit*.45)))
            if (subject.count("?") < 2 and (len(units) == 1 or units[0][0] > units[1][0]*1.35)
                    and not re.search(r"\b(?:compare|audit|across|interact\w*|trace|alternatives?)\b", subject, re.I)):
                # Enough space for the original, tests and multiple other
                # sources. Don't fill the hard cap with unrelated matches.
                limit = min(limit, max(6750, view.used+4050))

    # Attribute syntax hits to their containing implementation. Identical
    # method bodies from a different class must not displace a named class.
    for _, path, _, _ in ranked[:64]:
        if path.endswith(".py") and path not in indexes and len(indexes)<8:
            indexes[path] = PythonIndex(sources[path][1])
    center, start = central_block(ranked, indexes)
    adjusted = []
    # Score a file once per different concept. A focused implementation with
    # multiple matching branches usually beats scattered incidental methods.
    support = defaultdict(Counter)
    for score, path, i, matched in ranked[:260]:
        if role(path) == preferred:
            for word in matched:
                support[path][word] = max(support[path][word], min(50, score))
    mass = {path: sum(hits.values()) for path, hits in support.items()}
    top = max(mass.values(), default=1)
    for score, path, i, matched in ranked:
        index = indexes.get(path)
        if preferred == "code" and not path.endswith(".py"):
            score *= .58 + 1.2 * mass.get(path, 0) / top
        if index and i in index.owners:
            owner = index.owners[i]
            cls = index.parents.get(owner, owner)
            names = set(words(cls.name))
            score *= 1 + min(.75,.22*len(names & query)) + 1.75*bool(names & acronyms)
            if center == path and start <= i <= start+110:
                score *= 1.5
            if names and names <= query and len(names)>1:
                score *= 1.3
        adjusted.append((score,path,i,matched))
    ranked = sorted(adjusted, key=lambda item: (-item[0], item[1], item[2]))
    if preferred == "code":
        cohesive_source(view, mass, limit, ranked, query)
        if variants and not indexes and len(query) >= 6:
            variants(view, query, pairs, role, words, method_region, int(limit*.24))
        if flow and not view.seen and not indexes:
            block = flow(sources, list(questions(subject)), words, role)
            if block:
                score, path, a, b = block
                lines = sources[path][1]
                for padding in (74, 45, 20, 0):
                    group = [j for j in range(max(0, a-padding), min(b, len(lines)))
                             if not lines[j].lstrip().startswith(("//", "/*", "*"))]
                    if view.add(path, group, int(limit*.47)):
                        break
        if view.seen:
            seeds.extend((p, i) for _, p, i, _ in ranked if i in view.seen.get(p, ()))

    def region(path, i):
        lines = sources[path][1]
        if path.lower().endswith(PROSE):
            return passage(lines, i)
        if path.endswith(".py"):
            if path not in indexes and len(indexes) < 8:
                indexes[path] = PythonIndex(lines)
            index = indexes.get(path)
            if index and i in index.owners:
                node = index.owners[i]
                for other, weight in index.neighbors(node, query):
                    key = path, other.lineno-1
                    related[key] = max(related[key], weight)
                return index.context(node, i, lines)
        return code_region(lines, i, path)
    def relevance(item):
        score, path, _, found = item
        novelty = math.fsum(1 / (1+covered[w]) for w in found) / len(found)
        return score * (.32+.68*novelty) / (1+len(view.seen.get(path, ()))/320)
    queue = ranked.copy()
    duplicate = set()
    def choose(ceiling, slots):
        for _ in range(slots):
            if not queue or view.used >= ceiling-80:
                break
            item = max(queue, key=relevance)
            _, path, i, found = item
            queue.remove(item)
            line = sources[path][1][i].strip()
            if i in view.seen.get(path, ()) or (path, line) in duplicate:
                continue
            indices = region(path, i)
            if not view.add(path, indices, ceiling) and not view.add(
                    path, essentials(sources[path][1], i), ceiling):
                continue
            seeds.append((path,i))
            duplicate.add((path, line))
            for j in indices & view.seen[path]:
                covered.update(query.intersection(words(sources[path][1][j])))
            queue[:] = [entry for entry in queue if entry[1] != path or entry[2] not in view.seen[path]]
    if preferred == "text":
        for _, path, i in responsibilities(sources, subject, ranked, query):
            if view.add(path, [i], int(limit*.10)):
                seeds.append((path, i))
        for _, path, i in details(sources, ranked, query, subject):
            if view.add(path, [i], int(limit*.22)):
                seeds.append((path,i))
        parts = list(facets(sources, ranked, subject, preferred))
        for _, path, i in parts:
            if view.add(path, [i], int(limit*.61)):
                seeds.append((path, i))
        for _, path, i in parts:
            lines = sources[path][1]
            ceiling = .69 if HEADING.match(lines[i]) else .46
            view.add(path, passage(lines, i), int(limit*ceiling))
    else:
        pending = anchors(sources, ranked, query, pairs, support, indexes)
        for _, path, i, indices in nlargest(18, pending, key=lambda x: x[0]):
            if view.add(path, indices, int(limit*.16)):
                seeds.append((path, i))
        if indexes:
            choose(int(limit*.22), 12)
            add_decisions(view, indexes, ranked, query, int(limit*.49), seeds)
            for path, i in seeds:
                if path in indexes:
                    region(path, i)
            for _, path, i, _ in ranked[:12]:
                if path in indexes and path in view.seen:
                    region(path, i)
    choose(int(limit*(.47 if indexes else .54)), 36)
    if preferred == "code" and not indexes:
        close_methods(view, query, min(view.used+1300, int(.78*limit)), named_only=True)
    if preferred == "text":
        bridge(view, int(.69*limit), query)
    elif connections:
        connections(view, query, words, role, min(view.used+2600, int(.91*limit)))
    if preferred == "code":
        state_writes(view, query, ranked, min(view.used+950, int(.92*limit)))
    if preferred == "code" and partners:
        relations = partners(view, role, region, min(view.used+1350, int(.92*limit)))
        if related_locations is not None:
            related_locations.extend(relations)
    # Give overlooked evidence a separate share so the densest vocabulary
    # cannot consume the whole budget. Remaining space goes back to ranking.
    links = nlargest(72, link_candidates(view, query, seeds[:18], preferred), key=lambda t: t[0])
    if preferred == "code" and any(role(p) == "code" and not p.endswith(".py") for p in view.seen):
        links.extend(nlargest(60, call_edges(view, query), key=lambda t: t[0]))
    links.extend(import_edges(sources, indexes, seeds[:18]))
    links.extend(dispatch_edges(view, indexes, seeds[:18], query, pairs))
    for (path, i), strength in related.most_common(64):
        owner = indexes[path].owners[i]
        cls = indexes[path].parents.get(owner)
        class_words = set(words(cls.name if cls else owner.name))
        strength += len(class_words & query) + 8*bool(class_words & acronyms)
        if path == center and start-15 <= i <= start+130:
            strength += 6
        elif role(path) == "test":
            strength -= 4
        if owner.end_lineno - owner.lineno < 5 and any(
                isinstance(n, ast.Raise) for n in ast.walk(owner)):
            strength += 12
        links.append((strength, path, i))
        if strength >= 12:
            # One more edge within a parsed file, never another import hop.
            # This catches callbacks registered by a caller and inherited
            # branches behind a local method without following a whole graph.
            for node, weight in indexes[path].neighbors(owner, query):
                key = path, node.lineno-1
                if key not in related and weight >= 11:
                    bonus = 10 if node.end_lineno-node.lineno < 5 and any(
                        isinstance(n, ast.Raise) for n in ast.walk(node)) else 0
                    links.append((min(weight+2, strength-1)+bonus, path, key[1]))
    for weight, path, i in sorted(set(links), key=lambda t: (-t[0],t[1],t[2])):
        ceiling = int((.92 if weight >= 24 else .80) * limit)
        if view.used >= ceiling or (weight < 24 and i in view.seen.get(path, ())):
            continue
        view.add(path, region(path, i), ceiling)
    if center and center in view.seen:
        # Follow the entry points that actually consume selected methods in
        # a subclass. Retain their definitions even when names differ.
        index = indexes[center]
        owners = {index.owners[i] for i in view.seen[center] if i in index.owners}
        names = {node.name for node in owners}
        parents = {index.parents.get(node,node).name for node in owners}
        for cls in index.classes.values():
            if not any(isinstance(base, ast.Name) and base.id in parents for base in cls.bases):
                continue
            for member in cls.body:
                if (isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))
                        and any(isinstance(a,ast.Attribute) and a.attr in names for a in ast.walk(member))):
                    view.add(center, index.context(member,member.lineno-1,sources[center][1]), int(.91*limit))
    if preferred == "code":
        close_methods(view, query, int(.89*limit))
    bridge(view, int(.97*limit), query)
    # Resolve controls after following calls. A reference to a constant is
    # not a reason to pull in the rest of the file defining it.
    if preferred == "code" and not indexes:
        contracts(view, query, min(view.used+1050, limit))
    choose(limit, 28)
    if preferred == "code":
        close_calls(view, query, limit)
    else:
        # Restore the space spent on repeated path labels when a single
        # empty line separates adjacent fragments. Keep core reads intact.
        for path, seen in view.seen.items():
            lines = sources[path][1]
            blanks = [i+1 for i in seen if i+2 in seen and i+1 not in seen and not lines[i+1]]
            view.add(path, blanks, limit, blank=True)
        neighboring_rules(view, query, subject, limit)
    leads = []
    used = set()
    # Different sources of evidence first. A related test, implementation or
    # policy may matter more than a fourth match using the user's vocabulary.
    alternatives = [(path, i) for _,path,i in sorted(links, key=lambda x: -x[0])]
    alternatives.extend((path, i) for _, path, i, _ in ranked)
    for path, i in alternatives:
        if path not in used and i not in view.seen.get(path, ()):
            leads.append([path, i+1, role(path)])
            used.add(path)
    first = {}
    for lead in leads:
        first.setdefault(lead[2], lead)
    return view.spans(), (list(first.values()) + [l for l in leads if l not in first.values()])[:6]


def code_region(lines, i, path):
    region = set(range(max(0,i-2), min(len(lines),i+5)))
    if role(path) == "code":
        block = method_region(lines, i, path)
        if block:
            return block
    # Keep the enclosing declaration when a match lands in the middle of a
    # longer function, or on parsing failure. Textually related, not resolved.
    for j in range(i, max(-1, i-42), -1):
        if DECL.match(lines[j]) and indentation(lines[j]) <= indentation(lines[i]):
            region.add(j)
            break
    return region


def method_region(lines, i, path):
    """Preserve short routines and conditions around a longer routine.

    Bounded indentation and delimiter hints, never compilation or imports.
    If the boundaries are unclear, use the ordinary surrounding window.
    """
    ruby = path.lower().endswith(".rb")
    closing = "end" if ruby else "}"
    for first in range(i, max(-1, i-75), -1):
        line = lines[first]
        if not method_name(line) or indentation(line) > indentation(lines[i]):
            continue
        if ruby:
            if not line.lstrip().startswith("def "):
                continue
        elif line.rstrip().endswith(";") or not any(
                t.rstrip().endswith("{") for t in lines[first:first+7]):
            continue
        for j in range(first+1, min(len(lines), first+115)):
            other = lines[j]
            if not other.strip() or indentation(other) > indentation(line):
                continue
            if other.strip() == closing:
                if j < i:
                    break
                if j-first <= 36:
                    return set(range(first, j+1))
                keep = set(range(max(first, i-4), min(i+9, j+1))) | {first, j}
                for k in range(first+1, j):
                    if (BRANCH.search(lines[k]) and abs(k-i) < 20
                            and len(keep) < 26):
                        keep.update((k, k+1))
                return keep
            if j > first+6 and method_name(other):
                break
    return set()
