"""Independent evidence outside a likely change. Read from the approved
inventory only. Every relationship is a lead, never a coverage claim."""
from collections import Counter, defaultdict
from pathlib import PurePosixPath
import re


DISAGREEMENT = re.compile(r"\b(?:contradict\w*|inconsisten\w*|at odds|outdated|obsolete|"
                          r"conflict\w*|on hold|paus\w*|suspend\w*|closes?|closed|"
                          r"no longer|discontinu\w*|retires?|retired|supersed\w*)\b", re.I)
STOPPED = re.compile(r"\b(?:on hold|paus\w*|suspend\w*|discontinu\w*|retired|cancel+ed|"
                     r"unavailable|deprecated|no longer|not (?:allowed|available|supported)|"
                     r"closed|expire[ds]|prohibited|ended|obsolete|replaced|superseded)\b", re.I)
ACTION = re.compile(r"\b(?:apply|join|accept\w*|register|book|available|offer\w*|open|signup|"
                    r"sign up|reserve|attend|come|welcome|invite\w*|please|use|visit)\b", re.I)
FILLER = frozenset("available today everyone now current project our right event here please "
                   "help week other one contact invitation common site page more back".split())


def opposing(sources, shown, question, parser):
    """Discover a topic the user never named from a conflicting status.

    Look for a second assertion about the subject of e.g. a suspension.
    Multiple references to the same activity outrank generic overlap.
    Return both sides, including duplicates and a possible local remedy.
    """
    if not DISAGREEMENT.search(question):
        return []
    role, words = parser["role"], parser["words"]
    limit = 40000
    focus = set(words(question))
    status = {token for cue in STOPPED.finditer(question) for token in words(cue[0])}
    history = parser["HISTORY"]
    blocked = []
    claims = []
    frequency = Counter()
    order = sorted(sources, key=lambda p: (p not in shown, p.count("/"), p))
    for path in order:
        if limit <= 0:
            break
        if role(path) != "text":
            continue
        rows = sources[path][1]
        n = min(len(rows), 5000, limit)
        limit -= n
        for i in range(n):
            line = rows[i]
            if not 8 <= len(line) <= 900:
                continue
            inactive = STOPPED.search(line)
            if inactive and re.search(r"\b(?:let us|let's|take (?:a|another)|to)\s+pause\b", line, re.I):
                inactive = None
            if not inactive and not ACTION.search(line):
                continue
            # Strip URL destinations, retaining the linked description.
            phrase = re.sub(r"\]\([^\n)]{1,512}\)", "]", line)
            keys = {t for t in words(phrase) if len(t) >= 4 and t not in FILLER}
            if not keys:
                continue
            frequency.update(keys)
            if inactive:
                blocked.append((path,i,keys))
            else:
                claims.append((path,i,keys))
    if not blocked or not claims:
        return []
    anchors = defaultdict(list)
    exact = [entry for entry in blocked if status & entry[2]]
    if exact:
        blocked = exact
    for entry in blocked[:1200]:
        for term in sorted(entry[2]):
            if frequency[term] <= 48:
                anchors[term].append(entry)
    hits = []
    for path,i,keys in claims[:2400]:
        matches = {}
        for key in sorted(keys & anchors.keys()):
            for ref,j,other in anchors[key]:
                overlap = keys & other
                if len(overlap) < 2 and (ref != path or frequency[key] > 12):
                    continue
                value = (5*(ref == path) + 3*min(len(overlap), 4)
                         + 3*bool(focus & (keys | other)) - 6*bool(history.search(ref)))
                if value > 0:
                    matches[ref,j] = value
        if matches:
            score = sum(sorted(matches.values(), reverse=True)[:3]) - 8*bool(history.search(path))
            if len(matches) > 1:
                score += 4*sum(p == path for p,_ in matches) / len(matches)
            reasons = sorted(matches, key=lambda item: (-matches[item], item))[:4]
            hits.append((-score, path.count("/"), path, i, reasons))
    ranked = []
    visited = set()
    for _,_,p,i,reasons in sorted(hits):
        if (p,i) in visited:
            continue
        ranked.append((p,i,reasons))
        visited.add((p,i))
        if len(ranked) <= 3:
            # A duplicate sentence can be on a different page without
            # the section that would explain why it is now obsolete.
            line = sources[p][1][i].strip()
            if len(line) > 28:
                for other,k,_ in claims[:2400]:
                    if len(ranked) >= 6:
                        break
                    if (other,k) not in visited and sources[other][1][k].strip() == line:
                        visited.add((other,k))
                        ranked.append((other,k,reasons))
        if len(ranked) >= 14:
            break
    return ranked


def counterexamples(sources, disputes):
    seen = set()
    for n,(path,i,origins) in enumerate(disputes):
        if (path,i) not in seen:
            seen.add((path,i))
            yield 80-n, path, [i]
        for p,j in origins:
            if (p,j) not in seen:
                seen.add((p,j))
                yield 84-n, p, list(range(max(0,j-2),j+1))


USE = re.compile(r"""^\s*(?:(?:const|let|var)\s+(\w{1,68})\s*=\s*require\(\s*|"""
                 r"""import\s+(\w{1,68})\s+from\s+)['"](\./[\w./-]{1,176})['"]""")
JS = (".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx")


def relative_calls(sources, main, view):
    """Follow local bindings, including a differently named module export.
    Do not resolve packages, filters, aliases from configs or parent paths.
    """
    if not main.lower().endswith(JS):
        return
    shown = view.seen.get(main, ())
    rows = sources[main][1]
    text = "\n".join(rows[i] for i in sorted(shown))
    used = set(re.findall(r"\b(\w{1,68})\s*\(",text))
    seen = set()
    for i, row in enumerate(rows[:300]):
        match = USE.match(row) if len(row) <= 500 else None
        if not match or (match[1] or match[2]) not in used:
            continue
        ref = match[3]
        if ".." in ref.split("/") or "//" in ref:
            continue
        stem = (PurePosixPath(main).parent / ref).as_posix()
        keys = [stem]+[stem+s for s in JS]+[stem+"/index"+s for s in JS]
        paths = [p for p in keys if p in sources and p != main]
        if len(paths) != 1 or paths[0] in seen:
            continue
        path = paths[0]
        seen.add(path)
        target = sources[path][1]
        yield 62, main, [i]
        if len(target) <= 60 and sum(map(len,target)) <= 1800:
            yield 61, path, list(range(len(target)))
        if len(seen) >= 6:
            break


LOCAL = re.compile(r"^(?:export\s+)?(?:const|let|var)\s+([a-zA-Z_$]\w{2,70})\s*=")
CALL = re.compile(r"\b([a-zA-Z_$]\w{2,70})\s*\(")


def local_arrows(sources, main, view, name, subject):
    """Inspect a short helper chain before relying on the apparent predicate."""
    if not main.lower().endswith(JS) or not name:
        return
    rows = sources[main][1]
    seen = view.seen.get(main, ())
    if not seen:
        return
    calls = set()
    for i in seen:
        calls.update(CALL.findall(rows[i]))
    local = defaultdict(list)
    for i, line in enumerate(rows[:12000]):
        decl = LOCAL.match(line) if len(line) <= 400 else None
        if decl and "=>" in line and not line.rstrip().endswith(("{", "(")):
            local[decl[1]].append(i)
    visited = set()
    for depth in range(2):
        more = set()
        for key in sorted(calls):
            if key in visited or len(local.get(key, ())) != 1:
                continue
            i = local[key][0]
            if i not in seen:
                visited.add(key)
                yield 66-depth, main, [i]
                more.update(CALL.findall(rows[i]))
            if len(visited) >= 6:
                return
        calls = more
    # Contrasts between adjacent operations are often stated in the
    # following comment. Stay inside the comment, not the next routine.
    if re.search(r"\b(?:unsafe|unlike|why|difference|contrast|distinguish)\b",subject,re.I):
        start = max(seen)+1
        for i in range(start, min(start+4,len(rows))):
            if not rows[i].strip():
                continue
            if rows[i].lstrip().startswith('/**'):
                for k in range(i+1, min(i+16,len(rows))):
                    if rows[k].rstrip().endswith('*/'):
                        yield 63, main, list(range(i,k+1))
                        break
            break


CASE = re.compile(r"^\s*case\s+([A-Z][A-Z_0-9]{2,55})\s*[:\-]")
EXAMPLE = re.compile(r"\b(?:tests?|existing (?:\w+ ){0,2}examples?|expectations?|regressions?)\b",re.I)
SETUP = re.compile(r"\.(set[A-Z]\w*)\s*\(")
LITERAL = re.compile(r"""(?:\bexpect\w*\.add\(|\b(?:assert\w*|Arguments.of)\s*\()\s*"[^"]""",re.I)


def branch_tests(sources, main, view, name, subject, parser):
    """Trace an enum case to parameterized tests and consumer expectations.

    Locate configuration as well as result, because identical input strings
    can have different expected behavior under earlier builder settings.
    """
    if not main.endswith(".java") or not name or not EXAMPLE.search(subject):
        return
    source = sources[main][1]
    seen = sorted(view.seen.get(main, ()))
    terms = list(parser["words"](subject))
    branches = {}
    constants = set()
    for i in seen:
        example = CASE.match(source[i])
        if example:
            words = set(parser["words"](example[1]))
            pos = min((j for j,t in enumerate(terms) if t in words), default=len(terms))
            if pos < len(terms):
                branches[example[1]] = pos
        constants.update(re.findall(r"\b[A-Z][A-Z0-9_]{3,72}\b",source[i]))
    if not branches:
        return
    branch = min(branches, key=branches.get)
    label = re.compile(r"\.\s*"+re.escape(branch)+r"\b")
    call = re.compile(r"\.\s*"+re.escape(name)+r"\s*\(")
    for i, row in enumerate(source[:12000]):
        if len(row) > 400 or i in seen or "final" not in row or "=" not in row:
            continue
        if constants.intersection(re.findall(r"\b[A-Z][A-Z0-9_]{3,72}\b",row)):
            yield 90, main, [i]
    # Never follow an import out of the inventoried sources. These are
    # same-package candidate consumers, not a method resolution claim.
    folder = PurePosixPath(main).parent
    owners = {PurePosixPath(main).stem}
    remaining = 26000
    for path,(_,rows) in sources.items():
        if (not path.endswith(".java") or path == main or PurePosixPath(path).parent != folder
                or remaining <= 0):
            continue
        for i, row in enumerate(rows[:min(6000,remaining)]):
            remaining -= 1
            if len(row) > 500 or not (label.search(row) or call.search(row)):
                continue
            owners.add(PurePosixPath(path).stem)
            yield 88, path, [i]
    remaining = 26000
    for path,(_,rows) in sources.items():
        stem = PurePosixPath(path).stem
        owner = re.sub(r"Tests?$","",stem)
        if (not path.endswith(".java") or parser["role"](path) != "test"
                or remaining <= 0 or owner not in owners):
            continue
        # A class of the same name in another package is not evidence
        # about the selected one.
        if len(folder.parts) >= 2 and PurePosixPath(path).parent.parts[-2:] != folder.parts[-2:]:
            continue
        direct = owner == PurePosixPath(main).stem
        settings = {}
        reach = min(remaining, len(rows), 6000)
        remaining -= reach
        for i, row in enumerate(rows[:reach]):
            if len(row) > 500:
                continue
            if re.match(r"\s*(?:(?:private|protected|public|static)\s+)*(?:void|Stream<[^>]+>)\s+\w+\(",row):
                settings.clear()
            setup = SETUP.search(row)
            if setup:
                settings[setup[1]] = i
            if label.search(row):
                if direct:
                    yield 95, path, sorted({*settings.values(),i,min(i+1,len(rows)-1)})
                else:
                    yield 84, path, list(range(max(0,i-5),min(i+3,len(rows))))
            elif direct and call.search(row):
                yield 83, path, [i]
            elif (not direct and LITERAL.search(row) and re.search(r'"\s{2,}\w| {3,}\S.+ {2,}"',row)):
                # A formatted output may be the only evidence of a changed
                # default. Don't separate a likely table heading from the
                # next equally wide example row.
                group = [i]
                if (i+1 < reach and len(row) == len(rows[i+1]) and LITERAL.search(rows[i+1])
                        and "   " in rows[i+1].strip()):
                    group.append(i+1)
                literal = row.split('"',2)[1]
                gaps = len(re.findall("  +", literal))
                yield (75 if gaps >= 2 and literal.strip() else 48), path, group
